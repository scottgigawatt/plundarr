#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_swatcharr_stack.py: Check optional Swatcharr integration in generated stacks.
#

"""Protect existing deployments and exercise native theme selection across generation."""

import re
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
        marker = bundle / "integrations/.publish-dir-v1"
        marker.parent.mkdir()
        marker.write_text("0.5.0\n")
        for name in (
            "state/selected.css",
            "assets/shared/load-theme.js",
            "assets/shared/swatcharr.svg",
            "assets/stash/load-theme.js",
            "hooks/91-swatcharr.sh",
            "integrations/qbittorrent/prepare.py",
            "LICENSE",
        ):
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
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

    def test_whisparr_stages_the_hook_before_s6_only_when_themed(self) -> None:
        """Keep the executable off the share and preserve stock startup without Swatcharr."""
        for app in ("whisparr", "whisparr-alt"):
            with self.subTest(app=app):
                native = render_compose(
                    self.catalog, self.catalog.resolve("custom", selected={app})
                )
                self.assertNotIn("whisparr-swatcharr-init", native)
                self.assertNotIn("90-swatcharr.sh", extract_service(native, app))

                plan = self.catalog.resolve("custom", selected={app, "swatcharr"})
                themed = render_compose(self.catalog, plan, runtime_swatcharr_assets=True)
                service = extract_service(themed, app)
                self.assertIn("- *whisparr-swatcharr-init", service)
                self.assertIn(":/etc/swatcharr/90-swatcharr.sh:ro", service)
                self.assertNotIn(":/etc/cont-init.d/90-swatcharr.sh:ro", service)
                self.assertIn("install -D -m 0755 /etc/swatcharr/90-swatcharr.sh", themed)
                self.assertIn('exec /init "$$@"', themed)

    def test_runtime_swatcharr_mounts_are_fixed_and_read_only_for_clients(self) -> None:
        """All native apps share the runtime export while the picker alone can write it."""
        apps = {
            "bazarr": "bazarr",
            "homepage": "homepage",
            "jellyfin": "jellyfin",
            "lidarr": "lidarr",
            "nzbget": "nzbget",
            "prowlarr": "prowlarr",
            "qbittorrent": "qbittorrent",
            "radarr": "radarr",
            "sonarr": "sonarr",
            "sonarr-anime": "sonarr",
            "stash": "stash",
            "whisparr": "whisparr",
            "whisparr-alt": "whisparr",
        }
        plan = self.catalog.resolve("custom", selected={"swatcharr", *apps})
        compose = render_compose(self.catalog, plan, runtime_swatcharr_assets=True)
        self.assertNotIn("/bundles/", compose)
        self.assertIn("SWATCHARR_PUBLISH_DIR: /published", compose)
        picker = extract_service(compose, "swatcharr")
        self.assertIn("/published:/published:rw", picker)
        self.assertIn("/state:/state:rw", picker)
        self.assertNotIn("/runtime/", picker)

        for app, client in apps.items():
            with self.subTest(app=app):
                chart = extract_service(compose, app)
                self.assertRegex(chart, r"/published:/[^\n]+/published:ro")
                self.assertRegex(chart, rf"/published/selection/{client}:/[^\n]+/state:ro")
                self.assertNotRegex(chart, r"SWATCHARR_CONFIG_PATH[^\n]+:rw")

        self.assertIn("/runtime/hooks/90-swatcharr.sh:", extract_service(compose, "radarr"))
        self.assertIn("/runtime/stash:/config/plugins/swatcharr/assets:ro", compose)

    def test_generation_provides_qbittorrent_setup_and_preserves_state(self) -> None:
        """Seed the current mount directories without replacing the prepared UI or palette."""
        plan = self.catalog.resolve("custom", selected={"swatcharr", "qbittorrent"})
        with tempfile.TemporaryDirectory() as temporary, patch("maraudarr.render.validate_compose"):
            output = Path(temporary)
            compose, _, config = write_stack(self.catalog, plan, output)
            picker = config / "swatcharr"
            chart = compose.read_text()
            self.assertIn("SWATCHARR_PUBLISH_DIR: /published", chart)
            services = ",".join(plan.service_ids)
            self.assertIn(f'SWATCHARR_SERVICES: "{services}"', extract_service(chart, "swatcharr"))
            self.assertTrue((picker / "published/selection/qbittorrent").is_dir())
            self.assertTrue((picker / "runtime/qbittorrent_setup.py").is_file())
            for file in (
                "integrations/qbittorrent/prepare.py",
                "assets/shared/load-theme.js",
                "LICENSE",
            ):
                self.assertTrue((picker / "runtime" / file).is_file())
            self.assertTrue((picker / "runtime/hooks/90-swatcharr.sh").stat().st_mode & 0o111)

            mount = extract_service(chart, "qbittorrent")
            self.assertIn("/qbittorrent-webui:/swatcharr-qbittorrent:ro", mount)
            for source, target in (
                ("published", "published"),
                ("published/selection/qbittorrent", "state"),
            ):
                self.assertTrue((picker / "qbittorrent-webui/private/swatcharr" / target).is_dir())
                self.assertIn(
                    f"/{source}:/swatcharr-qbittorrent/private/swatcharr/{target}:ro", mount
                )

            ui = picker / "qbittorrent-webui/private/index.html"
            ui.write_text("<p>Prepared Web UI</p>\n")
            selected = picker / "state/selected.css"
            selected.write_text("/* existing choice */\n")
            write_stack(self.catalog, plan, output)
            self.assertEqual(compose.read_text(), chart)
            self.assertEqual(ui.read_text(), "<p>Prepared Web UI</p>\n")
            self.assertEqual(selected.read_text(), "/* existing choice */\n")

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

    def test_picker_and_integration_image_follow_latest(self) -> None:
        """Keep the picker default and the build donor on the floating stable channel."""
        dockerfile = self.catalog.source_path("Dockerfile").read_text()
        donor = re.search(r"^FROM (\S+):(latest) AS swatcharr$", dockerfile, re.M)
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

    def test_separate_deployments_and_homepage_customization(self) -> None:
        """Two presets keep separate palettes and preserve their own Homepage styling."""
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
