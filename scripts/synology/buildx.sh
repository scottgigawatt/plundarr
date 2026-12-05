#!/bin/sh

#
# Copyright 2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# buildx.sh: Install the Synology Docker CLI plugin and manage the local BuildKit builder.
#
# Usage: buildx.sh check | install-plugin | configure-builder [MODE] | ensure-builder
#

set -eu

script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
awk_dir=$script_dir/../awk
docker=${DOCKER_BIN:-docker}
builder=${BUILDX_BUILDER_NAME:-plundarr-local}
driver=${BUILDX_BUILDER_DRIVER:-docker-container}

#
# fail: Report an actionable error and stop the requested operation.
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

#
# check_daemon: Load the installer settings and query the Unix socket with API negotiation enabled.
#
# Parameters: $1 - Set to 1 for installation to enforce the pin, or 0 to report the range.
#
# Returns: Zero for a valid response and a compatible pin when requested.
#
check_daemon() {
    # shellcheck source=scripts/synology/install-buildx.env
    . "$script_dir/install-buildx.env"
    target_api=$DOCKER_API_VERSION
    case "$BUILDX_SOCKET" in
        unix:///*) ;;
        *) fail 'Set BUILDX_SOCKET to a local unix:/// socket in install-buildx.env.' ;;
    esac

    #
    # Ignore settings inherited from the SSH session so Docker reports the
    # local daemon's full range before the installer applies its configured pin.
    #
    unset DOCKER_API_VERSION DOCKER_CONTEXT
    server=$("$docker" --host "$BUILDX_SOCKET" version --format '{{.Server.Version}} {{.Server.MinAPIVersion}} {{.Server.APIVersion}}') ||
        fail 'Start Container Manager and run this command as a user with access to its Docker socket.'

    if printf '%s\n' "$server" | awk -v require_pin="$1" -v pin="$target_api" -f "$awk_dir/buildx-api-range.awk"; then
        return 0
    else
        case "$?" in
            2) fail "The local daemon must accept API $target_api. Review its reported range before installing." ;;
            *) fail 'Docker did not report its server API range. Check docker version on the NAS.' ;;
        esac
    fi
}

#
# select_asset: Match the host CPU to its pinned Linux release binary.
#
# Parameters: None.
#
# Returns: Sets asset and sha256 for a supported host and valid installer settings.
#
select_asset() {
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
}

#
# install_binary: Verify the pinned plugin and replace it atomically when needed.
#
# Parameters: None.
#
# Returns: Zero once Docker reports the expected Buildx release.
#
install_binary() {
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

    active_version=$("$docker" buildx version) || fail 'Docker could not start the installed plugin. Check the plugin path and permissions.'
    case " $active_version " in
        *" $BUILDX_VERSION "*) printf '%s\n' "$active_version" ;;
        *) fail "Docker selected a different Buildx plugin. Check the plugin search path with docker info (expected $BUILDX_VERSION)." ;;
    esac
}

#
# write_shell_settings: Persist the Docker variables and source them from each selected startup file.
#
# Parameters: $@ - Startup file paths for the build account.
#
# Returns: Zero when the settings file and all profile hooks are in place.
#
write_shell_settings() {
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
}

#
# install_plugin: Install Buildx for the current account and configure its login environment.
#
# Parameters: None.
#
# Returns: Zero when both the plugin and the persistent shell settings are ready.
#
install_plugin() {
    check_daemon 1
    select_asset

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

    install_binary
    write_shell_settings "$@"
}

#
# ensure_builder: Create the named builder with the account configuration the first time it is needed.
#
# Parameters: $@ - Buildx command and any fixed arguments.
#
# Returns: Zero when the builder already exists or was successfully created.
#
ensure_builder() {
    if "$@" inspect "$builder" >/dev/null 2>&1; then
        return 0
    fi

    config=${HOME:?}/.config/plundarr/buildkitd.toml
    set -- "$@" create --name "$builder" --driver "$driver"
    if [ -e "$config" ] || [ -L "$config" ]; then
        [ -f "$config" ] && [ -r "$config" ] || fail "Expected a readable BuildKit configuration file at $config."
        set -- "$@" --buildkitd-config "$config"
    fi
    "$@" >/dev/null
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
    awk -v limit=read -f "$awk_dir/buildkit-parallelism.awk" "$work/live.toml"
}

#
# resolve_limit: Validate an explicit limit or estimate it from Docker’s reported capacity.
#
# Parameters: None.
#
# Returns: Sets mode to the requested value or exits after a read-only recommendation.
#
resolve_limit() {
    case "$mode" in
        recommend | auto)
            resources=$("$docker" info --format '{{.NCPU}} {{.MemTotal}}')
            suggested=$(printf '%s\n' "$resources" | awk -f "$awk_dir/buildkit-capacity.awk") || fail 'Docker did not report its CPU and memory capacity.'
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
}

#
# stage_config: Prepare the edited worker configuration before touching the running builder.
#
# Parameters: None.
#
# Returns: Sets source_file and writes the candidate configuration in the lock directory.
#
stage_config() {
    #
    # Preserve unrelated TOML settings and comments. Stage the edit on the same filesystem
    # and reject unreadable files or symbolic links before replacing the account's config.
    #
    source_file=/dev/null
    if [ -e "$config" ] || [ -L "$config" ]; then
        [ -f "$config" ] && [ -r "$config" ] && [ ! -L "$config" ] || fail "Expected a readable regular file at $config."
        source_file=$config
    fi
    awk -v limit="$mode" -f "$awk_dir/buildkit-parallelism.awk" "$source_file" > "$work/new.toml" ||
        fail "Use an ordinary [worker.oci] table and integer max-parallelism in $config."
}

