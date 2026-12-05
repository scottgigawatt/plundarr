#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# server.py: Serve the Swatcharr picker and save the shared app stylesheet.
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
from typing import NamedTuple, TypedDict, cast
from urllib.parse import urlsplit


class Theme(TypedDict):
    """A named palette and its representative gallery colors."""

    id: str
    name: str
    swatches: list[str]
    screenshots: list[str]


class Addon(TypedDict):
    """An optional visual change for a specific group of apps."""

    id: str
    name: str
    description: str
    apps: list[str]


class Catalog(TypedDict):
    """Metadata bundled and tested with the offline picker."""

    themes: list[Theme]
    addons: list[Addon]
    apps: dict[str, str]


class Selection(NamedTuple):
    """One preference shared by the apps in this generated project."""

    theme: str
    addons: tuple[str, ...] = ()


# The browser loads this same JSON assignment directly when previewing a local file.
catalog_source = Path(__file__).with_name("catalog.js").read_text(encoding="utf-8")
CATALOG = cast(
    Catalog,
    json.loads(
        catalog_source.split("globalThis.swatcharrCatalog = ", 1)[1].strip().removesuffix(";")
    ),
)
STYLESHEETS = {
    item["id"]: (
        "/* Use the application's own styles. */\n"
        if item["id"] == "default"
        else f'@import url("../assets/base.css");\n@import url("../shared/{item["id"]}.css");\n'
    )
    for item in CATALOG["themes"]
}
ADDON_RULES = {
    item["id"]: f'@import url("../shared/{item["id"]}.css");\n' for item in CATALOG["addons"]
}

# Only presets with their own artwork receive a badge beside their name.
PRESET_BADGES = {
    "Plundarr": "previews/plundarr-badge.webp",
    "Boudoirr": "previews/boudoirr-badge.webp",
}

# Serve only the public picker files. The script and state directory share no public route.
PUBLIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/swatcharr.css": ("swatcharr.css", "text/css; charset=utf-8"),
    "/catalog.js": ("catalog.js", "text/javascript; charset=utf-8"),
    "/swatcharr.js": ("swatcharr.js", "text/javascript; charset=utf-8"),
}

# Badge routes come from the fixed list of bundled images, independently of the host's settings.
for badge in PRESET_BADGES.values():
    PUBLIC_FILES[f"/{badge}"] = (badge, "image/webp")

# Only published banners and screenshots can be served from the preview directory.
for theme in CATALOG["themes"]:
    if theme["id"] == "default":
        continue

    for subject in ("banner", *theme["screenshots"]):
        filename = f"previews/{theme['id']}-{subject}.webp"
        PUBLIC_FILES[f"/{filename}"] = (filename, "image/webp")


def read_selection(selection: Path) -> Selection:
    """Accept only the exact local imports the picker can write."""
    content = selection.read_text(encoding="utf-8")

    for theme, stylesheet in STYLESHEETS.items():
        if not content.startswith(stylesheet):
            continue

        remaining = content.removeprefix(stylesheet)
        addons = tuple(key for key, rule in ADDON_RULES.items() if rule in remaining)

        if remaining == "".join(ADDON_RULES[key] for key in addons) and (
            not addons or theme != "default"
        ):
            return Selection(theme, addons)

    # Recognize the earlier preview's three exact imports when upgrading that project.
    for theme in ("nord", "dracula", "hotline"):
        if content == f'@import url("../assets/{theme}.css");\n':
            return Selection(theme)

    raise ValueError("The saved theme is unrecognized. Choose a theme to replace it.")


