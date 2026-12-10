#!/bin/sh

#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test-make-helpers.sh: Validate Make's AWK, documentation, backup, credential,
#                       Compose status, and test lifecycle helpers without a deployment.
#
# Usage: test/helpers/test-make-helpers.sh
#

#
# Directory for test output.
#
test_output=""

#
# Fail on errors and unset variables.
#
set -eu

#
# cleanup: Remove the isolated helper-test directory.
#
# Parameters: None.
#
# Returns: Nothing.
#
cleanup() {
    if [ -n "${test_output}" ] && [ -d "${test_output}" ]; then
        rm -rf "${test_output}"
    fi
}

#
# Create a temporary directory for test output and register cleanup on exit.
#
test_output=$(mktemp -d)
trap cleanup 0 1 2 15

#
# Preserve resolved Compose values while restoring selected environment order.
#
printf '%s\n' \
    'THIRD=resolved-third' \
    'FIRST=resolved-first' \
    'IGNORED=resolved-ignored' \
    'SECOND=resolved-second' \
    >"${test_output}/resolved.env"
printf '%s\n' \
    '# Selected environment order.' \
    'FIRST=generated-first' \
    'SECOND=generated-second' \
    'THIRD=generated-third' \
    >"${test_output}/selected.env"
printf '%s\n' \
    'FIRST=resolved-first' \
    'SECOND=resolved-second' \
    'THIRD=resolved-third' \
    >"${test_output}/ordered.expected"

awk -F = -f scripts/awk/order-environment.awk \
    - "${test_output}/selected.env" \
    <"${test_output}/resolved.env" \
    >"${test_output}/ordered.actual"
cmp "${test_output}/ordered.expected" "${test_output}/ordered.actual"

#
# Share one raw-output filter for Compose and environment configuration.
#
printf '%s\n' \
    '# Full-line comment.' \
    'services:  ' \
    '  prowlarr:  # Inline guidance.' \
    '' \
    'IMAGE_TAG=latest  # Generated default.' \
    >"${test_output}/commented.conf"
printf '%s\n' \
    'services:' \
    '  prowlarr:' \
    'IMAGE_TAG=latest' \
    >"${test_output}/stripped.expected"

make --no-print-directory print-config \
    COMPOSE_FILE="${test_output}/commented.conf" \
    >"${test_output}/stripped-config.actual"
make --no-print-directory print-env \
    ENV_FILE="${test_output}/commented.conf" \
    COMPOSE_ENV_FILE="${test_output}/commented.conf" \
    >"${test_output}/stripped-env.actual"
cmp "${test_output}/stripped.expected" "${test_output}/stripped-config.actual"
cmp "${test_output}/stripped.expected" "${test_output}/stripped-env.actual"

#
# Prepare a version-matched documentation Python environment.
#
docs_python=$(command -v python3)
docs_python_version=$("${docs_python}" --version 2>&1 | sed 's/^Python[[:space:]]*//')
scripts/docs/prepare-python.sh \
    --python-bin "${docs_python}" \
    --python-version "${docs_python_version}" \
    --venv-path "${test_output}/docs-venv" \
    --python-target "${test_output}/docs-venv/bin/python" \
    --stamp-path "${test_output}/docs-venv/.python-${docs_python_version}"
test -x "${test_output}/docs-venv/bin/python"
test -f "${test_output}/docs-venv/.python-${docs_python_version}"

#
# Archive a complete config tree through Make without overwriting backups.
#
mkdir -p "${test_output}/dist/test/config/service"
printf '%s\n' 'preserved application state' \
    >"${test_output}/dist/test/config/service/state.txt"

make --no-print-directory backup \
    CONFIG_PATH="${test_output}/dist/test/config" \
    CONFIG_BACKUP_PATH="${test_output}/dist/test/backups" \
    PRESET=test \
    >"${test_output}/backup-first.out"
make --no-print-directory backup \
    CONFIG_PATH="${test_output}/dist/test/config" \
    CONFIG_BACKUP_PATH="${test_output}/dist/test/backups" \
    PRESET=test \
    >"${test_output}/backup-second.out"

backup_count=$(find "${test_output}/dist/test/backups" \
    -type f -name 'test-config-*.tar.gz' \
    | wc -l \
    | tr -d ' ')
test "${backup_count}" -eq 2
grep -F "Config cargo archived at ${test_output}/dist/test/backups/test-config-" \
    "${test_output}/backup-first.out" >/dev/null
grep -F "Config cargo archived at ${test_output}/dist/test/backups/test-config-" \
    "${test_output}/backup-second.out" >/dev/null

