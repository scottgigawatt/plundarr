# Swatcharr

Choose a shared color palette for the web apps in one Plundarr deployment. The picker includes all eleven [official theme.park palettes](https://docs.theme-park.dev/theme-options/) and **App default**. Open a theme banner to browse its official app screenshots without leaving the picker. Close the gallery and select the swatch below the banner to preview the palette on this page. **Apply theme** saves the choice for everyone using that stack. Each generated project has its own picker and preference, so two NAS boxes can use different themes.

To try the gallery before deploying, open [`docker/swatcharr/app/index.html`](https://github.com/scottgigawatt/swatcharr/blob/main/docker/swatcharr/app/index.html) from a local Swatcharr checkout in Safari. **Apply to preview** changes only that page.

## Enable the picker

Swatcharr runs as a standalone Compose service. The header and browser tab show the preset name, such as **Boudoirr**. Maraudarr packages the integration files from its pinned Swatcharr release. The picker runs from `SWATCHARR_IMAGE` and `SWATCHARR_TAG`. To use [Docker Hub](https://hub.docker.com/r/scottgigawatt/swatcharr), set `SWATCHARR_IMAGE=docker.io/scottgigawatt/swatcharr` and keep the generated release tag so the picker matches its integration files. The configured container user and group need write access to the `state/` directory under `SWATCHARR_CONFIG_PATH`. Anyone who can reach the picker can change the shared preference. Keep it on a trusted network or place it behind an authenticated reverse proxy.

1. Select **Swatcharr** alongside your usual services in Maraudarr. For noninteractive generation, add `swatcharr` to your existing `--add` list. Include **Homepage** for a dashboard link.
2. Open the generated project's `.env`. Check `SWATCHARR_WEBUI_PORT` for the browser port. For the Homepage link, set `HOMEPAGE_LAN_HOST` to the name or IP address you use to reach this NAS. A name such as `media.local` works. For access to the picker through a reverse proxy, set `SWATCHARR_ALLOWED_HOST` to that proxy hostname and forward the original Host header.
3. Apply the generated project in Synology Container Manager, or run `docker compose up -d` in the project directory. Recreate participating containers when their mounts change.
4. Visit the NAS at the picker port. The default is `http://media.local:18784` for Boudoirr or `http://media.local:8784` for Plundarr. Replace `media.local` with your NAS hostname. If you use Homepage, its **Swatcharr** card opens the same address. Choose a swatch, review the apps and available add-ons, then select **Apply theme**. Reload each open app to see the change. Safari uses each app's own local stylesheets.

## Connect your apps

The picker lists the supported services selected for this deployment. Radarr, Sonarr, Sonarr Anime, Lidarr, Prowlarr, Bazarr, NZBGet, Whisparr, and Whisparr Alt load the local styles automatically when their containers start. The other three integrations use the apps’ own customization settings:

- **Homepage** connects automatically when its generated custom stylesheet has no local overrides. If you already use custom CSS, [add the Homepage import](../homepage/config/README.md#follow-the-stack-palette).
- **Jellyfin Web** needs a one-time [import in Branding → Custom CSS](../jellyfin/config/web/README.md#follow-the-stack-palette). Jellyfin's native apps have their own theme settings.
- **Stash** discovers the bundled [Swatcharr plugin](../stash/config/README.md#follow-the-stack-palette) when the container starts with its standard plugin directory.

Calendar colors and header wordmarks are optional. The picker shows each available add-on with the apps it affects. These [theme.park add-ons](https://docs.theme-park.dev/themes/addons/) use CSS scopes and need Safari 17.4 or a browser with equivalent support. The palette itself works independently of the add-ons.

## Return to the app defaults

Choose **App default**, select **Apply theme**, and reload the apps. Their own styles and existing custom CSS take effect. If you remove Swatcharr from the stack, remove any CSS imports you added manually.

By default, the choice lives in `config/swatcharr/state/selected.css`. Back up that directory with the project configuration. Maraudarr installs versioned, read-only assets separately so regeneration can update client integrations while preserving the saved preference. If you set `SWATCHARR_CONFIG_PATH` to an external directory, copy the generated bundle there after each regeneration and keep its writable `state/` directory. Keep the bundle writable only by trusted operators because participating containers run its startup scripts.

## Licenses

The [Swatcharr repository](https://github.com/scottgigawatt/swatcharr#licenses-and-attribution) maintains the picker, integration scripts, and upstream license notices. Maraudarr includes the Apache license and the theme.park stylesheet notice with the client bundle.
