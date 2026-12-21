#!/bin/sh

#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test-maraudarr-matrix.sh: Generate and validate representative Maraudarr
#                           voyages without starting service containers.
#
# Usage: test/generator/test-maraudarr-matrix.sh
#

#
# Fail on errors and unset variables.
#
set -eu

#
# Default test settings. MARAUDARR_TEST_OUTPUT can move generated charts to a
# different temporary harbor when the default path is unavailable.
#
PYTHON_BIN=${PYTHON_BIN:-python3}
REPOSITORY_ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
TEST_ROOT=${MARAUDARR_TEST_OUTPUT:-/tmp/maraudarr-matrix}

#
# run_case: Generate one voyage and validate its final deployment pair.
#
# Parameters: $1 - Case name.
#             $@ - Remaining arguments are Maraudarr build options.
#
# Returns: 0 when generation and Docker Compose validation succeed.
#
run_case() {
    case_name=$1
    shift
    case_output="${TEST_ROOT}/${case_name}"

    # Remove any previous test output and generate a fresh voyage.
    rm -rf "${case_output}"
    PYTHONDONTWRITEBYTECODE=1 \
        PYTHONPATH="${REPOSITORY_ROOT}/docker/src" \
        MARAUDARR_CATALOG_ROOT="${REPOSITORY_ROOT}/docker" \
        "${PYTHON_BIN}" -m maraudarr \
        --plain \
        build \
        --output "${case_output}" \
        "$@"

    # Validate the generated Compose chart and its environment file.
    docker compose \
        --env-file "${case_output}/.env" \
        --file "${case_output}/docker-compose.yml" \
        config \
        --quiet

    # Validate the generated example.env and config/README.md files.
    test -f "${case_output}/config/README.md"
}

#
# run_distribution_case: Generate one normal preset beneath a distribution root.
#
# Parameters: $1 - Preset name.
#             $@ - Remaining arguments are Maraudarr build options.
#
# Returns: 0 when generation and Docker Compose validation succeed.
#
run_distribution_case() {
    preset=$1
    shift
    preset_output="${TEST_ROOT}/dist/${preset}"

    # Remove any previous test output and generate a fresh voyage.
    PYTHONDONTWRITEBYTECODE=1 \
        PYTHONPATH="${REPOSITORY_ROOT}/docker/src" \
        MARAUDARR_CATALOG_ROOT="${REPOSITORY_ROOT}/docker" \
        "${PYTHON_BIN}" -m maraudarr \
        --plain \
        build \
        --output-root "${TEST_ROOT}/dist" \
        --preset "${preset}" \
        "$@"

    # Validate the generated Compose chart and its environment file.
    docker compose \
        --env-file "${preset_output}/.env" \
        --file "${preset_output}/docker-compose.yml" \
        config \
        --quiet

    # Validate the generated example.env and config/README.md files.
    test -f "${preset_output}/example.env"
    test -f "${preset_output}/config/README.md"
}

#
# Remove any previous test output and create a fresh temporary harbor.
#
rm -rf "${TEST_ROOT}/dist"

#
# Run every preset beneath the Maraudarr distribution root.
#
run_distribution_case plundarr
run_distribution_case boudoirr
run_distribution_case jellyfin
run_distribution_case plex
run_distribution_case calibre-web-automated
run_distribution_case duplex
run_distribution_case watchtower
run_distribution_case portainer
run_distribution_case custom --add homepage

# Resolve the declared project name from preset defaults and operator overrides without starting services.
for preset in plundarr boudoirr jellyfin plex calibre-web-automated duplex watchtower portainer custom; do
    docker compose \
        --env-file "${TEST_ROOT}/dist/${preset}/.env" \
        --file "${TEST_ROOT}/dist/${preset}/docker-compose.yml" \
        config --format json | "${PYTHON_BIN}" -c '
import json
import sys

assert json.load(sys.stdin)["name"] == sys.argv[1], "Compose lost the preset project name"
' "${preset}"
done

COMPOSE_PROJECT_NAME=operator-project-name \
    docker compose \
    --env-file "${TEST_ROOT}/dist/boudoirr/.env" \
    --file "${TEST_ROOT}/dist/boudoirr/docker-compose.yml" \
    config --format json | "${PYTHON_BIN}" -c '
import json
import sys

assert json.load(sys.stdin)["name"] == "operator-project-name", "Compose ignored the operator project name"
'

#
# Default Plundarr voyage with qBittorrent.
#
run_case plundarr --preset plundarr

