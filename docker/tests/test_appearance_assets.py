#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_appearance_assets.py: Verify that each appearance preset loads local dependencies.
#

"""Follow the stylesheet URLs the browser receives for each app and UI layout."""

import re
import unittest
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ASSETS = Path(__file__).resolve().parents[1] / "services/appearance/config/assets"
RESOURCE = re.compile(r"""(?:url\(\s*|@import\s+(?=["']))["']?([^)"']+)""", re.IGNORECASE)


class AppearanceAssetsTests(unittest.TestCase):
    """Catch upstream style changes that would fetch from outside the app or break an import."""

    def test_palette_dependencies(self) -> None:
        """Every palette must resolve its app layout and color definitions through local mounts."""
        for app, layout in (
            ("radarr", "radarr-base.css"),
            ("sonarr", "sonarr-base.css"),
            ("sonarr", "sonarr-v5-base.css"),
        ):
            for palette in ("nord", "dracula", "hotline"):
                with self.subTest(app=app, layout=layout, palette=palette):
                    paths = self.local_stylesheets(app, layout, palette)
                    self.assertIn(f"/assets/{layout}", paths)
                    self.assertIn(f"/shared/{palette}.css", paths)

    def local_stylesheets(self, app: str, layout: str, palette: str) -> set[str]:
        """Walk the public URLs, accounting for the Sonarr layout selected at startup."""
        pending = [f"/assets/{palette}.css"]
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
            css = re.sub(r"/\*.*?\*/", "", source.read_text(encoding="utf-8"), flags=re.DOTALL)

            # Nested imports must resolve below the same app URL, including behind a URL base.
            for match in RESOURCE.finditer(css):
                reference = match[1].strip()
                self.assertFalse(urlsplit(reference).scheme or reference.startswith("/"), reference)
                pending.append(urljoin(path, reference))

        return seen
