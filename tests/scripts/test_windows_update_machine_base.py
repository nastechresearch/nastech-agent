"""The W4 journey's base release must reach serve.git even when it is not a fork object.

Dispatch run 48581535064 failed every old-gateway cell at staging:
``rev-parse d04056d609bb...^{commit}`` — the pre-runtime base is an upstream
commit, and this fork's squash-based history never contains it. The harness
must fetch the named base into serve.git from upstream when the checkout
does not have it.
"""
import subprocess
from pathlib import Path

import pytest

from tests.e2e.core.windows_update._machine import ensure_base_in_serve


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.email=e2e@nastech.invalid",
         "-c", "user.name=Nastech E2E", *args],
        capture_output=True, text=True, check=True)
    return res.stdout.strip()


def _commit(repo: Path, name: str, content: bytes) -> str:
    (repo / name).write_bytes(content)
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", f"add {name}")
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path):
    upstream_work = tmp_path / "upstream-work"
    upstream_work.mkdir()
    _git(upstream_work, "init", "-q", "-b", "main")
    base = _commit(upstream_work, "base.txt", b"pre-runtime base\n")
    _commit(upstream_work, "head.txt", b"later upstream\n")
    upstream_bare = tmp_path / "upstream.git"
    subprocess.run(["git", "clone", "--bare", "--quiet", str(upstream_work), str(upstream_bare)],
                   check=True, capture_output=True)
    for key in ("uploadpack.allowAnySHA1InWant", "uploadpack.allowReachableSHA1InWant"):
        _git(upstream_bare, "config", key, "true")

    fork = tmp_path / "fork"
    fork.mkdir()
    _git(fork, "init", "-q", "-b", "main")
    fork_head = _commit(fork, "fork.txt", b"unrelated fork history\n")
    serve = tmp_path / "serve.git"
    subprocess.run(["git", "clone", "--bare", "--quiet", str(fork), str(serve)],
                   check=True, capture_output=True)
    return {"upstream_bare": upstream_bare, "serve": serve, "base": base, "fork_head": fork_head}


def test_missing_base_is_fetched_from_upstream(repos):
    head = ensure_base_in_serve(repos["serve"], repos["base"], upstream=str(repos["upstream_bare"]))

    assert head == repos["base"]
    assert _git(repos["serve"], "cat-file", "-t", repos["base"]) == "commit"
    # The depth-1 snapshot carries the base tree the journey installs from.
    assert "base.txt" in _git(repos["serve"], "ls-tree", "--name-only", repos["base"]).splitlines()


def test_present_base_needs_no_fetch(repos):
    head = ensure_base_in_serve(repos["serve"], repos["fork_head"], upstream="/nonexistent/upstream.git")

    assert head == repos["fork_head"]