#
# Confirm every archive contains the original config state.
#
for archive in "${test_output}"/dist/test/backups/test-config-*.tar.gz; do
    tar -tzf "${archive}" \
        | grep -F "${test_output#/}/dist/test/config/service/state.txt" >/dev/null
done

#
# Reject a missing config directory without creating a backup destination.
#
if make --no-print-directory backup \
    CONFIG_PATH="${test_output}/missing-config" \
    CONFIG_BACKUP_PATH="${test_output}/missing-backups" \
    PRESET=test \
    >"${test_output}/backup-missing.out" 2>&1; then
    echo "Config backup helper accepted a missing config directory." >&2
    exit 1
fi

grep -F "No ${test_output}/missing-config directory found to archive." \
    "${test_output}/backup-missing.out" >/dev/null
test ! -e "${test_output}/missing-backups"

#
# Accept resolved credentials without echoing either value.
#
credential_output=$(printf '%s\n' 'PIA_USER=p7654321' 'PIA_PASS=not-a-real-secret' \
    | scripts/compose/check-pia-credentials.sh)
test -z "${credential_output}"

#
# Reject missing values.
#
if printf '%s\n' 'PIA_USER=' 'PIA_PASS=not-a-real-secret' \
    | scripts/compose/check-pia-credentials.sh >"${test_output}/missing.out" 2>&1; then
    echo "Credential helper accepted a missing PIA username." >&2
    exit 1
fi

#
# Confirm the diagnostic identifies the problem and corrective action.
#
grep -F "This deployment cannot start without valid PIA credentials." \
    "${test_output}/missing.out" >/dev/null
grep -F "Credential  PIA_USER" \
    "${test_output}/missing.out" >/dev/null
grep -F "Problem     Missing or still using a known example value." \
    "${test_output}/missing.out" >/dev/null
grep -F "Fix         Set PIA_USER in the active deployment's .env file, then rerun the requested Make target." \
    "${test_output}/missing.out" >/dev/null

#
# Keep redirected diagnostic output free from terminal escape sequences.
#
if LC_ALL=C grep "$(printf '\033')" "${test_output}/missing.out" >/dev/null; then
    echo "Credential helper emitted terminal colors into redirected output." >&2
    exit 1
fi

#
# Reject both known example password values.
#
for example_password in abc123 shiverMeTimbers123; do
    if printf '%s\n' 'PIA_USER=p7654321' "PIA_PASS=${example_password}" \
        | scripts/compose/check-pia-credentials.sh \
            >"${test_output}/placeholder-${example_password}.out" 2>&1; then
        echo "Credential helper accepted a known example PIA password." >&2
        exit 1
    fi

    grep -F "Credential  PIA_PASS" \
        "${test_output}/placeholder-${example_password}.out" >/dev/null
done

#
# Confirm the status helper delegates project selection to Docker Compose.
#
: >"${test_output}/compose.yml"
: >"${test_output}/stack.env"
COMPOSE_TEST_LOG="${test_output}/docker.log" \
    scripts/compose/ps.sh \
        --docker-bin "$(pwd)/test/stubs/compose-docker-stub.sh" \
        --env-file "${test_output}/stack.env" \
        --compose-file "${test_output}/compose.yml" \
        >"${test_output}/ps.out"

#
# Confirm the status helper invokes Docker Compose with the expected arguments.
#
grep -F -- "compose --env-file ${test_output}/stack.env --file ${test_output}/compose.yml ps --format" \
    "${test_output}/docker.log" >/dev/null

#
# Confirm the status helper returns the expected Compose output.
#
grep -F "test-idle-latest" "${test_output}/ps.out" >/dev/null
grep -F "test-gluetun-latest" "${test_output}/ps.out" >/dev/null
grep -F "test-service-latest" "${test_output}/ps.out" >/dev/null

#
# Collapse duplicate wildcard bindings and stack each distinct published port.
#
test "$(grep -c 'test-gluetun-latest' "${test_output}/ps.out")" -eq 1
grep -E '^[[:space:]]+8080->8080/tcp$' \
    "${test_output}/ps.out" >/dev/null
grep -E '^[[:space:]]+6881->6881/udp$' \
    "${test_output}/ps.out" >/dev/null
grep -F "6881->6881/tcp" "${test_output}/ps.out" >/dev/null
grep -F "9696->9696/tcp" \
    "${test_output}/ps.out" >/dev/null
if grep -F '[::]' "${test_output}/ps.out" >/dev/null; then
    echo "Compose status helper retained a duplicate IPv6 wildcard binding." >&2
    exit 1