#
# inspect_builder: Check ownership and the live worker limit before deciding whether to recreate the node.
#
# Parameters: $@ - Buildx command and any fixed arguments.
#
# Returns: Sets replace to yes only when the inspected local builder needs a different limit.
#
inspect_builder() {
    builders=$("$@" ls --format '{{.Name}}')
    replace=no
    if printf '%s\n' "$builders" | grep -Fxq -- "$builder"; then
        details=$("$@" inspect "$builder")
        context=$("$docker" context show)
        endpoint=${DOCKER_HOST:-$("$docker" context inspect "$context" --format '{{.Endpoints.docker.Host}}')}
        printf '%s\n' "$details" | awk -v name="$builder" -v ctx="$context" -v host="$endpoint" -f "$awk_dir/buildx-local-node.awk" || fail 'The existing builder must be a single Make-managed node on the current Docker endpoint.'
        "$@" inspect --bootstrap "$builder" >/dev/null
        current=$(live_limit) || fail 'Could not read the existing worker limit.'
        if [ "$current" != "$mode" ]; then
            if printf '%s\n' "$details" | grep -q '^Driver Options:'; then
                fail 'The builder has custom driver options. Keep those options when recreating it manually.'
            fi
            replace=yes
        fi
    fi
}

#
# configure_builder: Apply a per-host limit and confirm what the running BuildKit worker loaded.
#
# Parameters: $@ - Buildx command and any fixed arguments.
#
# Returns: Zero when the recommendation is printed or the requested worker setting is verified.
#
configure_builder() {
    resolve_limit

    #
    # Make normally runs against one local docker-container node. Confirm the node and endpoint
    # before replacing anything. A differently configured builder can belong to another host.
    #
    case "$builder" in
        '' | -* | *[!a-zA-Z0-9_.-]* | default) fail 'Choose the name of a Make-managed builder.' ;;
    esac
    [ "$driver" = docker-container ] || fail 'Select the docker-container driver.'
    container=buildx_buildkit_${builder}0
    settings=${HOME:?}/.config/plundarr
    config=$settings/buildkitd.toml
    umask 077
    mkdir -p "$settings"
    work=$settings/.configure-builder.lock
    mkdir "$work" || fail "Another configuration may be running. Check $work before retrying."
    trap 'rm -f "$work/new.toml" "$work/live.toml"; rmdir "$work"' EXIT
    trap 'exit 1' HUP INT TERM

    stage_config
    inspect_builder "$@"

    #
    # Save the requested state before recreating the builder. If startup is interrupted,
    # rerunning the target uses the same settings and the cache retained by --keep-state.
    #
    if ! cmp -s "$source_file" "$work/new.toml"; then
        mv "$work/new.toml" "$config"
    fi
    if [ "$replace" = yes ]; then
        "$@" rm --keep-state "$builder"
    fi

    ensure_builder "$@"
    "$@" inspect --bootstrap "$builder" >/dev/null
    effective=$(live_limit) || fail 'Could not read the worker limit after startup.'
    [ "$effective" = "$mode" ] || fail "Expected $mode but the running worker reported $effective."
    printf 'Builder %s is ready. OCI worker parallelism: %s.\n' "$builder" "$effective"
}

#
# usage: Print the supported operations and worker limit modes.
#
# Parameters: None.
#
# Returns: Zero after writing usage to standard output.
#
usage() {
    printf '%s\n' 'Usage: buildx.sh COMMAND [ARGS]' \
        '  check                     Report the local Docker API range.' \
        '  install-plugin            Install the pinned plugin and persist the shell settings.' \
        '  configure-builder [MODE]  Choose recommend, auto, default, or a positive integer.' \
        '  ensure-builder            Create the builder only if it is missing.' \
        'Set SHELL for the installer to select the intended SSH startup file.'
}

#
# Make can pass a Buildx command after -- to honor DOCKER_BUILDX overrides.
# Direct calls use the Docker CLI and resolve helper files relative to this script.
#
command=${1:-}
[ "$#" -eq 0 ] || shift
case "$command" in
    --help | -h)
        [ "$#" -eq 0 ] || fail 'Use --help without other arguments.'
        usage
        ;;
    check | install-plugin)
        [ "$#" -eq 0 ] || fail "Unexpected arguments to $command. See --help."
        if [ "$command" = check ]; then
            check_daemon 0
        else
            install_plugin
        fi
        ;;
    configure-builder | ensure-builder)
        mode=${BUILDKIT_PARALLELISM:-recommend}
        if [ "$command" = configure-builder ] && [ "$#" -gt 0 ] && [ "$1" != -- ]; then
            mode=$1
            shift
        fi
        if [ "$#" -eq 0 ]; then
            set -- "$docker" buildx
        else
            [ "$1" = -- ] && [ "$#" -gt 1 ] || fail "Unexpected arguments to $command. See --help."
            shift
        fi
        if [ "$command" = ensure-builder ]; then
            ensure_builder "$@"
        else
            configure_builder "$@"
        fi
        ;;
    *) usage >&2; exit 1 ;;
esac
