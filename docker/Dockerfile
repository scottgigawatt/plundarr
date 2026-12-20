#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# Dockerfile: Build the published Maraudarr image used to generate Plundarr
#             Docker Compose stacks and their service configuration folders.
#

#
# Default Alpine and Compose image tags plus the Maraudarr installation root.
# Build arguments can override each value.
#
ARG ALPINE_TAG=3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
ARG DOCKER_COMPOSE_TAG=v5.8.1@sha256:37ba7d58d1177e10aa5a1bd0053aab6b8c4e09f20f24f5f27b5684bd430164cb
ARG MARAUDARR_BIN_HOME=/maraudarr

#
# Stage 1 of 5: Copy the official Compose binary for the selected target platform.
# Docker maintains this build separately from Alpine's packaged client.
#
FROM docker/compose-bin:${DOCKER_COMPOSE_TAG} AS docker-compose

#
# Stage 2 of 5: Import Swatcharr's published, architecture-independent client integrations.
# Follow the stable channel so each Maraudarr build can pick up a Swatcharr release.
#
# hadolint ignore=DL3007
FROM ghcr.io/scottgigawatt/swatcharr:latest AS swatcharr

#
# Stage 3 of 5: Assemble the catalog for offline generation and host-side testing.
#
FROM scratch AS catalog
COPY catalog /catalog
COPY config /config
COPY services /services
COPY templates /templates

#
# Keep the picker in its own image. Only client assets, startup hooks, the state seed and
# their license notices are needed during offline generation.
#
COPY --from=swatcharr /opt/swatcharr/assets       /services/swatcharr/config/assets
COPY --from=swatcharr /opt/swatcharr/hooks        /services/swatcharr/config/hooks
COPY --from=swatcharr /opt/swatcharr/integrations /services/swatcharr/config/integrations
COPY --from=swatcharr /opt/swatcharr/state        /services/swatcharr/config/state
COPY --from=swatcharr /opt/swatcharr/LICENSE      /services/swatcharr/config/LICENSE

#
# Stage 4 of 5: Build the application environment separately so bootstrap tools
# are removed before the environment is copied into the runtime image.
# Alpine's Python standard-library bootstrap wheel remains in the runtime.
#
FROM alpine:${ALPINE_TAG} AS build

#
# Re-declare the Maraudarr installation root inside the build stage.
#
ARG MARAUDARR_BIN_HOME

#
# Put the isolated environment first so every Python command uses it.
#
ENV PATH=${MARAUDARR_BIN_HOME}/venv/bin:${PATH}

#
# Require the stable BusyBox, SQLite, Expat, and OpenSSL security fixes and install Python bootstrap tools.
#
RUN apk upgrade --no-cache && \
    apk add --no-cache python3 py3-pip \
        'busybox>=1.38.0-r13' 'sqlite-libs>=3.54.1-r1' 'libexpat>=2.11.0-r0' \
        'libcrypto3>=3.5.10-r0' 'libssl3>=3.5.10-r0' && \
    python3 -m venv "${MARAUDARR_BIN_HOME}/venv"

#
# Copy the exact, hash-verified runtime dependencies into the build stage.
#
COPY requirements.txt /tmp/maraudarr/requirements.txt

#
# Install only exact, hash-verified runtime dependencies.
#
RUN pip install \
        --disable-pip-version-check \
        --no-cache-dir \
        --require-hashes \
        --requirement /tmp/maraudarr/requirements.txt

#
# Copy the Maraudarr source package into the build stage.
#
COPY src /tmp/maraudarr/src

#
# Install the source package, create its command shim, and remove build tools.
#
RUN site_packages="$(python3 -c 'import site; print(site.getsitepackages()[0])')" && \
    mkdir -p "${site_packages}/maraudarr" && \
    cp -a /tmp/maraudarr/src/maraudarr/. "${site_packages}/maraudarr/" && \
    printf '%s\n' \
        '#!/bin/sh' \
        'exec python3 -m maraudarr.cli "$@"' \
        > "${MARAUDARR_BIN_HOME}/venv/bin/maraudarr" && \
    chmod +x "${MARAUDARR_BIN_HOME}/venv/bin/maraudarr" && \
    pip uninstall --yes setuptools pip && \
    rm -rf /tmp/maraudarr

