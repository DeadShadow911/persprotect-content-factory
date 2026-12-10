"""Advisory perceptual diagnostics; never mutate QA or readiness."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from core import _batch, load_registry, read_json, write_json, state_lock

ALGORITHM = 'dhash-gray-9x8-ffmpeg-bilinear-v1'
THRESHOLD = 6

def dhash(pixels):
    if len(pixels) != 72:
        raise ValueError('dHash expects 9×8 grayscale bytes')
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (pixels[y*9+x] > pixels[y*9+x+1])
    return f'{bits:016x}'

def image_hash(path, cache, ffmpeg):
    sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    key = ALGORITHM + ':' + sha
    if key not in cache:
        r = subprocess.run([ffmpeg,'-v','error','-nostdin','-i',str(path),'-vf','scale=9:8:flags=bilinear,format=gray','-frames:v','1','-f','rawvideo','pipe:1'],
                           stdin=subprocess.DEVNULL,capture_output=True,timeout=30,check=True)
        cache[key] = dhash(r.stdout)
    return cache[key]

def inspect(bdir, state, against=200):
    from anim import ensure_ffmpeg
    ensure_ffmpeg()
    ffmpeg = shutil.which('ffmpeg')
    bdir, state = Path(bdir), Path(state)
    batch = _batch(type('Args',(),{'batch':str(bdir)})())
    warnings = {it['id']: {'status':'unchecked','reason':'ffmpeg unavailable'} for it in batch['items']}
    if ffmpeg:
        from outputs import _inside
        registry = load_registry(state)['items']
        cache_file = state/'visual_hashes.json'
        cache = read_json(cache_file,{})
        current = []
        for it in batch['items']:
            rec = registry.get(it['id'],{})
            path = bdir/(rec.get('local_path') or f'img/{it["id"]}.png')
            if _inside(path,bdir) and path.is_file() and path.suffix.lower()=='.png':
                current.append((it['id'],path))
        prior = []
        for row in reversed(list(registry.values())):
            if len(prior) >= against:
                break
            bid = row.get('batch_id','')
            if row.get('id') in {i['id'] for i in batch['items']} or Path(bid).name != bid:
                continue
            root = bdir.parent/bid
            path = root/(row.get('local_path') or '')
            if _inside(path,root) and path.is_file() and path.suffix.lower()=='.png':
                prior.append((row.get('id'),path))
        hashed = {}
        for iid,path in current+prior:
            try:
                hashed[iid] = image_hash(path,cache,ffmpeg)
            except (OSError,ValueError,subprocess.SubprocessError) as exc:
                if iid in warnings:
                    warnings[iid] = dict(status='unchecked',reason=str(exc))
        for iid,_ in current:
            if iid in hashed:
                matches = [dict(id=other,distance=(int(hashed[iid],16)^int(h,16)).bit_count()) for other,h in hashed.items()
                           if other != iid and (int(hashed[iid],16)^int(h,16)).bit_count() <= THRESHOLD]
                warnings[iid] = dict(status='checked',algorithm=ALGORITHM,matches=matches,warning='near_duplicate' if matches else None)
        with state_lock(state):
            existing = read_json(cache_file,{})
            existing.update(cache)
            write_json(cache_file,existing)
    with state_lock(bdir):
        batch = read_json(bdir/'batch.json')
        batch['visual_warnings'] = warnings
        write_json(bdir/'batch.json',batch)
    return dict(batch_id=batch['batch_id'],visual_warnings=warnings,note='dHash — диагностика для просмотра, не доказательство разнообразия')

def cmd_dupes(a):
    try:
        if a.against_registry < 0:
            raise ValueError('--against-registry >= 0')
        data = inspect(a.batch,a.state,a.against_registry)
        if a.json:
            print(json.dumps(data,ensure_ascii=False,indent=1))
        else:
            for iid,w in data['visual_warnings'].items():
                print(f"{iid}: {w['status']} · {w.get('warning') or w.get('reason') or 'совпадений нет'}")
        return 0
    except (OSError,ValueError) as exc:
        print(str(exc),file=sys.stderr); return 4
