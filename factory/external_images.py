"""Human-operated external generation: offline prompt export and PNG intake."""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import uuid
from core import read_json, write_json, state_lock, load_registry, now_iso
from lesson_models import sha, digest


def generator_name(value):
    if not isinstance(value, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', value):
        raise ValueError('generator must be a lowercase identifier')
    return value


def export_prompt(item, target):
    from provider_request import static_prompt
    from copy_bank import allowed_copy
    from prompt_builder import load_presets, build_concept_prompt
    from hero_staging import require_clean
    target = generator_name(target)
    item = deepcopy(item)
    for key in ('copy_approval', 'source', 'request_review'):
        item.pop(key, None)  # External copy is bank-only, including derived bank fragments.
    if item.get('refs') or item.get('brand') == 'on' or item.get('effective_snapshot', {}).get('brand') == 'on':
        raise ValueError('external prompt needs brand=off and no attached references; select a no-refs plan')
    if item.get('method') == 'compose' or item.get('effective_snapshot', {}).get('edit_prompt'):
        raise ValueError('external export needs a complete bank-authored static plan')
    allowed_copy(item)
    require_clean(item.get('copy', {}))
    if not static_prompt(item):
        raise ValueError('external prompt requires an authored static plan')
    if item['prompt'] != build_concept_prompt(load_presets(), item['effective_snapshot']):
        raise ValueError('source prompt differs from its compiler')
    prompt = item['prompt']
    if target == 'midjourney':
        prompt += ' --ar '+item['ratio']+' --style raw'
    result = dict(version=1, target=target, item=item, prompt=prompt,
                  prompt_sha256=digest(prompt), operation='human_external_generation')
    result['document_sha256'] = digest(result)
    return result


def validate_document(doc, generator):
    if not isinstance(doc, dict) or not isinstance(doc.get('item'), dict):
        raise ValueError('external prompt JSON with a planned item is required')
    expected = export_prompt(doc['item'], generator)
    if doc != expected:
        raise ValueError('external prompt document changed or belongs to another generator; export again')
    return expected


def strict_ocr(item, file):
    import textcheck
    from hero_staging import require_clean
    lines = textcheck.ocr(file)
    if not isinstance(lines, list) or any(not isinstance(line, str) for line in lines):
        raise ValueError('external OCR unavailable; image remains unimported')
    require_clean(lines)
    if not textcheck.exact_text(textcheck.expected_strings(item), lines):
        raise ValueError('external OCR text differs from the exact bank copy (including extra text)')
    from production import visible_policy_version
    return dict(status='pass', issues=[], ocr_lines=lines, engine=textcheck.ENGINE,
                checked_at=now_iso(), visible_policy_version=visible_policy_version(),
                external_exact=True, image_sha256=sha(file))


def import_external(file, generator, prompt_file, out, state):
    from imagecheck import verify_image, read_dimensions
    from lessons_static import save_items
    from outputs import cmd_ingest, _regenerate
    import jobs
    generator = generator_name(generator)
    file, prompt_file, out, state = map(Path, (file, prompt_file, out, state))
    doc = validate_document(read_json(prompt_file), generator)
    verified = verify_image(file)
    if not verified['ok'] or verified['check'] != 'png-full':
        raise ValueError('external import requires a fully verified PNG; save the generator image as PNG')
    item = deepcopy(doc['item'])
    w, h = read_dimensions(file); rw, rh = map(int, item['ratio'].split(':'))
    if abs(w/h-rw/rh) > 0.01:
        raise ValueError('external image ratio differs from the prompt')
    image_sha = sha(file)
    checked = strict_ocr(item, file)
    origin = dict(source='external:'+generator, sha256=image_sha, prompt_sha256=doc['prompt_sha256'],
                  prompt_document_sha256=doc['document_sha256'], imported_at=now_iso(),
                  original_file=file.name, identity='requires_own_human_decision')
    item.update(model='external:'+generator, prompt=doc['prompt'], origin=origin,
                kind='external_image', est_credits=0, generation_cost=None, refs=[])
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != image_sha or checked['image_sha256'] != image_sha:
        raise ValueError('external pixels changed during intake')
    batch = save_items([item], out, state, 'external_import')
    bdir = out/batch['batch_id']; item = batch['items'][0]
    dest = bdir/'img'/(item['id']+'.png'); dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    write_json(bdir/'external-prompt.json', doc)
    job_id = str(uuid.uuid4())  # Local intake identity, never a provider job.
    row = dict(index=0, job_id=job_id, status='completed', url='external://'+generator+'/'+image_sha,
               native_path=dest.relative_to(bdir).as_posix(), native_sha256=image_sha)
    journal = jobs.load_jobs(bdir, batch)
    _, attempt = jobs.register_attempt(journal, [0], jobs.evidence_map(batch, {}, None))
    jobs.merge_rows(journal, [row], {0}, for_attempt=attempt)
    journal['jobs']['0'].update(native_path=row['native_path'], native_sha256=image_sha, origin=origin,
                               operation='local_import')
    jobs.save_jobs(bdir, journal, {0}); write_json(bdir/'results.json', [row])
    args = argparse.Namespace(batch=str(bdir), results=None, state=str(state), out=str(out), no_download=True)
    if cmd_ingest(args):
        raise ValueError('external ingest failed')
    with state_lock(state):
        registry = load_registry(state)
        registry['items'][item['id']]['text_check'] = checked
        write_json(state/'registry.json', registry)
    _regenerate(args, bdir)
    return batch


def check_record(rec, bdir):
    """Recheck origin, prompt and OCR binding for QA, verdicts and exports."""
    from textcheck import exact_text, expected_strings
    origin = rec['origin']; generator = generator_name(origin['source'].removeprefix('external:'))
    doc = validate_document(read_json(Path(bdir)/'external-prompt.json'), generator)
    path = Path(bdir)/(rec.get('local_path') or '')
    checked = rec.get('text_check') or {}
    if (not path.resolve().is_relative_to(Path(bdir).resolve()) or not path.is_file()
            or sha(path) != origin['sha256'] or checked.get('image_sha256') != origin['sha256']
            or not checked.get('external_exact') or checked.get('status') != 'pass'
            or not exact_text(expected_strings(doc['item']), checked.get('ocr_lines', []))
            or doc['prompt_sha256'] != origin['prompt_sha256']
            or doc['document_sha256'] != origin['prompt_document_sha256']
            or rec['prompt'] != doc['prompt'] or rec['copy'] != doc['item']['copy']
            or rec['ratio'] != doc['item']['ratio'] or rec['model'] != 'external:'+generator):
        raise ValueError('external origin/OCR/prompt/image binding changed')
    return origin


def cmd(a):
    try:
        if a.cmd == 'import-external':
            result = import_external(a.file, a.generator, a.prompt_file, a.out, a.state)
        else:
            if Path(a.save).suffix.lower() != '.json' or a.index < 0:
                raise ValueError('prompt export needs a .json destination and a non-negative index')
            item = read_json(Path(a.batch)/'batch.json')['items'][a.index]
            result = export_prompt(item, a.target)
            write_json(Path(a.save), result)
            Path(a.save).with_suffix('.txt').write_text(result['prompt'], encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0
    except (ValueError, OSError, KeyError, IndexError, TypeError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr); return 3


def register(sp, common):
    p = sp.add_parser('import-external', help='import a human-generated PNG through exact OCR, gallery and human verdict')
    common(p); p.set_defaults(fn=cmd)
    p.add_argument('--file', required=True, help='local PNG generated by a human')
    p.add_argument('--generator', required=True, help='midjourney, krea, reve or another lowercase generator name')
    p.add_argument('--prompt-file', required=True, help='factory-exported prompt JSON with copy and provenance')
    p = sp.add_parser('prompt', help='offline prompt handoff'); sub = p.add_subparsers(dest='action', required=True)
    p = sub.add_parser('export', help='compile a prompt for manual external generation')
    common(p); p.set_defaults(fn=cmd)
    p.add_argument('--batch', required=True, help='static plan directory (from plan or concept)')
    p.add_argument('--index', type=int, default=0, help='static plan item index')
    p.add_argument('--target', required=True, help='generator; midjourney adds --ar and --style raw')
    p.add_argument('--save', required=True, help='output prompt JSON plus adjacent TXT for the human')