#
# Resolve nondefault identities through real Compose merges so a service-level
# environment block cannot silently drop the inherited user, group, or umask.
#
DEFAULT_PUID=12345 DEFAULT_PGID=23456 DEFAULT_UMASK=027 QBITTORRENT_WEBUI_PORT=18080 \
    docker compose \
    --env-file "${TEST_ROOT}/plundarr/.env" \
    --file "${TEST_ROOT}/plundarr/docker-compose.yml" \
    config --format json | "${PYTHON_BIN}" -c '
import json
import sys

configuration = json.load(sys.stdin)
environment = configuration["services"]["qbittorrent"]["environment"]
expected = {"PUID": "12345", "PGID": "23456", "UMASK": "027", "WEBUI_PORT": "18080"}
actual = {key: environment.get(key) for key in expected}
assert actual == expected, f"qBittorrent environment lost configured settings: {actual}"
'

#
# Compose environment inspection must accept valid .env values that are not
# valid shell syntax. This catches accidental attempts to source the file.
#
plundarr_env="${TEST_ROOT}/plundarr/.env"
sed \
    "s|^HOMEPAGE_VAR_TITLE=.*|HOMEPAGE_VAR_TITLE=\"\${HOMEPAGE_VAR_TITLE:-Scott's NAS}\"|" \
    "${plundarr_env}" > "${plundarr_env}.tmp"
mv "${plundarr_env}.tmp" "${plundarr_env}"
make \
    --directory "${REPOSITORY_ROOT}" \
    --no-print-directory \
    env \
    ENV_FILE="${plundarr_env}" \
    COMPOSE_FILE="${TEST_ROOT}/plundarr/docker-compose.yml" \
    >/dev/null

#
# Usenet-only Plundarr voyage.
#
run_case usenet \
    --preset plundarr \
    --remove qbittorrent,cleanuparr \
    --add sabnzbd

#
# NZBGet-only Usenet voyage verifies the alternative downloader and VPN port.
#
run_case nzbget-usenet \
    --preset plundarr \
    --remove qbittorrent,cleanuparr \
    --add nzbget

#
# Public optional-service combination most users are likely to chart.
#
run_case full \
    --preset plundarr \
    --add apprise,jellyfin,sabnzbd,sonarr-anime

# Opt-in music automation and quality synchronization share the Plundarr chart.
run_case music-and-quality-automation \
    --preset plundarr \
    --add lidarr,recyclarr

#
# Containerized Plex voyage verifies the alternative media server chart.
#
run_case plex \
    --preset plundarr \
    --add plex

#
# Focused standalone media-server voyages.
#
run_case standalone-jellyfin --preset jellyfin
run_case jellyfin-vue --preset jellyfin --add jellyfin-vue,homepage
run_case external-jellyfin-vue --preset custom --add jellyfin-vue,homepage
run_case standalone-plex --preset plex
run_case standalone-calibre-web-automated --preset calibre-web-automated
run_case standalone-watchtower --preset watchtower
run_case standalone-portainer --preset portainer
run_case plundarr-with-portainer --preset plundarr --add portainer

#
# Calibre-Web Automated remains removable from the default Plundarr voyage.
#
run_case plundarr-without-calibre-web-automated \
    --preset plundarr \
    --remove calibre-web-automated

#
# Duplex includes removable companions; its recovery tool is opt-in.
#
run_case duplex --preset duplex
run_case custom-themerr --preset custom --add themerr,homepage
run_case jellyfin-with-themerr --preset jellyfin --add themerr
run_case duplex-with-overlay-reset --preset duplex --add overlay-reset
run_case duplex-core \
    --preset duplex \
    --remove pattrmm,notifiarr

#
# Default Boudoirr voyage with removable Velvarr, Jellyfin, and Stash companions.
#
run_case boudoirr --preset boudoirr
run_case boudoirr-vue --preset boudoirr --add jellyfin-vue,homepage
run_case boudoirr-external-vue --preset boudoirr --remove jellyfin --add jellyfin-vue,homepage

#
# The optional second Whisparr has independent state and conditional Homepage settings.
#
run_case boudoirr-whisparr-alt --preset boudoirr --add whisparr-alt,homepage
# Resolve both default images and an independent Alt override using the same two services.
for variant in defaults custom-alt; do
    case "${variant}" in
        defaults) set -- docker compose ;;
        custom-alt) set -- env WHISPARR_ALT_IMAGE=ghcr.io/hotio/whisparr WHISPARR_ALT_TAG=v3 docker compose ;;
    esac
    "$@" --project-directory "${TEST_ROOT}/boudoirr-whisparr-alt" config --format json | "${PYTHON_BIN}" -c '
import json
import os
import sys

