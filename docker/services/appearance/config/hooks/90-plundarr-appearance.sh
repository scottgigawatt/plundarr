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
if [ -f /app/radarr/bin/UI/index.html ]; then
    ui=/app/radarr/bin/UI
elif [ -f /app/sonarr/bin/UI/index.html ]; then
    ui=/app/sonarr/bin/UI
else
    echo 'Plundarr appearance: UI index not found. Check the Radarr or Sonarr image layout.' >&2
    exit 1
fi

appearance="$ui/Content/plundarr-appearance"

if [ ! -r "$appearance/shared/load-theme.js" ]; then
    echo 'Plundarr appearance: loader missing. Check the shared asset mount.' >&2
    exit 1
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
loader="<script defer src='__URL_BASE__/Content/plundarr-appearance/shared/load-theme.js'></script>"

for page in "$ui/index.html" "$ui/login.html"; do
    if [ ! -f "$page" ] || grep -Fq "$loader" "$page"; then
        continue
    fi

    if ! grep -Fq '</body>' "$page"; then
        echo "Plundarr appearance: cannot find </body> in $page. Check the app image layout." >&2
        exit 1
    fi

    sed -i "s|</body>|$loader</body>|" "$page"
done
