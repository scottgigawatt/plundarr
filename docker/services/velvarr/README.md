# Velvarr service chart

Boudoirr selects the public Velvarr request app. The chart uses the configured host identity, a read-only root filesystem, and a writable `VELVARR_CONFIG_PATH` mounted at `/data`. Its healthcheck calls `/api/status` on internal port 6699.

See [Set up Velvarr](../../../docs/project-guides/velvarr.md) for service selection, owner setup, and backups.
