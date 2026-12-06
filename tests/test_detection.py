import runpy
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parents[1] / "bin/codex-auto-resume"
app = runpy.run_path(str(CLI))
FAILED = {"id": "turn", "status": "failed", "error": {"codexErrorInfo": "usageLimitExceeded"}}


def test_only_structured_quota_failure():
    def detect(turn):
        return app["latest_failure"](lambda *_: {"data": [turn]}, "sid")

    assert detect(FAILED) == "turn"
    for status in ("completed", "interrupted", "inProgress"):
        assert detect({**FAILED, "status": status}) is None
    for error in (None, {"message": "usageLimitExceeded"}, {"codexErrorInfo": "rateLimitExceeded"}):
        assert detect({**FAILED, "error": error}) is None
    with pytest.raises(app["MonitorError"]):
        detect({**FAILED, "id": ""})


def limits(snap, allowed=True, bucket=None, **extra):
    data = {"rateLimitsByLimitId": {"codex": snap}, "ordinaryUsageAllowed": allowed, **extra}
    return app["limits"](lambda *_: data, bucket)


def test_exhausted_windows():
    snap = dict(primary=dict(usedPercent=100, resetsAt=200), secondary=dict(usedPercent=100, resetsAt=400))
    assert limits(snap) == ("codex", 400)
    del snap["secondary"]["resetsAt"]
    assert limits(snap) == ("codex", 200)
    snap["primary"]["usedPercent"] = 0
    assert limits(snap) == ("codex", 0)


def test_included_usage_only():
    snap = dict(primary=dict(usedPercent=0))
    assert limits(snap) == ("codex", None)
    assert limits(snap, False) == ("codex", 0)
    assert limits({**snap, "rateLimitReachedType": "rate_limit_reached"}) == ("codex", 0)
    for changes in (dict(spendControlReached=True), dict(individualLimit={"remainingPercent": 0}),
                    dict(rateLimitReachedType="workspace_member_credits_depleted"),
                    dict(primary=None), dict(primary={"usedPercent": False}), dict(limitId="other")):
        with pytest.raises(app["MonitorError"]):
            limits({**snap, **changes})
    with pytest.raises(app["MonitorError"]):
        limits(snap, None)


def test_multiple_buckets_require_selection():
    buckets = {key: {"primary": {"usedPercent": 0}} for key in ("codex", "other")}
    for name in (None, "missing"):
        with pytest.raises(app["MonitorError"], match="--bucket"):
            limits({}, bucket=name, rateLimitsByLimitId=buckets)
    assert limits({}, bucket="other", rateLimitsByLimitId=buckets) == ("other", None)