fi

#
# Keep clean repository-only and protect every generated deployment.
#
NO_COLOR=1 make --dry-run clean-artifacts >"${test_output}/clean.out"
grep -F 'rm -rf .venv-zensical site .cache .ruff_cache .pytest_cache test/logs' \
    "${test_output}/clean.out" >/dev/null
grep -F -- "-path './dist'" "${test_output}/clean.out" >/dev/null
if grep -E '(^|[[:space:]])docker([[:space:]]|$)|rm -rf .*dist|rm -rf .*\.env|delete-config' \
    "${test_output}/clean.out" >/dev/null; then
    echo "The clean target includes deployment or Docker state." >&2
    exit 1
fi

#
# Reject free-form teardown overrides before any deployment command can run.
#
for options in '--volumes' '-v' '--timeout 30 --volumes' ''; do
    if make --dry-run down COMPOSE_DOWN_OPTIONS="${options}" \
        >"${test_output}/unsafe-down.out" 2>&1; then
        echo "Make accepted a free-form teardown override." >&2
        exit 1
    fi
    grep -F 'COMPOSE_DOWN_OPTIONS is not configurable' \
        "${test_output}/unsafe-down.out" >/dev/null
done

#
# Keep ordinary down volume- and image-preserving.
#
NO_COLOR=1 make --dry-run down \
    DOCKER_COMPOSE=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    >"${test_output}/down.out"
grep -F 'down --timeout "30" --remove-orphans' "${test_output}/down.out" >/dev/null
if grep -E 'down .*--volumes|down .*--rmi' "${test_output}/down.out" >/dev/null; then
    echo "The down target includes destructive volume or image options." >&2
    exit 1
fi

#
# Keep the standalone Watchtower pass one-shot and disposable.
#
NO_COLOR=1 make --dry-run watchtower-run-once \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    SELECTED_COMPOSE_SERVICES=watchtower \
    >"${test_output}/watchtower-run-once.out"
grep -F 'ps --quiet "watchtower"' \
    "${test_output}/watchtower-run-once.out" >/dev/null
grep -F 'pull "watchtower"' \
    "${test_output}/watchtower-run-once.out" >/dev/null
grep -F 'run --rm --no-deps "watchtower" --run-once' \
    "${test_output}/watchtower-run-once.out" >/dev/null

#
# Reject one-shot execution when the selected chart omits Watchtower.
#
if NO_COLOR=1 make --no-print-directory watchtower-run-once \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    SELECTED_COMPOSE_SERVICES=homepage \
    >"${test_output}/watchtower-missing.out" 2>&1; then
    echo "The one-shot target accepted a deployment without Watchtower." >&2
    exit 1
fi
grep -F 'The selected deployment does not include watchtower.' \
    "${test_output}/watchtower-missing.out" >/dev/null

#
# Keep Kometa Overlay Reset profile-gated, one-shot, and disposable.
#
NO_COLOR=1 make --dry-run kometa-overlay-reset \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    PROFILED_COMPOSE_SERVICES=overlay-reset \
    >"${test_output}/overlay-reset.out"
grep -F 'ps --quiet "overlay-reset"' \
    "${test_output}/overlay-reset.out" >/dev/null
grep -F 'pull "overlay-reset"' \
    "${test_output}/overlay-reset.out" >/dev/null
grep -F 'run --rm --no-deps "overlay-reset"' \
    "${test_output}/overlay-reset.out" >/dev/null

#
# Reject one-shot execution when the selected chart omits Overlay Reset.
#
if NO_COLOR=1 make --no-print-directory kometa-overlay-reset \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    PROFILED_COMPOSE_SERVICES=homepage \
    >"${test_output}/overlay-reset-missing.out" 2>&1; then
    echo "The one-shot target accepted a deployment without Overlay Reset." >&2
    exit 1
fi
grep -F 'The selected deployment does not include overlay-reset.' \
    "${test_output}/overlay-reset-missing.out" >/dev/null

#
# Keep Recyclarr preview-only by default and require an explicit sync target.
#
NO_COLOR=1 make --dry-run recyclarr-preview \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    PROFILED_COMPOSE_SERVICES=recyclarr \
    >"${test_output}/recyclarr-preview.out"
grep -F 'pull "recyclarr"' \
    "${test_output}/recyclarr-preview.out" >/dev/null
grep -F 'run --rm --no-deps "recyclarr" sync --preview' \
    "${test_output}/recyclarr-preview.out" >/dev/null