services = json.load(sys.stdin)["services"]
assert {name for name in services if name.startswith("whisparr")} == {"whisparr", "whisparr-alt"}
for name in ("whisparr", "whisparr-alt"):
    service = services[name]
    expected = "ghcr.io/whisparr/whisparr:v5-develop"
    if name == "whisparr-alt" and sys.argv[1] == "custom-alt":
        expected = "ghcr.io/hotio/whisparr:v3"
    assert service["image"] == expected
    config = next(mount for mount in service["volumes"] if mount["target"] == "/config")
    assert os.path.basename(config["source"]) == name
' "${variant}"
done

run_case whisparr-alt --preset custom --add whisparr-alt,homepage

#
# Boudoirr supports Usenet-only and combined downloader choices.
#
run_case boudoirr-usenet \
    --preset boudoirr \
    --remove qbittorrent,cleanuparr \
    --add sabnzbd
run_case boudoirr-addons \
    --preset boudoirr \
    --add sabnzbd

#
# Boudoirr can remove its default Jellyfin server or replace it with Plex.
#
run_case boudoirr-without-jellyfin --preset boudoirr --remove jellyfin
run_case boudoirr-plex \
    --preset boudoirr \
    --remove jellyfin \
    --add plex

#
# Exercise Velvarr alone, the private alternative, and both request apps together.
#
run_case boudoirr-cruisarr --preset boudoirr --add cruisarr,homepage --remove velvarr
run_case boudoirr-both-requests --preset boudoirr --add cruisarr,homepage
run_case boudoirr-without-companions --preset boudoirr --remove velvarr,jellyfin,stash

# Stash is independent of the other companions and can accompany an external Jellyfin.
run_case boudoirr-without-stash --preset boudoirr --remove stash --add homepage
run_case boudoirr-stash-only-companion --preset boudoirr --remove velvarr,jellyfin --add homepage
run_case custom-stash --preset custom --add stash,homepage
run_case plundarr-stash --preset plundarr --add stash
run_case jellyfin-stash --preset jellyfin --add stash

# Resolve the writable child mounts without widening access to Whisparr-managed media.
for preset in boudoirr plundarr-stash jellyfin-stash custom-stash; do
    docker compose \
        --env-file "${TEST_ROOT}/${preset}/.env" \
        --file "${TEST_ROOT}/${preset}/docker-compose.yml" \
        config --format json | "${PYTHON_BIN}" -c '
import json
import sys

service = json.load(sys.stdin)["services"]["stash"]
mounts = {mount["target"]: mount for mount in service["volumes"]}
shared = mounts["/data"]
creators = mounts["/data/scenes/creators"]
recycle = mounts["/data/recycle/stash"]
assert shared["read_only"] is True, "Shared media must remain read-only"
assert creators.get("read_only", False) is False, "Creator organization requires write access"
assert creators["source"] == shared["source"] + "/scenes/creators"
assert creators["bind"]["create_host_path"] is False, "Missing creator media must fail startup"
assert recycle.get("read_only", False) is False, "Recycling requires write access"
assert recycle["source"] == shared["source"] + "/recycle/stash"
assert recycle.get("bind", {}).get("create_host_path", True) is True, "Missing recycling directory must be created"
assert {path for path in mounts if path.startswith("/data/")} == {
    "/data/scenes/creators", "/data/recycle/stash"
}
'
done

run_case custom-cruisarr \
    --preset custom \
    --add cruisarr,homepage

# Resolve security merges and application settings through real Compose without starting services.
DEFAULT_PUID=12345 DEFAULT_PGID=23456 CRUISARR_WHISPARR_LIBRARY_LIMIT_MIB=128 \
    docker compose \
    --env-file "${TEST_ROOT}/custom-cruisarr/.env" \
    --file "${TEST_ROOT}/custom-cruisarr/docker-compose.yml" \
    config --format json | "${PYTHON_BIN}" -c '
import json
import sys

service = json.load(sys.stdin)["services"]["cruisarr"]
assert service["user"] == "12345:23456", "Cruisarr must use the configured host identity"
assert service["read_only"] is True
assert service["cap_drop"] == ["ALL"]
assert "no-new-privileges:true" in service["security_opt"]
assert service["labels"]["com.centurylinklabs.watchtower.enable"] == "false"
assert service["image"] == "ghcr.io/scottgigawatt/cruisarr:latest"
assert service["environment"]["CRUISARR_DATA_DIR"] == "/data"
assert service["environment"]["CRUISARR_WHISPARR_LIBRARY_LIMIT_MIB"] == "128"
assert service["environment"]["CRUISARR_UPDATE_CHECK"] == "0"
assert "/api/status" in service["healthcheck"]["test"][-1]
assert service["ports"][0]["target"] == 6699
assert service["ports"][0]["published"] == "36699"
assert service["volumes"][0]["target"] == "/data"
'

#
# Minimal custom voyage used to catch stale Homepage assumptions.
#
run_case custom-homepage \
    --preset custom \
    --add homepage

