"""Dedicated benchmark app factory seeding 75 teams / 150 users (NO production changes).

Runs as a standalone uvicorn target strictly for Phase 15 load testing:
  uvicorn load_tests.bench_server:app --host 127.0.0.1 --port <port>
"""

from __future__ import annotations

import hashlib
import os
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

from alembic import command
from alembic.config import Config

from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import BugMetadata, GameRound, ScoreTransaction, Team
from amongus_m6.domain.enums import (
    BugKind,
    LedgerSourceSystem,
    OrbitMartModule,
    RoundPhase,
    ScoringEventType,
    SkillTier,
    TeamRole,
    TeamStatus,
)
from amongus_m6.integrations.ports import TestManifest
from amongus_m6.main import create_app
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository

if TYPE_CHECKING:
    from fastapi import FastAPI

EVENT_ID = "evt-load-15"
ROUND_ID = "round-2"
TEAM_COUNT = 75
ZONES = ("zone-1", "zone-2", "zone-3", "zone-4", "zone-5")
ALLOWLIST = ("orbit_mart/billing.py",)


def _build_bench_app() -> FastAPI:
    work_dir = Path(os.environ.get("BENCH_WORK_DIR", "./data/bench"))
    work_dir.mkdir(parents=True, exist_ok=True)
    db_file = work_dir / "bench.db"
    db_url = f"sqlite:///{db_file}"

    # Ensure schema is migrated once (safe across restarts; existing data preserved).
    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "migrations")
    )
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    upload_limit = int(os.environ.get("BENCH_UPLOAD_LIMIT", "100"))
    api_limit = int(os.environ.get("BENCH_API_LIMIT", "2000"))
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env="testing",
        log_level="WARNING",
        log_format="json",
        database_url=db_url,
        staging_dir=str(work_dir / "staging"),
        rate_limit_enabled=True,
        rate_limit_window_seconds=60,
        api_rate_limit_per_window=api_limit,
        upload_rate_limit_per_window=upload_limit,
        max_queue_depth=500,
    )
    container = build_container(cfg)
    identity = container.member_1_identity
    now = datetime.now(UTC)

    # Seed 5 zones x 15 teams = 75 teams, 2 authenticated tokens per team = 150 users.
    for idx in range(TEAM_COUNT):
        team_id = f"team-{idx + 1:02d}"
        zone_id = ZONES[idx % len(ZONES)]
        mod_in_zone = idx % 15
        if mod_in_zone < 3:
            role = TeamRole.IMPOSTOR
            p_role = PrincipalRole.TEAM_IMPOSTOR
        elif mod_in_zone == 3:
            role = TeamRole.DETECTIVE
            p_role = PrincipalRole.TEAM_DETECTIVE
        else:
            role = TeamRole.CREWMATE
            p_role = PrincipalRole.TEAM_CREWMATE

        identity.register_team(
            Team(
                team_id=team_id,
                event_id=EVENT_ID,
                zone_id=zone_id,
                team_code=f"T{idx + 1:03d}",
                team_name=f"Team {idx + 1:02d}",
                skill_tier=SkillTier.ADVANCED if mod_in_zone < 4 else SkillTier.INTERMEDIATE,
                role=role,
                status=TeamStatus.ACTIVE,
                registered_at_utc=now - timedelta(hours=1),
            )
        )
        for member in (1, 2):
            identity.register_session(
                f"tok-{team_id}-m{member}",
                AuthPrincipal(
                    subject_id=f"{team_id}-m{member}",
                    role=p_role,
                    team_id=team_id,
                    zone_id=zone_id,
                ),
            )

    identity.register_session(
        "tok-admin", AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN)
    )
    identity.register_session(
        "tok-judge", AuthPrincipal(subject_id="judge-1", role=PrincipalRole.JUDGE)
    )
    for zone_id in ZONES:
        identity.register_session(
            f"tok-mod-{zone_id}",
            AuthPrincipal(subject_id=f"mod-{zone_id}", role=PrincipalRole.MODERATOR, zone_id=zone_id),
        )

    # round-2 accepts uploads (ACTIVE_CODING); round-3 accepts ballots (VOTING).
    container.member_2_round.register_round(
        GameRound(
            round_id=ROUND_ID,
            event_id=EVENT_ID,
            round_number=2,
            title="Hidden Sabotage",
            phase=RoundPhase.ACTIVE_CODING,
            started_at_utc=now - timedelta(minutes=10),
            hard_stop_at_utc=now + timedelta(minutes=15),
            voting_open_at_utc=now + timedelta(minutes=18),
            voting_close_at_utc=now + timedelta(minutes=25),
            round_end_at_utc=now + timedelta(minutes=30),
        )
    )
    container.member_2_round.register_round(
        GameRound(
            round_id="round-3",
            event_id=EVENT_ID,
            round_number=3,
            title="Suspicion Rising",
            phase=RoundPhase.VOTING,
            started_at_utc=now - timedelta(minutes=27),
            hard_stop_at_utc=now - timedelta(minutes=5),
            voting_open_at_utc=now - timedelta(minutes=1),
            voting_close_at_utc=now + timedelta(minutes=15),
            round_end_at_utc=now + timedelta(minutes=20),
        )
    )

    manifest_sha = hashlib.sha256(b"bench-manifest").hexdigest()
    container.member_5_manifest.register_manifest(
        TestManifest(
            manifest_version="1.0-bench",
            round_id=ROUND_ID,
            sha256=manifest_sha,
            modules=(OrbitMartModule.BILLING,),
            allowlist_paths=ALLOWLIST,
            visible_test_ids=("tests/test_vis.py::test_ok",),
            hidden_test_ids=("tests/test_hid.py::test_fix",),
            bugs=(
                BugMetadata(
                    bug_id="bug-bench-1",
                    round_id=ROUND_ID,
                    module_id=OrbitMartModule.BILLING,
                    bug_kind=BugKind.ORGANIC,
                    severity=2,
                    hidden_test_ids=("tests/test_hid.py::test_fix",),
                    title="Bench organic bug",
                    manifest_sha256=manifest_sha,
                ),
            ),
        )
    )

    # Seed realistic baseline ledger transactions (75 teams x 8 tx = 600 rows) only once.
    seed_marker = work_dir / ".seeded"
    if not seed_marker.exists():
        t0 = time.monotonic()
        with container.db.write_transaction() as session:
            repo = ScoreLedgerRepository(session)
            for idx in range(TEAM_COUNT):
                tid = f"team-{idx + 1:02d}"
                for seq in range(8):
                    tx_id = f"tx-seed-{idx + 1:02d}-{seq}"
                    repo.append(
                        ScoreTransaction(
                            transaction_id=tx_id,
                            event_id=EVENT_ID,
                            round_id="round-1" if seq < 4 else ROUND_ID,
                            team_id=tid,
                            event_type=ScoringEventType.ORGANIC_BUG_FIX,
                            source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                            points_delta=Decimal("10.00"),
                            reason="Seeded benchmark baseline score",
                            actor_id="bench-seed",
                            idempotency_key=f"idem-{tx_id}",
                            created_at_utc=now - timedelta(minutes=10 - seq),
                        )
                    )
        seed_marker.write_text(f"{time.monotonic() - t0:.4f}\n", encoding="utf-8")

    return create_app(cfg, container=container)


app = _build_bench_app()
