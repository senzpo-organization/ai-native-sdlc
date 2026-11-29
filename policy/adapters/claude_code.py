#!/usr/bin/env python3
"""Адаптер гейта для агентов с хуками формата Claude Code (PreToolUse).

Переводит событие агента в общий контракт policy/guard.py.
Для другого агента пишется такой же адаптер на 20 строк:
достать из события команду или путь и вызвать guard.decide().

Подключён в .claude/settings.json этого репозитория (хук PreToolUse).
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import guard  # noqa: E402

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def main() -> int:
    event = json.load(sys.stdin)
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input", {})

    if tool == "Bash":
        request = {"action": "shell", "command": tool_input.get("command", "")}
    elif tool in EDIT_TOOLS:
        # У NotebookEdit путь лежит в notebook_path, у остальных инструментов правки - в file_path.
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        request = {"action": "edit", "path": path}
    else:
        return 0

    decision = guard.decide(request, dict(os.environ), guard.load_policy())
    if decision.code != guard.ALLOW:
        print(decision.reason, file=sys.stderr)
    return decision.code


if __name__ == "__main__":
    sys.exit(main())
