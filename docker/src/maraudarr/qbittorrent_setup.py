#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# qbittorrent_setup.py: Prepare and enable Swatcharr's alternate qBittorrent Web UI.
#

"""Run on the deployment host after starting the generated Compose project."""

import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from http.client import HTTPConnection, HTTPException, HTTPMessage, HTTPSConnection
from http.cookies import SimpleCookie
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

WEBUI_PATH = "/swatcharr-qbittorrent"
HEADER_NAMES = ("Content-Security-Policy", "Cross-Origin-Opener-Policy", "Referrer-Policy")
CUSTOM_HEADERS = "web_ui_custom_http_headers"
CUSTOM_ENABLED = "web_ui_use_custom_http_headers_enabled"
ALTERNATE_ENABLED = "alternative_webui_enabled"
ALTERNATE_PATH = "alternative_webui_path"
PREFERENCE_TYPES = {
    CUSTOM_HEADERS: str,
    CUSTOM_ENABLED: bool,
    ALTERNATE_ENABLED: bool,
    ALTERNATE_PATH: str,
}


class SetupError(RuntimeError):
    """Report a setup failure without exposing response bodies or credentials."""


def _preferences(value: object) -> dict[str, str | bool]:
    if not isinstance(value, dict):
        raise SetupError("qBittorrent returned an invalid preferences response.")
    data = cast("dict[str, object]", value)
    result: dict[str, str | bool] = {}
    for key, expected in PREFERENCE_TYPES.items():
        setting = data.get(key)
        if type(setting) is not expected:
            raise SetupError(f"qBittorrent did not provide the expected {key} setting.")
        result[key] = setting
    return result


