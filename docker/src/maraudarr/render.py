#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# render.py: Generate Plundarr Compose, environment, and config artifacts.
#

"""Render selected services without discarding handwritten source comments."""

from __future__ import annotations

import base64
import errno
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from maraudarr.catalog import Catalog
from maraudarr.models import StackPlan
from maraudarr.text import (
    align_env_comments,
    aligned_yaml_lines,
    extract_footer,
    extract_foundation,
    extract_service,
    prune_unused_anchors,
    remove_comment_group,
    strip_yaml_key,
)

SWATCHARR_ROOT = "${SWATCHARR_CONFIG_PATH}/"
SWATCHARR_CLIENT_ALIASES = {"sonarr-anime": "sonarr", "whisparr-alt": "whisparr"}


class RenderError(RuntimeError):
    """Raised when generation or Compose validation fails."""


def render_header(plan: StackPlan) -> str:
    """Render the established header and selected-service manifest.

    Args:
        plan: Resolved stack plan supplying summary text and service order.

    Returns:
        Commented Compose header ending with one blank line.
    """
    summary = "\n".join(f"# {line}" if line else "#" for line in plan.preset.compose_summary)
    service_width = max(len(service.service) + 1 for service in plan.services) + 2
    services = "\n".join(
        f"#   - {(service.service + ':').ljust(service_width)}{service.url}"
        for service in plan.services
    )
    return (
        "#\n"
        "# Copyright 2025-2026 Scott Gigawatt\n"
        "#\n"
        "# SPDX-License-Identifier: Apache-2.0\n"
        "#\n"
        f"{summary}\n"
        "#\n"
        "# Services included:\n"
        f"{services}\n"
        "#\n\n"
    )


def _insert_gluetun_additions(block: str, selected: set[str]) -> str:
    """Insert downloader-specific Gluetun commands and published ports."""
    environment_entries: list[tuple[str, str]] = []
    port_entries: list[tuple[str, str]] = []
    if "qbittorrent" in selected:
        environment_entries.extend(
            [
                (
                    "QBITTORRENT_PORT_SYNC: ${QBITTORRENT_PORT_SYNC}",
                    "true synchronizes qBittorrent with the VPN lease; false skips updates",
                ),
                (
                    "QBITTORRENT_API_URL: ${QBITTORRENT_API_URL}",
                    "qBittorrent Web API inside Gluetun's shared network namespace",
                ),
                (
                    "QBITTORRENT_API_WAIT_SECONDS: ${QBITTORRENT_API_WAIT_SECONDS}",
                    "Maximum seconds to wait for the Web API",
                ),
                (
                    'VPN_PORT_FORWARDING_UP_COMMAND: /bin/sh -c "${GLUETUN_QBITTORRENT_PORT_FORWARDING_SCRIPT} up {{PORT}} {{VPN_INTERFACE}}"',
                    "Update qBittorrent when PIA assigns a forwarded port",
                ),
                (
                    'VPN_PORT_FORWARDING_DOWN_COMMAND: /bin/sh -c "${GLUETUN_QBITTORRENT_PORT_FORWARDING_SCRIPT} down"',
                    "Clear qBittorrent's forwarded port during shutdown",
                ),
            ]
        )
        port_entries.extend(
            [
                (
                    "- ${QBITTORRENT_WEBUI_PORT}:${QBITTORRENT_WEBUI_PORT}",
                    "Match host and application ports for qBittorrent CSRF checks",
                ),
            ]
        )
    if "sabnzbd" in selected:
        port_entries.append(("- ${SABNZBD_WEBUI_PORT}:8085", "SABnzbd web UI port"))
    if "nzbget" in selected:
        port_entries.append(("- ${NZBGET_WEBUI_PORT}:6789", "NZBGet web UI port"))

    if environment_entries:
        # Insert after the metadata settings without depending on inline comment spacing.
        anchor = next(
            line + "\n"
            for line in block.splitlines()
            if line.lstrip().startswith("PRIVATEERR_GLUETUN_API_KEY:")
        )
        insertion = (
            "\n      # Define downloader port-forwarding commands for Gluetun\n"
            + aligned_yaml_lines(environment_entries, 6)
            + "\n"
        )
        block = block.replace(anchor, anchor + insertion, 1)

    if port_entries:
        anchor = "    # Mount host directories into the container\n"
        insertion = (
            "    # Define downloader host and container ports\n"
            "    ports:\n" + aligned_yaml_lines(port_entries, 6) + "\n\n"
        )
        block = block.replace(anchor, insertion + anchor, 1)
    return block


