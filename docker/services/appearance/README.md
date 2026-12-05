# Appearance

Appearance lets people on your local network choose one color palette for the Radarr and Sonarr web interfaces. It starts with **App default**. The generated project includes the app styles, palettes and their shared assets. Safari loads them from the same server and port as the app.

## Try the picker

Open [the preview](config/app/index.html) from a local checkout in your browser. Select a palette to preview it with sample movie and TV screens. File previews keep changes in the preview. The running picker saves changes for the stack.

## Enable Appearance in a stack

Use this branch’s Maraudarr image for the test version. Start with a deployment directory you own and retain any existing service selections. Restrict access to the picker to people who can change the shared preference. Anyone with direct access on your LAN can select a palette. An authenticated reverse proxy can restrict access further.

1. In Maraudarr, select **Appearance** and at least one of **Radarr** and **Sonarr**. Include **Homepage** if you want the dashboard link. For noninteractive generation, add `appearance` to your existing `--add` list.
2. Review the generated `.env`. The configured user and group must be able to write to `config/appearance/state/`. Use `APPEARANCE_WEBUI_PORT` to change the browser port. If you use a private domain behind a proxy, set `APPEARANCE_ALLOWED_HOST` to its hostname and forward the original Host header. Local IP addresses and `.local` names work directly.
3. Apply the generated Compose project in Container Manager, or run `docker compose up -d` in the generated project directory. The participating apps need a container recreation the first time so their new mounts take effect.
4. Open **Appearance** on Homepage or visit your server at `APPEARANCE_WEBUI_PORT` (normally `8784` in the Plundarr preset). Select a palette, apply it, and reload Radarr or Sonarr. To restore the original colors, apply **App default** and reload.

The picker saves the preference in `config/appearance/state/selected.css`. Both apps read it on page load, including after restarts and regeneration. Keep the bundled files under `config/appearance/` writable only by trusted operators. The startup script runs inside the participating app containers. If you previously enabled a browser style for these apps, switch it off before comparing colors.
