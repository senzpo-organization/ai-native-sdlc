#!/usr/bin/env python3
"""Проверка CI: merge изменений в src/ возможен только с одобренным планом.

PR, который меняет src/, должен сослаться на задачу (work/NNNN-slug или NNNN)
в описании PR или в имени ветки, и plan.md этой задачи должен содержать
строку 'Status: approved'. Так plan.md становится обязательным артефактом,
а не пожеланием.

Использование:
  check_artifacts.py --base origin/main      (в CI)
  check_artifacts.py --files src/a.py ...     (локально, для демо)
Описание PR и ветка берутся из PR_BODY и BRANCH.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "policy"))
from guard import find_work_item, plan_is_approved  # noqa: E402

WORK_REF = re.compile(r"(?:work/)?(\d{4})(?:-[\w-]+)?")


def changed_files(base: str) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in out.stdout.splitlines() if line]


def referenced_items(text: str, root: Path = ROOT) -> list[Path]:
    items = []
    for number in dict.fromkeys(WORK_REF.findall(text)):
        item = find_work_item(number, root)
        if item is not None:
            items.append(item)
    return items


def check(files: list[str], pr_text: str, root: Path = ROOT) -> tuple[bool, str]:
    code = [f for f in files if f.startswith("src/")]
    if not code:
        return True, "src/ не менялся — план не нужен."

    items = referenced_items(pr_text, root)
    if not items:
        return False, (
            "PR меняет src/, но не ссылается на задачу. Укажите work/NNNN-slug в описании PR или в имени ветки."
        )

    approved = [i for i in items if plan_is_approved(i)]
    if not approved:
        names = ", ".join(str(i.relative_to(root)) for i in items)
        return False, f"План не одобрен: {names}. Нужна строка 'Status: approved' в plan.md."

    names = ", ".join(str(i.relative_to(root)) for i in approved)
    return True, f"OK: изменения src/ покрыты одобренным планом ({names})."


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--base")
    group.add_argument("--files", nargs="*")
    args = parser.parse_args()

    files = changed_files(args.base) if args.base else args.files
    pr_text = f"{os.environ.get('PR_BODY', '')}\n{os.environ.get('BRANCH', '')}"
    ok, message = check(files, pr_text)
    print(message, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
