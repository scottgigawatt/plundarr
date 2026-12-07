# Swatcharr

Choose a shared color palette for the web apps in one Plundarr deployment. The **Themes** page includes Swatcharr originals, holiday palettes, [theme.park palettes](https://docs.theme-park.dev/theme-options/), and **App default**. Select a swatch to preview it, or open a theme.park banner to see app screenshots. Applying a theme saves the choice for everyone using that deployment.

To try the gallery before deploying, open [`docker/swatcharr/app/index.html`](https://github.com/scottgigawatt/swatcharr/blob/main/docker/swatcharr/app/index.html) from a local Swatcharr checkout in Safari. **Apply to preview** changes only that page.

## Enable the picker

Swatcharr runs as a standalone Compose service. The header shows Swatcharr and the stack name, such as **Boudoirr**. The picker follows the stable `latest` tag by default. Set `SWATCHARR_TAG` to an exact release if you want to pin it. To use [Docker Hub](https://hub.docker.com/r/scottgigawatt/swatcharr), set `SWATCHARR_IMAGE=docker.io/scottgigawatt/swatcharr`. The configured container user and group need write access to the `state/` directory under `SWATCHARR_CONFIG_PATH`. Anyone who can reach the picker can change the shared preference. Keep it on a trusted network or place it behind an authenticated reverse proxy.

Maraudarr packages the stable integration files available when its image is built. When a palette needs newer client files, use a newer Maraudarr image or rebuild it from source and regenerate the stack to refresh the client bundle.

1. Select **Swatcharr** alongside your usual services in Maraudarr. For noninteractive generation, add `swatcharr` to your existing `--add` list. Include **Homepage** for a dashboard link.
2. Open the generated project's `.env`. Check `SWATCHARR_WEBUI_PORT` for the browser port. For the Homepage link, set `HOMEPAGE_LAN_HOST` to the name or IP address you use to reach this NAS. A name such as `media.local` works. For access to the picker through a reverse proxy, set `SWATCHARR_ALLOWED_HOST` to that proxy hostname and forward the original Host header.
3. Apply the generated project in Synology Container Manager, or run `docker compose up -d` in the project directory. Recreate participating containers when their mounts change.
4. Visit the NAS at the picker port. The default is `http://media.local:18784` for Boudoirr or `http://media.local:8784` for Plundarr. Replace `media.local` with your NAS hostname. If you use Homepage, its **Swatcharr** card opens the same address. Choose a swatch on **Themes** and select **Apply theme**. To change add-ons, open **Add-ons**, select the options you want, and select **Apply changes**. Reload each open app to see the change. Safari uses each app's own local stylesheets.

## Connect your apps

The picker lists the supported services selected for this deployment. Radarr, Sonarr, Sonarr Anime, Lidarr, Prowlarr, Bazarr, NZBGet, Whisparr, and Whisparr Alt load the local styles automatically when their containers start. The other three integrations use the apps’ own customization settings:

- **Homepage** connects automatically when its generated custom stylesheet has no local overrides. If you already use custom CSS, [add the Homepage import](../homepage/config/README.md#follow-the-stack-palette).
- **Jellyfin Web** needs a one-time [import in Branding → Custom CSS](../jellyfin/config/web/README.md#follow-the-stack-palette). Jellyfin's native apps have their own theme settings.
- **Stash** discovers the bundled [Swatcharr plugin](../stash/config/README.md#follow-the-stack-palette) when the container starts with its standard plugin directory.

The **Add-ons** page shows previews and compatible apps for each option available in your stack. Options include calendar colors, header wordmarks, 4K logo badges, darker panels, and a dedicated Sonarr Anime logo. The [theme.park add-ons](https://docs.theme-park.dev/themes/addons/) use CSS scopes and need Safari 17.4 or a browser with equivalent support. The palette itself works independently of the add-ons.

## Return to the app defaults

Choose **App default**, select **Apply theme**, and reload the apps. Their own styles and existing custom CSS take effect. If you remove Swatcharr from the stack, remove any CSS imports you added manually.

By default, the choice lives in `config/swatcharr/state/selected.css`. Back up that directory with the project configuration. Maraudarr installs versioned, read-only assets separately so regeneration can update client integrations while preserving the saved preference. If you set `SWATCHARR_CONFIG_PATH` to an external directory, copy the generated bundle there after each regeneration and keep its writable `state/` directory. Keep the bundle writable only by trusted operators because participating containers run its startup scripts.

## Licenses

The [Swatcharr repository](https://github.com/scottgigawatt/swatcharr#licenses-and-attribution) maintains the picker, integration scripts, and upstream license notices. Maraudarr includes the Apache license and the theme.park stylesheet notice with the client bundle.
