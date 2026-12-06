import json
import os
from pathlib import Path
import select
import signal
import subprocess
from types import SimpleNamespace
import uuid

import pytest

from test_detection import CLI, FAILED, app

SID = str(uuid.uuid4())
ACCOUNT = ["account/read", {"refreshToken": False}, {"result": {"account": {"type": "chatgpt"}}}]
TURN_PARAMS = dict(threadId=SID, limit=1, sortDirection="desc", itemsView="notLoaded")
READY = dict(rateLimits={"limitId": "codex", "primary": {"usedPercent": 10}}, ordinaryUsageAllowed=True)


def turn(value=FAILED):
    return ["thread/turns/list", TURN_PARAMS, {"result": {"data": [value]}}]


def quota(data=READY):
    return ["account/rateLimits/read", {"excludeResetCreditDetails": True}, {"result": data}]


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    cwd = root / "project with spaces"
    cwd.mkdir()
    (root / "codex").symlink_to(Path(__file__).with_name("fake_codex.py").resolve())
    monkeypatch.setenv("PATH", f"{root}:{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(root))
    monkeypatch.delenv("CODEX_API_KEY", raising=False)
    return cwd


def script(project, *steps):
    metadata = dict(thread={"cwd": str(project), "id": SID, "modelProvider": "openai"})
    read = ["thread/read", {"threadId": SID, "includeTurns": False}, {"result": metadata}]
    (project.parent / "steps").write_text(json.dumps([ACCOUNT, read, *steps]))


def cli(*options):
    return subprocess.run([CLI, SID, *options], input="private piped text", text=True, capture_output=True, timeout=10)


@pytest.mark.parametrize("exit_code", [0, 17])
def test_already_recovered_forwards_exit_without_retry(project, monkeypatch, exit_code):
    script(project, turn(), ACCOUNT, quota(), turn())
    monkeypatch.setenv("RESUME_EXIT", str(exit_code))
    result = cli()
    assert result.returncode == exit_code
    assert "PRIVATE-OUTPUT" not in result.stdout + result.stderr
    assert json.loads((project.parent / "sent").read_text()) == [
        str(project), "exec", "resume", SID, app["PROMPT"], ""]
    assert sorted(p.name for p in project.parent.iterdir()) == ["codex", project.name, "sent", "steps"]


def test_monitor_until_stop_and_recheck_each_deadline(project, monkeypatch):
    blocked = {**READY, "rateLimits": {"limitId": "codex", "primary": {"usedPercent": 100, "resetsAt": 250}}}
    script(project, turn({"status": "completed"}), turn(), ACCOUNT, quota(blocked), turn(),
           ACCOUNT, quota(blocked), turn(), ACCOUNT, quota(), turn())
    sleeps = []
    clock = SimpleNamespace(time=lambda: 100 + sum(sleeps), sleep=sleeps.append)
    monkeypatch.setitem(app["monitor"].__globals__, "time", clock)
    assert app["monitor"](str(project.parent / "codex"), SID, None) == 0
    assert sleeps == [60, 60, 30, 60]
    assert len((project.parent / "sent").read_text().splitlines()) == 1
    assert json.loads((project.parent / "steps").read_text()) == []


def test_wake_after_reset_skips_remaining_wait(monkeypatch):
    readings = iter([100, 100, 4000])
    sleeps = []
    clock = SimpleNamespace(time=lambda: next(readings), sleep=sleeps.append)
    monkeypatch.setitem(app["wait_for_reset"].__globals__, "time", clock)
    app["wait_for_reset"](3700)
    assert sleeps == [60]


def test_non_git_resume_is_opt_in(project):
    script(project, turn(), ACCOUNT, quota(), turn())
    assert cli("--skip-git-repo-check").returncode == 0
    assert json.loads((project.parent / "sent").read_text()) == [
        str(project), "exec", "resume", "--skip-git-repo-check", SID, app["PROMPT"], ""]


@pytest.mark.parametrize("next_turn", [{"status": "inProgress", "id": "manual"},
                                      {**FAILED, "id": "second-failure"},
                                      {**FAILED, "status": "completed"}])
def test_final_turn_changed(project, next_turn):
    script(project, turn(), ACCOUNT, quota(), turn(next_turn))
    result = cli()
    assert result.returncode == 0 and "中止" in result.stdout
    assert not (project.parent / "sent").exists()


@pytest.mark.parametrize("reply", [{"error": {"code": -32000, "message": "PRIVATE-OUTPUT"}},
                                  "malformed", "EOF", {"result": {"account": {"type": "apiKey"}}}])
def test_rpc_and_auth_fail_closed(project, reply):
    script(project, turn(), [*ACCOUNT[:2], reply])
    result = cli()
    assert result.returncode == 1 and result.stderr
    assert "PRIVATE-OUTPUT" not in result.stderr and "Traceback" not in result.stderr
    assert not (project.parent / "sent").exists()


def test_missing_directory_and_exec_key(project, monkeypatch):
    script(project, turn(), ACCOUNT, quota(), turn())
    project.rmdir()
    assert "ディレクトリ" in cli().stderr
    monkeypatch.setenv("CODEX_API_KEY", "PRIVATE-OUTPUT")
    assert "CODEX_API_KEY" in cli().stderr
    assert not (project.parent / "sent").exists()


def test_partial_rpc_times_out(project, monkeypatch):
    (project.parent / "steps").write_text(json.dumps([[*ACCOUNT[:2], "timeout"]]))
    monkeypatch.setitem(app["server"].__wrapped__.__globals__, "RPC_TIMEOUT", 1)
    with pytest.raises(app["MonitorError"], match="タイムアウト"):
        app["monitor"](str(project.parent / "codex"), SID, None)
    assert not (project.parent / "sent").exists()


def test_ctrl_c_during_reset_sleep(project):
    script(project, turn(), ACCOUNT, quota({**READY, "ordinaryUsageAllowed": False}), turn())
    with subprocess.Popen([CLI, SID], stdout=subprocess.PIPE, bufsize=0) as proc:
        try:
            for marker in ("監視", "回復待ち"):
                assert select.select([proc.stdout], [], [], 5)[0]
                assert marker in proc.stdout.readline().decode()
            proc.send_signal(signal.SIGINT)
            assert proc.wait(5) == 130
        finally:
            if proc.poll() is None:
                proc.kill()
    assert not (project.parent / "sent").exists()