def _prepare_service(
    block: str,
    service_id: str,
    selected: set[str],
    include_native_plex: bool,
    media_libraries: tuple[str, ...],
) -> str:
    """Apply service-specific conditional edits to one extracted chart."""
    if service_id == "gluetun":
        block = _insert_gluetun_additions(block, selected)

    # Cleanuparr can operate without its optional catalog recommendations.
    if service_id == "cleanuparr":
        block = strip_yaml_key(block, "depends_on")
    if service_id == "plex":
        library_variables = {
            "anime": "${HOST_ANIME_TV_PATH}",
            "movies": "${HOST_MOVIES_PATH}",
            "music": "${HOST_MUSIC_PATH}",
            "scenes": "${HOST_SCENES_PATH}",
            "tv": "${HOST_TV_PATH}",
        }
        included_libraries = set(media_libraries)
        if "lidarr" in selected:
            included_libraries.add("music")
        excluded_variables = {
            variable
            for library, variable in library_variables.items()
            if library not in included_libraries
        }
        block = "\n".join(
            line
            for line in block.splitlines()
            if not any(variable in line for variable in excluded_variables)
        )

    if service_id == "homepage":
        homepage_groups = {
            "Homepage Plex click target and widget": include_native_plex,
            "Homepage Tracearr click target and widget": "tracearr" in selected,
            "Homepage Tautulli click target and widget": "tautulli" in selected,
            "Homepage Radarr click target and widget": "radarr" in selected,
            "Homepage Sonarr click target and widget": "sonarr" in selected,
            "Homepage Lidarr click target and widget": "lidarr" in selected,
            "Homepage Calibre-Web Automated click target and widget": (
                "calibre-web-automated" in selected
            ),
            "Homepage Bazarr click target and widget": "bazarr" in selected,
            "Homepage Seerr click target and widget": "seerr" in selected,
            "Homepage Velvarr click target": "velvarr" in selected,
            "Homepage Cruisarr click target": "cruisarr" in selected,
            "Homepage Stash click target": "stash" in selected,
            "Homepage Swatcharr click target": "swatcharr" in selected,
            "Homepage Themerr click target": "themerr" in selected,
            "Homepage Audiobookshelf click target": "audiobookshelf" in selected,
            "Homepage Unpackerr click target": "unpackerr" in selected,
            "Homepage Jellyfin Vue click target": "jellyfin-vue" in selected,
            "Homepage Whisparr click target": "whisparr" in selected,
            "Homepage Whisparr Alt click target": "whisparr-alt" in selected,
            "Homepage Prowlarr click target and widget": "prowlarr" in selected,
            "Homepage qBittorrent click target and widget": "qbittorrent" in selected,
            "Homepage SABnzbd click target and widget": "sabnzbd" in selected,
            "Homepage NZBGet click target and widget": "nzbget" in selected,
            "Homepage Speedtest Tracker click target and widget": ("speedtest-tracker" in selected),
        }
        for heading, keep in homepage_groups.items():
            if not keep:
                block = remove_comment_group(block, heading)
        if "sonarr-anime" in selected:
            anchor = "\n      # Homepage Bazarr click target and widget"
            if anchor not in block:
                anchor = "\n    # Define the host and container ports"
            insertion = (
                "\n      # Homepage Sonarr Anime click target and widget\n"
                "      HOMEPAGE_VAR_SONARR_ANIME_HREF: ${HOMEPAGE_VAR_SONARR_ANIME_HREF}\n"
                "      HOMEPAGE_VAR_SONARR_ANIME_URL: ${HOMEPAGE_VAR_SONARR_ANIME_URL}:${SONARR_ANIME_WEBUI_PORT}\n"
                "      HOMEPAGE_VAR_SONARR_ANIME_KEY: ${HOMEPAGE_VAR_SONARR_ANIME_KEY}\n"
                "      HOMEPAGE_VAR_SONARR_ANIME_CONTAINER: ${COMPOSE_PROJECT_NAME}-sonarr-anime-${SONARR_ANIME_TAG}\n"
            )
            block = block.replace(anchor, insertion + anchor, 1)

        # Jellyfin widgets use the internal port independently of the preset host-port offset.
        if "jellyfin" in selected:
            anchor = "\n      # Homepage Speedtest Tracker click target and widget"
            if anchor not in block:
                anchor = "\n    # Define the host and container ports"
            insertion = (
                "\n      # Homepage Jellyfin click target and widget\n"
                "      HOMEPAGE_VAR_JELLYFIN_HREF: ${HOMEPAGE_VAR_JELLYFIN_HREF}\n"
                "      HOMEPAGE_VAR_JELLYFIN_URL: ${HOMEPAGE_VAR_JELLYFIN_URL}:8096\n"
                "      HOMEPAGE_VAR_JELLYFIN_KEY: ${HOMEPAGE_VAR_JELLYFIN_KEY}\n"
            )
            block = block.replace(anchor, insertion + anchor, 1)
        if "calibre-web-automated" in selected:
            anchor = "\n      # Homepage Speedtest Tracker click target and widget"
            if anchor not in block:
                anchor = "\n    # Define the host and container ports"
            insertion = (
                "\n      # Homepage Calibre-Web Automated click target and widget\n"
                "      HOMEPAGE_VAR_CWA_HREF: ${HOMEPAGE_VAR_CWA_HREF}\n"
                "      HOMEPAGE_VAR_CWA_URL: ${HOMEPAGE_VAR_CWA_URL}\n"
                "      HOMEPAGE_VAR_CWA_USER: ${HOMEPAGE_VAR_CWA_USER}\n"
                "      HOMEPAGE_VAR_CWA_PASS: ${HOMEPAGE_VAR_CWA_PASS}\n"
                "      HOMEPAGE_VAR_CWA_CONTAINER: ${COMPOSE_PROJECT_NAME}-calibre-web-automated-${CWA_TAG}\n"
            )
            block = block.replace(anchor, insertion + anchor, 1)
    return block.rstrip("\n") + "\n"


def _swatcharr_bundle(catalog: Catalog) -> tuple[str, list[Path]]:
    """Identify immutable program files separately from the operator's palette selection."""
    root = catalog.config_path(catalog.services["swatcharr"])
    digest = hashlib.sha256()
    files: list[Path] = []

    #
    # Ignore local caches and writable state when identifying immutable program files.
    #
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)

        if relative.parts[0] == "state" or not path.is_file():
            continue

        if "__pycache__" in relative.parts or any(part.startswith(".") for part in relative.parts):
            continue

        #
        # Include filenames and executable permissions so changes to startup hooks get a new mount.
        #
        digest.update(relative.as_posix().encode() + b"\0")
        digest.update(b"x" if path.stat().st_mode & 0o111 else b"-")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
        files.append(relative)

    return f"bundles/{digest.hexdigest()[:16]}", files


def _swatcharr_image_setting(environment: str, key: str) -> str:
    """Recognize literal image settings and rendered defaults without evaluating expressions."""
    match = re.search(rf"^{key}=(.*)$", environment, re.MULTILINE)
    if not match:
        return ""

    try:
        tokens = shlex.split(match[1], comments=True)
    except ValueError:
        return ""

    if len(tokens) != 1:
        return ""

    default = re.fullmatch(rf"\$\{{{key}:-([^}}]+)\}}", tokens[0])
    return os.environ.get(key) or (default[1] if default else tokens[0])


def _swatcharr_publishes_assets(catalog: Catalog, environment: str) -> bool:
    """Use the installed publisher contract only for verified project images."""
    image = _swatcharr_image_setting(environment, "SWATCHARR_IMAGE")
    images = {"ghcr.io/scottgigawatt/swatcharr", "docker.io/scottgigawatt/swatcharr"}
    if image not in images:
        return False

    tag = _swatcharr_image_setting(environment, "SWATCHARR_TAG")
    marker = catalog.config_path(catalog.services["swatcharr"]) / "integrations/.publish-dir-v1"
    if not marker.is_file():
        return False

    try:
        release = marker.read_text(encoding="ascii").strip()
    except UnicodeDecodeError:
        return False

    if not re.fullmatch(r"v?(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", release):
        return False

    #
    # The donor follows the stable channel. Only its exact tag is known for a pinned image.
    #
    return tag in {"latest", release.removeprefix("v")}


def _runtime_swatcharr_chart(block: str, app: str) -> str:
    """Mount fixed, same-origin paths for Swatcharr and participating clients."""
    if app == "swatcharr":
        return block.replace(
            "      SWATCHARR_ALLOWED_HOST:",
            "      SWATCHARR_PUBLISH_DIR: /published  # Asset export written at startup\n"
            "      SWATCHARR_ALLOWED_HOST:",
            1,
        ).replace(
            "    volumes:\n",
            f"    volumes:\n      - {SWATCHARR_ROOT}published:/published:rw  # Publish versioned browser assets\n",
            1,
        )

    client = SWATCHARR_CLIENT_ALIASES.get(app, app)
    block = block.replace(
        f"{SWATCHARR_ROOT}state:", f"{SWATCHARR_ROOT}published/selection/{client}:"
    )
    block = block.replace(f"{SWATCHARR_ROOT}hooks/", f"{SWATCHARR_ROOT}runtime/hooks/")
    block = block.replace(
        f"{SWATCHARR_ROOT}integrations/", f"{SWATCHARR_ROOT}runtime/integrations/"
    )
    block = block.replace(f"{SWATCHARR_ROOT}assets/shared:", f"{SWATCHARR_ROOT}runtime/shared:")
    block = re.sub(
        rf"{re.escape(SWATCHARR_ROOT)}assets/{client}:([^\n:]+?)/assets:ro[^\n]*",
        rf"{SWATCHARR_ROOT}published:\1/published:ro  # Serve versioned browser assets",
        block,
    )
    if client == "stash":
        block = block.replace(
            f"      - {SWATCHARR_ROOT}runtime/integrations/",
            f"      - {SWATCHARR_ROOT}runtime/stash:/config/plugins/swatcharr/assets:ro  # Serve the plugin loader\n"
            f"      - {SWATCHARR_ROOT}runtime/integrations/",
            1,
        )
    return block


