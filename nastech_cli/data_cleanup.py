"""Data-only deletion separates user state from the runtime that must survive."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import stat

from pm.filesystem import is_junction


@dataclass(frozen=True)
class DataRemovalPlan:
    home: Path
    remove: tuple[Path, ...]
    keep: tuple[Path, ...]


# State Nastech writes on purpose. Launching any ``nastech`` command seeds SOUL.md and the
# skeleton dirs into whatever NASTECH_HOME names, and ``.env`` is common in project dirs,
# so neither proves a directory is a Nastech home. The marker names are common too (a project
# keeps its own ``config.yaml``), so a marker must also carry Nastech's content.
# Left by ``remove_data`` in the (already vetted) home it emptied: the markers are gone then,
# and the follow-up code uninstall must still recognise the directory Nastech itself cleaned.
_DATA_REMOVED_RECORD = ".nastech-data-removed"
_STATE_DB_TABLES = frozenset({"schema_version", "sessions", "messages"})


def _is_nastech_config(path: Path) -> bool:
    """A config.yaml Nastech wrote (it always stamps ``_config_version``) or one holding only
    keys Nastech reads: a project's own config.yaml carries keys of its own. Read as the local
    file even under the remote config backend: ownership is about the directory on disk."""
    import nastech_yaml as yaml

    from nastech_cli.config_backend import local_file_layer
    from nastech_cli.config_defaults import DEFAULT_CONFIG

    backend, home = local_file_layer(path)
    try:
        doc = backend.read_user_doc(home)
    except (OSError, ValueError, yaml.YAMLError):
        return False  # an unreadable file proves nothing
    doc = {} if doc is None else doc  # an empty file is Nastech's first-run state
    return isinstance(doc, dict) and ("_config_version" in doc or set(doc) <= set(DEFAULT_CONFIG))


def _is_nastech_auth_store(path: Path) -> bool:
    import json

    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and isinstance(doc.get("providers"), dict)


def _is_nastech_state_db(path: Path) -> bool:
    """A SQLite file holding the tables Nastech's session store has created since its first
    version; any app may keep its own SQLite file under this name."""
    import sqlite3
    from contextlib import closing

    try:
        with closing(sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    except sqlite3.Error:
        return False
    return _STATE_DB_TABLES <= tables


_MARKER_CHECKS = {
    "config.yaml": _is_nastech_config,
    "auth.json": _is_nastech_auth_store,
    "state.db": _is_nastech_state_db,
    # The installer's checkout lives in the home it created (``plan_data_removal`` keeps it).
    "nastech-agent/nastech_cli/__init__.py": lambda path: True,
    _DATA_REMOVED_RECORD: lambda path: True,
}


def _nastech_marker(home: Path) -> str | None:
    """The first marker file in ``home`` that carries Nastech's own content, else None."""
    for name, carries_nastech_content in _MARKER_CHECKS.items():
        path = home / name
        if path.is_file() and carries_nastech_content(path):
            return name
    return None


def _refuse_foreign_location(home: Path, project: Path) -> Path:
    """Return the canonical home, or refuse one whose removal would reach a filesystem root, the
    user's home or any ancestor of it, or the install directory. A link anywhere in the path is
    followed: the checks run on the directory that would be emptied."""
    resolved_home = home.resolve()
    if resolved_home == Path(resolved_home.anchor) or Path.home().resolve().is_relative_to(resolved_home):
        raise ValueError(f"refusing to remove {resolved_home}: it is a filesystem root or contains your home folder")
    if resolved_home.is_relative_to(project.resolve()):
        raise ValueError(f"refusing to remove {resolved_home}: it is inside the installation directory")
    return resolved_home


def guard_data_removal_home(home: Path, project: Path) -> Path:
    """Return the canonical home, or refuse a home whose removal reaches data Nastech does not own.

    Every uninstall entry point runs this before its first step: on top of
    :func:`_refuse_foreign_location` it refuses a path that is not a directory, and a
    directory holding no marker file with Nastech's own content. :func:`plan_data_removal`
    applies only the location rule, so a caller that already vetted the home can plan any
    directory under it.
    """
    resolved_home = _refuse_foreign_location(home, project)
    if resolved_home.exists() and not resolved_home.is_dir():
        raise ValueError(f"refusing to remove {resolved_home}: it is a file, not a Nastech home directory")
    if resolved_home.is_dir() and _nastech_marker(resolved_home) is None:
        raise ValueError(
            f"refusing to remove {resolved_home}: it has no Nastech config.yaml, state.db or auth.json, "
            "so it is not a Nastech home"
        )
    return resolved_home


