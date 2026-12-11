"""A host that mirrors the served profile into NASTECH_HOME must not flip launch-home identity.

Nastech WebUI serves several profiles from one process and, for legacy readers, mirrors the active
turn's profile into ``os.environ["NASTECH_HOME"]`` while also installing the context-local override.
Every "is this task routed / is this the launch home" decision that compared the override with the
live env var then saw the served home as the launch home: MCP connections were keyed by bare name
(shared across profiles), the launch residue was never stripped from the served profile's child env,
the launch profile's bridged allow-all grant was seeded into the served profile's secret scope, and
the served profile's ``terminal.*`` config was bridged into the shared process env.
``nastech_constants.pin_process_nastech_home`` gives such hosts one stable anchor for all of them.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import nastech_constants
from nastech_cli.profile_env import is_process_home
from agent.secret_scope import serves_routed_profile
from nastech_cli.env_loader import _process_nastech_home
from terminal_backends.local import _is_routed_home
from tools.mcp.models import _server_key


def _under(home, fn):
    """Run *fn* with *home* installed as the task's Nastech-home override."""
    token = nastech_constants.set_nastech_home_override(home)
    try:
        return fn()
    finally:
        nastech_constants.reset_nastech_home_override(token)


# name -> "does this decision treat *home* as a routed (non-launch) profile?"
ROUTED = {
    "secret_scope.serves_routed_profile": lambda home: _under(home, serves_routed_profile),
    "profile_env.is_process_home": lambda home: not is_process_home(home),
    "environments.local._is_routed_home": lambda home: _is_routed_home(home),
    "env_loader._process_nastech_home": lambda home: _process_nastech_home().resolve() != Path(home).resolve(),
    "mcp_tool_scope._server_key": lambda home: _under(home, lambda: _server_key("atlassian")) != "atlassian",
}


@pytest.fixture
def homes(tmp_path, monkeypatch):
    launch = tmp_path / "launch"
    served = tmp_path / "profiles" / "served"
    launch.mkdir()
    served.mkdir(parents=True)
    monkeypatch.setenv("NASTECH_HOME", str(launch))
    monkeypatch.setattr(nastech_constants, "_PINNED_PROCESS_NASTECH_HOME", None)
    return launch, served


@pytest.mark.parametrize("decision", sorted(ROUTED))
def test_pinned_launch_home_survives_a_mirrored_nastech_home(homes, monkeypatch, decision):
    launch, served = homes
    routed = ROUTED[decision]
    nastech_constants.pin_process_nastech_home(launch)
    monkeypatch.setenv("NASTECH_HOME", str(served))  # the host's per-turn mirror

    assert routed(served) is True
    assert routed(launch) is False
    # The served profile's MCP connection is its own, keyed by its home, not a bare shared name.
    assert _under(served, lambda: _server_key("atlassian")) == (nastech_constants.nastech_home_key(served), "atlassian")
    # Process-asset readers keep following the env var: only routing decisions use the pin.
    assert nastech_constants.get_process_nastech_home() == served
    assert nastech_constants.get_routing_process_nastech_home() == launch


@pytest.mark.parametrize("decision", sorted(ROUTED))
def test_unpinned_or_cleared_pin_keeps_nastech_home_semantics(homes, monkeypatch, decision):
    launch, served = homes
    routed = ROUTED[decision]
    for _ in ("never pinned", "pinned then cleared"):
        monkeypatch.setenv("NASTECH_HOME", str(launch))
        assert routed(served) is True
        assert routed(launch) is False
        monkeypatch.setenv("NASTECH_HOME", str(served))  # mirrored: the env var IS the launch home
        assert routed(served) is False
        nastech_constants.pin_process_nastech_home(launch)
        nastech_constants.pin_process_nastech_home(None)