def _swatcharr_chart(block: str, bundle: str, plan: StackPlan, *, name: str, runtime: bool) -> str:
    """Point each app at its selected Swatcharr mounting contract."""

    #
    # qBittorrent's alternate interface reads the publisher's per-app selection.
    #
    if "swatcharr" not in plan.service_ids or (name == "qbittorrent" and not runtime):
        block = "".join(
            line
            for line in block.splitlines(keepends=True)
            if SWATCHARR_ROOT not in line
            and not line.lstrip().startswith("- *whisparr-swatcharr-init")
        )
    elif runtime:
        block = _runtime_swatcharr_chart(block, name)
    else:
        block = re.sub(
            r"(\$\{SWATCHARR_CONFIG_PATH\}/)(?!state(?:/|:))",
            rf"\g<1>{bundle}/",
            block,
        )

        #
        # Servarr caches assets for a year. Change their public URLs when Maraudarr ships new styles.
        #
        public_root = "/UI/Content/swatcharr/"
        block = block.replace(public_root, f"{public_root}{Path(bundle).name}/")

    if name == "swatcharr":
        #
        # Identify this preset even without Homepage or with a custom Compose project name.
        #
        block = block.replace(
            'SWATCHARR_PRESET: ""', f"SWATCHARR_PRESET: {json.dumps(plan.preset.title)}"
        )
        block = block.replace(
            'SWATCHARR_SERVICES: ""', f'SWATCHARR_SERVICES: "{",".join(plan.service_ids)}"'
        )

    #
    # Keep the generated mount and environment groups readable after expanding their values.
    #
    def align_group(match: re.Match[str]) -> str:
        """Keep the generated group aligned after expanding its mount paths."""
        entries: list[tuple[str, str]] = []

        for line in match[0].splitlines():
            code, comment = line.split("#", 1)
            entries.append((code.strip(), comment.strip()))

        return aligned_yaml_lines(entries, indent=6)

    #
    # Measure the complete mount group again after optional paths are expanded or removed.
    #
    mount = r"      - (?:\$\{|/)[^\n#]+#[^\n]+"
    setting = r"      SWATCHARR_(?:PRESET|SERVICES|PUBLISH_DIR|ALLOWED_HOST):[^\n#]+#[^\n]+"
    groups = rf"(?<=    volumes:\n){mount}(?:\n{mount})*|^{setting}(?:\n{setting})*"
    return re.sub(groups, align_group, block, flags=re.MULTILINE)


def render_compose(
    catalog: Catalog,
    plan: StackPlan,
    *,
    include_podcasts: bool = False,
    runtime_swatcharr_assets: bool = False,
) -> str:
    """Render the complete comment-rich Compose file.

    Args:
        catalog: Validated source catalog containing templates and charts.
        plan: Resolved service selection in deterministic output order.
        include_podcasts: Whether Audiobookshelf has a configured podcast directory.
        runtime_swatcharr_assets: Whether to use stable mounts for Swatcharr's runtime export.

    Returns:
        A single Compose document with unresolved environment variables and
        project-owned comments preserved.

    Raises:
        TemplateError: If an owned Compose source no longer contains an
            expected service, foundation, footer, or comment group.
        OSError: If a required source file cannot be read.
    """
    base_source = catalog.source_path("templates/compose.yml").read_text()
    selected = set(plan.service_ids)
    include_native_plex = plan.preset.id == "plundarr" or "plex" in selected
    bundle = ""
    if "swatcharr" in selected and not runtime_swatcharr_assets:
        bundle = _swatcharr_bundle(catalog)[0]
    service_blocks: list[str] = []
    for service in plan.services:
        source = catalog.source_path(service.compose).read_text()
        for name in service.compose_services:
            block = extract_service(source, name)

            if SWATCHARR_ROOT in block:
                block = _swatcharr_chart(
                    block, bundle, plan, name=name, runtime=runtime_swatcharr_assets
                )

            if name == "audiobookshelf" and not include_podcasts:
                block = "\n".join(
                    line
                    for line in block.splitlines()
                    if "${AUDIOBOOKSHELF_PODCASTS_PATH}" not in line
                )
            service_blocks.append(
                _prepare_service(
                    block,
                    service.id if name == service.service else name,
                    selected,
                    include_native_plex,
                    plan.preset.media_libraries,
                )
            )

    # Compose supplies the project prefix; avoid explicit global volume names.
    volume_entries = [
        (f"{volume}: {{}}", description)
        for service in plan.services
        for volume, description in service.named_volumes.items()
    ]
    volume_section = (
        "\n#\n# Define the volumes section.\n#\nvolumes:\n"
        + aligned_yaml_lines(volume_entries, indent=2)
        + "\n"
        if volume_entries
        else ""
    )
    content = (
        "\n\n".join(block.rstrip("\n") for block in service_blocks)
        + "\n\n"
        + extract_footer(base_source)
        + volume_section
    )
    foundation = prune_unused_anchors(extract_foundation(base_source), content)
    return render_header(plan) + foundation + content


