#!/usr/bin/env python3
"""Add an entry to _data/stream.yml.

Uses only the Python standard library. PyYAML is used opportunistically to
read existing entries for duplicate detection, with a small fallback parser
for the simple ``url:`` lines in this site's data file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "_data" / "stream.yml"
SPOTIFY_TYPES = ("track", "album", "playlist", "episode", "show")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,}$")
SPOTIFY_ID_RE = re.compile(r"^[A-Za-z0-9]{10,}$")


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(1)


def clean_text(value) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def valid_uri(value) -> object | None:
    """Return a normalized ParseResult for an http(s) URL, or None."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or any(char.isspace() or ord(char) in range(32) for char in text):
        return None
    try:
        uri = urlparse(text)
        if uri.scheme.lower() not in ("http", "https"):
            return None
        hostname = uri.hostname
        if not hostname or uri.username or uri.password:
            return None
        port = uri.port
    except ValueError:
        return None
    scheme = uri.scheme.lower()
    host = hostname.lower()
    netloc = f"[{host}]" if ":" in host and not host.startswith("[") else host
    if port and not ((scheme == "https" and port == 443) or (scheme == "http" and port == 80)):
        netloc = f"{netloc}:{port}"
    return uri._replace(scheme=scheme, netloc=netloc, fragment="")


def coerce_uri(value):
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    if not re.match(r"^[a-z][a-z0-9+.-]*://", text, re.I):
        text = f"https://{text}"
    return valid_uri(text)


def infer_source(uri) -> str:
    host = (uri.hostname or "").lower()
    path = uri.path.lower()
    if host == "github.com" and "/discussions/" in path:
        return "GitHub Discussion"
    if host == "github.com" or host.endswith(".github.com"):
        return "GitHub"
    if "youtube." in host or host == "youtu.be":
        return "YouTube"
    if "spotify." in host:
        return "Spotify"
    if "goodreads." in host:
        return "Goodreads"
    return host[4:] if host.startswith("www.") else host


def youtube_id_from_url(uri) -> str | None:
    host = (uri.hostname or "").lower()
    path = uri.path
    if host == "youtu.be":
        match = re.match(r"^/([^/?#]+)", path)
        if match:
            return match.group(1)
    if "youtube." in host:
        values = parse_qs(uri.query).get("v")
        if values:
            return values[0]
        match = re.match(r"^/(?:shorts|live|embed)/([^/?#]+)", path)
        if match:
            return match.group(1)
    return None


def spotify_from_url(uri):
    host = (uri.hostname or "").lower()
    if "spotify." not in host:
        return None
    match = re.match(r"^/(?:intl-[^/]+/)?(track|album|playlist|episode|show)/([^/?#]+)", uri.path)
    if match:
        return match.group(2), match.group(1)
    return None


class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == 'title':
            self.in_title = True
        if tag != 'meta':
            return
        values = {str(k).lower(): v for k, v in attrs if v is not None}
        key = (values.get('property') or values.get('name') or '').lower()
        content = clean_text(values.get('content'))
        if key and content and key not in self.meta:
            self.meta[key] = content

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)


