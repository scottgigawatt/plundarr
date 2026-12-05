#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# Makefile: Automation for managing Plundarr Docker Compose services, config
#           resets, VPN validation, logs, and local convenience commands.
#

#
# Common target names.
#
BUILD_DEPENDS=build-depends
CHECK_ENV=check-env
CHECK_PIA=check-pia
ENSURE_BUILDX_BUILDER=ensure-buildx-builder
ALL=all
UP=up
WATCHTOWER_RUN_ONCE=watchtower-run-once
KOMETA_OVERLAY_RESET=kometa-overlay-reset
RECYCLARR_PREVIEW=recyclarr-preview
RECYCLARR_SYNC=recyclarr-sync
DOWN=down
PS=ps
LOGS=logs
CONFIG=config
ENV=env
PRINT_CONFIG=print-config
PRINT_ENV=print-env
BUILD=build
BUILD_PLATFORMS=build-platforms
CONFIGURE_BUILDER=configure-builder
INSTALL_BUILDX=install-buildx
TEST=test
TEST_MAKE_HELPERS=test-make-helpers
TEST_WORKFLOWS=test-workflows
EXAMPLES=examples
TEST_EXAMPLES=test-examples
TEST_E2E=test-e2e
BACKUP=backup
RESTORE_VPN_EXAMPLES=restore-vpn-examples
RESET_TEST_STACK=reset-test-stack
CLEAN_ARTIFACTS=clean-artifacts
REMOVE_STACK=remove-stack
HELP=help

#
# Project target names.
#
PULL_IMAGE=pull-image
GENERATE=generate
CONFIGURE=configure
PRESETS=presets
AVAILABLE_SERVICES=services
COMPOSE_SERVICES=compose-services
OPEN=open
TEST_IMAGE=test-image
TEST_UNIT=test-unit
TEST_TYPES=test-types
TEST_VPN=test-vpn
TEST_STACK=test-stack
DOCS_INSTALL=docs-install
DOCS=docs
DOCS_SERVE=docs-serve
DELETE_CONFIG=delete-config

#
# Internal target names.
#
CHECK_RENDERED=check-rendered
ENSURE_MARAUDARR_IMAGE=ensure-maraudarr-image

#
# Common targets.
#
COMMON_TARGETS= \
	$(BUILD_DEPENDS) \
	$(CHECK_ENV) \
	$(CHECK_PIA) \
	$(ENSURE_BUILDX_BUILDER) \
	$(ALL) \
	$(UP) \
	$(WATCHTOWER_RUN_ONCE) \
	$(KOMETA_OVERLAY_RESET) \
	$(RECYCLARR_PREVIEW) \
	$(RECYCLARR_SYNC) \
	$(DOWN) \
	$(PS) \
	$(LOGS) \
	$(CONFIG) \
	$(ENV) \
	$(PRINT_CONFIG) \
	$(PRINT_ENV) \
	$(BUILD) \
	$(BUILD_PLATFORMS) \
	$(CONFIGURE_BUILDER) \
	$(INSTALL_BUILDX) \
	$(TEST) \
	$(TEST_MAKE_HELPERS) \
	$(TEST_WORKFLOWS) \
	$(TEST_E2E) \
	$(BACKUP) \
	$(RESTORE_VPN_EXAMPLES) \
	$(RESET_TEST_STACK) \
	$(CLEAN_ARTIFACTS) \
	$(REMOVE_STACK) \
	$(HELP)

#
# Project targets.
#
PROJECT_TARGETS= \
	$(PULL_IMAGE) \
	$(GENERATE) \
	$(CONFIGURE) \
	$(PRESETS) \
	$(AVAILABLE_SERVICES) \
	$(COMPOSE_SERVICES) \
	$(OPEN) \
	$(EXAMPLES) \
	$(TEST_EXAMPLES) \
	$(TEST_IMAGE) \
	$(TEST_UNIT) \
	$(TEST_TYPES) \
	$(TEST_VPN) \
	$(TEST_STACK) \
	$(DOCS_INSTALL) \
	$(DOCS) \
	$(DOCS_SERVE) \
	$(DELETE_CONFIG)

#
# Internal targets.
#
INTERNAL_TARGETS= \
	$(CHECK_RENDERED) \
	$(ENSURE_MARAUDARR_IMAGE)

#
# Complete target inventory.
#
TARGETS= \
	$(COMMON_TARGETS) \
	$(PROJECT_TARGETS) \
	$(INTERNAL_TARGETS)

#
# Punctuation expanded after Make parses $(call ...) arguments.
#
COMMA=,

#
# Docker Compose service names.
#
PRIVATEERR_SERVICE    ?= privateerr
GLUETUN_SERVICE       ?= gluetun
PROWLARR_SERVICE      ?= prowlarr
RADARR_SERVICE        ?= radarr
SONARR_SERVICE        ?= sonarr
BAZARR_SERVICE        ?= bazarr
QBITTORRENT_SERVICE   ?= qbittorrent
SABNZBD_SERVICE       ?= sabnzbd
NZBGET_SERVICE        ?= nzbget
CLEANUPARR_SERVICE    ?= cleanuparr
DUPLICATI_SERVICE     ?= duplicati
SEERR_SERVICE         ?= seerr
HOMEPAGE_SERVICE      ?= homepage
WATCHTOWER_SERVICE    ?= watchtower
OVERLAY_RESET_SERVICE ?= overlay-reset
RECYCLARR_SERVICE     ?= recyclarr
LIDARR_SERVICE        ?= lidarr

#
# Config reset paths.
#
PRIVATEERR_EXAMPLE_WG_CONFIG   ?= test/examples/example-wg0.conf
PRIVATEERR_EXAMPLE_METADATA    ?= test/examples/example-privateerr.env
PRIVATEERR_GENERATED_WG_CONFIG ?= $(CONFIG_PATH)/gluetun/wireguard/wg0.conf
PRIVATEERR_GENERATED_METADATA  ?= $(CONFIG_PATH)/gluetun/wireguard/privateerr.env

#
# Docker Compose options.
#
PRESET                ?= plundarr
ADD_SERVICES          ?=
REMOVE_SERVICES       ?=
DEPLOYMENT_ROOT       ?= dist
DEPLOYMENT_PATH       ?= $(DEPLOYMENT_ROOT)/$(PRESET)
RENDERED_COMPOSE_FILE ?= $(DEPLOYMENT_PATH)/docker-compose.yml
COMPOSE_FILE          ?= $(RENDERED_COMPOSE_FILE)
ENV_FILE              ?= $(DEPLOYMENT_PATH)/.env
COMPOSE_ENV_FILE      ?= $(ENV_FILE)
COMPOSE_DOWN_TIMEOUT  ?= 30

