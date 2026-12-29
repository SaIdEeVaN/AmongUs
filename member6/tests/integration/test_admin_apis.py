"""Integration tests for Phase 13 admin APIs, staff RBAC, overrides, audit, and fallbacks."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import GameRound, Submission, Team, TestResult
from amongus_m6.domain.enums import (
    LedgerSourceSystem,
    RoundPhase,
    ScoringEventType,
    SkillTier,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
    TestOutcome,
    TestVisibility,
)
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.repositories.submission_repo import SubmissionRepository
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration

_NOW = datetime(2026, 12, 27, 15, 30, tzinfo=UTC)
_SHA = "b" * 64


def _seed_staff_and_zone(client: TestClient) -> dict[str, dict[str, str]]:
    container = client.app.state.container  # type: ignore[attr-defined]
    identity = container.member_1_identity

    tokens = {
        "admin": AuthPrincipal(subject_id="admin-1", role=PrincipalRole.ADMIN),
        "judge": AuthPrincipal(subject_id="judge-1", role=PrincipalRole.JUDGE),
        "mod_z1": AuthPrincipal(subject_id="mod-1", role=PrincipalRole.MODERATOR, zone_id="zone-1"),
        "mod_z2": AuthPrincipal(subject_id="mod-2", role=PrincipalRole.MODERATOR, zone_id="zone-2"),
        "team": AuthPrincipal(
            subject_id="team-1",
            role=PrincipalRole.TEAM_CREWMATE,
            team_id="team-1",
            zone_id="zone-1",
        ),
    }
    headers: dict[str, dict[str, str]] = {}
    for key, principal in tokens.items():
        tok = f"tok-{key}"
        identity.register_session(tok, principal)
        headers[key] = {"Authorization": f"Bearer {tok}"}

    for tid, status in (
        ("team-1", TeamStatus.ACTIVE),
        ("team-2", TeamStatus.ACTIVE),
        ("team-3", TeamStatus.ACTIVE),
        ("team-4", TeamStatus.GHOST),
    ):
        identity.register_team(
            Team(
                team_id=tid,
                event_id="evt-13",
                zone_id="zone-1",
                team_code=f"C-{tid}",
                team_name=f"Name {tid}",
                skill_tier=SkillTier.INTERMEDIATE,
                role=TeamRole.IMPOSTOR if tid == "team-3" else TeamRole.CREWMATE,
                status=status,
                registered_at_utc=_NOW,
                ejected_in_round=1 if status == TeamStatus.GHOST else None,
            )
        )

    container.member_2_round.register_round(
        GameRound(
            round_id="round-2",
            event_id="evt-13",
            round_number=2,
            title="Hidden Sabotage",
            phase=RoundPhase.VOTING,
            started_at_utc=_NOW - timedelta(minutes=28),
            hard_stop_at_utc=_NOW - timedelta(minutes=6),
            voting_open_at_utc=_NOW - timedelta(minutes=1),
            voting_close_at_utc=_NOW + timedelta(seconds=30),
            round_end_at_utc=_NOW + timedelta(minutes=2),
        )
    )
    return headers


def test_unauthorized_users_cannot_modify_scores_or_voting(client: TestClient) -> None:
    hdrs = _seed_staff_and_zone(client)

    adj_payload = {
        "event_id": "evt-13",
        "team_id": "team-1",
        "round_id": "round-2",
        "event_type": "manual_adjustment",
        "source_system": "member_8_judge_admin",
        "points_delta": "5.00",
        "reason": "Fix grading edge case",
        "idempotency_key": "adj-unauth-001",
    }
    assert client.post("/api/v1/ledger/transactions", json=adj_payload).status_code == 401
    assert (
        client.post(
            "/api/v1/ledger/transactions", json=adj_payload, headers=hdrs["team"]
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/ledger/transactions", json=adj_payload, headers=hdrs["mod_z1"]
        ).status_code
        == 403
    )

    strat_payload = {
        "event_id": "evt-13",
        "team_id": "team-1",
        "points": "4.00",
        "reason": "Creative misdirection",
        "idempotency_key": "strat-unauth-001",
    }
    assert client.post("/api/v1/judge/strategy-scores", json=strat_payload).status_code == 401
    assert (
        client.post(
            "/api/v1/judge/strategy-scores", json=strat_payload, headers=hdrs["team"]
        ).status_code
        == 403
    )

    ov_payload = {
        "submission_id": "sub-missing",
        "test_id": "tests/test_a.py::test_x",
        "override_outcome": "passed",
        "reason": "Verified flaky timeout",
        "idempotency_key": "ov-unauth-001",
    }
    assert client.post("/api/v1/judge/overrides/tests", json=ov_payload).status_code == 401
    assert (
        client.post(
            "/api/v1/judge/overrides/tests", json=ov_payload, headers=hdrs["mod_z1"]
        ).status_code
        == 403
    )

    void_payload = {
        "event_id": "evt-13",
        "team_id": "team-1",
        "scope": "game",
        "reason": "Confirmed role leak",
        "idempotency_key": "void-unauth-001",
    }
    assert client.post("/api/v1/admin/ledger/role-leak-void", json=void_payload).status_code == 401
    # Role-leak voiding is strictly Admin-only (Judge cannot invoke).
    assert (
        client.post(
            "/api/v1/admin/ledger/role-leak-void", json=void_payload, headers=hdrs["judge"]
        ).status_code
        == 403
    )

    assert client.get("/api/v1/admin/audit-events?event_id=evt-13").status_code == 401
    assert (
        client.get("/api/v1/admin/audit-events?event_id=evt-13", headers=hdrs["mod_z1"]).status_code
        == 403
    )

    forms_payload = {
        "event_id": "evt-13",
        "round_id": "round-2",
        "zone_id": "zone-1",
        "csv_text": "voter_team_id,suspect_team_id\nteam-1,Skip\n",
    }
    assert (
        client.post("/api/v1/admin/votes/import-forms-csv", json=forms_payload).status_code == 401
    )
    assert (
        client.post(
            "/api/v1/admin/votes/import-forms-csv", json=forms_payload, headers=hdrs["team"]
        ).status_code
        == 403
    )
    # Cross-zone moderator blocked.
    assert (
        client.post(
            "/api/v1/admin/votes/import-forms-csv", json=forms_payload, headers=hdrs["mod_z2"]
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/admin/votes/export.csv?event_id=evt-13&round_id=round-2&zone_id=zone-1",
            headers=hdrs["mod_z2"],
        ).status_code
        == 403
    )


def test_admin_ledger_strategy_void_and_flaky_override_flows(client: TestClient) -> None:
    hdrs = _seed_staff_and_zone(client)
    container = client.app.state.container  # type: ignore[attr-defined]

    # Seed one submission + 3 test result runs (run 2 is median-selected) + 2 ledger entries.
    with container.db.write_transaction() as session:
        sub_repo = SubmissionRepository(session)
        sub_repo.create_submission(
            Submission(
                submission_id="sub-13",
                event_id="evt-13",
                round_id="round-2",
                team_id="team-1",
                zone_id="zone-1",
                source=SubmissionSource.SHIP_CLI_MANUAL,
                status=SubmissionStatus.COMPLETED,
                archive_sha256=_SHA,
                compressed_bytes=128,
                uncompressed_bytes=256,
                file_count=1,
                manifest_version="1.0-provisional",
                idempotency_key="sub-seed-001",
                received_at_utc=_NOW,
                server_sequence=1,
            )
        )
        for run_num, is_med in ((1, False), (2, True), (3, False)):
            sub_repo.add_test_result(
                TestResult(
                    submission_id="sub-13",
                    test_id="tests/test_billing.py::test_tax",
                    visibility=TestVisibility.HIDDEN,
                    run_number=run_num,
                    outcome=TestOutcome.FAILED,
                    duration_ms=200,
                    is_median_selected=is_med,
                )
            )
        lrepo = ScoreLedgerRepository(session)
        lrepo.append(
            # Role-based sabotage bonus -> should be voided on role leak
            __import__(
                "amongus_m6.domain.contracts", fromlist=["ScoreTransaction"]
            ).ScoreTransaction(
                transaction_id="tx-sab-1",
                event_id="evt-13",
                round_id="round-2",
                team_id="team-1",
                event_type=ScoringEventType.SABOTAGE_BUG_FIX,
                source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                points_delta=Decimal("15.00"),
                reason="Sabotage fix",
                actor_id="scorer",
                idempotency_key="idem-sab-13",
                created_at_utc=_NOW,
            )
        )

    # Manual adjustment + idempotent replay + conflict.
    adj_body = {
        "event_id": "evt-13",
        "team_id": "team-1",
        "round_id": "round-2",
        "event_type": "manual_adjustment",
        "source_system": "member_8_judge_admin",
        "points_delta": "5.00",
        "reason": "Moderator confirmed environment glitch",
        "idempotency_key": "adj-live-001",
    }
    r1 = client.post("/api/v1/ledger/transactions", json=adj_body, headers=hdrs["judge"])
    assert r1.status_code == 201
    r_replay = client.post("/api/v1/ledger/transactions", json=adj_body, headers=hdrs["judge"])
    assert r_replay.status_code == 201
    assert r_replay.json()["transaction_id"] == r1.json()["transaction_id"]
    assert (
        client.post(
            "/api/v1/ledger/transactions",
            json={**adj_body, "points_delta": "9.00"},
            headers=hdrs["judge"],
        ).status_code
        == 409
    )

    # Strategy score cumulative cap 10.00/game.
    s1 = client.post(
        "/api/v1/judge/strategy-scores",
        json={
            "event_id": "evt-13",
            "team_id": "team-1",
            "points": "6.00",
            "reason": "Well-structured sabotage defense",
            "idempotency_key": "strat-001",
        },
        headers=hdrs["judge"],
    )
    assert s1.status_code == 201
    s2 = client.post(
        "/api/v1/judge/strategy-scores",
        json={
            "event_id": "evt-13",
            "team_id": "team-1",
            "points": "4.00",
            "reason": "Strong deduction explanation",
            "idempotency_key": "strat-002",
        },
        headers=hdrs["judge"],
    )
    assert s2.status_code == 201
    s_cap = client.post(
        "/api/v1/judge/strategy-scores",
        json={
            "event_id": "evt-13",
            "team_id": "team-1",
            "points": "1.00",
            "reason": "Exceeds 10 cap",
            "idempotency_key": "strat-003",
        },
        headers=hdrs["judge"],
    )
    assert s_cap.status_code == 409

    # Flaky-test override updates median-selected run #2, idempotent replay & conflict.
    ov_body = {
        "submission_id": "sub-13",
        "test_id": "tests/test_billing.py::test_tax",
        "override_outcome": "passed",
        "reason": "Confirmed flaky clock fixture on runner",
        "idempotency_key": "ov-live-001",
    }
    ov1 = client.post("/api/v1/judge/overrides/tests", json=ov_body, headers=hdrs["judge"])
    assert ov1.status_code == 200
    assert ov1.json()["run_number"] == 2
    assert ov1.json()["overridden"] is True
    assert ov1.json()["override_outcome"] == "passed"
    ov_replay = client.post("/api/v1/judge/overrides/tests", json=ov_body, headers=hdrs["judge"])
    assert ov_replay.status_code == 200
    assert (
        client.post(
            "/api/v1/judge/overrides/tests",
            json={**ov_body, "override_outcome": "failed"},
            headers=hdrs["judge"],
        ).status_code
        == 409
    )

    # Admin role-leak void voids SABOTAGE_BUG_FIX (-15.00), leaving manual/strategy intact.
    void_resp = client.post(
        "/api/v1/admin/ledger/role-leak-void",
        json={
            "event_id": "evt-13",
            "team_id": "team-1",
            "scope": "round",
            "round_id": "round-2",
            "reason": "Role leaked in discussion chat",
            "idempotency_key": "void-live-001",
        },
        headers=hdrs["admin"],
    )
    assert void_resp.status_code == 201
    assert len(void_resp.json()) == 1
    assert void_resp.json()[0]["points_delta"] == "-15.00"
    assert container.ledger.get_team_balance(event_id="evt-13", team_id="team-1") == Decimal(
        "15.00"
    )  # 15 - 15 + 5 + 6 + 4 = 15.00

    # Admin audit log read + hash-chain integrity check.
    audit_resp = client.get("/api/v1/admin/audit-events?event_id=evt-13", headers=hdrs["admin"])
    assert audit_resp.status_code == 200
    assert len(audit_resp.json()) == 5
    with container.db.read_session() as session:
        assert AuditService.verify_chain(session, event_id="evt-13").valid is True


def test_google_forms_import_and_sheets_export_flows(client: TestClient) -> None:
    hdrs = _seed_staff_and_zone(client)

    good_csv = (
        "Timestamp,Your Team,Who do you vote for?,Module,Time Window\n"
        "2026-12-27T15:29:10Z,team-1,team-3,billing,09:00\n"
        "2026-12-27T15:29:20Z,team-2,SKIP,,\n"
    )
    # Invalid row rejects atomically with 422.
    bad_resp = client.post(
        "/api/v1/admin/votes/import-forms-csv",
        headers=hdrs["mod_z1"],
        json={
            "event_id": "evt-13",
            "round_id": "round-2",
            "zone_id": "zone-1",
            "csv_text": "voter_team_id,suspect_team_id\nteam-1,team-3\nteam-4,team-3\n",
        },
    )
    assert bad_resp.status_code == 422

    # Dry run does not write.
    dry = client.post(
        "/api/v1/admin/votes/import-forms-csv",
        headers=hdrs["mod_z1"],
        json={
            "event_id": "evt-13",
            "round_id": "round-2",
            "zone_id": "zone-1",
            "csv_text": good_csv,
            "dry_run": True,
        },
    )
    assert dry.status_code == 201
    assert dry.json()["dry_run"] is True
    assert dry.json()["imported_count"] == 2

    # Live import persists both ballots; re-import skips identical ballots cleanly.
    live = client.post(
        "/api/v1/admin/votes/import-forms-csv",
        headers=hdrs["mod_z1"],
        json={
            "event_id": "evt-13",
            "round_id": "round-2",
            "zone_id": "zone-1",
            "csv_text": good_csv,
        },
    )
    assert live.status_code == 201
    assert live.json()["imported_count"] == 2

    reimport = client.post(
        "/api/v1/admin/votes/import-forms-csv",
        headers=hdrs["mod_z1"],
        json={
            "event_id": "evt-13",
            "round_id": "round-2",
            "zone_id": "zone-1",
            "csv_text": good_csv,
        },
    )
    assert reimport.status_code == 201
    assert reimport.json()["imported_count"] == 0
    assert reimport.json()["skipped_existing_count"] == 2

    # Conflicting fallback ballot for same voter returns 409.
    conflict = client.post(
        "/api/v1/admin/votes/import-forms-csv",
        headers=hdrs["mod_z1"],
        json={
            "event_id": "evt-13",
            "round_id": "round-2",
            "zone_id": "zone-1",
            "csv_text": "voter_team_id,suspect_team_id\nteam-1,team-2\n",
        },
    )
    assert conflict.status_code == 409

    # Export Google Sheets-compatible CSV and verify columns + exact floor calculation.
    exp = client.get(
        "/api/v1/admin/votes/export.csv?event_id=evt-13&round_id=round-2&zone_id=zone-1",
        headers=hdrs["mod_z1"],
    )
    assert exp.status_code == 200
    assert exp.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(exp.text)))
    assert len(rows) == 2
    assert rows[0]["total_valid_votes"] == "2"
    assert rows[0]["skip_votes"] == "1"
    assert rows[0]["one_third_threshold_met"] == "True"
    assert rows[0]["tally_outcome"] == "tie"
