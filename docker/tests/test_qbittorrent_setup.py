#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_qbittorrent_setup.py: Check header preservation and rollback during Swatcharr setup.
#

"""Verify the current qBittorrent setup command's preference boundaries."""

import sys
import unittest
from contextlib import redirect_stderr
from http.client import HTTPMessage
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from maraudarr import qbittorrent_setup as setup


class QBittorrentSetupTests(unittest.TestCase):
    """Keep Web UI activation limited to the alternate interface and header fields."""

    def setUp(self) -> None:
        """Use active custom headers and simulate the built-in page's response."""
        self.original: dict[str, str | bool] = {
            setup.CUSTOM_HEADERS: "X-Operator: retained",
            setup.CUSTOM_ENABLED: True,
            setup.ALTERNATE_ENABLED: False,
            setup.ALTERNATE_PATH: "",
        }
        self.headers = HTTPMessage()
        self.headers.add_header("content-security-policy", "default-src 'self'")
        self.headers.add_header("Cross-Origin-Opener-Policy", "same-origin")
        self.headers.add_header("Referrer-Policy", "same-origin")

    def test_setup_rolls_back_when_the_alternate_page_cannot_be_verified(self) -> None:
        """Restore all changed fields when the endpoint serves the wrong page."""
        ui = Mock(spec=setup.WebUI)
        ui.origin = "http://127.0.0.1:8080"
        ui.preferences.return_value = self.original
        ui.request.side_effect = [
            (b"v5.3.1", HTTPMessage()),
            (b"built-in UI", self.headers),
            (b"v5.3.1", HTTPMessage()),
            (b"missing the Swatcharr loader", self.headers),
        ]

        with TemporaryDirectory() as directory:
            project = Path(directory)
            script = project / "runtime/qbittorrent_setup.py"
            backup = project / "qbittorrent-webui-settings.json"
            stderr = StringIO()
            with (
                patch.object(setup, "WebUI", return_value=ui),
                patch.object(setup, "_prepare"),
                patch.object(setup, "__file__", str(script)),
                patch.object(sys, "argv", [str(script), ui.origin]),
                patch("getpass.getpass", return_value="fixture"),
                redirect_stderr(stderr),
            ):
                self.assertEqual(setup.run(), 1)
            self.assertIn("Original settings restored", stderr.getvalue())

            self.assertFalse(backup.exists())
            self.assertEqual(ui.apply.call_count, 2)
            applied = ui.apply.call_args_list[0].args[0]
            self.assertEqual(set(applied), set(self.original))
            self.assertIn("X-Operator: retained", applied[setup.CUSTOM_HEADERS])
            self.assertIn("Referrer-Policy: same-origin", applied[setup.CUSTOM_HEADERS])
            self.assertIn(
                "content-security-policy: default-src 'self'", applied[setup.CUSTOM_HEADERS]
            )
            ui.apply.assert_called_with(self.original)

    def test_conflicting_content_policy_requires_review(self) -> None:
        """Leave operator policy intact when a captured response policy disagrees."""
        self.original[setup.CUSTOM_HEADERS] = "content-security-policy: default-src 'none'"
        ui = Mock(spec=setup.WebUI)
        ui.preferences.return_value = self.original
        ui.request.side_effect = [(b"v5.3.1", HTTPMessage()), (b"built-in UI", self.headers)]
        stderr = StringIO()
        with TemporaryDirectory() as directory:
            script = Path(directory) / "runtime/qbittorrent_setup.py"
            with (
                patch.object(setup, "WebUI", return_value=ui),
                patch.object(setup, "_prepare") as prepare,
                patch.object(setup, "__file__", str(script)),
                patch.object(sys, "argv", [str(script), "http://127.0.0.1:8080"]),
                patch("getpass.getpass", return_value="fixture"),
                redirect_stderr(stderr),
            ):
                self.assertEqual(setup.run(), 1)

        self.assertIn("content-security-policy", stderr.getvalue())
        prepare.assert_not_called()
        ui.apply.assert_not_called()
