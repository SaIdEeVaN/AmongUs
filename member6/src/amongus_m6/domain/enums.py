"""Domain enumerations aligned with the specification and Dec 2026 allocation PDF."""

from __future__ import annotations

from enum import StrEnum


class TeamRole(StrEnum):
    """Secret in-game team roles (never exposed on public/team endpoints before reveal)."""

    CREWMATE = "crewmate"
    DETECTIVE = "detective"
    IMPOSTOR = "impostor"


class StaffRole(StrEnum):
    """Organizer and control-plane staff roles (per Member 1 allocation spec)."""

    HEAD_GAME_MASTER = "head_game_master"
    ZONE_MODERATOR = "zone_moderator"
    JUDGE = "judge"
    MC = "mc"
    TECHNICAL_VOLUNTEER = "technical_volunteer"
    ADMIN = "admin"


class TeamStatus(StrEnum):
    """Lifecycle status of a participating team."""

    ACTIVE = "active"
    EJECTED = "ejected"
    GHOST = "ghost"
    DISQUALIFIED = "disqualified"


class SkillTier(StrEnum):
    """Registration skill tier used by Member 1 for stratified zone/role assignment."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class RoundPhase(StrEnum):
    """30-minute round state machine phases (per Member 2 allocation spec)."""

    SCHEDULED = "scheduled"
    ACTIVE_CODING = "active_coding"  # 00:00-22:00
    CLUE_REVEAL = "clue_reveal"  # 22:00-25:00 (2 min in R4-R5)
    DISCUSSION = "discussion"  # 25:00-27:30
    VOTING = "voting"  # 27:30-29:00
    RESOLUTION = "resolution"  # 29:00-30:00
    FINALIZED = "finalized"
    PAUSED = "paused"
    FROZEN = "frozen"


class ChaosCard(StrEnum):
    """Per-round chaos card types (R1 none, R2-R5 per Member 2 spec)."""

    NONE = "none"
    COMMS_DOWN = "comms_down"
    DRIVER_SWAP = "driver_swap"
    RADIO_SILENCE = "radio_silence"
    DOUBLE_TIME = "double_time"


class OrbitMartModule(StrEnum):
    """PROVISIONAL Orbit Mart application modules (per Member 5 spec)."""

    BILLING = "billing"
    INVENTORY = "inventory"
    ACCOUNTS = "accounts"
    SHIPPING = "shipping"
    REPORTS = "reports"


class DropWindow(StrEnum):
    """Official sabotage drop windows within each round (relative to 00:00)."""

    W_04_00 = "04:00"
    W_09_00 = "09:00"
    W_14_00 = "14:00"


class SubmissionSource(StrEnum):
    """How a submission package arrived (Member 4 ship CLI, portal, or USB fallback)."""

    SHIP_CLI_MANUAL = "ship_cli_manual"
    SHIP_CLI_AUTO_HARD_STOP = "ship_cli_auto_hard_stop"
    TEAM_PORTAL = "team_portal"
    USB_FALLBACK = "usb_fallback"


class SubmissionStatus(StrEnum):
    """Canonical submission lifecycle states (Phase 6)."""

    RECEIVED = "received"
    VALIDATING = "validating"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobStatus(StrEnum):
    """Durable queue state machine for background scoring jobs."""

    PENDING = "pending"
    LEASED = "leased"
    RUNNING = "running"
    COMPLETED = "completed"
    RETRY_WAIT = "retry_wait"
    FAILED_FINAL = "failed_final"
    DEAD_LETTER = "dead_letter"
    SUPERSEDED = "superseded"
    CANCELLED = "cancelled"


class JobPriorityLane(StrEnum):
    """Scheduling lanes ensuring Reactor checks do not starve behind batch uploads."""

    REACTOR_FIX = "reactor_fix"
    STANDARD_SUBMISSION = "standard_submission"
    ROUND_END_BATCH = "round_end_batch"
    REJUDGE = "rejudge"


class TestVisibility(StrEnum):
    """Classification of test cases in Member 5 manifests."""

    __test__ = False

    VISIBLE = "visible"
    HIDDEN = "hidden"
    REACTOR_HIDDEN = "reactor_hidden"


class TestOutcome(StrEnum):
    """Outcome of executing a single test case inside the sandbox."""

    __test__ = False

    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    TIMEOUT = "timeout"
    SKIPPED = "skipped"
    INTEGRITY_ERROR = "integrity_error"


class BugKind(StrEnum):
    """Taxonomy of bugs and sabotage patches tracked by Member 5 and Member 3."""

    ORGANIC = "organic"
    SABOTAGE = "sabotage"
    REACTOR = "reactor"
    CASCADE = "cascade"
    RED_HERRING = "red_herring"


class SabotageTier(StrEnum):
    """Sabotage severity tiers (Minor 10 / heat 1, Major 20 / heat 2, Critical 35 / heat 3)."""

    MINOR = "minor"
    MAJOR = "major"
    CRITICAL = "critical"


class SabotageChangeType(StrEnum):
    """Eight reusable sabotage patterns listed in Member 5 spec (provisional)."""

    CONSTANT_CHANGE = "constant_change"
    OFF_BY_ONE = "off_by_one"
    FLIPPED_COMPARISON = "flipped_comparison"
    WRONG_ROUNDING = "wrong_rounding"
    SWAPPED_ARGUMENTS = "swapped_arguments"
    MISSING_VALIDATION = "missing_validation"
    STALE_CACHE = "stale_cache"
    TIMEZONE_OFFSET = "timezone_offset"
    WILDCARD = "wildcard"
    RED_HERRING = "red_herring"


class ScoringEventType(StrEnum):
    """Centralized points ledger event taxonomy (no scoring formulas executed in Phase 2)."""

    # Crewmate / Detective / Ghost scoring events (Module 2)
    ORGANIC_BUG_FIX = "organic_bug_fix"
    SABOTAGE_BUG_FIX = "sabotage_bug_fix"
    SABOTAGE_FIRST_THREE_BONUS = "sabotage_first_three_bonus"
    ALL_VISIBLE_GREEN = "all_visible_green"
    LINT_CLEAN = "lint_clean"
    ROUND_SURVIVAL_CREWMATE = "round_survival_crewmate"
    DOUBLE_TIME_BONUS = "double_time_bonus"

    # Impostor scoring events (Module 3)
    IMPOSTOR_SABOTAGE = "impostor_sabotage"
    IMPOSTOR_CASCADE_BONUS = "impostor_cascade_bonus"
    IMPOSTOR_ROUND_SURVIVAL = "impostor_round_survival"
    IMPOSTOR_EJECTION_CREDIT = "impostor_ejection_credit"
    IMPOSTOR_ORGANIC_FIX = "impostor_organic_fix"

    # Voting events (Module 4)
    VOTE_CORRECT_IMPOSTOR = "vote_correct_impostor"
    VOTE_EVIDENCE_BONUS = "vote_evidence_bonus"

    # Cross-member ledger debits/credits (Allocation PDF); enum value is not a secret token.
    HINT_TOKEN_COST = "hint_token_cost"  # noqa: S105  # nosec B105
    SMEAR_TIP_COST = "smear_tip_cost"  # Member 3 (-15 pts)
    REACTOR_UNFIXED_PENALTY = "reactor_unfixed_penalty"  # Member 2 (-10 pts)
    REACTOR_FIRST_THREE_BONUS = "reactor_first_three_bonus"  # Member 2 (+10 pts)
    CHEATING_SANCTION_PENALTY = "cheating_sanction_penalty"  # Member 1 (-20 pts)

    # Judge / Admin / Audit adjustments
    JUDGE_STRATEGY_SCORE = "judge_strategy_score"  # max 10 per game
    FLAKY_TEST_OVERRIDE = "flaky_test_override"
    MANUAL_ADJUSTMENT = "manual_adjustment"
    ROLE_LEAK_VOID = "role_leak_void"
    REVERSAL = "reversal"


class LedgerSourceSystem(StrEnum):
    """Module/actor originating a centralized ledger transaction."""

    MEMBER_1_PLATFORM = "member_1_platform"
    MEMBER_2_ROUND_ENGINE = "member_2_round_engine"
    MEMBER_3_SABOTAGE = "member_3_sabotage"
    MEMBER_6_SCORING = "member_6_scoring"
    MEMBER_6_VOTING = "member_6_voting"
    MEMBER_8_JUDGE_ADMIN = "member_8_judge_admin"


class EjectionOutcome(StrEnum):
    """Result of vote tally before moderator confirmation."""

    NO_QUORUM = "no_quorum"
    TIE = "tie"
    SKIP_LED = "skip_led"
    CANDIDATE_SELECTED = "candidate_selected"


class EjectionConfirmationStatus(StrEnum):
    """Two-step moderator confirmation state for ejections."""

    NOT_APPLICABLE = "not_applicable"
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class TieBreakStatus(StrEnum):
    """Tie-breaking resolution status for leaderboards and certificates."""

    RESOLVED = "resolved"
    PENDING_JUDGE = "pending_judge"
    JUDGE_RESOLVED = "judge_resolved"


class PrizeBracket(StrEnum):
    """Prize rule bracket determined by surviving Impostor share S after round 5."""

    IMPOSTOR_HIGH = "impostor_high"  # S >= 60%
    BALANCED = "balanced"  # 20% <= S < 60%
    CREWMATE_DOMINANT = "crewmate_dominant"  # S < 20%


class CertificateKind(StrEnum):
    """Certificate award categories defined in Module 5."""

    TOP_TEAM_IN_ZONE = "top_team_in_zone"
    BEST_DETECTIVE = "best_detective"


class AuditAction(StrEnum):
    """High-value audited actions recorded in the append-only audit log."""

    SUBMISSION_RECEIVED = "submission_received"
    SUBMISSION_REJECTED = "submission_rejected"
    SUBMISSION_STATUS_CHANGED = "submission_status_changed"
    SUBMISSION_CANCELLED = "submission_cancelled"
    REACTOR_CHECK_REQUESTED = "reactor_check_requested"
    FLAKY_TEST_OVERRIDDEN = "flaky_test_overridden"
    LEDGER_TRANSACTION_POSTED = "ledger_transaction_posted"
    STRATEGY_SCORE_POSTED = "strategy_score_posted"
    ROLE_LEAK_VOIDED = "role_leak_voided"
    BALLOT_CAST = "ballot_cast"
    VOTE_TALLIED = "vote_tallied"
    EJECTION_CONFIRMED = "ejection_confirmed"
    EJECTION_REJECTED = "ejection_rejected"
    TIE_BREAK_RESOLVED = "tie_break_resolved"
    PRIZE_RESULTS_PUBLISHED = "prize_results_published"
    EXPORT_GENERATED = "export_generated"
    MANUAL_FALLBACK_IMPORTED = "manual_fallback_imported"
