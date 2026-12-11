"""Behavior tests for bundled desktop source-to-bundle migration (HACORE-860): core flow, git safety, and CLI."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace

import pytest

from nastech_cli.bundle_migration import (
    assess_downgrade_risk,
    compare_versions,
    inspect_git_state,
    inspect_source_install,
    is_official_origin_url,
    migrate_from_source,
)
from tests.nastech_cli.bundle_migration_test_support import (
    _fake_bundle_root,
    _git,
    _init_source_repo,
    _seed_nastech_home,
)


def test_official_origin_url_matching() -> None:
    assert is_official_origin_url("https://github.com/NastechResearch/nastech-agent")
    assert is_official_origin_url("https://github.com/NastechResearch/nastech-agent.git")
    assert is_official_origin_url("git@github.com:NastechResearch/nastech-agent.git")
    assert is_official_origin_url("ssh://git@github.com/nastechresearch/nastech-agent.git")
    assert not is_official_origin_url("https://github.com/someone-else/hermes-agent.git")
    assert not is_official_origin_url("git@gitlab.com:NastechResearch/nastech-agent.git")
    assert not is_official_origin_url("")
    assert not is_official_origin_url(None)



def test_semver_version_comparison() -> None:
    assert compare_versions("0.25.0", "0.24.0") == 1
    assert compare_versions("0.24.0", "0.25.0") == -1
    assert compare_versions("0.25.0", "0.25.0") == 0
    assert compare_versions("0.25.0-rc.1", "0.25.0") == -1
    assert compare_versions("0.25.0-rc.10", "0.25.0-rc.2") == 1
    assert compare_versions("v0.26.0", "0.25.0") == 1
    assert compare_versions("not-a-version", "0.25.0") is None



def test_clean_official_source_full_migration_preserves_data_and_local_bin_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root, version="0.24.0")

    # User data that MUST survive untouched.
    (nastech_home / ".env").write_text("OPENAI_API_KEY=sk-test\n", encoding="utf-8")
    (nastech_home / "skills").mkdir()
    (nastech_home / "skills" / "custom.md").write_text("# Keep me\n", encoding="utf-8")
    from pm.environments import install_key

    old_sha16 = install_key(source_root)
    (nastech_home / "config.yaml").write_text(
        "# User comment must survive\n"
        "model:\n  provider: nastech\n"
        "update:\n  installs:\n"
        f"    {old_sha16}:\n      path: '{source_root}'\n      channel: stable\n"
        "    deadbeef12345678:\n      path: '/other/install'\n      channel: main\n",
        encoding="utf-8",
    )

    # Electron userData must survive untouched.
    userdata = fake_home / ".config" / "Nastech"
    userdata.mkdir(parents=True)
    (userdata / "connections.json").write_text('{"keep": true}\n', encoding="utf-8")

    # Source CLI shim + bundle CLI symlink sibling (bundle symlink MUST stay).
    local_bin = fake_home / ".local" / "bin"
    local_bin.mkdir(parents=True)
    source_shim = local_bin / "nastech"
    source_shim.write_text(f'#!/bin/sh\nexec "{source_root}/.nastech/bin/nastech" "$@"\n', encoding="utf-8")
    bundle_cmd = bundle_root.parent / "bin" / "nastech-acp"
    bundle_cmd.parent.mkdir(parents=True, exist_ok=True)
    bundle_cmd.write_text("#!/bin/sh\n", encoding="utf-8")
    bundle_link = local_bin / "nastech-acp"
    bundle_link.symlink_to(bundle_cmd)

    # Shell rc with BOTH ~/.local/bin (MUST stay) and explicit source checkout PATH (stripped).
    bashrc = fake_home / ".bashrc"
    bashrc.write_text(
        'export PATH="$HOME/.local/bin:$PATH"\n'
        f'export PATH="{source_root}/venv/bin:$PATH"\n',
        encoding="utf-8",
    )

    # Source-owned systemd user unit + source desktop entry + build stamp.
    unit_dir = fake_home / ".config" / "systemd" / "user"
    unit_dir.mkdir(parents=True)
    unit_file = unit_dir / "nastech-gateway.service"
    unit_file.write_text(f"[Service]\nExecStart={source_root}/.nastech/bin/nastech gateway run\n", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(fake_home / ".config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(fake_home / ".local" / "share"))

    desktop_dir = fake_home / ".local" / "share" / "applications"
    desktop_dir.mkdir(parents=True)
    src_desktop = desktop_dir / "com.nastechresearch.nastech.desktop"
    src_desktop.write_text(f"[Desktop Entry]\nExec={source_root}/apps/desktop/release/nastech\n", encoding="utf-8")
    (nastech_home / "desktop-build-stamp.json").write_text("{}\n", encoding="utf-8")

    removed_svcs: list[str] = []
    reregistered: list[tuple[str, bool]] = []

    def fake_remove_svc(svc, _plat, _warn):
        removed_svcs.append(svc.identifier)
        if svc.path:
            Path(svc.path).unlink(missing_ok=True)
        return True

    def fake_reregister(profile: str, is_system: bool, _home: Path) -> bool:
        reregistered.append((profile, is_system))
        return True

    result = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=True,
        bundle_version="0.25.0",
        platform="linux",
        stop_pids_fn=lambda pids, _h, _w: list(pids),
        remove_service_fn=fake_remove_svc,
        reregister_service_fn=fake_reregister,
    )

    assert result.ok is True
    assert result.status == "migrated"
    assert result.deleted_checkout is True
    assert not source_root.exists()
    assert not source_shim.exists()
    assert bundle_link.is_symlink()  # bundle CLI symlink untouched
    assert not unit_file.exists()
    assert removed_svcs == ["nastech-gateway"]
    assert reregistered == [("default", False)]
    assert not src_desktop.exists()
    assert not (nastech_home / "desktop-build-stamp.json").exists()

    # ~/.local/bin stays on PATH; source-checkout PATH line removed.
    rc_text = bashrc.read_text(encoding="utf-8")
    assert "$HOME/.local/bin" in rc_text
    assert str(source_root) not in rc_text

    # User data, comments, sibling install record, and Electron userData preserved.
    cfg_text = (nastech_home / "config.yaml").read_text(encoding="utf-8")
    assert "# User comment must survive" in cfg_text
    assert old_sha16 not in cfg_text
    assert "deadbeef12345678" in cfg_text
    assert (nastech_home / ".env").read_text(encoding="utf-8") == "OPENAI_API_KEY=sk-test\n"
    assert (nastech_home / "skills" / "custom.md").exists()
    assert (userdata / "connections.json").exists()



@pytest.mark.parametrize("dirty_kind", ["dirty_file", "unpushed_commit", "unpushed_branch", "fork_remote", "custom_path"])
def test_unsafe_source_checkouts_refuse_deletion_but_allow_switch_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dirty_kind: str
) -> None:
    fake_home, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)

    if dirty_kind == "custom_path":
        source_root = fake_home / "Projects" / "my-nastech"
        _init_source_repo(source_root)
        local_bin = fake_home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        (local_bin / "nastech").write_text(f'#!/bin/sh\nexec "{source_root}/.nastech/bin/nastech" "$@"\n', encoding="utf-8")
    else:
        source_root = nastech_home / "nastech-agent"
        origin = (
            "https://github.com/alice/hermes-agent.git"
            if dirty_kind == "fork_remote"
            else "https://github.com/NastechResearch/nastech-agent.git"
        )
        _init_source_repo(source_root, origin_url=origin)
        if dirty_kind == "dirty_file":
            (source_root / "untracked.txt").write_text("wip\n", encoding="utf-8")
        elif dirty_kind == "unpushed_commit":
            (source_root / "local.txt").write_text("local commit\n", encoding="utf-8")
            _git(source_root, "add", "local.txt")
            _git(source_root, "commit", "-m", "unpushed")
        elif dirty_kind == "unpushed_branch":
            _git(source_root, "checkout", "-b", "experiment")
            (source_root / "exp.txt").write_text("experiment\n", encoding="utf-8")
            _git(source_root, "add", "exp.txt")
            _git(source_root, "commit", "-m", "branch commit")
            _git(source_root, "checkout", "main")

    inspection = inspect_source_install(nastech_home, running_bundle_root=bundle_root, platform="linux")
    assert inspection.found is True
    assert inspection.can_delete_checkout is False
    assert inspection.git is not None and not inspection.git.safe_to_delete

    # Deletion MUST be refused fail-closed.
    refused = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=True,
        platform="linux",
    )
    assert refused.ok is False
    assert refused.status == "refused"
    assert source_root.exists()

    # Switch-over only (delete_checkout=False) succeeds and keeps the repo untouched.
    switched = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=False,
        platform="linux",
    )
    assert switched.ok is True
    assert switched.status == "switched_only"
    assert switched.deleted_checkout is False
    assert source_root.exists()



def test_sealed_steward_without_git_is_never_detected_or_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)

    sealed = nastech_home / "nastech-agent"
    (sealed / "nastech_cli").mkdir(parents=True)
    (sealed / "nastech_cli" / "__init__.py").write_text("", encoding="utf-8")
    (sealed / "install-stamp.json").write_text(
        json.dumps({"distribution": "nix", "updateMechanism": "external"}),
        encoding="utf-8",
    )

    inspection = inspect_source_install(nastech_home, running_bundle_root=bundle_root, platform="linux")
    assert inspection.found is False
    assert sealed.exists()



def test_downgrade_and_schema_guard_warns_when_source_or_db_is_newer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    first_commit = _init_source_repo(source_root, version="0.24.0")

    # Advance source checkout ahead of bundle commit.
    (source_root / "ahead.txt").write_text("ahead\n", encoding="utf-8")
    _git(source_root, "add", "ahead.txt")
    _git(source_root, "commit", "-m", "ahead of release")
    git_state = inspect_git_state(source_root, nastech_home=nastech_home)

    risk_commit = assess_downgrade_risk(
        source_root,
        nastech_home,
        source_git=git_state,
        bundle_version="0.24.0",
        bundle_commit=first_commit,
    )
    assert risk_commit.newer_than_bundle is True
    assert "source_commit_ahead" in risk_commit.reasons
    assert risk_commit.warning is not None

    # Seed state.db with a schema version strictly higher than bundle's SCHEMA_VERSION.
    db_path = nastech_home / "state.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("CREATE TABLE schema_version (version INTEGER)")
        conn.execute("INSERT INTO schema_version (version) VALUES (999)")
        conn.commit()
    finally:
        conn.close()

    risk_schema = assess_downgrade_risk(
        source_root,
        nastech_home,
        source_git=git_state,
        bundle_version="0.25.0",
    )
    assert risk_schema.schema_newer is True
    assert "state_db_schema_newer" in risk_schema.reasons
    assert "schema v999" in (risk_schema.warning or "")



def test_macos_gui_leftover_removes_source_app_but_never_bundled_or_running_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    user_apps = fake_home / "Applications"
    user_apps.mkdir()

    source_app = user_apps / "Nastech.app"
    (source_app / "Contents" / "Resources").mkdir(parents=True)
    (source_app / "Contents" / "Resources" / "install-stamp.json").write_text(
        json.dumps({"payload": "bootstrap", "updateMechanism": "self"}),
        encoding="utf-8",
    )

    result = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        running_app_path=bundle_root.parents[3],
        delete_checkout=False,
        platform="darwin",
    )
    assert result.ok is True
    assert not source_app.exists()
    assert bundle_root.exists()

    # If ~/Applications/Nastech.app is actually a bundled app, it MUST NOT be removed.
    bundled_copy = user_apps / "Nastech.app"
    (bundled_copy / "Contents" / "Resources" / "agent-payload").mkdir(parents=True)
    res2 = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=False,
        platform="darwin",
    )
    assert res2.ok is True
    assert bundled_copy.exists()



def test_windows_dangling_source_shims_detected_and_cleaned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    missing_checkout = nastech_home / "nastech-agent"
    bin_dir = nastech_home / "bin"
    bin_dir.mkdir()
    cmd_shim = bin_dir / "nastech.cmd"
    cmd_shim.write_text(
        f'@echo off\r\n"C:\\python.exe" -I -c "sys.path.insert(0, \'{missing_checkout}\')" %*\r\n',
        encoding="utf-8",
    )

    inspection = inspect_source_install(nastech_home, running_bundle_root=bundle_root, platform="win32")
    assert inspection.found is False
    assert str(cmd_shim) in inspection.dangling_shims

    cleaned = migrate_from_source(nastech_home=nastech_home, running_bundle_root=bundle_root, platform="win32")
    assert cleaned.ok is True
    assert cleaned.status == "cleaned_dangling_shims"
    assert not cmd_shim.exists()



def test_cli_migrate_from_source_bypasses_bundled_steward_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    (nastech_home / "config.yaml").write_text("model: test\n", encoding="utf-8")
    (nastech_home / ".env").write_text("OPENROUTER_API_KEY=secret\n", encoding="utf-8")
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "nastech_cli.bundle_migration",
            "inspect",
            "--json",
            "--bundle-version",
            "0.25.0",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
        env={
            "PATH": str(Path(sys.executable).parent) + ":/usr/bin:/bin",
            "HOME": str(nastech_home.parent),
            "NASTECH_HOME": str(nastech_home),
            "NASTECH_DISABLE_LAZY_INSTALLS": "1",
        },
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["found"] is True
    assert data["can_delete_checkout"] is True
    assert Path(data["source_root"]).resolve() == source_root.resolve()

    # Now exercise `nastech uninstall --migrate-from-source <path> --yes --json` via nastech_cli.main
    # even while the active runtime is a sealed bundled install (where plain `uninstall` refuses).
    from nastech_cli import uninstall as uninstall_mod

    bundle_root = _fake_bundle_root(tmp_path)
    monkeypatch.setattr(uninstall_mod, "project_root_str", lambda: str(bundle_root))
    assert uninstall_mod.code_removal_refusal() is not None

    from nastech_cli.main import main as nastech_main

    import io
    from contextlib import redirect_stdout

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nastech",
            "uninstall",
            "--migrate-from-source",
            str(source_root),
            "--no-reregister-service",
            "--yes",
            "--json",
        ],
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        nastech_main()
    mig = json.loads(buf.getvalue())
    assert mig["ok"] is True
    assert mig["status"] == "migrated"
    assert mig["deleted_checkout"] is True
    assert not source_root.exists()
    assert (nastech_home / "config.yaml").exists()
    assert (nastech_home / ".env").exists()



def test_dry_run_preview_does_not_delete_checkout_even_with_yes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io
    from contextlib import redirect_stdout
    from nastech_cli.main import main as nastech_main

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "nastech",
            "uninstall",
            "--migrate-from-source",
            str(source_root),
            "--yes",
            "--dry-run",
            "--json",
        ],
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        nastech_main()
    preview = json.loads(buf.getvalue())
    assert preview["dry_run"] is True
    assert preview["found"] is True
    assert preview["would_delete_checkout"] is True
    assert source_root.exists(), "--dry-run must never delete the checkout"



def test_cli_migrate_without_yes_requires_confirmation_and_refuses_non_tty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import argparse
    import io
    from contextlib import redirect_stdout
    from nastech_cli.bundle_migration import cleanup_source_install_cli

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    args = argparse.Namespace(
        command="migrate",
        source_root=str(source_root),
        migrate_from_source=None,
        inspect_source_migration=False,
        running_app_path=None,
        bundle_version="0.25.0",
        bundle_commit=None,
        bundle_commit_date=None,
        keep_checkout=False,
        force_stop=False,
        no_reregister_service=True,
        yes=False,
        dry_run=False,
        json=True,
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cleanup_source_install_cli(args)
    assert rc == 1
    assert source_root.exists(), "non-interactive CLI without --yes must not delete checkout"
    payload = json.loads(buf.getvalue())
    assert payload["ok"] is False
    assert payload["status"] == "refused"

    # Interactive TTY declining confirmation must also leave the checkout intact.
    args.json = False
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _prompt="": "no")
    rc_declined = cleanup_source_install_cli(args)
    assert rc_declined == 1
    assert source_root.exists()



def test_invalid_explicit_source_root_never_falls_back_to_default_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    default_checkout = nastech_home / "nastech-agent"
    _init_source_repo(default_checkout)
    typo_path = tmp_path / "does-not-exist-nastech"

    insp = inspect_source_install(
        nastech_home,
        explicit_source_root=typo_path,
        running_bundle_root=bundle_root,
        platform="linux",
    )
    assert insp.found is False
    assert insp.source_root is None

    res = migrate_from_source(
        source_root=typo_path,
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=True,
        platform="linux",
    )
    assert res.ok is False
    assert res.status == "refused"
    assert default_checkout.exists(), "default checkout must never be deleted when explicit path is invalid"



def test_gitignored_local_files_block_deletion_while_disposable_caches_allow_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)
    (source_root / ".gitignore").write_text("__pycache__/\n.env\nlocal-notes/\n", encoding="utf-8")
    _git(source_root, "add", ".gitignore")
    _git(source_root, "commit", "-m", "add gitignore")
    sha = _git(source_root, "rev-parse", "HEAD")
    _git(source_root, "update-ref", "refs/remotes/origin/main", sha)

    # Disposable __pycache__ alone still counts as clean & safe to delete.
    pycache = source_root / "nastech_cli" / "__pycache__"
    pycache.mkdir(parents=True)
    (pycache / "mod.cpython-314.pyc").write_bytes(b"pyc")
    clean_state = inspect_git_state(source_root, nastech_home=nastech_home)
    assert clean_state.safe_to_delete is True

    # Adding a gitignored local file (.env) MUST block automatic deletion.
    (source_root / ".env").write_text("SECRET=keep-me\n", encoding="utf-8")
    dirty_ignored = inspect_git_state(source_root, nastech_home=nastech_home)
    assert dirty_ignored.safe_to_delete is False
    assert "ignored_local_files" in dirty_ignored.keep_reasons



def test_windows_base64_cmd_launcher_is_detected_and_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import base64

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    bin_dir = nastech_home / "bin"
    bin_dir.mkdir()
    script_body = f"import sys\nsys.path.insert(0, {str(source_root)!r})\nfrom nastech_cli.main import main\nmain()\n"
    b64 = base64.b64encode(script_body.encode("utf-8")).decode("ascii")
    decode_expr = f"base64.b64decode('{b64}')"
    inline_code = f"import base64;exec({decode_expr})"
    cmd_shim = bin_dir / "nastech.cmd"
    cmd_shim.write_text(
        f'@echo off\r\n"C:\\nastech\\tools\\python.exe" -I -c "{inline_code}" %*\r\n',
        encoding="utf-8",
    )

    insp = inspect_source_install(nastech_home, running_bundle_root=bundle_root, platform="win32")
    assert str(cmd_shim) in insp.cli_shims

    res = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=False,
        platform="win32",
    )
    assert res.ok is True
    assert str(cmd_shim) in res.removed_shims
    assert not cmd_shim.exists()



def test_shell_path_cleanup_preserves_sibling_dirs_and_unrelated_nastech_agent_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    bashrc = fake_home / ".bashrc"
    bashrc.write_text(
        "\n".join(
            [
                f'export PATH="$HOME/.local/bin:{source_root}/venv/bin:/opt/custom/bin:$PATH"',
                f'export PATH="{source_root}/venv/bin:$PATH"',
                'export PATH="/opt/my-nastech-agent-tools/bin:$PATH"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    res = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=False,
        platform="linux",
    )
    assert res.ok is True
    after = bashrc.read_text(encoding="utf-8")
    assert "$HOME/.local/bin:/opt/custom/bin:$PATH" in after
    assert "/opt/my-nastech-agent-tools/bin:$PATH" in after
    assert str(source_root) not in after



def test_symlinked_managed_checkout_cannot_be_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    bundle_root = _fake_bundle_root(tmp_path)
    external_clone = tmp_path / "external-dev-clone"
    _init_source_repo(external_clone)
    (nastech_home / "nastech-agent").symlink_to(external_clone)

    insp = inspect_source_install(nastech_home, running_bundle_root=bundle_root, platform="linux")
    assert insp.found is True
    assert insp.can_delete_checkout is False
    assert insp.git is not None
    assert "symlinked_checkout" in insp.git.keep_reasons

    refused = migrate_from_source(
        nastech_home=nastech_home,
        running_bundle_root=bundle_root,
        delete_checkout=True,
        platform="linux",
    )
    assert refused.ok is False
    assert refused.status == "refused"
    assert external_clone.exists()



def test_main_checkout_with_attached_worktree_cannot_be_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)
    wt_dir = tmp_path / "linked-wt"
    _git(source_root, "worktree", "add", "-b", "wt-branch", str(wt_dir), "HEAD")
    # Update origin ref for wt-branch so unpushed-commits is NOT what triggers refusal.
    sha = _git(source_root, "rev-parse", "HEAD")
    _git(source_root, "update-ref", "refs/remotes/origin/wt-branch", sha)

    state = inspect_git_state(source_root, nastech_home=nastech_home)
    assert state.safe_to_delete is False
    assert "has_linked_worktrees" in state.keep_reasons



def test_unpushed_local_tag_only_commit_blocks_deletion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    base_sha = _init_source_repo(source_root)
    # Create a commit retained ONLY by a local tag, then reset main back to origin/main.
    (source_root / "tagged.txt").write_text("important tagged work\n", encoding="utf-8")
    _git(source_root, "add", "tagged.txt")
    _git(source_root, "commit", "-m", "tagged commit")
    _git(source_root, "tag", "v-local-backup")
    _git(source_root, "reset", "--hard", base_sha)

    state = inspect_git_state(source_root, nastech_home=nastech_home)
    assert state.safe_to_delete is False
    assert state.has_unpushed_commits is True
    assert "unpushed_commits" in state.keep_reasons



def test_migration_only_uninstall_flags_rejected_without_migrate_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from nastech_cli.main import main as nastech_main

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    monkeypatch.setattr(sys, "argv", ["nastech", "uninstall", "--keep-checkout", "--yes"])
    with pytest.raises(SystemExit) as exc:
        nastech_main()
    assert exc.value.code == 2
    assert "--keep-checkout" in capsys.readouterr().err
    assert source_root.exists()



def test_macos_unidentified_nastech_app_is_never_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import nastech_cli.bundle_migration.launchers as launchers_mod

    fake_home, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    fake_sys_apps = tmp_path / "sys-applications"
    fake_sys_apps.mkdir(exist_ok=True)
    user_apps = fake_home / "Applications"
    user_apps.mkdir()
    unrelated_app = user_apps / "Nastech.app"
    (unrelated_app / "Contents" / "MacOS").mkdir(parents=True)
    (unrelated_app / "Contents" / "MacOS" / "Nastech").write_text("#!/bin/sh\n", encoding="utf-8")

    leftovers = launchers_mod.find_source_gui_leftovers(
        source_root,
        nastech_home,
        platform="darwin",
        mac_applications_dirs=(fake_sys_apps, user_apps),
    )
    assert unrelated_app not in leftovers
    assert launchers_mod._is_source_owned_mac_app(unrelated_app) is False



def test_windows_switch_only_preserves_retained_runtime_path_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from nastech_cli.bundle_migration.cleanup import _clean_windows_source_env, _windows_removed_path_dirs
    from nastech_cli import uninstall as uninstall_mod

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    (nastech_home / "bin").mkdir()
    (nastech_home / "bin" / "uv.exe").write_text("retained tool", encoding="utf-8")
    (nastech_home / "git" / "cmd").mkdir(parents=True)

    # Switch-only (checkout & runtimes kept, bin still contains uv.exe): removed_dirs must be empty!
    dirs_switch_only = _windows_removed_path_dirs(
        nastech_home,
        target_root=source_root,
        deleted_checkout=False,
        removed_shims=[str(nastech_home / "bin" / "nastech.cmd")],
        removed_runtimes=[],
    )
    assert dirs_switch_only == []

    # When git IS deleted, only <home>\git\cmd is stripped; <home>\git-extra and <home>\node stay!
    stored_path = (
        f"{nastech_home}\\git\\cmd;{nastech_home}\\git-extra;{nastech_home}\\node;{nastech_home}\\bin"
    )
    written: list[str] = []

    class FakeWinreg:
        @staticmethod
        def QueryValueEx(_key, _name):
            return (stored_path, 2)

        @staticmethod
        def SetValueEx(_key, _name, _res, _typ, value):
            written.append(value)

    def fake_edit(fn, **_kw):
        rem: list[str] = []
        fn(FakeWinreg, object(), rem)
        return rem

    monkeypatch.setattr(uninstall_mod, "_edit_user_environment", fake_edit)
    removed = _clean_windows_source_env(
        nastech_home,
        removed_dirs=[nastech_home / "git"],
        removed_portable_git=False,
    )
    assert removed == [f"{nastech_home}\\git\\cmd"]
    assert written == [f"{nastech_home}\\git-extra;{nastech_home}\\node;{nastech_home}\\bin"]



def test_junction_at_managed_path_blocks_checkout_deletion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import nastech_cli.bundle_migration.git_safety as git_safety_mod

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    # Simulate a Windows directory junction (not a POSIX symlink, is_junction() == True).
    monkeypatch.setattr(git_safety_mod, "_is_link_or_junction", lambda p: p == source_root)
    state = inspect_git_state(source_root, nastech_home=nastech_home)
    assert state.safe_to_delete is False
    assert "symlinked_checkout" in state.keep_reasons



def test_empty_migrate_from_source_and_zero_commit_date_are_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from nastech_cli.main import main as nastech_main

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    # Empty string to --migrate-from-source must NEVER fall through to ordinary uninstall.
    monkeypatch.setattr(sys, "argv", ["nastech", "uninstall", "--migrate-from-source", "", "--yes"])
    with pytest.raises(SystemExit) as exc1:
        nastech_main()
    assert exc1.value.code == 2
    assert "--migrate-from-source" in capsys.readouterr().err
    assert source_root.exists()

    # Explicitly supplied --bundle-commit-date 0 without --migrate-from-source must be rejected too.
    monkeypatch.setattr(sys, "argv", ["nastech", "uninstall", "--bundle-commit-date", "0", "--yes"])
    with pytest.raises(SystemExit) as exc2:
        nastech_main()
    assert exc2.value.code == 2
    assert "--bundle-commit-date" in capsys.readouterr().err
    assert source_root.exists()



def test_module_cli_rejects_empty_source_root_without_deleting_default_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io
    from contextlib import redirect_stdout
    from nastech_cli.bundle_migration.__main__ import main as module_main

    _, nastech_home = _seed_nastech_home(tmp_path, monkeypatch)
    source_root = nastech_home / "nastech-agent"
    _init_source_repo(source_root)

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = module_main(["migrate", "--source-root", "", "--yes", "--json"])
    assert rc == 2
    payload = json.loads(buf.getvalue())
    assert payload["ok"] is False
    assert payload["status"] == "refused"
    assert source_root.exists(), "empty --source-root must NEVER fall back to deleting default checkout"

