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

To generate the qBittorrent mounts, use the [Maraudarr generator command](https://scottgigawatt.github.io/plundarr/setup/#generate-a-deployment) with `maraudarr:edge` in place of `maraudarr:latest`. Select **Swatcharr** and **qBittorrent** and use the default Swatcharr image and stable tag. Maraudarr includes Swatcharr's Web UI preparation script and sets up read-only mounts for the prepared UI and published theme files.

For a stable Maraudarr deployment, use [Swatcharr’s standalone qBittorrent integration](https://scottgigawatt.github.io/swatcharr/integrations/#connect-qbittorrent) to connect qBittorrent manually.

Start the generated project with qBittorrent's built-in Web UI. On the deployment host, run the setup command with Python 3.12 or later and internet access. Use the direct qBittorrent URL and substitute your Web UI port if you changed it. The command prompts for your qBittorrent password. Use `--user` if your username differs from `admin`.

```sh
python3 ./config/swatcharr/runtime/qbittorrent_setup.py http://127.0.0.1:8080
```

The setup command detects the running version, downloads its source from qBittorrent, and prepares the alternate UI in the generated mount. It keeps the built-in page's security response headers, adds them to the existing custom headers, and checks the alternate page and headers after enabling it. Authentication, host validation, CSRF protection, and clickjacking preferences keep their configured values. If setup detects conflicting headers or another alternate UI, it stops for review.

If you moved the Swatcharr directory, use the script under your `SWATCHARR_CONFIG_PATH`. Use loopback HTTP on the Docker host or a direct HTTPS origin. For a localized Web UI, supply the Qt translation compiler with `--lrelease /path/to/lrelease`. Apply a palette in Swatcharr and reload qBittorrent after the command succeeds.

Run the same command with `--restore` to restore the original Web UI preferences. If qBittorrent's Web UI is unavailable, use [Swatcharr's configuration recovery steps](https://github.com/scottgigawatt/swatcharr/blob/v0.5.0/docs/integrations.md#maintain-the-alternate-web-ui). Before changing qBittorrent versions, restore the built-in interface and move the prepared UI files out of the fixed directory while keeping the directory and its generated bind mount folders in place.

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
