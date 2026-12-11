#!/bin/sh
# shellcheck shell=sh
# /opt/nastech/bin/nastech — `docker exec` privilege-drop shim.
#
# Background
# ----------
# The s6 image runs the supervised gateway/main process as the unprivileged
# `nastech` user (UID 10000). When an operator runs `docker exec <c> nastech ...`
# the default UID is root (0), and any file the command writes under
# $NASTECH_HOME — auth.json, .env, config.yaml — ends up root-owned and
# unreadable to the supervised gateway. The most common manifestation: the
# user runs `docker exec <c> nastech login`, this writes
# /opt/data/auth.json as root:root mode 0600, and from then on the gateway
# returns "Provider authentication failed: Nastech is not logged into Nastech
# Portal" on every incoming message — even though `docker exec <c> nastech
# chat -q ping` (also running as root) succeeds because root happens to be
# able to read its own root-owned file. See systematic-debugging skill
# notes attached to this fix.
#
# Fix
# ---
# This shim sits at /opt/nastech/bin/nastech and is placed earliest on PATH.
# When invoked as root, it drops to the nastech user (via s6-setuidgid)
# before exec'ing the real venv binary, so anything that writes under
# $NASTECH_HOME is uid-aligned with the supervised processes. When invoked
# as any non-root UID — including the supervised processes themselves,
# `docker exec --user nastech`, kanban subagents, etc. — it short-circuits
# straight to the venv binary with no privilege change. Net: one extra
# fork on the docker-exec-as-root path, zero behavioral change on every
# other path.
#
# Recursion safety: the shim exec's the venv binary by *absolute path*
# (/opt/nastech/.venv/bin/nastech), so the second hop cannot re-enter this
# shim regardless of PATH state. No sentinel env var needed.
#
# Opt-out: set NASTECH_DOCKER_EXEC_AS_ROOT=1 (1/true/yes, case-insensitive)
# to keep running as root. Reserved for diagnostic sessions where the
# operator deliberately wants root semantics — e.g. inspecting root-only
# state via the nastech CLI. Default is to drop.

set -e

REAL=/opt/nastech/.venv/bin/nastech

# Defensive: if the venv binary is missing (corrupted image, partial
# install), fail loudly rather than silently masking it.
if [ ! -x "$REAL" ]; then
    echo "nastech-shim: $REAL not found or not executable" >&2
    exit 127
fi

# PATH for the nastech CLI: the caller's PATH plus the nastech user's
# ~/.local/bin (profile aliases, pip --user, uv tool) after the venv bin. That
# directory is on the nastech-writable volume, so it is never handed to a
# process that keeps root.
nastech_path=":${PATH:-/opt/nastech/bin:/opt/nastech/.venv/bin:/usr/local/bin:/usr/bin:/bin}:"
case "$nastech_path" in
    *:/opt/data/.local/bin:*) ;;
    *:/opt/nastech/.venv/bin:*)
        nastech_path="${nastech_path%%:/opt/nastech/.venv/bin:*}:/opt/nastech/.venv/bin:/opt/data/.local/bin:${nastech_path#*:/opt/nastech/.venv/bin:}" ;;
    *) nastech_path=":/opt/data/.local/bin$nastech_path" ;;
esac
nastech_path="${nastech_path#:}"
nastech_path="${nastech_path%:}"

# Already non-root? Just exec the real binary. This is the hot path for
# supervised processes (uid 10000) and for `docker exec --user nastech`.
# id by absolute path: this branch decides whether the drop below happens.
if [ "$(/usr/bin/id -u)" != "0" ]; then
    # A supervised gateway's run script already set its PATH (an extra_env PATH as given).
    if [ -z "${NASTECH_S6_SUPERVISED_CHILD:-}" ]; then
        PATH="$nastech_path"
        export PATH
    fi
    exec "$REAL" "$@"
fi

# Root, with opt-out set? Honor it.
case "${NASTECH_DOCKER_EXEC_AS_ROOT:-}" in
    1|true|TRUE|True|yes|YES|Yes)
        exec "$REAL" "$@"
        ;;
esac

# Root, no opt-out. Drop to the nastech user.
#
# s6-setuidgid lives under /command/ which is NOT on `docker exec`'s PATH
# (s6-overlay only puts /command/ on PATH for supervision-tree children).
# Reference it by absolute path so the drop is robust against PATH
# manipulation.
S6_SUID=/command/s6-setuidgid
if [ ! -x "$S6_SUID" ]; then
    # Non-s6 image (someone stripped s6-overlay, or a hand-built variant).
    # Fail loud rather than silently re-execing as root and leaking the
    # bug this shim exists to prevent.
    echo "nastech-shim: $S6_SUID not found; refusing to silently run as root." >&2
    echo "nastech-shim: re-run with --user nastech or set NASTECH_DOCKER_EXEC_AS_ROOT=1." >&2
    exit 126
fi

# Reset HOME to the nastech user's home before dropping privileges. Without
# this, $HOME stays /root and any library that resolves paths off $HOME
# (XDG caches, lockfiles, .config writes) will try to write to /root and
# fail with EACCES. Mirrors main-wrapper.sh.
export HOME=/opt/data

exec "$S6_SUID" nastech /usr/bin/env PATH="$nastech_path" "$REAL" "$@"
