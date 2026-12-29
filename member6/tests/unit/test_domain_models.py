"""Unit tests validating all 16 canonical Phase 2 Pydantic models and invariants."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from amongus_m6.domain.contracts import (
    AuditEvent,
    Ballot,
    BugMetadata,
    Ejection,
    GameRound,
    LeaderboardEntry,
    Participant,
    PrizeResult,
    PrizeWinnerSlot,
    SabotageEvent,
    ScoreTransaction,
    Submission,
    SubmissionJob,
    Team,
    TeamScore,
    TestResult,
    VoteResult,
)
from amongus_m6.domain.enums import (
    AuditAction,
    BugKind,
    ChaosCard,
    DropWindow,
    EjectionConfirmationStatus,
    EjectionOutcome,
    JobPriorityLane,
    JobStatus,
    LedgerSourceSystem,
    OrbitMartModule,
    PrizeBracket,
    RoundPhase,
    SabotageChangeType,
    SabotageTier,
    ScoringEventType,
    SkillTier,
    SubmissionSource,
    SubmissionStatus,
    TeamRole,
    TeamStatus,
    TestOutcome,
    TestVisibility,
    TieBreakStatus,
)

pytestmark = pytest.mark.unit

_T0 = datetime(2026, 12, 27, 10, 0, 0, tzinfo=UTC)
_SHA = "a" * 64


def _make_team(**overrides: object) -> Team:
    data: dict[str, object] = {
        "team_id": "team-01",
        "event_id": "evt-2026",
        "zone_id": "zone-1",
        "team_code": "OM-01",
        "team_name": "Alpha Crew",
        "skill_tier": SkillTier.ADVANCED,
        "role": TeamRole.DETECTIVE,
        "status": TeamStatus.ACTIVE,
        "registered_at_utc": _T0,
    }
    data.update(overrides)
    return Team(**data)  # type: ignore[arg-type]


def _make_round(**overrides: object) -> GameRound:
    data: dict[str, object] = {
        "round_id": "round-1",
        "event_id": "evt-2026",
        "round_number": 1,
        "title": "System Boot",
        "phase": RoundPhase.ACTIVE_CODING,
        "chaos_card": ChaosCard.NONE,
        "started_at_utc": _T0,
        "hard_stop_at_utc": _T0 + timedelta(minutes=22),
        "voting_open_at_utc": _T0 + timedelta(minutes=27, seconds=30),
        "voting_close_at_utc": _T0 + timedelta(minutes=29),
        "round_end_at_utc": _T0 + timedelta(minutes=30),
    }
    data.update(overrides)
    return GameRound(**data)  # type: ignore[arg-type]


def test_team_and_participant_validation() -> None:
    team = _make_team()
    assert team.role == TeamRole.DETECTIVE

    with pytest.raises(ValidationError, match="frozen"):
        team.team_name = "Mutated"  # type: ignore[misc]

    with pytest.raises(ValidationError, match="Extra inputs"):
        _make_team(unexpected_field="x")

    with pytest.raises(ValidationError, match="ejected_in_round is required"):
        _make_team(status=TeamStatus.GHOST, ejected_in_round=None)

    with pytest.raises(ValidationError, match="active team must not"):
        _make_team(status=TeamStatus.ACTIVE, ejected_in_round=2)

    with pytest.raises(ValidationError, match="timezone-aware"):
        _make_team(registered_at_utc=datetime(2026, 12, 27, 10, 0, 0))

    with pytest.raises(ValidationError, match="pattern"):
        _make_team(team_id="bad id!")

    participant = Participant(
        participant_id="part-01",
        team_id=team.team_id,
        display_name="Player One",
        skill_tier=SkillTier.INTERMEDIATE,
        is_team_lead=True,
        joined_at_utc=_T0,
    )
    assert participant.team_id == "team-01"


def test_game_round_validation() -> None:
    r1 = _make_round()
    assert r1.round_number == 1

    with pytest.raises(ValidationError, match=r"less than or equal"):
        _make_round(round_number=6)

    with pytest.raises(ValidationError, match="Double Time"):
        _make_round(round_number=3, is_double_time=True, chaos_card=ChaosCard.DOUBLE_TIME)

    with pytest.raises(ValidationError, match="Last Stand"):
        _make_round(round_number=4, last_stand_active=True)

    with pytest.raises(ValidationError, match="Round timestamps"):
        _make_round(
            voting_open_at_utc=_T0 + timedelta(minutes=29),
            voting_close_at_utc=_T0 + timedelta(minutes=27),
        )

    r5 = _make_round(
        round_id="round-5",
        round_number=5,
        chaos_card=ChaosCard.DOUBLE_TIME,
        is_double_time=True,
        last_stand_active=True,
    )
    assert r5.is_double_time is True


def test_submission_and_job_validation() -> None:
    sub = Submission(
        submission_id="sub-001",
        event_id="evt-2026",
        round_id="round-1",
        team_id="team-01",
        zone_id="zone-1",
        source=SubmissionSource.SHIP_CLI_MANUAL,
        status=SubmissionStatus.RECEIVED,
        archive_sha256=_SHA,
        compressed_bytes=1024,
        uncompressed_bytes=4096,
        file_count=8,
        manifest_version="1.0-provisional",
        idempotency_key="idem-sub-001",
        client_commit_sha="deadbeef",
        received_at_utc=_T0,
        server_sequence=1,
    )
    assert sub.status == SubmissionStatus.RECEIVED

    with pytest.raises(ValidationError, match="at least 64 characters"):
        Submission(**{**sub.model_dump(), "archive_sha256": "not-a-sha"})

    with pytest.raises(ValidationError, match="pattern"):
        Submission(**{**sub.model_dump(), "archive_sha256": "Z" * 64})

    job = SubmissionJob(
        job_id="job-001",
        submission_id=sub.submission_id,
        round_id=sub.round_id,
        team_id=sub.team_id,
        priority_lane=JobPriorityLane.STANDARD_SUBMISSION,
        status=JobStatus.LEASED,
        worker_id="worker-1",
        lease_token="lease-abc",
        lease_expires_at_utc=_T0 + timedelta(seconds=60),
        enqueued_at_utc=_T0,
    )
    assert job.status == JobStatus.LEASED

    with pytest.raises(ValidationError, match="worker_id and lease_token"):
        SubmissionJob(
            job_id="job-002",
            submission_id=sub.submission_id,
            round_id=sub.round_id,
            team_id=sub.team_id,
            priority_lane=JobPriorityLane.REACTOR_FIX,
            status=JobStatus.RUNNING,
            enqueued_at_utc=_T0,
        )

    with pytest.raises(ValidationError, match="completed_at_utc"):
        SubmissionJob(
            job_id="job-003",
            submission_id=sub.submission_id,
            round_id=sub.round_id,
            team_id=sub.team_id,
            priority_lane=JobPriorityLane.STANDARD_SUBMISSION,
            status=JobStatus.COMPLETED,
            enqueued_at_utc=_T0,
        )


def test_test_result_bug_and_sabotage_validation() -> None:
    tr = TestResult(
        submission_id="sub-001",
        test_id="tests/hidden/test_billing.py::test_tax",
        visibility=TestVisibility.HIDDEN,
        bug_id="bug-01",
        run_number=2,
        outcome=TestOutcome.FAILED,
        duration_ms=420,
        is_median_selected=True,
        overridden=True,
        override_outcome=TestOutcome.PASSED,
        override_reason="Confirmed flaky fixture timeout under judge review",
        overridden_by="judge-1",
        overridden_at_utc=_T0,
    )
    assert tr.overridden is True

    with pytest.raises(ValidationError, match="overridden TestResult requires"):
        TestResult(
            submission_id="sub-001",
            test_id="test_a",
            visibility=TestVisibility.HIDDEN,
            run_number=1,
            outcome=TestOutcome.FAILED,
            duration_ms=10,
            overridden=True,
        )

    bug = BugMetadata(
        bug_id="bug-01",
        round_id="round-1",
        module_id=OrbitMartModule.BILLING,
        bug_kind=BugKind.ORGANIC,
        severity=2,
        hidden_test_ids=("test_tax",),
        title="Wrong tax rounding",
        manifest_sha256=_SHA,
    )
    assert bug.severity == 2

    with pytest.raises(ValidationError, match=r"severity in 1\.\.3"):
        BugMetadata(**{**bug.model_dump(), "severity": 0})

    with pytest.raises(ValidationError, match="red_herring"):
        BugMetadata(
            bug_id="bug-rh",
            round_id="round-1",
            module_id=OrbitMartModule.REPORTS,
            bug_kind=BugKind.RED_HERRING,
            severity=0,
            hidden_test_ids=("should_not_exist",),
            title="Harmless comment",
            manifest_sha256=_SHA,
        )

    sab = SabotageEvent(
        sabotage_id="sab-01",
        event_id="evt-2026",
        round_id="round-4",
        zone_id="zone-1",
        impostor_team_id="team-09",
        module_id=OrbitMartModule.INVENTORY,
        drop_window=DropWindow.W_09_00,
        tier=SabotageTier.MAJOR,
        change_type=SabotageChangeType.OFF_BY_ONE,
        heat=2,
        hidden_test_ids=("test_stock_boundary",),
        is_cascade=True,
        cascade_pair_id="pair-01",
        dropped_at_utc=_T0,
    )
    assert sab.is_cascade is True

    with pytest.raises(ValidationError, match="cascade_pair_id is required"):
        SabotageEvent(**{**sab.model_dump(), "cascade_pair_id": None})

    with pytest.raises(ValidationError, match="last_stand sabotage"):
        SabotageEvent(
            sabotage_id="sab-ls",
            event_id="evt-2026",
            round_id="round-5",
            zone_id="zone-1",
            impostor_team_id="team-09",
            module_id=OrbitMartModule.BILLING,
            drop_window=DropWindow.W_14_00,
            tier=SabotageTier.MAJOR,
            change_type=SabotageChangeType.CONSTANT_CHANGE,
            heat=2,
            is_last_stand=True,
            dropped_at_utc=_T0,
        )

    with pytest.raises(ValidationError, match="red_herring"):
        SabotageEvent(
            sabotage_id="sab-rh",
            event_id="evt-2026",
            round_id="round-2",
            zone_id="zone-1",
            impostor_team_id="team-09",
            module_id=OrbitMartModule.SHIPPING,
            drop_window=DropWindow.W_04_00,
            tier=SabotageTier.MINOR,
            change_type=SabotageChangeType.RED_HERRING,
            heat=1,
            is_red_herring=True,
            dropped_at_utc=_T0,
        )


def test_ledger_transaction_and_team_score() -> None:
    tx = ScoreTransaction(
        transaction_id="tx-001",
        event_id="evt-2026",
        round_id="round-1",
        team_id="team-01",
        event_type=ScoringEventType.HINT_TOKEN_COST,
        source_system=LedgerSourceSystem.MEMBER_1_PLATFORM,
        points_delta=Decimal("-5.00"),
        reason="Purchased one Hint Token in round 1",
        actor_id="member1-svc",
        idempotency_key="hint-r1-team01",
        created_at_utc=_T0,
    )
    assert tx.points_delta == Decimal("-5.00")

    with pytest.raises(ValidationError, match="at least 3"):
        ScoreTransaction(**{**tx.model_dump(), "reason": "   "})

    with pytest.raises(ValidationError, match="control characters"):
        ScoreTransaction(**{**tx.model_dump(), "reason": "bad\x00reason"})

    with pytest.raises(ValidationError, match="reverses_transaction_id"):
        ScoreTransaction(
            **{
                **tx.model_dump(),
                "event_type": ScoringEventType.REVERSAL,
                "reverses_transaction_id": None,
            }
        )

    with pytest.raises(ValidationError, match=r"0\.\.10"):
        ScoreTransaction(
            **{
                **tx.model_dump(),
                "event_type": ScoringEventType.JUDGE_STRATEGY_SCORE,
                "points_delta": Decimal("10.50"),
            }
        )

    score = TeamScore(
        team_id="team-01",
        event_id="evt-2026",
        zone_id="zone-1",
        total_points=Decimal("42.50"),
        round_breakdown={1: Decimal("42.50")},
        category_breakdown={ScoringEventType.ORGANIC_BUG_FIX: Decimal("42.50")},
        computed_at_utc=_T0,
    )
    assert score.total_points == Decimal("42.50")


def test_ballot_vote_result_and_ejection() -> None:
    ballot = Ballot(
        ballot_id="bal-01",
        event_id="evt-2026",
        round_id="round-1",
        zone_id="zone-1",
        voter_team_id="team-01",
        suspect_team_id="team-07",
        module_id=OrbitMartModule.ACCOUNTS,
        drop_window=DropWindow.W_04_00,
        idempotency_key="ballot-r1-team01",
        cast_at_utc=_T0,
    )
    assert ballot.is_skip is False

    with pytest.raises(ValidationError, match="cannot vote for itself"):
        Ballot(**{**ballot.model_dump(), "suspect_team_id": "team-01"})

    with pytest.raises(ValidationError, match="Skip ballot must not specify"):
        Ballot(**{**ballot.model_dump(), "is_skip": True})

    with pytest.raises(ValidationError, match="Non-skip ballot must specify"):
        Ballot(**{**ballot.model_dump(), "suspect_team_id": None, "is_skip": False})

    vote_res = VoteResult(
        event_id="evt-2026",
        round_id="round-1",
        zone_id="zone-1",
        total_valid_votes=10,
        skip_votes=2,
        vote_counts_by_team={"team-07": 4, "team-03": 4},
        one_third_threshold_met=True,
        outcome=EjectionOutcome.TIE,
        tallied_at_utc=_T0,
    )
    assert vote_res.selected_team_id is None

    with pytest.raises(ValidationError, match="total_valid_votes"):
        VoteResult(**{**vote_res.model_dump(), "total_valid_votes": 11})

    with pytest.raises(ValidationError, match="selected_team_id must be None"):
        VoteResult(**{**vote_res.model_dump(), "selected_team_id": "team-07"})

    ejection = Ejection(
        ejection_id="ej-01",
        event_id="evt-2026",
        round_id="round-1",
        zone_id="zone-1",
        target_team_id="team-07",
        vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
        confirmation_status=EjectionConfirmationStatus.CONFIRMED,
        confirmed_by="mod-zone-1",
        confirmed_at_utc=_T0,
        revealed_role=TeamRole.IMPOSTOR,
    )
    assert ejection.revealed_role == TeamRole.IMPOSTOR

    with pytest.raises(ValidationError, match="revealed_role must only be set"):
        Ejection(
            ejection_id="ej-02",
            event_id="evt-2026",
            round_id="round-1",
            zone_id="zone-1",
            target_team_id="team-07",
            vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
            confirmation_status=EjectionConfirmationStatus.PENDING_CONFIRMATION,
            revealed_role=TeamRole.CREWMATE,
        )

    with pytest.raises(ValidationError, match="rejection_reason"):
        Ejection(
            ejection_id="ej-03",
            event_id="evt-2026",
            round_id="round-1",
            zone_id="zone-1",
            target_team_id="team-07",
            vote_outcome=EjectionOutcome.CANDIDATE_SELECTED,
            confirmation_status=EjectionConfirmationStatus.REJECTED,
            confirmed_by="mod-zone-1",
            confirmed_at_utc=_T0,
        )


def test_leaderboard_prize_and_audit_validation() -> None:
    entry = LeaderboardEntry(
        rank=1,
        team_id="team-01",
        team_name="Alpha Crew",
        zone_id="zone-1",
        total_points=Decimal("120.00"),
    )
    assert entry.revealed_role is None

    with pytest.raises(ValidationError, match="before finale reveal"):
        LeaderboardEntry(**{**entry.model_dump(), "revealed_role": TeamRole.IMPOSTOR})

    with pytest.raises(ValidationError, match="tie_break_reason"):
        LeaderboardEntry(
            **{**entry.model_dump(), "tie_break_status": TieBreakStatus.JUDGE_RESOLVED}
        )

    prize = PrizeResult(
        event_id="evt-2026",
        active_impostor_count=2,
        total_impostor_count=15,
        surviving_impostor_share=Decimal("0.133333"),
        bracket=PrizeBracket.CREWMATE_DOMINANT,
        winners=(
            PrizeWinnerSlot(place=1, target_role=TeamRole.CREWMATE, amount=Decimal("5000.00")),
            PrizeWinnerSlot(place=2, target_role=TeamRole.CREWMATE, amount=Decimal("3000.00")),
            PrizeWinnerSlot(place=3, target_role=TeamRole.CREWMATE, amount=Decimal("2000.00")),
        ),
        evaluated_at_utc=_T0,
    )
    assert prize.bracket == PrizeBracket.CREWMATE_DOMINANT

    with pytest.raises(ValidationError, match="does not match share"):
        PrizeResult(**{**prize.model_dump(), "bracket": PrizeBracket.IMPOSTOR_HIGH})

    with pytest.raises(ValidationError, match="must match active_impostor_count"):
        PrizeResult(**{**prize.model_dump(), "surviving_impostor_share": Decimal("0.100000")})

    audit = AuditEvent(
        audit_id="aud-01",
        event_id="evt-2026",
        action=AuditAction.FLAKY_TEST_OVERRIDDEN,
        actor_id="judge-1",
        actor_role="judge",
        resource_type="test_result",
        resource_id="sub-001",
        reason="Timeout caused by verified infra hiccup",
        prev_hash=_SHA,
        entry_hash="b" * 64,
        occurred_at_utc=_T0,
    )
    assert audit.action == AuditAction.FLAKY_TEST_OVERRIDDEN

    with pytest.raises(ValidationError, match="reason is mandatory"):
        AuditEvent(**{**audit.model_dump(), "reason": None})
