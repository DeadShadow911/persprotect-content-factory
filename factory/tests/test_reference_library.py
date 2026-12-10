import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference_library as L

HERE = Path(__file__).resolve().parents[1]

INDEX = (
    '| [post-it](post-it/) | A handwritten sticky note or scrawl/annotation carrying one short '
    'thought, layered over a product or lifestyle image. | [classify.md](post-it/classify.md) | '
    '[execute.md](post-it/execute.md) |\n'
    '| [annotation](annotation/) | Emerging. A printed page of copy being marked up by hand '
    '(highlighter circles, underlines) as the video reads it. | [classify.md](annotation/classify.md) | '
    '[execute.md](annotation/execute.md) |\n'
    '| [../../evil](../../evil/) | Evil | [classify.md](../../evil/classify.md) | '
    '[execute.md](../../evil/execute.md) |\n'
)

FILES_INDEX = (
    '# Files\n\n## Entries\n\n'
    '| File | Season | Brand | Creator | Format | Offer | Flags |\n'
    '|---|---|---|---|---|---|---|\n'
    '| `b=actandacre_s=bfcm_vf=bento-grid_ot=amount-off_n=2.jpeg` | bfcm | actandacre | - | '
    'bento-grid | amount-off | - |\n'
)

EXECUTE = '''# Post-it

## What this format is

A handwritten sticky note placed over a product shot. It works because handwriting reads as human.

Strongest for **reminders/nudges, a single strong benefit, urgency, and warm audiences.** Best when the message is short.

The one property to protect: **the note must read like a person handwrote it in a hurry** — short, casual, one thought.

## Anatomy

### 1 · The base image
- Product, packaging, or a lifestyle scene the note comments on.

### 2 · The note (the format)
- **One thought, handwritten register:** a reminder, a tip.

## Build rules (priority order)
1. **One thought per note.** A note argues one thing; it never lists.
2. **Handwritten register.** Casual, short.

## Length caps

| Element | Cap |
|---|---|
| Single note | 1 thought, ≤12 words, ≤2 short lines |
| Printed anchor/CTA | ≤8 words |

## QA checklist
- [ ] Note is one thought, handwritten register, fits without shrinking
- [ ] Reads like a person left it, not like a caption
'''

CLASSIFY = '''# Post-it

## Definition

A sticky note with one handwritten thought over an image.

## The things that must all be true

- The note is handwritten
- One thought only

## Quick test

Does it read like a person wrote it?

## Commonly confused with

- caption
- annotation

## Signals

- slight paper shadow
- casual lettering
'''


def png_bytes():
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    row = b'\x00' + b'\xff\x00\x00' * 4
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 4, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(row * 4)) + chunk(b'IEND', b''))


class ParseIndexTests(unittest.TestCase):
    def test_real_lines(self):
        rows = L.parse_index(INDEX)
        self.assertEqual([row['token'] for row in rows], ['post-it', 'annotation', '../../evil'])
        self.assertFalse(rows[0]['emerging'])
        self.assertTrue(rows[0]['what'].startswith('A handwritten'))
        self.assertTrue(rows[1]['emerging'])
        self.assertTrue(rows[1]['what'].startswith('A printed page'))


class FileNameTests(unittest.TestCase):
    def test_video_with_two_formats(self):
        row = L.parse_file_name('b=panera-bread_c=jake-shane_s=evergreen_vf=comment-response_vf=signature-series_ot=none_tag=favorite.mp4')
        self.assertEqual(row['brand'], 'panera-bread')
        self.assertEqual(row['creator'], 'jake-shane')
        self.assertEqual(row['season'], 'evergreen')
        self.assertEqual(row['formats'], ['comment-response', 'signature-series'])
        self.assertEqual(row['offers'], ['none'])
        self.assertTrue(row['favorite'])
        self.assertEqual(row['media'], 'video')
        self.assertTrue(row['url'].startswith(L.CDN))
        self.assertIn('%3D', row['url'])

    def test_image_with_number(self):
        row = L.parse_file_name('b=actandacre_s=bfcm_vf=bento-grid_ot=amount-off_n=2.jpeg')
        self.assertEqual(row['brand'], 'actandacre')
        self.assertIsNone(row['creator'])
        self.assertEqual(row['season'], 'bfcm')
        self.assertEqual(row['formats'], ['bento-grid'])
        self.assertEqual(row['offers'], ['amount-off'])
        self.assertFalse(row['favorite'])
        self.assertEqual(row['media'], 'image')

    def test_without_format_is_none(self):
        self.assertIsNone(L.parse_file_name('b=acme_s=bfcm.jpeg'))


