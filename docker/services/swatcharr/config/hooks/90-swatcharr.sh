#!/bin/sh

#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# 90-swatcharr.sh: Attach the stack's local theme to the application UI.
#
# Usage: LinuxServer runs this hook from /custom-cont-init.d; Whisparr uses /etc/cont-init.d.
#

set -eu

#
# Only the opted-in app image is modified. Its persistent configuration stays separate.
#
for app in radarr sonarr lidarr prowlarr whisparr; do
    ui="/app/$app/bin/UI"

    #
    # Both supported Whisparr images use the hotio layout.
    #
    if [ "$app" = whisparr ]; then
        ui=/app/bin/UI
    fi

    if [ -f "$ui/index.html" ]; then
        break
    fi
done

#
# The generated mounts contain one revision. Its public path changes when bundled files change.
#
for bundle in "$ui"/Content/swatcharr/*; do
    if [ -r "$bundle/shared/load-theme.js" ]; then
        break
    fi
done

#
# The container can still serve its native interface if an update moves the web root.
#
if [ ! -f "$ui/index.html" ] || [ ! -r "$bundle/shared/load-theme.js" ]; then
    echo 'Swatcharr: web files unavailable. Starting with app styles.' >&2
    exit 0
fi

#
# Sonarr v5 ships a different UI. Keep the selected palette independent of its layout.
#
if [ "$ui" = /app/sonarr/bin/UI ]; then
    layout=sonarr-base.css

    if [ -d "$ui/assets" ]; then
        layout=sonarr-v5-base.css
    fi

    {
        cat <<'CSS'
/*
 * Copyright 2025-2026 Scott Gigawatt
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * sonarr-layout.css: Load the layout for the installed Sonarr web interface.
 */

CSS
        printf '@import url("./assets/%s");\n' "$layout"
    } > "$bundle/sonarr-layout.css"
fi

#
# Servarr replaces this placeholder with the configured URL base before serving the page.
# Single quotes keep the app's asset fingerprinting separate from the mutable selection.
#
loader="<script defer data-swatcharr-app='$app' src='__URL_BASE__/Content/swatcharr/${bundle##*/}/shared/load-theme.js'></script>"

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