def _filter_homepage_env(
    section: str,
    selected: set[str],
    include_native_plex: bool,
) -> str:
    """Remove Homepage environment groups for unavailable integrations."""
    groups = {
        "Homepage Plex click-target and widget variables": include_native_plex,
        "Homepage Tracearr click-target and widget variables": "tracearr" in selected,
        "Homepage Tautulli click-target and widget variables": "tautulli" in selected,
        "Homepage Radarr click-target and widget variables": "radarr" in selected,
        "Homepage Sonarr click-target and widget variables": "sonarr" in selected,
        "Homepage Sonarr Anime click-target and widget variables": ("sonarr-anime" in selected),
        "Homepage Lidarr click-target and widget variables": "lidarr" in selected,
        "Homepage Jellyfin click-target and widget variables": "jellyfin" in selected,
        "Homepage Calibre-Web Automated click-target and widget variables": (
            "calibre-web-automated" in selected
        ),
        "Homepage Bazarr click-target and widget variables": "bazarr" in selected,
        "Homepage Seerr click-target and widget variables": "seerr" in selected,
        "Homepage Velvarr click-target variables": "velvarr" in selected,
        "Homepage Cruisarr click-target variables": "cruisarr" in selected,
        "Homepage Stash click-target variables": "stash" in selected,
        "Homepage Swatcharr click-target variables": "swatcharr" in selected,
        "Homepage Themerr click-target variables": "themerr" in selected,
        "Homepage Audiobookshelf click-target variables": "audiobookshelf" in selected,
        "Homepage Unpackerr click-target variables": "unpackerr" in selected,
        "Homepage Jellyfin Vue click-target variables": "jellyfin-vue" in selected,
        "Homepage Whisparr click-target variables": "whisparr" in selected,
        "Homepage Whisparr Alt click-target variables": "whisparr-alt" in selected,
        "Homepage Prowlarr click-target and widget variables": "prowlarr" in selected,
        "Homepage qBittorrent click-target and widget variables": ("qbittorrent" in selected),
        "Homepage SABnzbd click-target and widget variables": "sabnzbd" in selected,
        "Homepage NZBGet click-target and widget variables": "nzbget" in selected,
        "Homepage Speedtest Tracker click-target and widget variables": (
            "speedtest-tracker" in selected
        ),
    }

    # The Plundarr preset also offers a card for Plex running on a different host.
    if "plex" not in selected:
        section = section.replace("http://${HOMEPAGE_LAN_HOST}:32400", "http://host.or.ip:32400")

    for heading, keep in groups.items():
        if keep:
            continue
        section = remove_comment_group(section, heading, indent=0)
    return section.rstrip("\n") + "\n"


def _existing_values(path: Path) -> dict[str, str]:
    """Index existing assignment lines without evaluating their values."""
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    assignment = re.compile(r"^(?P<key>[A-Za-z_][A-Za-z0-9_]*)=")
    for line in path.read_text().splitlines():
        match = assignment.match(line)
        if match:
            values[match.group("key")] = line
    return values


def _assignment_keys(source: str) -> set[str]:
    """Return assignment names found at the start of environment lines."""
    assignment = re.compile(r"^(?P<key>[A-Za-z_][A-Za-z0-9_]*)=", re.MULTILINE)
    return {match.group("key") for match in assignment.finditer(source)}


def _upgrade_homepage_links(rendered: str, existing: dict[str, str]) -> None:
    """Refresh generated browser links while preserving explicit addresses and comments."""
    port_defaults = dict(
        re.findall(r'^([A-Z_]+_WEBUI_PORT)="\$\{\1:-(\d+)\}"', rendered, re.MULTILINE)
    )
    browser_links = re.finditer(
        r'^(HOMEPAGE_(?:VAR_\w+_HREF|EXTERNAL_URL|ALLOWED_HOSTS))="\$\{\1:-(?:https?://)?'
        r'(?:\$\{HOMEPAGE_LAN_HOST\}|host\.or\.ip):(\$\{\w+\}|32400)\}"',
        rendered,
        re.MULTILINE,
    )

    for link in browser_links:
        key, port = link.groups()
        saved = re.fullmatch(r'([^"]+="[^"]*")(\s+#.*)?', existing.get(key, ""))

        # Older generators used either the published port number or its environment reference.
        placeholder = link[0].replace("${HOMEPAGE_LAN_HOST}", "host.or.ip")
        port_key = port.removeprefix("${").removesuffix("}")
        previous_defaults = {
            placeholder,
            placeholder.replace(f":{port}", f":{port_defaults.get(port_key, port)}"),
        }

        # Removing local Plex restores the external card, unless the operator supplied its URL.
        if key == "HOMEPAGE_VAR_PLEX_HREF":
            previous_defaults.add(placeholder.replace("host.or.ip", "${HOMEPAGE_LAN_HOST}"))

        if saved and saved[1] in previous_defaults:
            existing[key] = link[0] + (saved[2] or "")


def _preserve_whisparr_image_settings(existing: dict[str, str]) -> None:
    """Keep the effective image and storage of stacks generated with earlier charts."""
    preview_v5 = re.fullmatch(
        r"""WHISPARR_CHANNEL=["']?v5-develop["']?(?:\s+#.*)?""",
        existing.get("WHISPARR_CHANNEL", ""),
    )
    for prefix in ("WHISPARR", "WHISPARR_ALT"):
        if preview_v5:
            for field in ("IMAGE", "TAG", "CONFIG_PATH"):
                key = f"{prefix}_{field}"
                old_key = f"{prefix}_V5_{field}"
                if old_key in existing:
                    value = existing[old_key].split("=", 1)[1]
                    existing[key] = f"{key}=" + value.replace("${" + old_key, "${" + key)

        # Released tag-only charts used hotio for every tag, including custom builds.
        if f"{prefix}_TAG" in existing and f"{prefix}_IMAGE" not in existing:
            key = f"{prefix}_IMAGE"
            existing[key] = f'{key}="${{{key}:-ghcr.io/hotio/whisparr}}"'


def _preserve_values(rendered: str, existing: dict[str, str]) -> str:
    """Replace rendered assignments with matching user-managed lines."""
    assignment = re.compile(r"^(?P<key>[A-Za-z_][A-Za-z0-9_]*)=")
    lines: list[str] = []
    for line in rendered.splitlines():
        match = assignment.match(line)
        if match and match.group("key") in existing:
            lines.append(existing[match.group("key")])
        else:
            lines.append(line)
    return "\n".join(lines).rstrip() + "\n"


def _preserve_inactive_values(
    rendered: str,
    existing: dict[str, str],
    known_keys: set[str],
) -> str:
    """Keep known settings when their service is temporarily unselected.

    Only keys owned by current catalog sources are retained. Unknown or removed
    settings are not carried forward indefinitely.
    """
    active_keys = _assignment_keys(rendered)
    inactive = [
        line
        for key, line in existing.items()
        if key != "COMPOSE_PROJECT_NAME" and key in known_keys and key not in active_keys
    ]
    if not inactive:
        return rendered
    return (
        rendered.rstrip()
        + "\n\n#\n"
        + "# Preserved values for services not selected in this stack\n"
        + "#\n"
        + "\n".join(inactive)
        + "\n"
    )


