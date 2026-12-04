# Audiobookshelf service chart

Serve a read-only audiobook library and a writable podcast library independently of Calibre-Web Automated. Select `audiobookshelf` in Maraudarr or include it in `ADD_SERVICES`. The chart runs the upstream image as the configured host user. See [first-run setup](config/README.md) for storage, credentials, and verification.
