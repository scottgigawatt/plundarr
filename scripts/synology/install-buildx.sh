#!/bin/sh

#
# Copyright 2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# install-buildx.sh: Install the pinned Linux Buildx plugin for the
#                    current Docker user and configure the NAS shell.
#
# Purpose: Verify the local Docker API and prepare persistent per-account build tools.
#
# Usage: scripts/synology/install-buildx.sh [--check | --help]
#

set -eu

#
# fail: Report an actionable error and stop the installer.
#
# Parameters: $1 - Explanation of the failure.
#
# Returns: Exits with status 1.
#
fail() {
    printf 'Error: %s\n' "$1" >&2
    exit 1
}

#
# add_profile_hook: Load the managed environment once from a shell startup file.
#
# Parameters: $1 - Absolute path to the startup file for the current shell.
#
# Returns: Zero if the hook exists or was appended successfully.
#
add_profile_hook() {
    profile=$1

    #
    # Expand HOME in the future shell session that sources this line.
    #
    # shellcheck disable=SC2016
    hook='[ ! -r "$HOME/.config/plundarr/buildx.env" ] || . "$HOME/.config/plundarr/buildx.env"'

    if [ -f "$profile" ] && grep -Fxq "$hook" "$profile"; then
        return
    fi

    printf '\n# Load the Plundarr Synology build settings.\n%s\n' "$hook" >> "$profile"
}

case "$#:${1:-}" in
    0: | 1:--check) ;;
    1:--help)
        printf '%s\n' 'Usage: install-buildx.sh [--check | --help]' \
            'Use --check to report the local Docker Engine and its supported API range.' \
            'Set SHELL to the path of your interactive shell to choose its startup file.'
        exit 0
        ;;
    *) fail 'Use --help for supported options.' ;;
esac

#
# Locate the companion settings relative to this script even when called outside the checkout.
# Keep the requested pin separately so the probe can use unrestricted API negotiation.
#
script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
# shellcheck source=scripts/synology/install-buildx.env
. "$script_dir/install-buildx.env"
target_api=$DOCKER_API_VERSION
case "$BUILDX_SOCKET" in
    unix:///*) ;;
    *) fail 'Set BUILDX_SOCKET to a local unix:/// socket in install-buildx.env.' ;;
esac

#
# Query the NAS socket without inheriting an API pin or a remote Docker context.
#
unset DOCKER_API_VERSION DOCKER_CONTEXT
server=$(docker --host "$BUILDX_SOCKET" version --format '{{.Server.Version}} {{.Server.MinAPIVersion}} {{.Server.APIVersion}}') ||
    fail 'Start Container Manager and run this command as a user with access to its Docker socket.'
printf '%s\n' "$server" | awk 'NF == 3 && $2 ~ /^[0-9]+[.][0-9]+$/ && $3 ~ /^[0-9]+[.][0-9]+$/ {
    printf "Docker Engine %s | server API %s | minimum API %s\n", $1, $3, $2
    valid++
}
END {exit !(NR == 1 && valid == 1)}' || fail 'Docker did not report its server API range. Check docker version on the NAS.'

if [ "${1:-}" = --check ]; then
    exit 0
fi

#
# Docker APIs use major.minor versions. Compare each component numerically.
#
printf '%s\n' "$server" | awk -v pin="$target_api" '
    function supported(v) { return v ~ /^1\.[0-9]+$/ }
    function minor(v) { return substr(v, 3) + 0 }
    { ok = NF == 3 && supported(pin) && supported($2) && supported($3) && minor($2) <= minor(pin) && minor(pin) <= minor($3) }
    END { exit !ok }
' || fail "The local daemon must accept API $target_api. Review its reported range before installing."

#
# Match the NAS CPU to a release asset and its independently pinned SHA-256.
#
case "$(uname -s):$(uname -m)" in
    Linux:x86_64)
        arch=amd64
        sha256=$BUILDX_SHA256_AMD64
        ;;
    Linux:aarch64)
        arch=arm64
        sha256=$BUILDX_SHA256_ARM64
        ;;
    Linux:armv7l)
        arch=arm-v7
        sha256=$BUILDX_SHA256_ARM_V7
        ;;
    *) fail 'This installer supports Linux x86_64, aarch64 and armv7l. Check uname -m on the NAS.' ;;
