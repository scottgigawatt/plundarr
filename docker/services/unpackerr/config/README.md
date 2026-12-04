# Set up Unpackerr

Before startup, create the host directories set by `UNPACKERR_CONFIG_PATH` and `HOST_TORRENTS_DOWNLOADS_PATH`. Give the configured host user write access to both. Unpackerr extracts alongside the downloaded archives. In Plundarr the downloader, Sonarr, and Radarr must all see the same files at `/downloads/torrents`.

1. Open the host address on `UNPACKERR_WEBUI_PORT` (Plundarr default `5656`). Sign in as `admin` with the temporary password in the Unpackerr container log. Set a new password under **Settings → Web server**.
2. Under **Settings**, add each application that imports your torrents. For services in the same project use `http://sonarr:8989`, `http://sonarr-anime:8989`, or `http://radarr:7878` and the API key from that instance's **Settings → General**. For an external application use its reachable URL.
3. Test the connection and save it. Check the dashboard for successful queue polls. For an archived torrent, check the extraction history and confirm the importing application finds the extracted file.

Back up this config directory with restricted access because it holds application API keys. See the [Unpackerr web interface guide](https://unpackerr.zip/docs/install/web-ui/) for connection settings and extraction history.
