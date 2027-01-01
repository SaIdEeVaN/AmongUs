"""Unit and integration tests for calculator determinism, isolation, and ledger deduplication."""

from __future__ import annotations

import ast
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from amongus_m6.core.config import Settings
from amongus_m6.core.errors import ConflictError
from amongus_m6.db import DatabaseManager, create_db_engine
from amongus_m6.domain.contracts import BugMetadata
from amongus_m6.domain.enums import (
    BugKind,
    OrbitMartModule,
    SabotageTier,
    TeamRole,
    TeamStatus,
)
from amongus_m6.domain.scoring import (
    ImpostorSabotageOutcome,
    SabotageFixClaim,
    ScoreCalculationInput,
    calculate_round_score,
    to_score_transactions,
)
from amongus_m6.repositories import ScoreLedgerRepository

pytestmark = pytest.mark.unit

_REPO_ROOT = Path(__file__).resolve().parents[3]
_T0 = datetime(2026, 12, 27, 12, 0, 0, tzinfo=UTC)
_SHA = "d" * 64


def test_scoring_package_has_no_fastapi_docker_or_sqlalchemy_imports() -> None:
    scoring_dir = _REPO_ROOT / "src" / "amongus_m6" / "domain" / "scoring"
    forbidden = {"fastapi", "starlette", "docker", "sqlalchemy", "alembic", "httpx", "redis"}
    for py_file in scoring_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, (
                        f"Forbidden import '{alias.name}' in {py_file.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, (
                    f"Forbidden import '{node.module}' in {py_file.name}"
                )


def test_calculator_is_deterministic_across_input_ordering() -> None:
    t1 = "tests/hidden/test_a.py::test_1"
    t2 = "tests/hidden/test_b.py::test_2"
    meta = {
        t1: BugMetadata(
            bug_id="bug-1",
            round_id="round-3",
            module_id=OrbitMartModule.ACCOUNTS,
            bug_kind=BugKind.ORGANIC,
            severity=1,
            hidden_test_ids=(t1,),
            title="Bug 1",
            manifest_sha256=_SHA,
        ),
        t2: BugMetadata(
            bug_id="bug-2",
            round_id="round-3",
            module_id=OrbitMartModule.REPORTS,
            bug_kind=BugKind.ORGANIC,
            severity=2,
            hidden_test_ids=(t2,),
            title="Bug 2",
            manifest_sha256=_SHA,
        ),
    }

    r1 = calculate_round_score(
        ScoreCalculationInput(
            event_id="evt-2026",
            round_id="round-3",
            round_number=3,
            team_id="team-01",
            role=TeamRole.CREWMATE,
            team_status=TeamStatus.ACTIVE,
            passed_organic_test_ids=(t2, t1, t2),  # reversed + duplicate
            bug_metadata_by_test_id=meta,
            sabotage_claims=(
                SabotageFixClaim("sab-2", True, fixer_rank_in_zone=2),
                SabotageFixClaim("sab-1", True, fixer_rank_in_zone=5),
            ),
            visible_tests_total=5,
            visible_tests_passed=5,
            lint_ran=True,
            new_lint_warnings=0,
            survived_round=True,
        )
    )
    r2 = calculate_round_score(
        ScoreCalculationInput(
            event_id="evt-2026",
            round_id="round-3",
            round_number=3,
            team_id="team-01",
            role=TeamRole.CREWMATE,
            team_status=TeamStatus.ACTIVE,
            passed_organic_test_ids=(t1, t2),
            bug_metadata_by_test_id=meta,
            sabotage_claims=(
                SabotageFixClaim("sab-1", True, fixer_rank_in_zone=5),
                SabotageFixClaim("sab-2", True, fixer_rank_in_zone=2),
            ),
            visible_tests_total=5,
            visible_tests_passed=5,
            lint_ran=True,
            new_lint_warnings=0,
            survived_round=True,
        )
    )

    assert r1 == r2
    # 10 + 20 + 15 + 20 + 5 + 5 + 5 = 80.00
    assert r1.total_points == Decimal("80.00")


def test_disqualified_team_scores_zero_and_impostor_routes_correctly() -> None:
    dq = calculate_round_score(
        ScoreCalculationInput(
            event_id="evt-2026",
            round_id="round-3",
            round_number=3,
            team_id="team-99",
            role=TeamRole.CREWMATE,
            team_status=TeamStatus.DISQUALIFIED,
            survived_round=True,
        )
    )
    assert dq.total_points == Decimal("0.00")
    assert dq.items == ()

    imp = calculate_round_score(
        ScoreCalculationInput(
            event_id="evt-2026",
            round_id="round-3",
            round_number=3,
            team_id="team-08",
            role=TeamRole.IMPOSTOR,
            team_status=TeamStatus.ACTIVE,
            impostor_sabotage_outcomes=(
                ImpostorSabotageOutcome("sab-1", SabotageTier.MINOR, 5, 10),
            ),
            survived_round=True,
        )
    )
    # 10 * 0.5 + 20 = 25.00
    assert imp.total_points == Decimal("25.00")


def test_to_score_transactions_prevents_duplicate_ledger_posting(tmp_path: Path) -> None:
    breakdown = calculate_round_score(
        ScoreCalculationInput(
            event_id="evt-2026",
            round_id="round-2",
            round_number=2,
            team_id="team-05",
            role=TeamRole.CREWMATE,
            team_status=TeamStatus.GHOST,
            sabotage_claims=(SabotageFixClaim("sab-1", True, fixer_rank_in_zone=1),),
        )
    )
    txs = to_score_transactions(breakdown, created_at_utc=_T0)
    assert len(txs) == 1
    assert txs[0].points_delta == Decimal("7.50")

    db_url = f"sqlite:///{tmp_path / 'dedupe.db'}"
    cfg = Config(str(_REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_REPO_ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    db = DatabaseManager(create_db_engine(Settings(_env_file=None, database_url=db_url)))  # type: ignore[call-arg]
    try:
        with db.write_transaction() as session:
            ScoreLedgerRepository(session).append(txs[0])

        with pytest.raises(ConflictError), db.write_transaction() as session:
            ScoreLedgerRepository(session).append(txs[0])

        with db.read_session() as session:
            assert ScoreLedgerRepository(session).sum_team_points(
                event_id="evt-2026", team_id="team-05"
            ) == Decimal("7.50")
    finally:
        db.dispose()
