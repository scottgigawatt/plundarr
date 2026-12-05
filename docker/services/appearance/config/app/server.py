#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# server.py: Serve the Appearance picker and save the shared app stylesheet.
#

"""Serve the stack's theme preference using only the Python standard library."""

import argparse
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast
from urllib.parse import urlsplit

STYLESHEETS = {
    "default": "/* Use the application's own styles. */\n",
    **{
        theme: f'@import url("../assets/{theme}.css");\n'
        for theme in ("nord", "dracula", "hotline")
    },
}

# Serve only the public picker files. The script and state directory share no public route.
PUBLIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/appearance.css": ("appearance.css", "text/css; charset=utf-8"),
    "/appearance.js": ("appearance.js", "text/javascript; charset=utf-8"),
}


def read_theme(selection: Path) -> str:
    """Recognize only the stylesheet bodies produced by the picker."""
    content = selection.read_text(encoding="utf-8")

    for theme, stylesheet in STYLESHEETS.items():
        if content == stylesheet:
            return theme

    raise ValueError("The saved theme is unrecognized. Choose a theme to replace it.")


def save_theme(selection: Path, theme: str, *, only_if_missing: bool = False) -> None:
    """Atomically publish one complete stylesheet to every participating app."""
    stylesheet = STYLESHEETS[theme]
    temporary = NamedTemporaryFile(dir=selection.parent, delete=False, mode="w", encoding="utf-8")

    try:
        with temporary:
            temporary.write(stylesheet)

            # Web servers in the other containers may run under different user IDs.
            os.fchmod(temporary.fileno(), 0o644)

        if only_if_missing:
            # Publish a complete initial sheet without overwriting a concurrent selection.
            try:
                os.link(temporary.name, selection)
            except FileExistsError:
                pass
        else:
            os.replace(temporary.name, selection)
    finally:
        Path(temporary.name).unlink(missing_ok=True)


def trusted_host(authority: str, allowed_host: str) -> bool:
    """Allow local names, literal addresses, or an explicitly configured DNS hostname."""
    if not re.fullmatch(r"[a-zA-Z0-9.:\[\]-]+", authority):
        return False

    try:
        parsed = urlsplit(f"//{authority}")
        hostname = (parsed.hostname or "").removesuffix(".")

        # Reading the parsed port rejects malformed and out-of-range values.
        if parsed.port == 0 or not hostname:
            return False
    except ValueError:
        return False

    try:
        ip_address(hostname)
    except ValueError:
        labels = hostname.split(".")

        if not all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels
        ):
            return False

        return (
            len(labels) == 1
            or hostname.endswith((".local", ".localhost", ".home.arpa"))
            or hostname == allowed_host.lower().removesuffix(".")
        )

    return True


class PickerHandler(BaseHTTPRequestHandler):
    """Serve a small same-origin UI; only a JSON POST can change the theme."""

    app_dir = Path(__file__).resolve().parent
    selection = Path("/state/selected.css")
    allowed_host = os.environ.get("APPEARANCE_ALLOWED_HOST", "")
    timeout = 10

    def respond(self, status: int, content_type: str, body: bytes) -> None:
        """Send a complete, non-cacheable response with an explicit content type."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self' data:; font-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def json_response(self, status: int, **fields: str) -> None:
        """Use the same response format for updates and validation failures."""
        self.respond(status, "application/json", json.dumps(fields).encode("utf-8"))

    def do_GET(self) -> None:
        """Return the current selection or one of the bundled picker files."""
        path = self.path.partition("?")[0]

        if path == "/api/theme":
            try:
                theme = read_theme(self.selection)
            except ValueError:
                self.json_response(
                    409, error="The saved stylesheet is unrecognized. Choose a replacement."
                )
                return
            except OSError:
                self.json_response(
                    500, error="Could not read the saved theme. Check the state directory."
                )
                return

            self.json_response(200, theme=theme)
            return

        asset = PUBLIC_FILES.get(path)

        if asset is None:
            self.json_response(404, error="Unknown path.")
            return

        filename, content_type = asset

        try:
            content = (self.app_dir / filename).read_bytes()
        except OSError:
            self.json_response(
                500, error="Could not read the picker files. Check the app directory."
            )
            return

        self.respond(200, content_type, content)

    def do_POST(self) -> None:
        """Accept a supported theme from the picker origin."""
        if self.path != "/api/theme":
            self.json_response(404, error="Unknown path.")
            return

        # A reverse proxy can terminate HTTPS; browsers still send its public host and origin.
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")

        if (
            not host
            or origin not in (f"http://{host}", f"https://{host}")
            or not trusted_host(host, self.allowed_host)
        ):
            self.json_response(403, error="Open the picker directly to change its theme.")
            return

        if self.headers.get_content_type() != "application/json":
            self.json_response(415, error="Send the theme as JSON.")
            return

        # Bound reads before decoding and refuse ambiguous request framing.
        lengths = self.headers.get_all("Content-Length", [])

        if (
            self.headers.get("Transfer-Encoding")
            or len(lengths) != 1
            or not lengths[0].isascii()
            or not lengths[0].isdecimal()
            or len(lengths[0]) > 3
        ):
            self.json_response(400, error="A single bounded Content-Length is required.")
            return

        length = int(lengths[0])

        if not 0 < length <= 256:
            self.json_response(413, error="The theme selection exceeds the size limit.")
            return

        try:
            payload: object = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError:
            self.json_response(400, error="Invalid JSON.")
            return

        fields = cast(dict[str, object], payload) if isinstance(payload, dict) else {}
        theme = fields.get("theme")

        if set(fields) != {"theme"} or not isinstance(theme, str) or theme not in STYLESHEETS:
            self.json_response(400, error="Choose a listed theme.")
            return

        try:
            save_theme(self.selection, theme)
        except OSError:
            self.json_response(
                500, error="Could not save the theme. Check state directory permissions."
            )
            return

        self.json_response(200, theme=theme)


def main() -> None:
    """Start the picker and initialize only a new state directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="0.0.0.0", help="Interface to listen on.")
    parser.add_argument("--port", type=int, default=8080, help="TCP port to listen on.")
    parser.add_argument(
        "--state-dir", type=Path, default=Path("/state"), help="Writable theme state."
    )
    args = parser.parse_args()

    selection = Path(args.state_dir) / "selected.css"
    selection.parent.mkdir(parents=True, exist_ok=True)

    if not selection.exists():
        save_theme(selection, "default", only_if_missing=True)

    PickerHandler.selection = selection

    with ThreadingHTTPServer((args.bind, args.port), PickerHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
