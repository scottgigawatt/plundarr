#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_maraudarr.py: Test Maraudarr catalog resolution and generated artifacts.
#

"""Exercise stack selection, rendering, secrets, and config generation."""

from __future__ import annotations

import re
import tempfile
import unittest
from ipaddress import ip_network
from itertools import combinations
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import Mock, patch

from maraudarr.catalog import Catalog, CatalogError
from maraudarr.render import (
    RenderError,
    render_compose,
    render_environment,
    render_homepage_services,
    validate_compose,
    write_stack,
)
from maraudarr.text import extract_service


class MaraudarrTests(unittest.TestCase):
    """Exercise presets, dependencies, rendering, and value preservation."""

    def test_catalog_rejects_invalid_field_types(self) -> None:
        """Reject malformed TOML before conversion can hide invalid catalog values."""

        source = (self.catalog.root / "catalog/catalog.toml").read_text()

        # Change one field at a time so each malformed catalog fails for the intended reason.
        for original, replacement in (
            ("order = 100", "order = true"),
            ('requires = ["privateerr"]', 'requires = "privateerr"'),
            ('requires = ["privateerr"]', "requires = [42]"),
            ("order = 100", "order = 100\nnamed_volumes = { data = 42 }"),
        ):
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / "catalog").mkdir()

                # Require the fixture anchor to exist so a catalog edit cannot silently disable this case.
                self.assertIn(original, source)
                (root / "catalog/catalog.toml").write_text(source.replace(original, replacement, 1))

                with self.assertRaises(CatalogError):
                    Catalog(root)

    @classmethod
    def setUpClass(cls) -> None:
        """Load the shared service catalog once for this test class."""

        cls.catalog = Catalog(Path(__file__).resolve().parents[1])

    #
    # Preset and dependency resolution behavior.
    #
    def test_plundarr_preset_matches_the_documented_default(self) -> None:
        """Keep the Plundarr preset service order stable and documented."""

        plan = self.catalog.resolve("plundarr")
        environment = render_environment(
            self.catalog,
            plan,
            None,
            generate_secrets=False,
        )

        self.assertEqual(
            plan.service_ids,
            (
                "privateerr",
                "gluetun",
                "flaresolverr",
                "prowlarr",
                "qbittorrent",
                "radarr",
                "sonarr",
                "bazarr",
                "seerr",
                "calibre-web-automated",
                "cleanuparr",
                "speedtest-tracker",
                "apprise",
                "tracearr",
                "duplicati",
                "homepage",
                "watchtower",
            ),
        )
        self.assertNotIn("sonarr-anime", plan.service_ids)
        self.assertNotIn("lidarr", plan.service_ids)
        self.assertNotIn("recyclarr", plan.service_ids)
        self.assertNotIn("HOST_MUSIC_PATH", environment)

    def test_boudoirr_preset_reuses_the_shared_service_catalog(self) -> None:
        """Build Boudoirr from shared services without Plundarr-only edges."""

        plan = self.catalog.resolve("boudoirr")
        compose = render_compose(self.catalog, plan)

        self.assertEqual(
            plan.service_ids,
            (
                "privateerr",
                "gluetun",
                "flaresolverr",
                "prowlarr",
                "qbittorrent",
                "whisparr",
                "velvarr",
                "jellyfin",
                "stash",
                "cleanuparr",
                "watchtower",
            ),
        )
        self.assertNotIn("depends_on:", extract_service(compose, "cleanuparr"))
        self.assertIn("- *prowlarr-dependency", extract_service(compose, "whisparr"))
        self.assertIn("  jellyfin:", compose)
        self.assertNotIn("  plex:", compose)

    def test_whisparr_defaults_to_v5_develop(self) -> None:
        """Use the official development channel for new Boudoirr projects."""

        environment = render_environment(
            self.catalog,
            self.catalog.resolve("boudoirr"),
            None,
            generate_secrets=False,
        )

        self.assertIn('WHISPARR_TAG="${WHISPARR_TAG:-v5-develop}"', environment)
        self.assertNotIn('WHISPARR_TAG="${WHISPARR_TAG:-latest}"', environment)

    def test_automation_presets_support_optional_downloader_modes(self) -> None:
        """Keep torrent-only, Usenet-only, and combined modes selectable."""

        for preset_id in ("plundarr", "boudoirr"):
            with self.subTest(preset=preset_id, mode="torrent"):
                default = set(self.catalog.resolve(preset_id).service_ids)
                self.assertIn("qbittorrent", default)
                self.assertNotIn("sabnzbd", default)
                self.assertNotIn("nzbget", default)

            with self.subTest(preset=preset_id, mode="usenet"):
                usenet = set(
                    self.catalog.resolve(
                        preset_id,
                        add={"sabnzbd"},
                        remove={"qbittorrent", "cleanuparr"},
                    ).service_ids
                )
                self.assertIn("sabnzbd", usenet)
                self.assertNotIn("qbittorrent", usenet)

            with self.subTest(preset=preset_id, mode="combined"):
                combined = set(self.catalog.resolve(preset_id, add={"sabnzbd"}).service_ids)
                self.assertIn("qbittorrent", combined)
                self.assertIn("sabnzbd", combined)

    def test_watchtower_is_a_removable_automation_preset_default(self) -> None:
        """Default Watchtower in automation presets without making it core."""

        for preset_id in ("plundarr", "boudoirr"):
            with self.subTest(preset=preset_id):
                default = self.catalog.resolve(preset_id)
                removed = self.catalog.resolve(preset_id, remove={"watchtower"})

                self.assertIn("watchtower", default.service_ids)
                self.assertNotIn("watchtower", removed.service_ids)

    def test_calibre_web_automated_is_a_removable_plundarr_default(self) -> None:
        """Default CWA in Plundarr without making the ebook service core."""

        default = self.catalog.resolve("plundarr")
        removed = self.catalog.resolve(
            "plundarr",
            remove={"calibre-web-automated"},
        )

        self.assertIn("calibre-web-automated", default.service_ids)
        self.assertNotIn("calibre-web-automated", removed.service_ids)

    def test_portainer_preset_and_optional_service_contract(self) -> None:
        """Expose the LTS server with persistent data and configurable ports."""

        standalone = self.catalog.resolve("portainer")
        self.assertEqual(standalone.service_ids, ("portainer",))
        self.assertNotIn("portainer", self.catalog.resolve("plundarr").service_ids)

        # The same service contract must hold alone and when added to the complete stack.
        for plan in (standalone, self.catalog.resolve("plundarr", add={"portainer"})):
            with self.subTest(preset=plan.preset.id):
                compose = render_compose(self.catalog, plan)
                service = extract_service(compose, "portainer")
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)
                self.assertIn("image: portainer/portainer-ce:${PORTAINER_TAG}", service)
                self.assertIn("${PORTAINER_WEB_PORT}:9443", service)
                self.assertIn("${PORTAINER_EDGE_PORT}:8000", service)
                self.assertIn("${PORTAINER_CONFIG_PATH}:/data:rw", service)
                self.assertIn("/var/run/docker.sock:/var/run/docker.sock:rw", service)
                self.assertNotIn("exclude-from-watchtower-updates", service)
                self.assertNotIn("network_mode:", service)
                self.assertIn('PORTAINER_TAG="${PORTAINER_TAG:-lts}"', environment)
                self.assertIn('PORTAINER_WEB_PORT="${PORTAINER_WEB_PORT:-9443}"', environment)
                self.assertIn('PORTAINER_EDGE_PORT="${PORTAINER_EDGE_PORT:-8888}"', environment)

    def test_portainer_data_and_operator_settings_survive_regeneration(self) -> None:
        """Retain application-owned state and explicit image, path, and port choices."""

        plan = self.catalog.resolve("portainer")

        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            _, env_path, config_path = write_stack(self.catalog, plan, output)
            data_path = config_path / "portainer" / "portainer.db"

            # Populate application-owned data before regenerating with operator-selected settings.
            data_path.write_bytes(b"example application state")
            assignments = (
                'PORTAINER_TAG="lts"\n'
                'PORTAINER_CONFIG_PATH="./existing-portainer-data"\n'
                'PORTAINER_WEB_PORT="10443"\n'
                'PORTAINER_EDGE_PORT="10888"\n'
                'COMPOSE_NETWORK_SUBNET="172.30.0.0/16"\n'
                'COMPOSE_NETWORK_IP_RANGE="172.30.5.0/24"\n'
                'COMPOSE_NETWORK_GATEWAY="172.30.5.254"\n'
            )
            env_path.write_text(assignments)
            write_stack(self.catalog, plan, output)
            environment = env_path.read_text()

            for assignment in assignments.splitlines():
                self.assertIn(assignment, environment)

            self.assertEqual(data_path.read_bytes(), b"example application state")
            self.assertTrue((config_path / "portainer" / "README.md").is_file())

            # An external config override must not cause the generator to create or seed that path.
            self.assertFalse((output / "existing-portainer-data").exists())

    def test_watchtower_preset_selects_only_the_updater(self) -> None:
        """Keep the standalone updater focused and available for one-shot runs."""

        plan = self.catalog.resolve("watchtower")
        compose = render_compose(self.catalog, plan)
        environment = render_environment(
            self.catalog,
            plan,
            None,
            generate_secrets=False,
        )

        self.assertEqual(plan.service_ids, ("watchtower",))
        self.assertIn("image: nickfedor/watchtower:${WATCHTOWER_TAG}", compose)
        self.assertNotIn("DOCKER_API_VERSION", compose)
        self.assertIn('WATCHTOWER_TAG="${WATCHTOWER_TAG:-latest}"', environment)
        self.assertIn(
            'WATCHTOWER_INCLUDE_STOPPED="${WATCHTOWER_INCLUDE_STOPPED:-true}"',
            environment,
        )
        self.assertIn(
            'WATCHTOWER_REVIVE_STOPPED="${WATCHTOWER_REVIVE_STOPPED:-false}"',
            environment,
        )
        self.assertIn(
            'WATCHTOWER_NOTIFICATIONS="${WATCHTOWER_NOTIFICATIONS:-shoutrrr}"',
            environment,
        )

    def test_duplex_preset_matches_the_live_service_shape(self) -> None:
        """Keep Plex utilities faithful while leaving companions removable."""

        plan = self.catalog.resolve("duplex")
        compose = render_compose(self.catalog, plan)
        environment = render_environment(
            self.catalog,
            plan,
            None,
            generate_secrets=False,
        )

        self.assertEqual(
            plan.service_ids,
            (
                "kometa",
                "imagemaid",
                "themerr",
                "pattrmm",
                "notifiarr",
            ),
        )
        self.assertIn("image: kometateam/kometa:${KOMETA_TAG}", compose)
        self.assertIn("image: kometateam/imagemaid:${IMAGE_MAID_TAG}", compose)
        self.assertNotIn("  tautulli:", compose)
        self.assertIn("${KOMETA_CONFIG_PATH}:/config:rw", compose)
        self.assertIn("${IMAGEMAID_PLEX_PATH}:/plex:rw", compose)
        self.assertNotIn("  overlay-reset:", compose)
        self.assertNotIn("WATCHTOWER_DOCKER_CONFIG", compose)
        self.assertIn('KOMETA_TAG="${KOMETA_TAG:-latest}"', environment)
        self.assertNotIn("OVERLAY_RESET_DRY_RUN", environment)
        self.assertNotIn("  watchtower:", compose)

        # Maintenance stays opt-in and profile-gated so an ordinary stack launch cannot run it.
        selected = self.catalog.resolve("duplex", add={"overlay-reset"})
        tool = extract_service(render_compose(self.catalog, selected), "overlay-reset")
        self.assertRegex(tool, r"profiles: +# [^\n]+\n      - tools +#")
        self.assertIn('restart: "no"', tool)
        self.assertIn(
            'OVERLAY_RESET_DRY_RUN="${OVERLAY_RESET_DRY_RUN:-True}"',
            render_environment(self.catalog, selected, None, generate_secrets=False),
        )

    def test_pattrmm_neo_contract(self) -> None:
        """Render Neo's scheduler, external settings, and unprivileged identity."""

        plan = self.catalog.resolve("duplex")
        compose = render_compose(self.catalog, plan)
        chart = extract_service(compose, "pattrmm")
        environment = render_environment(self.catalog, plan, None, generate_secrets=False)

        for assignment in (
            'PATTRMM_TAG="${PATTRMM_TAG:-neo}"',
            'PATTRMM_TIMES="${PATTRMM_TIMES:-02:00,14:00}"',
            'PATTRMM_SETTINGS="${PATTRMM_SETTINGS:-settings.yml}"',
            'PATTRMM_SETTINGS_PATH="${PATTRMM_SETTINGS_PATH:-${KOMETA_CONFIG_PATH}/pattrmm}"',
        ):
            self.assertIn(assignment, environment)

        for setting in ("PATTRMM_TIMES", "PATTRMM_SETTINGS"):
            self.assertIn(f"{setting}: ${{{setting}}}", chart)

        self.assertIn("<<: *rootless-container", chart)
        self.assertNotRegex(chart, r"(?m)^\s+(user|group_add):")

        # Keep the inherited identity and supplementary group in the generated chart.
        rootless = compose.split("x-rootless-container: &rootless-container", 1)[1]
        rootless = rootless.split("\n\n", 1)[0]
        self.assertIn("user: ${DEFAULT_PUID}:${DEFAULT_PGID}", rootless)
        self.assertIn("group_add:", rootless)
        self.assertIn("- ${DEFAULT_GROUP}", rootless)

        for setting in ("PATTRMM_PUID", "PATTRMM_PGID"):
            self.assertNotIn(setting, compose)
            self.assertNotIn(setting, environment)

        self.assertIn("source: ${PATTRMM_SETTINGS_PATH}", chart)
        self.assertIn("target: /settings", chart)
        self.assertEqual(chart.count("read_only: true"), 2)
        self.assertEqual(chart.count("create_host_path: false"), 2)
        self.assertIn("${PATTRMM_CONFIG_PATH}/data:/data:rw", chart)
        self.assertIn("${KOMETA_CONFIG_PATH}:/config:rw", chart)
        self.assertNotIn("PATTRMM_TIME:", chart)
        self.assertNotIn("/preferences", chart)
        self.assertNotRegex(chart, r"(?m)^\s+(PUID|GUID):")

    def test_pattrmm_settings_remain_operator_owned(self) -> None:
        """Preserve private paths, Neo settings, and cache during regeneration."""

        plan = self.catalog.resolve("duplex")

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            settings = root / "external settings"
            settings.mkdir()
            settings_file = settings / "settings.yml"
            settings_file.write_text("libraries: {}\n")
            output = root / "deployment"
            _, env_path, config_path = write_stack(self.catalog, plan, output)
            data = config_path / "pattrmm" / "data"
            data.mkdir(exist_ok=True)
            cache = data / "operator-cache.json"

            # Exercise both externally managed settings and local cache preservation in one regeneration.
            cache.write_text('{"preserve": true}\n')
            assignments = (
                f'PATTRMM_SETTINGS_PATH="{settings}"\n'
                'PATTRMM_TIMES="01:30,13:30"\n'
                'PATTRMM_SETTINGS="settings.yml"\n'
                'PATTRMM_TAG="neo"\n'
            )
            env_path.write_text(assignments)
            write_stack(self.catalog, plan, output)

            for assignment in assignments.splitlines():
                self.assertIn(assignment, env_path.read_text())

            self.assertEqual(settings_file.read_text(), "libraries: {}\n")
            self.assertEqual(cache.read_text(), '{"preserve": true}\n')
            self.assertFalse((config_path / "pattrmm" / "settings").exists())
            self.assertFalse((config_path / "pattrmm" / "preferences").exists())

    def test_kometa_runtime_config_survives_regeneration(self) -> None:
        """Keep shared private configuration external and preserve its selection."""

        plan = self.catalog.resolve("duplex")
        default_environment = render_environment(self.catalog, plan, None, generate_secrets=False)
        self.assertIn(
            'KOMETA_RUNTIME_CONFIG_PATH="${KOMETA_RUNTIME_CONFIG_PATH:-'
            '${KOMETA_CONFIG_PATH}/config.yml}"',
            default_environment,
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            external = root / "external checkout"
            private = external / ".secrets" / "config.yml"
            private.parent.mkdir(parents=True)
            private.write_text("plex: {token: example}\n")
            output = root / "deployment"
            compose_path, env_path, config_path = write_stack(self.catalog, plan, output)
            assignments = (
                f'KOMETA_CONFIG_PATH="{external}"\nKOMETA_RUNTIME_CONFIG_PATH="{private}"\n'
            )
            env_path.write_text(assignments)
            write_stack(self.catalog, plan, output)

            for assignment in assignments.splitlines():
                self.assertIn(assignment, env_path.read_text())

            # Both consumers must bind the selected file without creating a missing external source.
            for service in ("kometa", "pattrmm"):
                chart = extract_service(compose_path.read_text(), service)
                self.assertIn("source: ${KOMETA_RUNTIME_CONFIG_PATH}", chart)
                self.assertIn("target: /config/config.yml", chart)
                self.assertIn("create_host_path: false", chart)

            self.assertEqual(private.read_text(), "plex: {token: example}\n")
            self.assertFalse((config_path / "kometa").exists())

    def test_duplex_companions_are_removable_but_core_utilities_are_not(self) -> None:
        """Preserve the requested core and default boundary for Duplex."""

        plan = self.catalog.resolve(
            "duplex",
            remove={
                "kometa",
                "imagemaid",
                "themerr",
                "pattrmm",
                "notifiarr",
                "watchtower",
                "overlay-reset",
            },
        )

        self.assertEqual(plan.service_ids, ("kometa", "imagemaid", "themerr"))

    def test_standalone_media_server_presets_select_one_core_service(self) -> None:
        """Keep standalone media-server presets deliberately focused."""

        self.assertEqual(self.catalog.resolve("jellyfin").service_ids, ("jellyfin",))
        self.assertEqual(self.catalog.resolve("plex").service_ids, ("plex",))
        self.assertEqual(
            self.catalog.resolve("calibre-web-automated").service_ids,
            ("calibre-web-automated",),
        )
        self.assertEqual(self.catalog.preset("jellyfin").media_libraries, ("movies", "tv"))
        self.assertEqual(self.catalog.preset("boudoirr").media_libraries, ("movies", "scenes"))

    def test_dependencies_are_added_before_the_requested_service(self) -> None:
        """Auto-add required services before their selected dependent."""

        plan = self.catalog.resolve("custom", selected={"qbittorrent"})

        self.assertEqual(plan.service_ids, ("privateerr", "gluetun", "qbittorrent"))
        self.assertEqual(set(plan.auto_added), {"privateerr", "gluetun"})

    def test_lidarr_and_recyclarr_add_their_integrated_service_chain(
        self,
    ) -> None:
        """Resolve both opt-in services with their integrated dependency edges."""

        plan = self.catalog.resolve(
            "custom",
            selected={"lidarr", "recyclarr"},
        )

        self.assertEqual(
            plan.service_ids,
            (
                "flaresolverr",
                "prowlarr",
                "radarr",
                "sonarr",
                "lidarr",
                "recyclarr",
            ),
        )
        self.assertEqual(
            set(plan.auto_added),
            {"flaresolverr", "prowlarr", "radarr", "sonarr"},
        )

    def test_nzbget_adds_the_vpn_foundation(self) -> None:
        """Route a custom NZBGet selection through Privateerr and Gluetun."""

        plan = self.catalog.resolve("custom", selected={"nzbget"})

        self.assertEqual(plan.service_ids, ("privateerr", "gluetun", "nzbget"))
        self.assertEqual(set(plan.auto_added), {"privateerr", "gluetun"})

    def test_explicit_addition_wins_over_preset_removal(self) -> None:
        """Honor an explicit service addition when remove also names it."""

        plan = self.catalog.resolve(
            "plundarr",
            add={"qbittorrent", "cleanuparr"},
            remove={"qbittorrent", "cleanuparr"},
        )

        self.assertIn("qbittorrent", plan.service_ids)
        self.assertIn("cleanuparr", plan.service_ids)

    def test_empty_custom_stack_is_rejected(self) -> None:
        """Reject custom voyages that would produce no services."""

        with self.assertRaisesRegex(CatalogError, "at least one service"):
            self.catalog.resolve("custom", selected=set())

    #
    # Generated Compose and environment rendering behavior.
    #
    def test_portainer_compose_keeps_only_used_shared_anchors(self) -> None:
        """Keep Portainer container defaults without unrelated anchors."""

        compose = render_compose(self.catalog, self.catalog.resolve("portainer"))
        self.assertEqual(
            re.findall(r"^x-[\w-]+: &([\w-]+)", compose, re.MULTILINE),
            ["default-container"],
        )
        self.assertNotIn("# Setup default healthcheck timing settings", compose)
        self.assertNotIn("# Setup default variables for arr-stack containers.", compose)
        self.assertIn("${PORTAINER_TAG}", compose)
        self.assertIn("# Define the networks section.", compose)

    def test_compose_keeps_comments_variables_and_selected_services(self) -> None:
        """Preserve source comments and variables for selected services."""

        plan = self.catalog.resolve(
            "plundarr",
            add={"apprise", "jellyfin", "nzbget", "sabnzbd", "sonarr-anime"},
        )

        compose = render_compose(self.catalog, plan)
        jellyfin = extract_service(compose, "jellyfin")

        self.assertTrue(
            compose.startswith(
                "#\n# Copyright 2025-2026 Scott Gigawatt\n#\n"
                "# SPDX-License-Identifier: Apache-2.0\n#\n"
            )
        )
        self.assertIn("# Services included:", compose)
        self.assertIn("# Define the 'apprise' service", compose)
        self.assertIn("# Define the 'jellyfin' service", compose)
        self.assertIn("${APPRISE_API_ONLY}", compose)
        self.assertIn("image: jellyfin/jellyfin:${JELLYFIN_TAG}", compose)
        self.assertNotIn("lscr.io/linuxserver/jellyfin", compose)
        self.assertIn("${JELLYFIN_WEBUI_PORT}:8096", compose)
        self.assertIn("${JELLYFIN_DATA_PATH}:/data:rw", jellyfin)
        self.assertNotIn("${HOST_MOVIES_PATH}:/movies", jellyfin)
        self.assertNotIn("${HOST_TV_PATH}:/tv", jellyfin)
        self.assertNotIn("${HOST_ANIME_TV_PATH}:/anime", jellyfin)
        self.assertIn("${SABNZBD_WEBUI_PORT}:8085", compose)
        self.assertIn("${NZBGET_WEBUI_PORT}:6789", compose)
        self.assertIn("/app/nzbget/nzbget", compose)
        self.assertIn("HOMEPAGE_VAR_NZBGET_USER", compose)
        self.assertIn("HOMEPAGE_VAR_SONARR_ANIME_KEY", compose)
        self.assertIn("HOMEPAGE_VAR_CWA_USER", compose)
        self.assertEqual(3, compose.count("*rootless-container"))
        self.assertIn("http://127.0.0.1:8000/status", compose)

    def test_environment_sections_follow_service_selection(self) -> None:
        """Render environment sections only for the resolved stack plan."""

        plan = self.catalog.resolve("plundarr", add={"apprise"}, remove={"qbittorrent"})

        with tempfile.TemporaryDirectory() as temporary_directory:
            env_path = Path(temporary_directory) / ".env"
            environment = render_environment(self.catalog, plan, env_path)

        self.assertIn("# Apprise notification environment variables", environment)
        self.assertNotIn("# qBittorrent environment variables", environment)
        self.assertNotIn("HOMEPAGE_VAR_QBITTORRENT_HREF", environment)
        self.assertNotIn("# NZBGet environment variables", environment)
        self.assertNotIn("HOMEPAGE_VAR_NZBGET_HREF", environment)
        self.assertLess(environment.index("PROWLARR_TAG"), environment.index("RADARR_TAG"))
        self.assertLess(
            environment.index("SPEEDTEST_TRACKER_TAG"), environment.index("APPRISE_TAG")
        )

    def test_privateerr_region_controls_follow_service_selection(self) -> None:
        """Expose region selection wherever the VPN dependency is generated."""

        for preset in self.catalog.presets:
            with self.subTest(preset=preset):
                plan = self.catalog.resolve(
                    preset, add={"qbittorrent"} if preset == "custom" else set()
                )
                compose = render_compose(self.catalog, plan)
                environment = render_environment(self.catalog, plan, None)

                # Presets without VPN dependencies must not inherit unrelated region controls.
                if "privateerr" not in plan.service_ids:
                    self.assertNotIn("PIA_PREFERRED_REGION", environment)
                    self.assertNotIn("PIA_AUTOCONNECT", environment)
                    self.assertNotIn("PREFERRED_REGION:", compose)
                    continue

                privateerr = extract_service(compose, "privateerr")
                self.assertIn("AUTOCONNECT: ${PIA_AUTOCONNECT}", privateerr)
                self.assertIn("PREFERRED_REGION: ${PIA_PREFERRED_REGION}", privateerr)
                self.assertIn('PIA_AUTOCONNECT="${PIA_AUTOCONNECT:-true}"', environment)
                self.assertIn(
                    'PIA_PREFERRED_REGION="${PIA_PREFERRED_REGION:-ca}"',
                    environment,
                )

    def test_privateerr_region_controls_survive_regeneration(self) -> None:
        """Add missing defaults while preserving both operator selection modes."""

        plan = self.catalog.resolve("plundarr")

        for autoconnect in ("true", "false"):
            for preferred_region in (None, "ca_vancouver"):
                with self.subTest(autoconnect=autoconnect, region=preferred_region):
                    original = f'PIA_AUTOCONNECT="{autoconnect}"\nPIA_USER="captain"\n'

                    if preferred_region is not None:
                        original += f'PIA_PREFERRED_REGION="{preferred_region}"\n'

                    with tempfile.TemporaryDirectory() as temporary_directory:
                        env_path = Path(temporary_directory) / ".env"
                        env_path.write_text(original)
                        environment = render_environment(
                            self.catalog, plan, env_path, generate_secrets=False
                        )

                    self.assertIn(f'PIA_AUTOCONNECT="{autoconnect}"', environment)
                    self.assertIn('PIA_USER="captain"', environment)

                    # Only a missing region receives the new default; explicit operator selections stay intact.
                    expected = (
                        f'PIA_PREFERRED_REGION="{preferred_region}"'
                        if preferred_region is not None
                        else 'PIA_PREFERRED_REGION="${PIA_PREFERRED_REGION:-ca}"'
                    )
                    self.assertIn(expected, environment)

    def test_lidarr_and_recyclarr_render_their_upstream_contracts(self) -> None:
        """Keep music automation and explicit synchronization integration-safe."""

        plan = self.catalog.resolve("plundarr", add={"lidarr", "recyclarr"})
        compose = render_compose(self.catalog, plan)
        environment = render_environment(
            self.catalog,
            plan,
            None,
            generate_secrets=False,
        )
        lidarr = extract_service(compose, "lidarr")

        # Inspect each service block separately to catch settings placed on the wrong application.
        recyclarr = extract_service(compose, "recyclarr")

        self.assertIn("lscr.io/linuxserver/lidarr:${LIDARR_TAG}", lidarr)
        self.assertIn("${HOST_MUSIC_PATH}:/music:rw", lidarr)
        self.assertIn("http://127.0.0.1:8686/ping", lidarr)
        self.assertIn("- *prowlarr-dependency", lidarr)
        self.assertIn("ghcr.io/recyclarr/recyclarr:${RECYCLARR_TAG}", recyclarr)
        self.assertRegex(recyclarr, r"profiles: +# [^\n]+\n      - tools +#")
        self.assertIn("${RECYCLARR_CONFIG_PATH}:/config:rw", recyclarr)
        self.assertNotIn("ports:", recyclarr)
        self.assertIn('RECYCLARR_TAG="${RECYCLARR_TAG:-9}"', environment)
        self.assertIn('entrypoint: ["/sbin/tini", "--", "recyclarr"]', recyclarr)
        self.assertIn('RECYCLARR_SERVER_URL: ""', recyclarr)
        self.assertIn('command: ["--help"]', recyclarr)
        self.assertIn(
            'HOST_MUSIC_PATH="${HOST_MUSIC_PATH:-/volume1/music/Music/Media/Music}"',
            environment,
        )

    def test_environment_keeps_operator_edit_guidance(self) -> None:
        """Keep concise source guidance beside values novice operators change."""

        environment = render_environment(
            self.catalog,
            self.catalog.resolve("plundarr"),
            None,
            generate_secrets=False,
        )

        self.assertIn("# Edit for your host: shared download root", environment)
        self.assertIn("# Edit for your host: run `id -u`", environment)
        self.assertIn("# Change only for a host-port conflict", environment)

    def test_preset_environment_defaults_match_each_deployment(self) -> None:
        """Give fresh presets distinct identities, networks, and media roots."""

        cases = {
            "plundarr": (
                "plundarr",
                "172.20.0.0/16",
                "/volume1/plex",
            ),
            "boudoirr": (
                "boudoirr",
                "172.21.0.0/16",
                "/volume1/jellyfin",
            ),
            "jellyfin": (
                "jellyfin",
                "172.22.0.0/16",
                "/volume1/jellyfin",
            ),
            "plex": (
                "plex",
                "172.23.0.0/16",
                "/volume1/plex",
            ),
            "calibre-web-automated": (
                "calibre-web-automated",
                "172.24.0.0/16",
                "/volume1/books/calibre",
            ),
            "duplex": (
                "duplex",
                "172.25.0.0/16",
                "/volume1/plex",
            ),
            "watchtower": (
                "watchtower",
                "172.26.0.0/16",
                "/volume1/plex",
            ),
            "portainer": (
                "portainer",
                "172.27.0.0/16",
                "/volume1/plex",
            ),
        }

        for preset_id, (project, subnet, media_root) in cases.items():
            with self.subTest(preset=preset_id):
                plan = self.catalog.resolve(preset_id)
                environment = render_environment(
                    self.catalog,
                    plan,
                    None,
                    generate_secrets=False,
                )

                self.assertIn(
                    f'COMPOSE_PROJECT_NAME="${{COMPOSE_PROJECT_NAME:-{project}}}"',
                    environment,
                )
                self.assertIn(
                    f'COMPOSE_NETWORK_SUBNET="${{COMPOSE_NETWORK_SUBNET:-{subnet}}}"',
                    environment,
                )
                self.assertIn(
                    f'HOST_MOVIES_PATH="${{HOST_MOVIES_PATH:-{media_root}/movies}}"',
                    environment,
                )

                if "jellyfin" in plan.service_ids:
                    self.assertIn(
                        f'JELLYFIN_DATA_PATH="${{JELLYFIN_DATA_PATH:-{media_root}}}"',
                        environment,
                    )

                if "whisparr" in plan.service_ids:
                    self.assertIn(
                        f'WHISPARR_DATA_PATH="${{WHISPARR_DATA_PATH:-{media_root}}}"',
                        environment,
                    )

    def test_fresh_presets_can_share_one_docker_host(self) -> None:
        """Keep project names, networks, containers, and host ports distinct."""

        preset_ids = (
            "plundarr",
            "boudoirr",
            "jellyfin",
            "plex",
            "calibre-web-automated",
            "duplex",
            "watchtower",
            "portainer",
            "custom",
        )
        plans = {
            preset_id: self.catalog.resolve(
                preset_id,
                selected={"homepage"} if preset_id == "custom" else None,
            )
            for preset_id in preset_ids
        }

        # Compare namespace allocations before checking the rendered container and port identities.
        project_names = [plan.preset.project_name for plan in plans.values()]
        networks = [ip_network(plan.preset.network_subnet) for plan in plans.values()]

        self.assertEqual(len(project_names), len(set(project_names)))
        self.assertTrue(all(network.is_private for network in networks))

        for first, second in combinations(networks, 2):
            self.assertFalse(first.overlaps(second), f"{first} overlaps {second}")

        container_names: dict[str, set[str]] = {}
        published_ports: dict[str, set[int]] = {}

        for preset_id, plan in plans.items():
            compose = render_compose(self.catalog, plan)
            environment = render_environment(
                self.catalog,
                plan,
                None,
                generate_secrets=False,
            )
            container_names[preset_id] = {
                name.replace("${COMPOSE_PROJECT_NAME}", plan.preset.project_name)
                for name in re.findall(r"^\s*container_name:\s+([^\s#]+)", compose, re.MULTILINE)
            }

            # Collect only published host-port variables, then resolve their documented environment defaults.
            port_variables = set(
                re.findall(
                    r"^\s*-\s+\$\{([A-Z][A-Z0-9_]*PORT)\}:",
                    compose,
                    re.MULTILINE,
                )
            )
            published_ports[preset_id] = {
                int(match.group(1))
                for variable in port_variables
                if (
                    match := re.search(
                        rf'^{re.escape(variable)}="\$\{{{re.escape(variable)}:-(\d+)\}}"(?:\s+#.*)?$',
                        environment,
                        re.MULTILINE,
                    )
                )
            }

        # Pairwise checks catch collisions between any two fresh presets sharing a Docker host.
        for first, second in combinations(preset_ids, 2):
            self.assertTrue(container_names[first].isdisjoint(container_names[second]))
            self.assertTrue(published_ports[first].isdisjoint(published_ports[second]))

        self.assertIn(8191, published_ports["plundarr"])
        self.assertIn(9696, published_ports["plundarr"])
        self.assertIn(8080, published_ports["plundarr"])
        self.assertIn(11011, published_ports["plundarr"])
        self.assertIn(18191, published_ports["boudoirr"])
        self.assertIn(19696, published_ports["boudoirr"])
        self.assertIn(18080, published_ports["boudoirr"])
        self.assertIn(21011, published_ports["boudoirr"])
        self.assertIn(16700, published_ports["boudoirr"])
        self.assertIn(18096, published_ports["boudoirr"])
        self.assertIn(28096, published_ports["jellyfin"])
        self.assertIn(48213, published_ports["calibre-web-automated"])
        self.assertIn(8213, published_ports["plundarr"])
        self.assertNotIn(8181, published_ports["duplex"])
        self.assertIn(3080, published_ports["plundarr"])
        self.assertIn(5454, published_ports["duplex"])
        self.assertIn(33000, published_ports["custom"])

        # Dashboard links must follow the same preset port offsets as the published application ports.
        boudoirr_homepage = render_environment(
            self.catalog,
            self.catalog.resolve("boudoirr", add={"homepage"}),
            None,
            generate_secrets=False,
        )
        self.assertIn(
            'HOMEPAGE_VAR_QBITTORRENT_HREF="${HOMEPAGE_VAR_QBITTORRENT_HREF:-http://${HOMEPAGE_LAN_HOST}:${QBITTORRENT_WEBUI_PORT}}"',
            boudoirr_homepage,
        )

    def test_preset_networks_follow_the_private_sequence(self) -> None:
        """Keep preset subnet, pool, and gateway allocations predictable."""

        expected_octets = {
            "plundarr": 20,
            "boudoirr": 21,
            "jellyfin": 22,
            "plex": 23,
            "calibre-web-automated": 24,
            "duplex": 25,
            "watchtower": 26,
            "portainer": 27,
            "custom": 28,
        }

        self.assertEqual(set(expected_octets), set(self.catalog.presets))
        self.assertEqual(list(expected_octets.values()), list(range(20, 29)))

        for preset_id, octet in expected_octets.items():
            preset = self.catalog.preset(preset_id)

            with self.subTest(preset=preset_id):
                self.assertEqual(preset.network_subnet, f"172.{octet}.0.0/16")
                self.assertEqual(preset.network_ip_range, f"172.{octet}.5.0/24")
                self.assertEqual(preset.network_gateway, f"172.{octet}.5.254")

    def test_existing_boudoirr_port_values_survive_a_rebuild(self) -> None:
        """Preserve operator-selected ports instead of applying a fresh offset."""

        with tempfile.TemporaryDirectory() as temporary_directory:
            env_path = Path(temporary_directory) / ".env"
            existing_port = 'QBITTORRENT_WEBUI_PORT="${QBITTORRENT_WEBUI_PORT:-28080}"'
            env_path.write_text(existing_port + "\n")
            environment = render_environment(
                self.catalog,
                self.catalog.resolve("boudoirr"),
                env_path,
                generate_secrets=False,
            )

        self.assertIn(existing_port, environment)
        self.assertNotIn(
            'QBITTORRENT_WEBUI_PORT="${QBITTORRENT_WEBUI_PORT:-18080}"',
            environment,
        )

    def test_existing_environment_values_survive_a_rebuild(self) -> None:
        """Preserve user-managed environment values across regeneration."""

        plan = self.catalog.resolve("plundarr", add={"nzbget"})

        with tempfile.TemporaryDirectory() as temporary_directory:
            env_path = Path(temporary_directory) / ".env"
            env_path.write_text(
                'PIA_USER="captain"\n'
                'TZ="Pacific/Honolulu"\n'
                'SPEEDTEST_TRACKER_APP_KEY="base64:keep-this-key"\n'
                'DUPLICATI_WEBSERVICE_PASSWORD="keep-this-password"\n'  # pragma: allowlist secret
                'NZBGET_PASS="keep-this-nzbget-password"\n'  # pragma: allowlist secret
                'SONARR_CONFIG_PATH="${SONARR_CONFIG_PATH:-./config/sonarr}"\n'
            )
            environment = render_environment(self.catalog, plan, env_path)

        self.assertIn('PIA_USER="captain"', environment)
        self.assertIn('TZ="Pacific/Honolulu"', environment)
        self.assertIn('SPEEDTEST_TRACKER_APP_KEY="base64:keep-this-key"', environment)
        self.assertIn(
            'DUPLICATI_WEBSERVICE_PASSWORD="keep-this-password"',  # pragma: allowlist secret
            environment,
        )
        self.assertIn(
            'NZBGET_PASS="keep-this-nzbget-password"',  # pragma: allowlist secret
            environment,
        )
        self.assertIn(
            'SONARR_CONFIG_PATH="${SONARR_CONFIG_PATH:-./config/sonarr}"',
            environment,
        )

    def test_new_environment_receives_secure_application_secrets(self) -> None:
        """Generate non-placeholder secrets for a new environment file."""

        plan = self.catalog.resolve("plundarr", add={"nzbget"})

        with tempfile.TemporaryDirectory() as temporary_directory:
            environment = render_environment(
                self.catalog,
                plan,
                Path(temporary_directory) / ".env",
            )

        # Check each application's credential format without depending on random generated values.
        speedtest_key = next(
            line
            for line in environment.splitlines()
            if line.startswith("SPEEDTEST_TRACKER_APP_KEY=")
        )
        duplicati_key = next(
            line
            for line in environment.splitlines()
            if line.startswith("DUPLICATI_SETTINGS_ENCRYPTION_KEY=")
        )
        duplicati_password = next(
            line
            for line in environment.splitlines()
            if line.startswith("DUPLICATI_WEBSERVICE_PASSWORD=")
        )
        nzbget_password = next(
            line for line in environment.splitlines() if line.startswith("NZBGET_PASS=")
        )
        self.assertRegex(speedtest_key, r'^SPEEDTEST_TRACKER_APP_KEY="base64:[A-Za-z0-9+/]{43}="$')
        self.assertNotIn("change-me", duplicati_key)
        self.assertNotIn("changeme", duplicati_password)
        self.assertRegex(nzbget_password, r'^NZBGET_PASS="[A-Za-z0-9_-]{20,}"$')
        self.assertNotIn("changeme", nzbget_password)

    def test_homepage_lan_links_upgrade_only_generated_placeholders(self) -> None:
        """Adopt old generated links while retaining off-host URLs, widgets and explicit ports."""

        plan = self.catalog.resolve("custom", add={"homepage", "radarr", "sonarr", "themerr"})
        previous = (
            'HOMEPAGE_LAN_HOST="nas.lan"\n'
            'HOMEPAGE_VAR_RADARR_HREF="${HOMEPAGE_VAR_RADARR_HREF:-http://host.or.ip:37878}"  # local movie UI\n'
            'HOMEPAGE_VAR_SONARR_HREF="${HOMEPAGE_VAR_SONARR_HREF:-http://host.or.ip:54321}"\n'
            'HOMEPAGE_VAR_THEMERR_HREF="${HOMEPAGE_VAR_THEMERR_HREF:-https://host.or.ip:${THEMERR_WEBUI_PORT}}"\n'
            'HOMEPAGE_VAR_RADARR_URL="http://radarr.internal"\n'
            'HOMEPAGE_EXTERNAL_URL="https://home.example.com"\n'
            'HOMEPAGE_ALLOWED_HOSTS="home.example.com"\n'
            'RADARR_WEBUI_PORT="48888"\n'
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text(previous)
            result = render_environment(self.catalog, plan, path, generate_secrets=False)

            # Replay only the browser settings from this fixture to check a second regeneration.
            fixture_keys = {line.partition("=")[0] for line in previous.splitlines()}
            upgraded_settings = {
                line.partition("=")[0]: line
                for line in result.splitlines()
                if line.partition("=")[0] in fixture_keys
            }

            with patch("maraudarr.render._existing_values", return_value=upgraded_settings):
                self.assertEqual(
                    result, render_environment(self.catalog, plan, path, generate_secrets=False)
                )

            # A project with untouched login placeholders can also switch by setting just the host.
            path.write_text(
                'HOMEPAGE_EXTERNAL_URL="${HOMEPAGE_EXTERNAL_URL:-http://host.or.ip:${HOMEPAGE_WEBUI_PORT}}"\n'
                'HOMEPAGE_ALLOWED_HOSTS="${HOMEPAGE_ALLOWED_HOSTS:-host.or.ip:33000}"\n'
            )
            upgraded = render_environment(self.catalog, plan, path, generate_secrets=False)
            self.assertIn("http://${HOMEPAGE_LAN_HOST}:${HOMEPAGE_WEBUI_PORT}", upgraded)
            self.assertIn(
                "HOMEPAGE_ALLOWED_HOSTS:-${HOMEPAGE_LAN_HOST}:${HOMEPAGE_WEBUI_PORT}", upgraded
            )

        self.assertIn('http://${HOMEPAGE_LAN_HOST}:${RADARR_WEBUI_PORT}}"', result)
        self.assertIn("# local movie UI", result)
        self.assertIn('https://${HOMEPAGE_LAN_HOST}:${THEMERR_WEBUI_PORT}}"', result)

        for line in previous.splitlines():
            if not line.startswith(("HOMEPAGE_VAR_RADARR_HREF=", "HOMEPAGE_VAR_THEMERR_HREF=")):
                self.assertIn(line, result)

        # Plundarr's external Plex card and bookmarks still need their own destinations.
        external = render_environment(self.catalog, self.catalog.resolve("plundarr"), None)
        self.assertIn(
            'HOMEPAGE_VAR_PLEX_HREF="${HOMEPAGE_VAR_PLEX_HREF:-http://host.or.ip:32400}"', external
        )
        self.assertIn(
            'HOMEPAGE_VAR_WIKI_HREF="${HOMEPAGE_VAR_WIKI_HREF:-http://host.or.ip}"', external
        )

    def test_homepage_plex_link_follows_local_service_selection(self) -> None:
        """Keep explicit Plex URLs while switching the generated card between local and external."""

        local = self.catalog.resolve("plundarr", add={"plex"})
        external = self.catalog.resolve("plundarr")
        local_link = (
            'HOMEPAGE_VAR_PLEX_HREF="${HOMEPAGE_VAR_PLEX_HREF:-http://${HOMEPAGE_LAN_HOST}:32400}"'
        )
        external_link = (
            'HOMEPAGE_VAR_PLEX_HREF="${HOMEPAGE_VAR_PLEX_HREF:-http://host.or.ip:32400}"'
        )
        custom_link = 'HOMEPAGE_VAR_PLEX_HREF="https://plex.example.org"'

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"

            # A user may add or remove local Plex when regenerating an existing Plundarr preset.
            for plan, previous, expected in (
                (external, local_link, external_link),
                (local, external_link, local_link),
                (external, custom_link, custom_link),
                (local, custom_link, custom_link),
            ):
                with self.subTest(previous=previous, expected=expected):
                    path.write_text(f"{previous}  # Plex browser address\n")
                    result = render_environment(self.catalog, plan, path, generate_secrets=False)
                    self.assertRegex(
                        result, rf"(?m)^{re.escape(expected)} +# Plex browser address$"
                    )

    def test_homepage_password_login_survives_generation_and_migration(self) -> None:
        """Add authentication to old deployments without rotating existing values."""

        plan = self.catalog.resolve("custom", selected={"homepage"})
        compose = render_compose(self.catalog, plan)
        keys = ("HOMEPAGE_AUTH_SECRET", "HOMEPAGE_AUTH_PASSWORD")
        example = render_environment(self.catalog, plan, None, generate_secrets=False)

        for key in (*keys, "HOMEPAGE_AUTH_ENABLED", "HOMEPAGE_EXTERNAL_URL"):
            self.assertIn(f"{key}: ${{{key}}}", compose)

        for key in keys:
            self.assertIn(f'{key}="${{{key}:-}}"', example)

        self.assertIn('HOMEPAGE_AUTH_ENABLED="${HOMEPAGE_AUTH_ENABLED:-true}"', example)
        self.assertIn("http://127.0.0.1:3000/api/healthcheck", compose)
        self.assertIn(
            'HOMEPAGE_EXTERNAL_URL="${HOMEPAGE_EXTERNAL_URL:-http://${HOMEPAGE_LAN_HOST}:${HOMEPAGE_WEBUI_PORT}}"',
            example,
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            env_path = Path(temporary_directory) / ".env"

            # Model an older deployment that has host validation but no native password-login settings.
            old_values = 'HOMEPAGE_ALLOWED_HOSTS="homepage.example.com"\n'
            env_path.write_text(old_values)
            migrated = render_environment(self.catalog, plan, env_path)
            self.assertIn(old_values, migrated)
            generated: dict[str, str] = {}

            for key in keys:
                match = re.search(rf'^{key}="([A-Za-z0-9_-]{{32,}})"$', migrated, re.MULTILINE)
                assert match is not None
                generated[key] = match.group(1)

            self.assertNotEqual(*generated.values())

            # Separate deployments need distinct credentials, and examples must never contain those values.
            fresh = render_environment(self.catalog, plan, None)

            for value in generated.values():
                self.assertNotIn(value, fresh)
                self.assertNotIn(value, example)

            # Keep generated credentials in memory while exercising preservation.
            assignments = {
                line.split("=", 1)[0]: line
                for line in migrated.splitlines()
                if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", line)
            }

            with patch("maraudarr.render._existing_values", return_value=assignments):
                self.assertEqual(migrated, render_environment(self.catalog, plan, env_path))

            # Keep explicit URL and quoted password overrides intact, including dollar signs and hashes.
            overrides = (
                'HOMEPAGE_EXTERNAL_URL="https://homepage.example.com"\n'
                "HOMEPAGE_AUTH_PASSWORD='operator-$-and-#-password'\n"  # pragma: allowlist secret
            )
            env_path.write_text(old_values + overrides)
            updated = render_environment(self.catalog, plan, env_path)

            for line in overrides.splitlines():
                self.assertIn(line, updated)

        without_homepage = render_environment(self.catalog, self.catalog.resolve("boudoirr"), None)

        for key in keys:
            self.assertNotIn(key, without_homepage)

    def test_unselected_service_values_survive_preset_changes(self) -> None:
        """Carry inactive service values through preset changes and back."""

        plundarr = self.catalog.resolve("plundarr")
        boudoirr = self.catalog.resolve("boudoirr")
        expected_value = 'DUPLICATI_TAG="preserve-this-tag"'

        with tempfile.TemporaryDirectory() as temporary_directory:
            env_path = Path(temporary_directory) / ".env"
            env_path.write_text(expected_value + "\n")

            second_environment = render_environment(self.catalog, boudoirr, env_path)
            self.assertIn(
                "# Preserved values for services not selected in this stack",
                second_environment,
            )
            self.assertIn(expected_value, second_environment)
            env_path.write_text(
                "#\n"
                "# Preserved values for services not selected in this stack\n"
                "#\n"
                f"{expected_value}\n"
            )

            # Switch back to the original preset without duplicating its previously inactive setting.
            restored_environment = render_environment(self.catalog, plundarr, env_path)
            self.assertIn(expected_value, restored_environment)
            self.assertEqual(restored_environment.count(expected_value), 1)

    #
    # Docker Compose validation behavior.
    #
    @patch("maraudarr.render.subprocess.run")
    def test_compose_validation_prefers_the_docker_plugin(self, run: Mock) -> None:
        """Prefer the common Docker CLI plugin when it is installed."""

        run.return_value = CompletedProcess([], 0, "", "")

        validate_compose(Path("/tmp/plundarr-output"))

        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["docker", "compose"])
        self.assertEqual(command[-2:], ["config", "--quiet"])
        run.assert_called_once()

    @patch("maraudarr.render.subprocess.run")
    def test_compose_validation_falls_back_to_the_standalone_binary(
        self,
        run: Mock,
    ) -> None:
        """Use standalone Compose when the Docker CLI is not installed."""

        # Only a missing Docker executable should trigger the standalone Compose fallback.
        run.side_effect = [
            FileNotFoundError,
            CompletedProcess([], 0, "", ""),
        ]

        validate_compose(Path("/tmp/plundarr-output"))

        self.assertEqual(run.call_count, 2)
        plugin_command = run.call_args_list[0].args[0]
        standalone_command = run.call_args_list[1].args[0]
        self.assertEqual(plugin_command[:2], ["docker", "compose"])
        self.assertEqual(standalone_command[0], "docker-compose")
        self.assertEqual(plugin_command[2:], standalone_command[1:])

    @patch("maraudarr.render.subprocess.run")
    def test_compose_validation_tolerates_missing_executables(
        self,
        run: Mock,
    ) -> None:
        """Allow source-only rendering when neither Compose command exists."""

        run.side_effect = FileNotFoundError

        validate_compose(Path("/tmp/plundarr-output"))

        self.assertEqual(run.call_count, 2)

    @patch("maraudarr.render.subprocess.run")
    def test_compose_validation_rejects_invalid_output(self, run: Mock) -> None:
        """Treat a failure from an installed Compose command as authoritative."""

        # An installed validator rejecting the chart is a real error, not a reason to try another binary.
        run.return_value = CompletedProcess([], 1, "", "invalid stack")

        with self.assertRaisesRegex(RenderError, "invalid stack"):
            validate_compose(Path("/tmp/plundarr-output"))

        run.assert_called_once()

    #
    # Homepage card and variable selection behavior.
    #
    def test_homepage_fragments_join_the_correct_service_groups(self) -> None:
        """Place selected Homepage cards in their intended service groups."""

        plan = self.catalog.resolve(
            "plundarr",
            add={"audiobookshelf", "unpackerr", "jellyfin", "nzbget", "sonarr-anime", "tautulli"},
        )
        homepage = render_homepage_services(self.catalog, plan)

        # Inspect group boundaries so a valid card cannot pass merely by appearing elsewhere on the page.
        media_group = homepage[: homepage.index("- Data:")]
        downloads_group = homepage[homepage.index("- Downloads:") :]
        self.assertIn("- Jellyfin:", media_group)
        self.assertIn("- Audiobookshelf:", media_group)
        self.assertIn("- Unpackerr:", downloads_group)
        self.assertIn("- Calibre-Web Automated:", media_group)
        self.assertIn("- Sonarr Anime:", media_group)
        self.assertIn("{{HOMEPAGE_VAR_SONARR_ANIME_CONTAINER}}", media_group)
        self.assertIn("- qBittorrent:", downloads_group)
        self.assertIn("- NZBGet:", downloads_group)
        self.assertIn("{{HOMEPAGE_VAR_QBITTORRENT_CONTAINER}}", downloads_group)
        self.assertNotIn("- Jellyfin:", downloads_group)

    def test_optional_audio_and_extraction_services_run_independently(self) -> None:
        """Keep each add-on selectable alone and preserve its storage and port contract."""
        for service_id, port, mounts in (
            (
                "audiobookshelf",
                13378,
                (
                    "${AUDIOBOOKSHELF_CONFIG_PATH}:/config:rw",
                    "${AUDIOBOOKSHELF_METADATA_PATH}:/metadata:rw",
                    "${AUDIOBOOKSHELF_BOOKS_PATH}:/audiobooks:ro",
                ),
            ),
            ("unpackerr", 5656, ("${HOST_TORRENTS_DOWNLOADS_PATH}:/downloads/torrents:rw",)),
        ):
            with self.subTest(service=service_id):
                plan = self.catalog.resolve("custom", selected={service_id})
                self.assertEqual(plan.service_ids, (service_id,))
                chart = render_compose(self.catalog, plan)
                for mount in mounts:
                    self.assertIn(mount, chart)

                variable = service_id.upper() + "_WEBUI_PORT"
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)
                self.assertIn(
                    f"${{{variable}:-{port + plan.preset.host_port_offset}}}", environment
                )
                self.assertNotIn(service_id, self.catalog.resolve("plundarr").service_ids)

    def test_audiobookshelf_only_mounts_a_configured_podcast_path(self) -> None:
        """Generate books alone, opt into podcasts, then return to the books-only stack."""
        plan = self.catalog.resolve("custom", selected={"audiobookshelf"})
        mount = "${AUDIOBOOKSHELF_PODCASTS_PATH}:/podcasts:rw"

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            compose, env, _ = write_stack(self.catalog, plan, output)
            self.assertIn(
                'AUDIOBOOKSHELF_BOOKS_PATH="${AUDIOBOOKSHELF_BOOKS_PATH:-/volume1/audiobooks}"',
                env.read_text(),
            )
            self.assertIn(
                'AUDIOBOOKSHELF_INTERNAL_PORT="${AUDIOBOOKSHELF_INTERNAL_PORT:-8080}"',
                env.read_text(),
            )
            self.assertNotIn("/podcasts", compose.read_text())

            for path, enabled in (
                ('"/media/podcast downloads"', True),
                ('""  # Books only', False),
            ):
                with self.subTest(path=path):
                    env.write_text(f"AUDIOBOOKSHELF_PODCASTS_PATH={path}\n")
                    write_stack(self.catalog, plan, output)
                    self.assertIn(
                        f"AUDIOBOOKSHELF_PODCASTS_PATH={path.split('  #')[0]}", env.read_text()
                    )
                    self.assertEqual(mount in compose.read_text(), enabled)
                    self.assertNotIn(
                        "/media/podcast downloads", (output / "example.env").read_text()
                    )

    def test_custom_homepage_omits_unselected_cards_and_variables(self) -> None:
        """Exclude cards and variables for services outside a custom plan."""

        plan = self.catalog.resolve("custom", selected={"homepage"})

        compose = render_compose(self.catalog, plan)
        homepage = render_homepage_services(self.catalog, plan)

        with tempfile.TemporaryDirectory() as temporary_directory:
            environment = render_environment(
                self.catalog,
                plan,
                Path(temporary_directory) / ".env",
            )

        self.assertNotIn("HOMEPAGE_VAR_RADARR", compose)
        self.assertNotIn("HOMEPAGE_VAR_PLEX", compose)
        self.assertNotIn("HOMEPAGE_VAR_NZBGET", compose)
        self.assertNotIn("HOMEPAGE_VAR_TAUTULLI", compose)
        self.assertNotIn("HOMEPAGE_VAR_CWA", compose)
        self.assertNotIn("HOMEPAGE_VAR_LIDARR", compose)
        self.assertNotIn("HOMEPAGE_VAR_RADARR", environment)
        self.assertNotIn("HOMEPAGE_VAR_PLEX", environment)
        self.assertNotIn("HOMEPAGE_VAR_NZBGET", environment)
        self.assertNotIn("HOMEPAGE_VAR_TAUTULLI", environment)
        self.assertNotIn("HOMEPAGE_VAR_CWA", environment)
        self.assertNotIn("HOMEPAGE_VAR_LIDARR", environment)
        self.assertNotIn("- Radarr:", homepage)
        self.assertNotIn("- Plex:", homepage)
        self.assertNotIn("- NZBGet:", homepage)
        self.assertNotIn("- Tautulli:", homepage)
        self.assertNotIn("- Calibre-Web Automated:", homepage)
        self.assertNotIn("- Lidarr:", homepage)
        self.assertTrue(homepage.endswith("[]\n"))

    def test_homepage_tautulli_card_requires_the_tautulli_service(self) -> None:
        """Do not render a phantom Tautulli card for Plex-only stacks."""

        plex_only = self.catalog.resolve(
            "custom",
            selected={"homepage", "plex"},
        )
        with_tautulli = self.catalog.resolve(
            "custom",
            selected={"homepage", "plex", "tautulli"},
        )

        self.assertNotIn(
            "- Tautulli:",
            render_homepage_services(self.catalog, plex_only),
        )
        tautulli_homepage = render_homepage_services(self.catalog, with_tautulli)
        self.assertIn("- Tautulli:", tautulli_homepage)
        self.assertNotIn("container: tautulli-latest", tautulli_homepage)

    def test_lidarr_homepage_card_and_calendar_follow_selection(self) -> None:
        """Render Lidarr variables, widget, and calendar only with Lidarr."""

        plan = self.catalog.resolve(
            "custom",
            selected={"homepage", "lidarr"},
        )
        compose = render_compose(self.catalog, plan)
        environment = render_environment(
            self.catalog,
            plan,
            None,
            generate_secrets=False,
        )
        homepage_service = extract_service(compose, "homepage")
        homepage = render_homepage_services(self.catalog, plan)

        # Widget traffic stays on the internal port while browser links use the published host port.
        self.assertIn(
            "HOMEPAGE_VAR_LIDARR_URL: ${HOMEPAGE_VAR_LIDARR_URL}:8686",
            homepage_service,
        )
        self.assertNotIn(
            "HOMEPAGE_VAR_LIDARR_URL: ${HOMEPAGE_VAR_LIDARR_URL}:${LIDARR_WEBUI_PORT}",
            homepage_service,
        )
        self.assertIn(
            'LIDARR_WEBUI_PORT="${LIDARR_WEBUI_PORT:-38686}"',
            environment,
        )
        self.assertIn(
            'HOMEPAGE_VAR_LIDARR_HREF="${HOMEPAGE_VAR_LIDARR_HREF:-http://${HOMEPAGE_LAN_HOST}:${LIDARR_WEBUI_PORT}}"',
            environment,
        )
        self.assertIn("HOMEPAGE_VAR_LIDARR_CONTAINER", compose)
        self.assertIn("HOMEPAGE_VAR_LIDARR_KEY", environment)
        self.assertIn("- Lidarr:", homepage)
        self.assertIn("type: lidarr", homepage)
        self.assertIn("service_name: Lidarr", homepage)
        self.assertNotIn("service_name: Radarr", homepage)
        self.assertNotIn("service_name: Sonarr", homepage)

    #
    # Catalog source and generated style enforcement.
    #
    def test_container_names_include_project_service_and_image_tag(self) -> None:
        """Keep every explicit container name unique across projects and tags."""

        compose = render_compose(
            self.catalog,
            self.catalog.resolve("custom", selected=set(self.catalog.services)),
        )

        # Inspect expanded Compose groups as well as services that map to a single container.
        for name in (
            name for service in self.catalog.services.values() for name in service.compose_services
        ):
            block = extract_service(compose, name)
            tag_match = re.search(
                r"^\s*image:.*\$\{([A-Z][A-Z0-9_]*_TAG)\}",
                block,
                re.MULTILINE,
            )

            with self.subTest(service=name):
                assert tag_match is not None
                tag_variable = tag_match.group(1)
                self.assertIn(
                    f"container_name: ${{COMPOSE_PROJECT_NAME}}-{name}-${{{tag_variable}}}",
                    block,
                )

    def test_service_identity_comments_are_aligned(self) -> None:
        """Align comments in every service image and container identity block."""

        identity_keys = (
            "<<:",
            "image:",
            "container_name:",
            "hostname:",
            "network_mode:",
        )

        for service, name in (
            (entry, name)
            for entry in self.catalog.services.values()
            for name in entry.compose_services
        ):
            source = extract_service(self.catalog.source_path(service.compose).read_text(), name)

            # Limit alignment checks to one logical identity block rather than the entire service chart.
            block = source.split("# Docker image and container information", 1)[1]
            block = block.split("\n\n", 1)[0]
            comment_columns = {
                line.index("#")
                for line in block.splitlines()
                if line.strip().startswith(identity_keys) and "#" in line
            }

            with self.subTest(service=name):
                self.assertEqual(
                    len(comment_columns),
                    1,
                    f"Service '{name}' identity comments are not aligned.",
                )

    def test_inline_comments_have_two_spaces_before_the_hash(self) -> None:
        """Require two spaces before every generated inline comment."""

        compose = render_compose(
            self.catalog,
            self.catalog.resolve("custom", selected=set(self.catalog.services)),
        )

        for line_number, line in enumerate(compose.splitlines(), start=1):
            if "#" not in line or line.lstrip().startswith("#"):
                continue

            hash_index = line.find("#")
            self.assertGreaterEqual(
                len(line[:hash_index]) - len(line[:hash_index].rstrip(" ")),
                2,
                f"Inline comment spacing failed on generated line {line_number}: {line}",
            )

    def _healthcheck_chart(self, service_id: str, source: str) -> str:
        """Inspect inherited family probes as well as directly declared service probes."""
        anchor = {
            "sonarr": "sonarr-healthcheck",
            "sonarr-anime": "sonarr-healthcheck",
            "whisparr": "whisparr-healthcheck",
            "whisparr-alt": "whisparr-healthcheck",
        }.get(service_id)
        if anchor is None:
            return source

        foundation = self.catalog.source_path("templates/compose.yml").read_text()
        return foundation.split(f"x-{anchor}: &{anchor}", 1)[1].split("\n\n", 1)[0]

    def test_application_anchors_follow_independent_instance_selection(self) -> None:
        """Shared probes and scratch mounts must survive pruning without adding another instance."""
        for service_id, family, port in (
            ("sonarr", "sonarr", 8989),
            ("sonarr-anime", "sonarr", 8989),
            ("whisparr", "whisparr", 6969),
            ("whisparr-alt", "whisparr", 6969),
        ):
            with self.subTest(service=service_id):
                plan = self.catalog.resolve("custom", selected={service_id})
                compose = render_compose(self.catalog, plan)
                chart = extract_service(compose, service_id)

                # The selected instance keeps its required indexer and only its family's shared block.
                self.assertIn("- *prowlarr-dependency", chart)
                self.assertIn("x-prowlarr-dependency: &prowlarr-dependency", compose)
                dependency = compose.split("x-prowlarr-dependency: &prowlarr-dependency", 1)[1]
                dependency = dependency.split("\n\n", 1)[0]
                self.assertIn("condition: service_healthy", dependency)
                self.assertIn("prowlarr", plan.service_ids)
                self.assertIn(f"http://127.0.0.1:{port}/ping", compose)
                self.assertIn(
                    "x-default-healthcheck-settings: &default-healthcheck-settings", compose
                )
                self.assertIn("interval: ${DEFAULT_HEALTHCHECK_INTERVAL}", compose)
                self.assertEqual(set(plan.service_ids), {"flaresolverr", "prowlarr", service_id})

                if family == "sonarr":
                    self.assertIn("- *sonarr-healthcheck", chart)
                    self.assertNotIn("x-whisparr-healthcheck", compose)
                    self.assertNotIn("x-whisparr-data-dir", compose)
                else:
                    self.assertIn("- *whisparr-healthcheck", chart)
                    self.assertIn("- *whisparr-data-dir", chart)
                    self.assertIn(
                        "/data:rw,noexec,nosuid,size=1m,uid=${DEFAULT_PUID},gid=${DEFAULT_PGID}",
                        re.sub(r"\\\n *", "", compose),
                    )
                    self.assertNotIn("x-sonarr-healthcheck", compose)

    def test_service_charts_reuse_shared_anchors(self) -> None:
        """Require service charts to inherit shared container settings."""

        for service in self.catalog.services.values():
            compose = self.catalog.source_path(service.compose).read_text()

            with self.subTest(service=service.id):
                # Duplicate merge keys can discard defaults or security settings; grouped services get one each.
                for name in service.compose_services:
                    chart = extract_service(compose, name)
                    self.assertLessEqual(len(re.findall(r"(?m)^    <<:", chart)), 1)

                self.assertRegex(
                    compose,
                    r"<<:(?: +|[^\n]*\n +- +)\*(?:arr-stack|default|rootless)-container",
                    f"Service '{service.id}' does not reuse a container anchor.",
                )

                if "healthcheck:" in compose or any(
                    f"*{family}-healthcheck" in compose for family in ("sonarr", "whisparr")
                ):
                    self.assertIn(
                        "<<: *default-healthcheck-settings",
                        self._healthcheck_chart(service.id, compose),
                        f"Service '{service.id}' does not reuse healthcheck settings.",
                    )

    def test_healthchecks_use_shell_only_when_required(self) -> None:
        """Execute probes directly unless shell expansion is required."""

        shell_healthchecks: set[str] = set()

        for service in self.catalog.services.values():
            compose = self.catalog.source_path(service.compose).read_text()

            if "healthcheck:" not in compose and not any(
                f"*{family}-healthcheck" in compose for family in ("sonarr", "whisparr")
            ):
                continue

            with self.subTest(service=service.id):
                probe = self._healthcheck_chart(service.id, compose)
                self.assertNotIn("|| exit 1", probe)

                if re.search(r"(?m)^ +- CMD-SHELL(?: +#.*)?$", probe):
                    shell_healthchecks.add(service.id)
                else:
                    self.assertRegex(probe, r"(?m)^ +- CMD(?: +#.*)?$")

                if service.id == "privateerr":
                    self.assertIn("\n        - privateerr-healthcheck\n", compose)

                if service.id == "nzbget":
                    self.assertIn("\n        - /app/nzbget/nzbget\n", compose)
                    self.assertIn("\n        - /config/nzbget.conf\n", compose)

                if service.id == "calibre-web-automated":
                    self.assertIn("\n        - nc\n", compose)
                    self.assertIn('\n        - "8083"\n', compose)

        # The current catalog needs no shell probes; additions must justify changing this expectation.
        self.assertEqual(shell_healthchecks, set())

    #
    # Media-server selection and generated filesystem behavior.
    #
    def test_calibre_web_automated_keeps_state_mounts_and_updates_explicit(
        self,
    ) -> None:
        """Preserve the upstream CWA storage and internal-port contract."""

        compose = render_compose(
            self.catalog,
            self.catalog.resolve("calibre-web-automated"),
        )
        service = extract_service(compose, "calibre-web-automated")

        self.assertIn('CWA_PORT_OVERRIDE: "8083"', service)
        self.assertIn("NETWORK_SHARE_MODE: ${CWA_NETWORK_SHARE_MODE}", service)
        self.assertIn("${CWA_CONFIG_PATH}:/config:rw", service)
        self.assertIn("${CWA_INGEST_PATH}:/cwa-book-ingest:rw", service)
        self.assertIn("${CWA_LIBRARY_PATH}:/calibre-library:rw", service)
        self.assertIn("*exclude-from-watchtower-updates", service)
        self.assertNotIn("\n    user:", service)

    def test_media_servers_are_independent_choices(self) -> None:
        """Allow Plex, Jellyfin, and CWA to be selected together."""

        plan = self.catalog.resolve(
            "custom",
            selected={
                "homepage",
                "jellyfin",
                "plex",
                "calibre-web-automated",
            },
        )

        compose = render_compose(self.catalog, plan)
        homepage = render_homepage_services(self.catalog, plan)

        self.assertIn("  plex:", compose)
        self.assertIn("  jellyfin:", compose)
        self.assertIn("  calibre-web-automated:", compose)
        self.assertIn("network_mode: host", compose)
        self.assertIn("- Plex:", homepage)
        self.assertIn("- Jellyfin:", homepage)
        self.assertIn("- Calibre-Web Automated:", homepage)

    def test_plex_library_mounts_follow_the_selected_preset(self) -> None:
        """Mount only the library set expected by each Plex deployment."""

        cases = {
            "plundarr": ({"movies", "tv", "anime"}, {"scenes", "music"}),
            "boudoirr": ({"movies", "scenes"}, {"tv", "anime", "music"}),
            "plex": ({"movies", "tv"}, {"anime", "scenes", "music"}),
        }
        mounts = {
            "movies": "${HOST_MOVIES_PATH}:/movies:ro",
            "tv": "${HOST_TV_PATH}:/tv:ro",
            "anime": "${HOST_ANIME_TV_PATH}:/anime:ro",
            "scenes": "${HOST_SCENES_PATH}:/scenes:ro",
            "music": "${HOST_MUSIC_PATH}:/music:ro",
        }

        # Check absent mounts as well as present ones so presets do not expose unrelated libraries.
        for preset_id, (included, excluded) in cases.items():
            with self.subTest(preset=preset_id):
                plan = self.catalog.resolve(preset_id, add={"plex"})
                plex = extract_service(render_compose(self.catalog, plan), "plex")

                for library in included:
                    self.assertIn(mounts[library], plex)

                for library in excluded:
                    self.assertNotIn(mounts[library], plex)

        plan = self.catalog.resolve("plex", add={"lidarr"})
        plex = extract_service(render_compose(self.catalog, plan), "plex")
        self.assertIn(mounts["music"], plex)

    def test_write_stack_creates_only_selected_config_directories(self) -> None:
        """Create configuration directories only for selected services."""

        plan = self.catalog.resolve(
            "custom",
            selected={
                "homepage",
                "jellyfin",
                "nzbget",
                "qbittorrent",
                "calibre-web-automated",
                "recyclarr",
            },
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory)
            compose_path, env_path, config_path = write_stack(
                self.catalog,
                plan,
                output_path,
            )

            # Verify the generated project files before checking service-specific configuration seeds.
            self.assertTrue(compose_path.is_file())
            self.assertTrue(env_path.is_file())
            self.assertTrue((output_path / "example.env").is_file())
            self.assertTrue((config_path / "README.md").is_file())
            self.assertTrue((config_path / "homepage" / "README.md").is_file())
            self.assertTrue((config_path / "homepage" / "services.yaml").is_file())
            self.assertTrue((config_path / "jellyfin" / "README.md").is_file())
            self.assertTrue((config_path / "jellyfin" / "config").is_dir())
            self.assertTrue((config_path / "jellyfin" / "cache").is_dir())
            self.assertTrue((config_path / "calibre-web-automated" / "config").is_dir())
            self.assertTrue((config_path / "calibre-web-automated" / "ingest").is_dir())
            self.assertTrue((config_path / "nzbget" / "README.md").is_file())
            self.assertTrue((config_path / "recyclarr" / "recyclarr.yml").is_file())
            self.assertTrue(
                (config_path / "qbittorrent" / "qBittorrent" / "qBittorrent.conf").is_file()
            )
            self.assertFalse((config_path / "plex").exists())
            self.assertFalse((config_path / "audiobookshelf").exists())

    def test_audiobookshelf_seeds_writable_bind_directories(self) -> None:
        """Prepare Audiobookshelf bind sources and preserve existing state on regeneration."""

        plan = self.catalog.resolve("plundarr", add={"audiobookshelf"})

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory)
            _, _, config_path = write_stack(self.catalog, plan, output_path)
            audiobookshelf = config_path / "audiobookshelf"
            settings = audiobookshelf / "config"
            metadata = audiobookshelf / "metadata"

            self.assertTrue(settings.is_dir())
            self.assertTrue(metadata.is_dir())

            # Simulate an existing deployment whose metadata bind source is missing.
            existing_output = output_path / "existing"
            existing_config = existing_output / "config" / "audiobookshelf"
            database = existing_config / "config" / "library.sqlite"
            database.parent.mkdir(parents=True)
            database.write_bytes(b"existing library database")

            write_stack(self.catalog, plan, existing_output)

            self.assertTrue((existing_config / "metadata").is_dir())
            self.assertEqual(database.read_bytes(), b"existing library database")

    def test_recyclarr_seed_survives_stack_regeneration(self) -> None:
        """Preserve operator-managed Recyclarr rules after their first seed."""

        plan = self.catalog.resolve("custom", selected={"recyclarr"})

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory)
            _, _, config_path = write_stack(self.catalog, plan, output_path)
            recyclarr_path = config_path / "recyclarr" / "recyclarr.yml"

            # Replace the bundled seed with operator content before repeating generation.
            operator_config = "# operator-owned\nradarr: {}\n"
            recyclarr_path.write_text(operator_config)

            write_stack(self.catalog, plan, output_path)

            self.assertEqual(recyclarr_path.read_text(), operator_config)

    def test_duplex_keeps_kometa_external_and_seeds_local_state_only(self) -> None:
        """Leave Kometa external while preparing the other Duplex state roots."""

        plan = self.catalog.resolve("duplex")

        with tempfile.TemporaryDirectory() as temporary_directory:
            _, _, config_path = write_stack(
                self.catalog,
                plan,
                Path(temporary_directory),
            )

            self.assertFalse((config_path / "kometa").exists())
            self.assertFalse((config_path / "overlay-reset").exists())

            for service_id in (
                "imagemaid",
                "themerr",
                "pattrmm",
                "notifiarr",
            ):
                with self.subTest(service=service_id):
                    self.assertTrue((config_path / service_id / "README.md").is_file())


if __name__ == "__main__":
    unittest.main()