def fetch_metadata(uri) -> dict:
    request = Request(
        urlunparse(uri),
        headers={
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Accept': 'text/html,*/*',
        },
    )
    try:
        with urlopen(request, timeout=10) as response:
            content_type = response.headers.get_content_type()
            if content_type and content_type != 'text/html':
                return {}
            body = response.read(1_000_000)
            final_url = response.geturl()
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        print(f'Warning: could not fetch page metadata ({exc}); continuing manually.', file=sys.stderr)
        return {}

    html = body.decode('utf-8', errors='replace')
    parser = MetadataParser()
    parser.feed(html)
    title = parser.meta.get('og:title')
    if not title:
        title = clean_text(''.join(parser.title_parts))
    if title and '· Discussion #' in title:
        title = re.split(r'\s+·\s+', title)[0].strip()
    if title and re.search(r'\bDiscussion #\d+\z', title, re.I):
        title = re.sub(r'\s+(?:\S+\s+)?Discussion #\d+\z', '', title, flags=re.I).strip()
    if title:
        title = re.sub(r'\s+(?:[|·])\s+(?:GitHub|YouTube|Spotify)(?:\s+.*)?\z', '', title, flags=re.I).strip()

    description = parser.meta.get('og:description') or parser.meta.get('description')
    if description and len(description) > 500:
        cut = description[:500]
        description = cut.rsplit(' ', 1)[0].strip() if ' ' in cut else cut.strip()

    image = None
    raw_image = parser.meta.get('og:image')
    if raw_image:
        image_uri = valid_uri(urljoin(final_url, raw_image))
        image = urlunparse(image_uri) if image_uri else None

    return {
        'title': title,
        'description': description,
        'image': image,
        'source': parser.meta.get('og:site_name'),
    }


def prompt(label: str, default: str | None = None) -> str | None:
    hint = ''
    if default:
        shown = default[:97] + '...' if len(default) > 100 else default
        hint = f' [{shown}]'
    sys.stdout.write(f'{label}{hint}: ')
    sys.stdout.flush()
    answer = sys.stdin.readline()
    if answer == '':
        return default
    return clean_text(answer) or default


def parse_date(value, label: str = '--date') -> date:
    text = str(value).strip()
    if not DATE_RE.match(text):
        fail(f'{label} must use YYYY-MM-DD')
    try:
        return date.fromisoformat(text)
    except ValueError:
        fail(f'{label} must use YYYY-MM-DD')


def fallback_urls(raw: str) -> list[str]:
    urls = []
    for line in raw.splitlines():
        match = re.match(r'^\s+url:\s*(.+?)\s*$', line)
        if not match:
            continue
        value = match.group(1).strip()
        if value.startswith('"'):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                value = value.strip('"')
        elif value.startswith("'"):
            single = re.match(r"^'((?:''|[^'])*)'(?:\s*(?:#.*)?)$", value)
            if single:
                value = single.group(1).replace("''", "'")
            else:
                value = value.strip("'")
        else:
            value = value.split(' #', 1)[0].strip()
        if value:
            urls.append(str(value))
    return urls


def load_existing_urls(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        raw = path.read_text(encoding='utf-8')
    except (OSError, UnicodeError) as exc:
        fail(f'could not read {path}: {exc}')
    if not raw.strip():
        return []
    try:
        import yaml
    except ImportError:
        return fallback_urls(raw)
    try:
        entries = yaml.safe_load(raw)
    except Exception as exc:
        fail(f'{path} is not valid YAML: {exc}')
    if entries is None:
        return []
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        fail(f'{path} must contain a list of entries')
    return [str(entry.get('url')) for entry in entries if entry.get('url')]


def entry_yaml(entry) -> str:
    lines = []
    for index, (key, value) in enumerate(entry.items()):
        prefix = '- ' if index == 0 else '  '
        lines.append(f'{prefix}{key}: {json.dumps(str(value), ensure_ascii=False)}')
    return '\n'.join(lines) + '\n'


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='Add an entry to _data/stream.yml. With no --yes flag, missing fields are prompted for; page title, description, and preview image are fetched when available. Press Enter to accept a value shown in brackets.',
        epilog='Example: scripts/add-stream-entry.py https://example.com/some-link',
    )
    parser.add_argument('url', nargs='?', help='URL to save')
    parser.add_argument('--file', default=str(DEFAULT_FILE), help='Stream data file (default: _data/stream.yml)')
    parser.add_argument('--date', default=date.today().isoformat(), help='Date saved, YYYY-MM-DD (default: today)')
    parser.add_argument('--title', help='Entry title')
    parser.add_argument('--source', help='Source label, e.g. GitHub Discussion')
    parser.add_argument('--description', help='Short description')
    parser.add_argument('--image', help='Preview image URL')
    parser.add_argument('--image-alt', help='Preview image alt text')
    parser.add_argument('--youtube-id', help='YouTube video ID (detected from the URL when possible)')
    parser.add_argument('--spotify-id', help='Spotify ID (detected from the URL when possible)')
    parser.add_argument('--spotify-type', help=f"Spotify type: {', '.join(SPOTIFY_TYPES)}")
    parser.add_argument('--fetch-metadata', action=argparse.BooleanOptionalAction, default=None, help='Fetch Open Graph metadata (or --no-fetch-metadata to disable)')
    parser.add_argument('--yes', action='store_true', help='Do not prompt; flags/defaults must supply required fields')
    parser.add_argument('--dry-run', action='store_true', help='Print the new YAML entry without writing')
    parser.add_argument('--allow-duplicate', action='store_true', help='Allow an existing URL to be added again')
    return parser


def main() -> int:
    args = build_parser().parse_args()
    prompt_enabled = not args.yes
    stream_file = Path(args.file).expanduser().resolve()
    existing_urls = load_existing_urls(stream_file)

    raw_url = args.url
    if prompt_enabled and clean_text(raw_url) is None:
        raw_url = prompt('URL')
    uri = coerce_uri(raw_url)
    if uri is None:
        fail('a valid http(s) URL is required')
    url = urlunparse(uri)

    if not args.allow_duplicate:
        for existing_raw in existing_urls:
            existing_uri = coerce_uri(existing_raw)
            if existing_uri is not None and urlunparse(existing_uri) == url:
                fail(f'{url} is already in {stream_file} (use --allow-duplicate to add it anyway)')

    should_fetch = args.fetch_metadata is True or (prompt_enabled and args.fetch_metadata is not False)
    fetched = fetch_metadata(uri) if should_fetch else {}

    title = clean_text(args.title) or fetched.get('title')
    if prompt_enabled and title is None:
        for _ in range(5):
            title = prompt('Title')
            if title:
                break
            print('A title is required.', file=sys.stderr)
    if not title:
        fail('a title is required (use --title or remove --yes)')

    saved_date = parse_date(args.date)
    if prompt_enabled:
        saved_date = parse_date(prompt('Date saved', saved_date.isoformat()), 'Date')

    inferred_source = infer_source(uri)
    hostname = (uri.hostname or '').lower()
    bare_host = hostname[4:] if hostname.startswith('www.') else hostname
    default_source = fetched.get('source') if inferred_source == bare_host and fetched.get('source') else inferred_source
    source = clean_text(args.source)
    if prompt_enabled and source is None:
        source = prompt('Source', default_source)
    source = source or default_source

    description = clean_text(args.description) or fetched.get('description')
    if prompt_enabled:
        description = prompt('Description', description)

    image = clean_text(args.image) or fetched.get('image')
    if prompt_enabled:
        image = prompt('Preview image URL', image)
    image_alt = clean_text(args.image_alt)

    youtube_id = clean_text(args.youtube_id) or youtube_id_from_url(uri)
    if youtube_id and not YOUTUBE_ID_RE.match(youtube_id):
        fail('--youtube-id is not a valid YouTube video ID')

    detected_spotify = spotify_from_url(uri)
    spotify_id = clean_text(args.spotify_id) or (detected_spotify[0] if detected_spotify else None)
    spotify_type = clean_text(args.spotify_type) or (detected_spotify[1] if detected_spotify else 'track')
    if spotify_id and not SPOTIFY_ID_RE.match(spotify_id):
        fail('--spotify-id is not a valid Spotify ID')
    if spotify_id and spotify_type not in SPOTIFY_TYPES:
        fail(f"--spotify-type must be one of: {', '.join(SPOTIFY_TYPES)}")
    if youtube_id and spotify_id:
        fail('an entry can have either a YouTube or Spotify player, not both')

    if youtube_id and image is None and args.image is None:
        image = f'https://i.ytimg.com/vi/{youtube_id}/hqdefault.jpg'
    if image:
        image_uri = coerce_uri(image)
        if image_uri is None:
            fail('--image must be a valid http(s) URL')
        image = urlunparse(image_uri)

    entry = {
        'date': saved_date.isoformat(),
        'title': title,
        'url': url,
        'source': source,
    }
    if description:
        entry['description'] = description
    if image:
        entry['image'] = image
    if image and image_alt:
        entry['image_alt'] = image_alt
    if youtube_id:
        entry['youtube_id'] = youtube_id
    if spotify_id:
        entry['spotify_id'] = spotify_id
        entry['spotify_type'] = spotify_type

    yaml_text = entry_yaml(entry)
    if args.dry_run:
        sys.stdout.write(yaml_text)
        return 0

    header = '# Date saved (YYYY-MM-DD), not the original publication date. Newest first on the page.\n'
    if stream_file.exists():
        try:
            updated = stream_file.read_text(encoding='utf-8')
        except (OSError, UnicodeError) as exc:
            fail(f'could not read {stream_file}: {exc}')
    else:
        updated = header
    if not updated.strip():
        updated = header
    else:
        if not updated.endswith('\n\n'):
            updated += '\n'
        if not updated.endswith('\n'):
            updated += '\n'
    updated += yaml_text

    stream_file.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=stream_file.parent, prefix='.stream-', suffix='.yml', delete=False) as tempfile_obj:
            temp_path = Path(tempfile_obj.name)
            tempfile_obj.write(updated)
            tempfile_obj.flush()
            try:
                os.fsync(tempfile_obj.fileno())
            except OSError:
                pass
        if stream_file.exists():
            os.chmod(temp_path, stream_file.stat().st_mode)
        os.replace(temp_path, stream_file)
        temp_path = None
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()

    try:
        display_path = stream_file.relative_to(ROOT)
    except ValueError:
        display_path = stream_file
    print(f'Added {title!r} to {display_path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
