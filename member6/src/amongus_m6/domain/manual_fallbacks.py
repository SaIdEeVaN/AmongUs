"""Pure manual-fallback helpers: USB folder packer, Google Forms CSV import, Sheets vote export.

Zero FastAPI, Docker, or SQLAlchemy imports. Enforces strict allowlisting, symlink
rejection, CSV size/row caps, and OWASP spreadsheet formula-injection neutralization.
"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from amongus_m6.domain.contracts import Ballot, VoteResult
from amongus_m6.domain.enums import DropWindow, OrbitMartModule
from amongus_m6.domain.prizes import sanitize_csv_cell

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Set

MAX_FORMS_CSV_BYTES = 1 * 1024 * 1024
MAX_FORMS_CSV_ROWS = 500
DEFAULT_USB_MAX_FILE_BYTES = 512 * 1024
DEFAULT_USB_MAX_TOTAL_BYTES = 5 * 1024 * 1024
DEFAULT_USB_MAX_FILES = 200

_VOTER_HEADERS = ("voter_team_id", "team_id", "team", "your team")
_CHOICE_HEADERS = ("suspect_team_id", "suspect", "vote", "who do you vote for?")
_MODULE_HEADERS = ("module_id", "module", "suspected module")
_WINDOW_HEADERS = ("drop_window", "time_window", "time window", "window", "drop window")
_TIMESTAMP_HEADERS = ("timestamp", "cast_at_utc", "submitted_at")

_MODULES_BY_VALUE = {item.value: item for item in OrbitMartModule}
_WINDOWS_BY_VALUE = {item.value: item for item in DropWindow}


@dataclass(frozen=True, slots=True)
class FormsRowError:
    """Validation issue found on a single Google Forms CSV row."""

    row_number: int
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class FormsImportResult:
    """Result of parsing a Google Forms voting fallback CSV."""

    ballots: tuple[Ballot, ...]
    errors: tuple[FormsRowError, ...]


def _normalize_header(name: str) -> str:
    return " ".join(name.strip().lower().replace("\ufeff", "").split())


def _pick_column(header_map: Mapping[str, str], candidates: tuple[str, ...]) -> str | None:
    for cand in candidates:
        if cand in header_map:
            return header_map[cand]
    return None


def _parse_iso_utc(raw: str, fallback: datetime) -> datetime | None:
    cleaned = raw.strip()
    if not cleaned:
        return fallback.astimezone(UTC)
    normalized = cleaned[:-1] + "+00:00" if cleaned.endswith("Z") else cleaned
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_google_forms_votes_csv(
    csv_text: str,
    *,
    event_id: str,
    round_id: str,
    zone_id: str,
    default_cast_at_utc: datetime,
    active_voter_team_ids: Set[str],
    zone_team_ids: Set[str],
) -> FormsImportResult:
    """Parse and validate a Google Forms CSV export into deterministic Ballot objects."""
    encoded = csv_text.encode("utf-8")
    if len(encoded) > MAX_FORMS_CSV_BYTES:
        return FormsImportResult(
            ballots=(),
            errors=(
                FormsRowError(0, "CSV_TOO_LARGE", "CSV exceeds maximum allowed size (1 MiB)."),
            ),
        )
    if not csv_text.strip():
        return FormsImportResult(
            ballots=(),
            errors=(FormsRowError(0, "EMPTY_CSV", "CSV content is empty."),),
        )

    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return FormsImportResult(
            ballots=(),
            errors=(FormsRowError(0, "MISSING_HEADER", "CSV is missing a header row."),),
        )

    header_map = {_normalize_header(col): col for col in reader.fieldnames if col is not None}
    voter_col = _pick_column(header_map, _VOTER_HEADERS)
    choice_col = _pick_column(header_map, _CHOICE_HEADERS)
    module_col = _pick_column(header_map, _MODULE_HEADERS)
    window_col = _pick_column(header_map, _WINDOW_HEADERS)
    ts_col = _pick_column(header_map, _TIMESTAMP_HEADERS)

    missing_cols: list[FormsRowError] = []
    if voter_col is None:
        missing_cols.append(
            FormsRowError(
                0,
                "MISSING_VOTER_COLUMN",
                f"Expected one of voter columns: {', '.join(_VOTER_HEADERS)}.",
            )
        )
    if choice_col is None:
        missing_cols.append(
            FormsRowError(
                0,
                "MISSING_CHOICE_COLUMN",
                f"Expected one of vote columns: {', '.join(_CHOICE_HEADERS)}.",
            )
        )
    if missing_cols or voter_col is None or choice_col is None:
        return FormsImportResult(ballots=(), errors=tuple(missing_cols))

    ballots: list[Ballot] = []
    errors: list[FormsRowError] = []
    seen_voters: set[str] = set()

    for row_number, raw_row in enumerate(reader, start=2):
        if row_number - 1 > MAX_FORMS_CSV_ROWS:
            errors.append(
                FormsRowError(
                    row_number,
                    "TOO_MANY_ROWS",
                    f"CSV exceeds maximum allowed row count ({MAX_FORMS_CSV_ROWS}).",
                )
            )
            break

        voter = (raw_row.get(voter_col) or "").strip()
        choice = (raw_row.get(choice_col) or "").strip()
        if not voter and not choice:
            continue
        if not voter:
            errors.append(FormsRowError(row_number, "MISSING_VOTER", "Voter team ID is blank."))
            continue
        if voter not in zone_team_ids:
            errors.append(
                FormsRowError(
                    row_number,
                    "UNKNOWN_VOTER",
                    f"Voter team '{voter}' does not belong to zone '{zone_id}'.",
                )
            )
            continue
        if voter not in active_voter_team_ids:
            errors.append(
                FormsRowError(
                    row_number,
                    "INELIGIBLE_VOTER",
                    f"Team '{voter}' is not active and cannot vote.",
                )
            )
            continue
        if voter in seen_voters:
            errors.append(
                FormsRowError(
                    row_number,
                    "DUPLICATE_VOTER",
                    f"Duplicate ballot for team '{voter}' in CSV.",
                )
            )
            continue
        if not choice:
            errors.append(FormsRowError(row_number, "MISSING_CHOICE", "Vote choice is blank."))
            continue

        is_skip = choice.lower() == "skip"
        suspect_team_id: str | None = None
        if not is_skip:
            if choice not in zone_team_ids:
                errors.append(
                    FormsRowError(
                        row_number,
                        "UNKNOWN_SUSPECT",
                        f"Suspect team '{choice}' does not belong to zone '{zone_id}'.",
                    )
                )
                continue
            if choice == voter:
                errors.append(
                    FormsRowError(row_number, "SELF_VOTE", f"Team '{voter}' cannot vote for self.")
                )
                continue
            suspect_team_id = choice

        module_id: OrbitMartModule | None = None
        if module_col is not None:
            raw_mod = (raw_row.get(module_col) or "").strip().lower()
            if raw_mod:
                module_id = _MODULES_BY_VALUE.get(raw_mod)
                if module_id is None:
                    errors.append(
                        FormsRowError(
                            row_number,
                            "INVALID_MODULE",
                            f"Unknown module '{raw_mod}'.",
                        )
                    )
                    continue

        drop_window: DropWindow | None = None
        if window_col is not None:
            raw_win = (raw_row.get(window_col) or "").strip()
            if raw_win:
                drop_window = _WINDOWS_BY_VALUE.get(raw_win)
                if drop_window is None:
                    errors.append(
                        FormsRowError(
                            row_number,
                            "INVALID_WINDOW",
                            f"Unknown drop window '{raw_win}'.",
                        )
                    )
                    continue

        cast_at = default_cast_at_utc.astimezone(UTC)
        if ts_col is not None:
            parsed_ts = _parse_iso_utc(raw_row.get(ts_col) or "", default_cast_at_utc)
            if parsed_ts is None:
                errors.append(
                    FormsRowError(
                        row_number,
                        "INVALID_TIMESTAMP",
                        "Timestamp must be ISO-8601 format.",
                    )
                )
                continue
            cast_at = parsed_ts

        digest_src = (
            f"{event_id}\x1f{round_id}\x1f{zone_id}\x1f{voter}\x1f"
            f"{'skip' if is_skip else suspect_team_id}\x1f"
            f"{module_id.value if module_id else ''}\x1f"
            f"{drop_window.value if drop_window else ''}"
        )
        digest = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:32]
        seen_voters.add(voter)
        ballots.append(
            Ballot(
                ballot_id=f"bal-gf-{digest[:24]}",
                event_id=event_id,
                round_id=round_id,
                zone_id=zone_id,
                voter_team_id=voter,
                suspect_team_id=suspect_team_id,
                is_skip=is_skip,
                module_id=module_id,
                drop_window=drop_window,
                idempotency_key=f"gf:{digest}",
                cast_at_utc=cast_at,
            )
        )

    return FormsImportResult(ballots=tuple(ballots), errors=tuple(errors))


def render_votes_sheets_csv(
    *,
    event_id: str,
    round_id: str,
    zone_id: str,
    ballots: tuple[Ballot, ...],
    vote_result: VoteResult | None,
) -> str:
    """Render Google Sheets-compatible, formula-safe CSV with tally & one-third floor columns."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "event_id",
            "round_id",
            "zone_id",
            "ballot_id",
            "voter_team_id",
            "vote_choice",
            "module_id",
            "drop_window",
            "cast_at_utc",
            "total_valid_votes",
            "skip_votes",
            "one_third_threshold_met",
            "tally_outcome",
            "selected_team_id",
        ]
    )
    total_valid = vote_result.total_valid_votes if vote_result is not None else len(ballots)
    skip_votes = (
        vote_result.skip_votes if vote_result is not None else sum(1 for b in ballots if b.is_skip)
    )
    threshold = str(vote_result.one_third_threshold_met) if vote_result is not None else ""
    outcome = vote_result.outcome.value if vote_result is not None else ""
    selected = vote_result.selected_team_id if vote_result is not None else ""

    for ballot in sorted(ballots, key=lambda b: (b.cast_at_utc, b.ballot_id)):
        choice = "SKIP" if ballot.is_skip else (ballot.suspect_team_id or "")
        writer.writerow(
            [
                sanitize_csv_cell(event_id),
                sanitize_csv_cell(round_id),
                sanitize_csv_cell(zone_id),
                sanitize_csv_cell(ballot.ballot_id),
                sanitize_csv_cell(ballot.voter_team_id),
                sanitize_csv_cell(choice),
                sanitize_csv_cell(ballot.module_id.value if ballot.module_id else ""),
                sanitize_csv_cell(ballot.drop_window.value if ballot.drop_window else ""),
                sanitize_csv_cell(ballot.cast_at_utc.astimezone(UTC).isoformat()),
                sanitize_csv_cell(total_valid),
                sanitize_csv_cell(skip_votes),
                sanitize_csv_cell(threshold),
                sanitize_csv_cell(outcome),
                sanitize_csv_cell(selected),
            ]
        )
    return buf.getvalue()


