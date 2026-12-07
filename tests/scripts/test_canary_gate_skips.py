"""Canary skip lanes are admitted by one gate shared with the workflow."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import nastech_yaml
import pytest

from scripts.releases import channel_releases, commit_build
from scripts.releases.stable import require_canary_success, require_canary_success_env

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = (
    "validate", "build-win32-x64", "build-win32-arm64", "build-darwin-arm64",
    "build-linux-x64", "build-linux-arm64", "builds-table",
    "smoke-darwin-arm64", "smoke-win32-arm64", "smoke-win32-x64",
    "publish-win32-updater", "publish-darwin-updater",
)
SMOKES = tuple(name for name in REQUIRED if name.startswith("smoke-"))
UPDATERS = tuple(name for name in REQUIRED if name.endswith("-updater"))


def _needs(**results):
    needs = {name: {"result": "success"} for name in REQUIRED}
    needs.update({name: {"result": result} for name, result in results.items()})
    return needs


def _skipped(names):
    return {name: "skipped" for name in names}


def test_without_skip_flags_every_job_must_succeed():
    for name in (*SMOKES, *UPDATERS):
        with pytest.raises(ValueError, match=name):
            require_canary_success(_needs(**_skipped((name,))), list(REQUIRED))


def test_skip_tests_admits_only_smoke_skips():
    skipped = _skipped(SMOKES)
    require_canary_success(_needs(**skipped), list(REQUIRED), skip_tests=True)
    with pytest.raises(ValueError, match="smoke-win32-x64=failure"):
        require_canary_success(_needs(**{**skipped, "smoke-win32-x64": "failure"}),
                               list(REQUIRED), skip_tests=True)
    with pytest.raises(ValueError, match="publish-win32-updater=skipped"):
        require_canary_success(_needs(**{**skipped, "publish-win32-updater": "skipped"}),
                               list(REQUIRED), skip_tests=True)
    with pytest.raises(ValueError, match="smoke-win32-x64=cancelled"):
        require_canary_success(_needs(**{**skipped, "smoke-win32-x64": "cancelled"}),
                               list(REQUIRED), skip_tests=True)


def test_skip_signed_admits_only_updater_skips():
    skipped = _skipped(UPDATERS)
    require_canary_success(_needs(**skipped), list(REQUIRED), skip_signed=True)
    with pytest.raises(ValueError, match="publish-darwin-updater=failure"):
        require_canary_success(_needs(**{**skipped, "publish-darwin-updater": "failure"}),
                               list(REQUIRED), skip_signed=True)
    with pytest.raises(ValueError, match="smoke-darwin-arm64=skipped"):
        require_canary_success(_needs(**{**skipped, "smoke-darwin-arm64": "skipped"}),
                               list(REQUIRED), skip_signed=True)


def test_both_flags_accept_success_or_skipped_but_never_a_failure():
    skipped = _skipped((*SMOKES, *UPDATERS))
    require_canary_success(_needs(**skipped), list(REQUIRED), skip_tests=True, skip_signed=True)
    require_canary_success(_needs(), list(REQUIRED), skip_tests=True, skip_signed=True)
    with pytest.raises(ValueError, match="builds-table=failure"):
        require_canary_success(_needs(**{**skipped, "builds-table": "failure"}),
                               list(REQUIRED), skip_tests=True, skip_signed=True)
    with pytest.raises(ValueError, match="missing"):
        require_canary_success({}, list(REQUIRED), skip_tests=True, skip_signed=True)


def test_env_gate_reads_dispatch_skip_flags():
    needs = _needs(**_skipped((*SMOKES, *UPDATERS)))
    require_canary_success_env(needs, {"SKIP_TESTS": "true", "SKIP_SIGNED": "true"},
                               list(REQUIRED))
    with pytest.raises(ValueError, match="smoke-win32-x64=skipped"):
        require_canary_success_env(needs, {"SKIP_TESTS": "false"}, list(REQUIRED))


def test_commit_receipt_gate_honours_the_same_skip_flags(monkeypatch):
    monkeypatch.setenv("RELEASE_NEEDS",
                       json.dumps(_needs(**_skipped((*SMOKES, *UPDATERS)))))
    monkeypatch.setenv("BUNDLE_ENV_JSON", "{}")
    monkeypatch.setenv("SKIP_TESTS", "true")
    monkeypatch.setenv("SKIP_SIGNED", "true")
    monkeypatch.setattr(commit_build, "admit",
                        lambda _env: {"payload-version": "0.0.1", "sha": "a" * 40})
    receipts = []
    monkeypatch.setattr(commit_build, "publish_receipt",
                        lambda kind, env, **kwargs: receipts.append(kind) or {"ok": True})
    monkeypatch.setattr(sys, "argv", ["commit_build", "receipt"])
    commit_build.main()
    assert receipts == ["commit"]
    monkeypatch.setenv("SKIP_TESTS", "false")
    monkeypatch.setenv("SKIP_SIGNED", "false")
    with pytest.raises(ValueError, match="smoke-win32-x64=skipped"):
        commit_build.main()


def test_admit_transaction_passes_dispatch_flags_to_the_shared_gate(monkeypatch):
    env = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REPOSITORY": "NastechResearch/nastech-agent",
        "RELEASE_TAG": "canary.20260913T001000Z-v0.1.2",
        "GITHUB_WORKFLOW_REF": "NastechResearch/nastech-agent/.github/workflows/"
                               "desktop-bundled-release.yml@refs/heads/main",
        "RELEASE_NEEDS": "{}",
        "SKIP_TESTS": "true",
        "SKIP_SIGNED": "true",
    }
    seen = []

    def gate(needs, gate_env, required):
        seen.append((gate_env, required))
        raise RuntimeError("gate reached")

    monkeypatch.setattr(channel_releases.stable, "require_canary_success_env", gate)
    with pytest.raises(RuntimeError, match="gate reached"):
        channel_releases.admit_transaction("canary-release", env, run=lambda _argv: "main")
    assert len(seen) == 1 and seen[0][0] is env
    assert set(seen[0][1]) == set(channel_releases.CANARY_NEEDS)


def test_workflow_passes_skip_flags_to_both_gates():
    jobs = nastech_yaml.safe_load(
        (ROOT / ".github/workflows/desktop-bundled-release.yml").read_text())["jobs"]
    publish = jobs["publish-canary"]
    step = next(s for s in publish["steps"]
                if s.get("name") == "Publish the admitted canary and advance its protected head")
    # The post-build commit receipt step is retired: commit receipts are staged
    # by the stage-commit jobs and read back by publish-commit.
    assert not any("commit_build receipt" in s.get("run", "")
                   for s in jobs["commit-builds-summary"]["steps"])
    gate = next(s for s in jobs["builds-table"]["steps"]
                if s.get("name") == "Preserve release success gate")
    for step_with_gate in (step, gate):
        assert step_with_gate["env"]["SKIP_TESTS"] == "${{ inputs.skip-tests }}"
        assert step_with_gate["env"]["SKIP_SIGNED"] == "${{ inputs.skip-signed }}"
    assert "require_canary_success_env" in gate["run"]
    assert "require_success" not in gate["run"]
