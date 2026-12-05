#!/bin/sh

#
# Copyright 2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# configure-builder.sh: Size and configure the Make-managed BuildKit worker.
#
# Purpose: Apply a per-host OCI worker limit and keep cached layers when replacing a builder.
#
# Usage: From the checkout, run make configure-builder BUILDKIT_PARALLELISM=recommend|auto|default|NUMBER
#

set -eu

#
# fail: Explain a configuration error and stop before continuing the operation.
#
# Parameters: $1 - Message for the operator.
#
# Returns: Exits with status 1.
#
fail() {
    printf 'Error: %s\n' "$1" >&2
    exit 1
}

#
# live_limit: Read the effective setting from the selected builder's own container.
#
# Parameters: None.
#
# Returns: Prints the integer or default. Fails if the container or its config cannot be read.
#
live_limit() {
    "$docker" exec "$container" sh -ec 'if [ -f /etc/buildkit/buildkitd.toml ]; then cat /etc/buildkit/buildkitd.toml; fi' > "$work/live.toml" || return 1
    awk -v limit=read -f "$editor" "$work/live.toml"
}

mode=${BUILDKIT_PARALLELISM:-recommend}
builder=${BUILDX_BUILDER_NAME:-plundarr-local}
docker=${DOCKER_BIN:-docker}
make_bin=${1:-make}
editor=scripts/awk/buildkit-parallelism.awk

#
# Docker reports the logical CPUs and total memory available to its daemon.
# Reserve one CPU and 4 GiB for other services, then budget 3 GiB per build step.
# This is a planning estimate. BuildKit steps can use very different amounts of RAM.
#
case "$mode" in
    recommend | auto)
        resources=$("$docker" info --format '{{.NCPU}} {{.MemTotal}}')
        suggested=$(printf '%s\n' "$resources" | awk '
            NF == 2 && $1 ~ /^[1-9][0-9]*$/ && $2 ~ /^[1-9][0-9]*$/ {
                available = $1 - 1
                memory = int(($2 / 1073741824 - 4) / 3)
                steps = available < memory ? available : memory
                print (steps < 1 ? 1 : steps)
                ok = 1
            }
            END { exit !ok }
        ') || fail 'Docker did not report its CPU and memory capacity.'
        printf 'Docker capacity (logical CPUs, bytes of RAM): %s. Suggested simultaneous steps: %s.\n' "$resources" "$suggested"
        [ "$mode" = auto ] || exit 0
        mode=$suggested
        ;;
    default) ;;
    *[!0-9]* | 0* | '') fail 'Choose recommend, auto, default, or a positive integer.' ;;
    *)
        if [ "${#mode}" -gt 10 ] || ! awk -v n="$mode" 'BEGIN { exit !(n + 0 <= 2147483647) }'; then
            fail 'Choose a worker limit between 1 and 2147483647.'
        fi
        ;;
esac

#
# Make normally runs against one local docker-container node. Confirm the node and endpoint
# before replacing anything. A differently configured builder can belong to another host.
#
case "$builder" in
    '' | -* | *[!a-zA-Z0-9_.-]* | default) fail 'Choose the name of a Make-managed builder.' ;;
esac
[ "${BUILDX_BUILDER_DRIVER:-docker-container}" = docker-container ] || fail 'Select the docker-container driver.'
container=buildx_buildkit_${builder}0
settings=${HOME:?}/.config/plundarr
config=$settings/buildkitd.toml
umask 077
mkdir -p "$settings"
work=$settings/.configure-builder.lock
mkdir "$work" || fail "Another configuration may be running. Check $work before retrying."
trap 'rm -f "$work/new.toml" "$work/live.toml"; rmdir "$work"' EXIT
trap 'exit 1' HUP INT TERM

#
# Preserve unrelated TOML settings and comments. Stage the edit on the same filesystem
# and reject unreadable files or symbolic links before replacing the account's config.
#
source_file=/dev/null
if [ -e "$config" ] || [ -L "$config" ]; then
    [ -f "$config" ] && [ -r "$config" ] && [ ! -L "$config" ] || fail "Expected a readable regular file at $config."
    source_file=$config
fi
awk -v limit="$mode" -f "$editor" "$source_file" > "$work/new.toml" ||
    fail "Use an ordinary [worker.oci] table and integer max-parallelism in $config."

builders=$("$docker" buildx ls --format '{{.Name}}')
replace=no
if printf '%s\n' "$builders" | grep -Fxq -- "$builder"; then
    details=$("$docker" buildx inspect "$builder")
    context=$("$docker" context show)
    endpoint=${DOCKER_HOST:-$("$docker" context inspect "$context" --format '{{.Endpoints.docker.Host}}')}
    printf '%s\n' "$details" | awk -v name="$builder" -v ctx="$context" -v host="$endpoint" '
        $1 == "Driver:" { driver = $2 }
        $1 == "Name:" { names++; if (names == 2) node = $2 }
        $1 == "Endpoint:" { local_node = ($2 == ctx || $2 == host) }
        END { exit !(driver == "docker-container" && names == 2 && node == name "0" && local_node) }
    ' || fail 'The existing builder must be a single Make-managed node on the current Docker endpoint.'
    "$docker" buildx inspect --bootstrap "$builder" >/dev/null
    current=$(live_limit) || fail 'Could not read the existing worker limit.'
    if [ "$current" != "$mode" ]; then
        if printf '%s\n' "$details" | grep -q '^Driver Options:'; then
            fail 'The builder has custom driver options. Keep those options when recreating it manually.'
        fi
        replace=yes
    fi
fi

#
# Save the requested state before recreating the builder. If startup is interrupted,
# rerunning the target uses the same settings and the cache retained by --keep-state.
#
if ! cmp -s "$source_file" "$work/new.toml"; then
    mv "$work/new.toml" "$config"
fi
if [ "$replace" = yes ]; then
    "$docker" buildx rm --keep-state "$builder"
fi

"$make_bin" --no-print-directory ensure-buildx-builder
"$docker" buildx inspect --bootstrap "$builder" >/dev/null
effective=$(live_limit) || fail 'Could not read the worker limit after startup.'
[ "$effective" = "$mode" ] || fail "Expected $mode but the running worker reported $effective."
printf 'Builder %s is ready. OCI worker parallelism: %s.\n' "$builder" "$effective"
