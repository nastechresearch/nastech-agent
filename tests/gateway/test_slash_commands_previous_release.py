"""``gateway.slash_commands`` spawns detached updates against a v0.23.6 ``_subprocess_compat``."""

from __future__ import annotations

import importlib
import subprocess
import sys
import types

import nastech_cli


def test_gateway_slash_commands_spawn_update_survives_v0236_subprocess_compat(tmp_path, monkeypatch):
    real_compat = importlib.import_module("nastech_cli._subprocess_compat")
    legacy = types.ModuleType("nastech_cli._subprocess_compat")
    for name, value in vars(real_compat).items():
        if name != "reap_in_background":
            setattr(legacy, name, value)
    monkeypatch.setitem(sys.modules, "nastech_cli._subprocess_compat", legacy)
    monkeypatch.setattr(nastech_cli, "_subprocess_compat", legacy)

    spawned: list[list[str]] = []

    def fake_popen(argv, **_kwargs):
        spawned.append(list(argv))
        return types.SimpleNamespace(pid=4242)

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(legacy, "popen_detached", fake_popen)

    from gateway import slash_commands

    slash_commands._spawn_detached_update(["nastech"], tmp_path / "out.log", tmp_path / "rc.txt")
    assert len(spawned) == 1
