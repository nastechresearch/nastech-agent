"""Tests for subprocess HOME handling in profile mode.

Nastech state stays profile-scoped through NASTECH_HOME. Host subprocesses should
keep the user's real HOME by default so external CLIs find existing credentials.
Containers still use the profile home for persistence, and users can explicitly
opt into profile HOME isolation on the host.

See: https://github.com/NastechResearch/nastech-agent/issues/25114
See: https://github.com/NastechResearch/nastech-agent/issues/36144
See: https://github.com/NastechResearch/nastech-agent/issues/29015
"""

from pathlib import Path

import nastech_constants



# ---------------------------------------------------------------------------
# get_subprocess_home()
# ---------------------------------------------------------------------------

class TestGetSubprocessHome:
    """Unit tests for nastech_constants.get_subprocess_home()."""

    def _host_mode(self, monkeypatch):
        monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
        monkeypatch.delenv("TERMINAL_HOME_MODE", raising=False)
        monkeypatch.delenv("NASTECH_REAL_HOME", raising=False)

    def _container_mode(self, monkeypatch):
        monkeypatch.setattr(nastech_constants, "is_container", lambda: True)
        monkeypatch.delenv("TERMINAL_HOME_MODE", raising=False)
        monkeypatch.delenv("NASTECH_REAL_HOME", raising=False)



    def test_host_auto_keeps_real_home_when_profile_home_exists(self, tmp_path, monkeypatch):
        """Host installs should not hide real ~/.ssh, ~/.gitconfig, ~/.azure, etc."""
        self._host_mode(monkeypatch)
        real_home = tmp_path / "real-home"
        nastech_home = real_home / ".nastech" / "profiles" / "coder"
        profile_home = nastech_home / "home"
        profile_home.mkdir(parents=True)
        monkeypatch.setenv("HOME", str(real_home))
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
        from nastech_constants import get_subprocess_home
        assert get_subprocess_home() is None

    def test_host_auto_repairs_missing_home(self, tmp_path, monkeypatch):
        """A systemd system unit with no HOME at all should still get real HOME repaired."""
        self._host_mode(monkeypatch)
        real_home = tmp_path / "real-home"
        nastech_home = real_home / ".nastech" / "profiles" / "coder"
        profile_home = nastech_home / "home"
        profile_home.mkdir(parents=True)
        monkeypatch.delenv("HOME", raising=False)
        monkeypatch.setenv("NASTECH_REAL_HOME", str(real_home))
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
        from nastech_constants import get_subprocess_home
        assert get_subprocess_home() == str(real_home)

    def test_terminal_child_env_carries_home_when_host_has_none(self, tmp_path, monkeypatch):
        """A host with no HOME at all (systemd system unit without User=) must still hand
        terminal children a HOME; without it a `set -u` script dies on its first `$HOME` (#116081).

        Drives the production spawn seam, terminal_backends.local.build_subprocess_env, not the
        resolver directly.
        """
        self._host_mode(monkeypatch)
        real_home = tmp_path / "real-home"
        real_home.mkdir()
        monkeypatch.delenv("HOME", raising=False)
        monkeypatch.setenv("NASTECH_REAL_HOME", str(real_home))
        monkeypatch.setenv("NASTECH_HOME", str(tmp_path / ".nastech"))
        from terminal_backends.local import build_subprocess_env
        assert build_subprocess_env()["HOME"] == str(real_home)

    def test_container_auto_uses_profile_home_when_home_dir_exists(self, tmp_path, monkeypatch):
        self._container_mode(monkeypatch)
        nastech_home = tmp_path / ".nastech"
        profile_home = nastech_home / "home"
        profile_home.mkdir(parents=True)
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
        from nastech_constants import get_subprocess_home
        assert get_subprocess_home() == str(profile_home)

    def test_returns_profile_specific_path(self, tmp_path, monkeypatch):
        """Explicit profile mode keeps the old per-profile HOME behavior."""
        self._host_mode(monkeypatch)
        profile_dir = tmp_path / ".nastech" / "profiles" / "coder"
        profile_dir.mkdir(parents=True)
        profile_home = profile_dir / "home"
        profile_home.mkdir()
        monkeypatch.setenv("TERMINAL_HOME_MODE", "profile")
        monkeypatch.setenv("NASTECH_HOME", str(profile_dir))
        from nastech_constants import get_subprocess_home
        assert get_subprocess_home() == str(profile_home)

    def test_real_mode_repairs_parent_home_already_pointing_at_profile(self, tmp_path, monkeypatch):
        self._host_mode(monkeypatch)
        profile_dir = tmp_path / ".nastech" / "profiles" / "coder"
        profile_home = profile_dir / "home"
        profile_home.mkdir(parents=True)
        real_home = tmp_path / "real-home"
        real_home.mkdir()
        monkeypatch.setenv("TERMINAL_HOME_MODE", "real")
        monkeypatch.setenv("NASTECH_HOME", str(profile_dir))
        monkeypatch.setenv("HOME", str(profile_home))
        monkeypatch.setenv("NASTECH_REAL_HOME", str(real_home))

        from nastech_constants import get_subprocess_home, get_real_home

        assert get_real_home() == str(real_home)
        assert get_subprocess_home() == str(real_home)


    def test_two_profiles_get_different_homes(self, tmp_path, monkeypatch):
        self._container_mode(monkeypatch)
        base = tmp_path / ".nastech" / "profiles"
        for name in ("alpha", "beta"):
            p = base / name
            p.mkdir(parents=True)
            (p / "home").mkdir()

        from nastech_constants import get_subprocess_home

        monkeypatch.setenv("NASTECH_HOME", str(base / "alpha"))
        home_a = get_subprocess_home()

        monkeypatch.setenv("NASTECH_HOME", str(base / "beta"))
        home_b = get_subprocess_home()

        assert home_a is not None
        assert home_b is not None
        assert home_a != home_b
        assert Path(home_a).parts[-2:] == ("alpha", "home")
        assert Path(home_b).parts[-2:] == ("beta", "home")



