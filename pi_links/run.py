"""Runs a cron job and records whether it worked.

Installed as `pi-links-run`. The job keeps its output, input, working directory
and exit status. A problem recording the result is reported on stderr and never
affects the job.
"""

from __future__ import annotations

import shlex
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pi_links.results import result_path, write_json  # noqa: E402
from pi_links.scan import script_from_command  # noqa: E402


def run_job(command: list[str]) -> tuple[int, str]:
    """Return the exit status and, on failure, the reason."""
    try:
        process = subprocess.Popen(command)
    except OSError as exc:
        print(f"pi-links-run: {command[0]}: {exc.strerror}", file=sys.stderr)
        return (127 if isinstance(exc, FileNotFoundError) else 126), f"could not start: {exc.strerror}"
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda received, _frame: process.send_signal(received))
    code = process.wait()
    if code < 0:
        return 128 - code, f"killed by signal {-code}"
    return code, f"exit status {code}" if code else ""


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("Usage: pi-links-run COMMAND [ARGUMENT...]", file=sys.stderr)
        return 2
    folder, command = argv[0], argv[1:]
    code, reason = run_job(command)
    task_id = script_from_command(shlex.join(command))
    if not task_id:
        print("pi-links-run: result not recorded, the command has no script with a full path", file=sys.stderr)
        return code
    try:
        write_json(result_path(folder, task_id), {
            "task": task_id,
            "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "ok": code == 0,
            "summary": reason,
        })
    except OSError as exc:
        print(f"pi-links-run: result not recorded: {exc.strerror}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
