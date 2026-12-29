"""Integration tests for live paginated leaderboards, recalculation, and RBAC."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from amongus_m6.core.clock import FixedClock
from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import Team
from amongus_m6.domain.enums import SkillTier, TeamRole, TeamStatus
from amongus_m6.integrations.mocks import MockIdentityAndTeamAdapter
from amongus_m6.main import create_app

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_T0 = datetime(2026, 12, 28, 12, 0, 0, tzinfo=UTC)


def test_leaderboards_recalculate_after_corrections_paginate_and_hide_roles(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{tmp_path / 'rank.db'}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    built = build_container(
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="testing",
            database_url=db_url,
            staging_dir=str(tmp_path / "staging"),
        ),
        clock=FixedClock(_T0),
    )
    assert isinstance(built.member_1_identity, MockIdentityAndTeamAdapter)
    for tid, zone, role in (
        ("team-a", "zone-1", TeamRole.CREWMATE),
        ("team-b", "zone-1", TeamRole.IMPOSTOR),
        ("team-c", "zone-2", TeamRole.DETECTIVE),
    ):
        built.member_1_identity.register_team(
            Team(
                team_id=tid,
                event_id="evt-2026",
                zone_id=zone,
                team_code=tid.upper(),
                team_name=tid,
                skill_tier=SkillTier.ADVANCED,
                role=role,
                status=TeamStatus.ACTIVE,
                registered_at_utc=_T0,
            )
        )
    built.member_1_identity.register_session(
        "tok-admin", AuthPrincipal(subject_id="adm-1", role=PrincipalRole.ADMIN)
    )
    built.member_1_identity.register_session(
        "tok-proj", AuthPrincipal(subject_id="proj-1", role=PrincipalRole.READONLY_PROJECTOR)
    )

    judge = AuthPrincipal(subject_id="judge-1", role=PrincipalRole.JUDGE)
    try:
        tx_a = built.ledger.post_manual_adjustment(
            principal=judge,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-a",
            points_delta=Decimal("50.00"),
            reason="Initial verified award for team-a",
            idempotency_key="rank-init-a",
        )
        built.ledger.post_manual_adjustment(
            principal=judge,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-b",
            points_delta=Decimal("30.00"),
            reason="Initial verified award for team-b",
            idempotency_key="rank-init-b",
        )
        built.ledger.post_manual_adjustment(
            principal=judge,
            event_id="evt-2026",
            round_id="round-1",
            team_id="team-c",
            points_delta=Decimal("40.00"),
            reason="Initial verified award for team-c",
            idempotency_key="rank-init-c",
        )

        with TestClient(create_app(container=built)) as client:
            # Global paginated anti-spoiler leaderboard: page 1 (2 items) -> team-a, team-c
            p1 = client.get("/api/v1/leaderboards/teams?event_id=evt-2026&page=1&page_size=2")
            assert p1.status_code == 200
            body1 = p1.json()
            assert body1["total"] == 3 and body1["has_next"] is True
            assert [i["team_id"] for i in body1["items"]] == ["team-a", "team-c"]
            # Anti-spoiler: NO role field anywhere in public payload!
            assert "role" not in p1.text and "impostor" not in p1.text.lower()

            # Zone leaderboard (sum: zone-1 = 80, zone-2 = 40; average: zone-1 = 40, zone-2 = 40)
            zs = client.get("/api/v1/leaderboards/zones?event_id=evt-2026&aggregation=sum")
            assert zs.status_code == 200
            assert zs.json()["items"][0]["zone_id"] == "zone-1"
            assert zs.json()["items"][0]["aggregate_points"] == "80.00"

            # Reverse team-a's 50.00 -> rankings recalculate immediately! (c=40, b=30, a=0)
            built.ledger.reverse_transaction(
                principal=judge,
                event_id="evt-2026",
                target_transaction_id=tx_a.transaction_id,
                reason="Authorized reversal correcting duplicate entry",
                idempotency_key="rank-rev-a",
            )
            after = client.get("/api/v1/leaderboards/teams?event_id=evt-2026")
            assert [i["team_id"] for i in after.json()["items"]] == ["team-c", "team-b", "team-a"]

            # Revealed leaderboard RBAC: 401 unauth, 403 projector, 200 admin.
            assert (
                client.get("/api/v1/leaderboards/teams/revealed?event_id=evt-2026").status_code
                == 401
            )
            assert (
                client.get(
                    "/api/v1/leaderboards/teams/revealed?event_id=evt-2026",
                    headers={"Authorization": "Bearer tok-proj"},
                ).status_code
                == 403
            )
            rev = client.get(
                "/api/v1/leaderboards/teams/revealed?event_id=evt-2026",
                headers={"Authorization": "Bearer tok-admin"},
            )
            assert rev.status_code == 200
            assert rev.json()["items"][0]["revealed_role"] == TeamRole.DETECTIVE.value
    finally:
        built.dispose()