# ---------------------------------------------------------------------------
# _make_run_env() injection
# ---------------------------------------------------------------------------

class TestMakeRunEnvHomeInjection:
    """Verify _make_run_env() applies the subprocess HOME policy."""

    def test_host_auto_preserves_real_home_when_profile_home_exists(self, tmp_path, monkeypatch):
        nastech_home = tmp_path / "nastech"
        nastech_home.mkdir()
        (nastech_home / "home").mkdir()
        real_home = tmp_path / "real-home"
        real_home.mkdir()
        monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
        monkeypatch.setenv("HOME", str(real_home))
        monkeypatch.setenv("PATH", "/usr/bin:/bin")

        from terminal_backends.local import _make_run_env
        result = _make_run_env({})

        assert result["HOME"] == str(real_home)
        assert result["NASTECH_REAL_HOME"] == str(real_home)

    def test_profile_mode_injects_profile_home_when_profile_home_exists(self, tmp_path, monkeypatch):
        nastech_home = tmp_path / "nastech"
        nastech_home.mkdir()
        (nastech_home / "home").mkdir()
        real_home = tmp_path / "real-home"
        real_home.mkdir()
        monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
        monkeypatch.setenv("TERMINAL_HOME_MODE", "profile")
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
        monkeypatch.setenv("HOME", str(real_home))
        monkeypatch.setenv("PATH", "/usr/bin:/bin")

        from terminal_backends.local import _make_run_env
        result = _make_run_env({})

        assert result["HOME"] == str(nastech_home / "home")
        assert result["NASTECH_REAL_HOME"] == str(real_home)

    def test_no_injection_when_home_dir_missing(self, tmp_path, monkeypatch):
        nastech_home = tmp_path / "nastech"
        nastech_home.mkdir()
        # No home/ subdirectory
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
        monkeypatch.setenv("HOME", "/root")
        monkeypatch.setenv("PATH", "/usr/bin:/bin")

        from terminal_backends.local import _make_run_env
        result = _make_run_env({})

        assert result["HOME"] == "/root"

    def test_no_injection_when_nastech_home_unset(self, monkeypatch):
        monkeypatch.delenv("NASTECH_HOME", raising=False)
        monkeypatch.setenv("HOME", "/home/user")
        monkeypatch.setenv("PATH", "/usr/bin:/bin")

        from terminal_backends.local import _make_run_env
        result = _make_run_env({})

        assert result["HOME"] == "/home/user"



# ---------------------------------------------------------------------------
# _sanitize_subprocess_env() injection
# ---------------------------------------------------------------------------

