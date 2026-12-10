"""Batched wall-text OCR transport. No decisions are cached, only image evidence.

One filter graph per sampled frame (desktop and mobile together), then up to
four concurrent Windows OCR processes per video. The pack-scoped cache is memory-only and checks
both region SHA and checker/policy/script version; all evidence stays on disk.
"""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import shutil
import subprocess
from weakref import WeakKeyDictionary

from anim_compile import digest, file_hash
from wall_text import ROOT, local, preset
from textcheck import OCR_VARIANTS, evidence_lines, ocr_structured, ocr_structured_batch, valid_ocr_evidence

CHECK_VERSION = 'wall-text-ocr/wave54-exact-families-v1'
_FILTER_OPTIONS = WeakKeyDictionary()
VARIANTS = [('original', None)] + [v for v in OCR_VARIANTS if v[0] != 'x0.5'] + [
    ('binary_x2', "format=gray,lut=y='if(gte(val,180),255,0)',scale=iw*2:-1:flags=lanczos"),
    ('binary_inv_x2', "format=gray,lut=y='if(gte(val,180),0,255)',scale=iw*2:-1:flags=lanczos")]


def variant_file(file, name):
    return file if name == 'original' else file.with_name(file.stem+'.'+name+'.png')


def worker_count(policy):
    value = policy['ocr_workers']
    if value == 'auto':
        return min(4, max(1, os.cpu_count() or 1))
    if type(value) is not int or not 1 <= value <= 4:
        raise ValueError('ocr_workers must be auto or an integer from 1 to 4')
    return value


