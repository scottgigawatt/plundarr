#!/bin/sh

#
# Copyright 2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test-synology-buildx.sh: Exercise the Synology installer's failure paths offline.
#
# Purpose: Protect the installed plugin and login profile when validation fails.
#
# Usage: sh test/helpers/test-synology-buildx.sh
#

set -eu
fixture=$(mktemp -d "${TMPDIR:-/tmp}/plundarr-buildx-test.XXXXXXXX")
trap 'rm -rf "$fixture"' EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$fixture/bin" "$fixture/account"

#
# The daemon stub rejects a remote context or an inherited API override.
#
cat > "$fixture/bin/docker" <<'STUB'
#!/bin/sh
set -eu
test "$1 $2 $3 $4" = '--host unix:///var/run/docker.sock version --format'
test -z "${DOCKER_CONTEXT+x}${DOCKER_API_VERSION+x}"
printf '%s\n' "$FIXTURE_SERVER"
STUB

cat > "$fixture/bin/uname" <<'STUB'
#!/bin/sh
case "$1" in
    -s) echo Linux ;;
    -m) echo x86_64 ;;
    *) exit 1 ;;
esac
STUB

cat > "$fixture/bin/curl" <<'STUB'
#!/bin/sh
set -eu
while [ "$1" != --output ]; do shift; done
test "$3" = 'https://github.com/docker/buildx/releases/download/v0.39.1/buildx-v0.39.1.linux-amd64'
printf 'truncated binary\n' > "$2"
STUB
chmod 0700 "$fixture/bin/"*

#
# run_installer: Invoke the real script under an isolated account with fixture commands.
#
# Parameters: $@ - Installer arguments.
#
# Returns: The installer exit status.
#
run_installer() {
    env HOME="$fixture/account" SHELL=/bin/sh DOCKER_CONFIG="$fixture/account/.docker" \
        DOCKER_API_VERSION=1.24 DOCKER_CONTEXT=remote PATH="$fixture/bin:$PATH" \
        FIXTURE_SERVER="$server" sh scripts/synology/install-buildx.sh "$@"
}

#
# Checking the API has no installation side effects. Reject invalid and unsupported ranges.
#
server='24.0.2 1.12 1.43'
run_installer --check | grep -F 'Docker Engine 24.0.2 | server API 1.43 | minimum API 1.12' >/dev/null
for server in '24.0.2 1.12 1.42' '30.0.0 1.44 1.58' 'missing'; do
    if run_installer > "$fixture/output" 2>&1; then
        echo "Accepted an incompatible or missing API range." >&2
        exit 1
    fi
done
test ! -e "$fixture/account/.docker"
test ! -e "$fixture/account/.config"

#
# A corrupt release asset must leave the operator's existing plugin and shell settings intact.
#
server='24.0.2 1.12 1.43'
plugins=$fixture/account/.docker/cli-plugins
mkdir -p "$plugins"
printf 'existing plugin\n' > "$plugins/docker-buildx"
printf 'existing profile\n' > "$fixture/account/.profile"
if run_installer > "$fixture/output" 2>&1; then
    echo "Installed a plugin with an invalid digest." >&2
    exit 1
fi
grep -F 'failed SHA-256 verification' "$fixture/output" >/dev/null
test "$(cat "$plugins/docker-buildx")" = 'existing plugin'
test "$(cat "$fixture/account/.profile")" = 'existing profile'
test ! -e "$fixture/account/.config/plundarr/buildx.env"
test -z "$(find "$plugins" -name '.plundarr-buildx.*' -print)"
