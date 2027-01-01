"""In-memory mock adapters for Members 1-5, 7, and 8 (PROVISIONAL Phase 2 contracts).

All adapters are deterministic, seedable for unit/contract testing, fail-closed on
unknown auth tokens or missing entities, and contain zero scoring execution logic.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from amongus_m6.domain.enums import EjectionConfirmationStatus
from amongus_m6.integrations.ports import SubmissionPackageSpec, TestManifest

if TYPE_CHECKING:
    from amongus_m6.core.security import AuthPrincipal
    from amongus_m6.domain.contracts import (
        AuditEvent,
        BugMetadata,
        Ejection,
        GameRound,
        Participant,
        SabotageEvent,
        Team,
    )
    from amongus_m6.domain.identifiers import RoundId, TeamId, ZoneId


class MockIdentityAndTeamAdapter:
    """Mock Member 1 adapter — fail-closed sessions, team/participant lookup, append-only audit."""

    def __init__(
        self,
        *,
        teams: tuple[Team, ...] = (),
        participants: tuple[Participant, ...] = (),
        sessions: dict[str, AuthPrincipal] | None = None,
    ) -> None:
        self._teams: dict[str, Team] = {team.team_id: team for team in teams}
        self._participants_by_team: dict[str, list[Participant]] = {}
        for participant in participants:
            self._participants_by_team.setdefault(participant.team_id, []).append(participant)
        self._sessions: dict[str, AuthPrincipal] = dict(sessions or {})
        self._audit_events: list[AuditEvent] = []

    def register_team(self, team: Team) -> None:
        self._teams[team.team_id] = team

    def register_participant(self, participant: Participant) -> None:
        self._participants_by_team.setdefault(participant.team_id, []).append(participant)

    def register_session(self, token: str, principal: AuthPrincipal) -> None:
        self._sessions[token] = principal

    def verify_session(self, token: str) -> AuthPrincipal | None:
        return self._sessions.get(token)

    def get_team(self, team_id: TeamId) -> Team | None:
        return self._teams.get(team_id)

    def list_zone_teams(self, zone_id: ZoneId) -> tuple[Team, ...]:
        return tuple(team for team in self._teams.values() if team.zone_id == zone_id)

    def list_event_teams(self, event_id: str) -> tuple[Team, ...]:
        return tuple(team for team in self._teams.values() if team.event_id == event_id)

    def list_team_participants(self, team_id: TeamId) -> tuple[Participant, ...]:
        return tuple(self._participants_by_team.get(team_id, ()))

    def append_audit_event(self, event: AuditEvent) -> None:
        self._audit_events.append(event)

    @property
    def audit_events(self) -> tuple[AuditEvent, ...]:
        """Read-only snapshot of appended audit events (prevents caller mutation)."""
        return tuple(self._audit_events)


class MockRoundLifecycleAdapter:
    """Mock Member 2 adapter providing round snapshots and recording confirmed ejections."""

    def __init__(self, *, rounds: tuple[GameRound, ...] = ()) -> None:
        self._rounds: dict[str, GameRound] = {item.round_id: item for item in rounds}
        self._confirmed_ejections: list[Ejection] = []

    def register_round(self, game_round: GameRound) -> None:
        self._rounds[game_round.round_id] = game_round

    def get_round(self, round_id: RoundId) -> GameRound | None:
        return self._rounds.get(round_id)

    def notify_ejection_confirmed(self, ejection: Ejection) -> None:
        if ejection.confirmation_status != EjectionConfirmationStatus.CONFIRMED:
            raise ValueError("Only moderator-confirmed ejections may be emitted to Member 2")
        self._confirmed_ejections.append(ejection)

    @property
    def confirmed_ejections(self) -> tuple[Ejection, ...]:
        return tuple(self._confirmed_ejections)


class MockSabotageEventsAdapter:
    """Mock Member 3 adapter serving seeded sabotage events per round/zone."""

    def __init__(self, *, events: tuple[SabotageEvent, ...] = ()) -> None:
        self._events: list[SabotageEvent] = list(events)

    def add_event(self, event: SabotageEvent) -> None:
        self._events.append(event)

    def list_round_sabotages(
        self,
        round_id: RoundId,
        *,
        zone_id: ZoneId | None = None,
    ) -> tuple[SabotageEvent, ...]:
        return tuple(
            event
            for event in self._events
            if event.round_id == round_id and (zone_id is None or event.zone_id == zone_id)
        )


class MockSubmissionPackageAdapter:
    """Mock Member 4 adapter advertising provisional ship CLI package specs."""

    def __init__(self) -> None:
        self._specs: dict[str, SubmissionPackageSpec] = {
            "1.0-provisional": SubmissionPackageSpec(
                schema_version="1.0-provisional",
                archive_format="zip",
                max_compressed_bytes=5 * 1024 * 1024,
                required_manifest_fields=(
                    "event_id",
                    "round_id",
                    "source",
                    "manifest_version",
                    "archive_sha256",
                    "idempotency_key",
                ),
            )
        }

    def supported_schema_versions(self) -> tuple[str, ...]:
        return tuple(self._specs.keys())

    def get_package_spec(self, schema_version: str) -> SubmissionPackageSpec | None:
        return self._specs.get(schema_version)


class MockTestManifestAdapter:
    """Mock Member 5 adapter serving seeded Orbit Mart manifests and bug metadata."""

    def __init__(self, *, manifests: tuple[TestManifest, ...] = ()) -> None:
        self._manifests: dict[str, TestManifest] = {item.round_id: item for item in manifests}

    def register_manifest(self, manifest: TestManifest) -> None:
        self._manifests[manifest.round_id] = manifest

    def get_manifest(self, round_id: RoundId) -> TestManifest | None:
        return self._manifests.get(round_id)

    def list_bugs(self, round_id: RoundId) -> tuple[BugMetadata, ...]:
        manifest = self._manifests.get(round_id)
        return manifest.bugs if manifest is not None else ()


class MockTeamPortalContractAdapter:
    """Mock Member 7 contract metadata adapter."""

    def contract_version(self) -> str:
        return "v1-provisional"


class MockAdminConsoleContractAdapter:
    """Mock Member 8 contract metadata adapter."""

    def contract_version(self) -> str:
        return "v1-provisional"
