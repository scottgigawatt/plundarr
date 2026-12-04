# Set up Velvarr requests

Boudoirr includes [Velvarr](https://github.com/Skare69/velvarr) for adult-media discovery and requests. Its public image runs on AMD64 and ARM64. You need a reachable Jellyfin server for sign-in and a Whisparr connection to fulfill requests.

## Choose a request app

In `make configure`, select **Boudoirr** and check the apps you want. Velvarr starts checked. Select [Cruisarr](cruisarr.md) if your deployment host can pull its private image. For non-interactive generation, use the command for your selection.

| Request apps | Generate Boudoirr |
| --- | --- |
| Velvarr | `make generate PRESET=boudoirr` |
| Cruisarr | `make generate PRESET=boudoirr ADD_SERVICES=cruisarr REMOVE_SERVICES=velvarr` |
| Both | `make generate PRESET=boudoirr ADD_SERVICES=cruisarr` |

Repeat the complete service selection when regenerating. Velvarr and Cruisarr keep separate databases, setup secrets, and encryption keys. Each listens on port 6699 inside its own container. By default Boudoirr publishes Velvarr on **16700** and Cruisarr on **16699**.

## Connect Jellyfin and Whisparr

1. In `dist/boudoirr/.env`, check that the account identified by `DEFAULT_PUID` and `DEFAULT_PGID` can write `VELVARR_CONFIG_PATH` (default `./config/velvarr`). If using a reverse proxy, set `VELVARR_ORIGIN` to the exact browser origin. Keep the setup and encryption keys private.
2. Start the generated project. Check that Velvarr reports healthy with `docker compose --project-directory dist/boudoirr ps velvarr`. Open your host on port 16700, or the port in `VELVARR_WEBUI_PORT`.
3. In Whisparr v5, finish authentication setup. In **Choose Metadata Sources**, set **Scene metadata source** to **StashDB**, set **Movie metadata source** to **ThePornDB**, and select **Save**. You can review the locked choices under **Settings → General → Whisparr**. Velvarr uses those provider IDs when fulfilling requests.
4. Read `VELVARR_SETUP_SECRET` locally and complete owner setup. For services in the same project, connect Jellyfin at `http://jellyfin:8096` and Whisparr at `http://whisparr:6969`. Use a browser-accessible address for playback.
5. Save your TPDB and StashDB credentials in Velvarr. Test the saved connections, sign in with an admitted Jellyfin account, and confirm that an approved request reaches the intended Whisparr library.

## Back up request data

Stop Velvarr before copying its complete data directory, including SQLite journal files. Save the matching `VELVARR_SECRET_KEY` separately. The default `make backup PRESET=boudoirr` archives the project config tree and excludes `.env`. Back up an external `VELVARR_CONFIG_PATH` separately. Start Velvarr after the copy. To restore, stop it, point the mount at a fresh directory containing the backup, supply the matching key and permissions, then recreate the service and check sign-in and saved connections.
