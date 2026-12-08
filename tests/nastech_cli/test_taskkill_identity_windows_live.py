"""Live Windows probes for the fail-closed taskkill process-identity guard.

Runs only on real Windows (the on-demand ``wine2e/**`` windows-latest lane).
These tests spawn REAL processes and drive the REAL guard code against the
live process table — the coverage the mocked Linux suites cannot provide.

Class under test (#98814 / #89614):

- ``gateway.status.terminate_pid(force=True)`` requires a matching
  ``expected_start_time`` and must refuse (never taskkill) on a missing or
  mismatched identity.
- ``nastech_cli._subprocess_compat.pid_is_nastech`` fails closed on foreign
  processes and identity mismatches.
"""
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.platforms("windows")  # live taskkill-identity probes are Windows-only


def _spawn_sleeper(seconds: int = 60) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-c", f"import time; time.sleep({seconds})"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )


def _cleanup(proc: subprocess.Popen) -> None:
    try:
        proc.kill()
    except OSError:
        pass
    try:
        proc.wait(timeout=20)
    except Exception:
        pass


def _taskkill_missing_child(target: subprocess.Popen, *, kill: bool):
    """A ``subprocess.run`` stand-in for taskkill: optionally TerminateProcess the target (as
    taskkill does first), then exit 128 with the descendant error the CI runner printed."""
    def run(cmd, **kwargs):
        assert cmd[:3] == ["taskkill", "/PID", str(target.pid)]
        if kill:
            target.kill()
        return SimpleNamespace(returncode=128, stdout="", stderr=(
            f"ERROR: The process with PID 1 (child process of PID {target.pid}) could not be "
            "terminated.\nReason: There is no running instance of the task."))
    return run


class TestTerminatePidIdentityLive:
    def test_matching_identity_kills_real_process(self):
        from gateway.status import get_process_start_time, terminate_pid

        proc = _spawn_sleeper()
        # Give the real-time scan a beat with the fresh process object
        # before fingerprinting and killing it (the same OS-beat pattern
        # the dead-PID sibling test uses for process teardown).
        time.sleep(1.0)  # health: allow HX013 -- real-time beat for the free runner
        try:
            start = get_process_start_time(proc.pid)
            assert start is not None, "live process must have a fingerprint"
            terminate_pid(proc.pid, force=True, expected_start_time=start)
            assert proc.wait(timeout=30) is not None
        finally:
            _cleanup(proc)

    def test_descendant_already_reaped_does_not_fail_a_kill_that_landed(self, monkeypatch):
        """taskkill /T exits non-zero when a descendant is gone before it gets there; a venv
        ``python.exe`` launcher's interpreter child dies with the launcher, so the CI sleeper hit
        this (run 47926493920). The stand-in really terminates the target, then reports the exact
        child error taskkill printed on CI: the target is dead, so the kill succeeded."""
        from gateway import status

        proc = _spawn_sleeper()
        try:
            start = status.get_process_start_time(proc.pid)
            assert start is not None, "live process must have a fingerprint"
            monkeypatch.setattr(status.subprocess, "run", _taskkill_missing_child(proc, kill=True))
            status.terminate_pid(proc.pid, force=True, expected_start_time=start)
            assert proc.wait(timeout=30) is not None
        finally:
            _cleanup(proc)

    def test_taskkill_error_stands_while_the_target_still_runs(self, monkeypatch):
        from gateway import status

        proc = _spawn_sleeper()
        try:
            start = status.get_process_start_time(proc.pid)
            assert start is not None, "live process must have a fingerprint"
            monkeypatch.setattr(status.subprocess, "run", _taskkill_missing_child(proc, kill=False))
            with pytest.raises(OSError, match="no running instance of the task"):
                status.terminate_pid(proc.pid, force=True, expected_start_time=start)
            assert proc.poll() is None
        finally:
            _cleanup(proc)

    def test_missing_expectation_refuses_and_process_survives(self):
        from gateway.status import terminate_pid

        proc = _spawn_sleeper()
        try:
            with pytest.raises(OSError, match="start-time guard"):
                terminate_pid(proc.pid, force=True)
            assert proc.poll() is None, "refusal must leave the process running"
        finally:
            _cleanup(proc)

    def test_mismatched_identity_refuses_and_process_survives(self):
        """The recycled-PID scenario: recorded identity != live identity."""
        from gateway.status import get_process_start_time, terminate_pid

        # Simulate recycling: capture the identity of a process that then
        # dies, and respawn a DIFFERENT process. We can't force Windows to
        # hand back the same PID, so assert the guard refuses when the stale
        # fingerprint is presented against the new (different) live process.
        victim = _spawn_sleeper(1)
        stale_start = get_process_start_time(victim.pid)
        victim.wait(timeout=60)

        impostor = _spawn_sleeper()
        try:
            live_start = get_process_start_time(impostor.pid)
            assert live_start is not None
            if stale_start == live_start:
                pytest.skip("fingerprints collided; cannot express mismatch")
            with pytest.raises(OSError, match="identity"):
                terminate_pid(
                    impostor.pid, force=True, expected_start_time=stale_start
                )
            assert impostor.poll() is None, "mismatch must never kill"
        finally:
            _cleanup(impostor)

    def test_dead_pid_identity_unavailable_refuses(self):
        from gateway.status import get_process_start_time, terminate_pid

        proc = _spawn_sleeper(1)
        pid = proc.pid
        start = get_process_start_time(pid)
        proc.wait(timeout=60)
        # Give the OS a beat to drop the process object.
        time.sleep(0.5)
        if get_process_start_time(pid) == start:
            pytest.skip("PID instantly recycled onto identical fingerprint")
        with pytest.raises(OSError):
            terminate_pid(pid, force=True, expected_start_time=start)


class TestPidIsNastechLive:
    def test_foreign_real_process_is_refused(self):
        """A live non-Nastech process (bare python sleeper in a temp-ish argv)
        must never be judged safe for taskkill."""
        from nastech_cli._subprocess_compat import pid_is_nastech

        proc = _spawn_sleeper()
        try:
            # sys.executable in CI lives under a uv/hostedtoolcache path with
            # no 'nastech' token; if the checkout path itself contains one this
            # assertion is environment-dependent, so guard for it.
            if "nastech" in sys.executable.lower():
                pytest.skip("interpreter path names nastech; probe would match")
            assert pid_is_nastech(proc.pid) is False
        finally:
            _cleanup(proc)

    def test_stale_fingerprint_is_refused_even_for_nastech_argv(self):
        from gateway.status import get_process_start_time
        from nastech_cli._subprocess_compat import pid_is_nastech

        proc = _spawn_sleeper()
        try:
            live = get_process_start_time(proc.pid)
            assert live is not None
            assert (
                pid_is_nastech(proc.pid, expected_start_time=live + 12345) is False
            )
        finally:
            _cleanup(proc)

    def test_nonexistent_pid_is_refused(self):
        from nastech_cli._subprocess_compat import pid_is_nastech

        assert pid_is_nastech(2**24) is False