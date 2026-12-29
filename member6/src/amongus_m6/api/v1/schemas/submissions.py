"""Request/response schemas for submissions, jobs, Reactor checks, and flaky-test overrides."""

from __future__ import annotations

from pydantic import Field

from amongus_m6.api.v1.schemas.common import RequestSchema, ResponseSchema
from amongus_m6.domain.enums import (
    JobPriorityLane,
    JobStatus,
    SubmissionSource,
    SubmissionStatus,
    TestOutcome,
    TestVisibility,
)
from amongus_m6.domain.identifiers import (
    BugId,
    EventId,
    IdempotencyKey,
    JobId,
    NonEmptyReason,
    NonEmptyText,
    RoundId,
    SabotageId,
    Sha256Hex,
    SubmissionId,
    TeamId,
    UtcDatetime,
    ZoneId,
)


class SubmissionIntakeRequest(RequestSchema):
    """PROVISIONAL metadata payload accompanying a Member 4/7 submission upload."""

    event_id: EventId
    round_id: RoundId
    source: SubmissionSource
    manifest_version: NonEmptyText
    archive_sha256: Sha256Hex
    compressed_bytes: int = Field(ge=1, le=5 * 1024 * 1024)
    file_count: int = Field(ge=1, le=200)
    idempotency_key: IdempotencyKey
    client_commit_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{7,40}$")


class SubmissionAcceptedResponse(ResponseSchema):
    """202 Accepted receipt returned when a submission is durably queued."""

    submission_id: SubmissionId
    job_id: JobId
    status: SubmissionStatus
    priority_lane: JobPriorityLane
    status_url: str
    received_at_utc: UtcDatetime


class SubmissionResponse(ResponseSchema):
    """Team/admin submission status view."""

    submission_id: SubmissionId
    event_id: EventId
    round_id: RoundId
    team_id: TeamId
    zone_id: ZoneId
    source: SubmissionSource
    status: SubmissionStatus
    archive_sha256: Sha256Hex
    is_reactor_check: bool
    received_at_utc: UtcDatetime


class SubmissionJobResponse(ResponseSchema):
    """Durable queue job status response (used by Member 7 status polling and Member 8 health)."""

    job_id: JobId
    submission_id: SubmissionId
    round_id: RoundId
    priority_lane: JobPriorityLane
    status: JobStatus
    attempt_count: int = Field(ge=0)
    max_attempts: int = Field(ge=1)
    enqueued_at_utc: UtcDatetime
    started_at_utc: UtcDatetime | None = None
    completed_at_utc: UtcDatetime | None = None


class ReactorCheckRequest(RequestSchema):
    """PROVISIONAL on-demand Reactor fix check request (Member 2 / Member 7)."""

    event_id: EventId
    round_id: RoundId
    sabotage_id: SabotageId
    archive_sha256: Sha256Hex
    idempotency_key: IdempotencyKey


class TestResultPublicResponse(ResponseSchema):
    """Team-safe test result summary (omits hidden test IDs and secret assertions)."""

    __test__ = False

    submission_id: SubmissionId
    visibility: TestVisibility
    outcome: TestOutcome
    duration_ms: int = Field(ge=0)
    is_median_selected: bool


class TestResultJudgeResponse(ResponseSchema):
    """Judge/admin test result detail including hidden test ID and override history."""

    __test__ = False

    submission_id: SubmissionId
    test_id: NonEmptyText
    visibility: TestVisibility
    bug_id: BugId | None = None
    run_number: int = Field(ge=1, le=9)
    outcome: TestOutcome
    duration_ms: int = Field(ge=0)
    is_median_selected: bool
    is_double_time_marked: bool
    overridden: bool
    override_outcome: TestOutcome | None = None
    override_reason: NonEmptyReason | None = None


class FlakyTestOverrideRequest(RequestSchema):
    """Judge override for a flaky test (mandatory logged reason)."""

    submission_id: SubmissionId
    test_id: NonEmptyText
    override_outcome: TestOutcome
    reason: NonEmptyReason
    idempotency_key: IdempotencyKey
