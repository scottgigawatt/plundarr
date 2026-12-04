# Privateerr service chart 🕵️

Installs its packaged Gluetun integration scripts and prepares PIA WireGuard configuration and metadata before Gluetun starts. The Compose chart, environment fragment, and generated config notes live together here so Maraudarr can treat Privateerr as one modular service.

## Choose a region 🧭

The generated `.env` includes `PIA_AUTOCONNECT=true`, `PIA_PREFERRED_REGION=ca`, and `PIA_PF=true`. Automatic selection ignores the preferred region. Set `PIA_AUTOCONNECT=false` to select Montreal, or change `PIA_PREFERRED_REGION` to another PIA region ID. Port-forwarding support is advertised by PIA; it is not a live API availability check.

Recreating the complete stack loads changed environment values, but recovery-enabled startup reuses valid saved VPN files. To apply a region or forwarding-selection change immediately, generate a new PIA WireGuard configuration file using the procedure in the [VPN region setup guide](../../../docs/project-guides/vpn.md#choose-a-vpn-region), including its Synology guidance. A plain restart does not reload environment settings.

## Automatic Gluetun recovery 🛟

When Gluetun is selected, Maraudarr enables `PRIVATEERR_AUTO_RECOVER=true` and generates a shared control API key in `.env`. Privateerr refreshes stale PIA settings after sustained tunnel failure without recreating Gluetun or dependent applications. The `_SECONDS` timing controls and recovery opt-out are available in the generated environment; regeneration preserves your values. Privateerr without Gluetun leaves recovery disabled. For a healthy tunnel that loses its PIA lease, see [Recover a missing forwarded port](../../../docs/project-guides/vpn.md#recover-a-missing-forwarded-port) for image requirements and timing.

Privateerr installs `gluetun-entrypoint-wrapper.sh` and `qbittorrent-port-forwarding.sh` into `/gluetun/scripts` on every startup, before its healthcheck reports readiness. These two paths are image-owned; keep custom scripts under separate names. See the [VPN configuration guide](../../../docs/project-guides/vpn.md) for timings, script ownership, and authentication.

The generated service runs without privileged mode and drops all Linux capabilities. Docker applies `PRIVATEERR_IPV6_DISABLED=1` before startup; Privateerr honors `PIA_DISABLE_IPV6=yes` without redundant sysctl writes. UID 0 remains required by the unmodified PIA scripts.
