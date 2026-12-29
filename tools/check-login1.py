# SPDX-License-Identifier: MIT
"""Offline regression checks. Never query the host's system bus or service manager."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "virtualbox"))
import login1

ACTIVE = "Id=dbus-broker.service\nActiveState=active\nSubState=running\n\n" \
         "Id=systemd-logind.service\nActiveState=active\nSubState=running\nNRestarts=0"


class Readiness(unittest.TestCase):
    def probe(self, replies, *, start_rc=0, units=ACTIVE):
        clock = 0.0
        replies = iter(replies)
        self.calls = []

        def sleep(delay):
            nonlocal clock
            self.assertGreater(delay, 0)
            self.assertLessEqual(delay, 0.1)
            clock += delay

        def run(cmd, *, timeout, env, **kwargs):
            nonlocal clock
            self.assertEqual(env["LC_ALL"], "C")
            self.assertTrue(0 < timeout <= 1.0)
            if cmd[:2] == ("systemctl", "show"):
                return subprocess.CompletedProcess(cmd, 0, units, "")
            self.assertIn("--auto-start=no", cmd)
            self.assertIn(cmd, (login1.OWNER, login1.PING))
            self.calls.append("owner" if cmd == login1.OWNER else "ping")
            reply = next(replies)
            if reply == "timeout":
                clock += timeout
                raise subprocess.TimeoutExpired(cmd, timeout)
            if reply == "late":
                clock += login1.BUDGET
                reply = ""
            if reply.startswith("error:"):
                return subprocess.CompletedProcess(cmd, 1, "", reply)
            return subprocess.CompletedProcess(cmd, 0, reply, "")

        with patch.object(login1.subprocess, "run", run), \
                patch.object(login1.time, "monotonic", lambda: clock), \
                patch.object(login1.time, "sleep", sleep), redirect_stdout(StringIO()) as log:
            rc = login1.wait_ready(start_rc)
        self.clock = clock
        self.assertEqual(log.getvalue().count("event=ready"), int(rc == 0))
        self.assertEqual(log.getvalue().count("event=failed"), int(rc != 0))
        self.assertNotIn("private-data", log.getvalue())
        return log.getvalue()

    def test_delayed_owner(self):
        log = self.probe(["b false", "b true", ""])
        self.assertEqual(self.calls, ["owner", "owner", "ping"])
        self.assertIn("event=ready attempt=2 elapsed_ms=100 ping=ok first=owner-no-owner", log)
        self.assertIn("unit=systemd-logind.service active=active", log)

    def test_owner_disappears_before_ping(self):
        log = self.probe(["b true", "error: NameHasNoOwner", "b true", ""])
        self.assertEqual(self.calls, ["owner", "ping"] * 2)
        self.assertIn("ping=ok first=ping-no-owner", log)

    def test_transient_failure(self):
        log = self.probe(["error: connection refused", "b true", "timeout", "b true", ""])
        self.assertIn("reason=ping-call-timeout", log)
        self.assertIn("ping=ok first=owner-bus-unavailable", log)

    def test_timeout(self):
        for replies in (["timeout"] * 11, ["b false"] * 110, ["b true", "late"]):
            log = self.probe(replies)
            self.assertAlmostEqual(self.clock, login1.BUDGET)
            self.assertIn("reason=deadline", log)

    def test_start_failed(self):
        for rc, reason in ((1, "start-error"), (124, "start-timeout")):
            self.assertIn("reason=" + reason, self.probe([], start_rc=rc))
            self.assertFalse(self.calls)

    def test_unit_failure(self):
        for replies in (["b false"], ["b true", ""]):
            log = self.probe(replies, units="Id=systemd-logind.service\nActiveState=failed")
            self.assertIn("reason=unit-failed", log)

    def test_diagnostic_metadata(self):
        log = self.probe(["b true", ""], units=ACTIVE + "\nStatusText=private-data")
        self.assertIn("unit=dbus-broker.service active=active", log)
        self.assertIn("restarts=0", log)
        self.assertIn("ping=ok first=none", log)

    def test_terminal_errors(self):
        for replies, reason in ((["private-data"], "owner-invalid-reply"),
                                (["error: private-data"], "owner-command-error"),
                                (["b true", "error: Access denied private-data"], "ping-denied")):
            log = self.probe(replies)
            self.assertIn("reason=" + reason, log)
            self.assertNotIn("event=wait", log)


if __name__ == "__main__":
    unittest.main()