class OCRBatch:
    def __init__(self, runner, engine=None, root=ROOT, cache=None):
        self.runner, self.engine, self.root = runner, engine, root
        self.cache = cache if cache is not None else {}
        self.workers = worker_count(preset(root))
        self.version = digest(dict(check=CHECK_VERSION, policy=preset(root), variants=VARIANTS,
                                   script=file_hash(Path(__file__).with_name('ocr_windows.ps1'))))
        self.jobs, self.callbacks = {}, []
        self.stats = dict(regions=0, cache_hits=0, transform_processes=0, ocr_batches=0, ocr_images=0)

    def recognize(self, paths):
        """Shard by original index; a failed process invalidates only its images."""
        count = min(self.workers, len(paths))
        results = [None] * len(paths)
        self.stats['ocr_batches'] += count
        with ThreadPoolExecutor(max_workers=count) as pool:
            futures = {}
            for shard in range(count):
                indices = list(range(shard, len(paths), count))
                manifest = paths[0].parent / f'ocr-batch-{shard}.json'
                future = pool.submit(ocr_structured_batch, [paths[i] for i in indices], manifest)
                futures[future] = indices
            for future in as_completed(futures):
                indices = futures[future]
                try:
                    rows = future.result()
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    continue
                if not isinstance(rows, list) or len(rows) != len(indices):
                    continue
                for index, row in zip(indices, rows):
                    results[index] = row
        return results

    def add(self, file, expected, source=None, box=None, junk_allowed=False):
        file = local(file)
        key = (self.version, self.engine, file_hash(file))
        self.stats['regions'] += 1
        result = {}
        if key not in self.jobs:
            saved = self.cache.get(key)
            if saved and not all(Path(a['image']).is_file() and file_hash(a['image']) == a['image_sha256']
                                 for a in saved):
                saved = None
            self.jobs[key] = dict(file=file, source=local(source or file), box=box, aliases=[],
                                  prepared=bool(saved), attempts=deepcopy(saved), errors={})
        job = self.jobs[key]
        hit = bool(job['aliases'] or job['attempts'])
        self.stats['cache_hits'] += int(hit)
        job['aliases'].append((file, expected, result, hit, junk_allowed))
        return result

    def transform_frame(self):
        """All uncached regions queued for this frame share one ffmpeg graph."""
        jobs = [j for j in self.jobs.values() if not j['prepared']]
        if not jobs: return
        sources = list(dict.fromkeys(j['source'] for j in jobs))
        graph, outputs = [], []
        for source_index, source in enumerate(sources):
            indices = [i for i, j in enumerate(jobs) if j['source'] == source]
            labels = ''.join(f'[src{i}]' for i in indices)
            graph.append(f'[{source_index}:v]split={len(indices)}{labels}' if len(indices)>1
                         else f'[{source_index}:v]null{labels}')
        for i, job in enumerate(jobs):
            crop = ''
            if job['box']:
                x, y, w, h = job['box']
                crop = f'crop={w}:{h}:{x}:{y}:exact=1,'
            # Match the RGBA crop written by static_edit_pixels, before scale.
            graph.append(f'[src{i}]format=rgba,{crop}split=4' + ''.join(f'[v{i}_{k}]' for k in range(4)))
            for k, (name, transform) in enumerate(VARIANTS[1:]):
                target = variant_file(job['file'], name)
                target.unlink(missing_ok=True)
                graph.append(f'[v{i}_{k}]{transform}[out{i}_{k}]')
                outputs += ['-map', f'[out{i}_{k}]', '-frames:v', '1', '-threads', '1', str(target)]
            job['prepared'] = True
        script = jobs[0]['file'].with_suffix('.filters.txt')
        script.write_text(';\n'.join(graph), encoding='utf-8')
        args = ['ffmpeg', '-v', 'error', '-y', '-filter_complex_threads', '1']
        for source in sources: args += ['-i', str(source)]
        try:
            option = _FILTER_OPTIONS.get(self.runner, '-/filter_complex')
            while True:
                command = args + [option, str(script)] + outputs
                self.stats['transform_processes'] += 1
                try:
                    response = self.runner(command)
                    if getattr(response, 'returncode', 0):
                        raise subprocess.CalledProcessError(response.returncode, command,
                            output=getattr(response, 'stdout', None), stderr=getattr(response, 'stderr', None))
                except subprocess.CalledProcessError as exc:
                    detail = exc.stderr or exc.output or ''
                    if isinstance(detail, bytes): detail = detail.decode('utf-8', errors='replace')
                    # The first real graph probes support once. Only an unknown
                    # modern option permits legacy fallback, never a graph error.
                    if (self.runner not in _FILTER_OPTIONS and option == '-/filter_complex' and
                            ("Unrecognized option '/filter_complex'" in detail or
                             "Unrecognized option '-/filter_complex'" in detail)):
                        option = '-filter_complex_script'
                        _FILTER_OPTIONS[self.runner] = option
                        continue
                    raise
                _FILTER_OPTIONS[self.runner] = option
                break
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            for job in jobs:
                job['errors'] = {name: type(exc).__name__+': '+str(exc) for name, _ in VARIANTS[1:]}

    def finish(self):
        from wall_text_qa import reconcile_ocr
        self.transform_frame()
        pending, paths = [], []
        for job in self.jobs.values():
            if job['attempts'] is not None: continue
            job['attempts'] = []
            for name, transform in VARIANTS:
                target = variant_file(job['file'], name)
                error = job['errors'].get(name)
                if not target.is_file(): error = error or 'OCR transform did not produce an image'
                attempt = dict(variant=name, transform=transform or 'identity', ocr_lines=None, raw_ocr=None,
                               error=error, image=str(target), image_sha256=file_hash(target) if target.is_file() else None)
                job['attempts'].append(attempt)
                if not error:
                    paths.append(target); pending.append(attempt)
        if paths:
            self.stats['ocr_images'] += len(paths)
            if self.engine is None or self.engine is ocr_structured:
                raw_results = self.recognize(paths)
            else:
                # Explicit injected dependencies never certify live QA.
                raw_results = []
                for path in paths:
                    try: raw_results.append(self.engine(path))
                    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError): raw_results.append(None)
            if not isinstance(raw_results, list) or len(raw_results) != len(paths):
                raw_results = [None]*len(paths)
            for attempt, raw in zip(pending, raw_results):
                attempt['raw_ocr'] = raw
                try:
                    injected_lines = (self.engine is not None and self.engine is not ocr_structured and
                                      isinstance(raw, list) and all(isinstance(line, str) for line in raw))
                    if not injected_lines and not valid_ocr_evidence(raw):
                        raise ValueError('invalid structured OCR evidence')
                    lines = evidence_lines(raw)
                    if not isinstance(lines, list) or any(not isinstance(line, str) for line in lines):
                        raise ValueError('invalid OCR evidence')
                    attempt.update(ocr_lines=lines, raw_ocr=raw)
                except (KeyError, TypeError, ValueError):
                    attempt['error'] = 'OCR engine unavailable or malformed evidence'
        for key, job in self.jobs.items():
            attempts = job['attempts']
            if all(a['ocr_lines'] is not None and not a['error'] for a in attempts):
                self.cache[key] = deepcopy(attempts)
            for file, expected, result, hit, junk_allowed in job['aliases']:
                evidence = deepcopy(attempts)
                for attempt in evidence:
                    target = variant_file(file, attempt['variant'])
                    source = Path(attempt['image'])
                    if source != target and source.is_file(): shutil.copyfile(source, target)
                    attempt['image'] = str(target)
                result.update(reconcile_ocr(expected, evidence, self.root, junk_allowed), expected=expected,
                              crop_sha256=file_hash(file), cache_hit=hit, ocr_check_version=self.version)
        for callback in self.callbacks: callback()

