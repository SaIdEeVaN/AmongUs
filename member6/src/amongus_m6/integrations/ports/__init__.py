"""PROVISIONAL integration port protocols for sibling modules (Members 1-5, 7, 8).

Every contract in this module is PROVISIONAL until mutually confirmed with the
respective member owner. No undocumented external API format is assumed final.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from pydantic import Field

from amongus_m6.domain.contracts import (
    AuditEvent,
    BugMetadata,
    ContractModel,
    Ejection,
    GameRound,
    Participant,
    SabotageEvent,
    Team,
)
from amongus_m6.domain.enums import OrbitMartModule
from amongus_m6.domain.identifiers import NonEmptyText, RoundId, Sha256Hex, TeamId, ZoneId

if TYPE_CHECKING:
    from amongus_m6.core.security import AuthPrincipal


class TestManifest(ContractModel):
    """PROVISIONAL challenge content manifest supplied by Member 5 (Orbit Mart)."""

    __test__ = False

    manifest_version: NonEmptyText
    round_id: RoundId
    sha256: Sha256Hex
    modules: tuple[OrbitMartModule, ...] = Field(min_length=1)
    allowlist_paths: tuple[NonEmptyText, ...] = Field(min_length=1)
    visible_test_ids: tuple[NonEmptyText, ...] = ()
    hidden_test_ids: tuple[NonEmptyText, ...] = ()
    bugs: tuple[BugMetadata, ...] = ()
    lint_baseline_sha256: Sha256Hex | None = None
    double_time_test_id: NonEmptyText | None = None


class SubmissionPackageSpec(ContractModel):
    """PROVISIONAL submission archive metadata contract expected from Member 4 ship CLI."""

    schema_version: NonEmptyText
    archive_format: NonEmptyText = "zip"
    max_compressed_bytes: int = Field(gt=0)
    required_manifest_fields: tuple[NonEmptyText, ...]


class IdentityAndTeamPort(Protocol):
    """PROVISIONAL Member 1 contract: auth, team directory, participants, and audit sink."""

    def verify_session(self, token: str) -> AuthPrincipal | None:
        """Verify caller session token and return an AuthPrincipal or None."""
        ...

    def get_team(self, team_id: TeamId) -> Team | None:
        """Fetch canonical team metadata (internal view; callers must apply anti-spoiler DTOs)."""
        ...

    def list_zone_teams(self, zone_id: ZoneId) -> tuple[Team, ...]:
        """Return teams assigned to the specified zone."""
        ...

    def list_event_teams(self, event_id: str) -> tuple[Team, ...]:
        """Return all teams registered for an event."""
        ...

    def list_team_participants(self, team_id: TeamId) -> tuple[Participant, ...]:
        """Return participants belonging to a team."""
        ...

    def append_audit_event(self, event: AuditEvent) -> None:
        """Append an immutable audit record (update/delete prohibited)."""
        ...


class RoundLifecyclePort(Protocol):
    """PROVISIONAL Member 2 contract: round timing, chaos flags, and ejection hand-off."""

    def get_round(self, round_id: RoundId) -> GameRound | None:
        """Return authoritative round schedule and chaos-card flags."""
        ...

    def notify_ejection_confirmed(self, ejection: Ejection) -> None:
        """Emit a moderator-confirmed ejection record for ghost transition & role reveal."""
        ...


class SabotageEventsPort(Protocol):
    """PROVISIONAL Member 3 contract: sabotage event feed for scoring & evidence checks."""

    def list_round_sabotages(
        self,
        round_id: RoundId,
        *,
        zone_id: ZoneId | None = None,
    ) -> tuple[SabotageEvent, ...]:
        """Return sabotage events for a round, optionally filtered by zone."""
        ...


class SubmissionPackagePort(Protocol):
    """PROVISIONAL Member 4 contract: ship CLI archive schema discovery."""

    def supported_schema_versions(self) -> tuple[str, ...]:
        """Return supported submission archive manifest versions."""
        ...

    def get_package_spec(self, schema_version: str) -> SubmissionPackageSpec | None:
        """Return archive specification metadata for a given schema version."""
        ...


class TestManifestPort(Protocol):
    """PROVISIONAL Member 5 contract: Orbit Mart hidden-test manifests & bug metadata."""

    def get_manifest(self, round_id: RoundId) -> TestManifest | None:
        """Return versioned test manifest metadata for a round."""
        ...

    def list_bugs(self, round_id: RoundId) -> tuple[BugMetadata, ...]:
        """Return bug metadata entries (severity 1-3 for organic) for a round."""
        ...


class TeamPortalContractPort(Protocol):
    """PROVISIONAL Member 7 frontend integration contract descriptor."""

    def contract_version(self) -> str:
        """Return the provisional Member 7 API contract version."""
        ...


class AdminConsoleContractPort(Protocol):
    """PROVISIONAL Member 8 projector/moderator/admin integration contract descriptor."""

    def contract_version(self) -> str:
        """Return the provisional Member 8 API contract version."""
        ...
