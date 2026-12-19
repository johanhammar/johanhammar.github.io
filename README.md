# Johan Hammar

A small Jekyll personal site, hosted on [GitHub Pages](https://johanhammar.se).
No JavaScript framework, external fonts, or production build service required.

## Preview locally

### Docker Compose

With Docker and the Compose plugin installed:

```sh
docker compose up
```

Open **http://127.0.0.1:4000**. The first start downloads the Ruby image and
installs dependencies; gems are cached in a named volume for subsequent starts.
No Ruby or mise installation is needed on the host.

The checkout is mounted read-only and generated files stay inside the container.
Changes to content and styles trigger a rebuild and live reload. Polling supports
Docker Desktop bind mounts. Both the site and live-reload ports are exposed only
on the local machine. Restart after changing `_config.yml`:

```sh
docker compose restart site
```

Stop with Ctrl+C, then remove the container with `docker compose down`. The gem
cache is retained. Stop any existing local Jekyll preview before starting Docker,
as both use ports 4000 and 35729.

### Mise / Ruby

With [mise](https://mise.jdx.dev/) installed:

```sh
mise trust
mise install
mise run setup
mise run serve
```

Open **http://127.0.0.1:4000**. Live reload is enabled; restart the server after
changing `_config.yml`. These commands only run locally and do not deploy anything.

Alternatively, with Ruby 3.3 and Bundler already installed:

```sh
bundle install
bundle exec jekyll serve --host 127.0.0.1 --livereload
```

## Build

```sh
mise run build
```

This builds the static site into `_site/` without starting a server.

## Editing

- `index.html`: introduction and writing archive.
- `_config.yml`: site metadata and explicit navigation order.
- `public/main.scss`: colors, typography, and Sass imports.
- `_sass/`: base styles, layouts, book grid, and syntax highlighting.
- `now.md`, `uses.md`, `contact.md`: personal pages.
- `_posts/`: dated articles. Older articles receive an archive notice.
  Empty entries are omitted from the homepage, but their existing URLs still work.

The Now page deliberately retains its original January 2025 update date and
historical content. Update both the text and `updated` front matter when refreshing it.
Personal hardware/software details are not automatically changed.

## Books

The books page uses Goodreads JavaScript grid widgets to load your shelves
directly in the browser. No snapshot or sync command is needed. JavaScript and
access to Goodreads are required for the covers; direct shelf links remain
available if the widgets are blocked or JavaScript is disabled. Site builds
do not contact Goodreads.

Shelf selection is in `_data/bookshelves.yml`; add a new year there when needed.
Each shelf gets its own widget ID.

## Stream

The [Stream](/stream/) is a newest-first timeline of saved links. Add entries to
`_data/stream.yml`; `date` is the day you saved the link, not its publication date.
Any HTTPS link works. Supply a title and optionally a source, description, and
preview image (for example, the page's Open Graph image). Metadata is kept in the
entry, so no API key, scraping service, or browser-side metadata request is needed.

Add entries with the small Python CLI (run it on the host, not in the read-only
Docker preview; it uses only the standard library):

```sh
./scripts/add-stream-entry.py https://example.com/some-link
```

It prompts for any missing fields; pressing Enter accepts fetched metadata or
a suggested value. The CLI fetches Open Graph title, description, and preview
image when available, detects YouTube and Spotify IDs from their URLs, infers
the source label, defaults the date to today, and refuses duplicate URLs.
Useful options include `--fetch-metadata`, `--no-fetch-metadata`, `--date`,
`--title`, `--description`, `--image`, `--youtube-id`, `--spotify-id`,
`--spotify-type`, and `--dry-run`. Run `--help` for the full list. For
a non-interactive entry, supply the required fields with `--yes`, for example:

```sh
./scripts/add-stream-entry.py --yes --fetch-metadata https://example.com/some-link
```

```yaml
- date: "2026-12-19"
  title: "A useful discussion"
  url: https://github.com/orgs/community/discussions/214623
  source: GitHub Discussion
  description: "A short summary of why this is worth keeping."
  image: https://example.com/preview.jpg # optional; omit if unavailable
```

For YouTube videos, add `youtube_id: VIDEO_ID`. For Spotify, add
`spotify_id: TRACK_ID` and optionally `spotify_type` (defaults to `track`;
also supports `album`, `playlist`, `episode`, and `show`). Use the actual video
or Spotify ID from the URL, and keep `url` as the normal share link. These fields
add an expandable embedded player; YouTube uses its privacy-enhanced domain.

Images and players come from their respective providers and may be blocked by
privacy settings. Titles, descriptions, and original links remain readable
without JavaScript or working previews. No images or players are required.

## Deployment

GitHub Pages continues to build this repository with Jekyll. Push only when you
intend to publish. The custom domain is `johanhammar.se`; DNS, domain verification,
and Enforce HTTPS are managed separately in your DNS provider and GitHub settings.
