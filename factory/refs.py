"""Local, immutable reference images. Registry writes belong to these commands only."""
from __future__ import annotations
import hashlib
import json
import re
import sys
from pathlib import Path
import media_cache
from core import HERE, now_iso, read_json, state_lock, write_json, unattended
from imagecheck import read_dimensions, verify_image

ROLES = ('layout', 'style', 'identity')
HIGGSFIELD_REFUSAL = 'refs: only the chatgpt route passes reference images (Higgsfield static not wired)'


class RefError(ValueError):
    pass


def registry(root=None):
    return read_json(Path(root or HERE) / 'assets/refs/registry.json', {'items': []})


def record(rid, root=None):
    if not re.fullmatch(r'R\d{3,}', rid):
        raise RefError('refs: invalid id ' + str(rid))
    rec = next((r for r in registry(root)['items'] if r['id'] == rid), None)
    if rec is None:
        raise RefError('refs: unknown id ' + rid)
    return rec


def checked_path(rec, root=None):
    root = Path(root or HERE).resolve()
    path = root / rec['path']
    if not path.resolve().is_relative_to(root / 'assets/refs') or not path.is_file():
        raise RefError('refs: missing or unsafe file ' + rec['id'])
    if media_cache.sha(path) != rec['sha256']:
        raise RefError('refs: sha256 mismatch ' + rec['id'])
    return path


def lesson_origin(file):
    marker='/ai generation/ai-kreativ-challenge/'
    for path in (Path(file).absolute(),Path(file).resolve()):
        text=path.as_posix();pos=text.lower().find(marker)
        if pos>=0:return 'lesson:'+text[pos+len(marker):]
    return None


def add(file, roles, source, note='', root=None, metadata=None):
    root = Path(root or HERE).resolve()
    file = Path(file)
    roles = roles.split(',') if isinstance(roles, str) else list(roles)
    roles = [r.strip() for r in roles]
    if not roles or len(set(roles)) != len(roles) or set(roles) - set(ROLES):
        raise RefError('refs: roles must be distinct layout,style,identity; identity declares a human is pictured')
    if not isinstance(source, str) or not source.strip():
        raise RefError('refs: --source is required')
    if 'identity' in roles and (unattended() or not source.startswith('own:')):
        raise RefError('refs: identity requires own origin and a human decision')
    ext = file.suffix.lower()
    data = media_cache.read(file,media_cache.MAX_IMAGE_BYTES)
    kind = '.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if data.startswith(b'\xff\xd8') else '.webp' if data[:4] == b'RIFF' and data[8:12] == b'WEBP' else None
    dimensions = read_dimensions(data)
    if not kind or not dimensions:
        raise RefError('refs: invalid image header or dimensions; PNG/JPEG/WebP required (a .md reference is not an image)')
    if not verify_image(data)['ok']:
        raise RefError('refs: corrupt image')
    sha = hashlib.sha256(data).hexdigest()
    origins={source:metadata or {}}
    inferred=lesson_origin(file)
    if inferred:origins.setdefault(inferred,{})
    if 'identity' in roles:
        check_file_identity(file, root, dict(source=source, roles_by='human', allowed_roles=roles))
    folder = root / 'assets/refs'
    with state_lock(folder):
        data_registry = registry(root)
        same = next((r for r in data_registry['items'] if r['sha256'] == sha), None)
        if same:
            checked_path(same, root)
            same.setdefault('origins', {}).update(origins)
            if metadata is not None:
                if source == same['source']:
                    same['metadata'] = metadata
            write_json(folder / 'registry.json', data_registry)
            return same
        num = max((int(r['id'][1:]) for r in data_registry['items']), default=0) + 1
        # An orphan from an interrupted add must never be overwritten.
        while list(folder.glob(f'R{num:03d}.*')):
            num += 1
        rid = f'R{num:03d}'
        path = folder / (rid + kind)
        path.write_bytes(data)
        rec = dict(id=rid, path=path.relative_to(root).as_posix(), sha256=sha,
                   width=dimensions[0], height=dimensions[1], allowed_roles=roles,
                   source=source, origins=origins, note=note, added_at=now_iso())
        if 'identity' in roles:
            rec.update(roles_by='human', roles_at=now_iso())
        if kind != ('.jpg' if ext == '.jpeg' else ext):
            rec['declared_ext'] = ext
        if metadata is not None:
            rec.update(metadata=metadata)
        data_registry['items'].append(rec)
        write_json(folder / 'registry.json', data_registry)
    return rec


def check_identity(rec, role):
    origins = set(rec.get('origins', {})) | {rec.get('source', '')}
    if role == 'identity' and (rec.get('roles_by') != 'human' or
                               not any(s.startswith('own:') for s in origins) or
                               any(s.startswith(('competitor:', 'lesson:')) for s in origins)):
        raise RefError('refs: identity requires own origin and roles_by=human; competitor identity forbidden')


def check_file_identity(file, root=None, declaration=None):
    """An alias or copied file cannot erase lesson provenance; own identity needs a human record."""
    path = Path(file)
    if lesson_origin(path):
        raise RefError('refs: lesson identity forbidden')
    sha = media_cache.sha(path)
    records = [r for r in registry(root)['items'] if r['sha256'] == sha]
    for rec in records:
        origins = set(rec.get('origins', {})) | {rec.get('source', '')}
        if any(s.startswith(('lesson:', 'competitor:')) for s in origins):
            raise RefError('refs: lesson/competitor identity forbidden by content hash')
    candidates = records + ([declaration] if declaration else [])
    for rec in candidates:
        if 'identity' in rec.get('allowed_roles', []):
            check_identity(rec, 'identity')
            return
    raise RefError('refs: identity requires registered own origin and a human decision')


