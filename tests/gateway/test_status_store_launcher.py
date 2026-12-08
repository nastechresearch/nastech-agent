"""A gateway a Microsoft Store install's sign-in launcher started is still recognized (#154335).

The chain is wscript -> the alias (``%LOCALAPPDATA%\\Microsoft\\WindowsApps\\<name>.exe``), which
Windows starts as the payload's launcher exe ``bin\\<name>.exe`` -> ``python.exe`` running that exe's
embedded entry point with the same arguments. A desktop channel build names its launcher
``nastech-<channel>``, so the matcher must know this install's own launcher name.
"""
import pytest

import gateway.status as gateway_status
from pm import environments

pytestmark = pytest.mark.platforms("any")

_PACKAGE = r"C:\Program Files\WindowsApps\NastechResearchInc.NastechAgent_2026.7946.591.0_x64__sznbd6dv1j3v4"
_PYTHON = rf'"{_PACKAGE}\app\resources\agent-payload\tools\python-3.14\python.exe"'
_ALIASES = r"C:\Users\Sam\AppData\Local\Microsoft\WindowsApps"


def _shapes(name):
    exe = rf'"{_PACKAGE}\app\resources\agent-payload\bin\{name}.exe"'
    return [
        rf'"{_ALIASES}\{name}.exe" gateway run',  # how the launcher spells it
        rf'"{_ALIASES}\NastechResearchInc.NastechAgent_sznbd6dv1j3v4\{name}.exe" --profile work gateway run',
        f"{exe} gateway run",  # the launcher exe Windows started
        f"{_PYTHON} {exe} gateway run",  # its python child
        f"{_PYTHON} {exe} -p work gateway run --quiet",
    ]


@pytest.fixture
def launcher_names(monkeypatch):
    def use(*names):
        monkeypatch.setattr(gateway_status, "cli_launcher_names", lambda: frozenset(names))
        gateway_status._gateway_command_subcommand.cache_clear()

    yield use
    gateway_status._gateway_command_subcommand.cache_clear()


@pytest.mark.parametrize("command", _shapes("nastech"))
def test_a_stable_store_gateway_is_recognized(launcher_names, command):
    launcher_names("nastech", "nastech.exe")
    assert gateway_status.looks_like_gateway_command_line(command)


@pytest.mark.parametrize("command", _shapes("nastech-canary"))
def test_a_channel_store_gateway_is_recognized_by_this_install(launcher_names, command):
    launcher_names("nastech", "nastech.exe", "nastech-canary", "nastech-canary.exe")
    assert gateway_status.looks_like_gateway_command_line(command)
    launcher_names("nastech", "nastech.exe")  # another install's name is not ours
    assert not gateway_status.looks_like_gateway_command_line(command)


@pytest.mark.parametrize("command", [
    rf'"{_ALIASES}\nastech-canary.exe" gateway status',
    rf'"{_ALIASES}\nastech-canary-acp.exe" gateway run',
    rf'"{_ALIASES}\nastech-canaryx.exe" gateway run',
    r'wscript.exe //B //Nologo "C:\Users\Sam\AppData\Local\nastech\gateway-service\Nastech_Gateway.vbs"',
])
def test_other_commands_are_not_a_gateway(launcher_names, command):
    launcher_names("nastech", "nastech.exe", "nastech-canary", "nastech-canary.exe")
    assert not gateway_status.looks_like_gateway_command_line(command)


def test_the_launcher_names_come_from_the_payload(monkeypatch):
    monkeypatch.setattr(environments, "cli_command_name", lambda _root: "nastech-canary")
    environments.cli_launcher_names.cache_clear()
    try:
        assert environments.cli_launcher_names() == {"nastech", "nastech.exe", "nastech-canary", "nastech-canary.exe"}
    finally:
        environments.cli_launcher_names.cache_clear()


@pytest.mark.parametrize("error", [RuntimeError("payload launcher escapes its root"),
                                   ValueError("lstat: embedded null character in path")])
def test_an_unreadable_manifest_keeps_the_stable_names(monkeypatch, error):
    def broken_manifest(_root):
        raise error

    monkeypatch.setattr(environments, "cli_command_name", broken_manifest)
    environments.cli_launcher_names.cache_clear()
    gateway_status._gateway_command_subcommand.cache_clear()
    try:
        assert environments.cli_launcher_names() == {"nastech", "nastech.exe"}
        assert gateway_status.looks_like_gateway_command_line("nastech gateway run")
    finally:
        environments.cli_launcher_names.cache_clear()
        gateway_status._gateway_command_subcommand.cache_clear()
