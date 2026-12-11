# shellcheck shell=sh
# Installed as /etc/profile.d/nastech.sh. Debian's /etc/profile resets PATH for
# every login shell (`bash -l`, `docker exec <c> bash -l`, ssh, the terminal
# tool's background `bash -lic`), dropping the image's ENV PATH dirs, so bare
# `nastech` exits 127 there. Put them back in the ENV PATH order; dirs a login
# PATH already lists keep their position.
__nastech_dirs="/opt/nastech/.venv/bin /opt/nastech/bin"
# The nastech user's ~/.local/bin (profile wrappers, pip --user, uv tool) lives on
# the nastech-writable data volume: only non-root shells get it, after the venv bin.
[ "$(/usr/bin/id -u)" = 0 ] || __nastech_dirs="/opt/data/.local/bin $__nastech_dirs"
for __nastech_p in $__nastech_dirs; do
    case ":$PATH:" in
        *":$__nastech_p:"*) ;;
        *) PATH="$__nastech_p:$PATH" ;;
    esac
done
unset __nastech_p __nastech_dirs
export PATH
