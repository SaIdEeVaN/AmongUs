"""Integration tests for centralized points ledger, RBAC, concurrency, and reconciliation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationFailedError,
)
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.db import DatabaseManager, create_db_engine
from amongus_m6.domain.enums import LedgerSourceSystem, ScoringEventType
from amongus_m6.services import AuditService, LedgerService

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 27, 13, 0, 0, tzinfo=UTC)

_MEMBER1_SVC = AuthPrincipal(subject_id="member-1-svc", role=PrincipalRole.SERVICE_INTERNAL)
_MEMBER2_SVC = AuthPrincipal(subject_id="member-2-svc", role=PrincipalRole.SERVICE_INTERNAL)
_MEMBER3_SVC = AuthPrincipal(subject_id="member-3-svc", role=PrincipalRole.SERVICE_INTERNAL)
_JUDGE = AuthPrincipal(subject_id="judge-1", role=PrincipalRole.JUDGE)
_ADMIN = AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN)
_TEAM = AuthPrincipal(subject_id="team-01", role=PrincipalRole.TEAM_CREWMATE, team_id="team-01")
_MOD = AuthPrincipal(subject_id="mod-1", role=PrincipalRole.MODERATOR, zone_id="zone-1")
_PROJECTOR = AuthPrincipal(subject_id="proj-1", role=PrincipalRole.READONLY_PROJECTOR)


def _open_ledger(db_path: Path) -> tuple[DatabaseManager, LedgerService, FixedClock]:
    db_url = f"sqlite:///{db_path}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    db = DatabaseManager(create_db_engine(Settings(_env_file=None, database_url=db_url)))  # type: ignore[call-arg]
    clock = FixedClock(_T0)
    return db, LedgerService(db, clock), clock


def test_cross_member_ledger_operations_and_balance_reconciliation(tmp_path: Path) -> None:
    db_path = tmp_path / "central_ledger.db"
    db, ledger, clock = _open_ledger(db_path)
    try:
        ledger.charge_hint_token(
            principal=_MEMBER1_SVC,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            idempotency_key="hint-r1-t01",
        )
        clock.advance(timedelta(seconds=5))
        ledger.charge_hint_token(
            principal=_MEMBER1_SVC,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            idempotency_key="hint-free-r1-t01",
            is_moderator_free_hint=True,
        )
        clock.advance(timedelta(seconds=5))
        ledger.charge_smear_tip(
            principal=_MEMBER3_SVC,
            event_id="evt-2026",
            round_id="round-2",
            team_id="team-01",
            idempotency_key="smear-r2-t01",
        )
        clock.advance(timedelta(seconds=5))
        ledger.apply_reactor_unfixed_penalty(
            principal=_MEMBER2_SVC,
            event_id="evt-2026",
            round_id="round-3",
            team_id="team-01",
            sabotage_id="sab-reactor-1",
            idempotency_key="react-pen-r3-t01",
        )
        clock.advance(timedelta(seconds=5))
        ledger.award_reactor_first_three_bonus(
            principal=_MEMBER2_SVC,
            event_id="evt-2026",
            round_id="round-4",
            team_id="team-01",
            sabotage_id="sab-reactor-2",
            idempotency_key="react-bon-r4-t01",
        )
        clock.advance(timedelta(seconds=5))
        ledger.apply_cheating_sanction(
            principal=_MEMBER1_SVC,
            event_id="evt-2026",
            round_id="round-4",
            team_id="team-01",
            reason="Verified unauthorized AI extension warning escalation",
            idempotency_key="sanction-r4-t01",
        )
        clock.advance(timedelta(seconds=5))
        ledger.post_manual_adjustment(
            principal=_JUDGE,
            event_id="evt-2026",
            round_id="round-5",
            team_id="team-01",
            points_delta=Decimal("12.50"),
            reason="Compensation for verified infra hiccup",
            idempotency_key="manual-r5-t01",
        )
        clock.advance(timedelta(seconds=5))
        ledger.award_strategy_score(
            principal=_JUDGE,
            event_id="evt-2026",
            team_id="team-01",
            points=Decimal("6.50"),
            reason="Strong cross-module debugging strategy",
            idempotency_key="strategy-t01-1",
        )

        # -5 + 0 - 15 - 10 + 10 - 20 + 12.50 + 6.50 = -21.00
        expected = Decimal("-21.00")
        assert ledger.get_team_balance(event_id="evt-2026", team_id="team-01") == expected

        rec = ledger.reconcile_team_balance(event_id="evt-2026", team_id="team-01")
        assert rec.reconciled is True
        assert rec.transaction_count == 8
        assert rec.total_points == expected
        assert rec.strategy_points_total == Decimal("6.50")
        assert rec.orphaned_reversals == ()

        with db.read_session() as session:
            chain = AuditService.verify_chain(session, event_id="evt-2026")
            assert chain.valid is True
            assert chain.event_count == 8
    finally:
        db.dispose()

    # Verify history recovery after restart (new engine + new service).
    reopened = DatabaseManager(
        create_db_engine(Settings(_env_file=None, database_url=f"sqlite:///{db_path}"))  # type: ignore[call-arg]
    )
    try:
        reopened_ledger = LedgerService(reopened, FixedClock(_T0))
        history = reopened_ledger.list_team_history(event_id="evt-2026", team_id="team-01")
        assert len(history) == 8
        assert reopened_ledger.get_team_balance(event_id="evt-2026", team_id="team-01") == Decimal(
            "-21.00"
        )
    finally:
        reopened.dispose()


def test_rbac_enforcement_for_manual_and_privileged_operations(tmp_path: Path) -> None:
    db, ledger, _ = _open_ledger(tmp_path / "rbac.db")
    try:
        for unauthorized in (_TEAM, _MOD, _PROJECTOR):
            with pytest.raises(ForbiddenError):
                ledger.post_manual_adjustment(
                    principal=unauthorized,
                    event_id="evt-2026",
                    round_id="round-1",
                    team_id="team-01",
                    points_delta=Decimal("5.00"),
                    reason="Should fail RBAC",
                    idempotency_key=f"rbac-man-{unauthorized.subject_id}",
                )
            with pytest.raises(ForbiddenError):
                ledger.award_strategy_score(
                    principal=unauthorized,
                    event_id="evt-2026",
                    team_id="team-01",
                    points=Decimal("5.00"),
                    reason="Should fail RBAC",
                    idempotency_key=f"rbac-str-{unauthorized.subject_id}",
                )
            with pytest.raises(ForbiddenError):
                ledger.void_role_leak_points(
                    principal=unauthorized,
                    event_id="evt-2026",
                    team_id="team-01",
                    scope="game",
                    reason="Should fail RBAC",
                    idempotency_key=f"rbac-void-{unauthorized.subject_id}",
                )

        # Judge cannot perform admin-only role-leak voiding.
        with pytest.raises(ForbiddenError):
            ledger.void_role_leak_points(
                principal=_JUDGE,
                event_id="evt-2026",
                team_id="team-01",
                scope="game",
                reason="Admin required",
                idempotency_key="rbac-judge-void",
            )

        # Direct reversal/void through post_transaction must use dedicated methods.
        with pytest.raises(ValidationFailedError):
            ledger.post_transaction(
                principal=_JUDGE,
                event_id="evt-2026",
                team_id="team-01",
                round_id="round-1",
                event_type=ScoringEventType.REVERSAL,
                source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
                points_delta=Decimal("-5.00"),
                reason="Bypass attempt",
                idempotency_key="bypass-rev-001",
            )
    finally:
        db.dispose()


def test_idempotency_returns_existing_and_rejects_payload_mismatch(tmp_path: Path) -> None:
    db, ledger, _ = _open_ledger(tmp_path / "idem.db")
    try:
        tx1 = ledger.charge_hint_token(
            principal=_MEMBER1_SVC,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            idempotency_key="hint-same-key",
        )
        tx2 = ledger.charge_hint_token(
            principal=_MEMBER1_SVC,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-01",
            idempotency_key="hint-same-key",
        )
        assert tx1.transaction_id == tx2.transaction_id
        assert ledger.get_team_balance(event_id="evt-2026", team_id="team-01") == Decimal("-5.00")

        with pytest.raises(ConflictError, match="different payload"):
            ledger.charge_smear_tip(
                principal=_MEMBER3_SVC,
                event_id="evt-2026",
                round_id="round-1",
                team_id="team-01",
                idempotency_key="hint-same-key",
            )
    finally:
        db.dispose()


def test_reversal_and_role_leak_voiding_never_mutate_or_double_apply(tmp_path: Path) -> None:
    db, ledger, clock = _open_ledger(tmp_path / "void.db")
    try:
        tx_sab = ledger.post_transaction(
            principal=_MEMBER2_SVC,
            event_id="evt-2026",
            team_id="team-02",
            round_id="round-2",
            event_type=ScoringEventType.IMPOSTOR_SABOTAGE,
            source_system=LedgerSourceSystem.MEMBER_6_SCORING,
            points_delta=Decimal("18.00"),
            reason="Round 2 major sabotage",
            idempotency_key="imp-sab-r2-t02",
        )
        clock.advance(timedelta(seconds=1))
        tx_hint = ledger.charge_hint_token(
            principal=_MEMBER1_SVC,
            event_id="evt-2026",
            round_id="round-2",
            team_id="team-02",
            idempotency_key="hint-r2-t02",
        )
        clock.advance(timedelta(seconds=1))
        tx_manual = ledger.post_manual_adjustment(
            principal=_JUDGE,
            event_id="evt-2026",
            round_id="round-2",
            team_id="team-02",
            points_delta=Decimal("4.00"),
            reason="Minor clerical fix",
            idempotency_key="man-r2-t02",
        )

        # Compensating reversal on manual adjustment
        rev = ledger.reverse_transaction(
            principal=_JUDGE,
            event_id="evt-2026",
            target_transaction_id=tx_manual.transaction_id,
            reason="Clerical fix was applied twice",
            idempotency_key="rev-man-r2-t02",
        )
        assert rev.points_delta == Decimal("-4.00")
        assert rev.reverses_transaction_id == tx_manual.transaction_id

        # Retrying same reversal idempotently returns the same reversal tx
        rev_retry = ledger.reverse_transaction(
            principal=_JUDGE,
            event_id="evt-2026",
            target_transaction_id=tx_manual.transaction_id,
            reason="Clerical fix was applied twice",
            idempotency_key="rev-man-r2-t02",
        )
        assert rev_retry.transaction_id == rev.transaction_id

        # Second reversal with a NEW key must fail
        with pytest.raises(ConflictError, match="already been reversed"):
            ledger.reverse_transaction(
                principal=_JUDGE,
                event_id="evt-2026",
                target_transaction_id=tx_manual.transaction_id,
                reason="Attempting double reversal",
                idempotency_key="rev-man-r2-t02-dup",
            )

        with pytest.raises(NotFoundError):
            ledger.reverse_transaction(
                principal=_JUDGE,
                event_id="evt-2026",
                target_transaction_id="tx-nonexistent",
                reason="Missing target",
                idempotency_key="rev-missing-001",
            )

        # Role-leak void reverses ONLY role-based IMPOSTOR_SABOTAGE (-18.00), keeps hint (-5.00).
        voided = ledger.void_role_leak_points(
            principal=_ADMIN,
            event_id="evt-2026",
            team_id="team-02",
            scope="round",
            round_id="round-2",
            reason="Confirmed role leak in zone 1",
            idempotency_key="void-r2-t02",
        )
        assert len(voided) == 1
        assert voided[0].reverses_transaction_id == tx_sab.transaction_id
        assert voided[0].points_delta == Decimal("-18.00")

        # Re-running void is idempotent (creates zero additional entries).
        voided_again = ledger.void_role_leak_points(
            principal=_ADMIN,
            event_id="evt-2026",
            team_id="team-02",
            scope="round",
            round_id="round-2",
            reason="Confirmed role leak in zone 1",
            idempotency_key="void-r2-t02-second",
        )
        assert voided_again == ()

        assert ledger.get_team_balance(event_id="evt-2026", team_id="team-02") == Decimal("-5.00")
        rec = ledger.reconcile_team_balance(event_id="evt-2026", team_id="team-02")
        assert rec.reconciled is True
        # Original hint tx still intact in recoverable history.
        assert any(
            tx.transaction_id == tx_hint.transaction_id
            for tx in ledger.list_team_history(event_id="evt-2026", team_id="team-02")
        )
    finally:
        db.dispose()


def test_concurrent_strategy_cap_duplicate_burst_and_mixed_updates(tmp_path: Path) -> None:
    db, ledger, _ = _open_ledger(tmp_path / "concurrent_ledger.db")
    try:
        # 1) Five judges concurrently award 4.00 strategy points each -> max 2 succeed (8.00).
        def _award(idx: int) -> bool:
            try:
                ledger.award_strategy_score(
                    principal=_JUDGE,
                    event_id="evt-2026",
                    team_id="team-cap",
                    points=Decimal("4.00"),
                    reason=f"Concurrent judge strategy award #{idx}",
                    idempotency_key=f"strat-conc-{idx:02d}",
                )
                return True
            except ConflictError:
                return False

        with ThreadPoolExecutor(max_workers=5) as pool:
            outcomes = list(pool.map(_award, range(5)))

        assert outcomes.count(True) == 2
        assert outcomes.count(False) == 3
        rec_cap = ledger.reconcile_team_balance(event_id="evt-2026", team_id="team-cap")
        assert rec_cap.strategy_points_total == Decimal("8.00")
        assert rec_cap.reconciled is True

        # 2) Ten concurrent retries with the exact same idempotency key apply ONLY ONCE.
        def _dup_hint(_: int) -> str:
            tx = ledger.charge_hint_token(
                principal=_MEMBER1_SVC,
                event_id="evt-2026",
                round_id="round-1",
                team_id="team-dup",
                idempotency_key="hint-burst-same-key",
            )
            return tx.transaction_id

        with ThreadPoolExecutor(max_workers=10) as pool:
            tx_ids = set(pool.map(_dup_hint, range(10)))

        assert len(tx_ids) == 1
        assert ledger.get_team_balance(event_id="evt-2026", team_id="team-dup") == Decimal("-5.00")

        # 3) Mixed concurrent additions (+10) and deductions (-5) stay consistent.
        def _mixed(idx: int) -> None:
            if idx % 2 == 0:
                ledger.award_reactor_first_three_bonus(
                    principal=_MEMBER2_SVC,
                    event_id="evt-2026",
                    round_id="round-3",
                    team_id="team-mix",
                    sabotage_id=f"sab-{idx:02d}",
                    idempotency_key=f"mix-add-{idx:02d}",
                )
            else:
                ledger.charge_hint_token(
                    principal=_MEMBER1_SVC,
                    event_id="evt-2026",
                    round_id="round-3",
                    team_id="team-mix",
                    idempotency_key=f"mix-sub-{idx:02d}",
                )

        with ThreadPoolExecutor(max_workers=10) as pool:
            list(pool.map(_mixed, range(20)))  # 10 x (+10) + 10 x (-5) = +50.00

        rec_mix = ledger.reconcile_team_balance(event_id="evt-2026", team_id="team-mix")
        assert rec_mix.reconciled is True
        assert rec_mix.transaction_count == 20
        assert rec_mix.total_points == Decimal("50.00")

        with db.read_session() as session:
            chain = AuditService.verify_chain(session, event_id="evt-2026")
            assert chain.valid is True
            assert chain.event_count == 23  # 2 strategy + 1 burst hint + 20 mixed
    finally:
        db.dispose()
