#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_appearance_stack.py: Check optional appearance integration in generated stacks.
#

"""Protect existing deployments and exercise native theme selection across generation."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docker.services.appearance.config.app.server import read_theme, save_theme

from maraudarr.catalog import Catalog
from maraudarr.render import (
    render_compose,
    render_environment,
    render_homepage_services,
    write_stack,
)
from maraudarr.text import extract_service


class AppearanceStackTests(unittest.TestCase):
    """Generate disposable combinations of picker, dashboard, and media applications."""

    def setUp(self) -> None:
        """Use the same catalog and maintained config seeds as the published generator."""
        self.catalog = Catalog(Path(__file__).resolve().parents[1])

    def test_default_presets_keep_original_web_interfaces(self) -> None:
        """All existing presets omit the service, mounts, environment settings, and card."""
        for preset in self.catalog.presets:
            with self.subTest(preset=preset):
                # The custom preset requires an explicit service.
                plan = self.catalog.resolve(
                    preset, add={"homepage"} if preset == "custom" else set()
                )
                self.assertNotIn("appearance", plan.service_ids)
                self.assertNotIn("APPEARANCE_", render_compose(self.catalog, plan))
                self.assertNotIn(
                    "APPEARANCE_",
                    render_environment(self.catalog, plan, None, generate_secrets=False),
                )
                self.assertNotIn("- Appearance:", render_homepage_services(self.catalog, plan))

    def test_app_mounts_follow_selected_services(self) -> None:
        """Offer shared styles to either app independently without exposing writable state."""
        for participants in (set[str](), {"radarr"}, {"sonarr"}, {"radarr", "sonarr"}):
            with self.subTest(participants=participants):
                plan = self.catalog.resolve("custom", selected={"appearance", *participants})
                compose = render_compose(self.catalog, plan)
                self.assertEqual(set(plan.service_ids) & {"radarr", "sonarr"}, participants)
                picker = extract_service(compose, "appearance")
                self.assertIn("${APPEARANCE_CONFIG_PATH}/state:/state:rw", picker)
                self.assertIn("${APPEARANCE_CONFIG_PATH}/app:/app:ro", picker)
                self.assertNotIn("docker.sock", picker)

                for app in participants:
                    chart = extract_service(compose, app)
                    content = f"/app/{app}/bin/UI/Content/plundarr-appearance"
                    self.assertIn(f"/assets/{app}:{content}/assets:ro", chart)
                    self.assertIn(f"/assets/shared:{content}/shared:ro", chart)
                    self.assertIn(f"/state:{content}/state:ro", chart)
                    self.assertIn(":/custom-cont-init.d/90-plundarr-appearance.sh:ro", chart)

                # Service dependencies such as Prowlarr keep their standard web interface.
                for service_id in set(plan.service_ids) - participants - {"appearance"}:
                    self.assertNotIn("APPEARANCE_", extract_service(compose, service_id))

    def test_homepage_link_uses_the_selected_presets_port(self) -> None:
        """Define the port before Homepage expands its link in the generated environment."""
        for preset, port in (("plundarr", 8784), ("boudoirr", 18784), ("custom", 38784)):
            with self.subTest(preset=preset):
                plan = self.catalog.resolve(preset, add={"appearance", "homepage"})
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)
                variable = f'APPEARANCE_WEBUI_PORT="${{APPEARANCE_WEBUI_PORT:-{port}}}"'
                link = 'HOMEPAGE_VAR_APPEARANCE_HREF="${HOMEPAGE_VAR_APPEARANCE_HREF:-http://${HOMEPAGE_LAN_HOST}:${APPEARANCE_WEBUI_PORT}}"'
                self.assertLess(environment.index(variable), environment.index(link))
                self.assertIn(
                    "{{HOMEPAGE_VAR_APPEARANCE_HREF}}", render_homepage_services(self.catalog, plan)
                )
                self.assertIn(
                    "HOMEPAGE_VAR_APPEARANCE_HREF",
                    extract_service(render_compose(self.catalog, plan), "homepage"),
                )

    def test_selection_survives_regeneration_and_reselection(self) -> None:
        """Exercise the picker's real state format during generator upgrades and toggling."""
        themed = self.catalog.resolve("custom", selected={"radarr", "appearance"})
        plain = self.catalog.resolve("custom", selected={"radarr"})

        # Keep these checks offline; the Compose matrix verifies actual Compose parsing.
        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            output = Path(temporary)
            write_stack(self.catalog, plain, output)
            appearance = output / "config/appearance"
            self.assertFalse(appearance.exists())
            write_stack(self.catalog, themed, output)

            selection = appearance / "state/selected.css"
            self.assertEqual(read_theme(selection), "default")
            self.assertTrue((appearance / "app/server.py").is_file())
            self.assertTrue((appearance / "assets/radarr/dracula.css").is_file())
            save_theme(selection, "dracula")
            saved = selection.read_bytes()

            for plan in (themed, plain, themed):
                write_stack(self.catalog, plan, output)
                self.assertEqual(selection.read_bytes(), saved)
                self.assertEqual(read_theme(selection), "dracula")
