/*
  Copyright 2025-2026 Scott Gigawatt

  SPDX-License-Identifier: Apache-2.0

  catalog.js: Share the same theme names, swatches and add-ons with offline previews.
*/

globalThis.appearanceCatalog = {
  "themes": [
    {
      "id": "default",
      "name": "App default",
      "swatches": [
        "#20252d",
        "#667789",
        "#a3bed1"
      ],
      "screenshots": []
    },
    {
      "id": "aquamarine",
      "name": "Aquamarine",
      "swatches": [
        "#0b3161",
        "#47918a",
        "#12afa0"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "dark",
      "name": "Dark",
      "swatches": [
        "#141414",
        "#3a3a3a",
        "#dddddd"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "dracula",
      "name": "Dracula",
      "swatches": [
        "#282a36",
        "#44475a",
        "#50fa7b"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "hotline",
      "name": "Hotline",
      "swatches": [
        "#155fa5",
        "#ad5eaa",
        "#f765b8"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "hotpink",
      "name": "Hotpink",
      "swatches": [
        "#004249",
        "#204c80",
        "#fb3f62"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "maroon",
      "name": "Maroon",
      "swatches": [
        "#220a25",
        "#4c1533",
        "#d28c99"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "nord",
      "name": "Nord",
      "swatches": [
        "#2e3440",
        "#434c5e",
        "#79b8ca"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "organizr",
      "name": "Organizr",
      "swatches": [
        "#1f1f1f",
        "#333333",
        "#2cabe3"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "overseerr",
      "name": "Overseerr",
      "swatches": [
        "#111827",
        "#1f2937",
        "#a78bfa"
      ],
      "screenshots": [
        "sonarr"
      ]
    },
    {
      "id": "plex",
      "name": "Plex",
      "swatches": [
        "#25272b",
        "#424353",
        "#e5a00d"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    },
    {
      "id": "space-gray",
      "name": "Space Gray",
      "swatches": [
        "#253237",
        "#576c75",
        "#9cb4bf"
      ],
      "screenshots": [
        "sonarr",
        "radarr",
        "bazarr"
      ]
    }
  ],
  "addons": [
    {
      "id": "calendar",
      "name": "Calendar status colors",
      "description": "Color calendar entries by release or download status.",
      "apps": [
        "Radarr",
        "Lidarr",
        "Whisparr",
        "Whisparr Alt"
      ]
    },
    {
      "id": "wordmark",
      "name": "Header wordmarks",
      "description": "Show the application name in the desktop header.",
      "apps": [
        "Sonarr",
        "Sonarr Anime",
        "Prowlarr"
      ]
    }
  ],
  "apps": {
    "appearance": "Swatcharr",
    "homepage": "Homepage",
    "radarr": "Radarr",
    "sonarr": "Sonarr",
    "sonarr-anime": "Sonarr Anime",
    "lidarr": "Lidarr",
    "prowlarr": "Prowlarr",
    "bazarr": "Bazarr",
    "nzbget": "NZBGet",
    "jellyfin": "Jellyfin Web",
    "stash": "Stash",
    "whisparr": "Whisparr",
    "whisparr-alt": "Whisparr Alt"
  }
};
