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
# Resolve stable mounts before Swatcharr publishes the first palette.
#
if [ ! -f "$ui/index.html" ] || [ ! -r "$ui/Content/swatcharr/shared/load-theme.js" ]; then
    echo 'Swatcharr: web files unavailable. Starting with app styles.' >&2
    exit 0
fi

#
# Servarr replaces the URL placeholder before serving the page.
#
source="__URL_BASE__/Content/swatcharr/shared/load-theme.js"
selection=""
instance=""
if [ "$app" = sonarr ]; then
    #
    # Use the layout stylesheet appropriate for the installed Sonarr web interface.
    #
    if [ -d "$ui/assets" ]; then
        selection=" data-swatcharr-selection='selected-v5.css'"
    fi

    if [ "${SWATCHARR_INSTANCE:-$(hostname)}" = sonarr-anime ]; then
        instance=" data-swatcharr-instance='sonarr-anime'"
    fi
fi

loader="<script defer data-swatcharr-app='$app'$instance$selection src='$source'></script>"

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
