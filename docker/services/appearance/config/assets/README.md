# Appearance stylesheets

Plundarr bundles Radarr and Sonarr base styles, their shared dependencies, and the Nord, Dracula, and Hotline palettes from [theme.park revision `722485d`](https://github.com/themepark-dev/theme.park/tree/722485d78664c6592ced94493cdaf4330923a20e/css). These files retain the [upstream MIT license](shared/THEME-PARK-LICENSE.txt). The bundled copies use relative imports and normalized line endings and whitespace.

Each app receives its own asset directory and the shared directory. The palette entry points load the app's base stylesheet followed by the palette colors. Sonarr's startup hook chooses its base stylesheet according to the installed UI layout. The browser loads these resources from the app's own address.