NO_COLOR=1 make --dry-run recyclarr-sync \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    PROFILED_COMPOSE_SERVICES=recyclarr \
    >"${test_output}/recyclarr-sync.out"
grep -F 'run --rm --no-deps "recyclarr" sync' \
    "${test_output}/recyclarr-sync.out" >/dev/null
if grep -F -- '--preview' "${test_output}/recyclarr-sync.out" >/dev/null; then
    echo "The Recyclarr sync target unexpectedly remained a preview." >&2
    exit 1
fi

#
# Reject Recyclarr execution when the selected chart omits the tool.
#
if NO_COLOR=1 make --no-print-directory recyclarr-preview \
    DOCKER_COMPOSE=true \
    DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    PROFILED_COMPOSE_SERVICES=homepage \
    >"${test_output}/recyclarr-missing.out" 2>&1; then
    echo "The preview target accepted a deployment without Recyclarr." >&2
    exit 1
fi
grep -F 'The selected deployment does not include recyclarr.' \
    "${test_output}/recyclarr-missing.out" >/dev/null

#
# Keep Plundarr and Maraudarr cleanup separate without deleting application config.
#
NO_COLOR=1 make --dry-run remove-stack \
    DOCKER_COMPOSE=true \
    ENV_FILE="${test_output}/stack.env" \
    COMPOSE_ENV_FILE="${test_output}/stack.env" \
    COMPOSE_FILE="${test_output}/compose.yml" \
    >"${test_output}/nuke.out"
test "$(grep -c '^scripts/compose/nuke.sh' "${test_output}/nuke.out")" -eq 2
grep -F -- '--project-name "maraudarr"' "${test_output}/nuke.out" >/dev/null
grep -F -- '--builder-name "plundarr-local"' "${test_output}/nuke.out" >/dev/null
test "$(grep -c 'make --no-print-directory clean-artifacts' "${test_output}/nuke.out")" -eq 1
test "$(grep -c 'make --no-print-directory restore-vpn-examples' "${test_output}/nuke.out")" -eq 0
if grep -E 'delete-config|restore-vpn-examples|rm -rf .*config/|rm -rf .*\.env|rm -rf .*backups|docker (system|image|volume|builder) prune|--all-inactive' \
    "${test_output}/nuke.out" >/dev/null; then
    echo "The nuke target crossed a protected cleanup boundary." >&2
    exit 1
fi

#
# Even with parallel Make, restoration waits for shutdown and stops on failure.
#
reset_fixture="${test_output}/reset"
mkdir -p "${reset_fixture}"
cat >"${reset_fixture}/Makefile" <<'MAKE'
fixture-down:
	@sleep 1
	@test "$(RESET_FIXTURE_FAIL)" != yes
	@printf "%s\n" "example WireGuard configuration" >"$(PRIVATEERR_EXAMPLE_WG_CONFIG)"
	@printf "%s\n" "example PIA metadata" >"$(PRIVATEERR_EXAMPLE_METADATA)"
MAKE

make --no-print-directory -j4 -f Makefile -f "${reset_fixture}/Makefile" \
    reset-test-stack DOWN=fixture-down \
    DOCKER_COMPOSE=true DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" COMPOSE_FILE="${test_output}/compose.yml" \
    PRIVATEERR_EXAMPLE_WG_CONFIG="${reset_fixture}/example-wg.conf" \
    PRIVATEERR_EXAMPLE_METADATA="${reset_fixture}/example-metadata.env" \
    PRIVATEERR_GENERATED_WG_CONFIG="${reset_fixture}/saved/wg.conf" \
    PRIVATEERR_GENERATED_METADATA="${reset_fixture}/saved/metadata.env" \
    >"${reset_fixture}/success.out" 2>&1 || {
    cat "${reset_fixture}/success.out" >&2
    exit 1
}
cmp "${reset_fixture}/example-wg.conf" "${reset_fixture}/saved/wg.conf"
cmp "${reset_fixture}/example-metadata.env" "${reset_fixture}/saved/metadata.env"

printf '%s\n' 'keep WireGuard configuration' >"${reset_fixture}/saved/wg.conf"
printf '%s\n' 'keep PIA metadata' >"${reset_fixture}/saved/metadata.env"
cp "${reset_fixture}/saved/wg.conf" "${reset_fixture}/expected-wg.conf"
cp "${reset_fixture}/saved/metadata.env" "${reset_fixture}/expected-metadata.env"

