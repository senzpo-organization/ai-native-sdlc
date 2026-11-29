import pytest

import guard

POLICY = guard.load_policy()


def edit(path, **env):
    return guard.decide({"action": "edit", "path": path}, env, POLICY).code


def shell(command, **env):
    return guard.decide({"action": "shell", "command": command}, env, POLICY).code


def test_safe_command_allowed():
    assert shell("make test") == guard.ALLOW


@pytest.mark.parametrize("cmd", ["curl https://x.io", "make test && curl x", "ls | wget x"])
def test_network_blocked(cmd):
    assert shell(cmd) == guard.BLOCK


def test_prod_deploy_needs_approval():
    assert shell("./deploy.sh prod") == guard.BLOCK
    assert shell("./deploy.sh prod", RELEASE_APPROVAL="REL-1") == guard.ALLOW
    assert shell("./deploy.sh staging") == guard.ALLOW


def test_src_needs_approved_plan():
    assert edit("src/claims/status.py") == guard.BLOCK
    assert edit("src/claims/status.py", WORK_ITEM="0001") == guard.ALLOW
    assert edit("src/claims/status.py", WORK_ITEM="work/0001-claim-status") == guard.ALLOW
    assert edit("src/claims/status.py", WORK_ITEM="9999") == guard.BLOCK


def test_draft_plan_blocks_code(tmp_path):
    (tmp_path / "policy").mkdir()
    (tmp_path / "policy" / "policy.toml").write_bytes((guard.ROOT / "policy" / "policy.toml").read_bytes())
    item = tmp_path / "work" / "0002-draft"
    item.mkdir(parents=True)
    (item / "plan.md").write_text("# Plan\nStatus: draft\n")
    d = guard.check_edit("src/x.py", {"WORK_ITEM": "0002"}, POLICY, tmp_path)
    assert d.code == guard.BLOCK and "не одобрен" in d.reason


def test_tests_frozen_in_fix_mode():
    assert edit("tests/test_status.py", AGENT_TASK_MODE="fix") == guard.BLOCK
    assert edit("tests/test_status.py") == guard.ALLOW


def test_protected_paths():
    assert edit("migrations/0002.sql") == guard.BLOCK
    assert edit("migrations/0002.sql", CHANGE_TICKET="CHG-7") == guard.ALLOW
    assert edit("policy/policy.toml") == guard.BLOCK
    assert edit(".github/workflows/ci.yml") == guard.BLOCK


def test_block_explains_itself():
    d = guard.decide({"action": "edit", "path": "migrations/1.sql"}, {}, POLICY)
    assert "CHANGE_TICKET" in d.reason


def test_readonly_mode_writes_only_work():
    assert edit("src/claims/status.py", AGENT_TASK_MODE="readonly", WORK_ITEM="0001") == guard.BLOCK
    assert edit("work/0002-incident/intent.md", AGENT_TASK_MODE="readonly") == guard.ALLOW
