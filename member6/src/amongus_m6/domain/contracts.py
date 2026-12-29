"""Canonical Phase 2 Pydantic data models (all 16 required models).

All models are immutable (frozen), reject unexpected fields (extra='forbid'),
enforce timezone-aware UTC timestamps, and use exact Decimal types for points
and shares. These define contracts only — no scoring execution lives here.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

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
from amongus_m6.domain.identifiers import (
    AuditId,
    BallotId,
    BugId,
    EventId,
    IdempotencyKey,
    JobId,
    NonEmptyReason,
    NonEmptyText,
    NonNegativePointsDecimal,
    ParticipantId,
    PointsDecimal,
    RoundId,
    RoundNumber,
    SabotageId,
    Sha256Hex,
    ShareDecimal,
    StableId,
    SubmissionId,
    TeamId,
    TransactionId,
    UtcDatetime,
    ZoneId,
)


class ContractModel(BaseModel):
    """Base config for immutable validated domain/contract models."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


# 1. Team
class Team(ContractModel):
    """Canonical team record (internal view; NEVER serialize `role` to public/team APIs)."""

    team_id: TeamId
    event_id: EventId
    zone_id: ZoneId
    team_code: NonEmptyText
    team_name: NonEmptyText
    skill_tier: SkillTier
    role: TeamRole
    status: TeamStatus
    hint_tokens_used: int = Field(default=0, ge=0, le=5)
    revert_token_used: bool = False
    registered_at_utc: UtcDatetime
    ejected_in_round: RoundNumber | None = None

    @model_validator(mode="after")
    def _validate_ejection_state(self) -> Self:
        if self.status in (TeamStatus.EJECTED, TeamStatus.GHOST) and self.ejected_in_round is None:
            raise ValueError("ejected_in_round is required when team status is ejected or ghost")
        if self.status == TeamStatus.ACTIVE and self.ejected_in_round is not None:
            raise ValueError("active team must not have ejected_in_round set")
        return self


# 2. Participant
class Participant(ContractModel):
    """Team member record linked to a Team (contact excluded from public DTOs)."""

    participant_id: ParticipantId
    team_id: TeamId
    display_name: NonEmptyText
    skill_tier: SkillTier
    is_team_lead: bool = False
    joined_at_utc: UtcDatetime


# 3. GameRound
class GameRound(ContractModel):
    """Authoritative round lifecycle timing and flags supplied by Member 2."""

    round_id: RoundId
    event_id: EventId
    round_number: RoundNumber
    title: NonEmptyText
    phase: RoundPhase
    chaos_card: ChaosCard = ChaosCard.NONE
    is_double_time: bool = False
    reactor_enabled: bool = False
    cascade_allowed: bool = False
    last_stand_active: bool = False
    started_at_utc: UtcDatetime
    hard_stop_at_utc: UtcDatetime
    voting_open_at_utc: UtcDatetime
    voting_close_at_utc: UtcDatetime
    round_end_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _validate_round_timeline(self) -> Self:
        if not (
            self.started_at_utc
            < self.hard_stop_at_utc
            <= self.voting_open_at_utc
            < self.voting_close_at_utc
            <= self.round_end_at_utc
        ):
            raise ValueError(
                "Round timestamps must satisfy start < hard_stop <= voting_open "
                "< voting_close <= round_end"
            )
        if self.is_double_time and self.round_number != 5:
            raise ValueError("Double Time flag is only valid in round 5")
        if self.last_stand_active and self.round_number != 5:
            raise ValueError("Last Stand is only valid in round 5")
        return self