def guard_whole_home_removal(home: Path, project: Path) -> Path:
    """:func:`guard_data_removal_home` for a wipe of the whole tree, which also refuses a home
    that is itself a link or junction: its target is a directory the user placed elsewhere,
    and ``rmtree`` refuses links, so the wipe would fail only after the code was gone.
    """
    entry = Path(os.path.abspath(home))
    if entry.is_symlink() or is_junction(entry):
        raise ValueError(
            f"refusing to remove {entry}: it is a link to {entry.resolve()}. "
            "Set NASTECH_HOME to the real directory to remove it."
        )
    return guard_data_removal_home(home, project)


def plan_data_removal(home: Path, project: Path, userdata: Path | None = None) -> DataRemovalPlan:
    from nastech_constants import get_default_nastech_root
    from nastech_cli.home_data_layout import PROVIDER_PLUGIN_SNAPSHOT_PARTS
    from pm.environments import base_venv, installs_root, store_root
    from nastech_cli.steward import is_bundled_payload
    from agent.checkpoints.pruning import store_lock_path

    home = _refuse_foreign_location(home, project)
    machine = get_default_nastech_root(home=home).resolve()
    protected = {
        project.resolve(), base_venv(project).resolve(), store_root(project).resolve(),
        installs_root().resolve(), machine / "tools", machine / "bin", machine / "cache",
        machine / "spawn-ledger.json", machine / "spawn-ledger.json.lock", home / "gateway.lock", home / ".backup.lock",
        machine.joinpath(*PROVIDER_PLUGIN_SNAPSHOT_PARTS),  # live processes import from these; reclaimed on start
        home / "runtime" / "active_sessions.lock", home / "cron" / ".tick.lock",
        store_lock_path(home / "checkpoints"), home / _DATA_REMOVED_RECORD,
    }
    if home == machine:
        protected.add(machine / "profiles")
    if is_bundled_payload(project):
        from nastech_cli.bundled_app import NotBundledApp, resolve_bundle_layout

        try:
            protected.add(resolve_bundle_layout(project).app_root)
        except NotBundledApp as exc:
            raise ValueError(str(exc)) from exc
    # The canonical source installation may coexist with the invoking package.
    canonical = home / "nastech-agent"
    if (canonical / "nastech_cli" / "__init__.py").is_file():
        protected.add(canonical)
    remove: list[Path] = []
    keep: set[Path] = set()

    def visit(path: Path) -> None:
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            return
        resolved = path.resolve()
        if any(path == root or resolved == root or path.is_relative_to(root) for root in protected):
            keep.add(path)
        elif path.is_symlink() or is_junction(path):
            remove.append(path)  # Remove the directory entry, never its target.
        elif any(root.is_relative_to(path) for root in protected):
            if stat.S_ISDIR(mode):
                for child in sorted(path.iterdir()):
                    visit(child)
            else:
                keep.add(path)
        else:
            remove.append(path)

    if home.is_dir():
        for child in sorted(home.iterdir()):
            visit(child)
    if home != machine:
        userdata = None  # Desktop preferences belong to the app, not a named profile.
    if userdata is not None and not userdata.resolve().is_relative_to(home):
        if userdata.resolve() == Path.home().resolve() or home.is_relative_to(userdata.resolve()):
            raise ValueError(f"desktop data directory must not contain the Nastech or user home: {userdata}")
        visit(userdata.parent.resolve() / userdata.name)
    return DataRemovalPlan(home, tuple(remove), tuple(sorted(keep)))


def remove_data(plan: DataRemovalPlan) -> tuple[list[Path], list[tuple[Path, str]]]:
    import shutil

    removed: list[Path] = []
    failed: list[tuple[Path, str]] = []
    for path in plan.remove:
        try:
            if path.parent.resolve() != path.parent:
                raise OSError("parent directory changed after confirmation; refusing to follow a link")
            mode = path.lstat().st_mode
            if path.is_symlink() or not stat.S_ISDIR(mode):
                path.unlink()
            elif is_junction(path):
                path.rmdir()
            else:
                shutil.rmtree(path)
            removed.append(path)
        except FileNotFoundError:
            continue
        except OSError as exc:
            failed.append((path, str(exc)))
    record = plan.home / _DATA_REMOVED_RECORD
    try:
        if record.is_symlink():
            record.unlink()  # never write through a link into a file elsewhere
        record.write_text("Nastech removed this home's user data; installed code may remain.\n", encoding="utf-8")
    except OSError as exc:
        failed.append((record, f"could not record that this is a Nastech home: {exc}"))
    return removed, failed
