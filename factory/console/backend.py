"""Transport adapter. No registry/journal writes, text generation or pricing rules."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading

HERE = Path(__file__).resolve().parents[1]


class Refused(ValueError):
    pass


@dataclass
class Result:
    code: int
    data: object = None
    stdout: str = ''
    stderr: str = ''


class CommandError(Refused):
    def __init__(self, result):
        self.result = result
        super().__init__(result.stderr.strip() or result.stdout.strip() or f'Команда завершилась: {result.code}')


class Runner:
    def __init__(self, root):
        self.root = Path(root)

    def __call__(self, script, argv):
        # argv is constructed solely by Backend. No shell, user executable, env or cwd.
        completed = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(self.root / script), *argv],
                                   cwd=self.root, capture_output=True, encoding='utf-8', errors='replace')
        try:
            data = json.loads(completed.stdout)
        except ValueError:
            data = None
        return Result(completed.returncode, data, completed.stdout, completed.stderr)


# Accepted fields, not CLI flags. Unknown fields fail closed, including path overrides.
FIELDS = {
    'new': {'media', 'basis', 'answers', 'like', 'mode'}, 'list': set(),
    'next': {'order'}, 'options': {'order', 'key'}, 'set': {'order', 'answers'},
    'card': {'order'}, 'card_text': {'order'}, 'order': {'order'},
    'approve_card': {'order', 'version', 'card_sha256', 'evidence'},
    'approve_pack': {'order', 'version', 'card_sha256', 'evidence'},
    'plan': {'order', 'stage'}, 'render': {'order'},
    'attach': {'order', 'file', 'variant'}, 'preview': {'order', 'stage'},
    'review': {'order', 'verdict', 'stage', 'reason', 'version', 'file', 'files', 'sha256'},
    'hooks': {'angle', 'awareness'}, 'draft_hook': {'text', 'angle'},
    'approve_hook': {'id', 'text', 'evidence'}, 'recipes': set(), 'learn_next': set(),
    'formats_next': set(), 'formats_list': set(), 'gallery': {'order'},
    'status': {'order', 'stage'}, 'offer': {'order', 'stage'},
    'generate': {'order', 'stage', 'offer_id'},
}


def text(value, name, required=True):
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > 12000 or '\0' in value:
        raise Refused(f'Нужно текстовое поле: {name}')
    return value


def viewed_version(value):
    if type(value) is not int or value < 1:
        raise Refused('Нужна версия показанного заказа')
    return str(value)


def viewed_sha(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise Refused('Нужен SHA-256 показанного результата')
    return value


class Backend:
    def __init__(self, root=HERE, runner=None):
        self.root = Path(root).resolve()
        for name in ('out', 'out-studio', 'out-vif', 'state', 'state-vif', 'presets'):
            if not (self.root / name).resolve().is_relative_to(self.root):
                raise Refused('Каталог завода перенаправлен за пределы root: ' + name)
        self.runner = runner or Runner(self.root)
        self.lock = threading.RLock()
        self.tasks = {}
        self.active = {}  # generation batches stay blocked; local renders are held only while running
        self.offers = {}

    def call(self, argv, script='factory.py', raw=False):
        result = self.runner(script, argv)
        if result.code and not raw:
            raise CommandError(result)
        return result if raw else result.data if result.data is not None else {'text': result.stdout}

    def studio(self, action, *argv, raw=False):
        return self.call(['studio', action, *argv, '--out', str(self.root / 'out'), '--state', str(self.root / 'state'),
                          '--orders', str(self.root / 'out-studio'), '--vif-out', str(self.root / 'out-vif'),
                          '--vif-state', str(self.root / 'state-vif'), '--json'], raw=raw)

    def order(self, oid):
        import studio
        oid = text(oid, 'order')
        if not re.fullmatch(r'STU-\d{8}-\d+', oid):
            raise Refused('Некорректный ID заказа')
        folder = self.root / 'out-studio'
        path = studio.order_path(folder, oid)
        if not path.resolve().is_relative_to(folder.resolve()) or not folder.resolve().is_relative_to(self.root):
            raise Refused('Заказ вне разрешённой папки')
        return studio.load_order(folder, oid)

    def media_path(self, name):
        name = text(name, 'file').replace('\\', '/')
        if ':' in name or name.startswith('/') or any(p in ('', '.', '..') for p in name.split('/')):
            raise Refused('Путь вне разрешённых каталогов')
        parts = name.split('/')
        if len(parts) < 2 or not re.fullmatch(r'out(?:[-_a-zA-Z0-9]*)', parts[0]):
            raise Refused('Разрешены только factory/out*')
        allowed = self.root / parts[0]
        path = self.root.joinpath(*parts)
        canonical = path.resolve()
        # The output root must be a real directory, not an out-* alias authorizing assets/presets/root.
        if (allowed.resolve() != allowed or not canonical.is_relative_to(allowed)
                or path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp', '.mp4')
                or canonical.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp', '.mp4')):
            raise Refused('Небезопасный путь или тип файла')
        if not path.is_file():
            raise Refused('Файл не найден')
        return canonical

    def run_info(self, oid, stage):
        if stage not in ('sample', 'pack'):
            raise Refused('Этап: sample или pack')
        order = self.order(oid)
        run = (order.get('runs') or {}).get(stage)
        if not run:
            raise Refused('Сначала подготовьте образец или пак')
        batch = text(run.get('batch'), 'batch')
        if not re.fullmatch(r'[A-Za-z0-9_.-]+', batch) or batch in ('.', '..'):
            raise Refused('Некорректный batch')
        base = self.root / 'out-vif' / 'video' if run.get('route') == 'vif' else self.root / 'out'
        folder = base / batch
        if not folder.resolve().is_relative_to(base.resolve()) or not base.resolve().is_relative_to(self.root):
            raise Refused('Батч вне разрешённой папки')
        return order, run, folder

    def status(self, oid, stage):
        _, run, folder = self.run_info(oid, stage)
        if run.get('route') == 'vif':
            # Video planners nest batches beneath out-vif/video.
            return self.call(['status', '--batch', str(folder), '--state', str(self.root / 'state-vif'), '--json'], script='vif.py')
        return self.call(['status', '--batch', str(folder), '--state', str(self.root / 'state'), '--json'])

    def execution(self, oid, stage):
        """Validate via studio gates and extract exactly its executor command (paths may contain spaces)."""
        import studio as S
        order, run, folder = self.run_info(oid, stage)
        ctx = S.Ctx(order, self.root / 'out', self.root / 'state', self.root / 'out-studio')
        ctx.vif_out, ctx.vif_state = self.root / 'out-vif', self.root / 'state-vif'
        label = S.execution_button(ctx, stage)
        # Never execute label text. Only this exact, anchored factory-generated shape is accepted.
        command = label.split('→')[-1].strip()
        command = re.sub(r'^python(?: -B)?(?: -X utf8)? (?:factory/)?factory\.py ', '', command)
        match = re.fullmatch(r'gen --batch (.+?)(?: --state (.+?))? (--confirm-images|--confirm-credits) (\d+)(?: --parallel ([1234]))?', command)
        if not match or Path(match[1]).resolve() != folder.resolve():
            raise Refused('Нет разрешённой команды генерации от студии; проверьте status')
        if match[2] and Path(match[2]).resolve() != self.root / 'state':
            raise Refused('Студия указала другое состояние')
        argv = ['gen', '--batch', str(folder), match[3], match[4]]
        if match[5]:
            argv += ['--parallel', match[5]]
        argv += ['--state', str(self.root / 'state')]
        return label.split('→')[0].strip(), argv, str(folder)

    def offer(self, oid, stage):
        status = self.status(oid, stage)
        _, _, folder = self.run_info(oid, stage)
        active = self.active.get(str(folder))
        if active or (isinstance(status, dict) and (status.get('unknown') or status.get('waiting') or status.get('blocked') or status.get('all_terminal'))):
            return dict(blocked=True, label='status', status=status, task=active)
        label, argv, batch = self.execution(oid, stage)
        ident = secrets.token_urlsafe(24)
        self.offers[ident] = (oid, stage, label, argv, batch)
        return dict(blocked=False, label=label, offer_id=ident, status=status)

    def task(self, ident):
        with self.lock:
            if ident not in self.tasks:
                raise Refused('Задача не найдена')
            return dict(self.tasks[ident])

    def background(self, key, work, *, retry_finished=False):
        if key in self.active:
            return self.task(self.active[key])
        ident = secrets.token_urlsafe(18)
        self.tasks[ident] = dict(id=ident, state='running')
        self.active[key] = ident

        def execute():
            try:
                result = work()
                update = dict(state='finished', result=result)
            except BaseException as exc:
                # A lost subprocess/result is not evidence that no send took place.
                update = dict(state='unknown', error=str(exc), next='status')
            with self.lock:
                self.tasks[ident].update(update)
                if retry_finished:
                    self.active.pop(key, None)
        threading.Thread(target=execute, daemon=True, name='console-task').start()
        return dict(self.tasks[ident])

    def dispatch(self, payload):
        if not isinstance(payload, dict):
            raise Refused('Ожидается JSON-объект')
        op = payload.get('op')
        if not isinstance(op, str) or op not in FIELDS or set(payload) - FIELDS[op] - {'op'}:
            raise Refused('Команда или поля не входят в белый список')
        with self.lock:
            import studio
            try:
                return self._dispatch(op, payload)
            except studio.Refusal as exc:
                raise Refused(str(exc)) from exc

    def _dispatch(self, op, p):
        oid = p.get('order')
        if 'order' in FIELDS[op]:
            self.order(oid)
        args = ['--order', oid] if oid else []
        stage = p.get('stage', 'sample')
        if op == 'new':
            args = ['--media', text(p.get('media'), 'media')]
            if not p.get('mode') and p.get('media') in ('static', 'animated'):
                args += ['--mode', 'test']  # console x BRIEF-41 integration pending (Claude, 09.10.2026)
            for key in ('basis', 'like', 'mode'):
                if p.get(key):
                    args += ['--' + key, text(p[key], key)]
        if op in ('new', 'set'):
            answers = p.get('answers', {})
            if not isinstance(answers, dict) or len(answers) > 40:
                raise Refused('Ответы должны быть объектом')
            for key, value in answers.items():
                if not re.fullmatch('[a-z_]+', key) or not isinstance(value, (str, int, float)) or isinstance(value, bool):
                    raise Refused('Некорректный ответ')
                args += ['--set', f'{key}={value}']
        if op in ('new', 'set', 'next', 'list', 'card'):
            return self.studio(op, *args)
        if op == 'card_text':
            return self.studio('card', *args, '--telegram')
        if op == 'order':
            return self.order(oid)
        if op == 'options':
            return self.studio('options', *args, '--key', text(p.get('key'), 'key'))
        if op in ('approve_card', 'approve_pack'):
            version = viewed_version(p.get('version'))
            sha = viewed_sha(p.get('card_sha256'))
            card = self.studio('card', *args)
            if op == 'approve_card':
                if p.get('version') != card['version'] or p.get('card_sha256') != card['card_sha256']:
                    raise Refused('Карточка изменилась; откройте текущую версию')
                args += ['--card']
                evidence = f"утверждаю карточку v{card['version']}"
            else:
                if p.get('version') != card['version'] or sha != card['card_sha256']:
                    raise Refused('План пака изменился; откройте карточку снова')
                pack = card.get('pack') or {}
                if pack.get('credits') is None:
                    raise Refused('Студия не рассчитала цену пака')
                args += ['--pack', '--credits', str(pack['credits'])]
                if self.order(oid).get('mode') == 'explore':
                    args += ['--images', str(pack['images'])]
                evidence = f"утверждаю пак: {pack.get('images')} картинок, {pack['credits']} кр."
            args += ['--expect-version', version, '--expect-card-sha256', sha]
            return self.studio('approve', *args, '--evidence', 'Max (пульт): ' + text(p.get('evidence') or evidence, 'evidence'))
        if op == 'plan':
            if stage not in ('sample', 'pack'):
                raise Refused('Этап: sample или pack')
            return self.studio('go', *args, '--' + stage)
        if op == 'render':
            return self.background('render:' + oid, lambda: self.studio('go', *args, '--render'), retry_finished=True)
        if op == 'attach':
            if p.get('file'):
                args += ['--file', str(self.media_path(p['file']))]
            if p.get('variant'):
                args += ['--variant', text(p['variant'], 'variant')]
            return self.studio('attach', *args)
        if op == 'preview':
            if p.get('stage'):
                args += ['--stage', text(p['stage'], 'stage')]
            result = self.studio('preview', *args)
            for item in result['files']:
                try:
                    relative = Path(item['file']).resolve().relative_to(self.root).as_posix()
                except ValueError as exc:
                    raise Refused('Образец вне разрешённых каталогов') from exc
                self.media_path(relative)
                item['media_path'] = relative
            return result
        if op == 'review':
            args += ['--expect-version', viewed_version(p.get('version')), '--expect-sha', viewed_sha(p.get('sha256'))]
            files = [p['file']] if p.get('file') else p.get('files')
            if ('file' in p and 'files' in p) or not isinstance(files, list) or not 1 <= len(files) <= 4:
                raise Refused('Нужен файл показанного образца (для explore — четыре файла)')
            for file in files:
                args += ['--expect-file', str(self.media_path(file))]
            reason = text(p.get('reason'), 'причина')
            args += ['--v', text(p.get('verdict'), 'verdict'), '--note', reason, '--evidence', 'Max (пульт): ' + reason]
            if p.get('stage'):
                args += ['--stage', text(p['stage'], 'stage')]
            return self.studio('review', *args)
        if op == 'hooks':
            args = ['hooks', 'rank', '--json']
            for key in ('angle', 'awareness'):
                if p.get(key):
                    args += ['--' + key, text(p[key], key)]
            return self.call(args)
        if op == 'draft_hook':
            return self.call(['hooks', 'draft', '--text', text(p.get('text'), 'text'), '--angle', text(p.get('angle'), 'angle'), '--json'])
        if op == 'approve_hook':
            return self.call(['hooks', 'approve', text(p.get('id'), 'id'), '--text', text(p.get('text'), 'text'), '--by', 'max', '--evidence',
                              'Max (пульт): ' + text(p.get('evidence'), 'evidence'), '--json'])
        if op == 'recipes':
            return self.call(['recipes', 'list', '--json'], script='vif.py')
        if op == 'learn_next':
            return self.call(['learn', 'next', '--state', str(self.root / 'state'), '--json'])
        if op in ('formats_next', 'formats_list'):
            # BRIEF-41 may be installed later. Call its command, never invent its choices.
            result = self.call(['formats', op.split('_')[1]], raw=True)
            if result.code:
                return dict(available=False, reason=result.stderr.strip() or 'Команда formats недоступна в этой сборке')
            return result.data
        if op == 'gallery':
            order = self.order(oid)
            directories = [self.root / 'out-studio' / oid]
            albums = []
            for key in ('sample', 'pack'):
                if (order.get('runs') or {}).get(key):
                    _, run, folder = self.run_info(oid, key)
                    directories.append(folder)
                    if run.get('route') == 'factory':
                        r = self.call(['album', '--batch', str(folder), '--state', str(self.root / 'state'), '--json'], raw=True)
                        albums.append(dict(stage=key, data=r.data, error=r.stderr.strip()))
            paths = set()
            for folder in directories:
                for path in folder.rglob('*'):
                    if path.suffix.lower() in ('.png', '.mp4') and path.is_file():
                        rel = path.relative_to(self.root).as_posix()
                        try:
                            self.media_path(rel)
                            paths.add(rel)
                        except Refused:
                            continue
            return dict(files=sorted(paths), albums=albums)
        if op == 'status':
            return self.status(oid, stage)
        if op == 'offer':
            return self.offer(oid, stage)
        if op == 'generate':
            ident = text(p.get('offer_id'), 'offer_id')
            offered = self.offers.get(ident)
            if not offered or offered[:2] != (oid, stage):
                raise Refused('Нужна текущая кнопка студии')
            _, _, label, argv, batch = offered
            if batch in self.active:
                return self.task(self.active[batch])
            current = self.offer(oid, stage)
            if current['blocked']:
                return current
            if self.offers[current['offer_id']][2:] != offered[2:]:
                raise Refused('Команда или сумма изменились; обновите карточку')
            return self.background(batch, lambda: self.call(argv))
        raise Refused('Нет обработчика команды')
