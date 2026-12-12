#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_cli.py: Verify Maraudarr selections and isolated preset project directories.
#

"""Exercise CLI defaults, interactive selections, and output directory policy."""

from __future__ import annotations

import argparse
import io
import os
import shlex
import unittest
from contextlib import redirect_stdout
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

from maraudarr.catalog import Catalog

# Test internal planning and output policy without writing a generated deployment.
from maraudarr.cli import (
    _interactive_plan,  # pyright: ignore[reportPrivateUsage]
    _output_path,  # pyright: ignore[reportPrivateUsage]
    main,
)
from maraudarr.models import Service, StackPlan
from maraudarr.ui import UI


class MaraudarrCliTests(unittest.TestCase):
    """Keep CLI selections consistent and generated preset directories distinct."""

    @classmethod
    def setUpClass(cls) -> None:
        """Load the shared source catalog once for these output tests."""

        cls.catalog = Catalog(Path(__file__).resolve().parents[1])

    def test_output_root_places_each_preset_in_its_own_directory(self) -> None:
        """Avoid Compose, environment, and config collisions between presets."""

        arguments = argparse.Namespace(output=None, output_root="/tmp/maraudarr")

        self.assertEqual(
            _output_path(arguments, self.catalog.resolve("plundarr")),
            Path("/tmp/maraudarr/plundarr").resolve(),
        )
        self.assertEqual(
            _output_path(arguments, self.catalog.resolve("boudoirr")),
            Path("/tmp/maraudarr/boudoirr").resolve(),
        )

    def test_exact_output_remains_available_for_automation(self) -> None:
        """Keep matrix and advanced callers able to select one exact directory."""

        arguments = argparse.Namespace(output="/tmp/maraudarr-case", output_root=None)

        self.assertEqual(
            _output_path(arguments, self.catalog.resolve("jellyfin")),
            Path("/tmp/maraudarr-case").resolve(),
        )

    def test_default_output_root_is_the_dist_directory(self) -> None:
        """Make direct image use follow the same deployment layout as Make."""

        arguments = argparse.Namespace(output=None, output_root=None)

        # Remove any operator override so this case exercises the image default output root.
        environment = os.environ.copy()
        environment.pop("MARAUDARR_OUTPUT_ROOT", None)

        with patch.dict(os.environ, environment, clear=True):
            self.assertEqual(
                _output_path(arguments, self.catalog.resolve("plex")),
                Path("/output/dist/plex"),
            )

    def test_boudoirr_cli_default_and_removal_reach_the_generation_plan(self) -> None:
        """Keep all three companions selected initially and independently removable."""
        plans: list[StackPlan] = []
        companions = {"velvarr", "jellyfin", "stash"}
        removals = tuple(
            ",".join(group) for size in range(4) for group in combinations(sorted(companions), size)
        )

        def capture_write(
            catalog: Catalog,
            plan: StackPlan,
            output: Path,
            ui: UI,
            *,
            runtime_swatcharr_assets: bool = False,
        ) -> int:
            """Record resolved selections without writing private deployment files."""
            self.assertFalse(runtime_swatcharr_assets)
            plans.append(plan)
            return 0

        with (
            patch("maraudarr.cli.Catalog", return_value=self.catalog),
            patch("maraudarr.cli._write", side_effect=capture_write),
        ):
            for removed in removals:
                self.assertEqual(
                    main(["build", "--preset", "boudoirr", "--remove", removed, "--plain"]),
                    0,
                )

        for removed, plan in zip(removals, plans, strict=True):
            omitted = {name for name in removed.split(",") if name}
            self.assertEqual(companions.intersection(plan.service_ids), companions - omitted)

    def test_build_can_opt_in_to_runtime_swatcharr_assets(self) -> None:
        """The deterministic CLI passes a runtime asset request through to generation."""
        with (
            patch("maraudarr.cli.Catalog", return_value=self.catalog),
            patch("maraudarr.cli._write", return_value=0) as write,
        ):
            self.assertEqual(
                main(["build", "--add", "swatcharr", "--runtime-swatcharr-assets", "--plain"]),
                0,
            )

        self.assertEqual(write.call_args.kwargs, {"runtime_swatcharr_assets": True})

    def test_interactive_summary_recreates_the_plan_with_make_options(self) -> None:
        """Replay additions, removals, and automatic dependencies from the printed command."""
        cases = (
            (
                "boudoirr",
                set(self.catalog.preset("boudoirr").defaults) - {"velvarr"} | {"swatcharr"},
            ),
            ("custom", {"radarr", "swatcharr"}),
            ("watchtower", set(self.catalog.preset("watchtower").defaults)),
        )
        plans: list[StackPlan] = []

        def capture_write(
            catalog: Catalog,
            plan: StackPlan,
            output: Path,
            ui: UI,
            *,
            runtime_swatcharr_assets: bool = False,
        ) -> int:
            """Observe the plan without writing a deployment."""
            self.assertFalse(runtime_swatcharr_assets)
            plans.append(plan)
            return 0

        for preset, services in cases:
            with self.subTest(preset=preset):
                output = io.StringIO()
                with (
                    redirect_stdout(output),
                    patch("maraudarr.cli.Catalog", return_value=self.catalog),
                    patch("maraudarr.cli._write", side_effect=capture_write),
                    patch.object(UI, "choose_preset", return_value=preset),
                    patch.object(UI, "choose_services", return_value=services),
                ):
                    self.assertEqual(main(["configure", "--plain"]), 0)

                    command = next(
                        line for line in output.getvalue().splitlines() if line.startswith("make ")
                    )
                    executable, target, *make_args = shlex.split(command)
                    self.assertEqual((executable, target), ("make", "generate"))
                    settings = dict(item.split("=", 1) for item in make_args)

                    self.assertEqual(
                        main(
                            [
                                "build",
                                "--plain",
                                "--preset",
                                settings["PRESET"],
                                "--add",
                                settings["ADD_SERVICES"],
                                "--remove",
                                settings["REMOVE_SERVICES"],
                            ]
                        ),
                        0,
                    )
                    self.assertEqual(output.getvalue().count("make generate"), 1)

                self.assertEqual(plans[-2], plans[-1])

    def test_boudoirr_interactive_default_can_be_unchecked(self) -> None:
        """Keep all three companions checked initially without making them core."""
        ui = UI(plain=True)
        offered: list[set[str]] = []
        defaults: list[set[str]] = []
        plans: list[StackPlan] = []
        companions = {"velvarr", "jellyfin", "stash"}
        removals = tuple(
            ",".join(group) for size in range(4) for group in combinations(sorted(companions), size)
        )

        for removed in removals:

            def choose_services(
                services: list[Service], selected: set[str], *, omit: str = removed
            ) -> set[str]:
                """Keep defaults or simulate unchecking any combination of companions."""
                offered.append({service.id for service in services})
                defaults.append(selected.copy())
                return selected - {name for name in omit.split(",") if name}

            # Replace terminal input while exercising the real interactive plan resolution.
            with (
                redirect_stdout(io.StringIO()),
                patch.object(ui, "choose_preset", return_value="boudoirr"),
                patch.object(ui, "choose_services", side_effect=choose_services),
            ):
                plans.append(_interactive_plan(self.catalog, ui))

        for available, checked in zip(offered, defaults, strict=True):
            self.assertTrue(companions.issubset(available))
            self.assertTrue(companions.issubset(checked))

        for removed, plan in zip(removals, plans, strict=True):
            omitted = {name for name in removed.split(",") if name}
            self.assertEqual(companions.intersection(plan.service_ids), companions - omitted)


if __name__ == "__main__":
    unittest.main()
