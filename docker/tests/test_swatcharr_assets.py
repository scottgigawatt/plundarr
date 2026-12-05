#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_swatcharr_assets.py: Verify that each Swatcharr palette loads local dependencies.
#

"""Follow the stylesheet URLs the browser receives for each app and UI layout."""

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from docker.services.swatcharr.config.app.server import CATALOG, PRESET_BADGES

ASSETS = Path(__file__).resolve().parents[1] / "services/swatcharr/config/assets"
RESOURCE = re.compile(r"""(?:url\(\s*|@import\s+(?=["']))["']?([^)"']+)""", re.IGNORECASE)


class SwatcharrAssetsTests(unittest.TestCase):
    """Catch upstream style changes that would fetch from outside the app or break an import."""

    def test_gallery_has_every_advertised_image(self) -> None:
        """The offline gallery and running picker share the same bounded set of local WebP images."""
        previews = ASSETS.parent / "app/previews"
        expected = {Path(badge).name for badge in PRESET_BADGES.values()}

        for theme in CATALOG["themes"]:
            if theme["id"] == "default":
                self.assertFalse(theme["screenshots"])
                continue

            self.assertTrue(theme["screenshots"])
            for subject in ("banner", *theme["screenshots"]):
                expected.add(f"{theme['id']}-{subject}.webp")

        #
        # Both gallery artwork and preset badges must be real local images.
        #
        self.assertEqual({path.name for path in previews.glob("*.webp")}, expected)

        for name in sorted(expected):
            with self.subTest(name=name):
                data = (previews / name).read_bytes()
                self.assertEqual((data[:4], data[8:12]), (b"RIFF", b"WEBP"))

    def test_fan_deck_matches_gallery(self) -> None:
        """Each blade uses the three colors of its gallery palette in binding-to-tip order."""
        svg = ET.parse(ASSETS / "shared/swatcharr.svg")
        ns = {"svg": "http://www.w3.org/2000/svg"}
        blades = svg.findall("svg:g", ns)
        palettes = [theme for theme in CATALOG["themes"] if theme["id"] != "default"]
        self.assertEqual([blade.get("id") for blade in blades], [theme["id"] for theme in palettes])

        #
        # Color order matters because the visible tip remains on top when the deck is folded.
        #
        for blade, theme in zip(blades, palettes, strict=True):
            with self.subTest(theme=theme["id"]):
                bands = blade.findall("svg:g/svg:rect", ns)
                self.assertEqual([band.get("fill") for band in bands], theme["swatches"])

    def test_theme_link_follows_lazy_servarr_styles(self) -> None:
        """Keep the theme later in the cascade when the app inserts page styles in its head."""
        loader = (ASSETS / "shared/load-theme.js").read_text()
        hook = (ASSETS.parent / "hooks/90-swatcharr.sh").read_text()

        #
        # The body exists when the deferred loader runs, and its link follows later head styles.
        #
        self.assertIn("<script defer ", hook)
        self.assertIn("document.body.append(stylesheet)", loader)

    def test_palette_dependencies(self) -> None:
        """Every palette must resolve its app layout and color definitions through local mounts."""

        #
        # Both Sonarr layouts use the same public URL and select their layout at startup.
        #
        layouts = {
            "radarr": ("../shared/radarr-base.css",),
            "sonarr": ("sonarr-base.css", "sonarr-v5-base.css"),
            "whisparr": ("../shared/radarr-base.css",),
        }
        aliases = {"sonarr-anime": "sonarr", "whisparr-alt": "whisparr"}
        apps = {aliases.get(app, app) for app in CATALOG["apps"] if app != "swatcharr"}
        palettes = [theme["id"] for theme in CATALOG["themes"] if theme["id"] != "default"]

        for app in sorted(apps):
            for layout in layouts.get(app, ("base.css",)):
                for palette in palettes:
                    with self.subTest(app=app, layout=layout, palette=palette):
                        paths = self.local_stylesheets(app, layout, palette)
                        self.assertIn(urljoin("/assets/", layout), paths)
                        self.assertIn(f"/shared/{palette}.css", paths)

    def local_stylesheets(self, app: str, layout: str, palette: str) -> set[str]:
        """Walk the public URLs, accounting for the Sonarr layout selected at startup."""
        pending = ["/assets/base.css", f"/shared/{palette}.css"]
        pending.extend(f"/shared/{addon['id']}.css" for addon in CATALOG["addons"])
        seen: set[str] = set()

        while pending:
            path = pending.pop()

            if path in seen:
                continue

            seen.add(path)

            if path == "/sonarr-layout.css":
                pending.append(f"/assets/{layout}")
                continue

            directory, filename = path.lstrip("/").split("/", 1)
            self.assertIn(directory, ("assets", "shared"))
            source = ASSETS / (app if directory == "assets" else "shared") / filename

            #
            # Wordmark images must be genuine bundled PNGs rather than HTML error pages.
            #
            if source.suffix == ".png":
                self.assertEqual(source.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                continue

            self.assertEqual(source.suffix, ".css")
            css = re.sub(r"/\*.*?\*/", "", source.read_text(encoding="utf-8"), flags=re.DOTALL)

            #
            # Nested imports must resolve below the same app URL, including behind a URL base.
            #
            for match in RESOURCE.finditer(css):
                reference = match[1].strip()
                self.assertFalse(urlsplit(reference).scheme or reference.startswith("/"), reference)
                pending.append(urljoin(path, reference))

        return seen
