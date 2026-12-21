#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# check_gluetun_pin.py: Compare Plundarr's Gluetun defaults with Privateerr's tested image.
#

"""Check the proposed Gluetun image without evaluating environment files or reading private state."""

import argparse
import re
import subprocess
import urllib.request
from pathlib import Path

GLUETUN_ENV = Path("docker/services/gluetun/environment.env")
PRIVATEERR_URL = "https://raw.githubusercontent.com/scottgigawatt/privateerr/main/example.env"
MAX_BYTES = 128 * 1024
TAG = r"(?:latest|v[0-9]+\.[0-9]+\.[0-9]+)"
DIGEST = r"@sha256:[a-f0-9]{64}"


def default(source: str, name: str, operator: str, pattern: str) -> str:
    """Require one literal default, rejecting ambiguous or overridden assignments."""

    lines = re.findall(rf"^[ \t]*(?:export[ \t]+)?{name}[ \t]*=.*$", source, re.MULTILINE)

    if len(lines) == 1:
        match = re.fullmatch(rf'{name}="\$\{{{name}{operator}({pattern})\}}"', lines[0])

        if match:
            return match.group(1)

    raise ValueError(f"Expected one canonical {name} default. Check the public environment files.")


def plundarr_pin(source: str) -> str:
    """Combine the two defaults using the same order as the Gluetun chart."""

    tag = default(source, "GLUETUN_TAG", ":-", TAG)
    digest = default(source, "GLUETUN_IMAGE_PIN", "-", DIGEST)
    return tag + digest


def compare(pin: str, example: str) -> None:
    """Require the exact tag and digest tested by Privateerr."""

    expected = default(example, "GLUETUN_TAG", ":-", TAG + DIGEST)

    if pin != expected:
        raise ValueError(
            f"Plundarr selects {pin}. Verify the update in Privateerr first, then match its "
            f"{expected} in {GLUETUN_ENV}."
        )


def check_pull_request(pin: str, base_sha: str) -> None:
    """Fetch only the public Privateerr example when the PR changes a selector."""

    if not re.fullmatch(r"[a-f0-9]{40}", base_sha):
        raise ValueError("Pass the full pull request base commit SHA.")

    base = subprocess.check_output(["git", "show", f"{base_sha}:{GLUETUN_ENV}"], text=True)

    if pin == plundarr_pin(base):
        return

    with urllib.request.urlopen(PRIVATEERR_URL, timeout=20) as response:
        content: bytes = response.read(MAX_BYTES + 1)

    if len(content) > MAX_BYTES:
        raise ValueError("Privateerr example.env exceeds the public example size limit.")

    compare(pin, content.decode("utf-8"))


def main() -> None:
    """Use a local example for offline review or a Git base for PR validation."""

    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--privateerr-example", type=Path, help="Privateerr's public example.env")
    source.add_argument("--base-sha", help="Pull request base commit checked out locally")
    args = parser.parse_args()

    try:
        pin = plundarr_pin(GLUETUN_ENV.read_text(encoding="utf-8"))

        if args.base_sha is not None:
            check_pull_request(pin, args.base_sha)
        else:
            compare(pin, args.privateerr_example.read_text(encoding="utf-8"))

    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        parser.error(f"Could not verify the Gluetun image. {error}")

    print(f"Gluetun pin check passed for {pin}.")


if __name__ == "__main__":
    main()