def _generate_first_run_secrets(rendered: str, existing: dict[str, str]) -> str:
    """Replace known placeholders only when no existing assignment is present."""
    generated = {
        "SPEEDTEST_TRACKER_APP_KEY": (
            "base64:" + base64.b64encode(secrets.token_bytes(32)).decode("ascii")
        ),
        "DUPLICATI_SETTINGS_ENCRYPTION_KEY": secrets.token_urlsafe(32),
        "DUPLICATI_WEBSERVICE_PASSWORD": secrets.token_urlsafe(18),
        "HOMEPAGE_AUTH_SECRET": secrets.token_urlsafe(32),
        "HOMEPAGE_AUTH_PASSWORD": secrets.token_urlsafe(24),
        "NZBGET_PASS": secrets.token_urlsafe(18),
        "PRIVATEERR_GLUETUN_API_KEY": secrets.token_hex(32),
        "TRACEARR_DB_PASSWORD": secrets.token_hex(32),
        "TRACEARR_JWT_SECRET": secrets.token_hex(32),
        "TRACEARR_COOKIE_SECRET": secrets.token_hex(32),
        "TRACEARR_AUTH_SECRET": secrets.token_hex(32),
        "VELVARR_SECRET_KEY": secrets.token_hex(32),
        "CRUISARR_SECRET_KEY": secrets.token_hex(32),
        "VELVARR_SETUP_SECRET": secrets.token_urlsafe(32),
        "CRUISARR_SETUP_SECRET": secrets.token_urlsafe(32),
    }
    for key, value in generated.items():
        if key in existing:
            continue
        rendered = re.sub(
            rf"^{re.escape(key)}=.*$",
            f'{key}="{value}"',
            rendered,
            count=1,
            flags=re.MULTILINE,
        )
    return rendered


def render_environment(
    catalog: Catalog,
    plan: StackPlan,
    existing_path: Path | None,
    generate_secrets: bool = True,
) -> str:
    """Render the selected environment while preserving user-managed values.

    Args:
        catalog: Validated catalog containing environment source fragments.
        plan: Resolved service selection in deterministic output order.
        existing_path: Existing ``.env`` file whose assignment lines should be
            preserved. No prior values are loaded when this value is absent.
        generate_secrets: Whether known first-run placeholders should receive
            cryptographically strong generated values.

    Returns:
        The complete environment document with a trailing newline.

    Raises:
        OSError: If a source or existing environment file cannot be read.
    """
    base_source = catalog.source_path("templates/environment.env").read_text()
    selected = set(plan.service_ids)
    include_plex_homepage = plan.preset.id == "plundarr" or "plex" in selected
    existing_project = existing_path is not None and existing_path.is_file()
    rendered_sections = [base_source]
    for service in plan.services:
        section = catalog.source_path(service.environment).read_text()

        # A standalone configuration generator has no Gluetun tunnel to monitor.
        if service.id == "privateerr" and "gluetun" not in selected:
            section = section.replace(
                "${PRIVATEERR_AUTO_RECOVER:-true}",
                "${PRIVATEERR_AUTO_RECOVER:-false}",
            )
        # A fresh paired stack can switch endpoints using the verified Gluetun build.
        # Existing stacks keep their image and opt in through their saved environment.
        if service.id == "privateerr" and (existing_project or "gluetun" not in selected):
            section = section.replace(
                "${PRIVATEERR_RECOVER_ON_PORT_FORWARD:-true}",
                "${PRIVATEERR_RECOVER_ON_PORT_FORWARD:-false}",
            )
        if service.id == "gluetun" and existing_project:
            section = re.sub(r"^GLUETUN_IMAGE_PIN=.*$", 'GLUETUN_IMAGE_PIN=""', section, flags=re.M)

        if service.id == "homepage":
            section = _filter_homepage_env(
                section,
                selected,
                include_plex_homepage,
            )
        rendered_sections.append(section)

    rendered = "\n\n".join(section.rstrip("\n") for section in rendered_sections)
    # Fresh environments inherit identity, network, and media defaults from
    # the selected preset. Existing user-managed values remain preserved below.
    media_root = plan.preset.media_root.rstrip("/")
    preset_defaults = {
        "COMPOSE_PROJECT_NAME": ("plundarr", plan.preset.project_name),
        "COMPOSE_NETWORK_SUBNET": ("172.20.0.0/16", plan.preset.network_subnet),
        "COMPOSE_NETWORK_IP_RANGE": (
            "172.20.5.0/24",
            plan.preset.network_ip_range,
        ),
        "COMPOSE_NETWORK_GATEWAY": (
            "172.20.5.254",
            plan.preset.network_gateway,
        ),
        "HOST_MOVIES_PATH": ("/volume1/plex/movies", f"{media_root}/movies"),
        "HOST_TV_PATH": ("/volume1/plex/tv", f"{media_root}/tv"),
        "HOST_ANIME_TV_PATH": (
            "/volume1/plex/anime-tv",
            f"{media_root}/anime-tv",
        ),
        "HOST_SCENES_PATH": ("/volume1/plex/scenes", f"{media_root}/scenes"),
        "JELLYFIN_DATA_PATH": ("/volume1/jellyfin", media_root),
        "STASH_DATA_PATH": ("/volume1/jellyfin", media_root),
        "STASH_CREATORS_PATH": (
            "/volume1/jellyfin/scenes/creators",
            f"{media_root}/scenes/creators",
        ),
        "STASH_RECYCLE_PATH": (
            "/volume1/jellyfin/recycle/stash",
            f"{media_root}/recycle/stash",
        ),
        "WHISPARR_DATA_PATH": ("/volume1/media/adult", media_root),
        "WHISPARR_IMPORT_PATH": ("/volume1/media/adult/import", f"{media_root}/import"),
        "WHISPARR_MOVIES_PATH": ("/volume1/media/adult/movies/main", f"{media_root}/movies/main"),
        "WHISPARR_SCENES_PATH": ("/volume1/media/adult/scenes/main", f"{media_root}/scenes/main"),
        "WHISPARR_RECYCLE_PATH": (
            "/volume1/media/adult/recycle/main",
            f"{media_root}/recycle/main",
        ),
        "WHISPARR_ALT_DATA_PATH": ("/volume1/media/adult", media_root),
        "WHISPARR_ALT_IMPORT_PATH": ("/volume1/media/adult/import", f"{media_root}/import"),
        "WHISPARR_ALT_MOVIES_PATH": (
            "/volume1/media/adult/movies/alt",
            f"{media_root}/movies/alt",
        ),
        "WHISPARR_ALT_SCENES_PATH": ("/volume1/media/adult/scenes/alt", f"{media_root}/scenes/alt"),
        "WHISPARR_ALT_RECYCLE_PATH": (
            "/volume1/media/adult/recycle/alt",
            f"{media_root}/recycle/alt",
        ),
    }
    for variable, (source_default, preset_default) in preset_defaults.items():
        rendered = rendered.replace(
            f"${{{variable}:-{source_default}}}",
            f"${{{variable}:-{preset_default}}}",
        )
    rendered = rendered.rstrip() + "\n"
    if plan.preset.host_port_offset:
        # Offset only variables that publish a host port in the resolved chart.
        # Internal service ports and host-network services remain unchanged.
        compose = render_compose(catalog, plan)
        published_variables = set(
            re.findall(
                r"^\s*-\s+\$\{([A-Z][A-Z0-9_]*PORT)\}:",
                compose,
                flags=re.MULTILINE,
            )
        )
        remapped_ports: dict[str, str] = {}
        for variable in published_variables:
            assignment = re.compile(
                rf'^{re.escape(variable)}="\$\{{{re.escape(variable)}:-(\d+)\}}"(?P<comment>\s+#.*)?$',
                flags=re.MULTILINE,
            )
            match = assignment.search(rendered)
            if not match:
                continue
            original_port = match.group(1)
            offset_port = str(int(original_port) + plan.preset.host_port_offset)
            if int(offset_port) > 65535:
                raise RenderError(
                    f"Preset '{plan.preset.id}' offsets {variable} beyond port 65535."
                )
            rendered = assignment.sub(
                f'{variable}="${{{variable}:-{offset_port}}}"{match.group("comment") or ""}',
                rendered,
                count=1,
            )
            remapped_ports[original_port] = offset_port
        for original_port, offset_port in remapped_ports.items():
            rendered = rendered.replace(
                f"host.or.ip:{original_port}",
                f"host.or.ip:{offset_port}",
            )
    existing = _existing_values(existing_path) if existing_path else {}
    _upgrade_homepage_links(rendered, existing)
    _preserve_whisparr_image_settings(existing)

    #
    # Keep the picker and its client bundle on the same release when using the generated tag.
    #
    if existing_path and "swatcharr" in selected and "SWATCHARR_TAG" in existing:
        sample = existing_path.with_name("example.env")
        if sample.is_file() and existing.get("SWATCHARR_TAG") == _existing_values(sample).get(
            "SWATCHARR_TAG"
        ):
            existing.pop("SWATCHARR_TAG", None)

    if generate_secrets:
        rendered = _generate_first_run_secrets(rendered, existing)
    rendered = _preserve_values(rendered, existing)
    all_sources = [base_source] + [
        catalog.source_path(service.environment).read_text()
        for service in catalog.services.values()
    ]
    known_keys = set[str]().union(*(_assignment_keys(source) for source in all_sources))
    rendered = _preserve_inactive_values(rendered, existing, known_keys)
    return align_env_comments(rendered)


