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

## Deployment

GitHub Pages continues to build this repository with Jekyll. Push only when you
intend to publish. The custom domain is `johanhammar.se`; DNS, domain verification,
and Enforce HTTPS are managed separately in your DNS provider and GitHub settings.
