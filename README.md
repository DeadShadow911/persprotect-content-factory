# PersProtect · контент-завод

Генерация рекламных креативов для PersProtect (статика, анимированная статика, видео) от пресетов и досье до галереи вердиктов и экспорта.

**С чего начать:** [factory/README.md](factory/README.md) → правила для агентов [factory/AGENTS.md](factory/AGENTS.md) → оглавление по задачам [factory/docs/README.md](factory/docs/README.md). Что умеет завод своими словами: `python factory/factory.py catalog route "<просьба>"` ([каталог форматов](factory/docs/format-catalog.md)).

| Что | Где |
|---|---|
| Статика: пресеты → план промптов → генерация → реестр → галерея → экспорт | `factory/factory.py`, скилл `.claude/skills/nx-factory/` |
| Видео (VIF, подкаст, UGC, b-roll, копии трендов) | `factory/vif.py` |
| Досье продукта (углы, персоны, что можно обещать) — завод читает по умолчанию | `outputs/dossier-v2-2026-11-06/DOSSIER.md` |
| Протоколы исполнителя и чата (Hermes) | `factory/EXECUTOR.md`, `factory/HERMES.md` |
| Тесты | `python -m unittest discover -s factory/tests -t .` |

## Что не вошло (выгрузка 10.12.2026 из рабочего проекта)
- Сгенерированные картинки и ролики, рабочее состояние и журналы (`out*/`, `state*/`) — ~6 ГБ.
- Медиа из `assets/` и `format_samples/` (фоны, референсы, музыка) — реестры `*.json` на месте, файлов нет; тесты с ними и крупные фикстуры (> 1,5 МБ) упадут.
- История разработки (BRIEF/REPORT/REVIEW по волнам) и вложенный Pillow (`vendor/`) — ставить `pip install -r requirements.txt`.
- Часть модулей ходит в соседние части проекта (`adradar`, `competitors`, `scripts/pp_api.py`) — без них эти команды не работают.
- Ключи провайдеров (Higgsfield, fal, ChatGPT) — у каждого свои, лежат вне репозитория (`%USERPROFILE%\.nexpanse\`).
