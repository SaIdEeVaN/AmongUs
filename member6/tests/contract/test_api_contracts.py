"""Contract tests for versioned /api/v1 endpoints, OpenAPI generation, and anti-spoiler DTOs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from amongus_m6.api.v1.schemas.rankings import LeaderboardEntryPublic
from amongus_m6.api.v1.schemas.submissions import TestResultPublicResponse
from amongus_m6.api.v1.schemas.teams import TeamPublicSummary

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.contract

_SHA = "a" * 64


def test_openapi_documents_all_phase2_contract_routes_and_models(client: TestClient) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    paths = spec["paths"]
    schemas = spec["components"]["schemas"]

    expected_paths = {
        "/api/v1/submissions",
        "/api/v1/submissions/{submission_id}",
        "/api/v1/jobs/{job_id}",
        "/api/v1/reactor-checks",
        "/api/v1/ledger/transactions",
        "/api/v1/judge/overrides/tests",
        "/api/v1/judge/strategy-scores",
        "/api/v1/admin/ledger/role-leak-void",
        "/api/v1/teams/{team_id}/score",
        "/api/v1/rounds/{round_id}/ballots",
        "/api/v1/rounds/{round_id}/vote-result",
        "/api/v1/moderator/rounds/{round_id}/ejection/confirm",
        "/api/v1/leaderboards/teams",
        "/api/v1/leaderboards/teams/revealed",
        "/api/v1/leaderboards/zones",
        "/api/v1/prizes",
        "/api/v1/certificates",
        "/api/v1/judge/tie-breaks/resolve",
        "/api/v1/internal/rounds/start",
        "/api/v1/internal/rounds/{round_id}/end",
        "/api/v1/internal/sabotages",
        "/api/v1/admin/audit-events",
    }
    assert expected_paths.issubset(paths.keys())

    for schema_name in (
        "BallotCreateRequest",
        "ScoreTransactionCreateRequest",
        "SubmissionIntakeRequest",
        "LeaderboardEntryPublic",
        "LeaderboardEntryRevealed",
        "PrizeResultResponse",
        "EjectionResponse",
        "AuditEventResponse",
    ):
        assert schema_name in schemas


def test_anti_spoiler_public_schemas_exclude_secret_fields() -> None:
    assert "role" not in LeaderboardEntryPublic.model_fields
    assert "revealed_role" not in LeaderboardEntryPublic.model_fields
    assert "role" not in TeamPublicSummary.model_fields
    assert "test_id" not in TestResultPublicResponse.model_fields
    assert "bug_id" not in TestResultPublicResponse.model_fields


def test_valid_contract_payloads_return_501_not_fake_scores(client: TestClient) -> None:
    ballot_resp = client.post(
        "/api/v1/rounds/round-1/ballots",
        json={
            "event_id": "evt-2026",
            "suspect_team_id": "team-07",
            "is_skip": False,
            "module_id": "billing",
            "drop_window": "09:00",
            "idempotency_key": "ballot-r1-team01-001",
        },
    )
    # Phase 10 wired voting live with fail-closed auth: unauthenticated call returns 401.
    assert ballot_resp.status_code == 401
    assert ballot_resp.headers["content-type"].startswith("application/problem+json")

    sub_resp = client.post(
        "/api/v1/submissions",
        json={
            "event_id": "evt-2026",
            "round_id": "round-1",
            "source": "ship_cli_manual",
            "manifest_version": "1.0-provisional",
            "archive_sha256": _SHA,
            "compressed_bytes": 1024,
            "file_count": 5,
            "idempotency_key": "sub-r1-team01-001",
        },
    )
    assert sub_resp.status_code == 501

    lb_resp = client.get("/api/v1/leaderboards/teams?event_id=evt-2026")
    # Phase 11 wired live paginated anti-spoiler leaderboard.
    assert lb_resp.status_code == 200
    assert lb_resp.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 50,
        "has_next": False,
    }


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        # Mass assignment extra field rejected
        (
            "/api/v1/rounds/round-1/ballots",
            {
                "event_id": "evt-2026",
                "is_skip": True,
                "idempotency_key": "ballot-extra-001",
                "role": "admin",
            },
        ),
        # Skip + suspect_team_id rejected
        (
            "/api/v1/rounds/round-1/ballots",
            {
                "event_id": "evt-2026",
                "is_skip": True,
                "suspect_team_id": "team-07",
                "idempotency_key": "ballot-conflict-001",
            },
        ),
        # Strategy score > 10 rejected
        (
            "/api/v1/judge/strategy-scores",
            {
                "event_id": "evt-2026",
                "team_id": "team-09",
                "points": "11.00",
                "reason": "Too high",
                "idempotency_key": "strat-invalid-001",
            },
        ),
        # Blank reason rejected on ledger transaction
        (
            "/api/v1/ledger/transactions",
            {
                "event_id": "evt-2026",
                "team_id": "team-01",
                "event_type": "manual_adjustment",
                "source_system": "member_8_judge_admin",
                "points_delta": "5.00",
                "reason": "   ",
                "idempotency_key": "tx-blank-reason-001",
            },
        ),
        # Ejection reject without mandatory reason rejected
        (
            "/api/v1/moderator/rounds/round-1/ejection/confirm",
            {
                "event_id": "evt-2026",
                "zone_id": "zone-1",
                "decision": "reject",
                "idempotency_key": "ej-no-reason-001",
            },
        ),
        # Tie-break ordering with mismatched team set rejected
        (
            "/api/v1/judge/tie-breaks/resolve",
            {
                "event_id": "evt-2026",
                "tied_team_ids": ["team-01", "team-02"],
                "ordered_winner_ids": ["team-01", "team-09"],
                "reason": "Judge ruling after manual review",
                "idempotency_key": "tb-mismatch-001",
            },
        ),
        # Role-leak void scope='game' with stray round_id rejected
        (
            "/api/v1/admin/ledger/role-leak-void",
            {
                "event_id": "evt-2026",
                "team_id": "team-04",
                "scope": "game",
                "round_id": "round-2",
                "reason": "Confirmed role leak",
                "idempotency_key": "void-scope-001",
            },
        ),
    ],
)
def test_invalid_contract_payloads_rejected_with_422(
    client: TestClient,
    path: str,
    payload: dict[str, object],
) -> None:
    resp = client.post(path, json=payload)
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/problem+json")