def _homepage_card(source: str, label: str) -> str:
    """Extract one Homepage card by its project-owned display label."""
    marker = f"    - {label}:\n"
    start = source.find(marker)
    if start < 0:
        raise RenderError(f"Homepage card '{label}' was not found.")
    end = len(source)
    for next_marker in ("\n    - ", "\n- "):
        candidate = source.find(next_marker, start + len(marker))
        if candidate >= 0:
            end = min(end, candidate)
    return source[start:end].strip("\n")


def _filter_calendar(card: str, selected: set[str]) -> str:
    """Remove calendar integrations whose backing services are unselected."""
    lines: list[str] = []
    skip = False
    for line in card.splitlines():
        if line.startswith("            - type: "):
            integration = line.split(":", 1)[1].strip()
            skip = integration not in selected
        if not skip:
            lines.append(line)
    return "\n".join(lines)


def render_homepage_services(catalog: Catalog, plan: StackPlan) -> str:
    """Render Homepage groups and cards for selected integrations.

    Args:
        catalog: Validated catalog used to locate Homepage source fragments.
        plan: Resolved service selection controlling cards and calendar items.

    Returns:
        A complete Homepage ``services.yaml`` document.

    Raises:
        RenderError: If a required built-in card cannot be found.
        OSError: If a Homepage source fragment cannot be read.
    """
    homepage_root = catalog.source_path("services/homepage/config")
    source = (homepage_root / "services.base.yaml").read_text()
    source += (homepage_root / "services.footer.yaml").read_text()
    selected = set(plan.service_ids)
    include_plex_homepage = plan.preset.id == "plundarr" or "plex" in selected
    preamble = source[: source.find("- Media:")].rstrip()

    media_cards: list[str] = []
    if include_plex_homepage:
        media_cards.append(_homepage_card(source, "Plex"))
    for service_id, label in (
        ("radarr", "Radarr"),
        ("sonarr", "Sonarr"),
        ("lidarr", "Lidarr"),
        ("sonarr-anime", "Sonarr Anime"),
        ("bazarr", "Bazarr"),
        ("seerr", "Seerr"),
        ("velvarr", "Velvarr"),
        ("cruisarr", "Cruisarr"),
        ("themerr", "Themerr"),
        ("swatcharr", "Swatcharr"),
        ("whisparr", "Whisparr"),
        ("whisparr-alt", "Whisparr Alt"),
        ("jellyfin", "Jellyfin"),
        ("stash", "Stash"),
        ("audiobookshelf", "Audiobookshelf"),
        ("jellyfin-vue", "Jellyfin Vue"),
        ("calibre-web-automated", "Calibre-Web Automated"),
    ):
        if service_id not in selected:
            continue
        if service_id in {
            "sonarr-anime",
            "jellyfin",
            "stash",
            "jellyfin-vue",
            "audiobookshelf",
            "calibre-web-automated",
            "velvarr",
            "cruisarr",
            "themerr",
            "swatcharr",
            "whisparr",
            "whisparr-alt",
        }:
            fragment = homepage_root / "fragments" / f"{service_id}.yaml"
            media_cards.append(fragment.read_text().strip("\n"))
        else:
            media_cards.append(_homepage_card(source, label))

    data_cards: list[str] = []
    if selected.intersection({"radarr", "sonarr", "lidarr"}):
        data_cards.append(_filter_calendar(_homepage_card(source, "Calendar"), selected))
    if "tracearr" in selected:
        data_cards.append(_homepage_card(source, "Tracearr"))
    if "tautulli" in selected:
        data_cards.append(_homepage_card(source, "Tautulli"))

    download_cards: list[str] = []
    if "prowlarr" in selected:
        download_cards.append(_homepage_card(source, "Prowlarr"))
    for service_id, _label in (
        ("qbittorrent", "qBittorrent"),
        ("sabnzbd", "SABnzbd"),
        ("nzbget", "NZBGet"),
        ("unpackerr", "Unpackerr"),
    ):
        if service_id in selected:
            fragment = homepage_root / "fragments" / f"{service_id}.yaml"
            download_cards.append(fragment.read_text().strip("\n"))
    if "speedtest-tracker" in selected:
        download_cards.append(_homepage_card(source, "Speedtest Tracker"))

    groups: list[str] = []
    for title, cards in (
        ("Media", media_cards),
        ("Data", data_cards),
        ("Downloads", download_cards),
    ):
        if cards:
            groups.append(f"- {title}:\n" + "\n\n".join(cards))
    body = "\n\n".join(groups) if groups else "[]"
    return preamble + "\n\n" + body + "\n"