class WebUI:
    """Use the supplied qBittorrent origin without following redirects."""

    def __init__(self, origin: str) -> None:
        url = urlsplit(origin)
        if (
            not url.hostname
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
            or url.username is not None
            or url.password is not None
        ):
            raise SetupError("Use a direct qBittorrent origin with no path or credentials.")
        if url.scheme != "https" and (
            url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1"}
        ):
            raise SetupError("Use loopback HTTP or a direct HTTPS qBittorrent origin.")
        self.origin = f"{url.scheme}://{url.netloc}"
        connection = HTTPSConnection if url.scheme == "https" else HTTPConnection
        self.connection = connection(url.hostname, url.port, timeout=15)
        self.cookie = ""

    def request(self, path: str, fields: dict[str, str] | None = None) -> tuple[bytes, HTTPMessage]:
        """Make a request to this origin and check the HTTP status."""
        headers = {"Origin": self.origin, "Referer": f"{self.origin}/"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if fields is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"

        try:
            self.connection.request(
                "POST" if fields is not None else "GET",
                path,
                urlencode(fields) if fields is not None else None,
                headers,
            )
            response = self.connection.getresponse()
            if response.status not in {200, 204}:
                raise SetupError(f"qBittorrent {path} returned HTTP {response.status}.")
            return response.read(), response.headers
        finally:
            self.connection.close()

    def login(self, username: str, password: str) -> None:
        """Authenticate against the same origin used to read and apply preferences."""
        body, headers = self.request(
            "/api/v2/auth/login", {"username": username, "password": password}
        )
        if body.strip() not in {b"", b"Ok."}:
            raise SetupError("qBittorrent login failed. Check the Web UI credentials.")
        cookies = SimpleCookie()
        for value in headers.get_all("Set-Cookie", []):
            cookies.load(value)
        self.cookie = "; ".join(cookie.OutputString(attrs=[]) for cookie in cookies.values())

    def preferences(self) -> dict[str, str | bool]:
        """Read only the four preferences used for the alternate UI."""
        body, _ = self.request("/api/v2/app/preferences")
        return _preferences(json.loads(body))

    def apply(self, values: dict[str, str | bool]) -> None:
        """Verify the settings because the API can return success for an ignored update."""
        self.request("/api/v2/app/setPreferences", {"json": json.dumps(values)})
        actual = self.preferences()
        mismatch = [key for key, value in values.items() if actual[key] != value]
        if mismatch:
            raise SetupError(f"qBittorrent did not retain these settings: {', '.join(mismatch)}.")


def _security_headers(headers: HTTPMessage) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in HEADER_NAMES:
        matches = [
            (key, value) for key, value in headers.raw_items() if key.casefold() == name.casefold()
        ]
        if len(matches) != 1:
            raise SetupError(
                f"Expected exactly one {name} header from the direct qBittorrent origin."
            )
        key, value = matches[0]
        if not value.strip() or len(value.splitlines()) != 1:
            raise SetupError(f"Invalid {name} header from the direct qBittorrent origin.")

        # qBittorrent replaces its generated header only when the spelling matches exactly.
        #
        result[key] = value.strip()
    return result


def _new_preferences(
    original: dict[str, str | bool], headers: dict[str, str]
) -> dict[str, str | bool]:
    custom = str(original[CUSTOM_HEADERS])
    if custom.strip() and not original[CUSTOM_ENABLED]:
        raise SetupError(
            "Review the saved disabled custom headers before enabling the alternate UI."
        )
    lines = custom.splitlines()
    for name, value in headers.items():
        existing = [
            content.strip()
            for line in lines
            for key, separator, content in (line.partition(":"),)
            if separator and key.strip().casefold() == name.casefold()
        ]
        if existing and existing != [value]:
            raise SetupError(f"Existing custom {name} headers require manual review.")
        if not existing:
            lines.append(f"{name}: {value}")
    return {
        CUSTOM_HEADERS: "\n".join(lines),
        CUSTOM_ENABLED: True,
        ALTERNATE_ENABLED: True,
        ALTERNATE_PATH: WEBUI_PATH,
    }


def _prepare(runtime: Path, version: str, lrelease: str | None) -> None:
    target = runtime.parent / "qbittorrent-webui"
    marker = target / ".swatcharr-qbittorrent-version"
    index = target / "private/index.html"
    if target.is_symlink() or marker.is_symlink() or index.is_symlink():
        raise SetupError("The generated Web UI directory and files must be regular paths.")
    if marker.is_file() and marker.read_text().strip() == version and index.is_file():
        return

    # The generator creates empty nested bind targets before qBittorrent starts.
    #
    mount_dirs = {
        "private",
        "private/swatcharr",
        "private/swatcharr/published",
        "private/swatcharr/state",
    }
    if (
        target.is_symlink()
        or not target.is_dir()
        or any(
            path.is_symlink()
            or not path.is_dir()
            or path.relative_to(target).as_posix() not in mount_dirs
            for path in target.rglob("*")
        )
    ):
        raise SetupError(
            "Expected the generated Web UI directory or a prepared UI for this version."
        )

    tag = f"release-{version}"
    with TemporaryDirectory(dir=target.parent) as directory:
        temporary = Path(directory)
        archive = temporary / "source.tar.gz"
        with (
            urlopen(
                f"https://codeload.github.com/qbittorrent/qBittorrent/tar.gz/refs/tags/{tag}",
                timeout=30,
            ) as response,
            archive.open("wb") as output,
        ):
            shutil.copyfileobj(response, output)
        with tarfile.open(archive) as release:
            release.extractall(temporary, filter="data")

        prepared = temporary / "webui"
        command = [
            sys.executable,
            str(runtime / "integrations/qbittorrent/prepare.py"),
            "--version",
            version,
            str(temporary / f"qBittorrent-{tag}"),
            str(prepared),
        ]
        if lrelease:
            command.extend(("--lrelease", lrelease))
        subprocess.run(command, check=True)
        shutil.copytree(prepared, target, dirs_exist_ok=True)
        marker.write_text(f"{version}\n")


def _enable(ui: WebUI, runtime: Path, backup: Path, lrelease: str | None) -> None:
    original = ui.preferences()
    if original[ALTERNATE_ENABLED]:
        raise SetupError("Switch to the built-in qBittorrent Web UI before running setup.")
    body, _ = ui.request("/api/v2/app/version")
    version = body.decode("ascii").strip().removeprefix("v")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise SetupError("The alternate UI needs a stable qBittorrent release.")

    _, response = ui.request("/")
    security = _security_headers(response)
    updated = _new_preferences(original, security)
    _prepare(runtime, version, lrelease)

    # Refuse to replace settings changed while the UI was being prepared.
    #
    current_version, _ = ui.request("/api/v2/app/version")
    if current_version.strip() != body.strip() or ui.preferences() != original:
        raise SetupError("The qBittorrent version or Web UI preferences changed during setup.")
    with open(backup, "x", opener=_private_file) as saved:
        json.dump({"origin": ui.origin, "preferences": original}, saved)

    try:
        ui.apply(updated)
        page, response = ui.request("/")
        if b'data-swatcharr-app="qbittorrent"' not in page:
            raise SetupError("The alternate page did not serve the Swatcharr loader.")
        if _security_headers(response) != security:
            raise SetupError("The alternate page did not retain the built-in security headers.")
    except (HTTPException, OSError, ValueError, SetupError) as activation_error:
        try:
            ui.apply(original)
        except (HTTPException, OSError, ValueError, SetupError) as error:
            raise SetupError(
                f"Automatic rollback failed. Restore the saved settings in {backup}."
            ) from error
        backup.unlink()
        reason = (
            str(activation_error)
            if isinstance(activation_error, SetupError)
            else "Could not connect to or read the alternate Web UI."
        )
        raise SetupError(f"{reason} Original settings restored.") from None


def _private_file(path: str, flags: int) -> int:
    return os.open(path, flags, 0o600)


def run() -> int:
    """Apply or restore the alternate Web UI using a one-time interactive login."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Direct qBittorrent URL using loopback HTTP or HTTPS.")
    parser.add_argument("--user", default="admin", help="qBittorrent Web UI user.")
    parser.add_argument("--lrelease", help="Qt lrelease executable for translated pages.")
    parser.add_argument("--restore", action="store_true", help="Restore the saved Web UI settings.")
    args = parser.parse_args()
    runtime = Path(__file__).resolve().parent
    backup = runtime.parent / "qbittorrent-webui-settings.json"

    try:
        ui = WebUI(str(args.origin))
        if backup.is_symlink() or backup.exists() != bool(args.restore):
            raise SetupError(
                "Use --restore first if settings are already saved. Restore requires a settings backup."
            )
        ui.login(str(args.user), getpass.getpass("qBittorrent Web UI password: "))
        if args.restore:
            record: object = json.loads(backup.read_text())
            if not isinstance(record, dict):
                raise SetupError("The Web UI settings backup is invalid.")
            saved = cast("dict[str, object]", record)
            if saved.get("origin") != ui.origin:
                raise SetupError("Use the same qBittorrent origin that created the backup.")
            ui.apply(_preferences(saved.get("preferences")))
            backup.unlink()
            print("Restored the original qBittorrent Web UI settings.")
        else:
            _enable(ui, runtime, backup, cast("str | None", args.lrelease))
            print("Swatcharr is enabled. Reload qBittorrent to see the alternate Web UI.")
    except (
        HTTPException,
        OSError,
        ValueError,
        SetupError,
        subprocess.SubprocessError,
        tarfile.TarError,
    ) as error:
        print(f"qBittorrent setup: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
