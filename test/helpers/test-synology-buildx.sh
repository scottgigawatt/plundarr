#!/bin/sh

#
# Copyright 2026-2027 Scott Gigawatt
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
mkdir -p "$fixture/bin" "$fixture/account" "$fixture/installer" "$fixture/awk"
cp scripts/awk/buildx-api-range.awk "$fixture/awk/"
cp scripts/synology/buildx.sh "$fixture/installer/"
cp scripts/synology/install-buildx.env "$fixture/installer/install-buildx.env"

#
# Use a separate release and API pin so changes to the shipped settings cannot invalidate the fixture.
#
printf '%s\n' 'BUILDX_VERSION=v9.9.9' 'DOCKER_API_VERSION=1.43' 'DOCKER_BUILDKIT=0' \
    'COMPOSE_DOCKER_CLI_BUILD=0' 'BUILDX_RELEASE_URL=https://example.test/releases' \
    'BUILDX_SOCKET=unix:///fixture/docker.sock' >> "$fixture/installer/install-buildx.env"

#
# The daemon stub rejects a remote context or an inherited API override.
#
cat > "$fixture/bin/docker" <<'STUB'
#!/bin/sh
set -eu
if [ "$1" = buildx ]; then
    printf '%s\n' 'github.com/docker/buildx v9.9.9 fixture'
    exit 0
fi
test "$1 $2 $3 $4" = '--host unix:///fixture/docker.sock version --format'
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
test "$3" = 'https://example.test/releases/v9.9.9/buildx-v9.9.9.linux-amd64'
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
        FIXTURE_SERVER="$server" sh "$fixture/installer/buildx.sh" "$@"
}

#
# Checking the API has no installation side effects. Reject invalid and unsupported ranges.
#
server='24.0.2 1.12 1.43'
run_installer check | grep -F 'Docker Engine 24.0.2 | server API 1.43 | minimum API 1.12' >/dev/null
for server in '24.0.2 1.12 1.42' '30.0.0 1.44 1.58' 'missing'; do
    if run_installer install-plugin > "$fixture/output" 2>&1; then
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
if run_installer install-plugin > "$fixture/output" 2>&1; then
    echo "Installed a plugin with an invalid digest." >&2
    exit 1
fi
grep -F 'failed SHA-256 verification' "$fixture/output" >/dev/null
test "$(cat "$plugins/docker-buildx")" = 'existing plugin'
test "$(cat "$fixture/account/.profile")" = 'existing profile'
test ! -e "$fixture/account/.config/plundarr/buildx.env"
test -z "$(find "$plugins" -name '.plundarr-buildx.*' -print)"


#
# Accept the fixture asset once its pinned digest matches and persist the companion file's values.
#
digest=$(printf 'truncated binary\n' | sha256sum | awk '{print $1}')
printf 'BUILDX_SHA256_AMD64=%s\n' "$digest" >> "$fixture/installer/install-buildx.env"
run_installer install-plugin
printf '%s\n' 'export DOCKER_BUILDKIT=0' 'export COMPOSE_DOCKER_CLI_BUILD=0' \
    'export DOCKER_API_VERSION=1.43' > "$fixture/expected.env"
cmp "$fixture/expected.env" "$fixture/account/.config/plundarr/buildx.env"