if make --no-print-directory -j4 -f Makefile -f "${reset_fixture}/Makefile" \
    reset-test-stack DOWN=fixture-down RESET_FIXTURE_FAIL=yes \
    DOCKER_COMPOSE=true DEPENDENCIES=true \
    ENV_FILE="${test_output}/stack.env" COMPOSE_FILE="${test_output}/compose.yml" \
    PRIVATEERR_EXAMPLE_WG_CONFIG="${reset_fixture}/example-wg.conf" \
    PRIVATEERR_EXAMPLE_METADATA="${reset_fixture}/example-metadata.env" \
    PRIVATEERR_GENERATED_WG_CONFIG="${reset_fixture}/saved/wg.conf" \
    PRIVATEERR_GENERATED_METADATA="${reset_fixture}/saved/metadata.env" \
    >"${reset_fixture}/failure.out" 2>&1; then
    echo "Test reset ignored a failed shutdown." >&2
    exit 1
fi

cmp "${reset_fixture}/expected-wg.conf" "${reset_fixture}/saved/wg.conf"
cmp "${reset_fixture}/expected-metadata.env" "${reset_fixture}/saved/metadata.env"

#
# Exercise the real stack-test targets with controlled writers and no Docker access.
#
stack_fixture="${test_output}/stack-lifecycle"
stack_real_cp=$(command -v cp)
mkdir -p "${stack_fixture}/bin"
cat >"${stack_fixture}/compose.sh" <<'SH'
#!/bin/sh
set -eu
case "$1" in
    down)
        count=0

        if [ -f "${STACK_FIXTURE_DIR}/down-count" ]; then
            count=$(cat "${STACK_FIXTURE_DIR}/down-count")
        fi

        count=$((count + 1))
        printf '%s\n' "${count}" >"${STACK_FIXTURE_DIR}/down-count"
        printf '%s\n' down >>"${STACK_FIXTURE_DIR}/events"

        if [ "${STACK_FIXTURE_FAIL_DOWN}" = "${count}" ]; then
            echo 'Controlled shutdown failure.' >&2
            exit 19
        fi

        rm -f "${STACK_FIXTURE_DIR}/running"
        ;;
    up)
        printf '%s\n' up >>"${STACK_FIXTURE_DIR}/events"
        printf '%s\n' 'generated WireGuard configuration' >"${STACK_FIXTURE_DIR}/saved/wg.conf"
        printf '%s\n' 'generated PIA metadata' >"${STACK_FIXTURE_DIR}/saved/metadata.env"
        touch "${STACK_FIXTURE_DIR}/running"
        test "${STACK_FIXTURE_FAIL_STAGE}" != up
        ;;
    ps|logs)
        printf '%s\n' "$1" >>"${STACK_FIXTURE_DIR}/events"
        ;;
    *)
        echo "Unexpected fixture Compose operation: $1" >&2
        exit 1
        ;;
esac
SH
cat >"${stack_fixture}/stage.sh" <<'SH'
#!/bin/sh
set -eu
printf '%s\n' "$1" >>"${STACK_FIXTURE_DIR}/events"
test "${STACK_FIXTURE_FAIL_STAGE}" != "$1"
SH
cat >"${stack_fixture}/bin/cp" <<'SH'
#!/bin/sh
set -eu

# A running marker represents a supervisor that could still write the VPN files.
if [ -e "${STACK_FIXTURE_DIR}/running" ]; then
    touch "${STACK_FIXTURE_DIR}/unsafe-restore"
    echo 'Attempted to restore examples while a test writer was running.' >&2
    exit 23
fi

copy_count=0

if [ -f "${STACK_FIXTURE_DIR}/copy-count" ]; then
    copy_count=$(cat "${STACK_FIXTURE_DIR}/copy-count")
fi

copy_count=$((copy_count + 1))
printf '%s\n' "${copy_count}" >"${STACK_FIXTURE_DIR}/copy-count"

if [ "${STACK_FIXTURE_FAIL_COPY}" = "${copy_count}" ]; then
    echo 'Controlled example restoration failure.' >&2
    exit 29
fi

printf '%s\n' restore >>"${STACK_FIXTURE_DIR}/events"
exec "${STACK_FIXTURE_REAL_CP}" "$@"
SH
chmod +x "${stack_fixture}/bin/cp"

