"""Reference sources: the public format library and the saved Runneth pages.

Both are read-only, local sources. The public repository `alyshadotmd/visual-formats` gives
75 ad formats with a `classify.md` and an `execute.md` each; the saved Runneth library gives
tens of thousands of ads with direct media URLs. Everything stays under `<state>/reference/library`,
is never committed and never published. Examples are for looking only; no words, brands or
people are copied — the card compiler enforces that part.
"""
from __future__ import annotations

import hashlib
import html as html_mod
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    from . import core
except ImportError:  # pragma: no cover - plain module import path
    import core

REPO = 'alyshadotmd/visual-formats'
RAW = 'https://raw.githubusercontent.com/' + REPO + '/main/'
CDN = 'https://cdn.jsdelivr.net/gh/' + REPO + '@main/files/'
HERE = Path(__file__).resolve().parent

TOKEN_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,60}$')
MAX_FETCH = 400 * 1024
MAX_MEDIA = 120 * 1024 * 1024
MEDIA_HOSTS = ('motionswipefile.blob.core.windows.net', 'cdn.jsdelivr.net')
RAW_HOST = urllib.parse.urlparse(RAW).hostname
USER_AGENT = 'PersProtect-factory/1'

SEASON_RU = {'evergreen': 'кампания круглый год', 'bfcm': 'чёрная пятница'}


class FetchError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class NotFound(FetchError):
    pass


# ------------------------------------------------------------------ storage paths

def library_dir(state) -> Path:
    return Path(state) / 'reference' / 'library'


def _files_dir(state) -> Path:
    return library_dir(state) / 'files'


# ------------------------------------------------------------------ network

def _check_final_url(url, hosts):
    """A redirect must not leave the allowed hosts, and must stay on https."""
    parsed = urllib.parse.urlparse(str(url or ''))
    if parsed.scheme != 'https' or parsed.hostname not in hosts:
        raise ValueError('final URL is not allowed: ' + str(url))
    return url


def _http_fetch(url):
    """Plain HTTPS GET limited to the library repository and to 400 KB."""
    if not str(url).startswith('https://'):
        raise ValueError('only https is allowed: ' + str(url))
    if not str(url).startswith(RAW):
        raise ValueError('only the library repository is allowed: ' + str(url))
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            _check_final_url(response.geturl(), (RAW_HOST,))
            data = response.read(MAX_FETCH + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise NotFound('404: ' + str(url))
        raise FetchError('HTTP %s: %s' % (exc.code, str(url)))
    except urllib.error.URLError as exc:
        raise FetchError(str(exc))
    if len(data) > MAX_FETCH:
        raise FetchError('response is larger than 400 KB: ' + str(url))
    return data.decode('utf-8', 'replace')


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def sync(state, *, fetch=None, workers=8) -> dict:
    """Fetch the format index, the file index and every classify/execute document."""
    fetch = fetch or _http_fetch
    root = library_dir(state)
    index_text = fetch(RAW + 'formats/index.md')
    files_text = fetch(RAW + 'files/_index.md')
    _write_text(root / 'index.md', index_text)
    _write_text(root / 'files_index.md', files_text)

    tokens = []
    for row in parse_index(index_text):
        token = row['token']
        if not TOKEN_RE.match(token):
            print('reference library: skipping hostile token %r' % token, file=sys.stderr)
            continue
        tokens.append(token)

    documents = []
    missing = []

    def one(url):
        return fetch(url)

    jobs = [(token, name, RAW + 'formats/%s/%s.md' % (token, name)) for token in tokens
            for name in ('classify', 'execute')]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(lambda job: (job, _safe_fetch(fetch, job[2])), jobs))
    for (token, name, url), (text, error) in results:
        if error is not None:
            missing.append(url)
            continue
        _write_text(root / 'formats' / token / (name + '.md'), text)
        documents.append('%s/%s.md' % (token, name))

    entries = parse_entries(files_text)
    fetched_at = core.now_iso()
    meta = {'formats': len(tokens), 'documents': len(documents),
            'missing': missing, 'entries': len(entries), 'fetched_at': fetched_at}
    core.write_json(root / 'meta.json', meta)
    return meta


def _safe_fetch(fetch, url):
    try:
        return fetch(url), None
    except Exception as exc:  # noqa: BLE001 - one bad document never stops the others
        return None, exc


