"""Replay the artifact handoffs and publication a desktop release run performs.

The legs that move packages between jobs are replayed against the release store (a fake
`gh`, see `tests/ci/gh_release_store.py`); the legs that publish to the download origins
still run against the fake object store, which is what a run with the bucket configured
does today.
"""
import hashlib
import json
from pathlib import Path

import nastech_yaml
import pytest

from tests.ci import gh_release_store
from tests.ci.desktop_release_roles import (
    CANARY_TAG as TAG, NATIVE_TARGETS, SHA, linux_builds, native_builds, needs_of, phase_result, selection_gates,
    smoke_callers, stage_step, termux_builder, universal_assembler, workflow_jobs,
)
from tests.ci.test_commit_build_staging import ROOT, shell_step
from tests.ci.test_desktop_release_tag_admission import _workflow
from tests.scripts.test_release_r2 import r2_server


def smoke_workflow():
    return nastech_yaml.safe_load((ROOT / '.github/workflows/desktop-bundle-smoke.yml').read_text(encoding='utf-8-sig'))


def smoke_fetch_script():
    """The public artifact fetch every smoke runner shares."""
    scripts = {step['run'] for job in smoke_workflow()['jobs'].values()
               for step in job.get('steps', []) if step.get('id') == 'artifact'}
    (script,) = scripts
    return script
















def transport_env(tmp_path, server, *, commit=False):
    return dict(NASTECH_PAYLOAD_TAG='' if commit else TAG, NASTECH_BUILD_COMMIT=SHA if commit else '',
                RELEASE_TAG='' if commit else TAG, RELEASE_COMMIT=SHA, COMMIT_BUILD=str(commit).lower(),
                PUBLIC_BASE=f'http://127.0.0.1:{server.server_port}/nastech-releases',
                CLOUDFLARE_R2_PUBLIC_URL=f'http://127.0.0.1:{server.server_port}/nastech-releases',
                CLOUDFLARE_R2_ACCOUNT_ID='loopback', CLOUDFLARE_R2_ACCESS_KEY_ID='test-inert',
                CLOUDFLARE_R2_SECRET_ACCESS_KEY='test-inert', CLOUDFLARE_R2_BUCKET='nastech-releases',
                RELEASE_PHASE='', SMOKE_ROOT=str(tmp_path / 'smoke'), GITHUB_OUTPUT=str(tmp_path / 'output'))


def handoff_env(tmp_path, store, *, commit=False):
    """A smoke job's own environment against the release store: run token, no storage credential.

    A staged package is a draft release asset, invisible to the world, so the fetch that
    reads it is authenticated -- with the identity the runner already has. Everything the
    bucket needed is emptied here, which is what makes that the tested property rather
    than an unused credential sitting in the job.
    """
    return dict(store.env(), NASTECH_PAYLOAD_TAG='' if commit else TAG,
                NASTECH_BUILD_COMMIT=SHA if commit else '',
                RELEASE_TAG='' if commit else TAG, RELEASE_COMMIT=SHA, COMMIT_BUILD=str(commit).lower(),
                PUBLIC_BASE='', CLOUDFLARE_R2_PUBLIC_URL='', CLOUDFLARE_R2_ACCOUNT_ID='',
                CLOUDFLARE_R2_ACCESS_KEY_ID='', CLOUDFLARE_R2_SECRET_ACCESS_KEY='',
                CLOUDFLARE_R2_BUCKET='', RELEASE_PHASE='',
                SMOKE_ROOT=str(tmp_path / 'smoke'), GITHUB_OUTPUT=str(tmp_path / 'output'))


@pytest.fixture
def release_store(tmp_path):
    return gh_release_store.ReleaseStore(tmp_path / 'gh')


@pytest.mark.parametrize('commit', [False, True])
@pytest.mark.parametrize('platform,fmt,arch', [
    ('darwin', 'dmg', 'arm64'), ('darwin', 'zip', 'arm64'),
    ('win32', 'msix', 'arm64'), ('win32', 'msix', 'x64'),
    ('win32', 'msixbundle', 'arm64'), ('win32', 'msixbundle', 'x64')])
