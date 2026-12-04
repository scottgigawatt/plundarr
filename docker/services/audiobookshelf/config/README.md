# Set up Audiobookshelf

The stack mounts `/volume1/audiobooks` read-only at `/audiobooks`. To use another host directory, set `AUDIOBOOKSHELF_BOOKS_PATH` in the generated `.env`. Give the configured host user read access to the books and write access to the config and metadata directories. Keep the config directory on a local filesystem for SQLite.

Open the host address on `AUDIOBOOKSHELF_WEBUI_PORT` (Plundarr default `13378`) and create the administrator account before sharing the URL. Add a book library at `/audiobooks`, or choose a subfolder for each separate library. Scan a library and play a title to check access.

For podcasts, create a writable host directory and set `AUDIOBOOKSHELF_PODCASTS_PATH` to its path in the generated `.env`. Regenerate with the same service selection and recreate Audiobookshelf, then add a podcast library at `/podcasts`. Leaving the path empty when generating the stack gives you books only.

Keep backups of both config and metadata as well as the media libraries. See the [Audiobookshelf documentation](https://www.audiobookshelf.org/docs/) for users, library scans, and podcast feeds.
