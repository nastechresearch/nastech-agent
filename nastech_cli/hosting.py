"""Who hosts this install, as the hosting platform stamps it on the machine."""

from __future__ import annotations

import os
from typing import Optional

#: What the Nastech Cloud Portal stamps on every agent it runs (``NASTECH_HOSTING``).
NASTECH_CLOUD = "nastech_cloud"
_AGENT_PREFIX = "agent:"


def hosted_by_nastech_cloud() -> bool:
    """Is this an agent the Nastech Cloud Portal runs? The Portal talks to the agent's own ``nastech dashboard``
    process, so nothing moves that dashboard to the gateway or changes where its sessions live by default.
    Read the way ``shared_metrics_install.install_hosting`` reads it (trimmed, any case), without that
    module's imports."""
    # Set by the hosting platform as machine env: a fact about the host, not a user setting.
    value = os.environ.get("NASTECH_HOSTING")  # health: allow HX002 -- host-set machine fact, see above
    return str(value or "").strip().lower() == NASTECH_CLOUD


def _machine_id(client_id: str) -> Optional[str]:
    client_id = client_id.strip()
    if not client_id.startswith(_AGENT_PREFIX):
        return None
    return client_id[len(_AGENT_PREFIX):] or None


def _stamped_machine_id() -> Optional[str]:
    # Machine env the Portal sets on the agent it provisions, like ``NASTECH_HOSTING``.
    return _machine_id(os.environ.get("NASTECH_DASHBOARD_OAUTH_CLIENT_ID", ""))  # health: allow HX002 -- host-set machine fact


def own_cloud_machine_id() -> Optional[str]:
    """The Nastech Cloud machine id this install was provisioned as, from
    ``NASTECH_DASHBOARD_OAUTH_CLIENT_ID`` (or ``dashboard.oauth.client_id``) = ``agent:<id>``; env wins
    over config and a blank env value is unset, as the bundled Nastech dashboard-auth plugin reads it."""
    from nastech_cli.config import cfg_get, load_config

    stamped = _stamped_machine_id()
    if stamped or os.environ.get("NASTECH_DASHBOARD_OAUTH_CLIENT_ID", "").strip():  # health: allow HX002 -- host-set machine fact
        return stamped
    return _machine_id(str(cfg_get(load_config(), "dashboard", "oauth", "client_id", default="") or ""))


def on_nastech_cloud_machine() -> bool:
    """Is this install running ON a Nastech Cloud machine (stamped ``NASTECH_HOSTING=nastech_cloud``, or
    provisioned with its own machine id)? Machine env only, never config: the Nastech token refresh asks
    it, and that refresh can run while Remote Config is still loading this profile's config."""
    return hosted_by_nastech_cloud() or _stamped_machine_id() is not None
