"""Prize evaluation, certificate eligibility, CSV export, and tie-break resolution service."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from amongus_m6.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationFailedError,
)
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.enums import AuditAction
from amongus_m6.domain.prizes import (
    DEFAULT_PRIZE_POLICY,
    CertificateListEvaluation,
    ComputedPrizeEvaluation,
    PrizePolicy,
    evaluate_prizes,
    generate_certificate_list,
    render_certificates_csv,
    render_prizes_csv,
)
from amongus_m6.domain.rankings import (
    ComputedTeamStanding,
    TeamTieBreakMetrics,
    aggregate_team_scores,
    rank_teams,
)
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.tie_break_repo import PersistedTieBreakRuling, TieBreakRepository
from amongus_m6.services.audit_service import AuditService
from amongus_m6.services.metrics_service import load_event_tie_break_metrics

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from amongus_m6.core.clock import Clock
    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.domain.contracts import Team
    from amongus_m6.integrations.ports import IdentityAndTeamPort, RoundLifecyclePort

_FINALE_ROLES = frozenset({PrincipalRole.ADMIN, PrincipalRole.JUDGE})


class PrizeService:
    """Computes reproducible prizes/certificates, exports safe CSVs, and persists tie rulings."""

    def __init__(
        self,
        *,
        db: DatabaseManager,
        clock: Clock,
        identity_port: IdentityAndTeamPort,
        round_port: RoundLifecyclePort | None = None,
    ) -> None:
        self._db = db
        self._clock = clock
        self._identity = identity_port
        self._round_port = round_port

    def _require_finale_staff(self, session_token: str | None) -> AuthPrincipal:
        if not session_token:
            raise UnauthorizedError("Authentication token is required.")
        principal = self._identity.verify_session(session_token)
        if principal is None:
            raise UnauthorizedError("Invalid or expired session token.")
        if principal.role not in _FINALE_ROLES:
            raise ForbiddenError("Admin or Judge role required for prize and certificate access.")
        return principal

    def evaluate_event_prizes(
        self,
        *,
        session_token: str | None,
        event_id: str,
        teams: Sequence[Team],
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        policy: PrizePolicy = DEFAULT_PRIZE_POLICY,
    ) -> ComputedPrizeEvaluation:
        """Evaluate reproducible post-round-5 prizes from ledger and persisted judge rulings."""
        self._require_finale_staff(session_token)
        now = self._clock.now_utc()
        with self._db.read_session() as session:
            txs = ScoreLedgerRepository(session).list_event_transactions(event_id=event_id)
            rulings = TieBreakRepository(session).list_event_rulings(event_id=event_id)
            effective_metrics = (
                load_event_tie_break_metrics(
                    session,
                    event_id=event_id,
                    teams=teams,
                    round_port=self._round_port,
                    transactions=txs,
                )
                if metrics_by_team is None
                else metrics_by_team
            )
        try:
            return evaluate_prizes(
                event_id=event_id,
                teams=teams,
                transactions=txs,
                evaluated_at_utc=now,
                metrics_by_team=effective_metrics,
                judge_rulings=rulings,
                policy=policy,
            )
        except ValueError as exc:
            raise ValidationFailedError(str(exc)) from exc

    def get_certificate_list(
        self,
        *,
        session_token: str | None,
        event_id: str,
        teams: Sequence[Team],
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        policy: PrizePolicy = DEFAULT_PRIZE_POLICY,
    ) -> CertificateListEvaluation:
        """Compute reproducible certificate list (top per zone + best Detective)."""
        self._require_finale_staff(session_token)
        with self._db.read_session() as session:
            txs = ScoreLedgerRepository(session).list_event_transactions(event_id=event_id)
            rulings = TieBreakRepository(session).list_event_rulings(event_id=event_id)
            effective_metrics = (
                load_event_tie_break_metrics(
                    session,
                    event_id=event_id,
                    teams=teams,
                    round_port=self._round_port,
                    transactions=txs,
                )
                if metrics_by_team is None
                else metrics_by_team
            )
        return generate_certificate_list(
            event_id=event_id,
            teams=teams,
            transactions=txs,
            metrics_by_team=effective_metrics,
            judge_rulings=rulings,
            policy=policy,
        )

    def export_prizes_csv(
        self,
        *,
        session_token: str | None,
        event_id: str,
        teams: Sequence[Team],
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        policy: PrizePolicy = DEFAULT_PRIZE_POLICY,
        request_id: str | None = None,
    ) -> tuple[str, str]:
        """Generate audited formula-safe prizes CSV and return `(csv_text, sha256)`."""
        principal = self._require_finale_staff(session_token)
        now = self._clock.now_utc()
        with self._db.write_transaction() as session:
            txs = ScoreLedgerRepository(session).list_event_transactions(event_id=event_id)
            rulings = TieBreakRepository(session).list_event_rulings(event_id=event_id)
            effective_metrics = (
                load_event_tie_break_metrics(
                    session,
                    event_id=event_id,
                    teams=teams,
                    round_port=self._round_port,
                    transactions=txs,
                )
                if metrics_by_team is None
                else metrics_by_team
            )
            try:
                evaluation = evaluate_prizes(
                    event_id=event_id,
                    teams=teams,
                    transactions=txs,
                    evaluated_at_utc=now,
                    metrics_by_team=effective_metrics,
                    judge_rulings=rulings,
                    policy=policy,
                )
            except ValueError as exc:
                raise ValidationFailedError(str(exc)) from exc
            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.EXPORT_GENERATED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="prize_export",
                resource_id=event_id,
                reason="Authorized prize allocation CSV export",
                request_id=request_id,
                metadata={
                    "bracket": evaluation.result.bracket.value,
                    "calculation_sha256": evaluation.calculation_sha256,
                },
                occurred_at_utc=now,
            )
        return render_prizes_csv(evaluation), evaluation.calculation_sha256

    def export_certificates_csv(
        self,
        *,
        session_token: str | None,
        event_id: str,
        teams: Sequence[Team],
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        policy: PrizePolicy = DEFAULT_PRIZE_POLICY,
        request_id: str | None = None,
    ) -> tuple[str, str]:
        """Generate audited formula-safe certificates CSV and return `(csv_text, sha256)`."""
        principal = self._require_finale_staff(session_token)
        now = self._clock.now_utc()
        with self._db.write_transaction() as session:
            txs = ScoreLedgerRepository(session).list_event_transactions(event_id=event_id)
            rulings = TieBreakRepository(session).list_event_rulings(event_id=event_id)
            effective_metrics = (
                load_event_tie_break_metrics(
                    session,
                    event_id=event_id,
                    teams=teams,
                    round_port=self._round_port,
                    transactions=txs,
                )
                if metrics_by_team is None
                else metrics_by_team
            )
            evaluation = generate_certificate_list(
                event_id=event_id,
                teams=teams,
                transactions=txs,
                metrics_by_team=effective_metrics,
                judge_rulings=rulings,
                policy=policy,
            )
            AuditService.append_in_session(
                session,
                event_id=event_id,
                action=AuditAction.EXPORT_GENERATED,
                actor_id=principal.subject_id,
                actor_role=principal.role.value,
                resource_type="certificate_export",
                resource_id=event_id,
                reason="Authorized certificate eligibility CSV export",
                request_id=request_id,
                metadata={
                    "certificate_count": len(evaluation.certificates),
                    "calculation_sha256": evaluation.calculation_sha256,
                },
                occurred_at_utc=now,
            )
        return render_certificates_csv(evaluation), evaluation.calculation_sha256

    def resolve_tie_break(
        self,
        *,
        session_token: str | None,
        event_id: str,
        tied_team_ids: Sequence[str],
        ordered_winner_ids: Sequence[str],
        reason: str,
        idempotency_key: str,
        teams: Sequence[Team],
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        request_id: str | None = None,
    ) -> ComputedTeamStanding:
        """Persist an auditable judge tie-break ruling and return the resolved top team."""
        principal = self._require_finale_staff(session_token)
        clean_reason = reason.strip()
        if len(clean_reason) < 3:
            raise ValidationFailedError("Judge tie-break resolution requires a mandatory reason.")
        tied_tuple = tuple(tied_team_ids)
        ordered_tuple = tuple(ordered_winner_ids)
        if (
            len(tied_tuple) < 2
            or len(set(tied_tuple)) != len(tied_tuple)
            or len(set(ordered_tuple)) != len(ordered_tuple)
            or set(tied_tuple) != set(ordered_tuple)
        ):
            raise ValidationFailedError(
                "ordered_winner_ids must be a duplicate-free permutation of tied_team_ids."
            )

        event_teams = {team.team_id: team for team in teams if team.event_id == event_id}
        now = self._clock.now_utc()

        with self._db.write_transaction() as session:
            tb_repo = TieBreakRepository(session)
            ledger_repo = ScoreLedgerRepository(session)

            existing = tb_repo.get_by_idempotency_key(
                event_id=event_id,
                idempotency_key=idempotency_key,
            )
            if existing is not None:
                if (
                    sorted(existing.tied_team_ids) != sorted(tied_tuple)
                    or existing.ordered_winner_ids != ordered_tuple
                    or existing.reason.strip() != clean_reason
                ):
                    raise ConflictError(
                        "Idempotency key was already used for a different tie-break ruling."
                    )
            else:
                missing = [tid for tid in tied_tuple if tid not in event_teams]
                if missing:
                    raise NotFoundError(
                        f"Unknown team(s) for event '{event_id}': {', '.join(missing)}."
                    )
                txs = ledger_repo.list_event_transactions(event_id=event_id)
                totals, _ = aggregate_team_scores(txs)
                distinct_points = {totals.get(tid, Decimal("0.00")) for tid in tied_tuple}
                if len(distinct_points) > 1:
                    raise ValidationFailedError(
                        "All teams in a tie-break ruling must currently share equal total_points."
                    )
                ruling_record = PersistedTieBreakRuling(
                    ruling_id=f"tbr-{uuid.uuid4().hex}",
                    event_id=event_id,
                    tied_team_ids=tuple(sorted(tied_tuple)),
                    ordered_winner_ids=ordered_tuple,
                    reason=clean_reason,
                    decided_by=principal.subject_id,
                    idempotency_key=idempotency_key,
                    created_at_utc=now,
                )
                saved = tb_repo.create(ruling_record)
                AuditService.append_in_session(
                    session,
                    event_id=event_id,
                    action=AuditAction.TIE_BREAK_RESOLVED,
                    actor_id=principal.subject_id,
                    actor_role=principal.role.value,
                    resource_type="tie_break_ruling",
                    resource_id=saved.ruling_id,
                    reason=clean_reason,
                    request_id=request_id,
                    metadata={
                        "tied_team_ids": list(saved.tied_team_ids),
                        "ordered_winner_ids": list(saved.ordered_winner_ids),
                    },
                    occurred_at_utc=now,
                )

            txs_final = ledger_repo.list_event_transactions(event_id=event_id)
            rulings = tb_repo.list_event_rulings(event_id=event_id)
            effective_metrics = (
                load_event_tie_break_metrics(
                    session,
                    event_id=event_id,
                    teams=tuple(event_teams.values()),
                    round_port=self._round_port,
                    transactions=txs_final,
                )
                if metrics_by_team is None
                else metrics_by_team
            )

        ranked = rank_teams(
            teams=tuple(event_teams.values()),
            transactions=txs_final,
            metrics_by_team=effective_metrics,
            judge_rulings=rulings,
        )
        winner_id = ordered_tuple[0]
        for row in ranked:
            if row.team_id == winner_id:
                return row
        raise NotFoundError(f"Winning team '{winner_id}' not found in event '{event_id}'.")
