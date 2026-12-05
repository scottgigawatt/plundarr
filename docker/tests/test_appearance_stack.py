#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_appearance_stack.py: Check optional appearance integration in generated stacks.
#

"""Protect existing deployments and exercise native theme selection across generation."""

import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docker.services.appearance.config.app.server import CATALOG, read_selection, save_theme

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
                self.assertNotIn("SWATCHARR_", render_compose(self.catalog, plan))
                self.assertNotIn(
                    "SWATCHARR_",
                    render_environment(self.catalog, plan, None, generate_secrets=False),
                )
                self.assertNotIn("- Swatcharr:", render_homepage_services(self.catalog, plan))

    def test_app_mounts_follow_selected_services(self) -> None:
        """Offer shared styles to either app independently without exposing writable state."""
        for participants in (set[str](), {"radarr"}, {"sonarr"}, {"radarr", "sonarr"}):
            with self.subTest(participants=participants):
                plan = self.catalog.resolve("custom", selected={"appearance", *participants})
                compose = render_compose(self.catalog, plan)
                self.assertEqual(set(plan.service_ids) & {"radarr", "sonarr"}, participants)
                picker = extract_service(compose, "appearance")
                self.assertIn("${SWATCHARR_CONFIG_PATH}/state:/state:rw", picker)
                bundle = re.search(r"/bundles/([0-9a-f]{16})/app:/app:ro", picker)
                assert bundle is not None
                self.assertNotIn("docker.sock", picker)

                for app in participants:
                    chart = extract_service(compose, app)
                    content = f"/app/{app}/bin/UI/Content/plundarr-appearance/{bundle[1]}"
                    self.assertIn(f"/assets/{app}:{content}/assets:ro", chart)
                    self.assertIn(f"/assets/shared:{content}/shared:ro", chart)
                    self.assertIn(f"/state:{content}/state:ro", chart)
                    self.assertIn(":/custom-cont-init.d/90-plundarr-appearance.sh:ro", chart)

                # Include automatically selected participants without enabling the picker in other projects.
                self.assertIn(f'SWATCHARR_SERVICES: "{",".join(plan.service_ids)}"', picker)

    def test_each_advertised_app_gets_read_only_theme_mounts(self) -> None:
        """Every app named by the picker can serve its own base, shared palette, and selection."""
        for service in CATALOG["apps"]:
            if service == "appearance":
                continue

            with self.subTest(service=service):
                plan = self.catalog.resolve("custom", selected={"appearance", service})
                chart = extract_service(render_compose(self.catalog, plan), service)
                mounts = [line for line in chart.splitlines() if "${SWATCHARR_CONFIG_PATH}" in line]
                self.assertTrue(any("/assets/shared:" in line for line in mounts))
                self.assertTrue(any("/state:" in line for line in mounts))
                self.assertTrue(
                    all(line.split("#", 1)[0].rstrip().endswith(":ro") for line in mounts)
                )

    def test_picker_names_each_preset(self) -> None:
        """The picker identifies each preset, including Boudoirr without a dashboard."""
        for preset in self.catalog.presets:
            with self.subTest(preset=preset):
                plan = self.catalog.resolve(preset, add={"appearance"}, remove={"homepage"})
                if preset == "boudoirr":
                    self.assertNotIn("homepage", plan.service_ids)

                picker = extract_service(render_compose(self.catalog, plan), "appearance")
                self.assertIn(f'SWATCHARR_PRESET: "{plan.preset.title}"', picker)

    def test_homepage_link_uses_the_selected_presets_port(self) -> None:
        """Define the port before Homepage expands its link in the generated environment."""
        for preset, port in (("plundarr", 8784), ("boudoirr", 18784), ("custom", 38784)):
            with self.subTest(preset=preset):
                plan = self.catalog.resolve(preset, add={"appearance", "homepage"})
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)
                variable = f'SWATCHARR_WEBUI_PORT="${{SWATCHARR_WEBUI_PORT:-{port}}}"'
                link = 'HOMEPAGE_VAR_SWATCHARR_HREF="${HOMEPAGE_VAR_SWATCHARR_HREF:-http://${HOMEPAGE_LAN_HOST}:${SWATCHARR_WEBUI_PORT}}"'
                self.assertLess(environment.index(variable), environment.index(link))
                cards = render_homepage_services(self.catalog, plan)
                self.assertIn("{{HOMEPAGE_VAR_SWATCHARR_HREF}}", cards)
                self.assertIn("icon: /images/plundarr-appearance/shared/swatcharr.svg", cards)
                self.assertIn(
                    "HOMEPAGE_VAR_SWATCHARR_HREF",
                    extract_service(render_compose(self.catalog, plan), "homepage"),
                )

    def test_saved_picker_settings_follow_the_new_names(self) -> None:
        """Keep old picker values, comments and Homepage references through deselection."""
        themed = self.catalog.resolve("custom", selected={"appearance", "homepage"})
        plain = self.catalog.resolve("custom", selected={"homepage"})
        saved = (
            'APPEARANCE_TAG="${APPEARANCE_TAG:-3.14-alpine}"\n'
            'APPEARANCE_WEBUI_PORT="${APPEARANCE_WEBUI_PORT:-18999}"  # Keep this port\n'
            "APPEARANCE_CONFIG_PATH='./data/Appearance #1'\n"
            "APPEARANCE_ALLOWED_HOST=picker.example.org\n"
            'HOMEPAGE_VAR_APPEARANCE_HREF="https://${APPEARANCE_ALLOWED_HOST}:$APPEARANCE_WEBUI_PORT"\n'
        )

        with tempfile.TemporaryDirectory() as temporary:
            env = Path(temporary) / ".env"
            fixture = saved

            # An operator can regenerate without Swatcharr before selecting it again.
            for plan in (plain, themed, themed):
                env.write_text(fixture)
                updated = render_environment(self.catalog, plan, env, generate_secrets=False)
                self.assertNotIn("APPEARANCE_", updated)
                for line in saved.replace("APPEARANCE_", "SWATCHARR_").splitlines():
                    code, _, comment = line.partition("  #")
                    self.assertIn(code, updated)
                    if comment:
                        self.assertRegex(updated, re.escape(code) + r" +#" + re.escape(comment))

                # Carry only the verified synthetic picker settings into the next fixture.
                fixture = saved.replace("APPEARANCE_", "SWATCHARR_")

    def test_explicit_swatcharr_values_win_during_migration(self) -> None:
        """Retain new settings and literal text even when earlier picker keys also exist."""
        plan = self.catalog.resolve("custom", selected={"appearance", "homepage"})
        with tempfile.TemporaryDirectory() as temporary:
            env = Path(temporary) / ".env"
            env.write_text(
                "SWATCHARR_WEBUI_PORT=10999\n"
                "APPEARANCE_WEBUI_PORT=18999\n"
                "APPEARANCE_ALLOWED_HOST=legacy.example.org\n"
                'SWATCHARR_ALLOWED_HOST=""\n'
                "APPEARANCE_CONFIG_PATH='./literal/${APPEARANCE_CONFIG_PATH}'\n"
                'HOMEPAGE_VAR_APPEARANCE_HREF="https://example.org:'
                '${APPEARANCE_WEBUI_PORT}/$$APPEARANCE_TAG"  # $APPEARANCE_TAG\n'
            )
            updated = render_environment(self.catalog, plan, env, generate_secrets=False)

        self.assertIn("SWATCHARR_WEBUI_PORT=10999", updated)
        self.assertIn('SWATCHARR_ALLOWED_HOST=""', updated)
        self.assertNotIn("18999", updated)
        self.assertNotIn("legacy.example.org", updated)
        self.assertIn("SWATCHARR_CONFIG_PATH='./literal/${APPEARANCE_CONFIG_PATH}'", updated)
        self.assertRegex(
            updated,
            re.escape(
                'HOMEPAGE_VAR_SWATCHARR_HREF="https://example.org:${SWATCHARR_WEBUI_PORT}/$$APPEARANCE_TAG"'
            )
            + r" +# \$APPEARANCE_TAG",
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
            self.assertEqual(read_selection(selection).theme, "default")
            mount = re.search(
                r"/(bundles/[0-9a-f]{16})/app:/app:ro", (output / "docker-compose.yml").read_text()
            )
            assert mount is not None
            bundle = appearance / mount[1]
            self.assertTrue((bundle / "app/server.py").is_file())
            self.assertTrue((bundle / "assets/shared/dracula.css").is_file())
            save_theme(selection, "dracula")
            saved = selection.read_bytes()

            for plan in (themed, plain, themed):
                write_stack(self.catalog, plan, output)
                self.assertEqual(selection.read_bytes(), saved)
                self.assertEqual(read_selection(selection).theme, "dracula")

    def test_upgraded_bundle_preserves_saved_theme(self) -> None:
        """A changed generator publishes new code without moving the previously applied state."""
        plan = self.catalog.resolve("custom", selected={"appearance"})
        source = self.catalog.config_path
        seed = source(self.catalog.services["appearance"])

        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            project = Path(temporary) / "project"
            write_stack(self.catalog, plan, project)
            appearance = project / "config/appearance"
            original = next((appearance / "bundles").iterdir())
            selection = appearance / "state/selected.css"
            save_theme(selection, "maroon")

            # Simulate a new generator version without changing the maintained source tree.
            upgrade = Path(temporary) / "upgrade"
            shutil.copytree(seed, upgrade)
            picker = upgrade / "app/index.html"
            picker.write_text(picker.read_text() + "<!-- upgraded -->\n")
            with patch.object(self.catalog, "config_path", return_value=upgrade):
                write_stack(self.catalog, plan, project)

            (updated,) = (
                entry for entry in (appearance / "bundles").iterdir() if entry != original
            )
            self.assertIn(updated.name, (project / "docker-compose.yml").read_text())
            self.assertEqual((updated / "app/index.html").read_bytes(), picker.read_bytes())
            self.assertNotEqual((original / "app/index.html").read_bytes(), picker.read_bytes())
            self.assertEqual(read_selection(selection).theme, "maroon")

    def test_separate_deployments_and_homepage_customization(self) -> None:
        """Two presets share the bundle contents but keep separate writable files and branding."""
        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            first = Path(temporary) / "plundarr"
            second = Path(temporary) / "boudoirr"

            for path in (first, second):
                plan = self.catalog.resolve(path.name, add={"appearance", "homepage"})
                write_stack(self.catalog, plan, path)

            state = Path("config/appearance/state/selected.css")
            save_theme(first / state, "hotline", ("calendar",))
            self.assertEqual(read_selection(second / state).theme, "default")
            path = first / "config/homepage/custom.css"
            self.assertIn("selected.css", path.read_text())

            # Remove only the exact generated import when Swatcharr is deselected.
            write_stack(self.catalog, self.catalog.resolve("plundarr"), first)
            self.assertEqual(path.read_bytes(), b"")
            write_stack(self.catalog, self.catalog.resolve("plundarr", add={"appearance"}), first)
            self.assertIn("selected.css", path.read_text())
            path.write_text("/* My existing dashboard rules. */\n")
            write_stack(self.catalog, self.catalog.resolve("plundarr"), first)
            self.assertEqual(path.read_text(), "/* My existing dashboard rules. */\n")
            self.assertEqual(read_selection(first / state), ("hotline", ("calendar",)))