# Teardown flags are fixed so deployment commands cannot request volume deletion.
ifneq ($(origin COMPOSE_DOWN_OPTIONS),undefined)
$(error COMPOSE_DOWN_OPTIONS is not configurable. Use COMPOSE_DOWN_TIMEOUT instead)
endif
COMPOSE_DOWN_OPTIONS            = --timeout "$(COMPOSE_DOWN_TIMEOUT)" --remove-orphans
COMPOSE_UP_OPTIONS             ?= --force-recreate --pull always --detach --remove-orphans
WATCHTOWER_RUN_ONCE_OPTIONS    ?= --rm --no-deps
KOMETA_OVERLAY_RESET_OPTIONS   ?= --rm --no-deps
RECYCLARR_RUN_OPTIONS          ?= --rm --no-deps
COMPOSE_E2E_OPTIONS            ?= --force-recreate --pull always --detach --remove-orphans
COMPOSE_E2E_WAIT               ?= 300
COMPOSE_STACK_WAIT             ?= 600
COMPOSE_LOGS_OPTIONS           ?= --follow
MARAUDARR_IMAGE                ?= ghcr.io/scottgigawatt/maraudarr:latest
MARAUDARR_COMPOSE_PROJECT_NAME ?= maraudarr
MARAUDARR_COMPOSE_FILE         ?= docker-compose.maraudarr.yml
MARAUDARR_COMPOSE_BUILD_FILE   ?= docker-compose.maraudarr.build.yml
MARAUDARR_ENV_FILE             ?= example.maraudarr.env
MARAUDARR_OUTPUT               ?= /output
MARAUDARR_OUTPUT_ROOT          ?= $(MARAUDARR_OUTPUT)/$(DEPLOYMENT_ROOT)
MARAUDARR_BUILD_OPTIONS        ?= --pull --no-cache
MARAUDARR_BUILD_PLATFORMS      ?= linux/amd64,linux/arm64,linux/arm/v7
MARAUDARR_MULTIARCH_IMAGE      ?= maraudarr:multiarch-local
MARAUDARR_TEST_OUTPUT          ?= /tmp/maraudarr-matrix
MARAUDARR_TEST_PRESET          ?= plundarr
MARAUDARR_TEST_ADD             ?=
MARAUDARR_TEST_REMOVE          ?=
MARAUDARR_TEST_FILE            ?= config/README.md
CONFIG_PATH                    ?= $(DEPLOYMENT_PATH)/config
CONFIG_BACKUP_PATH             ?= $(DEPLOYMENT_PATH)/backups
PYTHON_BIN                     ?= python3
PRESET_EXAMPLES_PATH           ?= examples/presets
MARAUDARR_TYPECHECK_CMD        ?= scripts/compose/typecheck.sh

#
# AWK command and reusable program options.
#
AWK_BIN                ?= awk
AWK_FILE_OPTION        ?= -f
AWK_ASSIGNMENT_OPTIONS ?= -F =

#
# Reject the retired service-selection interface instead of silently producing
# a different stack than the caller requested.
#
ifneq ($(origin OPTIONAL_SERVICES),undefined)
$(error OPTIONAL_SERVICES was removed. Use ADD_SERVICES and REMOVE_SERVICES)
endif

#
# Developer documentation settings.
#
MKDOCS                ?= mkdocs
PIP_MODULE            ?= pip
PIP_INSTALL_COMMAND   ?= install
PIP_NO_VERSION_CHECK  ?= --disable-pip-version-check
PIP_REQUIRE_HASHES    ?= --require-hashes
PIP_REQUIREMENT_FILE  ?= --requirement
DOCS_SITE_PATH        ?= site
DOCS_SERVE_ADDRESS    ?= 127.0.0.1:8000
DOCS_VENV             ?= .venv-docs
DOCS_PYTHON_VERSION   ?= 3.15.2
DOCS_PYTHON_BIN       ?= python$(basename $(DOCS_PYTHON_VERSION))
DOCS_PYTHON_TARGET    ?= $(DOCS_VENV)/bin/python
DOCS_PYTHON_STAMP     ?= $(DOCS_VENV)/.python-$(DOCS_PYTHON_VERSION)
DOCS_INSTALL_STAMP    ?= $(DOCS_VENV)/.requirements-installed
DOCS_PYTHON           ?= $(DOCS_PYTHON_TARGET)
DOCS_MKDOCS           ?= $(DOCS_VENV)/bin/$(MKDOCS)
DOCS_REQUIREMENTS     ?= requirements-docs.txt
DOCS_PIP              ?= $(DOCS_PYTHON) -m $(PIP_MODULE)
DOCS_PIP_OPTIONS      ?= $(PIP_NO_VERSION_CHECK) $(PIP_REQUIRE_HASHES) $(PIP_REQUIREMENT_FILE) "$(DOCS_REQUIREMENTS)"
DOCS_PIP_INSTALL      ?= $(DOCS_PIP) $(PIP_INSTALL_COMMAND) $(DOCS_PIP_OPTIONS)
DOCS_PYTHON_SETUP_CMD ?= scripts/docs/prepare-python.sh

#
# Disposable developer artifacts. Keep every cleanup target and expression in
# one reviewable block so deployment state can never slip into this list.
#
CLEAN_ARTIFACT_PATHS      := $(DOCS_VENV) $(DOCS_SITE_PATH) .ruff_cache .pytest_cache test/logs
CLEAN_ARTIFACT_FIND_ROOT  := .
CLEAN_ARTIFACT_FIND_PRUNE := -path './.git' -o -path './dist'
CLEAN_ARTIFACT_FIND_MATCH := -type d -name '__pycache__' -o -type f \( -name '*.pyc' -o -name '*.pyo' -o -name '.DS_Store' \)

#
# Resolve selected services and the qBittorrent listener from the generated environment.
#
SELECTED_COMPOSE_SERVICES       = $(strip $(shell $(PLUNDARR_COMPOSE) config --services 2>/dev/null))
PROFILED_COMPOSE_SERVICES       = $(strip $(shell $(PLUNDARR_COMPOSE) --profile "*" config --services 2>/dev/null))
VPN_QBITTORRENT_SERVICE        ?= $(filter $(QBITTORRENT_SERVICE),$(SELECTED_COMPOSE_SERVICES))
E2E_DOWNLOAD_SERVICES          ?= $(filter $(QBITTORRENT_SERVICE) $(SABNZBD_SERVICE) $(NZBGET_SERVICE),$(SELECTED_COMPOSE_SERVICES))
QBITTORRENT_CONTAINER_WEB_PORT ?= $(strip $(shell $(PLUNDARR_COMPOSE) config --environment 2>/dev/null | $(AWK_BIN) -F= '$$1 == "QBITTORRENT_WEBUI_PORT" { print $$2 }'))
GLUETUN_DOWNLOADER_PORTS       ?= $(if $(filter $(QBITTORRENT_SERVICE),$(SELECTED_COMPOSE_SERVICES)),$(QBITTORRENT_CONTAINER_WEB_PORT),) \
	$(if $(filter $(SABNZBD_SERVICE),$(SELECTED_COMPOSE_SERVICES)),8085,) \
	$(if $(filter $(NZBGET_SERVICE),$(SELECTED_COMPOSE_SERVICES)),6789,)

#
# End-to-end test services.
#
E2E_SERVICES ?= \
	$(PRIVATEERR_SERVICE) \
	$(GLUETUN_SERVICE) \
	$(E2E_DOWNLOAD_SERVICES)

#
# Web ports for services.
#
GLUETUN_WEB_PORTS ?= $(GLUETUN_DOWNLOADER_PORTS)
DIRECT_WEB_PORTS  ?= \
	$(PROWLARR_SERVICE):9696 \
	$(RADARR_SERVICE):7878 \
	$(SONARR_SERVICE):8989 \
	$(if $(filter $(LIDARR_SERVICE),$(SELECTED_COMPOSE_SERVICES)),$(LIDARR_SERVICE):8686,) \
	$(BAZARR_SERVICE):6767 \
	$(DUPLICATI_SERVICE):8200 \
	$(SEERR_SERVICE):5055 \
	$(HOMEPAGE_SERVICE):3000

#
# Testing commands.
#
PLUNDARR_VPN_TEST_CMD     ?= test/runtime/plundarr-vpn-test.sh
PLUNDARR_STACK_WAIT_CMD   ?= test/runtime/plundarr-stack-wait.sh
MARAUDARR_IMAGE_TEST_CMD  ?= test/generator/test-maraudarr-image.sh
WORKFLOW_HELPERS_TEST_CMD ?= test/helpers/test-workflow-helpers.sh
MAKE_HELPERS_TEST_CMD     ?= test/helpers/test-make-helpers.sh
COMPOSE_NUKE_TEST_CMD     ?= test/helpers/test-compose-nuke.sh
TEST_VOLUME_CLEANUP_CMD   ?= test/helpers/test-test-volume-cleanup.sh
BASE_IMAGES_TEST_CMD      ?= test/helpers/test-dockerfile-base-images.sh
POLICY_HELPERS_TEST_CMD   ?= test/helpers/test-policy-checks.sh
BUILD_PIN_POLICY_TEST_CMD ?= test/policy/check-build-pin-policy.sh
IMAGE_TAG_POLICY_TEST_CMD ?= test/policy/check-image-tag-policy.sh
MARAUDARR_SMOKE_CMD       ?= test/generator/maraudarr-image-smoke.sh

