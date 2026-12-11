"""FileSyncManager keeps the owning profile's NASTECH_HOME across thread hops.

Remote backends tear down from the inactive-env reaper thread, which carries no profile scope.
Without the binding, get_files_fn (``iter_sync_files`` resolves ``get_nastech_home()`` lazily),
the config read and the lock path all fall back to the launch profile, so a secondary profile's
sync-back lands in the default profile's skills tree.
"""

import io
import tarfile
import threading
from pathlib import Path
from unittest.mock import MagicMock

from nastech_constants import get_nastech_home, reset_nastech_home_override, set_nastech_home_override
from terminal_backends.file_sync import FileSyncManager, SyncEntry

REMOTE = "/root/.nastech"


def _lazy_skill_files():
    """Like iter_skills_files: the host side is resolved from get_nastech_home() at call time."""
    skills = get_nastech_home() / "skills"
    return [SyncEntry(str(p), f"{REMOTE}/skills/{rel}", rel)
            for p in sorted(skills.rglob("*.md")) for rel in (p.relative_to(skills).as_posix(),)]


def _download_of(files: dict[str, bytes]):
    def download(dest: Path):
        with tarfile.open(dest, "w") as tar:
            for arcname, content in files.items():
                info = tarfile.TarInfo(name=arcname)
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))
    return download


def _owner_home(tmp_path: Path) -> Path:
    home = tmp_path / "profiles" / "reviewer"
    (home / "skills" / "review").mkdir(parents=True)
    (home / "skills" / "review" / "SKILL.md").write_text("pushed", encoding="utf-8")
    return home


def _in_fresh_thread(fn):
    """Run *fn* on a new thread, as the reaper does: no ContextVar is inherited."""
    errors = []

    def run():
        try:
            fn()
        except BaseException as exc:  # surfaced to the test below, SystemExit included
            errors.append(exc)

    t = threading.Thread(target=run)
    t.start()
    t.join(timeout=30)
    assert not t.is_alive(), "the call did not finish"
    assert not errors, errors


def test_sync_back_from_unscoped_thread_writes_into_owning_profile(tmp_path):
    owner = _owner_home(tmp_path)
    default_home = get_nastech_home()
    assert default_home != owner

    token = set_nastech_home_override(owner)
    try:
        mgr = FileSyncManager(
            get_files_fn=_lazy_skill_files, upload_fn=MagicMock(), delete_fn=MagicMock(),
            bulk_download_fn=_download_of({
                "root/.nastech/skills/review/SKILL.md": b"pushed",
                "root/.nastech/skills/review/references/new.md": b"learned on the remote",
            }))
        mgr.sync(force=True)
    finally:
        reset_nastech_home_override(token)

    _in_fresh_thread(mgr.sync_back)

    assert (owner / "skills" / "review" / "references" / "new.md").read_bytes() == b"learned on the remote"
    assert not (default_home / "skills" / "review").exists()
    assert (owner / ".sync.lock").exists()


def test_sync_from_unscoped_thread_reads_owning_profile_files(tmp_path):
    owner = _owner_home(tmp_path)
    upload = MagicMock()

    token = set_nastech_home_override(owner)
    try:
        mgr = FileSyncManager(get_files_fn=_lazy_skill_files, upload_fn=upload, delete_fn=MagicMock())
    finally:
        reset_nastech_home_override(token)

    _in_fresh_thread(lambda: mgr.sync(force=True))

    # Uploads go through a staged snapshot, so only the remote side names the source file.
    assert [c.args[1] for c in upload.call_args_list] == [f"{REMOTE}/skills/review/SKILL.md"]


def test_binding_does_not_leak_into_the_calling_thread(tmp_path):
    owner = _owner_home(tmp_path)
    before = get_nastech_home()

    token = set_nastech_home_override(owner)
    try:
        mgr = FileSyncManager(get_files_fn=_lazy_skill_files, upload_fn=MagicMock(), delete_fn=MagicMock())
    finally:
        reset_nastech_home_override(token)

    mgr.sync(force=True)

    assert get_nastech_home() == before
