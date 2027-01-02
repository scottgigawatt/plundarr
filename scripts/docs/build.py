#
# Copyright 2026-2027 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# build.py: Run a strict Zensical build with an optional site directory.
#

"""Build the documentation with the site's checked-in Zensical configuration."""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import NamedTemporaryFile


def build(executable: str, site_dir: Path) -> int:
    """Build from the repository root and retain the selected output directory."""
    root = Path.cwd()
    config = root / "zensical.toml"
    command = [executable, "build", "--strict", "--clean", "-f"]
    source = config.read_text(encoding="utf-8")
    configured_site = Path(tomllib.loads(source)["project"]["site_dir"])
    if site_dir == configured_site:
        return subprocess.run([*command, config.name], check=False).returncode

    # Zensical resolves configuration paths beside the selected config file.
    old_setting = f"site_dir = {json.dumps(configured_site.as_posix())}"
    new_setting = f"site_dir = {json.dumps(site_dir.as_posix(), ensure_ascii=False)}"
    if source.count(old_setting) != 1:
        sys.exit("Expected one site_dir setting in zensical.toml.")

    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=root, prefix=".zensical-", suffix=".toml", delete=False
    ) as temporary:
        temporary_config = Path(temporary.name)
        temporary.write(source.replace(old_setting, new_setting, 1))

    try:
        return subprocess.run([*command, temporary_config.name], check=False).returncode
    finally:
        temporary_config.unlink()


if __name__ == "__main__":
    sys.exit(build(sys.argv[1], Path(sys.argv[2])))