def persona_refs(presets, persona, current):
    rid = presets.get('personas', {}).get(persona, {}).get('from_ref')
    if not rid: return current
    identity = resolve([rid + ':identity'])
    existing = [r for r in current if r['role'] == 'identity']
    if existing and existing != identity: raise RefError('refs: persona conflicts with explicit identity')
    result = current if existing else current + identity
    if len(result) > 3: raise RefError('refs: persona identity exceeds maximum 3 references')
    return result


def resolve(values=(), grid=None, presets=None, root=None):
    values = list(values or [])
    if len(values) + bool(grid) > 3:
        raise RefError('refs: maximum 3 reference images')
    refs = []
    for value in values:
        rid, sep, role = value.partition(':')
        rec = record(rid, root)
        role = role if sep else rec['allowed_roles'][0]
        if role not in rec['allowed_roles']:
            raise RefError(f'refs: {rid} role {role!r} outside allowed_roles')
        check_identity(rec, role)
        checked_path(rec, root)
        if role == 'identity': check_file_identity(checked_path(rec, root), root)
        refs.append(dict(id=rid, role=role, path=rec['path'], sha256=rec['sha256']))
    if grid:
        g = next((g for g in presets['grids']['grids'] if g['id'] == grid), None)
        if not g:
            raise RefError('refs: unknown grid ' + grid)
        path = Path(root or HERE) / g['reference']
        if path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp'):
            raise RefError(f'refs: grid {grid} reference {g["reference"]} is not an image (a .md reference is not an image)')
        if not path.is_file():
            raise RefError(f'refs: grid {grid} reference image is missing: {g["reference"]}')
        rec = add(path, ['style'], 'grids.json: ' + grid, root=root)
        if 'style' not in rec['allowed_roles']:
            raise RefError('refs: existing grid image does not allow style')
        refs.append(dict(id=rec['id'], role='style', path=rec['path'], sha256=rec['sha256']))
    return refs


def verify_refs(refs, root=None):
    if not isinstance(refs, list) or len(refs) > 3:
        raise RefError('refs: maximum 3 reference images')
    paths = []
    for ref in refs:
        rec = record(ref['id'], root)
        if ref.get('role') not in rec['allowed_roles']:
            raise RefError('refs: role outside allowed_roles: ' + rec['id'])
        check_identity(rec, ref.get('role'))
        if ref.get('role') == 'identity': check_file_identity(checked_path(rec, root), root)
        if any(ref.get(k) != rec[k] for k in ('path', 'sha256')):
            raise RefError('refs: registry mismatch ' + rec['id'])
        paths.append(checked_path(rec, root))
    return paths


def capabilities():
    return dict(max_images=3, roles=list(ROLES), items=registry()['items'],
                identity='Human declaration: use identity only for an image containing a person')


def set_roles(rid, roles, root=None):
    if unattended():
        raise RefError('refs: roles require a human decision; unattended refused')
    roles = roles.split(',') if isinstance(roles, str) else list(roles)
    if not roles or len(set(roles)) != len(roles) or set(roles) - set(ROLES):
        raise RefError('refs: roles must be distinct layout,style,identity')
    folder = Path(root or HERE) / 'assets/refs'
    with state_lock(folder):
        data = registry(root)
        rec = next((r for r in data['items'] if r['id'] == rid), None)
        if rec is None:
            raise RefError('refs: unknown id ' + rid)
        checked_path(rec, root)
        if 'identity' in roles:
            check_identity(dict(rec, roles_by='human'), 'identity')
        rec.update(allowed_roles=roles, roles_by='human', roles_at=now_iso())
        write_json(folder / 'registry.json', data)
    return rec


def register(sp):
    p = sp.add_parser('refs', help='register and verify local reference images')
    actions = p.add_subparsers(dest='refs_action', required=True)
    a = actions.add_parser('add', help='copy a PNG/JPEG/WebP into the reference registry')
    a.add_argument('file', help='local image path')
    a.add_argument('--roles', required=True, help='ordered layout,style,identity; identity declares a person is pictured')
    a.add_argument('--source', required=True, help='image origin')
    a.add_argument('--note', default='', help='human reference note')
    a = actions.add_parser('list', help='list registered references')
    a.add_argument('--json', action='store_true', help='print structured JSON')
    a = actions.add_parser('show', help='show a reference record')
    a.add_argument('id', help='registered reference ID, e.g. R001')
    a = actions.add_parser('set-roles', help='human declaration of allowed reference roles')
    a.add_argument('id', help='reference ID')
    a.add_argument('roles', help='comma-separated layout,style,identity; identity requires a human decision')
    actions.add_parser('verify', help='verify all registered files and hashes')
    a = actions.add_parser('import-lessons', help='import lesson examples as layout/style, never identity')
    a.add_argument('--dry', action='store_true', help='list lesson examples without writing')
    p.set_defaults(fn=cmd_refs)


def cmd_refs(a):
    try:
        if a.refs_action == 'import-lessons':
            from lessons_static import import_lessons
            data = import_lessons(dry=a.dry)
        elif a.refs_action == 'add':
            data = add(a.file, a.roles, a.source, a.note)
        elif a.refs_action == 'show':
            data = record(a.id)
        elif a.refs_action == 'list':
            data = registry()['items']
        elif a.refs_action == 'set-roles':
            data = set_roles(a.id, a.roles)
        else:
            errors = []
            for rec in registry()['items']:
                try:
                    checked_path(rec)
                except (ValueError, OSError) as exc:
                    errors.append(str(exc))
            print(json.dumps(dict(ok=not errors, errors=errors), ensure_ascii=False))
            return 3 if errors else 0
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 3
