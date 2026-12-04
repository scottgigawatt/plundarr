#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_whisparr_alt.py: Verify an opt-in second Whisparr with independent state.
#

"""Exercise selection, independent library paths, dashboard links, and safe regeneration."""

import io
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from maraudarr.catalog import Catalog
from maraudarr.cli import main
from maraudarr.render import (
    render_compose,
    render_environment,
    render_homepage_services,
    write_stack,
)
from maraudarr.text import extract_service
from maraudarr.ui import RICH_AVAILABLE, UI


class WhisparrAltTests(unittest.TestCase):
    """Keep the second instance optional and isolated from primary application state."""

    def setUp(self) -> None:
        """Load the real service catalog for each generated-stack scenario."""
        self.catalog = Catalog(Path(__file__).resolve().parents[1])

    def test_channel_selection_swaps_both_images_and_keeps_each_database(self) -> None:
        """Keep explicit custom v3 settings while switching and regenerating both channels."""
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("maraudarr.cli.Catalog", return_value=self.catalog),
            patch("maraudarr.render.validate_compose"),
            redirect_stdout(io.StringIO()),
        ):
            output = Path(temporary)
            args = [
                "build",
                "--plain",
                "--preset",
                "boudoirr",
                "--add",
                "whisparr-alt,homepage",
                "--output",
                temporary,
            ]
            self.assertEqual(main(args), 0)
            compose = (output / "docker-compose.yml").read_text()
            for prefix in ("WHISPARR", "WHISPARR_ALT"):
                self.assertIn(f"${{{prefix}_V5_IMAGE}}:${{{prefix}_V5_TAG}}", compose)
                self.assertIn(f"${{{prefix}_V5_CONFIG_PATH}}:/config:rw", compose)

            # A saved hotio installation has no channel marker and may use custom data paths.
            saved = (
                'WHISPARR_TAG="v3"\nWHISPARR_ALT_TAG="v3"\nWHISPARR_CONFIG_PATH="./custom-main"\n'
            )
            (output / ".env").write_text(saved)
            for choice, channel in (
                ([], "v3"),
                (["--whisparr-channel", "v5-develop"], "v5-develop"),
                ([], "v5-develop"),
                (["--whisparr-channel", "v3"], "v3"),
            ):
                self.assertEqual(main(args + choice), 0)
                environment = (output / ".env").read_text()
                compose = (output / "docker-compose.yml").read_text()
                for assignment in saved.splitlines():
                    self.assertIn(assignment, environment)
                self.assertIn(f'WHISPARR_CHANNEL="{channel}"', environment)
                expected = "_V5" if channel == "v5-develop" else ""
                for prefix in ("WHISPARR", "WHISPARR_ALT"):
                    self.assertIn(
                        f"${{{prefix}{expected}_IMAGE}}:${{{prefix}{expected}_TAG}}", compose
                    )
                    self.assertIn(f"${{{prefix}{expected}_CONFIG_PATH}}:/config:rw", compose)
                for app in ("whisparr", "whisparr-alt"):
                    directory = app + ("-v5" if channel == "v5-develop" else "")
                    self.assertTrue((output / "config" / directory / "README.md").is_file())

    def test_every_preset_starts_without_alt(self) -> None:
        """Avoid adding a second automation database through defaults or dependencies."""
        for preset_id in self.catalog.presets:
            with self.subTest(preset=preset_id):
                plan = self.catalog.resolve(
                    preset_id, add={"homepage"} if preset_id == "custom" else set()
                )

                self.assertNotIn("whisparr-alt", plan.service_ids)
                self.assertNotIn("WHISPARR_ALT_", render_compose(self.catalog, plan))
                self.assertNotIn(
                    "WHISPARR_ALT_",
                    render_environment(self.catalog, plan, None, generate_secrets=False),
                )

        # Custom selection must not introduce the primary instance or a local media server.
        plan = self.catalog.resolve("custom", selected={"whisparr-alt"})
        self.assertEqual(plan.service_ids, ("flaresolverr", "prowlarr", "whisparr-alt"))
        self.assertEqual(self.catalog.services["whisparr-alt"].named_volumes, {})
        self.assertEqual(self.catalog.services["whisparr-alt"].requires, ("prowlarr",))
        self.assertEqual(self.catalog.services["whisparr"].requires, ("prowlarr",))

    def test_chart_keeps_identity_mounts_and_health_independent(self) -> None:
        """Reuse arr hardening while keeping two database and port identities separate."""
        default = self.catalog.resolve("boudoirr")
        plan = self.catalog.resolve("boudoirr", add={"whisparr-alt"})
        compose = render_compose(self.catalog, plan)
        alt = extract_service(compose, "whisparr-alt")

        self.assertEqual(
            extract_service(compose, "whisparr"),
            extract_service(render_compose(self.catalog, default), "whisparr"),
        )
        self.assertIn("- *arr-stack-container", alt)
        self.assertIn("- *whisparr-healthcheck", alt)
        self.assertIn("image: ${WHISPARR_ALT_V5_IMAGE}:${WHISPARR_ALT_V5_TAG}", alt)
        self.assertIn("${COMPOSE_PROJECT_NAME}-whisparr-alt-${WHISPARR_ALT_V5_TAG}", alt)
        self.assertIn("hostname: whisparr-alt", alt)
        self.assertIn("${WHISPARR_ALT_WEBUI_PORT}:6969", alt)
        self.assertIn("${WHISPARR_ALT_V5_CONFIG_PATH}:/config:rw", alt)
        self.assertNotIn("${WHISPARR_ALT_DATA_PATH}:/data:rw", alt)
        self.assertIn("${WHISPARR_ALT_IMPORT_PATH}:/data/import:rw", alt)
        self.assertIn("${WHISPARR_ALT_MOVIES_PATH}:/data/movies:rw", alt)
        self.assertIn("${WHISPARR_ALT_SCENES_PATH}:/data/scenes:rw", alt)
        self.assertIn("${WHISPARR_ALT_RECYCLE_PATH}:/data/recycle:rw", alt)
        self.assertIn("${HOST_DOWNLOADS_PATH}:/downloads:rw", alt)
        self.assertIn("http://127.0.0.1:6969/ping", compose)

        # Selective mounts expose each library through stable paths without mounting the whole host root.
        for service_id, prefix in (("whisparr", "WHISPARR"), ("whisparr-alt", "WHISPARR_ALT")):
            service = extract_service(compose, service_id)
            self.assertNotIn(f"${{{prefix}_DATA_PATH}}", service)
            for kind, target in (
                ("IMPORT", "import"),
                ("MOVIES", "movies"),
                ("SCENES", "scenes"),
                ("RECYCLE", "recycle"),
            ):
                self.assertIn(f"${{{prefix}_{kind}_PATH}}:/data/{target}:rw", service)
            self.assertIn(
                "/data:rw,noexec,nosuid,size=1m,uid=${DEFAULT_PUID},gid=${DEFAULT_PGID}",
                re.sub(r"\\\n *", "", compose),
            )

        # Both instances use the same required indexer and wait for its healthcheck.
        for service_id in ("whisparr", "whisparr-alt"):
            service = extract_service(compose, service_id)
            self.assertIn(
                "- *prowlarr-dependency",
                service,
            )

        self.assertNotIn("WHISPARR_TAG", alt)
        self.assertNotIn("WHISPARR_ALT_TAG:-", alt)

    def test_environment_follows_preset_ports_and_media_roots(self) -> None:
        """Keep main and alternate movie and scene paths independent of provider choice."""
        for preset_id, port, media_root in (
            ("plundarr", 6970, "/volume1/plex"),
            ("boudoirr", 16970, "/volume1/jellyfin"),
            ("custom", 36970, "/volume1/plex"),
        ):
            with self.subTest(preset=preset_id):
                plan = self.catalog.resolve(preset_id, add={"whisparr", "whisparr-alt"})
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)

                self.assertIn('WHISPARR_ALT_TAG="${WHISPARR_ALT_TAG:-v3}"', environment)
                self.assertIn(
                    f'WHISPARR_ALT_WEBUI_PORT="${{WHISPARR_ALT_WEBUI_PORT:-{port}}}"',
                    environment,
                )
                self.assertIn(
                    'WHISPARR_ALT_CONFIG_PATH="${WHISPARR_ALT_CONFIG_PATH:-./config/whisparr-alt}"',
                    environment,
                )
                self.assertIn(
                    f'WHISPARR_ALT_DATA_PATH="${{WHISPARR_ALT_DATA_PATH:-{media_root}}}"',
                    environment,
                )
                for prefix, folders in (
                    (
                        "WHISPARR",
                        (
                            ("IMPORT", "import"),
                            ("MOVIES", "movies/main"),
                            ("SCENES", "scenes/main"),
                            ("RECYCLE", "recycle/main"),
                        ),
                    ),
                    (
                        "WHISPARR_ALT",
                        (
                            ("IMPORT", "import"),
                            ("MOVIES", "movies/alt"),
                            ("SCENES", "scenes/alt"),
                            ("RECYCLE", "recycle/alt"),
                        ),
                    ),
                ):
                    for kind, folder in folders:
                        self.assertIn(
                            f'{prefix}_{kind}_PATH="${{{prefix}_{kind}_PATH:-{media_root}/{folder}}}"',
                            environment,
                        )
                self.assertNotIn("METADATA_SOURCE", environment)

    def test_unused_data_roots_survive_regeneration_without_becoming_mounts(self) -> None:
        """Preserve retained data-root values without adding a broad filesystem mount."""
        plan = self.catalog.resolve("boudoirr", add={"whisparr-alt"})
        legacy = 'WHISPARR_DATA_PATH="/srv/legacy-primary"  # operator override\nWHISPARR_ALT_DATA_PATH="/srv/legacy-alt"\n'

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            env_path = output / ".env"
            env_path.write_text(legacy)

            with patch("maraudarr.render.validate_compose"):
                write_stack(self.catalog, plan, output)

            environment = env_path.read_text()
            example = (output / "example.env").read_text()
            compose = (output / "docker-compose.yml").read_text()

            for assignment in legacy.splitlines():
                self.assertIn(assignment.split("#", 1)[0].rstrip(), environment)

            for variable, default in (
                ("WHISPARR_DATA_PATH", "/volume1/jellyfin"),
                ("WHISPARR_ALT_DATA_PATH", "/volume1/jellyfin"),
            ):
                self.assertIn(f'{variable}="${{{variable}:-{default}}}"', example)
                self.assertNotIn(f"${{{variable}}}", compose)

            for generated in (environment, example):
                self.assertIn(
                    'WHISPARR_MOVIES_PATH="${WHISPARR_MOVIES_PATH:-/volume1/jellyfin/movies/main}"',
                    generated,
                )
                self.assertIn(
                    'WHISPARR_ALT_MOVIES_PATH="${WHISPARR_ALT_MOVIES_PATH:-/volume1/jellyfin/movies/alt}"',
                    generated,
                )
                self.assertIn(
                    'WHISPARR_IMPORT_PATH="${WHISPARR_IMPORT_PATH:-/volume1/jellyfin/import}"',
                    generated,
                )
                self.assertIn(
                    'WHISPARR_ALT_IMPORT_PATH="${WHISPARR_ALT_IMPORT_PATH:-/volume1/jellyfin/import}"',
                    generated,
                )

    def test_homepage_cards_follow_each_instance_independently(self) -> None:
        """Show both selected instances without leaking variables for an absent instance."""
        for services in (
            {"homepage"},
            {"whisparr", "whisparr-alt"},
            {"homepage", "whisparr"},
            {"homepage", "whisparr-alt"},
            {"homepage", "whisparr", "whisparr-alt"},
        ):
            with self.subTest(services=services):
                plan = self.catalog.resolve("custom", selected=services)
                compose = render_compose(self.catalog, plan)
                environment = render_environment(self.catalog, plan, None, generate_secrets=False)
                homepage = (
                    render_homepage_services(self.catalog, plan) if "homepage" in services else ""
                )

                # Browser links and container identities must belong to the same instance.
                for service_id, title, prefix in (
                    ("whisparr", "Whisparr", "WHISPARR"),
                    ("whisparr-alt", "Whisparr Alt", "WHISPARR_ALT"),
                ):
                    has_card = "homepage" in services and service_id in services
                    self.assertEqual(f"HOMEPAGE_VAR_{prefix}_HREF" in compose, has_card)
                    self.assertEqual(f"HOMEPAGE_VAR_{prefix}_HREF" in environment, has_card)
                    self.assertEqual(homepage.count(f"- {title}:"), int(has_card))

                    if has_card:
                        self.assertIn(f"{{{{HOMEPAGE_VAR_{prefix}_CONTAINER}}}}", homepage)
                        self.assertIn(
                            f"HOMEPAGE_VAR_{prefix}_CONTAINER: ${{COMPOSE_PROJECT_NAME}}-{service_id}-${{{prefix}_V5_TAG}}",
                            compose,
                        )
                        self.assertIn(
                            f'HOMEPAGE_VAR_{prefix}_HREF="${{HOMEPAGE_VAR_{prefix}_HREF:-http://host.or.ip:${{{prefix}_WEBUI_PORT}}}}"',
                            environment,
                        )

    def test_regeneration_preserves_overrides_and_both_databases(self) -> None:
        """Survive removal and reselection without losing either application's configuration."""
        plan = replace(
            self.catalog.resolve("boudoirr", add={"whisparr-alt", "homepage"}),
            whisparr_channel="v3",
        )

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)

            # Compose matrix tests cover real validation; this fixture isolates state preservation.
            with patch("maraudarr.render.validate_compose"):
                _, env_path, config_path = write_stack(self.catalog, plan, output)

            for environment in (env_path.read_text(), (output / "example.env").read_text()):
                self.assertIn(
                    'WHISPARR_ALT_WEBUI_PORT="${WHISPARR_ALT_WEBUI_PORT:-16970}"', environment
                )
                self.assertIn('WHISPARR_ALT_TAG="${WHISPARR_ALT_TAG:-v3}"', environment)

            # Preserve previous movie defaults alongside custom operator paths and ports.
            overrides = (
                'WHISPARR_ALT_TAG="v3-test"',
                'WHISPARR_ALT_WEBUI_PORT="17970"',
                'WHISPARR_ALT_CONFIG_PATH="./config/alternate"',
                'WHISPARR_ALT_DATA_PATH="/srv/library/alternate"',
                'WHISPARR_DATA_PATH="/srv/library/legacy-primary"',
                'WHISPARR_IMPORT_PATH="/srv/library/shared-import"',
                'WHISPARR_MOVIES_PATH="/volume1/jellyfin/movies/tpdb"',
                'WHISPARR_SCENES_PATH="/srv/library/main-scenes"',
                'WHISPARR_RECYCLE_PATH="/srv/library/main-recycle"',
                'WHISPARR_ALT_IMPORT_PATH="/srv/library/shared-import"',
                'WHISPARR_ALT_MOVIES_PATH="/volume1/jellyfin/movies/tmdb"',
                'WHISPARR_ALT_SCENES_PATH="/srv/library/alt-scenes"',
                'WHISPARR_ALT_RECYCLE_PATH="/srv/library/alt-recycle"',
                'HOMEPAGE_VAR_WHISPARR_ALT_HREF="https://alternate.example.com"',
                'HOMEPAGE_VAR_WHISPARR_HREF="https://primary.example.com"',
            )
            env_path.write_text("\n".join(overrides) + '\nWHISPARR_WEBUI_PORT="17969"\n')
            primary_database = config_path / "whisparr/whisparr.db"
            alternate_database = config_path / "whisparr-alt/whisparr.db"
            alternate_config = config_path / "whisparr-alt/config.xml"
            primary_database.write_bytes(b"primary operator database fixture")
            alternate_database.write_bytes(b"alternate operator database fixture")
            alternate_config.write_text("<Config><ApiKey>synthetic-fixture</ApiKey></Config>\n")

            with patch("maraudarr.render.validate_compose"):
                removed = self.catalog.resolve("boudoirr", add={"homepage"})
                write_stack(self.catalog, removed, output)
                self.assertNotIn("  whisparr-alt:", (output / "docker-compose.yml").read_text())
                removed_homepage = (config_path / "homepage/services.yaml").read_text()
                self.assertNotIn("- Whisparr Alt:", removed_homepage)
                self.assertEqual(removed_homepage.count("- Whisparr:"), 1)
                write_stack(self.catalog, plan, output)

            # Existing assignments and application-owned files survive both regeneration operations.
            regenerated = env_path.read_text()

            for assignment in overrides:
                self.assertIn(assignment, regenerated)

            self.assertIn('WHISPARR_WEBUI_PORT="17969"', regenerated)
            self.assertEqual(primary_database.read_bytes(), b"primary operator database fixture")
            self.assertEqual(
                alternate_database.read_bytes(), b"alternate operator database fixture"
            )
            self.assertIn("synthetic-fixture", alternate_config.read_text())
            regenerated_homepage = (config_path / "homepage/services.yaml").read_text()
            self.assertEqual(regenerated_homepage.count("- Whisparr:"), 1)
            self.assertEqual(regenerated_homepage.count("- Whisparr Alt:"), 1)
            self.assertIn(
                'WHISPARR_ALT_WEBUI_PORT="${WHISPARR_ALT_WEBUI_PORT:-16970}"',
                (output / "example.env").read_text(),
            )

    def test_cli_add_selects_alt_and_reports_setup_boundaries(self) -> None:
        """Exercise build flags through the public CLI and report instance-specific setup."""
        with tempfile.TemporaryDirectory() as temporary:
            output = io.StringIO()

            with redirect_stdout(output), patch("maraudarr.render.validate_compose"):
                status = main(
                    [
                        "--plain",
                        "build",
                        "--preset",
                        "boudoirr",
                        "--add",
                        "whisparr-alt",
                        "--output",
                        temporary,
                    ]
                )

            self.assertEqual(status, 0)
            self.assertIn("  whisparr-alt:", (Path(temporary) / "docker-compose.yml").read_text())
            self.assertIn(
                "Keep Whisparr Alt's config, host libraries, and recycling bin separate.",
                output.getvalue(),
            )
            self.assertIn("distinct download category", output.getvalue())

    @unittest.skipUnless(RICH_AVAILABLE, "Questionary and Rich are not installed")
    def test_interactive_choice_starts_unchecked_and_can_be_selected(self) -> None:
        """Exercise the actual picker choice without quietly making Alt a preset default."""
        from questionary import Choice

        ui = UI()
        ui.plain = False
        service = self.catalog.services["whisparr-alt"]
        preset = self.catalog.preset("boudoirr")

        with (
            patch("maraudarr.ui.sys.stdin.isatty", return_value=True),
            patch("maraudarr.ui.prompts.Choice", wraps=Choice) as choice_factory,
            patch("maraudarr.ui.prompts.checkbox") as checkbox,
        ):
            checkbox.return_value.ask.return_value = ["whisparr-alt"]
            chosen = ui.choose_services([service], set(preset.core + preset.defaults))

        choice_factory.assert_called_once_with(service.title, service.id, checked=False)
        self.assertEqual(chosen, {"whisparr-alt"})


if __name__ == "__main__":
    unittest.main()