def test_smoke_fetches_the_receipt_bound_native_format(tmp_path, release_store, commit, platform, fmt, arch):
    env = handoff_env(tmp_path, release_store, commit=commit)
    release = tmp_path / 'apps/desktop/release'
    release.mkdir(parents=True)
    suffix = f'mac-{arch}.{fmt}' if platform == 'darwin' else ('win.msixbundle' if fmt == 'msixbundle' else f'win-{arch}.msix')
    filename = f'NastechBundled-0.28.0-{suffix}'
    payload = b'transport fixture only: not a deployable package'
    (release / filename).write_bytes(payload)
    (release / ('Store-' + filename)).write_bytes(b'not eligible')
    jobs = _workflow()['jobs']
    producer = universal_assembler(jobs) if fmt == 'msixbundle' else native_builds(jobs)[(f'{platform}-{arch}', 'commit')]
    if platform == 'darwin':
        # The producer stages all of its formats together; smoke selects one.
        for ext in ('dmg', 'zip', 'zip.blockmap'):
            (release / f'NastechBundled-0.28.0-mac-{arch}.{ext}').write_bytes(payload)
        (release / f'{arch}-canary-mac.yml').write_bytes(payload)
    staged = shell_step(tmp_path, None, '', '', {**env, 'TARGET': f'{platform}-{arch}'},
                        script=stage_step(jobs[producer])['run'], store=release_store)
    assert staged.returncode == 0, staged.stdout + staged.stderr
    assert all('/canary/' not in key for key in release_store.keys())
    script = smoke_fetch_script()
    fetch_env = {**env, 'PLATFORM': platform, 'ARCH': arch, 'FORMAT': fmt}
    before = len(release_store.calls())
    result = shell_step(tmp_path, None, '', '', fetch_env, script=script, store=release_store)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = Path((tmp_path / 'output').read_text(encoding='utf-8-sig').strip().removeprefix('path='))
    assert selected.name == filename and selected.read_bytes() == payload
    witness = json.loads((tmp_path / 'smoke/out/download.json').read_text(encoding='utf-8-sig'))
    assert witness['commit'] == SHA and witness['artifact']['sha256'] == hashlib.sha256(payload).hexdigest()
    assert not any(file.name.startswith('Store-') for file in selected.parent.iterdir())
    # The fetch consulted the store, and consulted it as a reader: nothing was
    # staged, replaced or deleted by a leg that only came for its package.
    reads = release_store.calls()[before:]
    assert reads, 'the smoke fetch never reached the release store'
    assert all('-X' not in call for call in reads), reads


@pytest.mark.parametrize('arch,appimage_arch', [('x64', 'x86_64'), ('arm64', 'arm64')])
def test_public_smoke_fetches_the_receipt_bound_linux_appimage(tmp_path, release_store, arch, appimage_arch):
    env = handoff_env(tmp_path, release_store, commit=False)
    release = tmp_path / 'apps/desktop/release'
    release.mkdir(parents=True)
    target = f'linux-{arch}'
    filename = f'NastechBundled-0.28.0-linux-{appimage_arch}.AppImage'
    payload = b'AppImage transport fixture only'
    (release / filename).write_bytes(payload)
    (release / ('canary-linux.yml' if arch == 'x64' else 'canary-linux-arm64.yml')).write_bytes(b'version: fixture\n')
    jobs = workflow_jobs('desktop-release-linux.yml')
    (stage,) = [step for step in jobs[linux_builds(jobs)[target]]['steps']
                if 'scripts.releases.handoff stage' in step.get('run', '')]
    staged = shell_step(tmp_path, None, '', '', {**env, 'NASTECH_ARCHIVE_TAG': TAG, 'TARGET': target},
                        script=stage['run'], store=release_store)
    assert staged.returncode == 0, staged.stdout + staged.stderr

    # Public smoke must validate and fetch the exact arch-pinned AppImage without R2 credentials.
    validate_step = next(step['run'] for step in smoke_workflow()['jobs']['smoke']['steps']
                         if step.get('id') == 'validate-target')
    for bad in ('linux/x64/zip', 'linux/arm64/dmg', 'linux/riscv64/appimage'):
        assert shell_step(tmp_path, None, '', '', {'TARGET': bad}, script=validate_step).returncode != 0
    assert shell_step(tmp_path, None, '', '', {'TARGET': f'linux/{arch}/appimage'}, script=validate_step).returncode == 0

    fetch_env = {**env, 'PLATFORM': 'linux', 'ARCH': arch, 'FORMAT': 'appimage'}
    before = len(release_store.calls())
    result = shell_step(tmp_path, None, '', '', fetch_env, script=smoke_fetch_script(), store=release_store)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = Path((tmp_path / 'output').read_text(encoding='utf-8-sig').strip().removeprefix('path='))
    assert selected.name == filename and selected.read_bytes() == payload
    witness = json.loads((tmp_path / 'smoke/out/download.json').read_text(encoding='utf-8-sig'))
    assert witness['commit'] == SHA and witness['artifact']['sha256'] == hashlib.sha256(payload).hexdigest()
    reads = release_store.calls()[before:]
    assert reads, 'the smoke fetch never reached the release store'
    assert all('-X' not in call for call in reads), reads