class TestSanitizeSubprocessEnvHomeInjection:
    """Verify _sanitize_subprocess_env() applies the subprocess HOME policy."""

    def test_host_auto_preserves_real_home_when_profile_home_exists(self, tmp_path, monkeypatch):
        nastech_home = tmp_path / "nastech"
        nastech_home.mkdir()
        (nastech_home / "home").mkdir()
        real_home = tmp_path / "real-home"
        real_home.mkdir()
        monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))

        base_env = {"HOME": str(real_home), "PATH": "/usr/bin", "USER": "root"}
        from terminal_backends.local import _sanitize_subprocess_env
        result = _sanitize_subprocess_env(base_env)

        assert result["HOME"] == str(real_home)
        assert result["NASTECH_REAL_HOME"] == str(real_home)

    def test_profile_mode_injects_profile_home_when_profile_home_exists(self, tmp_path, monkeypatch):
        nastech_home = tmp_path / "nastech"
        nastech_home.mkdir()
        (nastech_home / "home").mkdir()
        real_home = tmp_path / "real-home"
        real_home.mkdir()
        monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
        monkeypatch.setenv("TERMINAL_HOME_MODE", "profile")
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))

        base_env = {"HOME": str(real_home), "PATH": "/usr/bin", "USER": "root"}
        from terminal_backends.local import _sanitize_subprocess_env
        result = _sanitize_subprocess_env(base_env)

        assert result["HOME"] == str(nastech_home / "home")
        assert result["NASTECH_REAL_HOME"] == str(real_home)

    def test_no_injection_when_home_dir_missing(self, tmp_path, monkeypatch):
        nastech_home = tmp_path / "nastech"
        nastech_home.mkdir()
        monkeypatch.setenv("NASTECH_HOME", str(nastech_home))

        base_env = {"HOME": "/root", "PATH": "/usr/bin"}
        from terminal_backends.local import _sanitize_subprocess_env
        result = _sanitize_subprocess_env(base_env)

        assert result["HOME"] == "/root"



# ---------------------------------------------------------------------------
# Profile bootstrap
# ---------------------------------------------------------------------------

class TestProfileBootstrap:
    """Verify new profiles get a home/ subdirectory."""


    def test_create_profile_bootstraps_home_dir(self, tmp_path, monkeypatch):
        """create_profile() should create home/ inside the profile dir."""
        home = tmp_path / ".nastech"
        home.mkdir()
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("NASTECH_HOME", str(home))

        from nastech_cli.profiles import create_profile
        profile_dir = create_profile("testbot", no_alias=True)
        assert (profile_dir / "home").is_dir()


# ---------------------------------------------------------------------------
# Python process HOME unchanged
# ---------------------------------------------------------------------------



def test_bound_profile_home_mode_beats_the_launch_profiles_bridged_value(tmp_path, monkeypatch):
    """A served profile's ``home_mode: profile`` decides its subprocess HOME even though
    ``os.environ`` carries the LAUNCH profile's bridged ``TERMINAL_HOME_MODE=auto`` (#146103)."""
    from agent.runtime_scope import bind_profile_scope
    from terminal_backends.local import _make_run_env

    monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
    launch = tmp_path / "fakehome" / ".nastech"
    served = launch / "profiles" / "w"
    (served / "home").mkdir(parents=True)
    (served / "config.yaml").write_text("terminal:\n  home_mode: profile\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path / "fakehome"))
    monkeypatch.setenv("NASTECH_HOME", str(launch))
    monkeypatch.setenv("TERMINAL_HOME_MODE", "auto")  # the launch profile's gateway bridge

    with bind_profile_scope(served):
        assert nastech_constants.get_subprocess_home() == str(served / "home")
        assert _make_run_env({})["HOME"] == str(served / "home")


def test_policy_frozen_before_home_mode_keeps_the_bridged_mode(tmp_path, monkeypatch):
    """A session policy frozen before ``home_mode`` reached the terminal policy carries no key. It keeps
    the mode the process bridged from the profile's config, never drops ``home_mode: profile`` to
    ``auto`` (the real ``$HOME``) until the session's policy is refreshed (#146103)."""
    from agent.runtime_scope import bind_terminal_policy
    from terminal_backends.terminal_scope import build_profile_terminal_scope

    monkeypatch.setattr(nastech_constants, "is_container", lambda: False)
    launch = tmp_path / "fakehome" / ".nastech"
    (launch / "home").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(tmp_path / "fakehome"))
    monkeypatch.setenv("NASTECH_HOME", str(launch))
    monkeypatch.setenv("TERMINAL_HOME_MODE", "profile")  # the gateway's bridge of home_mode: profile
    frozen = {k: v for k, v in build_profile_terminal_scope(launch).items() if k != "TERMINAL_HOME_MODE"}

    token = bind_terminal_policy(frozen, profile_home=str(launch))
    try:
        assert nastech_constants.get_subprocess_home() == str(launch / "home")
    finally:
        token.reset()
