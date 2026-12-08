"""Nastech proxy authentication regressions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nastech_cli.proxy.adapters.nastech_portal import NastechPortalAdapter


def test_nastech_proxy_uses_global_auth_when_profile_has_no_nastech_state(tmp_path, monkeypatch):
    """Regression for #98098: proxy readiness follows profile/global auth fallback."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    global_home = tmp_path / ".nastech"
    profile_home = global_home / "profiles" / "proxy-worker"
    profile_home.mkdir(parents=True)
    monkeypatch.setenv("NASTECH_HOME", str(profile_home))
    (profile_home / "auth.json").write_text(json.dumps({"version": 1, "providers": {}}))
    (global_home / "auth.json").write_text(json.dumps({
        "version": 1,
        "providers": {
            "nastech": {"access_token": "global-access", "refresh_token": "global-refresh"},
        },
    }))

    assert NastechPortalAdapter().is_authenticated()


def test_nastech_proxy_prefers_profile_auth_over_global_fallback(tmp_path, monkeypatch):
    """A profile's Nastech state continues to shadow the global fallback."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    global_home = tmp_path / ".nastech"
    profile_home = global_home / "profiles" / "proxy-worker"
    profile_home.mkdir(parents=True)
    monkeypatch.setenv("NASTECH_HOME", str(profile_home))
    (profile_home / "auth.json").write_text(json.dumps({
        "version": 1,
        "providers": {
            "nastech": {"access_token": "profile-access", "refresh_token": "profile-refresh"},
        },
    }))
    (global_home / "auth.json").write_text(json.dumps({
        "version": 1,
        "providers": {
            "nastech": {"access_token": "global-access", "refresh_token": "global-refresh"},
        },
    }))

    assert NastechPortalAdapter()._read_state()["access_token"] == "profile-access"


_ROOT_LOGIN = """
import json, sys
from nastech_cli.auth import _auth_store_lock, _load_auth_store, _save_auth_store
with _auth_store_lock():
    store = _load_auth_store()
    store.setdefault("providers", {})["nastech"] = json.loads(sys.argv[1])
    _save_auth_store(store)
"""


def test_root_login_after_a_proxy_refresh_failure_survives(tmp_path, monkeypatch):
    """The real resolver quarantines a dead borrowed grant inside its own store transaction, in the
    root store it came from (a profile copy would shadow the root's next login). A root sign-in that another process lands after that transaction (before the proxy unwinds) must
    keep its refresh token: the proxy never writes its pre-refresh snapshot back over it."""
    import http.server
    import os
    import subprocess
    import sys
    import threading

    from nastech_cli.proxy.adapters import nastech_portal

    class _Portal(http.server.BaseHTTPRequestHandler):
        hits = []

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            _Portal.hits.append(self.path)
            body = json.dumps({"error": "invalid_grant", "error_description": "refresh token revoked"}).encode()
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Portal)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NASTECH_PORTAL_BASE_URL", f"http://127.0.0.1:{server.server_address[1]}")
    for var in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    global_home = tmp_path / ".nastech"
    profile_home = global_home / "profiles" / "proxy-worker"
    profile_home.mkdir(parents=True)
    monkeypatch.setenv("NASTECH_HOME", str(profile_home))
    (profile_home / "auth.json").write_text(json.dumps({"version": 1, "providers": {}}))
    (global_home / "auth.json").write_text(json.dumps({
        "version": 1,
        "providers": {"nastech": {"access_token": "dead-access", "refresh_token": "dead-refresh"}},
    }))
    new_login = {"access_token": "fresh-access", "refresh_token": "fresh-refresh"}
    real_resolve = nastech_portal.resolve_nastech_runtime_credentials

    quarantined_in_transaction = []

    def _resolve_then_root_login(**kw):
        try:
            return real_resolve(**kw)
        finally:
            root = json.loads((global_home / "auth.json").read_text())["providers"]["nastech"]
            quarantined_in_transaction.append(root.get("refresh_token"))
            subprocess.run(
                [sys.executable, "-c", _ROOT_LOGIN, json.dumps(new_login)], check=True,
                env={**os.environ, "NASTECH_HOME": str(global_home)}, cwd=str(Path(__file__).parents[2]))

    monkeypatch.setattr(nastech_portal, "resolve_nastech_runtime_credentials", _resolve_then_root_login)
    try:
        with pytest.raises(RuntimeError, match="refresh token revoked"):
            NastechPortalAdapter().get_credential()
    finally:
        server.shutdown()

    assert _Portal.hits == ["/api/oauth/token"]  # the loopback portal, not a real one, saw the refresh
    assert quarantined_in_transaction == [None]  # the resolver retired the dead grant in the root store
    root_nastech = json.loads((global_home / "auth.json").read_text())["providers"]["nastech"]
    assert root_nastech["refresh_token"] == "fresh-refresh"
    assert "nastech" not in json.loads((profile_home / "auth.json").read_text()).get("providers", {})