# ------------------------------------------------------------------ index parsing

def _table_cells(line):
    line = line.strip()
    if not line.startswith('|'):
        return None
    return [cell.strip() for cell in line.strip('|').split('|')]


def parse_index(text) -> list:
    """Rows of the format table: `| [token](token/) | What it is | ... |`."""
    out = []
    for line in str(text or '').splitlines():
        cells = _table_cells(line)
        if not cells or len(cells) < 2:
            continue
        match = re.match(r'\[([^\]]+)\]\(([^)]*)\)', cells[0])
        if not match:
            continue
        token = match.group(1).strip()
        if not token:
            continue
        what = cells[1]
        emerging = False
        if what.startswith('Emerging.'):
            emerging = True
            what = what[len('Emerging.'):].strip()
        out.append({'token': token, 'what': what, 'emerging': emerging})
    return out


# ------------------------------------------------------------------ file names

def parse_file_name(name):
    """`[b=brand][_c=creator]_s=season_vf=format..._ot=offer...` -> one entry, or None."""
    name = str(name or '').strip()
    if not name:
        return None
    suffix = Path(name).suffix
    ext = suffix.lower().lstrip('.')
    stem = name[:-len(suffix)] if suffix else name
    brand = creator = season = None
    formats, offers = [], []
    favorite = False
    for piece in stem.split('_'):
        if piece.startswith('b='):
            brand = piece[2:] or None
        elif piece.startswith('c='):
            creator = piece[2:] or None
        elif piece.startswith('s='):
            season = piece[2:] or None
        elif piece.startswith('vf='):
            formats.append(piece[3:])
        elif piece.startswith('ot='):
            offers.append(piece[3:])
        elif piece.startswith('tag='):
            if piece[4:] == 'favorite':
                favorite = True
    if not formats:
        return None
    return {'file': name, 'brand': brand, 'creator': creator, 'season': season,
            'formats': formats, 'offers': offers, 'favorite': favorite,
            'media': 'video' if ext in ('mp4', 'mov') else 'image',
            'url': CDN + urllib.parse.quote(name, safe='')}


def parse_entries(text) -> list:
    """Every backticked file name in the `## Entries` table."""
    body = _section(text, 'Entries')
    source = body if body.strip() else str(text or '')
    out = []
    for raw in re.findall(r'`([^`]+)`', source):
        row = parse_file_name(raw.strip())
        if row:
            out.append(row)
    return out


# ------------------------------------------------------------------ markdown reading

def _blocks(text):
    blocks = []
    title, body = None, []
    for line in str(text or '').splitlines():
        if line.startswith('## '):
            if title is not None:
                blocks.append((title, '\n'.join(body)))
            title, body = line[3:].strip(), []
        elif title is not None:
            body.append(line)
    if title is not None:
        blocks.append((title, '\n'.join(body)))
    return blocks


def _section(text, title):
    for name, body in _blocks(text):
        if name.lower().startswith(title.lower()):
            return body
    return ''


def _sentence(text, start):
    idx = text.find(start)
    if idx < 0:
        return ''
    rest = text[idx:]
    match = re.search(r'[.!?](?:\s|$)', rest)
    if match:
        rest = rest[:match.end()]
    return rest.strip()


def _clean_line(line):
    text = line.replace('#', '').replace('*', '').strip()
    text = re.sub(r'^\s*\d+[.)]?\s*[·\-–—]?\s*', '', text)
    text = re.sub(r'^[·•\-–—]\s*', '', text)
    return text.strip()


def _bullets(body):
    out = []
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if re.match(r'^[-*•]|^\d+[.)]\s', stripped):
            cleaned = _clean_line(stripped)
            if cleaned:
                out.append(cleaned)
    return out