def _atomic_write(path: Path, content: str, mode: int | None = None) -> None:
    """Replace one text file atomically with predictable permissions.

    Temporary files are created beside the destination so ``os.replace`` stays
    on one filesystem. Environment files default to owner-only permissions.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w") as temporary_file:
            temporary_file.write(content)
        file_mode = mode if mode is not None else (0o600 if path.name == ".env" else 0o644)
        temporary_path.chmod(file_mode)
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _seed_config_tree(source_root: Path, destination_root: Path) -> None:
    """Copy safe config seeds while preserving existing application state.

    Generated Homepage assembly fragments never leave the source tree. Existing
    application files win, while project-owned README files may be refreshed to
    keep generated guidance current.
    """
    if not source_root.is_dir():
        return

    excluded_names = {"services.base.yaml", "services.footer.yaml", "services.yaml"}
    for source_path in sorted(source_root.rglob("*")):
        relative_path = source_path.relative_to(source_root)
        if "fragments" in relative_path.parts or source_path.name in excluded_names:
            continue

        destination_path = destination_root / relative_path
        if source_path.is_dir():
            destination_path.mkdir(parents=True, exist_ok=True)
            continue

        destination_path.parent.mkdir(parents=True, exist_ok=True)
        if destination_path.exists() and source_path.name != "README.md":
            continue

        # README files are documentation owned by Maraudarr rather than mutable
        # application state, so regeneration may safely refresh their content.
        if source_path.name == "README.md":
            _atomic_write(
                destination_path,
                source_path.read_text(),
                source_path.stat().st_mode & 0o777,
            )
            continue

        shutil.copyfile(source_path, destination_path)
        destination_path.chmod(source_path.stat().st_mode & 0o777)


def _write_swatcharr(catalog: Catalog, destination: Path) -> None:
    """Publish a complete, versioned bundle and preserve the deployment's writable state."""
    source = catalog.config_path(catalog.services["swatcharr"])
    if not (source / "state/selected.css").is_file():
        raise RenderError(
            "Swatcharr integration files are missing. Build and run the Maraudarr image."
        )

    revision, files = _swatcharr_bundle(catalog)
    bundle = destination / revision

    #
    # Complete each revision in a sibling directory before making it available for mounting.
    #
    if not bundle.exists():
        bundle.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=bundle.parent) as temporary:
            staged = Path(temporary) / "bundle"

            for relative in files:
                path = staged / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / relative, path)

            #
            # Two generators may finish the same immutable bundle at the same time.
            #
            try:
                staged.rename(bundle)
            except OSError as error:
                if error.errno not in {errno.EEXIST, errno.ENOTEMPTY} or not bundle.is_dir():
                    raise

    _write_swatcharr_state(source, destination)


def _write_runtime_swatcharr(catalog: Catalog, plan: StackPlan, destination: Path) -> None:
    """Seed trusted bootstrap files and prepare bind roots without changing live assets."""
    source = catalog.config_path(catalog.services["swatcharr"])
    bootstrap = catalog.source_path("services/swatcharr/runtime")
    for entry in bootstrap.rglob("*"):
        if entry.is_file():
            target = destination / "runtime" / entry.relative_to(bootstrap)
            _atomic_write(target, entry.read_text(), entry.stat().st_mode & 0o777)

    #
    # These donor files already use stable URLs and need no separate loader implementation.
    #
    for relative, name in (
        ("assets/shared/swatcharr.svg", "shared/swatcharr.svg"),
        ("assets/stash/load-theme.js", "stash/load-theme.js"),
        ("hooks/91-swatcharr.sh", "hooks/91-swatcharr.sh"),
    ):
        entry = source / relative
        _atomic_write(
            destination / "runtime" / name, entry.read_text(), entry.stat().st_mode & 0o777
        )
    published = destination / "published"
    published.mkdir(parents=True, exist_ok=True)
    if "qbittorrent" in plan.service_ids:
        #
        # Include the opt-in setup command beside the released preparer and loader.
        #
        setup = Path(__file__).with_name("qbittorrent_setup.py")
        _atomic_write(destination / "runtime/qbittorrent_setup.py", setup.read_text(), 0o644)
        for name in (
            "integrations/qbittorrent/prepare.py",
            "assets/shared/load-theme.js",
            "LICENSE",
        ):
            entry = source / name
            _atomic_write(
                destination / "runtime" / name, entry.read_text(), entry.stat().st_mode & 0o777
            )

        #
        # Prepare the nested mount targets before Docker mounts the Web UI read-only.
        #
        webui = destination / "qbittorrent-webui/private/swatcharr"
        for name in ("published", "state"):
            (webui / name).mkdir(parents=True, exist_ok=True)
        (published / "selection/qbittorrent").mkdir(parents=True, exist_ok=True)

    for service in plan.service_ids:
        chart = catalog.source_path(catalog.services[service].compose).read_text()
        if f"{SWATCHARR_ROOT}assets/" in chart:
            client = SWATCHARR_CLIENT_ALIASES.get(service, service)
            (published / "selection" / client).mkdir(parents=True, exist_ok=True)

    _write_swatcharr_state(source, destination)


def _write_swatcharr_state(source: Path, destination: Path) -> None:
    """Initialize the canonical selection only if the operator has no saved state."""
    selection = destination / "state/selected.css"

    #
    # Operator-owned selections survive regeneration even when packaged styles change.
    #
    if selection.exists() or selection.is_symlink():
        return

    palette = (source / "state/selected.css").read_bytes()
    selection.parent.mkdir(parents=True, exist_ok=True)

    #
    # Exclusive creation works on SMB and preserves a selection created by another writer.
    #
    try:
        output = selection.open("xb")
    except FileExistsError:
        return

    with output:
        try:
            os.fchmod(output.fileno(), 0o644)
            output.write(palette)
            output.flush()
        except OSError:
            #
            # Allow a retry after a failed write, preserving any replacement saved by the picker.
            #
            if os.path.samestat(os.fstat(output.fileno()), selection.lstat()):
                selection.unlink()
            raise


def _homepage_swatcharr(stylesheet: Path, seed: Path, enabled: bool) -> None:
    """Manage the shared import only while the dashboard uses its untouched stylesheet."""
    if stylesheet.is_symlink() or not stylesheet.is_file():
        return

    #
    # The checked-in Homepage seed supplies the same header in both generated stylesheets.
    #
    native = seed.read_text()
    themed = native.rstrip("\n") + '\n\n@import url("../../images/swatcharr/state/selected.css");\n'
    current = stylesheet.read_bytes()
    desired = themed if enabled else native

    #
    # Preserve every operator edit while allowing an empty dashboard stylesheet to opt in.
    #
    if current in (b"", native.encode(), themed.encode()) and current != desired.encode():
        _atomic_write(stylesheet, desired, stylesheet.stat().st_mode & 0o777)