class EntriesTests(unittest.TestCase):
    def test_entries_from_table(self):
        rows = L.parse_entries(FILES_INDEX)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['formats'], ['bento-grid'])


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        self.parsed = L.parse_execute(EXECUTE)

    def test_strongest_and_protect(self):
        self.assertTrue(self.parsed['strongest_for'].startswith('Strongest for reminders/nudges'))
        self.assertNotIn('**', self.parsed['strongest_for'])
        self.assertTrue(self.parsed['protect'].startswith('the note must read like a person'))
        self.assertIn('one thought', self.parsed['protect'])

    def test_anatomy(self):
        self.assertIn('The base image', self.parsed['anatomy'])
        self.assertIn('One thought, handwritten register: a reminder, a tip.', self.parsed['anatomy'])

    def test_rules(self):
        self.assertEqual(self.parsed['rules'][0], 'One thought per note. A note argues one thing; it never lists.')
        self.assertEqual(len(self.parsed['rules']), 2)

    def test_caps_and_qa(self):
        self.assertEqual(self.parsed['caps'], [
            {'element': 'Single note', 'cap': '1 thought, ≤12 words, ≤2 short lines'},
            {'element': 'Printed anchor/CTA', 'cap': '≤8 words'}])
        self.assertEqual(len(self.parsed['qa']), 2)
        self.assertTrue(self.parsed['qa'][0].startswith('Note is one thought'))

    def test_bad_markdown_never_raises(self):
        parsed = L.parse_execute('not markdown at all')
        self.assertEqual(parsed['anatomy'], [])
        self.assertEqual(parsed['caps'], [])


class ClassifyTests(unittest.TestCase):
    def test_sections(self):
        parsed = L.parse_classify(CLASSIFY)
        self.assertIn('sticky note', parsed['definition'])
        self.assertEqual(parsed['must_be_true'], ['The note is handwritten', 'One thought only'])
        self.assertTrue(parsed['quick_test'].startswith('Does it read'))
        self.assertEqual(parsed['confused_with'], ['caption', 'annotation'])
        self.assertEqual(parsed['signals'][0], 'slight paper shadow')


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / 'state'
        self.calls = []

    def fake(self, url):
        self.calls.append(url)
        if url == L.RAW + 'formats/index.md':
            return INDEX
        if url == L.RAW + 'files/_index.md':
            return FILES_INDEX
        if url == L.RAW + 'formats/post-it/execute.md':
            raise L.NotFound('404: ' + url)
        return EXECUTE

    def test_writes_tree_and_missing(self):
        meta = L.sync(self.state, fetch=self.fake)
        root = self.state / 'reference' / 'library'
        self.assertTrue((root / 'index.md').exists())
        self.assertTrue((root / 'files_index.md').exists())
        self.assertTrue((root / 'formats' / 'post-it' / 'classify.md').exists())
        self.assertFalse((root / 'formats' / 'post-it' / 'execute.md').exists())
        self.assertIn(L.RAW + 'formats/post-it/execute.md', meta['missing'])
        self.assertNotIn('../../evil', ' '.join(str(p) for p in root.rglob('*')))
        self.assertEqual(meta['formats'], 2)
        self.assertEqual(meta['entries'], 1)
        self.assertTrue((root / 'meta.json').exists())

    def test_repeat_replaces_files(self):
        L.sync(self.state, fetch=self.fake)
        L.sync(self.state, fetch=self.fake)
        self.assertTrue((self.state / 'reference' / 'library' / 'formats' / 'annotation' / 'classify.md').exists())

    def test_default_fetch_refuses_a_redirect_off_the_repository(self):
        fake = FakeResponse('https://evil.example.com/index.md', b'x')
        with patch.object(L.urllib.request, 'urlopen', return_value=fake):
            with self.assertRaises(ValueError):
                L._http_fetch(L.RAW + 'formats/index.md')

    def test_sync_writes_nothing_when_the_final_url_is_not_allowed(self):
        fake = FakeResponse('https://evil.example.com/index.md', b'x')
        with patch.object(L.urllib.request, 'urlopen', return_value=fake):
            with self.assertRaises(ValueError):
                L.sync(self.state)
        self.assertFalse((self.state / 'reference' / 'library').exists())


