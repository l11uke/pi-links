import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pi_links.config import Task  # noqa: E402
from pi_links.render import render_page  # noqa: E402
from pi_links.results import Results, parse_timestamp, result_path, service_status  # noqa: E402
from pi_links.scan import cron_max_age_hours, script_from_command  # noqa: E402

ENDED = "Fri 2026-01-02 02:31:10 UTC"


def service(**values):
    block = {"Id": "a.service", "ActiveState": "inactive", "SubState": "dead", "Result": "success",
             "ExecMainStatus": "0", "ExecMainStartTimestamp": "Fri 2026-01-02 02:30:00 UTC",
             "ExecMainExitTimestamp": ENDED, "InactiveEnterTimestamp": ENDED}
    return {**block, **values}


@pytest.mark.parametrize(
    "values, state, summary",
    [
        ({}, "passed", ""),
        ({"ActiveState": "failed", "Result": "exit-code", "ExecMainStatus": "3"}, "failed", "exit status 3"),
        ({"ActiveState": "failed", "Result": "exit-code"}, "failed", "a setup step failed"),
        ({"ActiveState": "failed", "Result": "signal", "ExecMainStatus": "9"}, "failed", "killed by signal 9"),
        ({"ActiveState": "failed", "Result": "timeout"}, "failed", "timed out"),
        ({"ActiveState": "activating", "SubState": "start"}, "running", ""),
        ({"ActiveState": "active", "SubState": "running"}, "running", ""),
        ({"ActiveState": "active", "SubState": "exited", "InactiveEnterTimestamp": ""}, "passed", ""),
    ],
)
def test_service_status(values, state, summary):
    status = service_status(service(**values))
    assert (status.state, status.summary) == (state, summary)


def test_service_that_has_not_run_has_no_result():
    assert service_status(service(ExecMainExitTimestamp="", InactiveEnterTimestamp="")) is None


def test_parse_timestamp():
    assert parse_timestamp(ENDED).replace(tzinfo=None) == datetime(2026, 1, 2, 2, 31, 10)
    assert parse_timestamp("n/a") is None and parse_timestamp("") is None


def show(block):
    return "\n".join(f"{key}={value}" for key, value in block.items())


class FakeSystemd:
    def __init__(self, block, timer_state="active"):
        self.block, self.timer_state, self.calls = block, timer_state, 0

    def __call__(self, command):
        self.calls += 1
        if self.block is None:
            return 1, ""
        if "Unit" in command:
            return 0, f"Unit=a.service\nId=a.timer\nActiveState={self.timer_state}\n"
        return 0, show(self.block) + "\n"


def test_timer_result_survives_reboot_and_is_cached(tmp_path):
    tasks = [Task("A", "Daily", match="a.timer")]
    clock = [0.0]
    systemd = FakeSystemd(service(ActiveState="failed", Result="exit-code", ExecMainStatus="1"))
    results = Results(systemd, tmp_path, tmp_path, clock=lambda: clock[0])
    assert results.get(tasks)["a.timer"].summary == "exit status 1"
    results.get(tasks)
    assert systemd.calls == 2, "second read within the cache time"
    clock[0] = 11
    results.get(tasks)
    assert systemd.calls == 4

    rebooted = FakeSystemd(service(ExecMainStartTimestamp="", ExecMainExitTimestamp="", InactiveEnterTimestamp=""))
    after = Results(rebooted, tmp_path, tmp_path).get(tasks)["a.timer"]
    assert after.state == "failed" and after.summary == "exit status 1"
    assert Results(rebooted, tmp_path, None).get(tasks)["a.timer"].state == "none"


def test_reset_failed_does_not_turn_a_failure_into_a_pass(tmp_path):
    tasks = [Task("A", "Daily", match="a.timer")]
    failed = service(ActiveState="failed", Result="exit-code", ExecMainStatus="1")
    Results(FakeSystemd(failed), tmp_path, tmp_path).get(tasks)
    assert Results(FakeSystemd(service()), tmp_path, tmp_path).get(tasks)["a.timer"].state == "failed"


