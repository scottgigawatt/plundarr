# Homepage configuration 🗺️

Homepage reads its dashboard settings and generated service cards from this directory.

## Configure password login

Homepage native password login is enabled by default. Maraudarr creates `HOMEPAGE_AUTH_PASSWORD` and `HOMEPAGE_AUTH_SECRET` in the deployment's `.env` when absent, and preserves their values during regeneration. Read the password locally; the login form does not need a username. `example.env` intentionally leaves both secrets empty and is not a ready-to-use login configuration.

For direct LAN access on a fresh deployment, set `HOMEPAGE_LAN_HOST` to your NAS hostname or IP. For a custom address, set `HOMEPAGE_EXTERNAL_URL` to the exact browser URL, including its scheme and any nonstandard port. Set `HOMEPAGE_ALLOWED_HOSTS` to the matching hostname and port without the scheme. For example, use `https://homepage.example.com` and `homepage.example.com` behind an HTTPS reverse proxy. Keep `HOMEPAGE_AUTH_ENABLED=true`.

For Synology, configure the reverse proxy and certificate separately, forwarding the HTTPS hostname to the HTTP port in `HOMEPAGE_WEBUI_PORT`. Preserve the original host and forwarded HTTPS scheme. Use the HTTPS external URL so Homepage marks its login cookies secure. Restrict direct backend access through your network/firewall configuration.

After editing `.env`, recreate the Homepage container so it receives the new settings. Existing password, secret, and URL settings survive regeneration. To change the password and invalidate existing login sessions, replace both `HOMEPAGE_AUTH_PASSWORD` and `HOMEPAGE_AUTH_SECRET`, then recreate the container. Use a strong, unique password and a random session secret of at least 32 characters; keep `.env` private.

The native login uses one shared password. Homepage does not rate-limit password attempts itself; protect public access with proxy-level rate limiting and authentication, or use a VPN. See [Homepage security and authentication](https://gethomepage.dev/installation/#security-authentication) for upstream requirements. The container healthcheck uses the public `/api/healthcheck` endpoint so checking readiness does not require a login.

## Understand generated files

Maraudarr assembles Homepage service cards from `services.base.yaml`, selected service fragments in `fragments/`, and `services.footer.yaml` when `make generate` runs. Homepage reads the generated `services.yaml` at runtime.

Use the `.env` URL and widget settings below for normal customization. Generation refreshes `services.yaml`, so keep a copy of manual layout edits before regenerating. Developing a different generated layout uses the source fragments under `docker/services/homepage/config/fragments/`.

## Configure links and widget URLs

Homepage uses two kinds of URL values:

- `HOMEPAGE_VAR_*_HREF` controls where a dashboard card sends the browser.
- `HOMEPAGE_VAR_*_URL` controls where a Homepage widget talks to the service API.

Set `HOMEPAGE_LAN_HOST` in the generated `.env` to a hostname or address without a scheme, port, or path, such as `nas.local`, `192.0.2.10`, or `[2001:db8::10]`. Local service links use that host and the configured published ports. For example, if Radarr publishes port `8787`, its card opens `http://nas.local:8787`. Themerr uses HTTPS. Recreate Homepage after editing the environment.

For a reverse proxy or a service on another host, set its individual `HOMEPAGE_VAR_*_HREF` to the full browser URL. Supply separate destinations for DSM and wiki bookmarks. The default Plex link follows the LAN host while local Plex is selected. If you remove local Plex, set the card to your external Plex URL. An explicit Plex URL survives either selection. Keep widget API endpoints reachable from inside Docker.

Regeneration upgrades the original generated browser-address placeholders. It preserves explicit URLs, custom ports, widget credentials, and configured login addresses and allowed hosts.

## Follow the stack palette

When Homepage and Swatcharr are selected, Maraudarr connects the unmodified `custom.css` seed to the picker. For a customized or externally managed configuration, add this import at the start of `custom.css`, after any `@charset` declaration and before style rules. Your own declarations can follow it.

```css
@import url("../../images/swatcharr/state/selected.css");
```

Apply a palette in Swatcharr and reload Homepage. The palette replaces the configured background on screen. Choose **App default** to restore Homepage's colors and background. If you remove the Swatcharr service, also remove the import from any manually edited stylesheet.

## Read upstream guidance

- [Homepage documentation](https://gethomepage.dev/latest/)
- [Homepage repository](https://github.com/gethomepage/homepage)
