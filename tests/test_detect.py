from datetime import date, timedelta

import pytest
import yaml

import detect

BANDS = yaml.safe_load((detect.ROOT / "monitor" / "bands.yaml").read_text())
BASE = [0.040, 0.042, 0.038, 0.041, 0.039, 0.043, 0.037, 0.040, 0.041, 0.039] * 3


def series(tail):
    start = date(2026, 10, 1)
    values = BASE + tail
    return [((start + timedelta(days=i)).isoformat(), v) for i, v in enumerate(values)]


def test_quiet_series():
    f = detect.evaluate(series([0.040, 0.041, 0.039, 0.040, 0.042, 0.038, 0.040, 0.041]), 30)
    assert f.tier is None


def test_spike_is_3sigma():
    f = detect.evaluate(series([0.040] * 7 + [0.12]), 30)
    assert f.tier == "3sigma" and f.rule.startswith("WE1")


def test_two_of_three_beyond_2sigma():
    f = detect.evaluate(series([0.040] * 5 + [0.0445, 0.040, 0.0445]), 30)
    assert f.tier == "2sigma" and f.rule.startswith("WE2")


def test_drift_is_2sigma():
    f = detect.evaluate(series([0.0415] * 8), 30)
    assert f.tier == "2sigma" and f.rule.startswith("WE4")


def test_too_short():
    with pytest.raises(ValueError):
        detect.evaluate(series([])[:10], 30)


def test_writes_intent(tmp_path):
    (tmp_path / "work" / "0001-claim-status").mkdir(parents=True)
    f = detect.evaluate(series([0.040] * 7 + [0.12]), 30)
    path = detect.write_intent(f, BANDS, root=tmp_path)
    text = path.read_text()
    assert path.parent.name == "0002-incident-ci-test-failure-rate"
    assert "Status: draft" in text and "propose" in text
