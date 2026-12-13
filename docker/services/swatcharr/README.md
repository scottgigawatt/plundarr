# Swatcharr

Choose a shared color palette for the web apps in one Plundarr deployment. The **Themes** page includes Swatcharr originals, holiday palettes, [theme.park palettes](https://docs.theme-park.dev/theme-options/), and **App default**. Select a swatch to preview it, or open a theme.park banner to see app screenshots. Applying a theme saves the choice for everyone using that deployment.

To try the gallery before deploying, open [`docker/swatcharr/app/index.html`](https://github.com/scottgigawatt/swatcharr/blob/main/docker/swatcharr/app/index.html) from a local Swatcharr checkout in Safari. **Apply to preview** changes only that page.

## Enable the picker

Swatcharr runs as a standalone Compose service. The header shows Swatcharr and the stack name, such as **Boudoirr**. The picker follows the stable `latest` tag by default. Set `SWATCHARR_TAG` to an exact release if you want to pin it. To use [Docker Hub](https://hub.docker.com/r/scottgigawatt/swatcharr), set `SWATCHARR_IMAGE=docker.io/scottgigawatt/swatcharr`. Anyone who can reach the picker can change the shared preference. Keep it on a trusted network or place it behind an authenticated reverse proxy.

1. Select **Swatcharr** alongside your usual services in Maraudarr. For noninteractive generation, add `swatcharr` to your existing `--add` list. Include **Homepage** for a dashboard link.
2. Open the generated project's `.env`. Check `SWATCHARR_WEBUI_PORT` for the browser port. For the Homepage link, set `HOMEPAGE_LAN_HOST` to the name or IP address you use to reach this NAS. A name such as `media.local` works. For access to the picker through a reverse proxy, set `SWATCHARR_ALLOWED_HOST` to that proxy hostname and forward the original Host header.
3. Apply the generated project in Synology Container Manager, or run `docker compose up -d` in the project directory.
4. Visit the NAS at the picker port. The default is `http://media.local:18784` for Boudoirr or `http://media.local:8784` for Plundarr. Replace `media.local` with your NAS hostname. If you use Homepage, its **Swatcharr** card opens the same address. Choose a swatch on **Themes** and select **Apply theme**. To change add-ons, open **Add-ons**, select the options you want, and select **Apply changes**. Reload each open app to see the change. Safari uses each app's own local stylesheets.

## Connect your apps

The picker lists the supported services selected for this deployment. Radarr, Sonarr, Sonarr Anime, Lidarr, Prowlarr, Bazarr, NZBGet, Whisparr, and Whisparr Alt load the local styles automatically when their containers start. The remaining integrations use each app’s customization settings or plugin support.

- **Homepage** connects automatically when its generated custom stylesheet has no local overrides. If you already use custom CSS, [add the Homepage import](../homepage/config/README.md#follow-the-stack-palette).
- **Jellyfin Web** needs a one-time [import in Branding → Custom CSS](../jellyfin/config/web/README.md#follow-the-stack-palette). Jellyfin's native apps have their own theme settings.
- **Stash** discovers the bundled [Swatcharr plugin](../stash/config/README.md#follow-the-stack-palette) when the container starts with its standard plugin directory.
- **qBittorrent** uses a [prepared alternate Web UI](#connect-qbittorrent).

The **Add-ons** page shows previews and compatible apps for each option available in your stack. Options include calendar colors, header wordmarks, 4K logo badges, darker panels, and a dedicated Sonarr Anime logo. The [theme.park add-ons](https://docs.theme-park.dev/themes/addons/) use CSS scopes and need Safari 17.4 or a browser with equivalent support. The palette itself works independently of the add-ons.

## Connect qBittorrent

The generated qBittorrent mounts are available in the unreleased Maraudarr source. Select **Swatcharr** and **qBittorrent** in Maraudarr and use the default Swatcharr image and stable tag. Maraudarr includes Swatcharr's Web UI preparation script and sets up read-only mounts for the prepared UI and published theme files.

Start the generated project and sign in to qBittorrent's built-in Web UI. You need Python 3.11 or later and the [qBittorrent source release](https://github.com/qbittorrent/qBittorrent/releases) that matches the version shown in qBittorrent's **Help** → **About**.

1. Back up qBittorrent's configuration and record its current custom HTTP headers. With the built-in Web UI open, use your browser's Network panel to record the main page's `Content-Security-Policy`, `Cross-Origin-Opener-Policy`, and `Referrer-Policy` response headers.
2. On a machine that can write to the generated project, extract the qBittorrent source and prepare the alternate UI. Run these commands from the generated project directory. Replace the example version and source path with yours, and use a new output directory for each preparation. If you moved the Swatcharr directory, replace `./config/swatcharr` with your `SWATCHARR_CONFIG_PATH`. For a localized Web UI, add `--lrelease /path/to/lrelease` to the Python command.

    ```sh
    swatcharr_dir=./config/swatcharr
    python3 "$swatcharr_dir/runtime/integrations/qbittorrent/prepare.py" \
        --version 5.3.1 ./qBittorrent-release-5.3.1 ./qbittorrent-webui-5.3.1 &&
        cp -R ./qbittorrent-webui-5.3.1/. "$swatcharr_dir/qbittorrent-webui/"
    ```

3. In qBittorrent, open **Tools** → **Options** → **Web UI**. Under **Add custom HTTP headers**, enter each recorded response header on its own line. Keep your existing headers and Web UI protections enabled. Enable **Use alternative Web UI**, enter `/swatcharr-qbittorrent`, and save.
4. Apply a palette in Swatcharr and reload qBittorrent. The signed-in Web UI should show the same palette as the other connected apps.

When changing qBittorrent versions, switch to its built-in Web UI, repeat the preparation for the new version, and replace the contents of the fixed `qbittorrent-webui/` directory before enabling the alternate UI again. Keep the directory itself in place so the bind mount stays valid. To return to the built-in interface, disable **Use alternative Web UI** and restore your original custom headers. See [Swatcharr's recovery steps](https://github.com/scottgigawatt/swatcharr/blob/v0.5.0/docs/integrations.md#maintain-the-alternate-web-ui) if you cannot open the Web UI.

## Return to the app defaults

Choose **App default**, select **Apply theme**, and reload the apps. Their own styles and existing custom CSS take effect. If you remove Swatcharr from the stack, remove any CSS imports you added manually.

The choice lives in `config/swatcharr/state/selected.css`. Back up the `state/` directory with the project configuration.

## Update theme files

Maraudarr gives participating apps fixed mounts under `SWATCHARR_CONFIG_PATH`. Swatcharr writes versioned browser assets to `published/` when it starts. Each client reads the assets and its own `published/selection/<app>/selected.css` through read-only mounts. Give the configured Swatcharr user and group write access to `state/` and `published/`, and restrict writes to the generated startup hooks to trusted operators.

Run the following from the generated deployment directory, then reload the affected web apps when the picker is ready.

```sh
docker compose --env-file .env up -d --no-deps --pull always swatcharr
```

## Licenses

The [Swatcharr repository](https://github.com/scottgigawatt/swatcharr#licenses-and-attribution) maintains the picker, integration scripts, and upstream license notices. The client assets include the Apache license and the theme.park stylesheet notice.