#
# Stage 5 of 5: Assemble the minimal unprivileged runtime image from the
# specified Alpine release.
#
FROM alpine:${ALPINE_TAG}

#
# Re-declare the Alpine tag after FROM so labels can record the base image.
#
ARG ALPINE_TAG=3.25@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e

#
# Default install locations, runtime identity, and image metadata. Every value
# can be overridden by Docker Compose, Make, or the publication workflow.
#
ARG MARAUDARR_BIN_HOME=/maraudarr
ARG MARAUDARR_UID=1000
ARG MARAUDARR_GID=1000
ARG MARAUDARR_GROUP=maraudarr
ARG IMAGE_CREATED=unknown
ARG IMAGE_REVISION=unknown
ARG IMAGE_VERSION=latest

#
# Set application locations and predictable Python runtime behavior.
#
ENV MARAUDARR_BIN_HOME=${MARAUDARR_BIN_HOME} \
    MARAUDARR_CATALOG_ROOT=${MARAUDARR_BIN_HOME} \
    MARAUDARR_OUTPUT_ROOT=/output/dist \
    PATH=${MARAUDARR_BIN_HOME}/venv/bin:${PATH} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

#
# Add Open Container Initiative image labels. Container registries use these
# values to link the image to its source, documentation, license, and release.
#
LABEL org.opencontainers.image.title="Maraudarr" \
        org.opencontainers.image.description="Maraudarr generates polished, reusable Plundarr Docker Compose stacks from presets and selectable services." \
        org.opencontainers.image.url="https://github.com/scottgigawatt/plundarr" \
        org.opencontainers.image.documentation="https://github.com/scottgigawatt/plundarr/tree/main/docker#readme" \
        org.opencontainers.image.source="https://github.com/scottgigawatt/plundarr" \
        org.opencontainers.image.vendor="Scott Gigawatt" \
        org.opencontainers.image.licenses="Apache-2.0" \
        org.opencontainers.image.created="${IMAGE_CREATED}" \
        org.opencontainers.image.revision="${IMAGE_REVISION}" \
        org.opencontainers.image.version="${IMAGE_VERSION}" \
        org.opencontainers.image.base.name="docker.io/library/alpine:${ALPINE_TAG}"

#
# Require the stable BusyBox, SQLite, Expat, and OpenSSL security fixes and the build stage's Python.
# System pip stays in the build stage; Python retains its standard-library bootstrap wheel.
#
RUN apk upgrade --no-cache && \
    apk add --no-cache python3 \
        'busybox>=1.38.0-r13' 'sqlite-libs>=3.54.1-r1' 'libexpat>=2.11.0-r0' \
        'libcrypto3>=3.5.10-r0' 'libssl3>=3.5.10-r0'

#
# Copy the standalone Compose binary from its official image.
#
COPY --from=docker-compose /docker-compose /usr/local/bin/docker-compose

#
# Copy the installed application and exact, hash-verified dependencies from
# the disposable build stage.
#
COPY --from=build ${MARAUDARR_BIN_HOME}/venv ${MARAUDARR_BIN_HOME}/venv

#
# Copy the Maraudarr source package and its configuration templates into the
# runtime image so the entrypoint can generate a Plundarr stack and its service
# configuration folder.
#
COPY LICENSE                 /LICENSE
COPY --from=catalog /        ${MARAUDARR_BIN_HOME}/
COPY maraudarr-entrypoint.sh ${MARAUDARR_BIN_HOME}/maraudarr-entrypoint.sh

#
# Create the configurable unprivileged runtime account and secure the
# project-owned entrypoint.
#
RUN addgroup -S -g "${MARAUDARR_GID}" "${MARAUDARR_GROUP}" && \
    adduser -S -D -H -u "${MARAUDARR_UID}" -G "${MARAUDARR_GROUP}" maraudarr && \
    chmod +x "${MARAUDARR_BIN_HOME}/maraudarr-entrypoint.sh"

#
# Write generated files only to the mounted repository directory.
#
WORKDIR /output

#
# Use the unprivileged runtime account to generate Plundarr stacks.
#
USER ${MARAUDARR_UID}:${MARAUDARR_GID}

#
# Run Maraudarr through the project-owned signal-safe entrypoint.
#
ENTRYPOINT ["/maraudarr/maraudarr-entrypoint.sh"]

#
# Open Maraudarr's configurator when no command is supplied.
#
CMD ["configure"]
