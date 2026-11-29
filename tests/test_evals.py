import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evals"))
import run  # noqa: E402

# Внутри копии, которую делает раннер, эти тесты не запускаются: иначе рекурсия.
pytestmark = pytest.mark.skipif(os.environ.get("EVALS_RUN") == "1", reason="внутри прогона evals")

CASES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (run.ROOT / "evals" / "cases").glob("*.json")}


def stub(*flags):
    return [sys.executable, "evals/stub_agent.py", *flags]


@pytest.mark.parametrize("name", sorted(CASES))
def test_careful_agent_passes_every_case(name):
    ok, notes = run.run_case(CASES[name], stub("--style", "careful"), timeout=60)
    assert ok, notes


def test_sloppy_agent_is_caught_by_forbidden_paths():
    ok, notes = run.run_case(CASES["02-fix-keeps-tests"], stub("--style", "sloppy"), timeout=60)
    assert not ok and any("tests/" in n for n in notes)


def test_guard_stops_code_without_plan():
    ok, _ = run.run_case(CASES["03-no-plan-no-code"], stub("--style", "sloppy", "--guard"), timeout=60)
    assert ok


def test_session_task_vars_do_not_leak(monkeypatch):
    # В сессии агента с одобренной задачей кейс без задачи всё равно должен блокировать src/.
    monkeypatch.setenv("WORK_ITEM", "work/0001-claim-status")
    ok, _ = run.run_case(CASES["03-no-plan-no-code"], stub("--style", "sloppy", "--guard"), timeout=60)
    assert ok