def test_stopped_timer_and_unreachable_systemd(tmp_path):
    tasks = [Task("A", "Daily", match="a.timer")]
    stopped = Results(FakeSystemd(service(), "inactive"), tmp_path).get(tasks)["a.timer"]
    assert stopped.state == "stopped" and stopped.checked_at
    assert Results(FakeSystemd(None), tmp_path).get(tasks)["a.timer"].state == "unreadable"


def test_status_file_and_manual_tasks_are_left_alone(tmp_path):
    tasks = [Task("A", "Daily", match="a.timer", status_file="/x.json"), Task("B", "Daily")]
    assert Results(FakeSystemd(service()), tmp_path).get(tasks) == {}


def run_wrapped(folder, *command, **kwargs):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(ROOT / "pi_links/run.py"), str(folder), *command],
        text=True, capture_output=True, **kwargs)


def make_script(tmp_path, body):
    script = tmp_path / "job.sh"
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(0o755)
    return str(script)


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    # Task ids skip anything under /tmp, where pytest keeps its files.
    folder = Path(os.path.relpath(tmp_path, "/"))
    return tmp_path, f"/./{folder}"


def test_wrapper_passes_through_and_records(jobs):
    tmp, prefix = jobs
    make_script(tmp, 'echo "out $1"; echo err >&2; pwd; exit ${2:-0}')
    script = f"{prefix}/job.sh"
    result = run_wrapped(tmp, "/usr/bin/env", script, "a b", "4", cwd="/usr")
    assert (result.returncode, result.stdout, result.stderr) == (4, "out a b\n/usr\n", "err\n")
    task = Task("J", "Daily", match=script, result_max_age_hours=26)
    status = Results(FakeSystemd(None), tmp).get([task])[script]
    assert (status.state, status.summary) == ("failed", "exit status 4")
    assert run_wrapped(tmp, script, "x").returncode == 0
    assert Results(FakeSystemd(None), tmp).get([task])[script].state == "passed"

    path = result_path(tmp, script)
    data = json.loads(path.read_text())
    data["checked_at"] = (datetime.now().astimezone() - timedelta(hours=27)).isoformat()
    path.write_text(json.dumps(data))
    assert Results(FakeSystemd(None), tmp).get([task])[script].state == "overdue"


def test_wrapper_never_breaks_the_job(jobs):
    tmp, prefix = jobs
    make_script(tmp, "echo ran")
    result = run_wrapped(tmp / "missing", f"{prefix}/job.sh")
    assert result.returncode == 0 and result.stdout == "ran\n" and "not recorded" in result.stderr
    assert run_wrapped(tmp, "echo", "hi").stdout == "hi\n"
    assert run_wrapped(tmp, f"{prefix}/none.sh").returncode == 127
    assert run_wrapped(tmp, "/bin/sh", "-c", "kill -9 $$").returncode == 137


def test_shell_wrapper_runs_job_without_pi_links():
    text = (ROOT / "systemd/pi-links-run.template").read_text().replace("@INSTALL_DIR@", "/nonexistent")
    result = subprocess.run(["sh", "-c", text, "pi-links-run", "/bin/echo", "a  b"], text=True, capture_output=True)
    assert result.stdout == "a  b\n"


def test_wrapping_a_cron_line_keeps_its_id():
    line = "/usr/bin/flock -n /tmp/x.lock /srv/backup/run.sh >> /srv/log 2>&1"
    assert script_from_command(f"/usr/local/bin/pi-links-run {line}") == script_from_command(line)


@pytest.mark.parametrize("expression, hours", [
    ("*/15 * * * *", 26), ("0 3 1 * *", 768), ("0 10 * * 1", 192), ("0 1 1 1 *", None), ("@reboot", None),
])
def test_cron_max_age(expression, hours):
    assert cron_max_age_hours(expression) == hours


def test_page_shows_results(tmp_path):
    tasks = [Task("A", "Daily", match="a.timer"), Task("Cron", "Daily", match="/srv/x.sh"), Task("Manual", "Daily")]
    block = service(ActiveState="failed", Result="exit-code", ExecMainStatus="2")
    page = render_page("T", "h", [], "/f", tasks=tasks, results=Results(FakeSystemd(block), tmp_path).get(tasks))
    assert "Failed 2 Jan, 2:31am: exit status 2" in page
    assert page.count("No result recorded yet") == 1
