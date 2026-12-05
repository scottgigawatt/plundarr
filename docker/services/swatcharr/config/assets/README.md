<!--
  Copyright 2025-2026 Scott Gigawatt

  SPDX-License-Identifier: Apache-2.0

  README.md: Identify the source and local integration of the Swatcharr stylesheets.
  -->

# Swatcharr stylesheets

The picker serves the eleven official palettes from [theme.park revision `722485d`](https://github.com/themepark-dev/theme.park/tree/722485d78664c6592ced94493cdaf4330923a20e). The bundled app styles, shared CSS, calendar rules, wordmarks and images from that revision retain the [upstream MIT license](shared/THEME-PARK-LICENSE.txt).

Each participating app serves the selected stylesheet from its own address. The stylesheet loads the app's base rules, the shared palette and any selected add-ons, in that order. Local imports and asset URLs keep these files on the same origin. App-specific scopes limit each add-on to the clients it supports. The Homepage and Stash styles use shared palette values for their navigation, controls, and cards. The Jellyfin Web adapter also sets its Material UI palette variables.
