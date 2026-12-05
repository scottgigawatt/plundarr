#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_swatcharr_native.py: Verify native web-client mounts and CSS entry points.
#

"""Keep the shared picker isolated from each app's existing customization files."""

import re
import unittest
from pathlib import Path

from maraudarr.catalog import Catalog
from maraudarr.render import render_compose
from maraudarr.text import extract_service


class NativeSwatcharrTests(unittest.TestCase):
    """Exercise the native Homepage, Jellyfin Web, and Stash integrations."""

    def test_only_selected_clients_mount_their_own_palette_assets(self) -> None:
        """An opted-in client needs its local layout, shared colors, and read-only state."""
        catalog = Catalog(Path(__file__).resolve().parents[1])
        targets = {
            "homepage": "/app/public/images/swatcharr",
            "jellyfin": "/jellyfin/jellyfin-web/swatcharr",
            "stash": "/config/plugins/swatcharr",
        }

        for app, target in targets.items():
            with self.subTest(app=app):
                selected = catalog.resolve("custom", selected={app, "swatcharr"})
                block = extract_service(render_compose(catalog, selected), app)

                for source, destination in (
                    (f"assets/{app}", "assets"),
                    ("assets/shared", "shared"),
                    ("state", "state"),
                ):
                    #
                    # Shared selection survives regeneration while bundled client styles are versioned.
                    #
                    bundle = "" if source == "state" else r"bundles/[0-9a-f]{16}/"
                    self.assertRegex(
                        block,
                        re.escape("${SWATCHARR_CONFIG_PATH}/")
                        + bundle
                        + re.escape(f"{source}:{target}/{destination}:ro"),
                    )

                #
                # The same preset without Swatcharr must still use the original client configuration.
                #
                standard = catalog.resolve("custom", selected={app})
                self.assertNotIn("SWATCHARR_CONFIG_PATH", render_compose(catalog, standard))

    def test_stash_plugin_exposes_only_the_bundled_styles_and_stack_selection(self) -> None:
        """Keep application settings and credentials outside the Stash plugin's public routes."""
        root = Path(__file__).resolve().parents[1] / "services/swatcharr/config/integrations/stash"
        manifest = (root / "swatcharr.yml").read_text()
        self.assertIn("    - assets/load-theme.js", manifest)
        mounts = [line.strip() for line in manifest.splitlines() if line.strip().startswith("/")]
        self.assertEqual(mounts, ["/assets: assets", "/shared: shared", "/state: state"])
        script = (root.parents[1] / "assets/stash/load-theme.js").read_text()
        self.assertIn("plugin/swatcharr/assets/state/selected.css", script)
        self.assertIn('selection.searchParams.set("v"', script)
