"""Offline factory tests."""

import sys as _sys
from pathlib import Path as _Path

# Проверка карточки смысла у исполнителей (meaning.require_sent) в тестовом процессе подменена: старые тесты отправляют
# партии-фикстуры без карточки. Настоящую функцию проверяет tests/test_dossier_gate.py через meaning._require_sent_checked.
# В рабочем коде выключателя нет (ревью Codex 06.11.2026).
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
import meaning as _meaning  # noqa: E402

_meaning.require_sent = lambda batch_dir, root=None: {"skipped": "test"}
_meaning.send_gate = lambda batch_dir, card_id="", no_meaning="", root=None, geo=None: {"skipped": "test"}

# Дочерние процессы тестов (gen, vif.py submit через subprocess) получают ту же подмену через tests/_meaning_stub/sitecustomize.py.
import os as _os
_stub_dir = str(_Path(__file__).resolve().parent / "_meaning_stub")
if _stub_dir not in _os.environ.get("PYTHONPATH", "").split(_os.pathsep):
    _os.environ["PYTHONPATH"] = _os.pathsep.join(x for x in (_stub_dir, _os.environ.get("PYTHONPATH", "")) if x)
