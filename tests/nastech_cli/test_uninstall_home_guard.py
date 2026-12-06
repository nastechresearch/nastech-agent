"""Uninstall only ever deletes a directory that is provably a Nastech home."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from nastech_cli import uninstall


@pytest.fixture
def user_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A user home with personal files, a real Nastech home, and a git checkout outside both."""
    user_home = tmp_path / "users" / "me"
    (user_home / "Documents").mkdir(parents=True)
    (user_home / "Documents" / "taxes.txt").write_text("keep", encoding="utf-8")
    (user_home / "Pictures").mkdir()
    (user_home / "Pictures" / "a.jpg").write_text("keep", encoding="utf-8")
    # Launching any ``nastech`` command seeds SOUL.md and the skeleton into NASTECH_HOME;
    # that alone must not make a directory a Nastech home.
    (user_home / "Pictures" / "SOUL.md").write_text("seeded", encoding="utf-8")
    (user_home / "Pictures" / "sessions").mkdir()
    # A project with its own config.yaml and auth.json: the names alone are not Nastech's.
    project_dir = user_home / "code" / "app"
    (project_dir / "src").mkdir(parents=True)
    (project_dir / "src" / "main.py").write_text("keep", encoding="utf-8")
    (project_dir / "config.yaml").write_text("name: app\nversion: 2\n", encoding="utf-8")
    (project_dir / "auth.json").write_text('{"token": "keep"}', encoding="utf-8")
    (user_home / "notes.txt").write_text("keep", encoding="utf-8")
    # Any app may keep its own SQLite file named state.db.
    with closing(sqlite3.connect(user_home / "code" / "app" / "state.db")) as db:
        db.execute("CREATE TABLE kv (key TEXT, value TEXT)")
    nastech_home = user_home / ".nastech"
    nastech_home.mkdir()
    (nastech_home / "config.yaml").write_text("model: {}\n", encoding="utf-8")
    project = tmp_path / "src" / "nastech-agent"
    (project / ".git").mkdir(parents=True)
    (project / "run_agent.py").write_text("keep", encoding="utf-8")
    monkeypatch.setattr(Path, "home", lambda: user_home)
    monkeypatch.setattr(uninstall, "get_project_root", lambda: project)
    return tmp_path, user_home, nastech_home, project


def _link(link: Path, target: Path) -> Path:
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"symlinks unavailable: {exc}")
    return link


_UNSAFE_HOMES = {
    "user-home": lambda root, user, nastech: user,
    "ancestor-of-home": lambda root, user, nastech: user.parent,
    "link-to-user-home": lambda root, user, nastech: _link(root / "nastech-link", user),
    "dir-without-nastech-marker": lambda root, user, nastech: user / "Pictures",
    "project-with-its-own-config": lambda root, user, nastech: user / "code" / "app",
    "regular-file": lambda root, user, nastech: user / "notes.txt",
    "linked-nastech-home": lambda root, user, nastech: _link(root / "linked-nastech", nastech),
}


@pytest.mark.parametrize("mode", ["full", "lite", "data"])
@pytest.mark.parametrize("case", list(_UNSAFE_HOMES))
def test_uninstall_refuses_a_home_it_cannot_prove_is_nastech(user_tree, monkeypatch, mode, case):
    root, user_home, nastech_home, _project = user_tree
    if case == "linked-nastech-home" and mode != "full":
        pytest.skip("only the whole-tree wipe refuses a linked home; the other modes follow it")
    home = _UNSAFE_HOMES[case](root, user_home, nastech_home)
    monkeypatch.setenv("NASTECH_HOME", str(home))
    # Past the guard the real steps would reach this host's services: fail there instead.
    for target in ("nastech_cli.uninstall._perform_uninstall", "nastech_cli.data_cleanup_holders.quiescent_home"):
        monkeypatch.setattr(target, lambda *a, **k: pytest.fail("the guard let the uninstall start"))
    before = sorted(p.relative_to(root) for p in root.rglob("*"))

    with pytest.raises(SystemExit) as refused:
        uninstall.main(["--mode", mode])

    assert refused.value.code == 1
    assert sorted(p.relative_to(root) for p in root.rglob("*")) == before


def test_full_uninstall_still_wipes_a_real_home_reached_through_a_linked_parent(
    user_tree, monkeypatch, capsys,
):
    """A link ABOVE the home (Fedora Atomic's /home -> /var/home, macOS /var) is not a refusal."""
    root, user_home, nastech_home, project = user_tree
    linked_users = _link(root / "home-link", user_home.parent)
    monkeypatch.setenv("NASTECH_HOME", str(linked_users / "me" / ".nastech"))
    for step in ("uninstall_gateway_service", "remove_path_from_shell_configs", "remove_wrapper_script",
                 "remove_node_symlinks", "remove_desktop_app_leftovers", "remove_dashboard_launchd_jobs",
                 "_macos_cache_leftover_dirs", "_discover_named_profiles", "remove_path_from_windows_registry",
                 "remove_nastech_env_vars_windows", "remove_windows_bin_launchers"):
        monkeypatch.setattr(uninstall, step, lambda *a, **k: [])
    monkeypatch.setattr("nastech_cli.gui_uninstall.uninstall_gui", lambda *a, **k: False)

    uninstall.main(["--mode", "full"])

    assert not nastech_home.exists()
    assert not project.exists()
    assert (user_home / "Documents" / "taxes.txt").read_text(encoding="utf-8-sig") == "keep"
    assert "Uninstall Complete" in capsys.readouterr().out


def test_code_uninstall_still_accepts_a_home_whose_data_was_removed(user_tree, monkeypatch, capsys):
    """``--data`` erases every marker file; the follow-up lite/full uninstall must not refuse that home."""
    from types import SimpleNamespace

    root, _user_home, nastech_home, _project = user_tree
    monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
    monkeypatch.setattr("nastech_cli.gui_uninstall.desktop_userdata_dir", lambda: root / "desktop-userdata")

    uninstall.run_data_uninstall(SimpleNamespace(yes=True, dry_run=False, desktop_userdata=None))
    assert not (nastech_home / "config.yaml").exists()
    uninstall.run_uninstall(SimpleNamespace(dry_run=True, yes=False, full=False))

    assert "Nothing was removed" not in capsys.readouterr().out


def test_ownership_check_reads_the_local_config_under_the_remote_backend(user_tree, monkeypatch, capsys):
    """Ownership is about the directory on disk: an unreachable remote config backend must not
    stop the uninstall from recognising a local Nastech home."""
    from types import SimpleNamespace

    _root, _user_home, nastech_home, _project = user_tree
    monkeypatch.setenv("NASTECH_HOME", str(nastech_home))
    monkeypatch.setenv("NASTECH_CONFIG_BACKEND", "remote")
    monkeypatch.setattr(uninstall, "_discover_named_profiles", list)

    uninstall.run_uninstall(SimpleNamespace(dry_run=True, yes=False, full=True))

    out = capsys.readouterr().out
    assert "Dry run" in out and "Nothing was removed" not in out


def test_guard_refuses_the_filesystem_root(user_tree):
    """Checked on the guard alone: driving the uninstaller at ``/`` would rmtree it on a regression."""
    from nastech_cli.data_cleanup import guard_data_removal_home, guard_whole_home_removal

    root, _user_home, _nastech_home, project = user_tree
    for guard in (guard_data_removal_home, guard_whole_home_removal):
        with pytest.raises(ValueError, match="filesystem root"):
            guard(Path(root.anchor), project)
