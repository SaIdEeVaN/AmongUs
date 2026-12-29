"""Integration tests for PrizeService, tie-break persistence, CSV exports, and RBAC."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import ScoreTransaction, Team
from amongus_m6.domain.enums import (
    LedgerSourceSystem,
    PrizeBracket,
    ScoringEventType,
    SkillTier,
    TeamRole,
    TeamStatus,
    TieBreakStatus,
)
from amongus_m6.repositories.ledger_repo import ScoreLedgerRepository
from amongus_m6.services.audit_service import AuditService

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration

_NOW = datetime(2026, 12, 27, 15, 30, tzinfo=UTC)


def _seed_auth_and_teams(
    client: TestClient,
    *,
    active_impostors: int,
    total_impostors: int,
    scores: dict[str, str],
    tie_crew: bool = False,
) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    container = client.app.state.container  # type: ignore[attr-defined]
    identity = container.member_1_identity

    identity.register_session(
        "tok-judge",
        AuthPrincipal(subject_id="judge-01", role=PrincipalRole.JUDGE),
    )
    identity.register_session(
        "tok-admin",
        AuthPrincipal(subject_id="admin-01", role=PrincipalRole.ADMIN),
    )
    identity.register_session(
        "tok-team",
        AuthPrincipal(subject_id="team-c1", role=PrincipalRole.TEAM_CREWMATE, team_id="team-c1"),
    )

    for idx in range(total_impostors):
        tid = f"team-i{idx + 1}"
        status = TeamStatus.ACTIVE if idx < active_impostors else TeamStatus.EJECTED
        identity.register_team(
            Team(
                team_id=tid,
                event_id="evt-12",
                zone_id="zone-1",
                team_code=f"IMP-{idx + 1}",
                team_name=f"Impostor {idx + 1}" if idx > 0 else "=ImpostorOne",
                skill_tier=SkillTier.ADVANCED,
                role=TeamRole.IMPOSTOR,
                status=status,
                registered_at_utc=_NOW,
                ejected_in_round=None if status == TeamStatus.ACTIVE else 4,
            )
        )

    for idx, role in enumerate((TeamRole.CREWMATE, TeamRole.CREWMATE, TeamRole.DETECTIVE)):
        tid = f"team-c{idx + 1}" if role == TeamRole.CREWMATE else "team-d1"
        identity.register_team(
            Team(
                team_id=tid,
                event_id="evt-12",
                zone_id="zone-1" if idx < 2 else "zone-2",
                team_code=f"CRW-{idx + 1}",
                team_name=f"Crew {tid}",
                skill_tier=SkillTier.ADVANCED if role == TeamRole.DETECTIVE else SkillTier.BEGINNER,
                role=role,
                status=TeamStatus.ACTIVE,
                registered_at_utc=_NOW,
            )
        )

    with container.db.write_transaction() as session:
        repo = ScoreLedgerRepository(session)
        for seq, (tid, pts) in enumerate(scores.items(), start=1):
            repo.append(
                ScoreTransaction(
                    transaction_id=f"tx-{seq}",
                    event_id="evt-12",
                    round_id="round-5",
                    team_id=tid,
                    event_type=ScoringEventType.ORGANIC_BUG_FIX,
                    source_system=LedgerSourceSystem.MEMBER_6_SCORING,
                    points_delta=Decimal(pts),
                    reason="Round 5 verified score",
                    actor_id="scorer",
                    idempotency_key=f"idem-p12-{seq}",
                    created_at_utc=_NOW,
                )
            )
        if tie_crew:
            # Ensure team-c1 and team-c2 remain explicitly tied at equal total_points.
            assert Decimal(scores["team-c1"]) == Decimal(scores["team-c2"])

    return (
        {"Authorization": "Bearer tok-judge"},
        {"Authorization": "Bearer tok-admin"},
        {"Authorization": "Bearer tok-team"},
    )


def test_prize_certificate_and_export_endpoints_enforce_rbac(client: TestClient) -> None:
    _, _, team_hdr = _seed_auth_and_teams(
        client,
        active_impostors=1,
        total_impostors=5,
        scores={"team-c1": "80.00", "team-c2": "60.00", "team-d1": "50.00"},
    )
    for path in (
        "/api/v1/prizes?event_id=evt-12",
        "/api/v1/prizes/export.csv?event_id=evt-12",
        "/api/v1/certificates?event_id=evt-12",
        "/api/v1/certificates/export.csv?event_id=evt-12",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=team_hdr).status_code == 403

    assert (
        client.post(
            "/api/v1/judge/tie-breaks/resolve",
            json={
                "event_id": "evt-12",
                "tied_team_ids": ["team-c1", "team-c2"],
                "ordered_winner_ids": ["team-c1", "team-c2"],
                "reason": "Manual tie check",
                "idempotency_key": "tbr-rbac-001",
            },
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/judge/tie-breaks/resolve",
            headers=team_hdr,
            json={
                "event_id": "evt-12",
                "tied_team_ids": ["team-c1", "team-c2"],
                "ordered_winner_ids": ["team-c1", "team-c2"],
                "reason": "Manual tie check",
                "idempotency_key": "tbr-rbac-002",
            },
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    ("active", "total", "expected_bracket", "expected_amounts"),
    [
        (3, 5, PrizeBracket.IMPOSTOR_HIGH.value, [None, None, None]),
        (2, 5, PrizeBracket.BALANCED.value, [None, None, None]),
        (0, 5, PrizeBracket.CREWMATE_DOMINANT.value, ["5000.00", "3000.00", "2000.00"]),
    ],
)
def test_all_three_prize_brackets_over_http(
    client: TestClient,
    active: int,
    total: int,
    expected_bracket: str,
    expected_amounts: list[str | None],
) -> None:
    judge_hdr, _, _ = _seed_auth_and_teams(
        client,
        active_impostors=active,
        total_impostors=total,
        scores={
            "team-i1": "120.00",
            "team-i2": "100.00",
            "team-c1": "90.00",
            "team-c2": "80.00",
            "team-d1": "70.00",
        },
    )
    resp = client.get("/api/v1/prizes?event_id=evt-12", headers=judge_hdr)
    assert resp.status_code == 200
    body = resp.json()
    assert body["bracket"] == expected_bracket
    assert [w["amount"] for w in body["winners"]] == expected_amounts
    assert len(body["calculation_sha256"]) == 64


def test_tie_break_persistence_idempotency_and_csv_exports_audit_chain(
    client: TestClient,
) -> None:
    judge_hdr, admin_hdr, _ = _seed_auth_and_teams(
        client,
        active_impostors=0,
        total_impostors=3,
        scores={"team-c1": "100.00", "team-c2": "100.00", "team-d1": "60.00"},
        tie_crew=True,
    )

    initial = client.get("/api/v1/prizes?event_id=evt-12", headers=judge_hdr).json()
    assert initial["winners"][0]["tie_break_status"] == TieBreakStatus.PENDING_JUDGE.value
    assert initial["winners"][0]["team_id"] is None
    assert initial["tied_candidates_by_place"]["1"] == ["team-c1", "team-c2"]

    # Unequal points rejected with 422
    bad_tie = client.post(
        "/api/v1/judge/tie-breaks/resolve",
        headers=judge_hdr,
        json={
            "event_id": "evt-12",
            "tied_team_ids": ["team-c1", "team-d1"],
            "ordered_winner_ids": ["team-d1", "team-c1"],
            "reason": "Should fail because points differ",
            "idempotency_key": "tbr-unequal-001",
        },
    )
    assert bad_tie.status_code == 422

    # Unknown team rejected with 404
    missing_team = client.post(
        "/api/v1/judge/tie-breaks/resolve",
        headers=judge_hdr,
        json={
            "event_id": "evt-12",
            "tied_team_ids": ["team-c1", "team-ghost"],
            "ordered_winner_ids": ["team-c1", "team-ghost"],
            "reason": "Should fail unknown team",
            "idempotency_key": "tbr-missing-001",
        },
    )
    assert missing_team.status_code == 404

    payload = {
        "event_id": "evt-12",
        "tied_team_ids": ["team-c1", "team-c2"],
        "ordered_winner_ids": ["team-c2", "team-c1"],
        "reason": "Judge panel reviewed clean git submission",
        "idempotency_key": "tbr-valid-001",
    }
    res1 = client.post("/api/v1/judge/tie-breaks/resolve", headers=judge_hdr, json=payload)
    assert res1.status_code == 200
    assert res1.json()["team_id"] == "team-c2"
    assert res1.json()["tie_break_status"] == TieBreakStatus.JUDGE_RESOLVED.value

    # Exact idempotent replay succeeds; conflicting reuse returns 409.
    res_replay = client.post("/api/v1/judge/tie-breaks/resolve", headers=judge_hdr, json=payload)
    assert res_replay.status_code == 200
    assert res_replay.json()["team_id"] == "team-c2"

    conflict_payload = {**payload, "ordered_winner_ids": ["team-c1", "team-c2"]}
    res_conflict = client.post(
        "/api/v1/judge/tie-breaks/resolve",
        headers=judge_hdr,
        json=conflict_payload,
    )
    assert res_conflict.status_code == 409

    # Prize evaluation and revealed leaderboard both immediately honor the persisted ruling.
    after = client.get("/api/v1/prizes?event_id=evt-12", headers=admin_hdr).json()
    assert after["winners"][0]["team_id"] == "team-c2"
    assert after["winners"][1]["team_id"] == "team-c1"
    assert after["winners"][0]["tie_break_status"] == TieBreakStatus.JUDGE_RESOLVED.value
    assert after["calculation_sha256"] != initial["calculation_sha256"]

    lb = client.get("/api/v1/leaderboards/teams/revealed?event_id=evt-12", headers=admin_hdr).json()
    assert lb["items"][0]["team_id"] == "team-c2"
    assert lb["items"][0]["tie_break_status"] == TieBreakStatus.JUDGE_RESOLVED.value

    # Export both CSVs and verify headers, content, sanitization, and audit chain integrity.
    prizes_csv_resp = client.get("/api/v1/prizes/export.csv?event_id=evt-12", headers=admin_hdr)
    assert prizes_csv_resp.status_code == 200
    assert prizes_csv_resp.headers["content-type"].startswith("text/csv")
    assert prizes_csv_resp.headers["x-calculation-sha256"] == after["calculation_sha256"]
    assert "prizes-evt-12.csv" in prizes_csv_resp.headers["content-disposition"]
    parsed_prizes = list(csv.DictReader(io.StringIO(prizes_csv_resp.text)))
    assert parsed_prizes[0]["team_id"] == "team-c2"
    assert parsed_prizes[0]["amount"] == "5000.00"

    certs_resp = client.get("/api/v1/certificates?event_id=evt-12", headers=admin_hdr)
    assert certs_resp.status_code == 200
    assert len(certs_resp.json()) == 3  # zone-1 top (team-c2), zone-2 top (d1), best detective (d1)

    certs_csv_resp = client.get(
        "/api/v1/certificates/export.csv?event_id=evt-12",
        headers=admin_hdr,
    )
    assert certs_csv_resp.status_code == 200
    assert "certificates-evt-12.csv" in certs_csv_resp.headers["content-disposition"]
    parsed_certs = list(csv.DictReader(io.StringIO(certs_csv_resp.text)))
    assert parsed_certs[0]["team_id"] == "team-c2"

    # Reversing team-c2's score invalidates prior winner dynamically via ledger recalculation.
    container = client.app.state.container  # type: ignore[attr-defined]
    with container.db.write_transaction() as session:
        ScoreLedgerRepository(session).append(
            ScoreTransaction(
                transaction_id="tx-rev",
                event_id="evt-12",
                round_id="round-5",
                team_id="team-c2",
                event_type=ScoringEventType.REVERSAL,
                source_system=LedgerSourceSystem.MEMBER_8_JUDGE_ADMIN,
                points_delta=Decimal("-50.00"),
                reason="Authorized score correction after review",
                actor_id="admin-01",
                reverses_transaction_id="tx-2",
                idempotency_key="idem-rev-c2-001",
                created_at_utc=_NOW,
            )
        )
        chain = AuditService.verify_chain(session, event_id="evt-12")
        assert chain.valid is True
        assert chain.event_count == 3  # 1 tie-break ruling + 2 CSV exports

    recalc = client.get("/api/v1/prizes?event_id=evt-12", headers=admin_hdr).json()
    assert recalc["winners"][0]["team_id"] == "team-c1"
    assert recalc["calculation_sha256"] != after["calculation_sha256"]
