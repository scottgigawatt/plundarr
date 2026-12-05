#!/bin/sh

#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# 91-plundarr-web-appearance.sh: Attach the picker to the Bazarr web template.
#
# Usage: LinuxServer invokes this script from /custom-cont-init.d on startup.
#

set -eu

# Bazarr resolves its base URL in Jinja and serves the build's assets directory.
ui=/app/bazarr/bin/frontend/build
page="$ui/index.html"
loader="<script defer data-plundarr-app='bazarr' src='{{baseUrl}}assets/plundarr-appearance/shared/load-theme.js'></script>"

# Keep serving the native interface if an image update changes its layout.
if [ ! -r "$ui/assets/plundarr-appearance/shared/load-theme.js" ] || ! grep -Fq '</body>' "$page"; then
    echo 'Plundarr appearance: Bazarr web files unavailable. Starting with native styles.' >&2
    exit 0
fi

# Repeated starts of the same container should install the script exactly once.
if ! grep -Fq "$loader" "$page"; then
    sed -i "s|</body>|$loader</body>|" "$page"
fi
