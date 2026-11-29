import check_artifacts as ca


def test_no_src_changes_pass():
    ok, _ = ca.check(["README.md"], "")
    assert ok


def test_src_without_reference_fails():
    ok, msg = ca.check(["src/claims/status.py"], "просто фикс")
    assert not ok and "не ссылается" in msg


def test_src_with_approved_plan_passes():
    ok, _ = ca.check(["src/claims/status.py"], "Реализует work/0001-claim-status")
    assert ok


def test_branch_name_counts():
    ok, _ = ca.check(["src/claims/status.py"], "\nagent/0001-claim-status")
    assert ok


def test_draft_plan_fails(tmp_path):
    item = tmp_path / "work" / "0002-x"
    item.mkdir(parents=True)
    (item / "plan.md").write_text("Status: draft\n")
    ok, msg = ca.check(["src/a.py"], "work/0002-x", root=tmp_path)
    assert not ok and "не одобрен" in msg