esac

case "$DOCKER_BUILDKIT/$COMPOSE_DOCKER_CLI_BUILD" in
    0/0 | 0/1 | 1/0 | 1/1) ;;
    *) fail 'Set DOCKER_BUILDKIT and COMPOSE_DOCKER_CLI_BUILD to 0 or 1 in install-buildx.env.' ;;
esac

printf '%s\n' "$sha256" | grep -Eq '^[[:xdigit:]]{64}$' ||
    fail 'Set the SHA-256 for this architecture in install-buildx.env.'
printf '%s\n' "$BUILDX_VERSION" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+([.-][A-Za-z0-9.-]+)?$' ||
    fail 'Set BUILDX_VERSION to the official release tag in install-buildx.env.'

asset="buildx-${BUILDX_VERSION}.linux-${arch}"

#
# Bash reads only its first existing login profile. Interactive SSH sessions
# may also start a non-login shell, so cover both Bash entry points.
#
login_shell=${SHELL:-/bin/sh}
case "${login_shell##*/}" in
    bash)
        login_profile=$HOME/.profile
        for candidate in "$HOME/.bash_profile" "$HOME/.bash_login"; do
            if [ -f "$candidate" ]; then
                login_profile=$candidate
                break
            fi
        done
        set -- "$login_profile" "$HOME/.bashrc"
        ;;
    zsh) set -- "${ZDOTDIR:-$HOME}/.zshenv" ;;
    sh | ash) set -- "$HOME/.profile" ;;
    *) fail 'Use the build account with a sh, ash, Bash, or Zsh login shell.' ;;
esac

#
# Stage on the destination filesystem so an interrupted download leaves the installed plugin intact.
#
umask 077
plugins=${DOCKER_CONFIG:-$HOME/.docker}/cli-plugins
settings=$HOME/.config/plundarr
mkdir -p "$plugins" "$settings"
plugin=$plugins/docker-buildx
[ ! -d "$plugin" ] || fail "Expected a plugin file at $plugin. Move the directory and retry."
staging=$(mktemp -d "$plugins/.plundarr-buildx.XXXXXXXX")
trap 'rm -rf "$staging"' EXIT
trap 'exit 1' HUP INT TERM

#
# Reuse an intact pinned binary offline. Only publish a replacement after checking its digest.
#
if ! (cd "$plugins" && printf '%s  docker-buildx\n' "$sha256" | sha256sum -c - >/dev/null 2>&1) || [ ! -x "$plugin" ]; then
    curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
        --output "$staging/$asset" "${BUILDX_RELEASE_URL%/}/$BUILDX_VERSION/$asset"
    (cd "$staging" && printf '%s  %s\n' "$sha256" "$asset" | sha256sum -c -) ||
        fail 'The downloaded plugin failed SHA-256 verification. Retry with the official release.'
    chmod 0755 "$staging/$asset"
    mv -f "$staging/$asset" "$plugin"
fi

active_version=$(docker buildx version) || fail 'Docker could not start the installed plugin. Check the plugin path and permissions.'
case " $active_version " in
    *" $BUILDX_VERSION "*) printf '%s\n' "$active_version" ;;
    *) fail "Docker selected a different Buildx plugin. Check the plugin search path with docker info (expected $BUILDX_VERSION)." ;;
esac

#
# Write the settings atomically. Keep existing shell customizations in place.
#
[ ! -d "$settings/buildx.env" ] || fail "Expected a settings file at $settings/buildx.env."
env_file=$(mktemp "$settings/.buildx.env.XXXXXXXX")
trap 'rm -rf "$staging"; rm -f "$env_file"' EXIT
printf '%s\n' "export DOCKER_BUILDKIT=$DOCKER_BUILDKIT" "export COMPOSE_DOCKER_CLI_BUILD=$COMPOSE_DOCKER_CLI_BUILD" \
    "export DOCKER_API_VERSION=$target_api" > "$env_file"
mv -f "$env_file" "$settings/buildx.env"

for profile do
    add_profile_hook "$profile"
done

printf 'Open a new SSH session, or run: . "%s/buildx.env"\n' "$settings"
