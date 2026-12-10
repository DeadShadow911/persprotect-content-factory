"""Read-only production rhythm for CP/learn: a finished test pack Tue and Fri."""
from datetime import datetime, date, time, timedelta, timezone
import json
from pathlib import Path
import sys
from core import read_json, write_json, state_lock, load_registry, now_iso

TZ = timezone(timedelta(hours=3), 'Europe/Minsk')
WEEKDAYS = (1, 4)


def schedule():
    return dict(label='Тестовый пак: вторник и пятница', weekdays=list(WEEKDAYS),
                timezone='Europe/Minsk', utc_offset='+03:00', window='00:00–24:00',
                status_command='python factory.py cadence status', automatic_actions=False)


def instant(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError('cadence timestamps must include a timezone')
    return result.astimezone(TZ)


def record_completion(batch, bdir, rows, skipped, mode):
    """Retain the first full export of these bytes; re-export is not new production."""
    from lesson_models import sha, digest
    required = {i['id']+'.png' for i in batch['items']}
    if mode != 'ready' or skipped or not required or not required <= {r['file'] for r in rows}:
        return
    files = {r['file']:sha(r['src']) for r in rows}
    if any(sha(Path(bdir)/'export'/name) != value for name,value in files.items()):
        raise ValueError('export changed before cadence completion')
    signature = digest(files)
    path = Path(bdir)/'production-completions.json'
    with state_lock(Path(bdir)):
        records = read_json(path, [])
        if not isinstance(records, list):raise ValueError('invalid production completion history')
        if not any(r.get('content_sha256') == signature for r in records):
            records.append(dict(batch_id=batch['batch_id'], completed_at=now_iso(), files=files, content_sha256=signature))
            write_json(path, records)


def completions(out, state):
    """A plan or partial/technical export is not a finished pack."""
    from export import select
    from lesson_models import sha
    registry = load_registry(Path(state))
    done, invalid = [], []
    for manifest in sorted(Path(out).glob('*/export/manifest.json')):
        bdir = manifest.parent.parent
        try:
            data = read_json(manifest); batch = read_json(bdir/'batch.json')
            if not isinstance(data, dict) or not isinstance(batch, dict):
                raise ValueError('invalid export/plan JSON')
            if data.get('mode') != 'ready' or data.get('batch_id') != batch['batch_id']:
                continue
            rows, skipped = select(batch, registry, bdir, 'ready')
            names = {i['id']+'.png' for i in batch['items']}
            exported = {r['file'] for r in rows}
            if not names or skipped or not names <= exported or {r['file'] for r in data['files']} != exported:
                continue
            if any(sha(manifest.parent/r['file']) != sha(r['src']) for r in rows):
                continue
            files = {r['file']:sha(r['src']) for r in rows}
            history = read_json(bdir/'production-completions.json', None)
            if history is None:  # Historical exports remain readable without a migration/write.
                done.append(dict(batch=batch['batch_id'], at=instant(data['exported_at'])))
            else:
                from lesson_models import digest
                if not isinstance(history, list):raise ValueError('invalid production completion history')
                for event in history:
                    if event['batch_id'] == batch['batch_id'] and event['files'] == files and event['content_sha256'] == digest(files):
                        done.append(dict(batch=batch['batch_id'], at=instant(event['completed_at'])))
        except (OSError, ValueError, KeyError, TypeError):
            invalid.append(bdir.name)
    return done, invalid


def status(out, state, since=None, at=None):
    current = instant(at or now_iso())
    start = date.fromisoformat(since) if since else current.date()-timedelta(days=current.weekday())
    if start > current.date() or (current.date()-start).days > 366:
        raise ValueError('cadence since must be within the previous 366 days')
    done, invalid = completions(out, state)
    windows = []
    for offset in range((current.date()-start).days+1):
        day = start+timedelta(days=offset)
        if day.weekday() not in WEEKDAYS:
            continue
        begin = datetime.combine(day, time.min, TZ); end = begin+timedelta(days=1)
        batches = sorted({r['batch'] for r in done if begin <= r['at'] < end and r['at'] <= current})
        windows.append(dict(date=day.isoformat(), start=begin.isoformat(), end=end.isoformat(), batches=batches,
                            status='сделано' if batches else 'пропущено' if current >= end else 'открыто'))
    missed = [r['date'] for r in windows if r['status'] == 'пропущено']
    rhythm = schedule()
    return dict(schedule=rhythm['label']+', '+rhythm['window']+' '+rhythm['timezone']+' (UTC'+rhythm['utc_offset']+')',
                checked_at=current.isoformat(), windows=windows, invalid_exports=invalid,
                reminder=('Hermes: пропущен тестовый пак за '+', '.join(missed)+'. Подготовьте и согласуйте следующий пак.' if missed else ''),
                automatic_actions=False)


def cmd(a):
    try:
        print(json.dumps(status(a.out, a.state, a.since, a.at), ensure_ascii=False, indent=2)); return 0
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr); return 3


def register(sp, common):
    p = sp.add_parser('cadence', help='read-only Tuesday/Friday CP production rhythm')
    sub = p.add_subparsers(dest='action', required=True)
    p = sub.add_parser('status', help='completed, open and missed production windows; reminder text only')
    common(p); p.set_defaults(fn=cmd)
    p.add_argument('--since', help='first date YYYY-MM-DD (default current Monday; at most 366 days back)')
    p.add_argument('--at', help='audit timestamp with timezone (default current Minsk time)')
