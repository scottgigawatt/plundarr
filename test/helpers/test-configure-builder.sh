#!/bin/sh

#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test-configure-builder.sh: Check BuildKit sizing and per-account TOML edits offline.
#
# Purpose: Keep the capacity estimate read-only and preserve unrelated worker settings.
#
# Usage: sh test/helpers/test-configure-builder.sh
#

set -eu
fixture=$(mktemp -d "${TMPDIR:-/tmp}/plundarr-builder.XXXXXXXX")
trap 'rm -rf "$fixture"' EXIT
trap 'exit 1' HUP INT TERM

#
# The recommendation may query capacity only. Stub Docker and test both resource constraints.
#
cat > "$fixture/docker" <<'STUB'
#!/bin/sh
set -eu
test "$1" = info
printf '%s\n' "$CAPACITY"
STUB
chmod 0700 "$fixture/docker"
for sample in '4 8589934592 1' '8 17179869184 4' '2 34359738368 1'; do
    # Split these literal test cases into logical CPU count, bytes of memory, and expected limit.
    # shellcheck disable=SC2086
    set -- $sample
    env HOME="$fixture" DOCKER_BIN="$fixture/docker" CAPACITY="$1 $2" BUILDKIT_PARALLELISM=recommend \
        sh scripts/synology/buildx.sh configure-builder | grep -F "steps: $3." >/dev/null
done
test ! -e "$fixture/.config"

#
# Exercise replacement, removal, and insertion alongside unrelated OCI and registry settings.
#
editor=scripts/awk/buildkit-parallelism.awk
cat > "$fixture/original" <<'TOML'
[worker.oci]
  max-parallelism = 2 # Leave room for services.
  gc = true
[registry."example.com"]
  mirrors = ["mirror.example.com"]
TOML
awk -v limit=1 -f "$editor" "$fixture/original" > "$fixture/one"
sed 's/max-parallelism = 2/max-parallelism = 1/' "$fixture/original" > "$fixture/expected"
cmp "$fixture/expected" "$fixture/one"
awk -v limit=default -f "$editor" "$fixture/one" > "$fixture/default"
test "$(awk -v limit=read -f "$editor" "$fixture/default")" = default
awk -v limit=3 -f "$editor" "$fixture/default" > "$fixture/three"
test "$(awk -v limit=read -f "$editor" "$fixture/three")" = 3
grep -Fx '  mirrors = ["mirror.example.com"]' "$fixture/three" >/dev/null

#
# Only the named builder's local node can be replaced. Reject a remote endpoint
# even when the driver and node names otherwise look like Make's defaults.
#
node_check=scripts/awk/buildx-local-node.awk
printf '%s\n' 'Name: local-test' 'Driver: docker-container' 'Nodes:' \
    'Name: local-test0' 'Endpoint: default' > "$fixture/inspect"
awk -v name=local-test -v ctx=default -v host=unix:///var/run/docker.sock -f "$node_check" "$fixture/inspect"
if awk -v name=local-test -v ctx=other -v host=unix:///other.sock -f "$node_check" "$fixture/inspect"; then
    echo 'Accepted a builder from another Docker context.' >&2
    exit 1
fi
