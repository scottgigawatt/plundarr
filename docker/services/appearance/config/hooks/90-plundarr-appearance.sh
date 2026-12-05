#!/bin/sh

#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# 90-plundarr-appearance.sh: Attach the stack's local theme to the application UI.
#
# Usage: LinuxServer runs this file from /custom-cont-init.d at container startup.
#

set -eu

# Only the opted-in app image is modified. Its persistent configuration stays separate.
for app in radarr sonarr lidarr prowlarr whisparr; do
    ui="/app/$app/bin/UI"

    # Both supported Whisparr images use the hotio layout.
    if [ "$app" = whisparr ]; then
        ui=/app/bin/UI
    fi

    if [ -f "$ui/index.html" ]; then
        break
    fi
done

# The generated mounts contain one revision. Its public path changes when bundled files change.
for appearance in "$ui"/Content/plundarr-appearance/*; do
    if [ -r "$appearance/shared/load-theme.js" ]; then
        break
    fi
done

# The container can still serve its native interface if an update moves the web root.
if [ ! -f "$ui/index.html" ] || [ ! -r "$appearance/shared/load-theme.js" ]; then
    echo 'Swatcharr: web files unavailable. Starting with app styles.' >&2
    exit 0
fi

# Sonarr v5 ships a different UI. Keep the selected palette independent of its layout.
if [ "$ui" = /app/sonarr/bin/UI ]; then
    layout=sonarr-base.css

    if [ -d "$ui/assets" ]; then
        layout=sonarr-v5-base.css
    fi

    printf '@import url("./assets/%s");\n' "$layout" > "$appearance/sonarr-layout.css"
fi

# Both apps insert the configured URL base into this placeholder before serving the HTML.
# Single quotes keep the app's asset fingerprinting separate from the mutable selection.
loader="<script defer data-plundarr-app='$app' src='__URL_BASE__/Content/plundarr-appearance/${appearance##*/}/shared/load-theme.js'></script>"

for page in "$ui/index.html" "$ui/login.html"; do
    if [ ! -f "$page" ] || grep -Fq "$loader" "$page"; then
        continue
    fi

    if ! grep -Fq '</body>' "$page"; then
        echo "Swatcharr: cannot find </body> in $page. Using its native styles." >&2
        continue
    fi

    sed -i "s|</body>|$loader</body>|" "$page"
done
