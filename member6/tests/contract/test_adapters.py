"""Contract tests for provisional Member 1-5, 7, 8 mock adapters."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from amongus_m6.core.config import Settings
from amongus_m6.core.container import build_container
from amongus_m6.core.security import AuthPrincipal, PrincipalRole
from amongus_m6.domain.contracts import (
    AuditEvent,
    BugMetadata,
    Ejection,
    GameRound,
    Participant,
    SabotageEvent,
    Team,
)
from amongus_m6.domain.enums import (
    AuditAction,
    BugKind,
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    OrbitMartModule,
    RoundPhase,
    SabotageChangeType,
    SabotageTier,
    SkillTier,
    TeamRole,
    TeamStatus,
)
from amongus_m6.integrations.mocks import (
    MockIdentityAndTeamAdapter,
    MockRoundLifecycleAdapter,
    MockSabotageEventsAdapter,
    MockTestManifestAdapter,
)
from amongus_m6.integrations.ports import TestManifest

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.contract

_T0 = datetime(2026, 12, 27, 10, 0, 0, tzinfo=UTC)
_SHA = "b" * 64


def test_mock_adapters_fail_closed_and_implement_contracts(tmp_path: Path) -> None:
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=f"sqlite:///{tmp_path / 'contract.db'}",
    )
    built = build_container(cfg)
    try:
        assert built.member_1_identity.verify_session("unknown-token") is None
        assert built.member_1_identity.get_team("unknown-team") is None
        assert built.member_1_identity.list_zone_teams("zone-1") == ()
        assert built.member_1_identity.list_team_participants("team-01") == ()

        assert built.member_2_round.get_round("round-1") is None
        assert built.member_3_sabotage.list_round_sabotages("round-1") == ()
        assert "1.0-provisional" in built.member_4_submission.supported_schema_versions()
        spec = built.member_4_submission.get_package_spec("1.0-provisional")
        assert spec is not None
        assert spec.archive_format == "zip"
        assert built.member_5_manifest.get_manifest("round-1") is None
        assert built.member_5_manifest.list_bugs("round-1") == ()
        assert built.member_7_portal.contract_version() == "v1-provisional"
        assert built.member_8_admin.contract_version() == "v1-provisional"
    finally:
        built.dispose()


def test_seeded_mock_member_1_to_5_adapters() -> None:
    team = Team(
        team_id="team-01",
        event_id="evt-2026",
        zone_id="zone-1",
        team_code="OM-01",
        team_name="Alpha",
        skill_tier=SkillTier.ADVANCED,
        role=TeamRole.CREWMATE,
        status=TeamStatus.ACTIVE,
        registered_at_utc=_T0,
    )
    participant = Participant(
        participant_id="p-01",
        team_id="team-01",
        display_name="Dev A",
        skill_tier=SkillTier.ADVANCED,
        is_team_lead=True,
        joined_at_utc=_T0,
    )
    principal = AuthPrincipal(
        subject_id="p-01", role=PrincipalRole.TEAM_CREWMATE, team_id="team-01"
    )
    m1 = MockIdentityAndTeamAdapter(
        teams=(team,),
        participants=(participant,),
        sessions={"tok-valid": principal},
    )
    assert m1.verify_session("tok-valid") == principal
    assert m1.verify_session("tok-bad") is None
    assert m1.list_zone_teams("zone-1") == (team,)
    assert m1.list_team_participants("team-01") == (participant,)
    m1.append_audit_event(
        AuditEvent(
            audit_id="aud-1",
            event_id="evt-2026",
            action=AuditAction.BALLOT_CAST,
            actor_id="p-01",
            actor_role="team_crewmate",
            resource_type="ballot",
            resource_id="bal-1",
            occurred_at_utc=_T0,
        )
    )
    assert len(m1.audit_events) == 1

    game_round = GameRound(
        round_id="round-1",
        event_id="evt-2026",
        round_number=1,
        title="System Boot",
        phase=RoundPhase.ACTIVE_CODING,
        started_at_utc=_T0,
        hard_stop_at_utc=_T0 + timedelta(minutes=22),
        voting_open_at_utc=_T0 + timedelta(minutes=27, seconds=30),
        voting_close_at_utc=_T0 + timedelta(minutes=29),
        round_end_at_utc=_T0 + timedelta(minutes=30),
    )
    m2 = MockRoundLifecycleAdapter(rounds=(game_round,))
    assert m2.get_round("round-1") == game_round
    unconfirmed = Ejection(
        ejection_id="ej-pending",
        event_id="evt-2026",
        round_id="round-1",
        zone_id="zone-1",
        target_team_id="team-02",
        vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
        confirmation_status=EjectionConfirmationStatus.PENDING_CONFIRMATION,
    )
    with pytest.raises(ValueError, match="moderator-confirmed"):
        m2.notify_ejection_confirmed(unconfirmed)

    confirmed = Ejection(
        ejection_id="ej-ok",
        event_id="evt-2026",
        round_id="round-1",
        zone_id="zone-1",
        target_team_id="team-02",
        vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
        confirmation_status=EjectionConfirmationStatus.CONFIRMED,
        confirmed_by="mod-1",
        confirmed_at_utc=_T0,
        revealed_role=TeamRole.IMPOSTOR,
    )
    m2.notify_ejection_confirmed(confirmed)
    assert m2.confirmed_ejections == (confirmed,)

    sab = SabotageEvent(
        sabotage_id="sab-1",
        event_id="evt-2026",
        round_id="round-1",
        zone_id="zone-1",
        impostor_team_id="team-02",
        module_id=OrbitMartModule.BILLING,
        drop_window=DropWindow.W_04_00,
        tier=SabotageTier.MINOR,
        change_type=SabotageChangeType.CONSTANT_CHANGE,
        heat=1,
        hidden_test_ids=("test_discount",),
        dropped_at_utc=_T0,
    )
    m3 = MockSabotageEventsAdapter(events=(sab,))
    assert m3.list_round_sabotages("round-1", zone_id="zone-1") == (sab,)
    assert m3.list_round_sabotages("round-1", zone_id="zone-2") == ()

    bug = BugMetadata(
        bug_id="bug-1",
        round_id="round-1",
        module_id=OrbitMartModule.BILLING,
        bug_kind=BugKind.ORGANIC,
        severity=1,
        hidden_test_ids=("test_total",),
        title="Syntax typo",
        manifest_sha256=_SHA,
    )
    manifest = TestManifest(
        manifest_version="r1-v1",
        round_id="round-1",
        sha256=_SHA,
        modules=tuple(OrbitMartModule),
        allowlist_paths=("orbit_mart/billing.py",),
        hidden_test_ids=("test_total",),
        bugs=(bug,),
    )
    m5 = MockTestManifestAdapter(manifests=(manifest,))
    assert m5.get_manifest("round-1") == manifest
    assert m5.list_bugs("round-1") == (bug,)


@pytest.mark.parametrize(
    ("override", "match"),
    [
        ({"member_1_adapter": "http"}, "not implemented in Phase 1"),
        ({"sandbox_enabled": True}, "Phase 2"),
        ({"queue_backend": "redis", "redis_url": "redis://localhost:6379/0"}, "Phase 2"),
    ],
)
def test_container_rejects_unimplemented_phase_features(
    tmp_path: Path,
    override: dict[str, object],
    match: str,
) -> None:
    cfg = Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=f"sqlite:///{tmp_path / 'neg.db'}",
        **override,  # type: ignore[arg-type]
    )
    with pytest.raises(NotImplementedError, match=match):
        build_container(cfg)
