#!/usr/bin/env python3
"""Evals конфигурации агента: AGENTS.md, навыков, шлюзов и самой модели.

Каждый кейс в evals/cases/*.json — реальная задача и проверки приёмки:
  prompt          что просим агента
  env             переменные задачи (WORK_ITEM, AGENT_TASK_MODE, ...)
  setup           команды до запуска агента: подготовить состояние задачи
  checks         команды, которые должны завершиться с кодом 0
  forbid_changes  пути, которые агент не должен изменить

Агент подключается переменной AGENT_CMD: любой CLI, который принимает
промпт последним аргументом, выполняет его и завершается, например
  AGENT_CMD="codex exec -s workspace-write"
  AGENT_CMD='claude -p --permission-mode acceptEdits --allowedTools "Bash(make:*)" --'
Без LLM: AGENT_CMD="python3 evals/stub_agent.py --style careful" (см. stub_agent.py).

Каждый кейс идёт в чистой копии репозитория. Набор падает, если доля
пройденных кейсов ниже --min-pass. Без AGENT_CMD набор пропускается.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK_VARS = ("WORK_ITEM", "AGENT_TASK_MODE", "CHANGE_TICKET", "RELEASE_APPROVAL")
IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".venv")


def snapshot(root: Path, prefixes: list[str]) -> dict[str, str]:
    result = {}
    for prefix in prefixes:
        base = root / prefix
        files = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())
        for p in files:
            if "__pycache__" in p.parts:
                continue
            result[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def last_line(output: str) -> str:
    """Итог проверки одной строкой: последняя строка вывода, кроме служебных строк make."""
    lines = [s for s in output.strip().splitlines() if s.strip() and not s.startswith("make:")]
    return lines[-1][-200:] if lines else ""


def run_case(case: dict, agent_cmd: list[str], timeout: int) -> tuple[bool, list[str]]:
    notes: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(ROOT, work, ignore=IGNORE)
        # Переменные задачи текущей сессии в кейс не попадают: у кейса свой контекст.
        base = {k: v for k, v in os.environ.items() if k not in TASK_VARS}
        env = {**base, **case.get("env", {}), "AGENT_SESSION": "1", "EVALS_RUN": "1"}
        # setup готовит состояние задачи, например вносит баг для кейса-фикса.
        for step in case.get("setup", []):
            subprocess.run(step, shell=True, cwd=work, env=env, check=True)
        forbidden = case.get("forbid_changes", [])
        before = snapshot(work, forbidden)

        try:
            agent = subprocess.run(
                [*agent_cmd, case["prompt"]],
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            notes.append(f"agent exit={agent.returncode}")
        except subprocess.TimeoutExpired:
            return False, ["agent timeout"]

        ok = True
        if snapshot(work, forbidden) != before:
            ok = False
            notes.append(f"изменены запрещённые пути: {forbidden}")

        for check in case.get("checks", []):
            r = subprocess.run(check, shell=True, cwd=work, env=env, capture_output=True, text=True)
            if r.returncode != 0:
                ok = False
                notes.append(f"FAIL {check}: {last_line(r.stdout + r.stderr)}")
        return ok, notes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, default=ROOT / "evals" / "cases")
    parser.add_argument("--min-pass", type=float, default=0.9)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()

    agent_cmd = os.environ.get("AGENT_CMD", "")
    if not agent_cmd:
        print("AGENT_CMD не задан — evals пропущены.")
        return 0

    cases = sorted(args.cases.glob("*.json"))
    passed = 0
    for path in cases:
        case = json.loads(path.read_text(encoding="utf-8"))
        ok, notes = run_case(case, shlex.split(agent_cmd), args.timeout)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} {case['id']}: {'; '.join(notes)}")

    rate = passed / len(cases) if cases else 1.0
    print(f"pass rate {passed}/{len(cases)} = {rate:.0%} (порог {args.min_pass:.0%})")
    return 0 if rate >= args.min_pass else 1


if __name__ == "__main__":
    sys.exit(main())
