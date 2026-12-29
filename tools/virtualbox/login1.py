# SPDX-License-Identifier: MIT
"""Bounded GNOME guest readiness probe. Never start a service via D-Bus."""
import os
import re
import subprocess
import sys
import time

NAME = "org.freedesktop.login1"
BUS = ("busctl", "--system", "--no-pager", "--auto-start=no", "call")
OWNER = (*BUS, "org.freedesktop.DBus", "/org/freedesktop/DBus",
         "org.freedesktop.DBus", "NameHasOwner", "s", NAME)
PING = (*BUS, NAME, "/org/freedesktop/login1", "org.freedesktop.DBus.Peer", "Ping")
BUDGET = 10.0
INTERVAL = 0.1


def query(command, timeout):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                                env=dict(os.environ, LC_ALL="C"), errors="replace")
    except subprocess.TimeoutExpired:
        return "call-timeout", ""
    except OSError:
        return "exec-error", ""
    if not result.returncode:
        return "ok", result.stdout.strip()
    # Keep only a fixed error category. Never forward credentials or raw stderr.
    error = result.stderr.lower()
    for reason, fragments in (
        ("denied", ("access denied", "permission denied", "not authorized", "accessdenied")),
        ("no-owner", ("namehasnoowner", "has no owner", "serviceunknown", "not provided by any",
                      "is not activatable", "no such name", "not owned")),
        ("bus-unavailable", ("connection refused", "connection reset", "transport endpoint",
                             "not connected", "no such file or directory", "timed out")),
    ):
        if any(fragment in error for fragment in fragments):
            return reason, ""
    return "command-error", ""


def unit_states(timeout):
    # One bounded query, even on failure. Restrict fields and values to unit metadata.
    units = ("dbus.service", "systemd-logind.service")
    result, output = query(("systemctl", "show", "--no-pager",
                            "-p", "Id,ActiveState,SubState,ActiveEnterTimestampMonotonic,NRestarts",
                            *units), timeout)
    if result != "ok":
        print(f"KW-LOGIN1 units={result}", flush=True)
        return False
    failed = False
    for block in output.split("\n\n"):
        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        def value(key):
            raw = fields.get(key, "")
            return raw if re.fullmatch(r"[a-zA-Z0-9_.-]+", raw) else "unknown"
        failed |= value("ActiveState") == "failed"
        print(f"KW-LOGIN1 unit={value('Id')} active={value('ActiveState')} sub={value('SubState')} "
              f"active_us={value('ActiveEnterTimestampMonotonic')} restarts={value('NRestarts')}",
              flush=True)
    return failed


def wait_ready(start_rc):
    start = time.monotonic()
    deadline = start + BUDGET
    attempt = 0
    first_issue = None
    last_snapshot = None

    def log(event, detail):
        elapsed = int((time.monotonic() - start) * 1000)
        print(f"KW-LOGIN1 event={event} attempt={attempt} elapsed_ms={elapsed} {detail}", flush=True)

    def fail(reason):
        log("failed", f"reason={reason} first={first_issue or reason}")
        return 1

    log("start", f"systemctl_rc={start_rc}")
    if start_rc:
        unit_states(1.0)
        return fail("start-timeout" if start_rc == 124 else "start-error")

    while time.monotonic() < deadline:
        attempt += 1
        step = "owner"
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        result, reply = query(OWNER, min(1.0, remaining))
        if result == "ok":
            if reply == "b false":
                result = "no-owner"
            elif reply != "b true":
                result = "invalid-reply"
            elif time.monotonic() < deadline:
                log("owner", "registered=yes")
                step = "ping"
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                result, _ = query(PING, min(1.0, remaining))
                remaining = deadline - time.monotonic()
                if result == "ok" and remaining > 0:
                    if unit_states(min(1.0, remaining)):
                        return fail("unit-failed")
                    if time.monotonic() >= deadline:
                        break
                    log("ready", f"ping=ok first={first_issue or 'none'}")
                    return 0
        if result == "ok":  # A late reply is not a pass.
            break
        issue = f"{step}-{result}"
        first_issue = first_issue or issue
        if result not in ("no-owner", "call-timeout", "bus-unavailable"):
            unit_states(1.0)
            return fail(issue)
        log("wait", f"reason={issue}")
        remaining = deadline - time.monotonic()
        if remaining > 0 and (last_snapshot is None or time.monotonic() - last_snapshot >= 1):
            last_snapshot = time.monotonic()
            if unit_states(min(remaining, 0.5)):
                return fail("unit-failed")
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(INTERVAL, remaining))
    unit_states(1.0)
    return fail("deadline")


if __name__ == "__main__":
    sys.exit(wait_ready(int(sys.argv[1])))
