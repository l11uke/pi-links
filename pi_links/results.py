"""Latest result of each scheduled task the scan found.

systemd timers: systemd keeps the last result of the service a timer starts,
and any user may read it. It forgets on reboot, so the page saves what it saw.
Cron jobs: cron keeps no result, so `pi-links-run` (run.py) records one.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

from .config import Task
from .status import Status, read_status

REFRESH_SECONDS = 10
_UNIT = re.compile(r"^[A-Za-z0-9:_.\\@][A-Za-z0-9:_.\\@-]*\.timer$")
_TIMESTAMP = re.compile(r"^\w{3} (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:\.\d+)? \S+$")
_REASONS = {
    "timeout": "timed out",
    "oom-kill": "ran out of memory",
    "watchdog": "stopped responding",
    "start-limit-hit": "restarted too often",
    "resources": "could not start",
}


def write_json(path: Path, data) -> None:
    """Replace path in one step, readable by every user."""
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".tmp.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(data, out)
        os.chmod(temp, 0o644)
        os.replace(temp, path)
    except OSError:
        os.unlink(temp)
        raise


def result_path(folder: str | Path, task_id: str) -> Path:
    """Where the result of a cron job is kept, from its task id."""
    return Path(folder) / f"{hashlib.sha256(task_id.encode()).hexdigest()[:32]}.json"


def parse_timestamp(text: str) -> datetime | None:
    """Parse systemctl's default format, which is in this machine's time zone."""
    match = _TIMESTAMP.match(text.strip())
    if not match:
        return None
    return datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S").astimezone()


def _blocks(output: str) -> dict[str, dict[str, str]]:
    found = {}
    for chunk in re.split(r"\n\s*\n", output.strip()):
        block = dict(line.split("=", 1) for line in chunk.splitlines() if "=" in line)
        if block.get("Id"):
            found[block["Id"]] = block
    return found


def service_status(block: dict[str, str]) -> Status | None:
    """Turn `systemctl show` output for a service into a result."""
    started = parse_timestamp(block.get("ExecMainStartTimestamp", ""))
    active = block.get("ActiveState", "")
    if active in ("activating", "reloading", "deactivating") or (
        active == "active" and block.get("SubState") != "exited"
    ):
        return Status("running", started)
    ended = parse_timestamp(block.get("InactiveEnterTimestamp", ""))
    if active == "active" or ended is None:
        ended = parse_timestamp(block.get("ExecMainExitTimestamp", ""))
    if ended is None:
        return None
    result = block.get("Result", "")
    if result == "success":
        return Status("passed", ended)
    code = block.get("ExecMainStatus", "0")
    if result == "exit-code":
        reason = f"exit status {code}" if code != "0" else "a setup step failed"
    elif result in ("signal", "core-dump"):
        reason = f"killed by signal {code}"
    else:
        reason = _REASONS.get(result, result or "unknown reason")
    return Status("failed", ended, reason)


class Results:
    def __init__(
        self,
        runner: Callable[[list[str]], "tuple[int, str]"],
        cron_dir: Path,
        state_dir: Path | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._runner = runner
        self._cron_dir = cron_dir
        self._state_file = state_dir / "results.json" if state_dir else None
        self._clock = clock
        self._lock = threading.Lock()
        self._saved = self._load()
        self._timers: dict[str, Status] = {}
        self._key: tuple[str, ...] | None = None
        self._read_at = 0.0

    def _load(self) -> dict[str, Status]:
        saved = {}
        try:
            data = json.loads(self._state_file.read_text(encoding="utf-8")) if self._state_file else {}
            for unit, item in data.items():
                when = datetime.fromisoformat(item["checked_at"])
                if item["state"] in ("passed", "failed") and when.tzinfo:
                    saved[unit] = Status(item["state"], when, str(item.get("summary", "")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}
        return saved

    def _save(self, saved: dict[str, Status]) -> None:
        if saved == self._saved:
            return
        self._saved = saved
        if not self._state_file:
            return
        try:
            write_json(self._state_file, {
                unit: {"state": s.state, "checked_at": s.checked_at.isoformat(), "summary": s.summary}
                for unit, s in saved.items()
            })
        except OSError as exc:
            print(f"Cannot save results to {self._state_file}: {exc.strerror}", flush=True)

    def _read_timers(self, timers: tuple[str, ...]) -> dict[str, Status]:
        _, output = self._runner(["systemctl", "show", *timers, "-p", "Id", "-p", "Unit", "-p", "ActiveState"])
        units = _blocks(output)
        services = sorted({block["Unit"] for block in units.values() if block.get("Unit")})
        shown = {}
        if services:
            _, output = self._runner([
                "systemctl", "show", *services, "-p", "Id", "-p", "ActiveState", "-p", "SubState",
                "-p", "Result", "-p", "ExecMainStatus", "-p", "ExecMainStartTimestamp",
                "-p", "ExecMainExitTimestamp", "-p", "InactiveEnterTimestamp",
            ])
            shown = _blocks(output)

        results, saved = {}, {}
        for timer in timers:
            block = units.get(timer, {})
            service = shown.get(block.get("Unit", ""))
            if service is None:
                results[timer] = Status("unreadable")
                if timer in self._saved:
                    saved[timer] = self._saved[timer]
                continue
            live = service_status(service)
            last = self._saved.get(timer)
            if live and last and live.state == "passed" and live.checked_at == last.checked_at:
                live = last  # the same run: `systemctl reset-failed` clears its failure
            if live and live.state in ("passed", "failed"):
                saved[timer] = live
            elif timer in self._saved:
                saved[timer] = self._saved[timer]
            if live and live.state == "running":
                results[timer] = live
            elif block.get("ActiveState") != "active":
                last = saved.get(timer)
                results[timer] = Status("stopped", last.checked_at if last else None)
            else:
                results[timer] = saved.get(timer) or Status("none")
        self._save(saved)
        return results

    def get(self, tasks: Iterable[Task]) -> dict[str, Status]:
        """Results by task id, for scanned tasks with no status_file of their own."""
        ids = {task.match: task for task in tasks if task.match and not task.status_file}
        timers = tuple(sorted(unit for unit in ids if _UNIT.match(unit)))
        with self._lock:
            now = self._clock()
            if timers and (timers != self._key or now - self._read_at >= REFRESH_SECONDS):
                self._timers = self._read_timers(timers)
                self._key, self._read_at = timers, now
            results = {timer: self._timers[timer] for timer in timers}
        for task_id, task in ids.items():
            if task_id not in results:
                status = read_status(result_path(self._cron_dir, task_id), task.result_max_age_hours)
                results[task_id] = Status("none") if status.state == "never" else status
        return results