def parse_execute(text) -> dict:
    """Tolerant reading of one `execute.md` by `## ` sections."""
    what_body = _section(text, 'What this format is')
    strongest = _sentence(what_body, 'Strongest for').replace('**', '').strip()
    protect = ''
    marker = what_body.find('The one property to protect:')
    if marker >= 0:
        tail = what_body[marker + len('The one property to protect:'):].strip()
        sentence = re.search(r'[.!?](?:\s|$)', tail)
        if sentence:
            tail = tail[:sentence.end()]
        protect = tail.replace('**', '').strip()
    anatomy = []
    anatomy_lines = []
    for line in _section(text, 'Anatomy').splitlines():
        if not line.strip():
            continue
        cleaned = _clean_line(line)
        if cleaned:
            anatomy.append(cleaned)
            # A `### 1 · The note` sub-header is for a person reading the page, not a rule for a prompt.
            if not line.lstrip().startswith('#'):
                anatomy_lines.append(cleaned)
    rules = []
    for line in _section(text, 'Build rules').splitlines():
        match = re.match(r'^\s*\d+[.)]\s+(.*)$', line)
        if match:
            rules.append(match.group(1).replace('**', '').strip())
    caps = []
    for line in _section(text, 'Length caps').splitlines():
        cells = _table_cells(line)
        if not cells or len(cells) < 2:
            continue
        if set(cells[0]) <= set('-: ') or cells[0].lower() == 'element':
            continue
        caps.append({'element': cells[0], 'cap': cells[1]})
    qa = []
    for line in _section(text, 'QA checklist').splitlines():
        match = re.match(r'^\s*-\s*\[[ xX]\]\s*(.*)$', line)
        if match:
            qa.append(match.group(1).strip())
    return {'strongest_for': strongest, 'protect': protect, 'anatomy': anatomy, 'anatomy_lines': anatomy_lines,
            'rules': rules, 'caps': caps, 'qa': qa}


def parse_classify(text) -> dict:
    """Tolerant reading of one `classify.md` by `## ` sections."""
    definition = ' '.join(_clean_line(line) for line in _section(text, 'Definition').splitlines()
                          if line.strip()).strip()
    must_be_true = _bullets(_section(text, 'The things that must all be true'))
    quick_test = ' '.join(_clean_line(line) for line in _section(text, 'Quick test').splitlines()
                          if line.strip()).strip()
    confused_with = _bullets(_section(text, 'Commonly confused with'))
    signals = _bullets(_section(text, 'Signals'))
    return {'definition': definition, 'must_be_true': must_be_true, 'quick_test': quick_test,
            'confused_with': confused_with, 'signals': signals}


# ------------------------------------------------------------------ formats

def _formats_preset():
    path = HERE / 'presets' / 'reference_formats.json'
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _fit_map():
    data = _formats_preset()
    out = {}
    for token, why in (data.get('not_for_service') or {}).items():
        out[token] = ('no', why)
    for token, why in (data.get('needs_real_person_or_founder') or {}).items():
        out[token] = ('person', why)
    for token, why in (data.get('risk') or {}).items():
        out[token] = ('risk', why)
    return out


def formats(state) -> list:
    """The saved index with our judgment of fit for the service."""
    path = library_dir(state) / 'index.md'
    if not path.exists():
        raise ValueError('run reference library sync first')
    fits = _fit_map()
    out = []
    for row in parse_index(path.read_text(encoding='utf-8')):
        fit, why = fits.get(row['token'], ('yes', ''))
        out.append(dict(row, fit=fit, why=why))
    return out


def format_card(state, token) -> dict:
    """One format row plus its parsed execute/classify and its library examples."""
    rows = {row['token']: row for row in formats(state)}
    if token not in rows:
        raise ValueError('unknown format token: ' + str(token))
    folder = library_dir(state) / 'formats' / token
    execute_text = (folder / 'execute.md').read_text(encoding='utf-8') if (folder / 'execute.md').exists() else ''
    classify_text = (folder / 'classify.md').read_text(encoding='utf-8') if (folder / 'classify.md').exists() else ''
    examples = [entry for entry in entries(state) if token in entry['formats']]
    return dict(rows[token], execute=dict(parse_execute(execute_text), token=token),
                classify=parse_classify(classify_text), examples=examples)


def entries(state) -> list:
    """Parsed rows of the saved files index."""
    path = library_dir(state) / 'files_index.md'
    if not path.exists():
        return []
    return parse_entries(path.read_text(encoding='utf-8'))


def format_table(state) -> str:
    """One line per format for the vision prompt; fits in about 3000 tokens."""
    return '\n'.join(('%s: %s' % (row['token'], row['what']))[:160] for row in formats(state))


# ------------------------------------------------------------------ runneth pages