# 4. Submission
class Submission(ContractModel):
    """Validated team submission archive metadata (source bytes live in isolated staging)."""

    submission_id: SubmissionId
    event_id: EventId
    round_id: RoundId
    team_id: TeamId
    zone_id: ZoneId
    source: SubmissionSource
    status: SubmissionStatus
    archive_sha256: Sha256Hex
    compressed_bytes: int = Field(ge=1, le=25 * 1024 * 1024)
    uncompressed_bytes: int = Field(ge=1, le=200 * 1024 * 1024)
    file_count: int = Field(ge=1, le=500)
    manifest_version: NonEmptyText
    is_reactor_check: bool = False
    idempotency_key: IdempotencyKey
    client_commit_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{7,40}$")
    received_at_utc: UtcDatetime
    server_sequence: int = Field(ge=1, description="Monotonic ingress order for tie/first-3")


# 5. SubmissionJob
class SubmissionJob(ContractModel):
    """Durable queue job record with lease heartbeat fields for restart-safe recovery."""

    job_id: JobId
    submission_id: SubmissionId
    round_id: RoundId
    team_id: TeamId
    priority_lane: JobPriorityLane
    status: JobStatus
    attempt_count: int = Field(default=0, ge=0, le=20)
    max_attempts: int = Field(default=3, ge=1, le=10)
    runs_required: int = Field(default=3, ge=1, le=9)
    worker_id: StableId | None = None
    lease_token: StableId | None = None
    lease_expires_at_utc: UtcDatetime | None = None
    enqueued_at_utc: UtcDatetime
    started_at_utc: UtcDatetime | None = None
    completed_at_utc: UtcDatetime | None = None
    last_error_code: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _validate_job_lease(self) -> Self:
        if self.status in (JobStatus.LEASED, JobStatus.RUNNING):
            if self.worker_id is None or self.lease_token is None:
                raise ValueError("leased/running job requires worker_id and lease_token")
            if self.lease_expires_at_utc is None:
                raise ValueError("leased/running job requires lease_expires_at_utc")
        if self.status == JobStatus.COMPLETED and self.completed_at_utc is None:
            raise ValueError("completed job requires completed_at_utc")
        if self.attempt_count > self.max_attempts and self.status == JobStatus.RETRY_WAIT:
            raise ValueError("attempt_count cannot exceed max_attempts while in retry_wait")
        return self


# 6. TestResult
class TestResult(ContractModel):
    """Per-test execution result across median-of-three runs, with optional judge override."""

    __test__ = False

    submission_id: SubmissionId
    test_id: NonEmptyText
    visibility: TestVisibility
    bug_id: BugId | None = None
    run_number: int = Field(ge=1, le=9)
    outcome: TestOutcome
    duration_ms: int = Field(ge=0, le=120_000)
    is_median_selected: bool = False
    is_double_time_marked: bool = False
    overridden: bool = False
    override_outcome: TestOutcome | None = None
    override_reason: NonEmptyReason | None = None
    overridden_by: StableId | None = None
    overridden_at_utc: UtcDatetime | None = None

    @model_validator(mode="after")
    def _validate_override(self) -> Self:
        if self.overridden:
            if (
                self.override_outcome is None
                or self.override_reason is None
                or self.overridden_by is None
                or self.overridden_at_utc is None
            ):
                raise ValueError(
                    "overridden TestResult requires override_outcome, override_reason, "
                    "overridden_by, and overridden_at_utc"
                )
        elif any(
            val is not None
            for val in (
                self.override_outcome,
                self.override_reason,
                self.overridden_by,
                self.overridden_at_utc,
            )
        ):
            raise ValueError("override fields must be omitted when overridden=False")
        return self


# 7. BugMetadata
class BugMetadata(ContractModel):
    """Challenge content metadata provided by Member 5 (Orbit Mart)."""

    bug_id: BugId
    round_id: RoundId
    module_id: OrbitMartModule
    bug_kind: BugKind
    severity: int = Field(ge=0, le=3, description="Organic severity 1-3; 0 allowed for red_herring")
    hidden_test_ids: tuple[NonEmptyText, ...] = ()
    visible_test_ids: tuple[NonEmptyText, ...] = ()
    is_double_time_marked: bool = False
    title: NonEmptyText
    manifest_sha256: Sha256Hex

    @model_validator(mode="after")
    def _validate_bug_rules(self) -> Self:
        if self.bug_kind == BugKind.ORGANIC and not (1 <= self.severity <= 3):
            raise ValueError("organic bugs must have severity in 1..3")
        if self.bug_kind == BugKind.RED_HERRING and (
            self.severity != 0 or len(self.hidden_test_ids) > 0
        ):
            raise ValueError("red_herring entries must have severity=0 and no failing hidden tests")
        if self.bug_kind != BugKind.RED_HERRING and len(self.hidden_test_ids) == 0:
            raise ValueError("non-red-herring bugs must reference at least one hidden test ID")
        return self