#
# run_stack_case: Execute a stack-test lifecycle scenario in isolated files.
#
# Parameters: $1 - Scenario name.
#             $2 - Stage that fails, or none.
#             $3 - Shutdown invocation that fails, or 0.
#             $4 - Make target; defaults to test-stack.
#             $5 - Example copy invocation that fails; defaults to 0.
#
# Returns: 0 after recording Make's status; fails on an unsafe restoration attempt.
#
run_stack_case() {
    stack_case="${stack_fixture}/$1"
    mkdir -p "${stack_case}/saved"
    printf '%s\n' 'original WireGuard configuration' >"${stack_case}/saved/wg.conf"
    printf '%s\n' 'original PIA metadata' >"${stack_case}/saved/metadata.env"
    printf '%s\n' 'example WireGuard configuration' >"${stack_case}/example-wg.conf"
    printf '%s\n' 'example PIA metadata' >"${stack_case}/example-metadata.env"
    touch "${stack_case}/running"

    if STACK_FIXTURE_DIR="${stack_case}" \
        STACK_FIXTURE_FAIL_STAGE="$2" STACK_FIXTURE_FAIL_DOWN="$3" \
        STACK_FIXTURE_FAIL_COPY="${5:-0}" \
        STACK_FIXTURE_REAL_CP="${stack_real_cp}" \
        PATH="${stack_fixture}/bin:${PATH}" NO_COLOR=1 \
        make --no-print-directory -j4 "${4:-test-stack}" \
            BUILD_DEPENDS= CHECK_ENV= CHECK_RENDERED= CHECK_PIA= \
            SELECTED_COMPOSE_SERVICES='privateerr gluetun qbittorrent' \
            PLUNDARR_COMPOSE="sh '${stack_fixture}/compose.sh'" \
            PLUNDARR_STACK_WAIT_CMD="sh '${stack_fixture}/stage.sh' wait" \
            PLUNDARR_VPN_TEST_CMD="sh '${stack_fixture}/stage.sh' vpn" \
            PRIVATEERR_EXAMPLE_WG_CONFIG="${stack_case}/example-wg.conf" \
            PRIVATEERR_EXAMPLE_METADATA="${stack_case}/example-metadata.env" \
            PRIVATEERR_GENERATED_WG_CONFIG="${stack_case}/saved/wg.conf" \
            PRIVATEERR_GENERATED_METADATA="${stack_case}/saved/metadata.env" \
            >"${stack_case}/output" 2>&1; then
        printf '%s\n' 0 >"${stack_case}/status"
    else
        printf '%s\n' "$?" >"${stack_case}/status"
    fi

    # A failing Make invocation must not hide an attempted concurrent write.
    if [ -e "${stack_case}/unsafe-restore" ]; then
        cat "${stack_case}/output" >&2
        return 1
    fi
}

# Successful tests retain the running stack and its generated configuration.
run_stack_case success none 0
test "$(cat "${stack_case}/status")" -eq 0
test -f "${stack_case}/running"
test "$(cat "${stack_case}/down-count")" -eq 1
grep -Fx 'generated WireGuard configuration' "${stack_case}/saved/wg.conf" >/dev/null
grep -Fx 'generated PIA metadata' "${stack_case}/saved/metadata.env" >/dev/null

# Every test-stage failure must stop the writer before restoring examples.
for failure_stage in up wait vpn; do
    run_stack_case "${failure_stage}" "${failure_stage}" 0
    test "$(cat "${stack_case}/status")" -ne 0
    test ! -e "${stack_case}/running"
    test "$(cat "${stack_case}/down-count")" -eq 2
    cmp "${stack_case}/example-wg.conf" "${stack_case}/saved/wg.conf"
    cmp "${stack_case}/example-metadata.env" "${stack_case}/saved/metadata.env"
done

# A failed cleanup leaves generated files intact and supplies a recovery action.
run_stack_case shutdown wait 2
test "$(cat "${stack_case}/status")" -ne 0
test -f "${stack_case}/running"
grep -Fx 'generated WireGuard configuration' "${stack_case}/saved/wg.conf" >/dev/null
grep -Fx 'generated PIA metadata' "${stack_case}/saved/metadata.env" >/dev/null
grep -F 'generated VPN files have been preserved.' "${stack_case}/output" >/dev/null
grep -F 'make reset-test-stack PRESET=plundarr.' "${stack_case}/output" >/dev/null

# A failed initial shutdown must not reset files or start another test writer.
run_stack_case preparation none 1
test "$(cat "${stack_case}/status")" -ne 0
test -f "${stack_case}/running"
grep -Fx 'original WireGuard configuration' "${stack_case}/saved/wg.conf" >/dev/null
grep -Fx 'original PIA metadata' "${stack_case}/saved/metadata.env" >/dev/null
grep -F 'Correct shutdown or example-file errors before retrying.' "${stack_case}/output" >/dev/null

