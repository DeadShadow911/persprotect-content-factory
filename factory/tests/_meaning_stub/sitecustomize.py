# -*- coding: utf-8 -*-
"""Только для тестов завода: дочерние процессы тестов (factory.py gen, vif.py submit и т. п.) тоже получают подмену проверки
карточки смысла, которая в самом тестовом процессе ставится в factory/tests/__init__.py.

Папку с этим файлом в PYTHONPATH добавляет только factory/tests/__init__.py. Рабочий код завода про неё не знает и выключателя
не имеет (ревью Codex 06.11.2026). Настоящую проверку тестирует factory/tests/test_dossier_gate.py."""
import importlib.abc
import sys


def _stub(module):
    module.require_sent = lambda batch_dir, root=None: {"skipped": "test"}
    module.send_gate = lambda batch_dir, card_id="", no_meaning="", root=None, geo=None: {"skipped": "test"}


class _Loader(importlib.abc.Loader):
    def __init__(self, inner):
        self.inner = inner

    def create_module(self, spec):
        return self.inner.create_module(spec) if hasattr(self.inner, "create_module") else None

    def exec_module(self, module):
        self.inner.exec_module(module)
        _stub(module)


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name != "meaning":
            return None
        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(name, path, target)
            if spec is not None and spec.loader is not None:
                spec.loader = _Loader(spec.loader)
                return spec
        return None


sys.meta_path.insert(0, _Finder())