#
# Reusable Compose helpers and AWK programs.
#
PLUNDARR_PS_CMD            ?= scripts/compose/ps.sh
PIA_CREDENTIAL_CHECK_CMD   ?= scripts/compose/check-pia-credentials.sh
COMPOSE_NUKE_CMD           ?= scripts/compose/nuke.sh
CONFIG_BACKUP_CMD          ?= scripts/compose/backup.sh
DOCKERFILE_BASE_IMAGES_AWK ?= scripts/awk/collect-dockerfile-base-images.awk
ORDER_ENVIRONMENT_AWK      ?= scripts/awk/order-environment.awk
STRIP_COMMENTS_AWK         ?= scripts/awk/strip-comments.awk

#
# Dockerfile inputs used for best-effort base-image cleanup.
#
DOCKERFILES ?= docker/Dockerfile

#
# Docker commands used directly instead of through Compose.
#
DOCKER_BIN            ?= docker
DOCKER_BUILDX         ?= $(DOCKER_BIN) buildx
BUILDX_BUILDER_NAME   ?= plundarr-local
BUILDX_BUILDER_DRIVER ?= docker-container
BUILDKIT_PARALLELISM  ?= recommend
BUILDX_LOGIN_SHELL    ?=

#
# Pass values as environment data to the host helpers, including per-invocation overrides.
#
export BUILDKIT_PARALLELISM BUILDX_BUILDER_NAME BUILDX_BUILDER_DRIVER DOCKER_BIN BUILDX_LOGIN_SHELL

#
# Docker Compose command compatible with 'docker compose' (v2) and 'docker-compose' (v1).
#
DOCKER_COMPOSE := $(shell \
	if docker compose version >/dev/null 2>&1; then \
		echo "docker compose"; \
	elif command -v docker-compose >/dev/null 2>&1; then \
		echo "docker-compose"; \
	else \
		echo ""; \
	fi)

#
# Always bind Compose interpolation to the generated environment file.
#
PLUNDARR_COMPOSE = \
	$(DOCKER_COMPOSE) \
	--env-file $(COMPOSE_ENV_FILE) \
	--file $(COMPOSE_FILE)

#
# Run Maraudarr from its image. Add the source overlay only for builds.
#
MARAUDARR_COMPOSE = \
	MARAUDARR_IMAGE="$(MARAUDARR_IMAGE)" \
	MARAUDARR_OUTPUT="$(MARAUDARR_OUTPUT)" \
	$(DOCKER_COMPOSE) \
	--project-name "$(MARAUDARR_COMPOSE_PROJECT_NAME)" \
	--env-file "$(MARAUDARR_ENV_FILE)" \
	--file "$(MARAUDARR_COMPOSE_FILE)"
MARAUDARR_BUILD_COMPOSE = BUILDX_BUILDER="$(BUILDX_BUILDER_NAME)" $(MARAUDARR_COMPOSE) --file "$(MARAUDARR_COMPOSE_BUILD_FILE)"

#
# Run one disposable generator as the host user so generated files stay editable.
# Make has already resolved the generator image before these runs.
# Batch commands disable stdin and the TTY; the picker uses the chart's terminal.
#
MARAUDARR_RUN_OPTIONS    ?= --rm --no-deps --user "$$(id -u):$$(id -g)"
MARAUDARR_COMPOSE_RUN     = MARAUDARR_PULL_POLICY=never $(MARAUDARR_COMPOSE) run $(MARAUDARR_RUN_OPTIONS)
MARAUDARR_RUN             = $(MARAUDARR_COMPOSE_RUN) --interactive=false -T maraudarr
MARAUDARR_RUN_STYLED      = $(MARAUDARR_COMPOSE_RUN) --interactive=false maraudarr
MARAUDARR_RUN_INTERACTIVE = $(MARAUDARR_COMPOSE_RUN) maraudarr
MARAUDARR_BUILD           = $(MARAUDARR_BUILD_COMPOSE) build $(MARAUDARR_BUILD_OPTIONS) maraudarr

#
# Give Buildx the same resolved build arguments for every supported platform.
#
MARAUDARR_PLATFORM_BUILD = \
	definition="$$($(MARAUDARR_BUILD_COMPOSE) build --print maraudarr)" && \
	printf '%s\n' "$$definition" | $(DOCKER_BUILDX) bake \
		--builder "$(BUILDX_BUILDER_NAME)" --file - --pull \
		--set "maraudarr.platform=$(MARAUDARR_BUILD_PLATFORMS)" \
		--set "maraudarr.tags=$(MARAUDARR_MULTIARCH_IMAGE)" \
		--set "maraudarr.output=type=cacheonly" maraudarr

#
# Localhost URL helper function.
#
define localhost_url
"http://localhost:`$(PLUNDARR_COMPOSE) port $(1) $(2) | cut -d: -f2`"
endef

