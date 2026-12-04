# Whisparr Alt configuration 🔞

This directory holds the second Whisparr instance's database, API key, and settings independently of the primary instance. Shared import staging, movies, scenes, recycling, and downloads use separate mounts configured in `.env`.

On v5, use **Choose Metadata Sources** during first setup. For Velvarr, select **StashDB** scenes and **ThePornDB** movies before saving. The choices then lock for that database. On v3, choose the movie source under **Settings → General → Movie metadata source**. Each channel and instance keeps its settings in a separate directory.

Export backups through Whisparr and store copies outside this directory. Stop this instance before copying the whole directory for a filesystem backup.

The temporary `/data` parent is not application storage. Persistent media lives in its mounted children; configure the application root as `/data`, the import folder format as `import`, and the recycling bin as `/data/recycle`.