# Focused e2e tests restore examples after a passing or failing test has stopped.
for failure_stage in none up vpn; do
    run_stack_case "e2e-${failure_stage}" "${failure_stage}" 0 test-e2e

    if [ "${failure_stage}" = none ]; then
        test "$(cat "${stack_case}/status")" -eq 0
    else
        test "$(cat "${stack_case}/status")" -ne 0
    fi

    test ! -e "${stack_case}/running"
    test "$(cat "${stack_case}/down-count")" -eq 2
    cmp "${stack_case}/example-wg.conf" "${stack_case}/saved/wg.conf"
    cmp "${stack_case}/example-metadata.env" "${stack_case}/saved/metadata.env"
done

# A failed e2e shutdown fails even after passing validation and keeps the live pair.
for failure_stage in none vpn; do
    run_stack_case "e2e-shutdown-${failure_stage}" "${failure_stage}" 2 test-e2e
    test "$(cat "${stack_case}/status")" -ne 0
    test -f "${stack_case}/running"
    grep -Fx 'generated WireGuard configuration' "${stack_case}/saved/wg.conf" >/dev/null
    grep -Fx 'generated PIA metadata' "${stack_case}/saved/metadata.env" >/dev/null
    grep -F 'generated VPN files have been preserved.' "${stack_case}/output" >/dev/null
    grep -F 'make reset-test-stack PRESET=plundarr.' "${stack_case}/output" >/dev/null
done

# Initial shutdown and final copy failures must both reject the e2e run.
run_stack_case e2e-preparation none 1 test-e2e
test "$(cat "${stack_case}/status")" -ne 0
test -f "${stack_case}/running"
grep -Fx 'original WireGuard configuration' "${stack_case}/saved/wg.conf" >/dev/null
grep -Fx 'original PIA metadata' "${stack_case}/saved/metadata.env" >/dev/null

run_stack_case e2e-restoration none 0 test-e2e 3
test "$(cat "${stack_case}/status")" -ne 0
test ! -e "${stack_case}/running"
grep -F 'Controlled example restoration failure.' "${stack_case}/output" >/dev/null

#
# Give Maraudarr an explicit Compose identity and repository-owned builder.
#
NO_COLOR=1 make --dry-run build \
    DOCKER_COMPOSE=true \
    DOCKER_BUILDX=true \
    >"${test_output}/build.out"
grep -F 'BUILDX_BUILDER="plundarr-local"' "${test_output}/build.out" |
    grep -F 'true --project-name "maraudarr"' |
    grep -F -- '--file "docker-compose.maraudarr.yml" --file "docker-compose.maraudarr.build.yml" build' >/dev/null

#
# Record each Buildx create argument to verify default and per-account worker settings.
#
builder_home="${test_output}/build account"
builder_config="${builder_home}/.config/plundarr/buildkitd.toml"
mkdir -p "${builder_home}/.config/plundarr"
cat >"${test_output}/buildx" <<'STUB'
#!/bin/sh
case "$1" in
    inspect) test -f "$HOME/builder-exists" ;;
    create) printf '%s\n' "$@" > "$HOME/create.args" ;;
    *) exit 1 ;;
esac
STUB

#
# check_builder_creation: Run only the builder recipe with an isolated home and Docker stub.
#
# Parameters: None.
#
# Returns: The status of the Make recipe.
#
check_builder_creation() {
    env HOME="${builder_home}" make --no-print-directory ensure-buildx-builder \
        BUILD_DEPENDS= DOCKER_COMPOSE=true DOCKER_BUILDX="sh \"$test_output/buildx\""
}

printf '%s\n' create --name plundarr-local --driver docker-container >"${test_output}/expected.args"
check_builder_creation
cmp "${test_output}/expected.args" "${builder_home}/create.args"

printf '%s\n' '[worker.oci]' 'max-parallelism = 1' >"${builder_config}"
printf '%s\n' --buildkitd-config "${builder_config}" >>"${test_output}/expected.args"
check_builder_creation
cmp "${test_output}/expected.args" "${builder_home}/create.args"

#
# An existing builder must survive config edits until its owner explicitly recreates it.
#
touch "${builder_home}/builder-exists"
rm "${builder_home}/create.args"
check_builder_creation
test ! -e "${builder_home}/create.args"

