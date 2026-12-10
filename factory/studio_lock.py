"""Order updates and image sends share core.state_lock(order_dir), one OS lock.

Waiter files only give already waiting studio commands priority between images;
they are not locks. Expiry makes an abandoned command fail closed only briefly.
Lock order everywhere: order -> batch -> registry.
"""
from contextlib import contextmanager
from pathlib import Path
import sys
import time
import uuid

from core import read_json, write_json, state_lock


def _signal(path):
    try:
        return read_json(path, {})
    except FileNotFoundError:
        # A waiter or generation marker can disappear after exists()/glob().
        return {}


def _waiting(directory):
    return any(_signal(path).get('until', 0) > time.time()
               for path in directory.glob('.studio-wait-*.json'))


@contextmanager
def order_update_lock(directory, timeout_s=10.0):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    waiter = directory/f'.studio-wait-{uuid.uuid4().hex}.json'
    write_json(waiter, dict(until=time.time()+timeout_s))
    announced = False
    def on_wait():
        nonlocal announced
        active = _signal(directory/'.generation.json')
        if active and not announced:
            print(f"идёт генерация картинки {active['image']}, согласие изменится после неё", file=sys.stderr)
            announced = True
    try:
        with state_lock(directory, timeout_s=timeout_s, on_wait=on_wait):
            yield
    except TimeoutError as exc:
        raise TimeoutError('согласие не изменено: истёк таймаут ожидания генерации') from exc
    finally:
        waiter.unlink(missing_ok=True)


@contextmanager
def order_image_lock(batch, image, timeout_s=10.0):
    if batch.get('mode') != 'explore' or not batch.get('studio_order'):
        yield
        return
    import studio as S
    root = Path(batch['studio_orders'])
    S.order_path(root, batch['studio_order'])
    directory = root/batch['studio_order']
    deadline = time.monotonic()+timeout_s
    while True:
        # Let any command which arrived during the previous image finish first.
        while _waiting(directory):
            if time.monotonic() >= deadline:
                raise TimeoutError('studio command is waiting; no next image sent')
            time.sleep(.02)
        with state_lock(directory, timeout_s=max(0, deadline-time.monotonic())):
            if _waiting(directory):
                continue
            active = directory/'.generation.json'
            write_json(active, dict(image=image))
            try:
                yield
            finally:
                active.unlink(missing_ok=True)
            return
