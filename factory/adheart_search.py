"""Поиск в AdHeart по сайтам рекламодателей: сохраняет объявления в папку, в базу AdRadar не пишет.

Каждый новый поиск расходует сутки AdHeart, поэтому команда требует --confirm-searches N и не ходит за уже сохранённым.
Запускается через Python проекта AdRadar: там есть браузерный модуль. Нужно открытое окно входа: python -m adradar adheart-login.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ADRADAR = ROOT.parents[1] / 'adradar'
RESERVE = 50
PAGES = 3
PAUSE = 30


def pending(domains, out, niche):
    """Сайты, по которым в папке ещё нет сохранённого поиска."""
    return [d for d in domains if not (Path(out) / f'{niche}__{d}.json').exists()]


def worker(out, niche, domains):
    """Выполняется внутри Python проекта AdRadar."""
    sys.path.insert(0, str(ADRADAR))
    from adradar.collectors import adheart
    out = Path(out)
    with adheart.Session(adheart.profile_dir()) as session:
        session.log = print
        quota = session.quota()
        print('поисков осталось', quota, flush=True)
        if not quota or quota[0] - len(domains) < RESERVE:
            raise SystemExit(f'мало поисков: {quota}, запас {RESERVE}')
        for n, domain in enumerate(domains, 1):
            try:
                answers = session.search(domain, PAGES, lambda: time.sleep(4))
            except Exception as exc:  # noqa: BLE001 - сайт пропускаем, повтор не делаем: поиск мог списаться
                print(domain, 'ошибка, поиск мог списаться:', str(exc)[:150], flush=True)
                continue
            ads, total = [], None
            for answer in answers:
                got, found, _ = adheart.parse_search(answer)
                ads += got
                total = total if total is not None else found
            (out / f'{niche}__{domain}.json').write_text(json.dumps(dict(niche=niche, domain=domain, total=total, ads=ads), ensure_ascii=False, default=str), encoding='utf-8')
            print(n, domain, 'всего', total, 'сохранено', len(ads), flush=True)
            if n < len(domains):
                time.sleep(PAUSE)
        print('поисков после', session.quota(), flush=True)


def cmd_search(a):
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    todo = pending(a.domains, out, a.niche)
    if not todo:
        print('Всё уже сохранено, поиски не нужны.')
        return 0
    if len(todo) > a.confirm_searches:
        print(f'Нужно поисков: {len(todo)}, разрешено --confirm-searches {a.confirm_searches}. Ничего не запущено.')
        return 2
    python = ADRADAR / '.venv' / 'Scripts' / 'python.exe'
    return subprocess.run([str(python), str(Path(__file__).resolve()), '--worker', str(out), a.niche, *todo], cwd=str(ADRADAR)).returncode


def register(actions):
    p = actions.add_parser('adheart-search', help='search AdHeart by advertiser sites and save the ads to a folder; each new search needs --confirm-searches')
    p.add_argument('domains', nargs='+', help='advertiser sites, for example hims.com')
    p.add_argument('--niche', default='other', help='niche name used in the saved file name')
    p.add_argument('--out', required=True, help='folder for saved searches')
    p.add_argument('--confirm-searches', type=int, required=True, help='how many new paid searches Max allowed')
    p.set_defaults(fn=cmd_search)


if __name__ == '__main__' and len(sys.argv) > 3 and sys.argv[1] == '--worker':
    sys.stdout.reconfigure(encoding='utf-8')
    worker(sys.argv[2], sys.argv[3], sys.argv[4:])