class FormatsTests(unittest.TestCase):
    def test_missing_index_raises(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        with self.assertRaisesRegex(ValueError, 'sync first'):
            L.formats(Path(tmp.name))

    def test_fit_from_preset(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        root = L.library_dir(state)
        root.mkdir(parents=True)
        (root / 'index.md').write_text(
            '| [post-it](post-it/) | a note | [c](c) | [e](e) |\n'
            '| [unboxing](unboxing/) | a box | [c](c) | [e](e) |\n'
            '| [news](news/) | the news | [c](c) | [e](e) |\n', encoding='utf-8')
        rows = {row['token']: row for row in L.formats(state)}
        self.assertEqual(rows['post-it']['fit'], 'yes')
        self.assertEqual(rows['unboxing']['fit'], 'no')
        self.assertTrue(rows['unboxing']['why'])
        self.assertEqual(rows['news']['fit'], 'risk')
        table = L.format_table(state)
        self.assertIn('post-it: a note', table)


class RunnethTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pages = self.root / 'pages'
        self.state = self.root / 'state'
        brand = self.pages / 'library' / 'acme'
        brand.mkdir(parents=True)
        (brand / 'index.html').write_text('''<html><head><title>Acme Paid Social Creative Strategy | Motion</title></head>
<body>
<article class="gallery-item">
<img src="https://motionswipefile.blob.core.windows.net/x/pic.png">
<div class="gallery-brand-name">Acme</div>
<div class="gallery-brand-cat">Supplements</div>
<span class="gallery-active-badge">Active</span>
<a class="tag-pill vf" href="#">→ before-and-after</a>
<h2># Ad summary</h2>
<p>Some summary words <a class="tag-pill vf" href="#">→ a tag</a> more here.</p>
</article>
<article class="gallery-item">
<img src="https://motionswipefile.blob.core.windows.net/x/pic.png">
</article>
<article class="gallery-item">
<img src="https://motionswipefile.evil.com/x/pic.png">
</article>
</body></html>''', encoding='utf-8')
        fmt = self.pages / 'library' / 'formats' / 'before-after'
        fmt.mkdir(parents=True)
        (fmt / 'index.html').write_text('''<html><head><title>Before and After Paid Social Creative Strategy | Motion</title></head>
<body>
<div class="gallery-brand-cat">Vitamins</div>
<article class="gallery-item">
<a class="swipe-file-source-link" href="https://motionswipefile.blob.core.windows.net/x/clip.mp4"></a>
</article>
</body></html>''', encoding='utf-8')

    def test_index(self):
        result = L.index_runneth(self.state, self.pages)
        self.assertEqual(result['pages'], 2)
        self.assertEqual(result['ads'], 2)
        self.assertEqual(result['images'], 1)
        self.assertEqual(result['videos'], 1)
        rows = L.runneth_rows(self.state)
        by_media = {row['media']: row for row in rows}
        image = by_media['image']
        self.assertEqual(image['brand'], 'Acme')
        self.assertEqual(image['category'], 'Supplements')
        self.assertTrue(image['active'])
        self.assertEqual(image['tags'], ['before-and-after', 'a tag'])
        self.assertEqual(image['summary'], 'Some summary words more here.')
        video = by_media['video']
        self.assertEqual(video['brand'], 'Before and After')
        self.assertEqual(video['category'], 'Vitamins')
        self.assertGreaterEqual(result['seconds'], 0.0)


class FakeResponse:
    """Minimal urlopen() response for the final-URL checks."""

    def __init__(self, url, data=b''):
        self._url = url
        self._data = data

    def geturl(self):
        return self._url

    def read(self, size=-1):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / 'files'
        self.calls = []

    def test_check_final_url_allows_only_https_on_known_hosts(self):
        self.assertEqual(L._check_final_url('https://cdn.jsdelivr.net/x', L.MEDIA_HOSTS),
                         'https://cdn.jsdelivr.net/x')
        with self.assertRaises(ValueError):
            L._check_final_url('https://evil.example.com/x', L.MEDIA_HOSTS)
        with self.assertRaises(ValueError):
            L._check_final_url('http://cdn.jsdelivr.net/x', L.MEDIA_HOSTS)

    def test_download_writes_nothing_when_the_final_url_is_not_allowed(self):
        fake = FakeResponse('https://evil.example.com/x.png', png_bytes())
        with patch.object(L.urllib.request, 'urlopen', return_value=fake):
            with self.assertRaises(ValueError):
                L.download('https://cdn.jsdelivr.net/x.png', self.folder)
        self.assertFalse((self.folder / 'urls.json').exists())
        self.assertEqual([p for p in self.folder.iterdir() if p.suffix == '.png'], [])

    def test_host_allowlist(self):
        with self.assertRaisesRegex(ValueError, 'host'):
            L.download('https://evil.example.com/x.png', self.folder,
                       fetch_bytes=lambda url: png_bytes())

    def test_signature_check(self):
        with self.assertRaisesRegex(ValueError, 'not a PNG'):
            L.download('https://cdn.jsdelivr.net/x.png', self.folder, fetch_bytes=lambda url: b'nope')

    def test_repeat_returns_same_path(self):
        url = 'https://motionswipefile.blob.core.windows.net/x/pic.png'

        def fetch(url):
            self.calls.append(url)
            return png_bytes()

        first = L.download(url, self.folder, fetch_bytes=fetch)
        self.assertEqual(first.suffix, '.png')
        self.assertTrue(first.is_file())
        second = L.download(url, self.folder, fetch_bytes=fetch)
        self.assertEqual(first, second)
        self.assertEqual(len(self.calls), 1)


class CliSmokeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE / 'tests')
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / 'state'
        root = L.library_dir(self.state)
        (root / 'formats' / 'post-it').mkdir(parents=True)
        (root / 'index.md').write_text('| [post-it](post-it/) | a note | [c](c) | [e](e) |\n', encoding='utf-8')
        (root / 'formats' / 'post-it' / 'execute.md').write_text(EXECUTE, encoding='utf-8')
        (root / 'formats' / 'post-it' / 'classify.md').write_text(CLASSIFY, encoding='utf-8')
        (root / 'files_index.md').write_text(FILES_INDEX, encoding='utf-8')

    def run_cmd(self, **kwargs):
        import argparse
        import contextlib
        import io
        from factory import reference as R
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = R.cmd(argparse.Namespace(state=str(self.state), **kwargs))
        return code, output.getvalue()

    def test_formats_and_format_handlers(self):
        code, text = self.run_cmd(reference_action='formats', fit=None, json=False)
        self.assertEqual(code, 0)
        self.assertIn('post-it', text)
        code, text = self.run_cmd(reference_action='format', token='post-it', json=False)
        self.assertEqual(code, 0)
        self.assertIn('Protect:', text)
        self.assertIn('Examples: 0', text)
        code, text = self.run_cmd(reference_action='formats', fit='no', json=True)
        self.assertEqual(code, 0)

    def test_index_runneth_handler(self):
        pages = Path(self.tmp.name) / 'pages'
        brand = pages / 'library' / 'acme'
        brand.mkdir(parents=True)
        (brand / 'index.html').write_text(
            '<html><head><title>Acme Paid Social Creative Strategy | Motion</title></head><body>'
            '<article class="gallery-item"><img src="https://motionswipefile.blob.core.windows.net/x/p.png">'
            '</article></body></html>', encoding='utf-8')
        code, text = self.run_cmd(reference_action='library', library_action='index-runneth',
                                  pages=str(pages), json=True)
        self.assertEqual(code, 0)
        self.assertIn('"ads": 1', text)


if __name__ == '__main__':
    unittest.main()
