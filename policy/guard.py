#!/usr/bin/env python3
"""Гейт перед действием агента.

Контракт, не зависящий от агента:
  stdin: JSON {"action": "edit", "path": "src/x.py"}
         или  {"action": "shell", "command": "make test"}
  exit 0 — разрешить, exit 2 — заблокировать (причина в stderr).

Тот же скрипт работает без агента:
  guard.py --files a.py b.py   проверить список файлов (CI)
  guard.py --staged            проверить staged-файлы (pre-commit)

Контекст задачи передаётся переменными окружения:
  WORK_ITEM          work/NNNN-slug — задача, над которой работает агент
  AGENT_TASK_MODE    fix — задача-фикс: тесты править нельзя;
                     readonly — спецификация, план, ревью, диагностика:
                     менять можно только work/
  CHANGE_TICKET      тикет на изменение защищённых путей
  RELEASE_APPROVAL   авторизация релиза в прод
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOW, BLOCK = 0, 2
SEPARATORS = re.compile(r"&&|\|\||;|\|")
APPROVED = re.compile(r"^Status:\s*approved\b", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class Decision:
    code: int
    reason: str = ""


def load_policy(root: Path = ROOT) -> dict:
    with open(root / "policy" / "policy.toml", "rb") as f:
        return tomllib.load(f)


def find_work_item(ref: str, root: Path = ROOT) -> Path | None:
    """WORK_ITEM может быть путём (work/0001-claim-status) или номером (0001)."""
    if not ref:
        return None
    path = root / ref
    if path.is_dir():
        return path
    matches = sorted((root / "work").glob(f"{ref}-*"))
    return matches[0] if matches else None


def plan_is_approved(work_item: Path) -> bool:
    plan = work_item / "plan.md"
    return plan.is_file() and bool(APPROVED.search(plan.read_text(encoding="utf-8")))


def _under(path: str, prefixes: list[str]) -> bool:
    return any(path.startswith(p) for p in prefixes)


def check_edit(path: str, env: dict, policy: dict, root: Path = ROOT) -> Decision:
    path = os.path.relpath(os.path.join(root, path), root) if os.path.isabs(path) else path
    paths = policy["paths"]

    if env.get("AGENT_TASK_MODE") == "readonly" and not path.startswith("work/"):
        return Decision(BLOCK, f"{path}: режим только чтения — меняйте только файлы задачи в work/.")

    if _under(path, paths["agent_forbidden"]):
        return Decision(BLOCK, f"{path}: этот путь меняют только люди через обычный PR.")

    if _under(path, paths["ticket_required"]) and not env.get("CHANGE_TICKET"):
        return Decision(BLOCK, f"{path}: нужен тикет на изменение. Задайте CHANGE_TICKET.")

    if _under(path, paths["tests"]) and env.get("AGENT_TASK_MODE") == "fix":
        return Decision(
            BLOCK,
            f"{path}: в задаче-фиксе тесты не правят. Почините код так, чтобы прошёл уже закоммиченный падающий тест.",
        )

    if _under(path, paths["plan_required"]):
        item = find_work_item(env.get("WORK_ITEM", ""), root)
        if item is None:
            return Decision(BLOCK, f"{path}: не указана задача. Задайте WORK_ITEM=work/NNNN-slug.")
        if not plan_is_approved(item):
            rel = item.relative_to(root)
            return Decision(
                BLOCK,
                f"{path}: план {rel}/plan.md не одобрен. Код пишут после строки 'Status: approved' в плане.",
            )

    return Decision(ALLOW)


def check_shell(command: str, env: dict, policy: dict) -> Decision:
    shell = policy["shell"]
    stripped = command.strip()
    # Каждая часть цепочки (&&, ||, ;, |) проверяется отдельно.
    for segment in (s.strip() for s in SEPARATORS.split(stripped)):
        for prefix in shell["deny_prefixes"]:
            if segment.startswith(prefix):
                return Decision(
                    BLOCK, f"'{prefix.strip()}' запрещён: сетевой доступ только через одобренные инструменты."
                )

    if all(m in stripped for m in shell["production_markers"]) and not env.get("RELEASE_APPROVAL"):
        return Decision(
            BLOCK,
            "Деплой в прод требует авторизации релиза. Агент готовит релиз, релиз-менеджер задаёт RELEASE_APPROVAL.",
        )
    return Decision(ALLOW)


def decide(request: dict, env: dict, policy: dict, root: Path = ROOT) -> Decision:
    action = request.get("action")
    if action == "edit":
        return check_edit(request.get("path", ""), env, policy, root)
    if action == "shell":
        return check_shell(request.get("command", ""), env, policy)
    return Decision(ALLOW)


def staged_files() -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in out.stdout.splitlines() if line]


def main(argv: list[str]) -> int:
    policy = load_policy()
    env = dict(os.environ)

    if argv and argv[0] in ("--files", "--staged"):
        files = argv[1:] if argv[0] == "--files" else staged_files()
        worst = Decision(ALLOW)
        for f in files:
            d = check_edit(f, env, policy)
            if d.code != ALLOW:
                print(f"BLOCK {d.reason}", file=sys.stderr)
                worst = d
        return worst.code

    request = json.load(sys.stdin)
    d = decide(request, env, policy)
    if d.code != ALLOW:
        print(d.reason, file=sys.stderr)
    return d.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
