# Whisparr configuration 🔞

Whisparr stores its database and application settings here. Its import, movie, scene, recycle, and download mounts are configured separately in the generated preset's `.env` file.

On v5, use **Choose Metadata Sources** during first setup. For Velvarr, select **StashDB** scenes and **ThePornDB** movies before saving. The choices then lock for that database. On v3, choose the movie source under **Settings → General → Movie metadata source**. Each channel and instance keeps its settings in a separate directory.

Back up application-consistent state before cleanup. From the repository root, select the intended preset explicitly, for example `make backup PRESET=boudoirr`, and follow the [shared backup procedure](https://github.com/scottgigawatt/plundarr/blob/main/docker/config/README.md#back-up-or-reset-the-hold-) for stopped writers, external state, database exports, and recovery coverage.

The temporary `/data` parent is not application storage. Persistent media lives in its mounted children; configure the application root as `/data`, the import folder format as `import`, and the recycling bin as `/data/recycle`.