def save_theme(
    selection: Path, theme: str, addons: tuple[str, ...] = (), *, only_if_missing: bool = False
) -> None:
    """Atomically publish a palette and all its add-ons in one complete stylesheet."""
    stylesheet = STYLESHEETS[theme] + "".join(ADDON_RULES[key] for key in addons)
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
    shared_dir = app_dir.parent / "assets/shared"
    preset = os.environ.get("SWATCHARR_PRESET", "")
    services = os.environ.get("SWATCHARR_SERVICES", ",".join(CATALOG["apps"])).split(",")
    allowed_host = os.environ.get("SWATCHARR_ALLOWED_HOST", "")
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
            "img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def json_response(
        self,
        status: int,
        **fields: str | tuple[str, ...] | list[str] | list[Theme] | list[Addon] | None,
    ) -> None:
        """Use the same response format for updates and validation failures."""
        self.respond(status, "application/json", json.dumps(fields).encode("utf-8"))

    def available_apps(self) -> list[str]:
        """Report the supported apps selected in this deployment."""
        return [name for key, name in CATALOG["apps"].items() if key in self.services]

    def available_addons(self) -> list[Addon]:
        """Show only the applicable apps beside each add-on."""
        apps = set(self.available_apps())
        result: list[Addon] = []

        for item in CATALOG["addons"]:
            matches = [name for name in item["apps"] if name in apps]
            if matches:
                result.append({**item, "apps": matches})

        return result

    def do_GET(self) -> None:
        """Return the current selection or one of the bundled picker files."""
        path = self.path.partition("?")[0]

        if path == "/api/catalog":
            self.json_response(
                200,
                preset=self.preset,
                badge=PRESET_BADGES.get(self.preset),
                themes=CATALOG["themes"],
                addons=self.available_addons(),
                apps=self.available_apps(),
            )
            return

        if path == "/api/theme":
            try:
                choice = read_selection(self.selection)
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

            # A regenerated stack may no longer contain an app that used a saved add-on.
            available = {item["id"] for item in self.available_addons()}
            self.json_response(
                200, theme=choice.theme, addons=[key for key in choice.addons if key in available]
            )
            return

        asset = PUBLIC_FILES.get(path)
        directory = self.app_dir

        # Share the picker logo and palette definitions with the same relative paths used offline.
        if path.startswith("/assets/shared/"):
            name = path.removeprefix("/assets/shared/")
            directory = self.shared_dir
            if name == "swatcharr.svg":
                asset = (name, "image/svg+xml")
            elif (
                name.endswith(".css")
                and name.removesuffix(".css") in STYLESHEETS
                and name != "default.css"
            ):
                asset = (name, "text/css; charset=utf-8")

        if asset is None:
            self.json_response(404, error="Unknown path.")
            return

        filename, content_type = asset

        try:
            content = (directory / filename).read_bytes()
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
            self.json_response(
                403,
                error=(
                    "Open Swatcharr at its LAN address, or set SWATCHARR_ALLOWED_HOST "
                    "to the reverse proxy hostname and forward the original Host header."
                ),
            )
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

        # A connection can close early. Publish only after receiving the entire declared body.
        body = self.rfile.read(length)
        if len(body) != length:
            self.json_response(400, error="The theme selection was incomplete. Try again.")
            return

        try:
            payload: object = json.loads(body.decode("utf-8"))
        except ValueError:
            self.json_response(400, error="Invalid JSON.")
            return

        fields = cast(dict[str, object], payload) if isinstance(payload, dict) else {}
        theme = fields.get("theme")

        if (
            set(fields) - {"theme", "addons"}
            or not isinstance(theme, str)
            or theme not in STYLESHEETS
        ):
            self.json_response(400, error="Choose a listed theme.")
            return

        requested = fields.get("addons", [])
        allowed = {item["id"] for item in self.available_addons()}

        if not isinstance(requested, list):
            self.json_response(400, error="Choose listed add-ons.")
            return

        items = cast(list[object], requested)
        if any(not isinstance(item, str) or item not in allowed for item in items) or (
            items and theme == "default"
        ):
            self.json_response(400, error="Choose add-ons available for this theme and stack.")
            return

        # Catalog order makes the same choices produce the same stylesheet on either NAS.
        addons = tuple(key for key in ADDON_RULES if key in items)

        try:
            save_theme(self.selection, theme, addons)
        except OSError:
            self.json_response(
                500, error="Could not save the theme. Check state directory permissions."
            )
            return

        self.json_response(200, theme=theme, addons=addons)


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
    elif selection.read_bytes() in {
        f'@import url("../assets/{theme}.css");\n'.encode()
        for theme in ("nord", "dracula", "hotline")
    }:
        save_theme(selection, read_selection(selection).theme)

    PickerHandler.selection = selection

    with ThreadingHTTPServer((args.bind, args.port), PickerHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