#
# VPN recovery follows resolved dependencies; standalone Privateerr remains generation-only.
#
run_case custom-vpn --preset custom --add gluetun
run_case custom-privateerr --preset custom --add privateerr
run_case jellyfin-with-vpn --preset jellyfin --add gluetun

#
# Check what Compose actually runs, including fresh custom deployments. Operator
# overrides must not hide a missing image digest in either generated environment.
#
(
    unset GLUETUN_TAG GLUETUN_IMAGE_PIN
    export PYTHONDONTWRITEBYTECODE=1
    export PYTHONPATH="${REPOSITORY_ROOT}/.github/scripts"

    expected=$("${PYTHON_BIN}" -c '
import sys
from check_gluetun_pin import plundarr_pin

print("qmcgaw/gluetun:" + plundarr_pin(sys.stdin.read()))
' < "${REPOSITORY_ROOT}/docker/services/gluetun/environment.env")

    for project in dist/plundarr dist/boudoirr custom-vpn; do
        for environment in .env example.env; do
            images=$(docker compose \
                --env-file "${TEST_ROOT}/${project}/${environment}" \
                --file "${TEST_ROOT}/${project}/docker-compose.yml" \
                config --images gluetun)

            if ! printf '%s\n' "${images}" | grep -Fxq "${expected}"; then
                printf '%s\n' "${project}/${environment} does not resolve to the reviewed Gluetun image." >&2
                exit 1
            fi
        done
    done
)

# Monitoring dependencies and optional alternatives remain independently selectable.
run_case tracearr --preset custom --add tracearr,homepage
run_case plundarr-without-tracearr --preset plundarr --remove tracearr
run_case duplex-monitoring --preset duplex --add tracearr,tautulli,homepage

#
# The audiobook server and torrent archive extractor use independent settings.
#
run_case optional-media-tools --preset custom --add audiobookshelf,unpackerr,homepage

# Use disposable LAN, port, and proxy overrides to exercise the browser links.
homepage_fixture="${TEST_ROOT}/optional-media-tools"
sed \
    -e 's/^HOMEPAGE_LAN_HOST=.*/HOMEPAGE_LAN_HOST="nas.lan"/' \
    -e 's/^AUDIOBOOKSHELF_WEBUI_PORT=.*/AUDIOBOOKSHELF_WEBUI_PORT="41234"/' \
    -e 's/^AUDIOBOOKSHELF_INTERNAL_PORT=.*/AUDIOBOOKSHELF_INTERNAL_PORT="8181"/' \
    -e 's|^HOMEPAGE_VAR_WIKI_HREF=.*|HOMEPAGE_VAR_WIKI_HREF="https://wiki.example.org"|' \
    "${homepage_fixture}/.env" > "${homepage_fixture}/.env.tmp"
mv "${homepage_fixture}/.env.tmp" "${homepage_fixture}/.env"

# Compare the links that Homepage receives with the ports Compose publishes.
docker compose --project-directory "${homepage_fixture}" config --format json | "${PYTHON_BIN}" -c '
import json
import sys

services = json.load(sys.stdin)["services"]
homepage = services["homepage"]["environment"]
audiobookshelf = services["audiobookshelf"]
assert homepage["HOMEPAGE_VAR_AUDIOBOOKSHELF_HREF"] == "http://nas.lan:41234"
assert audiobookshelf["ports"][0]["published"] == "41234"
assert audiobookshelf["ports"][0]["target"] == 8181
assert audiobookshelf["environment"]["PORT"] == "8181"
assert audiobookshelf["healthcheck"]["test"][-1] == "http://127.0.0.1:8181/ping"
assert homepage["HOMEPAGE_VAR_UNPACKERR_HREF"] == "http://nas.lan:35656"
assert services["unpackerr"]["ports"][0]["published"] == "35656"
assert homepage["HOMEPAGE_EXTERNAL_URL"] == "http://nas.lan:33000"
assert homepage["HOMEPAGE_ALLOWED_HOSTS"] == "nas.lan:33000"
assert homepage["HOMEPAGE_VAR_WIKI_HREF"] == "https://wiki.example.org"
'

#
# Every catalog service in one chart catches cross-service interpolation errors.
#
run_case everything \
    --preset plundarr \
    --add audiobookshelf,unpackerr,velvarr,portainer,apprise,imagemaid,jellyfin,jellyfin-vue,lidarr,notifiarr,nzbget,overlay-reset,pattrmm,plex,recyclarr,sabnzbd,sonarr-anime,tautulli,themerr,cruisarr,stash,watchtower,whisparr,whisparr-alt

#
# Report one clear success line after every Compose chart passes.
#
printf '%s\n' "Maraudarr voyage matrix passed. 🏴‍☠️"
