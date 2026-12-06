"""Who hosts this install, as the hosting platform stamps it on the machine."""

from __future__ import annotations

import os

#: What the Nastech Cloud Portal stamps on every agent it runs (``NASTECH_HOSTING``).
NASTECH_CLOUD = "nastech_cloud"


def hosted_by_nastech_cloud() -> bool:
    """Is this an agent the Nastech Cloud Portal runs? The Portal talks to the agent's own ``nastech dashboard``
    process, so nothing moves that dashboard to the gateway or changes where its sessions live by default.
    Read the way ``shared_metrics_install.install_hosting`` reads it (trimmed, any case), without that
    module's imports."""
    # Set by the hosting platform as machine env: a fact about the host, not a user setting.
    value = os.environ.get("NASTECH_HOSTING")  # health: allow HX002 -- host-set machine fact, see above
    return str(value or "").strip().lower() == NASTECH_CLOUD