def write_config(
    catalog: Catalog, plan: StackPlan, output_dir: Path, *, runtime_swatcharr_assets: bool = False
) -> Path:
    """Seed selected config directories and refresh generated Homepage cards.

    Existing application files are preserved; README seeds may be refreshed.
    Homepage ``services.yaml`` is always rendered from selected source fragments.

    Args:
        catalog: Validated catalog containing shared and service config seeds.
        plan: Resolved service selection controlling generated directories.
        output_dir: Plundarr project directory that owns ``config/``.
        runtime_swatcharr_assets: Whether Swatcharr publishes client assets on startup.

    Returns:
        Path to the generated or updated config root.

    Raises:
        RenderError: If a required Homepage card cannot be rendered.
        OSError: If directories or seed files cannot be created or copied.
    """
    config_path = output_dir / "config"
    config_path.mkdir(parents=True, exist_ok=True)
    _seed_config_tree(catalog.source_path("config"), config_path)

    for service in plan.services:
        if service.id == "swatcharr":
            destination = config_path / service.service
            if runtime_swatcharr_assets:
                _write_runtime_swatcharr(catalog, plan, destination)
            else:
                _write_swatcharr(catalog, destination)
            continue

        _seed_config_tree(
            catalog.config_path(service),
            config_path / service.service,
        )

    if "homepage" in plan.service_ids:
        _homepage_swatcharr(
            config_path / "homepage/custom.css",
            catalog.config_path(catalog.services["homepage"]) / "custom.css",
            "swatcharr" in plan.service_ids,
        )
        _atomic_write(
            config_path / "homepage" / "services.yaml",
            render_homepage_services(catalog, plan),
        )

    return config_path


def validate_compose(output_dir: Path) -> None:
    """Ask Docker Compose to validate a generated project pair.

    Args:
        output_dir: Directory containing ``docker-compose.yml`` and ``.env``.

    Raises:
        RenderError: If an installed Docker Compose command rejects the project.

    Note:
        Missing Docker Compose executables are tolerated so source-only
        environments can still render output. Any installed command that
        returns failure is treated as authoritative.
    """
    arguments = [
        "--env-file",
        str(output_dir / ".env"),
        "-f",
        str(output_dir / "docker-compose.yml"),
        "config",
        "--quiet",
    ]
    commands = (["docker", "compose", *arguments], ["docker-compose", *arguments])
    for command in commands:
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            continue
        if result.returncode:
            message = result.stderr.strip() or result.stdout.strip()
            raise RenderError(f"Docker Compose rejected the generated stack: {message}")
        return


def _ensure_themerr_key(plan: StackPlan, output_dir: Path, environment: str) -> None:
    """Create one private managed key, refusing to silently rekey existing state."""
    if "themerr" not in plan.service_ids:
        return

    # External paths are operator-owned; never interpret or populate their assignments.
    for variable, default_path in (
        ("THEMERR_CONFIG_PATH", "./config/themerr"),
        ("THEMERR_TOKEN_KEY_PATH", "./config/secrets/themerr-tokens.key"),
    ):
        match = re.search(rf"^{variable}=(.*)$", environment, re.MULTILINE)
        tokens = shlex.split(match.group(1), comments=True) if match else []
        value = tokens[0] if len(tokens) == 1 else ""
        if value not in {default_path, f"${{{variable}:-{default_path}}}"}:
            return

    key_path = output_dir / "config/secrets/themerr-tokens.key"
    if key_path.exists() or key_path.is_symlink():
        if not key_path.is_file():
            raise RenderError("Themerr token key must be an existing readable file.")
        try:
            valid_key = len(base64.urlsafe_b64decode(key_path.read_bytes().strip())) == 32
        except ValueError:
            valid_key = False
        if not valid_key:
            raise RenderError(
                "Themerr token key is invalid; restore the existing key instead of replacing it."
            )
        return

    state_path = output_dir / "config/themerr"
    if state_path.exists() and any(path.name != "README.md" for path in state_path.iterdir()):
        raise RenderError(
            "Themerr state exists without its managed encryption key. Restore "
            "config/secrets/themerr-tokens.key from backup before regenerating."
        )

    # Refuse a managed destination redirected outside the output by a directory link.
    if not key_path.parent.resolve().is_relative_to(output_dir.resolve()):
        raise RenderError(
            "Themerr managed key directory escapes the generated project; select an external key path."
        )

    # Exclusive creation never overwrites another generator's key or operator state.
    key_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return

    with os.fdopen(descriptor, "w") as key_file:
        key_file.write(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii") + "\n")


def write_stack(
    catalog: Catalog,
    plan: StackPlan,
    output_dir: Path,
) -> tuple[Path, Path, Path]:
    """Generate, validate, and write a complete Plundarr project.

    Compose and environment artifacts are staged and validated before their
    public paths are atomically replaced. Config seeds are installed before
    publication so the new mounts are available when the project is read.

    Args:
        catalog: Validated catalog providing templates and service sources.
        plan: Resolved service selection in deterministic generation order.
        output_dir: Directory that receives the generated Plundarr project.

    Returns:
        Paths to ``docker-compose.yml``, ``.env``, and the config directory.

    Raises:
        RenderError: If rendering requirements or Compose validation fail.
        OSError: If staging, writing, or replacing output files fails.
    """
    compose_path = output_dir / "docker-compose.yml"
    env_path = output_dir / ".env"
    example_env_path = output_dir / "example.env"
    environment = render_environment(catalog, plan, env_path)
    runtime_swatcharr_assets = "swatcharr" in plan.service_ids and _swatcharr_publishes_assets(
        catalog, environment
    )

    # A blank bind source is invalid in Compose, so omit the whole mount for books-only stacks.
    podcast_path = re.search(r"^AUDIOBOOKSHELF_PODCASTS_PATH=(.*)$", environment, re.MULTILINE)
    include_podcasts = (
        "audiobookshelf" in plan.service_ids
        and podcast_path is not None
        and not re.fullmatch(r"""\s*(?:""|'')?\s*(?:#.*)?""", podcast_path.group(1))
    )
    compose = render_compose(
        catalog,
        plan,
        include_podcasts=include_podcasts,
        runtime_swatcharr_assets=runtime_swatcharr_assets,
    )
    example_environment = render_environment(
        catalog,
        plan,
        None,
        generate_secrets=False,
    )
    if include_podcasts:
        # Keep the example usable with this Compose file without publishing the operator's path.
        example_environment = _preserve_values(
            example_environment,
            {"AUDIOBOOKSHELF_PODCASTS_PATH": 'AUDIOBOOKSHELF_PODCASTS_PATH="./podcasts"'},
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".maraudarr-build-", dir=output_dir) as staging:
        staging_dir = Path(staging)
        staged_compose = staging_dir / "docker-compose.yml"
        staged_env = staging_dir / ".env"
        staged_example_env = staging_dir / "example.env"
        _atomic_write(staged_compose, compose)
        _atomic_write(staged_env, environment)
        _atomic_write(staged_example_env, example_environment)
        validate_compose(staging_dir)
        _ensure_themerr_key(plan, output_dir, environment)

        #
        # Prepare the Swatcharr mount roots before publishing the Compose file.
        #
        config_path = write_config(
            catalog, plan, output_dir, runtime_swatcharr_assets=runtime_swatcharr_assets
        )
        os.replace(staged_compose, compose_path)
        os.replace(staged_env, env_path)
        os.replace(staged_example_env, example_env_path)

    return compose_path, env_path, config_path