@pytest.mark.parametrize('fault', ['missing', 'ambiguous', 'wrong-commit', 'corrupt'])
def test_download_faults_never_export_an_accepted_artifact(tmp_path, release_store, fault):
    env = handoff_env(tmp_path, release_store, commit=True)
    filename = 'NastechBundled-0.28.0-win-x64.msix'
    payload = b'inert integrity fixture'
    row = {'path': filename, 'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
    receipt = {'schema': 2, 'commit': 'b' * 40 if fault == 'wrong-commit' else SHA,
               'name': 'win32-x64', 'files': [row]}
    prefix = f'releases/commit/{SHA}/'
    release_store.seed(prefix + filename, b'corrupted' if fault == 'corrupt' else payload)
    if fault == 'missing':
        receipt['files'] = [{**row, 'path': 'Store-' + filename}]
    elif fault == 'ambiguous':
        second = 'NastechBundled-0.29.0-win-x64.msix'
        receipt['files'].append({**row, 'path': second})
        release_store.seed(prefix + second, payload)
    release_store.seed(prefix + 'handoff-win32-x64.json', json.dumps(receipt).encode())
    script = smoke_fetch_script()
    result = shell_step(tmp_path, None, '', '',
                        {**env, 'PLATFORM': 'win32', 'ARCH': 'x64', 'FORMAT': 'msix'},
                        script=script, store=release_store)
    assert result.returncode != 0
    assert not (tmp_path / 'output').exists()
    assert not (tmp_path / 'smoke/out/download.json').exists()


def runs_handoff(step):
    return 'scripts.releases.handoff' in (step.get('run') or '')


def test_one_store_serves_the_whole_desktop_run():
    jobs = _workflow()['jobs']
    # Both halves of the plane that moves packages between jobs resolve the same store,
    # from the workflow rather than per job: a leg that staged to one archive and a leg
    # that fetched from another is a broken release, not a mismatched test.
    assert _workflow()['env']['RELEASE_HANDOFF_STORE'] == 'github'
    assert smoke_workflow()['env']['RELEASE_HANDOFF_STORE'] == 'github'
    # A release-asset read is an authenticated call, and the runner's own token is the
    # only credential it needs, so every leg that touches the handoff carries it.
    for job in [name for name, job in jobs.items() if any(runs_handoff(s) for s in job.get('steps', []))]:
        assert jobs[job].get('env', {}).get('GH_TOKEN'), job
    # The staged bytes are draft assets, so the fetch that reads them names no public
    # origin. (The channel request is a different plane and still arrives by URL.)
    lines = smoke_fetch_script().splitlines()
    start = next(index for index, text in enumerate(lines) if 'scripts.releases.handoff fetch' in text)
    command = lines[start:start + 2]
    assert not any('--public-base' in text for text in command), command


def test_stable_phase_result_requires_smoke_but_preserves_other_phases(tmp_path, r2_server):
    jobs = _workflow()['jobs']
    gates, smokes = selection_gates(jobs), smoke_callers(jobs)
    group_jobs = {target: [gates[target], smokes[target]] for target in NATIVE_TARGETS}
    group_jobs['win32-bundle'] = ['assemble-win32-bundle']
    group_jobs['termux'] = [termux_builder(jobs)]
    verdict = phase_result(jobs)

    publish_jobs = workflow_jobs('desktop-release-publish.yml')
    publish_verdict = phase_result(publish_jobs)
    (store,) = [name for name in needs_of(publish_jobs[publish_verdict])
                if publish_jobs[name].get('continue-on-error') is True]
    (publish,) = [name for name in needs_of(publish_jobs[publish_verdict]) if name not in {'validate', store}]

    def run_phase(phase, selected, failed=None, skip_tests=False, skip_signed=False):
        if phase == 'publish':
            needs = {name: {'result': 'success'} for name in needs_of(publish_jobs[publish_verdict])}
            if failed:
                needs[failed]['result'] = 'cancelled'
            (step,) = [step for step in publish_jobs[publish_verdict]['steps']
                       if 'RELEASE_NEEDS' in (step.get('env') or {})]
            return shell_step(tmp_path, r2_server, '', '', {'RELEASE_NEEDS': json.dumps(needs)}, script=step['run'])
        needs = {name: {'result': 'success'} for name in needs_of(jobs[verdict])}
        needs['validate']['outputs'] = {group: ('true' if group in selected else 'false')
                                        for group in group_jobs}
        for group, group_members in group_jobs.items():
            if group not in selected:
                for member in group_members:
                    needs[member]['result'] = 'skipped'
        if skip_tests:
            for smoke in smokes.values():
                needs[smoke]['result'] = 'skipped'
        if skip_signed:
            for target in ('win32-arm64', 'win32-x64'):
                needs[smokes[target]]['result'] = 'skipped'
        if failed:
            needs[failed]['result'] = 'cancelled'
        (step,) = [step for step in jobs[verdict]['steps'] if 'SKIP_TESTS' in (step.get('env') or {})]
        return shell_step(tmp_path, r2_server, '', '',
                          {'RELEASE_NEEDS': json.dumps(needs), 'RELEASE_PHASE': phase,
                           'SKIP_TESTS': 'true' if skip_tests else 'false',
                           'SKIP_SIGNED': 'true' if skip_signed else 'false'}, script=step['run'])

    every = set(group_jobs)
    assert run_phase('candidate', every).returncode == 0
    # A claim that skipped tests runs no smoke, and every build still counts.
    assert run_phase('candidate', every, skip_tests=True).returncode == 0
    assert run_phase('candidate', every, failed=gates['win32-x64'], skip_tests=True).returncode != 0
    # A Store-only Windows claim smokes no Windows package, but its builds and the Mac smoke still count.
    assert run_phase('candidate', every, skip_signed=True).returncode == 0
    assert run_phase('candidate', every, failed=gates['win32-x64'], skip_signed=True).returncode != 0
    assert run_phase('candidate', every, failed=smokes['darwin-arm64'], skip_signed=True).returncode != 0
    assert run_phase('publish', every).returncode == 0
    assert run_phase('publish', every - {'termux'}).returncode == 0
    for group in group_jobs:
        # A group that was not selected is not a failure of the phase.
        assert run_phase('candidate', every - {group}).returncode == 0, group
    for failed in (smokes['darwin-arm64'], gates['win32-x64'], termux_builder(jobs)):
        assert run_phase('candidate', every, failed=failed).returncode != 0, failed
    # A partial selection still judges the groups it selected.
    assert run_phase('candidate', {'darwin-arm64'}).returncode == 0
    assert run_phase('candidate', {'darwin-arm64'}, failed=smokes['darwin-arm64']).returncode != 0
    # The Store is not a release gate: a failed submission leaves the publish phase green
    # (the job names the package for a manual upload), while stable-publish still gates it.
    assert run_phase('publish', set(), failed=store).returncode == 0
    assert run_phase('publish', set(), failed=publish).returncode != 0
    assert publish_jobs[store].get('continue-on-error') is True