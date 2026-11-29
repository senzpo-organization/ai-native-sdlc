import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADAPTER = ROOT / "policy" / "adapters" / "claude_code.py"


def hook(tool, tool_input, **env):
    event = json.dumps({"tool_name": tool, "tool_input": tool_input})
    r = subprocess.run(
        [sys.executable, str(ADAPTER)], input=event, capture_output=True, text=True, env={"PATH": "", **env}
    )
    return r.returncode


def test_edit_src_without_task_is_blocked():
    assert hook("Edit", {"file_path": str(ROOT / "src/claims/status.py")}) == 2


def test_notebook_edit_uses_notebook_path():
    assert hook("NotebookEdit", {"notebook_path": str(ROOT / "src/claims/x.ipynb")}) == 2


def test_safe_bash_is_allowed():
    assert hook("Bash", {"command": "make test"}) == 0


def test_agent_cannot_edit_hook_config():
    assert hook("Write", {"file_path": str(ROOT / ".claude/settings.json")}) == 2