# 8. SabotageEvent
class SabotageEvent(ContractModel):
    """Sabotage event emitted by Member 3 for scoring, Reactor checks, and evidence matching."""

    sabotage_id: SabotageId
    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    impostor_team_id: TeamId
    module_id: OrbitMartModule
    drop_window: DropWindow
    tier: SabotageTier
    change_type: SabotageChangeType
    heat: int = Field(ge=0, le=3)
    hidden_test_ids: tuple[NonEmptyText, ...] = ()
    is_cascade: bool = False
    cascade_pair_id: StableId | None = None
    is_red_herring: bool = False
    is_reactor: bool = False
    is_last_stand: bool = False
    dropped_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _validate_sabotage_invariants(self) -> Self:
        if self.is_cascade and self.cascade_pair_id is None:
            raise ValueError("cascade_pair_id is required when is_cascade=True")
        if not self.is_cascade and self.cascade_pair_id is not None:
            raise ValueError("cascade_pair_id must be omitted when is_cascade=False")
        if self.is_red_herring:
            if self.heat != 0 or self.is_reactor or self.is_cascade:
                raise ValueError("red_herring must have heat=0 and cannot be reactor or cascade")
            if self.hidden_test_ids:
                raise ValueError("red_herring must not carry failing hidden tests")
        if self.is_last_stand and (self.tier != SabotageTier.CRITICAL or self.heat != 0):
            raise ValueError("last_stand sabotage must be tier='critical' with heat=0")
        if self.is_reactor and self.tier != SabotageTier.CRITICAL:
            raise ValueError("reactor meltdown sabotage must be tier='critical'")
        return self


# 9. ScoreTransaction
class ScoreTransaction(ContractModel):
    """Immutable append-only centralized points ledger entry."""

    transaction_id: TransactionId
    event_id: EventId
    round_id: RoundId | None = None
    team_id: TeamId
    event_type: ScoringEventType
    source_system: LedgerSourceSystem
    points_delta: PointsDecimal
    reason: NonEmptyReason
    actor_id: StableId
    reference_id: StableId | None = None
    reverses_transaction_id: TransactionId | None = None
    idempotency_key: IdempotencyKey
    created_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _validate_transaction(self) -> Self:
        if self.event_type == ScoringEventType.REVERSAL and self.reverses_transaction_id is None:
            raise ValueError("reversal transaction requires reverses_transaction_id")
        if self.event_type == ScoringEventType.JUDGE_STRATEGY_SCORE and not (
            Decimal("0") <= self.points_delta <= Decimal("10")
        ):
            raise ValueError("single judge_strategy_score delta must be within 0..10")
        return self


# 10. TeamScore
class TeamScore(ContractModel):
    """Aggregated score projection for a team (total + category breakdown, exact Decimal)."""

    team_id: TeamId
    event_id: EventId
    zone_id: ZoneId
    total_points: PointsDecimal
    round_breakdown: dict[RoundNumber, PointsDecimal] = Field(default_factory=dict)
    category_breakdown: dict[ScoringEventType, PointsDecimal] = Field(default_factory=dict)
    round_5_hidden_tests_passed: int = Field(default=0, ge=0)
    hint_tokens_used: int = Field(default=0, ge=0, le=5)
    final_submission_at_utc: UtcDatetime | None = None
    rounds_survived: int = Field(default=0, ge=0, le=5)
    total_survival_share: Decimal = Field(
        default=Decimal("0.00"),
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=6,
    )
    computed_at_utc: UtcDatetime


