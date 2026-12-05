#!/bin/sh

#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# 91-plundarr-web-appearance.sh: Attach the picker to the Bazarr or NZBGet web interface.
#
# Usage: LinuxServer invokes this script from /custom-cont-init.d on startup.
#

set -eu

# Match each image's own static route and keep its configured URL prefix.
if [ -f /app/bazarr/bin/frontend/build/index.html ]; then
    app=bazarr
    page=/app/bazarr/bin/frontend/build/index.html
    assets=/app/bazarr/bin/frontend/build/assets/plundarr-appearance
    public='{{baseUrl}}assets/plundarr-appearance'
elif [ -f /app/nzbget/webui/index.html ]; then
    app=nzbget
    page=/app/nzbget/webui/index.html
    assets=/app/nzbget/webui/plundarr-appearance
    public=plundarr-appearance
else
    echo 'Swatcharr: web interface unavailable. Starting with native styles.' >&2
    exit 0
fi

# Keep serving the native interface if an image update changes its layout.
if [ ! -r "$assets/shared/load-theme.js" ] || ! grep -Fq '</body>' "$page"; then
    echo "Swatcharr: $app web files unavailable. Starting with native styles." >&2
    exit 0
fi

loader="<script defer data-plundarr-app='$app' src='$public/shared/load-theme.js'></script>"

# Repeated starts of the same container should install the script exactly once.
if ! grep -Fq "$loader" "$page"; then
    sed -i "s|</body>|$loader</body>|" "$page"
fi