#
# Terminal presentation settings. Recipe-time checks enable color only for
# interactive terminals and honor the standard NO_COLOR opt-out.
#
# See https://no-color.org/ for the opt-out convention.
#
COLOR_RESET   := \033[0m
COLOR_TITLE   := \033[1;36m
COLOR_COMMAND := \033[1;33m
COLOR_INFO    := \033[0;36m
COLOR_SUCCESS := \033[0;32m
COLOR_WARNING := \033[1;33m
COLOR_ERROR   := \033[1;31m
COLOR_MUTED   := \033[0;37m

#
# Shell fragments used by user-facing Make output. Test stdout here instead of
# inside $(shell ...): GNU Make captures expansion output before a recipe sees
# the caller's terminal.
#
define print_line_inline
if [ -t 1 ] && [ -z "$$NO_COLOR" ]; then \
	printf '\n%b%s%b\n' "$(1)" "$(2)" "$(COLOR_RESET)"; \
else \
	printf '\n%s\n' "$(2)"; \
fi
endef

define print_detail_inline
if [ -t 1 ] && [ -z "$$NO_COLOR" ]; then \
	printf '  %b%s%b\n' "$(1)" "$(2)" "$(COLOR_RESET)"; \
else \
	printf '  %s\n' "$(2)"; \
fi
endef

#
# User-facing Make output helpers.
#
define announce
	@$(call print_line_inline,$(COLOR_INFO),$(1))
endef

define announce_success
	@$(call print_line_inline,$(COLOR_SUCCESS),$(1))
endef

define announce_warning
	@$(call print_line_inline,$(COLOR_WARNING),$(1))
endef

define announce_error
	@$(call print_line_inline,$(COLOR_ERROR),$(1))
endef

define announce_title
	@$(call print_line_inline,$(COLOR_TITLE),$(1))
endef

define announce_detail
	@$(call print_detail_inline,$(COLOR_MUTED),$(1))
endef

#
# Help message formatting.
#
define help_line
	@if [ -t 1 ] && [ -z "$$NO_COLOR" ]; then \
		printf '  %b%-24s%b %s\n' "$(COLOR_COMMAND)" "$(1)" "$(COLOR_RESET)" "$(2)"; \
	else \
		printf '  %-24s %s\n' "$(1)" "$(2)"; \
	fi
endef

define help_heading
	@$(call print_line_inline,$(COLOR_TITLE),$(1))
endef

#
# Verify Docker Compose availability.
#
ifeq ($(DOCKER_COMPOSE),)
    $(error "Neither 'docker compose' nor 'docker-compose' is available. \
        Please install Docker Compose.")
endif

#
# Build dependencies.
#
DEPENDENCIES=docker

#
# Targets that are not files (i.e. never up-to-date); these will run every
# time the target is called or required.
#
.DEFAULT_GOAL := $(HELP)
.PHONY: $(TARGETS)

#
# $(BUILD_DEPENDS): Ensure build dependencies are installed.
#
# Dependencies: None.
#
$(BUILD_DEPENDS):
	$(foreach exe,$(DEPENDENCIES), \
		$(if $(shell which $(exe) 2> /dev/null),,$(error "No $(exe) in PATH")))
	@# Verify Docker Compose availability.
	@$(DOCKER_COMPOSE) version >/dev/null 2>&1 || { \
		$(call print_line_inline,$(COLOR_ERROR),Docker Compose is unavailable.); \
		$(call print_detail_inline,$(COLOR_MUTED),Install docker compose or docker-compose. 🧭); \
		exit 1; \
	}

#
# $(CHECK_ENV): Ensure the project environment file exists.
#
# Dependencies: None.
#
$(CHECK_ENV):
	@if [ ! -f "$(ENV_FILE)" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),The generated environment file is missing: $(ENV_FILE).); \
		$(call print_detail_inline,$(COLOR_MUTED),Run: make $(CONFIGURE)); \
		exit 1; \
	fi

#
# $(CHECK_PIA): Reject missing or placeholder PIA credentials before starting
#               any deployment that includes Privateerr.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure Docker and Docker Compose are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(CHECK_PIA): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@if [ -n "$(filter $(PRIVATEERR_SERVICE),$(SELECTED_COMPOSE_SERVICES))" ]; then \
		$(PLUNDARR_COMPOSE) config --environment | $(PIA_CREDENTIAL_CHECK_CMD); \
	fi

#
# $(ENSURE_BUILDX_BUILDER): Create the repository-owned Buildx builder when missing.
# Load the build account's optional BuildKit settings only when creating a builder.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure Docker and Docker Compose are installed.
#
$(ENSURE_BUILDX_BUILDER): $(BUILD_DEPENDS)
	@if ! $(DOCKER_BUILDX) inspect "$(BUILDX_BUILDER_NAME)" >/dev/null 2>&1; then \
		config="$$HOME/.config/plundarr/buildkitd.toml"; \
		set --; \
		if [ -e "$$config" ] || [ -L "$$config" ]; then \
			if [ ! -f "$$config" ] || [ ! -r "$$config" ]; then \
				printf 'Expected a readable BuildKit configuration file at %s.\n' "$$config" >&2; exit 1; \
			fi; \
			set -- --buildkitd-config "$$config"; \
		fi; \
		$(DOCKER_BUILDX) create \
			--name "$(BUILDX_BUILDER_NAME)" \
			--driver "$(BUILDX_BUILDER_DRIVER)" "$$@" >/dev/null; \
	fi

#
# $(ALL): Default makefile target. Starts the service stack.
#
# Dependencies:
#   $(UP) - Start the service stack.
#
$(ALL): $(UP)

#
# $(UP): (Re)creates and starts every service in the stack.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#   $(CHECK_PIA) - Validate resolved PIA credentials when Privateerr is selected.
#
$(UP): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED) $(CHECK_PIA)
	$(call announce,Raisin' the whole Plundarr fleet. 🏴‍☠️)
	$(PLUNDARR_COMPOSE) up $(COMPOSE_UP_OPTIONS)

#
# $(WATCHTOWER_RUN_ONCE): Pulls the floating Watchtower image, updates eligible
#                         host containers once, and exits.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(WATCHTOWER_RUN_ONCE): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@if [ -z "$(filter $(WATCHTOWER_SERVICE),$(SELECTED_COMPOSE_SERVICES))" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),The selected deployment does not include $(WATCHTOWER_SERVICE).); \
		$(call print_detail_inline,$(COLOR_MUTED),Run: make $(GENERATE) PRESET=watchtower); \
		exit 1; \
	fi
	@running_containers=$$($(PLUNDARR_COMPOSE) ps --quiet "$(WATCHTOWER_SERVICE)") || exit $$?; \
	if [ -n "$$running_containers" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),Persistent Watchtower is already running for this project.); \
		$(call print_detail_inline,$(COLOR_MUTED),Stop it before starting a one-shot update pass.); \
		exit 1; \
	fi
	$(call announce,Pullin' the latest Watchtower before one update pass. 🔭)
	$(PLUNDARR_COMPOSE) pull "$(WATCHTOWER_SERVICE)"
	$(PLUNDARR_COMPOSE) run $(WATCHTOWER_RUN_ONCE_OPTIONS) "$(WATCHTOWER_SERVICE)" --run-once

#
# $(KOMETA_OVERLAY_RESET): Pulls and runs the profile-gated Kometa Overlay
#                          Reset utility once, then removes its container.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(KOMETA_OVERLAY_RESET): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@if [ -z "$(filter $(OVERLAY_RESET_SERVICE),$(PROFILED_COMPOSE_SERVICES))" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),The selected deployment does not include $(OVERLAY_RESET_SERVICE).); \
		$(call print_detail_inline,$(COLOR_MUTED),Run: make $(GENERATE) PRESET=duplex); \
		exit 1; \
	fi
	@running_containers=$$($(PLUNDARR_COMPOSE) ps --quiet "$(OVERLAY_RESET_SERVICE)") || exit $$?; \
	if [ -n "$$running_containers" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),Kometa Overlay Reset is already running for this project.); \
		$(call print_detail_inline,$(COLOR_MUTED),Wait for it to finish before starting another pass.); \
		exit 1; \
	fi
	$(call announce_warning,Kometa Overlay Reset has no undo; the generated default is a dry run. ⚠️)
	$(PLUNDARR_COMPOSE) pull "$(OVERLAY_RESET_SERVICE)"
	$(PLUNDARR_COMPOSE) run $(KOMETA_OVERLAY_RESET_OPTIONS) "$(OVERLAY_RESET_SERVICE)"

#
# $(RECYCLARR_PREVIEW): Pulls and previews the profile-gated Recyclarr sync
#                       without changing Radarr or Sonarr.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(RECYCLARR_PREVIEW): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@if [ -z "$(filter $(RECYCLARR_SERVICE),$(PROFILED_COMPOSE_SERVICES))" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),The selected deployment does not include $(RECYCLARR_SERVICE).); \
		$(call print_detail_inline,$(COLOR_MUTED),Run: make $(GENERATE) PRESET=$(PRESET) ADD_SERVICES=$(RECYCLARR_SERVICE)); \
		exit 1; \
	fi
	$(call announce,Previewin' the Recyclarr synchronization plan. ♻️)
	$(PLUNDARR_COMPOSE) pull "$(RECYCLARR_SERVICE)"
	$(PLUNDARR_COMPOSE) run $(RECYCLARR_RUN_OPTIONS) "$(RECYCLARR_SERVICE)" sync --preview

#
# $(RECYCLARR_SYNC): Pulls and applies the profile-gated Recyclarr sync to the
#                     configured Radarr and Sonarr instances.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(RECYCLARR_SYNC): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@if [ -z "$(filter $(RECYCLARR_SERVICE),$(PROFILED_COMPOSE_SERVICES))" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),The selected deployment does not include $(RECYCLARR_SERVICE).); \
		$(call print_detail_inline,$(COLOR_MUTED),Run: make $(GENERATE) PRESET=$(PRESET) ADD_SERVICES=$(RECYCLARR_SERVICE)); \
		exit 1; \
	fi
	$(call announce_warning,Recyclarr will change the configured Radarr and Sonarr instances. ⚠️)
	$(PLUNDARR_COMPOSE) pull "$(RECYCLARR_SERVICE)"
	$(PLUNDARR_COMPOSE) run $(RECYCLARR_RUN_OPTIONS) "$(RECYCLARR_SERVICE)" sync

#
# $(DOWN): Stops containers and removes containers and networks.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(DOWN): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(call announce,Droppin' anchor for the Plundarr fleet. ⚓)
	$(PLUNDARR_COMPOSE) down $(COMPOSE_DOWN_OPTIONS)

#
# $(PS): Shows current stack container status.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(PS): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@$(PLUNDARR_PS_CMD) \
		--docker-bin "$(DOCKER_BIN)" \
		--env-file "$(COMPOSE_ENV_FILE)" \
		--compose-file "$(COMPOSE_FILE)"

#
# $(LOGS): View output from stack containers.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(LOGS): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(call announce,Readin' logs for the fleet. 🔎)
	$(PLUNDARR_COMPOSE) logs $(COMPOSE_LOGS_OPTIONS)

#
# $(CONFIG): Renders the actual data model to be applied on the Docker Engine.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#
$(CONFIG): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(PLUNDARR_COMPOSE) config

#
# $(ENV): Prints the environment Docker Compose uses for interpolation.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(ENV): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	@$(PLUNDARR_COMPOSE) config --environment | \
	$(AWK_BIN) $(AWK_ASSIGNMENT_OPTIONS) $(AWK_FILE_OPTION) \
	$(ORDER_ENVIRONMENT_AWK) - $(COMPOSE_ENV_FILE)

#
# $(PRINT_CONFIG): Prints the raw uncommented docker compose yaml configuration.
#
# Dependencies:
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(PRINT_CONFIG): $(CHECK_RENDERED)
	@$(AWK_BIN) $(AWK_FILE_OPTION) $(STRIP_COMMENTS_AWK) $(COMPOSE_FILE)

#
# $(PRINT_ENV): Prints the raw uncommented docker compose env configuration.
#
# Dependencies:
#   $(CHECK_ENV) - Ensure the environment file exists.
#
$(PRINT_ENV): $(CHECK_ENV)
	@$(AWK_BIN) $(AWK_FILE_OPTION) $(STRIP_COMMENTS_AWK) $(COMPOSE_ENV_FILE)

#
# $(BUILD): Builds Maraudarr locally using its dedicated Compose chart.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure Docker and Docker Compose are installed.
#
$(BUILD): $(BUILD_DEPENDS) $(ENSURE_BUILDX_BUILDER)
	$(MARAUDARR_BUILD)

#
# $(BUILD_PLATFORMS): Verifies Maraudarr builds for every published architecture.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure Docker and Docker Compose are installed.
#
$(BUILD_PLATFORMS): $(BUILD_DEPENDS) $(ENSURE_BUILDX_BUILDER)
	$(MARAUDARR_PLATFORM_BUILD)

#
# $(CONFIGURE_BUILDER): Recommend or apply a per-host worker limit and verify the running builder.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Require Docker and Compose before inspecting or changing the builder.
#
$(CONFIGURE_BUILDER): $(BUILD_DEPENDS)
	@scripts/synology/configure-builder.sh "$(MAKE)"

#
# $(INSTALL_BUILDX): Install the pinned NAS plugin and persist the build account's shell settings.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Require the Docker tooling used by the build account.
#
$(INSTALL_BUILDX): $(BUILD_DEPENDS)
	@SHELL="$${BUILDX_LOGIN_SHELL:-$$SHELL}" scripts/synology/install-buildx.sh

#
# $(TEST): Runs unit tests, automation helpers, and the Compose matrix.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure Docker and Docker Compose are installed.
#   $(TEST_UNIT) - Run Maraudarr's Python unit tests.
#   $(TEST_TYPES) - Check every Python source and test with strict Pyright.
#   $(TEST_MAKE_HELPERS) - Test reusable Make and Compose helpers.
#   $(TEST_WORKFLOWS) - Test workflow helpers without external writes.
#
$(TEST): $(BUILD_DEPENDS) $(TEST_UNIT) $(TEST_TYPES) $(TEST_MAKE_HELPERS) $(TEST_WORKFLOWS)
	$(MARAUDARR_IMAGE_TEST_CMD)
	MARAUDARR_TEST_OUTPUT="$(MARAUDARR_TEST_OUTPUT)" \
	PYTHON_BIN="$(PYTHON_BIN)" \
		test/generator/test-maraudarr-matrix.sh

#
# $(TEST_MAKE_HELPERS): Tests reusable Make and Compose helpers locally.
#
# Dependencies: None.
#
$(TEST_MAKE_HELPERS):
	$(MAKE_HELPERS_TEST_CMD)
	$(BASE_IMAGES_TEST_CMD)
	$(COMPOSE_NUKE_TEST_CMD)
	$(TEST_VOLUME_CLEANUP_CMD)

#
# $(TEST_WORKFLOWS): Tests workflow helpers and shared publishing policies locally.
#
# Dependencies: None.
#
$(TEST_WORKFLOWS):
	$(WORKFLOW_HELPERS_TEST_CMD)
	$(BUILD_PIN_POLICY_TEST_CMD)
	$(IMAGE_TAG_POLICY_TEST_CMD)
	$(POLICY_HELPERS_TEST_CMD)
	PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:.github/scripts $(PYTHON_BIN) -m unittest discover -s test/helpers -p 'test_preset_examples.py' -v

#
# $(TEST_E2E): Starts core VPN/download services, validates VPN state, then removes them.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#   $(CHECK_PIA) - Validate resolved PIA credentials when Privateerr is selected.
#
$(TEST_E2E): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED) $(CHECK_PIA)
	$(call announce,Launching Privateerr$(COMMA) Gluetun$(COMMA) and selected download mates for one clean test voyage. 🌊)
	@$(MAKE) --no-print-directory $(RESET_TEST_STACK) || { \
		$(call print_line_inline,$(COLOR_ERROR),Test-stack preparation failed.); \
		$(call print_detail_inline,$(COLOR_MUTED),Correct shutdown or example-file errors before retrying.); \
		exit 1; \
	}
	@status=0; \
	$(PLUNDARR_COMPOSE) \
		up $(COMPOSE_E2E_OPTIONS) $(E2E_SERVICES) || status=$$?; \
	if [ "$$status" -eq 0 ]; then \
		PLUNDARR_COMPOSE_FILE=$(COMPOSE_FILE) \
		PLUNDARR_ENV_FILE=$(COMPOSE_ENV_FILE) \
		PLUNDARR_CONFIG_PATH=$(CONFIG_PATH)/gluetun/wireguard \
		PLUNDARR_GLUETUN_PATH=$(CONFIG_PATH)/gluetun \
		PLUNDARR_PRIVATEERR_SERVICE=$(PRIVATEERR_SERVICE) \
		PLUNDARR_GLUETUN_SERVICE=$(GLUETUN_SERVICE) \
		PLUNDARR_DOWNLOAD_SERVICES="$(E2E_DOWNLOAD_SERVICES)" \
		PLUNDARR_QBITTORRENT_SERVICE=$(VPN_QBITTORRENT_SERVICE) \
		PLUNDARR_WAIT_SECONDS=$(COMPOSE_E2E_WAIT) \
		$(PLUNDARR_VPN_TEST_CMD) || status=$$?; \
	fi; \
	if $(PLUNDARR_COMPOSE) down $(COMPOSE_DOWN_OPTIONS); then \
		$(MAKE) --no-print-directory $(RESTORE_VPN_EXAMPLES) || { \
			restore_status=$$?; \
			if [ "$$status" -eq 0 ]; then \
				status=$$restore_status; \
			fi; \
		}; \
	else \
		shutdown_status=$$?; \
		$(call print_line_inline,$(COLOR_ERROR),Could not stop the test stack; generated VPN files have been preserved.); \
		$(call print_detail_inline,$(COLOR_MUTED),Resolve Docker shutdown errors$(COMMA) then run make $(RESET_TEST_STACK) PRESET=$(PRESET).); \
		if [ "$$status" -eq 0 ]; then \
			status=$$shutdown_status; \
		fi; \
	fi; \
	exit "$$status"

#
# $(BACKUP): Archives the complete config directory with a collision-safe
#            timestamped filename.
#
# Dependencies: None.
#
$(BACKUP):
	@$(CONFIG_BACKUP_CMD) \
		"$(CONFIG_PATH)" \
		"$(CONFIG_BACKUP_PATH)" \
		"$(PRESET)"

#
# $(RESTORE_VPN_EXAMPLES): Restores checked-in example config files after live tests.
#
# Dependencies: None.
#
$(RESTORE_VPN_EXAMPLES):
	$(call announce_warning,Replacing saved WireGuard configuration and PIA metadata with test examples. Stop any Privateerr containers using this directory first. ⚠️)
	mkdir -p "$$(dirname "$(PRIVATEERR_GENERATED_WG_CONFIG)")"
	cp "$(PRIVATEERR_EXAMPLE_WG_CONFIG)" "$(PRIVATEERR_GENERATED_WG_CONFIG)"
	cp "$(PRIVATEERR_EXAMPLE_METADATA)" "$(PRIVATEERR_GENERATED_METADATA)"

#
# $(RESET_TEST_STACK): Stops and removes containers, then restores example config files.
#
# Dependencies:
#   $(DOWN) - Stop and remove the stack.
#
$(RESET_TEST_STACK): $(DOWN)
	@$(MAKE) --no-print-directory $(RESTORE_VPN_EXAMPLES)

#
# $(CLEAN_ARTIFACTS): Removes only disposable developer artifacts. It never reads or
#           deletes dist/, generated configuration, environment files, Docker
#           resources, or backups.
#
# Dependencies: None.
#
$(CLEAN_ARTIFACTS):
	$(call announce,Deleting generated documentation$(COMMA) test logs$(COMMA) and Python caches only. 🧽)
	rm -rf $(CLEAN_ARTIFACT_PATHS)
	find "$(CLEAN_ARTIFACT_FIND_ROOT)" \
		\( $(CLEAN_ARTIFACT_FIND_PRUNE) \) -prune -o \
		\( $(CLEAN_ARTIFACT_FIND_MATCH) \) -exec rm -rf {} +
	$(call announce_detail,Deployment charts$(COMMA) .env files$(COMMA) config$(COMMA) backups$(COMMA) containers$(COMMA) volumes$(COMMA) and images remain untouched. ⚓)

#
# $(REMOVE_STACK): Removes project Docker resources while preserving deployment state.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(REMOVE_STACK): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(call announce_warning,Removing selected-stack and Maraudarr Docker resources. Configuration, application data, and backups are preserved. 💣)
	$(COMPOSE_NUKE_CMD) \
		--docker-bin "$(DOCKER_BIN)" \
		--compose-file "$(COMPOSE_FILE)" \
		--env-file "$(COMPOSE_ENV_FILE)" \
		--down-timeout "$(COMPOSE_DOWN_TIMEOUT)"
	$(COMPOSE_NUKE_CMD) \
		--docker-bin "$(DOCKER_BIN)" \
		--compose-file "$(MARAUDARR_COMPOSE_FILE)" \
		--env-file "$(MARAUDARR_ENV_FILE)" \
		--project-name "$(MARAUDARR_COMPOSE_PROJECT_NAME)" \
		--down-timeout "$(COMPOSE_DOWN_TIMEOUT)" \
		$(foreach dockerfile,$(DOCKERFILES),--dockerfile "$(dockerfile)") \
		--base-image-awk "$(DOCKERFILE_BASE_IMAGES_AWK)" \
		--builder-name "$(BUILDX_BUILDER_NAME)" \
		--additional-image "$(MARAUDARR_IMAGE)" \
		--additional-image "$(MARAUDARR_MULTIARCH_IMAGE)"
	@$(MAKE) --no-print-directory $(CLEAN_ARTIFACTS)

#
# $(HELP): Print help information.
#
# Dependencies: None.
#
$(HELP):
	$(call announce_title,🏴‍☠️ Plundarr command chart)
	$(call announce_detail,Usage: make <target> [PRESET=<preset>] [ADD_SERVICES=id$(COMMA)...] [REMOVE_SERVICES=id$(COMMA)...])
	$(call help_heading,🚀 Run the stack)
	$(call help_line,$(UP),Start or recreate the selected stack.)
	$(call help_line,$(WATCHTOWER_RUN_ONCE),Run one Watchtower update pass and exit.)
	$(call help_line,$(KOMETA_OVERLAY_RESET),Run Kometa Overlay Reset once and exit.)
	$(call help_line,$(RECYCLARR_PREVIEW),Preview Recyclarr changes without applying them.)
	$(call help_line,$(RECYCLARR_SYNC),Apply the configured Recyclarr synchronization.)
	$(call help_line,$(DOWN),Stop the selected stack while preserving volumes and images.)
	$(call help_line,$(PS),Show a compact container status table.)
	$(call help_line,$(LOGS),Follow selected-stack logs.)
	$(call help_heading,🔎 Inspect the output)
	$(call help_line,$(CONFIG),Print Docker Compose's rendered configuration.)
	$(call help_line,$(ENV),Print rendered environment values.)
	$(call help_line,$(PRINT_CONFIG),Print raw Compose configuration without comments.)
	$(call help_line,$(PRINT_ENV),Print raw environment settings without comments.)
	$(call help_heading,🧪 Build and test)
	$(call help_line,$(BUILD),Build Maraudarr from this checkout.)
	$(call help_line,$(BUILD_PLATFORMS),Check every published image architecture.)
	$(call help_line,$(INSTALL_BUILDX),Install the pinned Synology Buildx plugin.)
	$(call help_line,$(CONFIGURE_BUILDER),Suggest a limit or apply BUILDKIT_PARALLELISM=auto|default|NUMBER.)
	$(call help_line,$(TEST),Run all generator and automation-helper tests.)
	$(call help_line,$(TEST_MAKE_HELPERS),Test reusable Make and Compose helpers.)
	$(call help_line,$(TEST_WORKFLOWS),Test workflow helpers and shared publishing policies.)
	$(call help_line,$(EXAMPLES),Refresh public preset examples with a locally built image.)
	$(call help_line,$(TEST_EXAMPLES),Compare public preset examples with fresh container output.)
	$(call help_line,$(TEST_E2E),Run the focused VPN end-to-end test.)
	$(call help_heading,🧹 Maintenance)
	$(call help_line,$(BACKUP),Archive the selected preset config safely.)
	$(call help_line,$(RESTORE_VPN_EXAMPLES),‼️ DANGER ‼️ replace saved WireGuard configuration and PIA metadata with test examples.)
	$(call help_line,$(RESET_TEST_STACK),‼️ DANGER ‼️ stop the selected stack$(COMMA) then replace VPN files with test examples; disposable tests only.)
	$(call help_line,$(CLEAN_ARTIFACTS),Delete generated docs$(COMMA) test logs$(COMMA) and Python caches; keep deployments.)
	$(call help_line,$(REMOVE_STACK),‼️ DANGER ‼️ delete stack/Maraudarr containers$(COMMA) networks$(COMMA) images and build cache; keep config$(COMMA) volumes and backups.)
	$(call help_heading,🧭 Plundarr and Maraudarr tools)
	$(call help_line,$(PULL_IMAGE),Pull the latest published Maraudarr image.)
	$(call help_line,$(GENERATE),Generate Compose$(COMMA) .env$(COMMA) and config files for a preset without starting services.)
	$(call help_line,$(CONFIGURE),Open the interactive preset and service selector.)
	$(call help_line,$(PRESETS),List presets and their default services.)
	$(call help_line,$(AVAILABLE_SERVICES),List every selectable service.)
	$(call help_line,$(COMPOSE_SERVICES),List rendered Compose services.)
	$(call help_line,$(OPEN),Open selected-stack web interfaces on macOS.)
	$(call help_line,$(TEST_IMAGE),Test one hardened Maraudarr image and its terminal UI.)
	$(call help_line,$(TEST_TYPES),Check all Python with strict Pyright in a test image.)
	$(call help_line,$(TEST_UNIT),Run Maraudarr Python unit tests.)
	$(call help_line,$(TEST_VPN),Check a running VPN tunnel.)
	$(call help_line,$(TEST_STACK),Run the complete stack test.)
	$(call help_line,$(DOCS_INSTALL),Install or refresh pinned documentation tools.)
	$(call help_line,$(DOCS),Build the strict developer documentation site.)
	$(call help_line,$(DOCS_SERVE),Preview developer documentation locally.)
	$(call help_line,$(DELETE_CONFIG),‼️ DANGER ‼️ delete the selected preset config tree.)
	$(call announce_warning,⚠️  Review the selected preset and verify backups before reset$(COMMA) removal$(COMMA) or config deletion.)

#
# $(CHECK_RENDERED): Ensure the deployable Compose file exists.
#
# Dependencies: None.
#
$(CHECK_RENDERED):
	@if [ ! -f "$(COMPOSE_FILE)" ]; then \
		$(call print_line_inline,$(COLOR_ERROR),No $(COMPOSE_FILE) found. The fleet needs one final chart. 🗺️); \
		$(call print_detail_inline,$(COLOR_MUTED),Run: make $(CONFIGURE)); \
		exit 1; \
	fi

#
# $(ENSURE_MARAUDARR_IMAGE): Uses a local Maraudarr image, pulls the published
#                            image when missing, or builds from this checkout.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#
$(ENSURE_MARAUDARR_IMAGE): $(BUILD_DEPENDS)
	@if $(DOCKER_BIN) image inspect "$(MARAUDARR_IMAGE)" >/dev/null 2>&1; then \
		$(call print_line_inline,$(COLOR_SUCCESS),⚓ Found Maraudarr aboard locally: $(MARAUDARR_IMAGE)); \
	else \
		$(call print_line_inline,$(COLOR_INFO),🌊 No local Maraudarr image found. Checking GHCR...); \
		if $(DOCKER_BIN) pull "$(MARAUDARR_IMAGE)" >/dev/null 2>&1; then \
			$(call print_line_inline,$(COLOR_SUCCESS),✅ Published Maraudarr image is ready.); \
		else \
			$(call print_line_inline,$(COLOR_WARNING),🛠️ Published image unavailable. Building from this checkout...); \
			$(MAKE) --no-print-directory $(ENSURE_BUILDX_BUILDER); \
			$(MARAUDARR_BUILD) || { \
				$(call print_line_inline,$(COLOR_ERROR),☠️ Maraudarr could not be pulled or built.); \
				exit 1; \
			}; \
		fi; \
	fi
	@$(DOCKER_BIN) image inspect "$(MARAUDARR_IMAGE)" >/dev/null 2>&1 || { \
		$(call print_line_inline,$(COLOR_ERROR),☠️ Maraudarr image is still missing: $(MARAUDARR_IMAGE)); \
		exit 1; \
	}

#
# $(PULL_IMAGE): Pulls the latest published Maraudarr image from GHCR.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#
$(PULL_IMAGE): $(BUILD_DEPENDS)
	$(call announce,🌊 Pulling the latest published Maraudarr image...)
	$(DOCKER_BIN) pull "$(MARAUDARR_IMAGE)"

#
# $(GENERATE): Generates the comment-rich Compose and environment files.
#
# Dependencies:
#   $(ENSURE_MARAUDARR_IMAGE) - Prepare a local Maraudarr image.
#
$(GENERATE): $(ENSURE_MARAUDARR_IMAGE)
	$(call announce,🧭 Maraudarr is charting the $(PRESET) deployment...)
	@$(MARAUDARR_RUN) build \
		--preset "$(PRESET)" \
		--remove "$(REMOVE_SERVICES)" \
		--add "$(ADD_SERVICES)" \
		--output-root "$(MARAUDARR_OUTPUT_ROOT)"

#
# $(CONFIGURE): Opens Maraudarr's interactive preset and service configurator.
#
# Dependencies:
#   $(ENSURE_MARAUDARR_IMAGE) - Prepare a local Maraudarr image.
#
$(CONFIGURE): $(ENSURE_MARAUDARR_IMAGE)
	$(call announce,🧭 Opening Maraudarr to select a preset and services...)
	@$(MARAUDARR_RUN_INTERACTIVE) configure --output-root "$(MARAUDARR_OUTPUT_ROOT)"

#
# $(PRESETS): Lists presets and their exact default services.
#
# Dependencies:
#   $(ENSURE_MARAUDARR_IMAGE) - Prepare a local Maraudarr image.
#
$(PRESETS): $(ENSURE_MARAUDARR_IMAGE)
	$(call announce,🗺️ Maraudarr preset voyages)
	@if [ -t 1 ] && [ -z "$$NO_COLOR" ]; then \
		$(MARAUDARR_RUN_STYLED) presets; \
	else \
		$(MARAUDARR_RUN) --plain presets; \
	fi

#
# $(AVAILABLE_SERVICES): Lists every selectable Plundarr service.
#
# Dependencies:
#   $(ENSURE_MARAUDARR_IMAGE) - Prepare a local Maraudarr image.
#
$(AVAILABLE_SERVICES): $(ENSURE_MARAUDARR_IMAGE)
	$(call announce,🧰 Maraudarr service cargo)
	@if [ -t 1 ] && [ -z "$$NO_COLOR" ]; then \
		$(MARAUDARR_RUN_STYLED) services; \
	else \
		$(MARAUDARR_RUN) --plain services; \
	fi

#
# $(COMPOSE_SERVICES): Lists services in the rendered Docker Compose file.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(COMPOSE_SERVICES): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(PLUNDARR_COMPOSE) config --services

#
# $(OPEN): Opens the compose services in the default web browser.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(OPEN): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(call announce,Opening selected Compose services in the default browser. 🌐)
	open \
		$(foreach port,$(GLUETUN_WEB_PORTS), \
			$(call localhost_url,$(GLUETUN_SERVICE),$(port))) \
		$(foreach mapping,$(DIRECT_WEB_PORTS), \
			$(call localhost_url, \
				$(word 1,$(subst :, ,$(mapping))), \
				$(word 2,$(subst :, ,$(mapping)))))

#
# $(EXAMPLES): Refreshes public preset references using a locally built image.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Require real Docker and Compose validation.
#
$(EXAMPLES): $(BUILD_DEPENDS)
	$(PYTHON_BIN) scripts/compose/preset_examples.py \
		--image "$(MARAUDARR_IMAGE)" --output-root "$(PRESET_EXAMPLES_PATH)"

#
# $(TEST_EXAMPLES): Checks every public preset against fresh container output.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Require real Docker and Compose validation.
#
$(TEST_EXAMPLES): $(BUILD_DEPENDS)
	$(PYTHON_BIN) scripts/compose/preset_examples.py \
		--image "$(MARAUDARR_IMAGE)" --output-root "$(PRESET_EXAMPLES_PATH)" --check

#
# $(TEST_IMAGE): Runs runtime-dependent UI tests inside one hardened image, then
#                generates and validates a disposable Compose deployment.
#
# Dependencies:
#   $(ENSURE_MARAUDARR_IMAGE) - Prepare the exact image requested by the caller.
#
$(TEST_IMAGE): $(ENSURE_MARAUDARR_IMAGE)
	$(call announce,Testin' Maraudarr in a sealed temporary barrel. 🛢️)
	@$(MARAUDARR_SMOKE_CMD) \
		--docker-bin "$(DOCKER_BIN)" \
		--image "$(MARAUDARR_IMAGE)" \
		--preset "$(MARAUDARR_TEST_PRESET)" \
		--add-services "$(MARAUDARR_TEST_ADD)" \
		--remove-services "$(MARAUDARR_TEST_REMOVE)" \
		--required-file "$(MARAUDARR_TEST_FILE)" \
		--output-mount "$(MARAUDARR_OUTPUT)" \
		--output-root "$(MARAUDARR_OUTPUT_ROOT)" \
		--deployment-root "$(DEPLOYMENT_ROOT)"
	$(call announce_success,Maraudarr's disposable smoke voyage came back clean. ✅)

#
# $(TEST_UNIT): Runs Maraudarr's Python unit tests.
#
# Dependencies: None.
#
$(TEST_UNIT):
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=docker/src \
	MARAUDARR_CATALOG_ROOT=docker \
		$(PYTHON_BIN) -m unittest discover \
			--start-directory docker/tests \
			--verbose

#
# $(TEST_TYPES): Check every Python source, test, and fuzz harness with strict Pyright.
#
# Dependencies: Docker builds the isolated checker with Maraudarr's pinned imports.
#
$(TEST_TYPES):
	$(MARAUDARR_TYPECHECK_CMD)

#
# $(TEST_VPN): Validates a running stack's Privateerr and Gluetun VPN runtime state.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#
$(TEST_VPN): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED)
	$(call announce,Inspectin' the VPN tunnel and port-forwarding loot. 🔎)
	PLUNDARR_COMPOSE_FILE=$(COMPOSE_FILE) \
	PLUNDARR_ENV_FILE=$(COMPOSE_ENV_FILE) \
	PLUNDARR_CONFIG_PATH=$(CONFIG_PATH)/gluetun/wireguard \
	PLUNDARR_GLUETUN_PATH=$(CONFIG_PATH)/gluetun \
	PLUNDARR_PRIVATEERR_SERVICE=$(PRIVATEERR_SERVICE) \
	PLUNDARR_GLUETUN_SERVICE=$(GLUETUN_SERVICE) \
	PLUNDARR_DOWNLOAD_SERVICES="$(E2E_DOWNLOAD_SERVICES)" \
	PLUNDARR_QBITTORRENT_SERVICE=$(VPN_QBITTORRENT_SERVICE) \
	$(PLUNDARR_VPN_TEST_CMD)

#
# $(TEST_STACK): Starts and validates every service in a disposable test stack.
#
# Dependencies:
#   $(BUILD_DEPENDS) - Ensure build dependencies are installed.
#   $(CHECK_ENV) - Ensure the environment file exists.
#   $(CHECK_RENDERED) - Ensure the rendered Compose file exists.
#   $(CHECK_PIA) - Validate resolved PIA credentials when Privateerr is selected.
#
$(TEST_STACK): $(BUILD_DEPENDS) $(CHECK_ENV) $(CHECK_RENDERED) $(CHECK_PIA)
	$(call announce,Launching the whole Plundarr fleet for a full-stack test voyage. 🏴‍☠️)
	@$(MAKE) --no-print-directory $(RESET_TEST_STACK) || { \
		$(call print_line_inline,$(COLOR_ERROR),Test-stack preparation failed.); \
		$(call print_detail_inline,$(COLOR_MUTED),Correct shutdown or example-file errors before retrying.); \
		exit 1; \
	}
	@status=0; \
	$(PLUNDARR_COMPOSE) up $(COMPOSE_UP_OPTIONS) || status=$$?; \
	if [ "$$status" -eq 0 ]; then \
		PLUNDARR_COMPOSE_FILE=$(COMPOSE_FILE) \
		PLUNDARR_ENV_FILE=$(COMPOSE_ENV_FILE) \
		PLUNDARR_STACK_WAIT_SECONDS=$(COMPOSE_STACK_WAIT) \
		$(PLUNDARR_STACK_WAIT_CMD) || status=$$?; \
	fi; \
	if [ "$$status" -eq 0 ]; then \
		PLUNDARR_COMPOSE_FILE=$(COMPOSE_FILE) \
		PLUNDARR_ENV_FILE=$(COMPOSE_ENV_FILE) \
		PLUNDARR_CONFIG_PATH=$(CONFIG_PATH)/gluetun/wireguard \
		PLUNDARR_GLUETUN_PATH=$(CONFIG_PATH)/gluetun \
		PLUNDARR_PRIVATEERR_SERVICE=$(PRIVATEERR_SERVICE) \
		PLUNDARR_GLUETUN_SERVICE=$(GLUETUN_SERVICE) \
		PLUNDARR_DOWNLOAD_SERVICES="$(E2E_DOWNLOAD_SERVICES)" \
		PLUNDARR_QBITTORRENT_SERVICE=$(VPN_QBITTORRENT_SERVICE) \
		PLUNDARR_WAIT_SECONDS=$(COMPOSE_STACK_WAIT) \
		$(PLUNDARR_VPN_TEST_CMD) || status=$$?; \
	fi; \
	if [ "$$status" -ne 0 ]; then \
		$(PLUNDARR_COMPOSE) ps; \
		$(PLUNDARR_COMPOSE) logs --tail=120; \
		if $(PLUNDARR_COMPOSE) down $(COMPOSE_DOWN_OPTIONS); then \
			$(MAKE) --no-print-directory $(RESTORE_VPN_EXAMPLES); \
		else \
			$(call print_line_inline,$(COLOR_ERROR),Could not stop the test stack; generated VPN files have been preserved.); \
			$(call print_detail_inline,$(COLOR_MUTED),Resolve Docker shutdown errors$(COMMA) then run make $(RESET_TEST_STACK) PRESET=$(PRESET).); \
		fi; \
	fi; \
	exit "$$status"

#
# $(DOCS_INSTALL): Ensures the pinned documentation toolchain is ready.
#
# Dependencies:
#   $(DOCS_INSTALL_STAMP) - Install tools when the pinned requirements change.
#
$(DOCS_INSTALL): $(DOCS_INSTALL_STAMP)

#
# $(DOCS): Builds the strict Plundarr developer documentation site.
#
# Dependencies:
#   $(DOCS_INSTALL) - Prepare the isolated MkDocs toolchain.
#
$(DOCS): $(DOCS_INSTALL)
	$(call announce,📚 Building the strict developer documentation site...)
	$(DOCS_MKDOCS) build --strict --site-dir "$(DOCS_SITE_PATH)"

#
# $(DOCS_SERVE): Starts the local developer documentation preview server.
#
# Dependencies:
#   $(DOCS_INSTALL) - Prepare the isolated MkDocs toolchain.
#
$(DOCS_SERVE): $(DOCS_INSTALL)
	$(call announce,📚 Serving developer documentation at http://$(DOCS_SERVE_ADDRESS)...)
	$(DOCS_MKDOCS) serve --dev-addr "$(DOCS_SERVE_ADDRESS)"

#
# $(DELETE_CONFIG): Deletes the complete generated config directory. This target
#                   is intentionally explicit because application state is lost.
#
# Dependencies: None.
#
$(DELETE_CONFIG):
	$(call announce_warning,Removing the complete Plundarr config hold. ☠️)
	rm -rf "$(CONFIG_PATH)"
	$(call announce_detail,Run make $(GENERATE) to regenerate selected service folders and seed files. 🗺️)

#
# $(DOCS_PYTHON_STAMP): Creates an isolated documentation environment with the
#                       exact supported Python release.
#
# Dependencies: None.
#
$(DOCS_PYTHON_STAMP):
	$(call announce,📚 Creating the isolated developer documentation toolchain...)
	@$(DOCS_PYTHON_SETUP_CMD) \
		--python-bin "$(DOCS_PYTHON_BIN)" \
		--python-version "$(DOCS_PYTHON_VERSION)" \
		--venv-path "$(DOCS_VENV)" \
		--python-target "$(DOCS_PYTHON_TARGET)" \
		--stamp-path "$(DOCS_PYTHON_STAMP)"

#
# $(DOCS_INSTALL_STAMP): Installs the hash-verified developer documentation
#                        toolchain when its requirements change.
#
# Dependencies:
#   $(DOCS_REQUIREMENTS) - Declare exact, hash-verified documentation packages.
#   $(DOCS_PYTHON_STAMP) - Provide the version-matched Python environment.
#
$(DOCS_INSTALL_STAMP): $(DOCS_REQUIREMENTS) | $(DOCS_PYTHON_STAMP)
	$(call announce,📦 Installing hash-verified developer documentation tools...)
	@$(DOCS_PIP_INSTALL)
	@touch "$(DOCS_INSTALL_STAMP)"