# 11. Ballot
class Ballot(ContractModel):
    """Validated team voting ballot (suspect team OR Skip, never both, never self)."""

    ballot_id: BallotId
    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    voter_team_id: TeamId
    suspect_team_id: TeamId | None = None
    is_skip: bool = False
    module_id: OrbitMartModule | None = None
    drop_window: DropWindow | None = None
    idempotency_key: IdempotencyKey
    cast_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _validate_ballot_choice(self) -> Self:
        if self.is_skip and self.suspect_team_id is not None:
            raise ValueError("Skip ballot must not specify suspect_team_id")
        if not self.is_skip and self.suspect_team_id is None:
            raise ValueError("Non-skip ballot must specify suspect_team_id")
        if self.suspect_team_id is not None and self.suspect_team_id == self.voter_team_id:
            raise ValueError("A team cannot vote for itself")
        return self


# 12. VoteResult
class VoteResult(ContractModel):
    """Computed vote tally for a zone/round applying the exact one-third floor rule."""

    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    total_valid_votes: int = Field(ge=0)
    skip_votes: int = Field(ge=0)
    vote_counts_by_team: dict[TeamId, int] = Field(default_factory=dict)
    one_third_threshold_met: bool
    outcome: EjectionOutcome
    selected_team_id: TeamId | None = None
    tallied_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _validate_tally_consistency(self) -> Self:
        counted_sum = self.skip_votes + sum(self.vote_counts_by_team.values())
        if counted_sum != self.total_valid_votes:
            raise ValueError("skip_votes + sum(vote_counts_by_team) must equal total_valid_votes")
        if any(count < 0 for count in self.vote_counts_by_team.values()):
            raise ValueError("vote counts must be non-negative")
        if self.outcome == EjectionOutcome.CANDIDATE_SELECTED:
            if self.selected_team_id is None or not self.one_third_threshold_met:
                raise ValueError(
                    "candidate_selected requires selected_team_id and one_third_threshold_met=True"
                )
        elif self.selected_team_id is not None:
            raise ValueError("selected_team_id must be None when outcome is not candidate_selected")
        return self


# 13. Ejection
class Ejection(ContractModel):
    """Moderator-confirmed ejection record handed off to Member 2 for ghost transition."""

    ejection_id: StableId
    event_id: EventId
    round_id: RoundId
    zone_id: ZoneId
    target_team_id: TeamId | None = None
    vote_outcome: EjectionOutcome
    confirmation_status: EjectionConfirmationStatus
    confirmed_by: StableId | None = None
    confirmed_at_utc: UtcDatetime | None = None
    rejection_reason: NonEmptyReason | None = None
    revealed_role: TeamRole | None = None

    @model_validator(mode="after")
    def _validate_confirmation(self) -> Self:
        if self.confirmation_status == EjectionConfirmationStatus.CONFIRMED and (
            self.target_team_id is None
            or self.confirmed_by is None
            or self.confirmed_at_utc is None
        ):
            raise ValueError(
                "confirmed ejection requires target_team_id, confirmed_by, and confirmed_at_utc"
            )
        if self.confirmation_status == EjectionConfirmationStatus.REJECTED and (
            self.rejection_reason is None
            or self.confirmed_by is None
            or self.confirmed_at_utc is None
        ):
            raise ValueError(
                "rejected ejection requires rejection_reason, confirmed_by, and confirmed_at_utc"
            )
        if (
            self.confirmation_status != EjectionConfirmationStatus.CONFIRMED
            and self.revealed_role is not None
        ):
            raise ValueError("revealed_role must only be set after ejection confirmation")
        return self


