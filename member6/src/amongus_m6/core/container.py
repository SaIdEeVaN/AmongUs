"""Composition root / dependency injection container for Among Us Live (Member 6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from amongus_m6.core.clock import Clock, SystemClock
from amongus_m6.core.config import Settings, get_settings
from amongus_m6.core.logging import get_logger
from amongus_m6.db.session import (
    DatabaseManager,
    create_db_engine,
    create_session_factory,
    ping_database,
)
from amongus_m6.integrations.mocks import (
    MockAdminConsoleContractAdapter,
    MockIdentityAndTeamAdapter,
    MockRoundLifecycleAdapter,
    MockSabotageEventsAdapter,
    MockSubmissionPackageAdapter,
    MockTeamPortalContractAdapter,
    MockTestManifestAdapter,
)
from amongus_m6.queue.db_queue import DbQueueAdapter
from amongus_m6.sandbox.port import DisabledSandboxAdapter, SandboxRunnerPort
from amongus_m6.sandbox.staging import SubmissionArchiveStore
from amongus_m6.services.admin_service import AdminService
from amongus_m6.services.audit_service import AuditService
from amongus_m6.services.ledger_service import LedgerService
from amongus_m6.services.prize_service import PrizeService
from amongus_m6.services.ranking_service import RankingService
from amongus_m6.services.submission_service import SubmissionService
from amongus_m6.services.voting_service import VotingService

if TYPE_CHECKING:
    from sqlalchemy import Engine
    from sqlalchemy.orm import Session, sessionmaker

    from amongus_m6.integrations.ports import (
        AdminConsoleContractPort,
        IdentityAndTeamPort,
        RoundLifecyclePort,
        SabotageEventsPort,
        SubmissionPackagePort,
        TeamPortalContractPort,
        TestManifestPort,
    )
    from amongus_m6.queue.port import QueuePort

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DependencyCheck:
    """Single dependency readiness check result (safe for external exposure)."""

    name: str
    status: Literal["ok", "disabled", "unavailable"]
    required: bool


@dataclass(slots=True)
class AppContainer:
    """Holds initialized infrastructure dependencies and replaceable adapter ports."""

    settings: Settings
    clock: Clock
    db: DatabaseManager
    db_engine: Engine
    session_factory: sessionmaker[Session]
    audit: AuditService
    ledger: LedgerService
    archive_store: SubmissionArchiveStore
    submissions: SubmissionService
    voting: VotingService
    rankings: RankingService
    prizes: PrizeService
    admin: AdminService
    queue: QueuePort
    sandbox: SandboxRunnerPort
    member_1_identity: IdentityAndTeamPort
    member_2_round: RoundLifecyclePort
    member_3_sabotage: SabotageEventsPort
    member_4_submission: SubmissionPackagePort
    member_5_manifest: TestManifestPort
    member_7_portal: TeamPortalContractPort
    member_8_admin: AdminConsoleContractPort

    def check_readiness(self) -> tuple[bool, list[DependencyCheck]]:
        """Evaluate required and optional readiness checks without leaking internals."""
        checks: list[DependencyCheck] = []

        try:
            db_ok = ping_database(self.db_engine)
        except Exception as exc:
            logger.error("readiness_db_check_failed", error_class=type(exc).__name__)
            db_ok = False
        checks.append(
            DependencyCheck(
                name="database",
                status="ok" if db_ok else "unavailable",
                required=True,
            )
        )

        try:
            queue_health = self.queue.health_check()
            queue_ok = queue_health.reachable
        except Exception as exc:
            logger.error("readiness_queue_check_failed", error_class=type(exc).__name__)
            queue_ok = False
        checks.append(
            DependencyCheck(
                name="queue",
                status="ok" if queue_ok else "unavailable",
                required=True,
            )
        )

        sandbox_health = self.sandbox.health_check()
        sandbox_status: Literal["ok", "disabled", "unavailable"]
        if not sandbox_health.enabled:
            sandbox_status = "disabled"
            sandbox_required = False
        else:
            sandbox_status = "ok" if sandbox_health.reachable else "unavailable"
            sandbox_required = True
        checks.append(
            DependencyCheck(
                name="sandbox",
                status=sandbox_status,
                required=sandbox_required,
            )
        )

        ready = all(check.status == "ok" for check in checks if check.required)
        return ready, checks

    def dispose(self) -> None:
        """Release pooled infrastructure resources during graceful shutdown."""
        self.db_engine.dispose()


def _ensure_adapter_supported(adapter_name: str, mode: str) -> None:
    if mode != "mock":
        raise NotImplementedError(
            f"{adapter_name} adapter mode '{mode}' is not implemented in Phase 1. "
            "Use 'mock' until cross-member contracts are signed off."
        )


def build_container(
    settings: Settings | None = None,
    *,
    clock: Clock | None = None,
    sandbox: SandboxRunnerPort | None = None,
    queue: QueuePort | None = None,
) -> AppContainer:
    """Wire application dependencies according to settings."""
    cfg = settings or get_settings()

    for name, mode in (
        ("member_1_adapter", cfg.member_1_adapter),
        ("member_2_adapter", cfg.member_2_adapter),
        ("member_3_adapter", cfg.member_3_adapter),
        ("member_4_adapter", cfg.member_4_adapter),
        ("member_5_adapter", cfg.member_5_adapter),
        ("member_7_adapter", cfg.member_7_adapter),
        ("member_8_adapter", cfg.member_8_adapter),
    ):
        _ensure_adapter_supported(name, mode)

    if cfg.sandbox_enabled and sandbox is None:
        raise NotImplementedError(
            "Docker sandbox runner is scheduled for Phase 2. Keep SANDBOX_ENABLED=false in Phase 1."
        )

    if cfg.queue_backend == "redis" and queue is None:
        raise NotImplementedError(
            "Redis Streams queue adapter is scheduled for Phase 2+. "
            "Keep QUEUE_BACKEND=db in Phase 1."
        )

    clock_impl = clock or SystemClock()
    engine = create_db_engine(cfg)
    session_factory = create_session_factory(engine)
    db_manager = DatabaseManager(
        engine, session_factory=session_factory, schema=cfg.database_schema
    )
    audit_service = AuditService()
    ledger_service = LedgerService(db_manager, clock_impl)
    archive_store = SubmissionArchiveStore(cfg.staging_dir)
    member_1_identity = MockIdentityAndTeamAdapter()
    member_2_round = MockRoundLifecycleAdapter()
    member_3_sabotage = MockSabotageEventsAdapter()
    member_4_submission = MockSubmissionPackageAdapter()
    member_5_manifest = MockTestManifestAdapter()
    submission_service = SubmissionService(
        settings=cfg,
        db=db_manager,
        clock=clock_impl,
        archive_store=archive_store,
        identity_port=member_1_identity,
        round_port=member_2_round,
        manifest_port=member_5_manifest,
    )
    voting_service = VotingService(
        db=db_manager,
        clock=clock_impl,
        identity_port=member_1_identity,
        round_port=member_2_round,
        sabotage_port=member_3_sabotage,
    )
    ranking_service = RankingService(
        db=db_manager,
        identity_port=member_1_identity,
        round_port=member_2_round,
    )
    prize_service = PrizeService(
        db=db_manager,
        clock=clock_impl,
        identity_port=member_1_identity,
        round_port=member_2_round,
    )
    admin_service = AdminService(
        db=db_manager,
        clock=clock_impl,
        identity_port=member_1_identity,
        round_port=member_2_round,
    )

    return AppContainer(
        settings=cfg,
        clock=clock_impl,
        db=db_manager,
        db_engine=engine,
        session_factory=session_factory,
        audit=audit_service,
        ledger=ledger_service,
        archive_store=archive_store,
        submissions=submission_service,
        voting=voting_service,
        rankings=ranking_service,
        prizes=prize_service,
        admin=admin_service,
        queue=queue
        or DbQueueAdapter(
            db_manager,
            backend_name=cfg.queue_backend,
            max_queue_depth=cfg.max_queue_depth,
        ),
        sandbox=sandbox or DisabledSandboxAdapter(),
        member_1_identity=member_1_identity,
        member_2_round=member_2_round,
        member_3_sabotage=member_3_sabotage,
        member_4_submission=member_4_submission,
        member_5_manifest=member_5_manifest,
        member_7_portal=MockTeamPortalContractAdapter(),
        member_8_admin=MockAdminConsoleContractAdapter(),
    )