def default_pages_root():
    for parent in Path(__file__).resolve().parents:
        candidate = parent / 'outputs' / 'runneth-teardown-2026-10-30' / 'raw' / 'pages'
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parents[2] / 'outputs' / 'runneth-teardown-2026-10-30' / 'raw' / 'pages'


_ARTICLE_RE = re.compile(r'<article[^>]*class="[^"]*gallery-item[^"]*"[^>]*>(.*?)</article>', re.S | re.I)
_TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S | re.I)


def _tag_text(block, name):
    match = re.search(r'<[^>]*class="[^"]*\b' + re.escape(name) + r'\b[^"]*"[^>]*>(.*?)</[^>]+>',
                      block, re.S | re.I)
    if not match:
        return ''
    return _plain(match.group(1))


def _plain(value):
    text = re.sub(r'<[^>]+>', ' ', str(value or ''))
    text = html_mod.unescape(text)
    return ' '.join(text.split())


def _media_url(block):
    for match in re.finditer(r'<[^>]*class="[^"]*swipe-file-source-link[^"]*"[^>]*>', block, re.I):
        tag = match.group(0)
        for attr in ('src', 'data-src', 'href'):
            found = re.search(r'%s="([^"]+)"' % attr, tag, re.I)
            if found and 'motionswipefile' in found.group(1):
                return found.group(1)
    for match in re.finditer(r'(?:src|data-src)="([^"]+)"', block, re.I):
        if 'motionswipefile' in match.group(1):
            return match.group(1)
    return None


def _host_ok(url):
    try:
        host = urllib.parse.urlparse(url).hostname or ''
    except ValueError:
        return False
    return host in MEDIA_HOSTS


def _media_kind(url):
    path = urllib.parse.urlparse(url).path.lower()
    return 'video' if path.endswith('.mp4') or path.endswith('.mov') else 'image'


def _article_rows(block, page_brand, page_category):
    url = _media_url(block)
    if not url or not _host_ok(url):
        return None
    brand = _tag_text(block, 'gallery-brand-name') or page_brand
    category = _tag_text(block, 'gallery-brand-cat') or page_category
    tags = []
    for match in re.finditer(r'<[^>]*class="[^"]*tag-pill[^"]*\bvf\b[^"]*"[^>]*>(.*?)</[^>]+>', block, re.S | re.I):
        text = _plain(match.group(1)).replace('\u2197', '')
        text = re.sub(r'^[^\w#]+', '', text).strip()
        if text:
            tags.append(text)
    summary = ''
    marker = re.search(r'#\s*Ad summary', block, re.I)
    if marker:
        # Real pages: `# Ad summary</span>` then plain text up to the next `<span class="md-h">` heading.
        tail = re.sub(r'^\s*</span>', '', block[marker.end():])
        para = re.search(r'<p[^>]*>(.*?)</p>', tail, re.S | re.I)
        if para:
            inner = re.sub(r'<[^>]*class="[^"]*tag-pill[^"]*"[^>]*>.*?</[^>]+>', ' ', para.group(1),
                           flags=re.S | re.I)
            summary = _plain(inner)[:240]
        else:
            summary = _plain(re.split(r'<span[^>]*class="[^"]*md-h|</div>', tail, maxsplit=1, flags=re.I)[0])[:240]
    if not summary:
        alt = re.search(r'<img[^>]+swipe-file-source-link[^>]*\balt="([^"]*)"', block, re.I)
        summary = _plain(alt.group(1))[:240] if alt else ''
    return {'url': url, 'media': _media_kind(url), 'brand': brand, 'category': category,
            'active': bool(re.search(r'gallery-active-badge', block, re.I)), 'tags': tags, 'summary': summary}


def _page_brand(text, folder):
    match = _TITLE_RE.search(text)
    if match:
        title = html_mod.unescape(re.sub(r'<[^>]+>', ' ', match.group(1))).strip()
        title = re.sub(r'\s*\|\s*Motion\s*$', '', title).strip()
        title = re.sub(r'\s*Paid Social Creative Strategy\s*$', '', title, flags=re.I).strip()
        if title:
            return title
    return str(folder)


