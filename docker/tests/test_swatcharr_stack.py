#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_swatcharr_stack.py: Check optional Swatcharr integration in generated stacks.
#

"""Protect existing deployments and exercise native theme selection across generation."""

import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from maraudarr.catalog import Catalog
from maraudarr.models import Service
from maraudarr.render import (
    render_compose,
    render_environment,
    render_homepage_services,
    write_stack,
)
from maraudarr.text import extract_service


class SwatcharrStackTests(unittest.TestCase):
    """Generate disposable combinations of picker, dashboard, and media applications."""

    def setUp(self) -> None:
        """Use the same catalog and maintained config seeds as the published generator."""
        self.catalog = Catalog(Path(__file__).resolve().parents[1])

        #
        # The production image supplies these files at build time. Use disposable equivalents
        # for host unit tests; the image smoke test checks the actual published payload.
        #
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        bundle = Path(temporary.name)
        for name in ("state/selected.css", "assets/shared/dracula.css"):
            path = bundle / name
            path.parent.mkdir(parents=True)
            path.write_text("/* default */\n")

        config_path = self.catalog.config_path

        def source(service: Service) -> Path:
            """Supply only the external bundle from the disposable directory."""
            return bundle if service.id == "swatcharr" else config_path(service)

        self.enterContext(patch.object(self.catalog, "config_path", side_effect=source))

    def test_default_presets_keep_original_web_interfaces(self) -> None:
        """All existing presets omit the service, mounts, environment settings, and card."""
        for preset in self.catalog.presets:
            with self.subTest(preset=preset):
                #
                # The custom preset requires an explicit service.
                #
                plan = self.catalog.resolve(
                    preset, add={"homepage"} if preset == "custom" else set()
                )
                self.assertNotIn("swatcharr", plan.service_ids)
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
                plan = self.catalog.resolve("custom", selected={"swatcharr", *participants})
                compose = render_compose(self.catalog, plan)
                self.assertEqual(set(plan.service_ids) & {"radarr", "sonarr"}, participants)
                picker = extract_service(compose, "swatcharr")
                self.assertIn("${SWATCHARR_CONFIG_PATH}/state:/state:rw", picker)
                self.assertIn("image: ${SWATCHARR_IMAGE}:${SWATCHARR_TAG}", picker)
                self.assertNotIn(":/app:ro", picker)
                self.assertNotIn("docker.sock", picker)

                #
                # All participating apps read the same saved state from their own HTTP origin.
                #
                for app in participants:
                    chart = extract_service(compose, app)
                    bundle = re.search(r"/bundles/([0-9a-f]{16})/assets/", chart)
                    assert bundle is not None
                    content = f"/app/{app}/bin/UI/Content/swatcharr/{bundle[1]}"
                    self.assertIn(f"/assets/{app}:{content}/assets:ro", chart)
                    self.assertIn(f"/assets/shared:{content}/shared:ro", chart)
                    self.assertIn(f"/state:{content}/state:ro", chart)
                    self.assertIn(":/custom-cont-init.d/90-swatcharr.sh:ro", chart)

                #
                # Include automatically selected participants without enabling the picker in other projects.
                #
                self.assertIn(f'SWATCHARR_SERVICES: "{",".join(plan.service_ids)}"', picker)

    def test_each_advertised_app_gets_read_only_theme_mounts(self) -> None:
        """Every app named by the picker can serve its own base, shared palette, and selection."""
        for service in (
            "radarr",
            "sonarr",
            "sonarr-anime",
            "whisparr",
            "whisparr-alt",
            "lidarr",
            "prowlarr",
            "bazarr",
            "nzbget",
            "jellyfin",
            "stash",
            "homepage",
        ):
            with self.subTest(service=service):
                plan = self.catalog.resolve("custom", selected={"swatcharr", service})
                chart = extract_service(render_compose(self.catalog, plan), service)
                mounts = [line for line in chart.splitlines() if "${SWATCHARR_CONFIG_PATH}" in line]
                self.assertTrue(any("/assets/shared:" in line for line in mounts))
                self.assertTrue(any("/state:" in line for line in mounts))
                self.assertTrue(
                    all(line.split("#", 1)[0].rstrip().endswith(":ro") for line in mounts)
                )

    def test_picker_tag_can_be_set_independently_of_its_registry(self) -> None:
        """Preserve the operator's tag with either the default registry or a mirror."""
        plan = self.catalog.resolve("custom", selected={"swatcharr"})
        with tempfile.TemporaryDirectory() as temporary:
            env = Path(temporary) / ".env"
            tag = 'SWATCHARR_TAG="custom"'
            mirror = 'SWATCHARR_IMAGE="mirror.local/swatcharr"'
            for image in ("", mirror):
                with self.subTest(image=image):
                    env.write_text(f"{tag}\n{image}\n")
                    rendered = render_environment(self.catalog, plan, env, generate_secrets=False)
                    self.assertIn(tag, rendered.splitlines())
                    if image:
                        self.assertIn(image, rendered.splitlines())

    def test_picker_defaults_match_the_pinned_integration_image(self) -> None:
        """The release that supplies client hooks also runs the picker on fresh deployments."""
        dockerfile = self.catalog.source_path("Dockerfile").read_text()
        donor = re.search(
            r"^FROM (\S+):([^:@]+)@sha256:[0-9a-f]{64} AS swatcharr$", dockerfile, re.M
        )
        assert donor is not None
        service = self.catalog.resolve("custom", selected={"swatcharr"})
        env = render_environment(self.catalog, service, None, generate_secrets=False)
        self.assertIn(f'SWATCHARR_IMAGE="${{SWATCHARR_IMAGE:-{donor[1]}}}"', env)
        self.assertIn(f'SWATCHARR_TAG="${{SWATCHARR_TAG:-{donor[2]}}}"', env)

    def test_packaged_release_advances_only_the_generated_default(self) -> None:
        """A regenerated picker follows the bundled assets unless the operator pinned its tag."""
        plan = self.catalog.resolve("custom", selected={"swatcharr"})
        with tempfile.TemporaryDirectory() as temporary:
            env = Path(temporary) / ".env"
            previous = 'SWATCHARR_IMAGE="registry.example/swatcharr"\nSWATCHARR_TAG="old"\n'
            env.write_text(previous)
            env.with_name("example.env").write_text(previous)
            rendered = render_environment(self.catalog, plan, env, generate_secrets=False)
            self.assertNotIn('SWATCHARR_TAG="old"', rendered)
            env.write_text(previous.replace('"old"', '"operator-pin"'))
            rendered = render_environment(self.catalog, plan, env, generate_secrets=False)
            self.assertIn('SWATCHARR_TAG="operator-pin"', rendered)

    def test_picker_names_each_preset(self) -> None:
        """The picker identifies each preset, including Boudoirr without a dashboard."""
        for preset in self.catalog.presets:
            with self.subTest(preset=preset):
                plan = self.catalog.resolve(preset, add={"swatcharr"}, remove={"homepage"})
                if preset == "boudoirr":
                    self.assertNotIn("homepage", plan.service_ids)

                picker = extract_service(render_compose(self.catalog, plan), "swatcharr")
                self.assertIn(f'SWATCHARR_PRESET: "{plan.preset.title}"', picker)

    def test_homepage_link_uses_the_selected_presets_port(self) -> None:
        """Define the port before Homepage expands its link in the generated environment."""
        for preset, port in (("plundarr", 8784), ("boudoirr", 18784), ("custom", 38784)):
            with self.subTest(preset=preset):
                plan = self.catalog.resolve(preset, add={"swatcharr", "homepage"})
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)
                variable = f'SWATCHARR_WEBUI_PORT="${{SWATCHARR_WEBUI_PORT:-{port}}}"'
                link = 'HOMEPAGE_VAR_SWATCHARR_HREF="${HOMEPAGE_VAR_SWATCHARR_HREF:-http://${HOMEPAGE_LAN_HOST}:${SWATCHARR_WEBUI_PORT}}"'
                self.assertLess(environment.index(variable), environment.index(link))
                cards = render_homepage_services(self.catalog, plan)
                self.assertIn("{{HOMEPAGE_VAR_SWATCHARR_HREF}}", cards)
                self.assertIn("icon: /images/swatcharr/shared/swatcharr.svg", cards)
                self.assertIn(
                    "HOMEPAGE_VAR_SWATCHARR_HREF",
                    extract_service(render_compose(self.catalog, plan), "homepage"),
                )

    def test_bundle_copy_failure_preserves_last_published_project(self) -> None:
        """A failed asset upgrade must leave a working Compose project available for retry."""
        plain = self.catalog.resolve("custom", selected={"homepage"})
        themed = self.catalog.resolve("custom", selected={"homepage", "swatcharr"})

        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            output = Path(temporary)
            write_stack(self.catalog, plain, output)
            published = {
                name: (output / name).read_bytes()
                for name in ("docker-compose.yml", ".env", "example.env")
            }

            #
            # Fail while staging an immutable asset, before any new mount is published.
            #
            with (
                patch("maraudarr.render.shutil.copy2", side_effect=OSError("copy failed")),
                self.assertRaisesRegex(OSError, "copy failed"),
            ):
                write_stack(self.catalog, themed, output)

            self.assertFalse(any((output / "config/swatcharr/bundles").iterdir()))
            for name, data in published.items():
                self.assertEqual((output / name).read_bytes(), data)

            write_stack(self.catalog, themed, output)
            self.assertIn("  swatcharr:", (output / "docker-compose.yml").read_text())

    def test_palette_initialization_can_retry_on_a_share_without_hard_links(self) -> None:
        """An interrupted first generation must leave room for the palette on retry."""
        plan = self.catalog.resolve("custom", selected={"swatcharr"})

        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("maraudarr.render.validate_compose"),
            patch("os.link", side_effect=OSError("hard links unavailable")),
        ):
            project = Path(temporary)
            selection = project / "config/swatcharr/state/selected.css"

            #
            # Reject the initial file permissions after exclusive creation, as a share can.
            #
            with (
                patch("os.fchmod", side_effect=PermissionError("permission denied")),
                self.assertRaisesRegex(PermissionError, "permission denied"),
            ):
                write_stack(self.catalog, plan, project)

            self.assertFalse(selection.exists())
            write_stack(self.catalog, plan, project)
            self.assertEqual(selection.read_bytes(), b"/* default */\n")

    def test_selection_survives_regeneration_and_reselection(self) -> None:
        """Exercise the picker's real state format during generator upgrades and toggling."""
        themed = self.catalog.resolve("custom", selected={"radarr", "swatcharr"})
        plain = self.catalog.resolve("custom", selected={"radarr"})

        #
        # Keep these checks offline; the Compose matrix verifies actual Compose parsing.
        #
        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            output = Path(temporary)
            write_stack(self.catalog, plain, output)
            swatcharr = output / "config/swatcharr"
            self.assertFalse(swatcharr.exists())
            write_stack(self.catalog, themed, output)

            selection = swatcharr / "state/selected.css"
            self.assertEqual(selection.read_text(), "/* default */\n")
            mount = re.search(
                r"/(bundles/[0-9a-f]{16})/assets/shared:",
                (output / "docker-compose.yml").read_text(),
            )
            assert mount is not None
            bundle = swatcharr / mount[1]
            self.assertFalse((bundle / "app").exists())
            self.assertTrue((bundle / "assets/shared/dracula.css").is_file())
            selection.write_text("/* existing user selection */\n")
            saved = selection.read_bytes()

            for plan in (themed, plain, themed):
                write_stack(self.catalog, plan, output)
                self.assertEqual(selection.read_bytes(), saved)

    def test_upgraded_bundle_preserves_saved_theme(self) -> None:
        """A changed generator publishes new code without moving the previously applied state."""
        plan = self.catalog.resolve("custom", selected={"swatcharr", "radarr"})
        source = self.catalog.config_path
        seed = source(self.catalog.services["swatcharr"])

        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            project = Path(temporary) / "project"
            write_stack(self.catalog, plan, project)
            swatcharr = project / "config/swatcharr"
            original = next((swatcharr / "bundles").iterdir())
            selection = swatcharr / "state/selected.css"
            selection.write_text("/* maroon */\n")

            #
            # Simulate a new generator version without changing the maintained source tree.
            #
            upgrade = Path(temporary) / "upgrade"
            shutil.copytree(seed, upgrade)
            picker = upgrade / "assets/shared/dracula.css"
            picker.write_text(picker.read_text() + "/* upgraded */\n")
            with patch.object(self.catalog, "config_path", return_value=upgrade):
                write_stack(self.catalog, plan, project)

            (updated,) = (entry for entry in (swatcharr / "bundles").iterdir() if entry != original)
            self.assertIn(updated.name, (project / "docker-compose.yml").read_text())
            self.assertEqual(
                (updated / "assets/shared/dracula.css").read_bytes(), picker.read_bytes()
            )
            self.assertNotEqual(
                (original / "assets/shared/dracula.css").read_bytes(), picker.read_bytes()
            )
            self.assertEqual(selection.read_text(), "/* maroon */\n")

    def test_separate_deployments_and_homepage_customization(self) -> None:
        """Two presets share the bundle contents but keep separate writable files and branding."""
        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            first = Path(temporary) / "plundarr"
            second = Path(temporary) / "boudoirr"

            for path in (first, second):
                plan = self.catalog.resolve(path.name, add={"swatcharr", "homepage"})
                write_stack(self.catalog, plan, path)

            state = Path("config/swatcharr/state/selected.css")
            (first / state).write_text("/* hotline + calendar */\n")
            self.assertEqual((second / state).read_text(), "/* default */\n")
            path = first / "config/homepage/custom.css"
            self.assertIn("SPDX-License-Identifier: Apache-2.0", path.read_text())
            self.assertIn("selected.css", path.read_text())

            #
            # Remove only the exact generated import when Swatcharr is deselected.
            #
            write_stack(self.catalog, self.catalog.resolve("plundarr"), first)
            seed = self.catalog.config_path(self.catalog.services["homepage"]) / "custom.css"
            self.assertEqual(path.read_bytes(), seed.read_bytes())
            path.write_bytes(b"")
            write_stack(self.catalog, self.catalog.resolve("plundarr", add={"swatcharr"}), first)
            self.assertIn("selected.css", path.read_text())
            path.write_text("/* My existing dashboard rules. */\n")
            write_stack(self.catalog, self.catalog.resolve("plundarr"), first)
            self.assertEqual(path.read_text(), "/* My existing dashboard rules. */\n")
            self.assertEqual((first / state).read_text(), "/* hotline + calendar */\n")