@dataclass(frozen=True, slots=True)
class UsbFolderPackResult:
    """Validated ZIP archive packed deterministically from an untrusted USB drop folder."""

    archive_bytes: bytes
    archive_sha256: str
    included_files: tuple[str, ...]
    skipped_files: tuple[str, ...]


def pack_usb_submission_folder(
    folder_path: Path | str,
    *,
    allowlist_paths: Iterable[str],
    max_file_bytes: int = DEFAULT_USB_MAX_FILE_BYTES,
    max_total_bytes: int = DEFAULT_USB_MAX_TOTAL_BYTES,
    max_files: int = DEFAULT_USB_MAX_FILES,
) -> UsbFolderPackResult:
    """Securely pack only allowlisted regular files from a USB folder into a ZIP archive.

    Refuses symlinks, traversal paths, dotfiles, and oversized files/archives.
    """
    root = Path(folder_path)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"USB submission folder does not exist: {root}")
    if root.is_symlink():
        raise ValueError("USB submission root path must not be a symlink.")
    resolved_root = root.resolve()

    normalized_allowlist = {
        PurePosixPath(p.replace("\\", "/").lstrip("./")).as_posix()
        for p in allowlist_paths
        if p.strip()
    }
    if not normalized_allowlist:
        raise ValueError("allowlist_paths must be non-empty.")

    included: list[tuple[str, bytes]] = []
    skipped: list[str] = []
    total_bytes = 0

    for dirpath, dirnames, filenames in os.walk(resolved_root, followlinks=False):
        current_dir = Path(dirpath)
        safe_dirnames: list[str] = []
        for dname in sorted(dirnames):
            candidate_dir = current_dir / dname
            if candidate_dir.is_symlink():
                skipped.append(str(candidate_dir.relative_to(resolved_root).as_posix()))
                continue
            if dname.startswith("."):
                skipped.append(str(candidate_dir.relative_to(resolved_root).as_posix()))
                continue
            safe_dirnames.append(dname)
        dirnames[:] = safe_dirnames

        for fname in sorted(filenames):
            file_path = current_dir / fname
            rel_posix = file_path.relative_to(resolved_root).as_posix()
            if file_path.is_symlink():
                skipped.append(rel_posix)
                continue
            if any(part.startswith(".") for part in PurePosixPath(rel_posix).parts):
                skipped.append(rel_posix)
                continue
            resolved_file = file_path.resolve()
            if not resolved_file.is_relative_to(resolved_root) or not resolved_file.is_file():
                skipped.append(rel_posix)
                continue
            if rel_posix not in normalized_allowlist:
                skipped.append(rel_posix)
                continue

            size = resolved_file.stat().st_size
            if size > max_file_bytes:
                raise ValueError(
                    f"Allowlisted USB file '{rel_posix}' exceeds {max_file_bytes} bytes."
                )
            total_bytes += size
            if total_bytes > max_total_bytes:
                raise ValueError(
                    f"USB submission exceeds total size cap of {max_total_bytes} bytes."
                )
            if len(included) >= max_files:
                raise ValueError(f"USB submission exceeds max file count of {max_files}.")
            included.append((rel_posix, resolved_file.read_bytes()))

    if not included:
        raise ValueError("No allowlisted regular source files found in USB submission folder.")

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_posix, data in sorted(included, key=lambda item: item[0]):
            info = zipfile.ZipInfo(filename=rel_posix, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            zf.writestr(info, data)

    archive_bytes = zip_buf.getvalue()
    return UsbFolderPackResult(
        archive_bytes=archive_bytes,
        archive_sha256=hashlib.sha256(archive_bytes).hexdigest(),
        included_files=tuple(item[0] for item in sorted(included, key=lambda item: item[0])),
        skipped_files=tuple(sorted(skipped)),
    )
