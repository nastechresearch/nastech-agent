"""Paths of a canary Microsoft Store install, shared by this folder's tests (#154335).

Windows spellings, handled with ``ntpath`` by the code under test, so the tests run on every host.
"""
from nastech_cli import gateway_windows

FULL_NAME = "NastechResearchInc.NastechAgent_2026.7946.591.0_x64__sznbd6dv1j3v4"
PYTHON = rf"C:\Program Files\WindowsApps\{FULL_NAME}\app\resources\agent-payload\tools\python-3.14\python.exe"
ALIASES = r"C:\Users\Sam\AppData\Local\Microsoft\WindowsApps"
PER_PACKAGE = rf"{ALIASES}\NastechResearchInc.NastechAgent_sznbd6dv1j3v4\nastech-canary.exe"
# The shared path every package declaring ``nastech-canary`` competes for; a launcher never runs it.
SHARED = rf"{ALIASES}\nastech-canary.exe"


def as_unpackaged(monkeypatch):
    """The same paths seen as an ordinary install: Program Files is elsewhere, so nothing is a package."""
    monkeypatch.setenv("ProgramFiles", r"D:\Programs")


def settings(home, profile=""):
    return (PYTHON, str(home), str(home), profile)


def vbs_lines(home, profile=""):
    return gateway_windows._render_launchers(settings(home, profile), home / "Nastech_Gateway.cmd")[1][1].splitlines()