def _brand_industries(base):
    """Brand folder -> category, from the brand index page: brand pages themselves name no category."""
    try:
        text = (base / 'brands' / 'index.html').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return {}
    out = {}
    for slug, inner in re.findall(r'<a[^>]*class="[^"]*brand-library-card[^"]*"[^>]*href="/library/([^"/]+)"[^>]*>(.*?)</a>', text, re.S | re.I):
        industry = _tag_text(inner, 'brand-library-industry')
        if industry:
            out[slug] = industry
    return out


def index_runneth(state, pages_root=None) -> dict:
    """Walk the saved Runneth pages into one row per unique ad."""
    started = time.monotonic()
    pages_root = Path(pages_root) if pages_root is not None else default_pages_root()
    base = pages_root / 'library'
    page_paths = sorted(base.glob('*/index.html')) + sorted(base.glob('formats/*/index.html'))
    industries = _brand_industries(base)
    rows = []
    seen = set()
    for page in page_paths:
        try:
            text = page.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        folder = page.parent.name
        page_brand = _page_brand(text, folder)
        first_cat = re.search(r'<[^>]*class="[^"]*gallery-brand-cat[^"]*"[^>]*>(.*?)</[^>]+>', text, re.S | re.I)
        page_category = _plain(first_cat.group(1)) if first_cat else ''
        if page.parent.parent.name == 'library':
            page_category = industries.get(folder, page_category)
        for match in _ARTICLE_RE.finditer(text):
            row = _article_rows(match.group(1), page_brand, page_category)
            if row is None or row['url'] in seen:
                continue
            seen.add(row['url'])
            rows.append(row)

    root = library_dir(state)
    root.mkdir(parents=True, exist_ok=True)
    with open(root / 'runneth_ads.jsonl', 'w', encoding='utf-8', newline='\n') as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + '\n')
    images = sum(1 for row in rows if row['media'] == 'image')
    videos = sum(1 for row in rows if row['media'] == 'video')
    return {'ads': len(rows), 'images': images, 'videos': videos, 'pages': len(page_paths),
            'seconds': round(time.monotonic() - started, 3)}


def runneth_rows(state) -> list:
    """Rows of the saved Runneth index for `reference find`."""
    path = library_dir(state) / 'runneth_ads.jsonl'
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


# ------------------------------------------------------------------ downloads

def _http_bytes(url):
    if not str(url).startswith('https://'):
        raise ValueError('only https is allowed: ' + str(url))
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            _check_final_url(response.geturl(), MEDIA_HOSTS)
            data = response.read(MAX_MEDIA + 1)
    except urllib.error.HTTPError as exc:
        raise FetchError('HTTP %s: %s' % (exc.code, str(url)))
    except urllib.error.URLError as exc:
        raise FetchError(str(exc))
    if len(data) > MAX_MEDIA:
        raise FetchError('media is larger than 120 MB: ' + str(url))
    return data


def _media_signature(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return 'png'
    if data[:2] == b'\xff\xd8':
        return 'jpg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'webp'
    if data[4:8] == b'ftyp':
        return 'mp4'
    return None


def download(url, dest_folder, *, fetch_bytes=None) -> Path:
    """Fetch one media file into `dest_folder` as `<sha16>.<ext>`; a repeat returns the same path."""
    url = str(url)
    if not url.startswith('https://'):
        raise ValueError('only https is allowed: ' + url)
    parsed = urllib.parse.urlparse(url)
    if parsed.hostname not in MEDIA_HOSTS:
        raise ValueError('host is not allowed: ' + url)
    folder = Path(dest_folder)
    folder.mkdir(parents=True, exist_ok=True)
    index_path = folder / 'urls.json'
    mapping = core.read_json(index_path, {}) or {}
    if url in mapping:
        existing = folder / mapping[url]
        if existing.is_file():
            return existing
    fetch_bytes = fetch_bytes or _http_bytes
    data = fetch_bytes(url)
    if len(data) > MAX_MEDIA:
        raise FetchError('media is larger than 120 MB: ' + url)
    ext = _media_signature(data)
    if ext is None:
        raise ValueError('not a PNG, JPEG, WebP, MP4 or MOV file: ' + url)
    digest = hashlib.sha256(data).hexdigest()
    path = folder / ('%s.%s' % (digest[:16], ext))
    path.write_bytes(data)
    mapping[url] = path.name
    core.write_json(index_path, mapping)
    return path