#
# Keep target groups and framed dependency comments reviewable.
#
common_targets=$(awk '
    /^COMMON_TARGETS=/ { active = 1 }
    active && match($0, /\$\([A-Z0-9_]+\)/) {
        if (targets != "") {
            targets = targets " "
        }
        targets = targets substr($0, RSTART + 2, RLENGTH - 3)
    }
    active && $0 !~ /\\$/ {
        print targets
        exit
    }
' Makefile)
test "${common_targets}" = "BUILD_DEPENDS CHECK_ENV CHECK_PIA ENSURE_BUILDX_BUILDER ALL UP WATCHTOWER_RUN_ONCE KOMETA_OVERLAY_RESET RECYCLARR_PREVIEW RECYCLARR_SYNC DOWN PS LOGS CONFIG ENV PRINT_CONFIG PRINT_ENV BUILD BUILD_PLATFORMS CONFIGURE_BUILDER INSTALL_BUILDX TEST TEST_MAKE_HELPERS TEST_WORKFLOWS TEST_E2E BACKUP RESTORE_VPN_EXAMPLES RESET_TEST_STACK CLEAN_ARTIFACTS REMOVE_STACK HELP"
common_recipe_order=$(awk '
    /^\$\([A-Z0-9_]+\)(:| )/ {
        target = $0
        sub(/^\$\(/, "", target)
        sub(/\).*/, "", target)
        if (targets != "") {
            targets = targets " "
        }
        targets = targets target
        if (target == "HELP") {
            print targets
            exit
        }
    }
' Makefile)
test "${common_recipe_order}" = "${common_targets}"
project_targets=$(awk '
    /^PROJECT_TARGETS=/ { active = 1 }
    active && match($0, /\$\([A-Z0-9_]+\)/) {
        if (targets != "") {
            targets = targets " "
        }
        targets = targets substr($0, RSTART + 2, RLENGTH - 3)
    }
    active && $0 !~ /\\$/ {
        print targets
        exit
    }
' Makefile)
project_recipe_order=$(awk -v project_targets=" ${project_targets} " '
    /^\$\([A-Z0-9_]+\)(:| )/ {
        target = $0
        sub(/^\$\(/, "", target)
        sub(/\).*/, "", target)
        if (index(project_targets, " " target " ") == 0) {
            next
        }
        if (targets != "") {
            targets = targets " "
        }
        targets = targets target
    }
    END { print targets }
' Makefile)
test "${project_recipe_order}" = "${project_targets}"
grep -F ".DEFAULT_GOAL := \$(HELP)" Makefile >/dev/null
for target_group in COMMON_TARGETS PROJECT_TARGETS INTERNAL_TARGETS; do
    grep -F "${target_group}=" Makefile >/dev/null
done

missing_dependency_comments=$(awk '
    /^# \$\(/ { target = $0; dependencies = 0; active = 1; next }
    active && /^# Dependencies/ { dependencies = 1 }
    active && /^\$\(/ {
        if (!dependencies) {
            print target
        }
        active = 0
    }
' Makefile)
test -z "${missing_dependency_comments}"

#
# Resolve browser URLs with qBittorrent's actual listener, including preset and operator ports.
# Dry-run the recipe so the test cannot open a real browser or contact Docker.
#
for webui_port in 8080 18080 38080 48080; do
    COMPOSE_TEST_LOG="${test_output}/open-compose.log" \
    COMPOSE_TEST_WEBUI_PORT="${webui_port}" \
        make --no-print-directory --dry-run open \
            BUILD_DEPENDS= CHECK_ENV= CHECK_RENDERED= \
            SELECTED_COMPOSE_SERVICES=qbittorrent DIRECT_WEB_PORTS= \
            PLUNDARR_COMPOSE="sh test/stubs/compose-docker-stub.sh compose" \
            >"${test_output}/open.actual"
    grep -F "port gluetun ${webui_port}" "${test_output}/open.actual" >/dev/null

    if grep -F 'IGNORED_LABEL' "${test_output}/open.actual" >/dev/null; then
        echo "Browser helper leaked unrelated Compose environment output." >&2
        exit 1
    fi
done

# Check the other download clients against their generated container listeners.
for downloader in sabnzbd:8085 nzbget:6789; do
    make --no-print-directory --dry-run open \
        BUILD_DEPENDS= CHECK_ENV= CHECK_RENDERED= \
        SELECTED_COMPOSE_SERVICES="${downloader%:*}" DIRECT_WEB_PORTS= \
        >"${test_output}/open.actual"
    grep -F "port gluetun ${downloader#*:}" "${test_output}/open.actual" >/dev/null
done

#
# Report success.
#
# Keep workstation ownership out of the public terminal recording.
sh test/helpers/test-demo-ls.sh
sh test/helpers/test-synology-buildx.sh
sh test/helpers/test-configure-builder.sh

echo "Make helper tests passed."
