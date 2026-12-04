# Set up Audiobookshelf

Set `AUDIOBOOKSHELF_BOOKS_PATH` to your audiobook library and `AUDIOBOOKSHELF_PODCASTS_PATH` to your podcast directory in the generated `.env`. Create the four host directories before starting the service. Grant the configured host user read access to audiobooks and write access to podcasts, config, and metadata. Keep the config directory on a local filesystem for SQLite.

Open the host address on `AUDIOBOOKSHELF_WEBUI_PORT` (Plundarr default `13378`) and create the administrator account before sharing the URL. Add a book library at `/audiobooks` and a podcast library at `/podcasts`. Scan the book library and play a title to check access. The audiobook mount is read-only. Podcast downloads write to the podcast directory.

Keep backups of both config and metadata as well as the media libraries. See the [Audiobookshelf documentation](https://www.audiobookshelf.org/docs/) for users, library scans, and podcast feeds.