# 14. LeaderboardEntry
class LeaderboardEntry(ContractModel):
    """Canonical leaderboard row with strict anti-spoiler guard on `revealed_role`."""

    rank: int = Field(ge=1)
    team_id: TeamId
    team_name: NonEmptyText
    zone_id: ZoneId
    total_points: PointsDecimal
    tie_break_status: TieBreakStatus = TieBreakStatus.RESOLVED
    tie_break_reason: NonEmptyReason | None = None
    is_finale_revealed: bool = False
    revealed_role: TeamRole | None = None
    round_5_hidden_tests_passed: int | None = Field(default=None, ge=0)
    hint_tokens_used: int | None = Field(default=None, ge=0, le=5)
    final_submission_at_utc: UtcDatetime | None = None
    rounds_survived: int | None = Field(default=None, ge=0, le=5)

    @model_validator(mode="after")
    def _prevent_premature_role_leak(self) -> Self:
        if not self.is_finale_revealed and self.revealed_role is not None:
            raise ValueError("revealed_role cannot be set before finale reveal")
        if self.tie_break_status == TieBreakStatus.JUDGE_RESOLVED and self.tie_break_reason is None:
            raise ValueError("judge_resolved tie-break requires tie_break_reason")
        return self


# 15. PrizeWinnerSlot & PrizeResult
class PrizeWinnerSlot(ContractModel):
    """Single prize slot determined after round 5 (amount nullable where PDF leaves TBD)."""

    place: int = Field(ge=1, le=3)
    target_role: TeamRole
    team_id: TeamId | None = None
    tie_break_status: TieBreakStatus = TieBreakStatus.RESOLVED
    amount: NonNegativePointsDecimal | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=8)


class PrizeResult(ContractModel):
    """Prize evaluation outcome driven by post-round-5 surviving Impostor share S."""

    event_id: EventId
    active_impostor_count: int = Field(ge=0)
    total_impostor_count: int = Field(ge=1)
    surviving_impostor_share: ShareDecimal
    bracket: PrizeBracket
    winners: tuple[PrizeWinnerSlot, ...] = Field(min_length=1, max_length=3)
    evaluated_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _validate_counts(self) -> Self:
        if self.active_impostor_count > self.total_impostor_count:
            raise ValueError("active_impostor_count cannot exceed total_impostor_count")
        computed = Decimal(self.active_impostor_count) / Decimal(self.total_impostor_count)
        if abs(computed - self.surviving_impostor_share) > Decimal("0.000002"):
            raise ValueError(
                "surviving_impostor_share must match active_impostor_count / total_impostor_count"
            )
        expected_bracket = (
            PrizeBracket.IMPOSTOR_HIGH
            if self.surviving_impostor_share >= Decimal("0.60")
            else PrizeBracket.BALANCED
            if self.surviving_impostor_share >= Decimal("0.20")
            else PrizeBracket.CREWMATE_DOMINANT
        )
        if self.bracket != expected_bracket:
            raise ValueError(
                f"bracket '{self.bracket}' does not match share {self.surviving_impostor_share} "
                f"(expected '{expected_bracket}')"
            )
        return self


# 16. AuditEvent
class AuditEvent(ContractModel):
    """Append-only hash-chain-ready audit log entry."""

    audit_id: AuditId
    event_id: EventId
    action: AuditAction
    actor_id: StableId
    actor_role: NonEmptyText
    resource_type: NonEmptyText
    resource_id: StableId
    reason: NonEmptyReason | None = None
    request_id: StableId | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    prev_hash: Sha256Hex | None = None
    entry_hash: Sha256Hex | None = None
    occurred_at_utc: UtcDatetime

    @model_validator(mode="after")
    def _require_reason_for_privileged_actions(self) -> Self:
        privileged = {
            AuditAction.FLAKY_TEST_OVERRIDDEN,
            AuditAction.LEDGER_TRANSACTION_POSTED,
            AuditAction.STRATEGY_SCORE_POSTED,
            AuditAction.ROLE_LEAK_VOIDED,
            AuditAction.EJECTION_REJECTED,
            AuditAction.TIE_BREAK_RESOLVED,
        }
        if self.action in privileged and self.reason is None:
            raise ValueError(f"reason is mandatory for audit action '{self.action}'")
        return self
