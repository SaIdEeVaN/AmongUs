"""Leaderboard and tie-break service reading dynamically from the immutable points ledger."""

from __future__ import annotations

from typing import TYPE_CHECKING

from amongus_m6.core.errors import ForbiddenError, UnauthorizedError
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.rankings import (
    ComputedTeamStanding,
    JudgeTieBreakRuling,
    PageSlice,
    TeamTieBreakMetrics,
    ZoneAggregationMethod,
    ZoneStanding,
    build_zone_leaderboard_from_rows,
    paginate_items,
    rank_teams_from_rows,
)
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.tie_break_repo import TieBreakRepository
from amongus_m6.services.metrics_service import load_event_tie_break_metrics

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from amongus_m6.db.session import DatabaseManager
    from amongus_m6.domain.contracts import Team
    from amongus_m6.integrations.ports import IdentityAndTeamPort, RoundLifecyclePort

_REVEALED_ROLES = frozenset({PrincipalRole.ADMIN, PrincipalRole.JUDGE})


class RankingService:
    """Computes live team, zone, and global rankings directly from `score_transactions`.

    Never caches stale totals, so reversals, role-leak voids, judge adjustments, and
    strategy scores automatically reflect on every recalculation.
    """

    def __init__(
        self,
        *,
        db: DatabaseManager,
        identity_port: IdentityAndTeamPort,
        round_port: RoundLifecyclePort | None = None,
    ) -> None:
        self._db = db
        self._identity = identity_port
        self._round_port = round_port

    def _authenticate(self, session_token: str | None) -> AuthPrincipal:
        if not session_token:
            raise UnauthorizedError("Authentication token is required.")
        principal = self._identity.verify_session(session_token)
        if principal is None:
            raise UnauthorizedError("Invalid or expired session token.")
        return principal

    def compute_team_leaderboard(
        self,
        *,
        event_id: str,
        teams: Sequence[Team],
        zone_id: str | None = None,
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        judge_rulings: Sequence[JudgeTieBreakRuling] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[tuple[ComputedTeamStanding, ...], PageSlice]:
        """Compute paginated global or single-zone team standings from immutable ledger rows."""
        with self._db.read_session() as session:
            ledger_repo = ScoreLedgerRepository(session)
            if metrics_by_team is None:
                txs = ledger_repo.list_event_transactions(event_id=event_id)
                score_rows = tuple(
                    (tx.transaction_id, tx.team_id, tx.round_id, tx.points_delta) for tx in txs
                )
                effective_metrics: Mapping[str, TeamTieBreakMetrics] = load_event_tie_break_metrics(
                    session,
                    event_id=event_id,
                    teams=teams,
                    round_port=self._round_port,
                    transactions=txs,
                )
            else:
                score_rows = ledger_repo.list_event_score_rows(event_id=event_id)
                effective_metrics = metrics_by_team
            effective_rulings = (
                TieBreakRepository(session).list_event_rulings(event_id=event_id)
                if judge_rulings is None
                else judge_rulings
            )
        ranked = rank_teams_from_rows(
            teams=teams,
            score_rows=score_rows,
            metrics_by_team=effective_metrics,
            judge_rulings=effective_rulings,
            zone_id=zone_id,
        )
        return paginate_items(ranked, page=page, page_size=page_size)

    def get_revealed_team_leaderboard(
        self,
        *,
        session_token: str | None,
        event_id: str,
        teams: Sequence[Team],
        zone_id: str | None = None,
        metrics_by_team: Mapping[str, TeamTieBreakMetrics] | None = None,
        judge_rulings: Sequence[JudgeTieBreakRuling] | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[tuple[ComputedTeamStanding, ...], PageSlice]:
        """Finale-only revealed leaderboard guarded strictly by Admin/Judge RBAC."""
        principal = self._authenticate(session_token)
        if principal.role not in _REVEALED_ROLES:
            raise ForbiddenError("Admin or Judge role required for revealed leaderboard.")
        return self.compute_team_leaderboard(
            event_id=event_id,
            teams=teams,
            zone_id=zone_id,
            metrics_by_team=metrics_by_team,
            judge_rulings=judge_rulings,
            page=page,
            page_size=page_size,
        )

    def compute_zone_leaderboard(
        self,
        *,
        event_id: str,
        teams: Sequence[Team],
        aggregation_method: ZoneAggregationMethod = "sum",
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[tuple[ZoneStanding, ...], PageSlice]:
        """Compute paginated zone standings dynamically from immutable ledger rows."""
        with self._db.read_session() as session:
            score_rows = ScoreLedgerRepository(session).list_event_score_rows(event_id=event_id)
        ranked = build_zone_leaderboard_from_rows(
            teams=teams,
            score_rows=score_rows,
            aggregation_method=aggregation_method,
        )
        return paginate_items(ranked, page=page, page_size=page_size)
