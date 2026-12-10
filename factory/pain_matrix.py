"""Статика по методу Max (03.11.2026): боль из нашего списка × разные форматы, стиль подсматриваем у конкурентов.

Библиотека рецептов — presets/pain_matrix.json. Здесь: покрытие, образцы конкурентов, план партии и проверки, которые раньше держались на памяти:
разные призывы, короткий текст, разные форматы, бесплатна только проверка почты. Промпты рисует обычный `factory.py gen`; планирование денег не тратит.
Чек-лист для людей — docs/static-checklist.md (в корне проекта).
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRESET = ROOT / "presets" / "pain_matrix.json"
RUNNETH = ROOT / "presets" / "runneth_formats.json"
CONCEPTS = ROOT / "presets" / "format_concepts.json"
LABELS = ROOT / "presets" / "labels_standard.json"
ADRADAR = ROOT.parents[1] / "adradar" / "data" / "adradar.sqlite"
ADRADAR_VOCAB = ROOT.parents[1] / "adradar" / "adradar" / "services" / "creative_dna_vocab.json"
MAX_MAIN_WORDS = 30      # главная фраза + причина + призыв. Жалоба 03.11: «много текста, непонятно, куда смотреть»
LONG_FORMATS = {"letter", "listicle"}
HEAD = "Square 1:1 Facebook feed ad image for a US audience aged 60 and over. Professional art direction. The eye lands on one thing first, then the offer. Not cluttered.\n"
RULES = ("LETTERING: use only the quoted strings, spelled character for character. No other words, numbers, logos, watermarks, brand names, app names, agency names, country names or flags anywhere. "
         "Blurred objects carry no readable text. Every string is large enough to read on a phone in a feed. Thin white letters over a busy photo are not allowed. Nothing is cut off.\n"
         "PEOPLE: no people in the picture unless the scene names them; adults only, ordinary-looking, natural skin, no celebrity likeness; no children's faces.\n"
         "No device logo. Nothing else is added: no extra banner, no extra button, no extra headline.")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def load(path=PRESET):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != "persprotect.pain-matrix/v1":
        raise ValueError("pain_matrix: неизвестная схема")
    return data


def load_runneth(path=RUNNETH):
    """Банк форматов Runneth: собран `runneth_bank.py build` из сохранённых страниц библиотеки."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != "persprotect.runneth-formats/v1":
        raise ValueError("pain_matrix: неизвестная схема банка Runneth")
    return data


def load_concepts(path=CONCEPTS):
    """Один формат × много углов: наши концепты формата со ссылкой на живой пример Runneth."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != "persprotect.format-concepts/v1":
        raise ValueError("pain_matrix: неизвестная схема концептов формата")
    return data


def load_labels(path=LABELS):
    """Принятые метки: направление из 7 в своём порядке, угол из 36 внутри своего направления."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != "persprotect.labels-standard/v1":
        raise ValueError("pain_matrix: неизвестная схема меток")
    return data


def quoted(text):
    return re.findall(r'"([^"]*)"', text)


def plain_copy(recipe):
    """В сцене нет своих надписей, кроме главной фразы, причины, призыва и бренда: фразы можно брать отдельно от сцены."""
    own = {recipe["hook"], recipe.get("why", ""), recipe["cta"], "PersProtect", "FREE"}
    return not [s for s in quoted(recipe["scene"]) if s not in own]


def portable(recipe):
    """Сцену можно перенести на другую боль, только если человек отметил её movable: ключи или рыболовный крючок на чужой фразе теряют смысл."""
    return recipe.get("movable") is True and plain_copy(recipe)


def fit_cta(cta, model):
    return cta.upper() if model.isupper() else cta


def compose(recipe, direction, hook=None, why=None, cta=None):
    """Рецепт с новыми строками. Заменяются только строки целиком в кавычках."""
    scene = recipe["scene"]
    old_why = recipe.get("why") or ""
    new_hook, new_why = hook or recipe["hook"], recipe.get("why", "") if why is None else why
    new_cta = fit_cta(cta, recipe["cta"]) if cta else recipe["cta"]
    if new_hook != recipe["hook"]:
        scene = scene.replace(f'"{recipe["hook"]}"', f'"{new_hook}"')
    if old_why and new_why != old_why:
        scene = scene.replace(f'"{old_why}"', f'"{new_why}"')
    if new_cta != recipe["cta"]:
        scene = scene.replace(f'"{recipe["cta"]}"', f'"{new_cta}"')
    return dict(recipe=recipe["id"], direction=direction, execution=recipe["execution"], format_code=recipe.get("format_code"), hook=new_hook, why=new_why, cta=new_cta, scene=scene, source=recipe.get("reference", ""))


def direction_key(data, code):
    """Ключ боли по коду: код живёт в библиотеке рецептов. BR там нет — такой угол не собирается."""
    for key, d in data["directions"].items():
        if d.get("code") == code:
            return key
    raise ValueError(f"нет боли с кодом {code}")


def _marked(scene, name, value):
    """Кусок между [[NAME: … ]] остаётся только когда подставлять есть что: иначе в кадре пустая надпись."""
    def one(m):
        return m.group(1).replace("{" + name.lower() + "}", value) if value else ""
    return re.sub(r"\[\[" + name + r":(.*?)\]\]", one, scene, flags=re.S)


def label_errors(concept, labels=None):
    """Метки только из принятых списков: формат 39, направление 7, угол 36 внутри своего направления. Жалоба Никиты 03.11: всё перемешалось."""
    labels = labels or json.loads((ROOT / "presets" / "labels_standard.json").read_text(encoding="utf-8"))
    bad = []
    if concept.get("label_format") not in labels["formats"]:
        bad.append(f'{concept["id"]}: формата нет в списке: {concept.get("label_format")}')
    for v in concept["variants"]:
        if v.get("direction") not in labels["directions"]:
            bad.append(f'{v["id"]}: направления нет в списке: {v.get("direction")}')
        angle = labels["angles"].get(v.get("angle"))
        if not angle:
            bad.append(f'{v["id"]}: угла нет в списке: {v.get("angle")}')
        elif angle["direction"] != v.get("direction"):
            bad.append(f'{v["id"]}: угол {v["angle"]} из другого направления, чем {v["direction"]}')
    return bad


def concept_picks(concept, variant_ids=None, data=None):
    """Концепт формата в строки партии: один формат × разные углы, тот же вид строки, что даёт compose."""
    data = data or load()
    picks = []
    for v in concept["variants"]:
        if variant_ids and v["id"] not in variant_ids:
            continue
        why, source = v.get("why") or "", v.get("source") or ""
        scene = _marked(concept["scene"], "SOURCE", source)
        scene = _marked(scene, "WHY", why)
        scene = scene.replace("{hook}", v.get("hook") or "").replace("{why}", why).replace("{cta}", v.get("cta") or "")
        picks.append(dict(recipe=v["id"], direction=direction_key(data, v["direction"]), execution=concept["runneth_format"],
                          format_code=concept.get("label_format"), hook=v.get("hook") or "", why=why, cta=v.get("cta") or "", scene=scene,
                          source=(concept.get("reference") or {}).get("page", ""), angle=v.get("angle", "")))
    return picks


def coverage(concepts, labels):
    """Концепт × направление: сколько вариантов в каждой клетке и чего не хватает. Порядок направлений — как в принятом списке."""
    items = (concepts.get("concepts") or []) if isinstance(concepts, dict) else list(concepts)
    order = list(labels["directions"])
    rows = []
    for c in items:
        cells = {code: 0 for code in order}
        for v in c.get("variants") or []:
            if v.get("direction") in cells:
                cells[v["direction"]] += 1
        rows.append(dict(concept=c["id"], brand=(c.get("reference") or {}).get("brand") or "", cells=cells,
                         missing=[code for code in order if not cells[code]]))
    return rows


def coverage_text(rows, labels):
    """Та же матрица человеку: по строке на концепт, внизу чего не хватает."""
    lines = []
    for r in rows:
        cells = " · ".join(f'{labels["directions"][code]} {n}' for code, n in r["cells"].items())
        missing = " | нет: " + ", ".join(labels["directions"][code] for code in r["missing"]) if r["missing"] else ""
        lines.append(f'{r["concept"]} · {r["brand"] or "бренд не указан"}: {cells}{missing}')
    return "\n".join(lines)


def drawn_variants(out_dir):
    """Что уже нарисовано: в партии есть позиция из варианта и рядом лежит её картинка. Только тогда вариант считается закрытым."""
    out = Path(out_dir)
    drawn = set()
    if not out.is_dir():
        return drawn
    for bdir in sorted(out.glob("MX-*")):
        batch_file = bdir / "batch.json"
        if not batch_file.is_file():
            continue
        try:
            batch = json.loads(batch_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for item in batch.get("items") or []:
            source, item_id = str(item.get("scene_source") or ""), str(item.get("id") or "")
            if not source.startswith("format_concept:") or not item_id:
                continue
            if (bdir / "img" / f"{item_id}.png").is_file():
                drawn.add(source.split(":", 1)[1])
    return drawn


def next_batch_id(out_dir, today):
    """Ближайший свободный номер партии на сегодня: MX-<ГГГГММДД>-NN, две цифры."""
    out = Path(out_dir)
    for n in range(1, 100):
        batch_id = f"MX-{today:%Y%m%d}-{n:02d}"
        if not (out / batch_id).exists():
            return batch_id
    raise ValueError("на сегодня свободных номеров нет: занято 99 партий, начните новые сутки или уберите старые")


def gen_command(bdir, state, out, n):
    """Готовая команда рисования: состояние, папка и точное число картинок, чтобы флаги не вспоминать."""
    return (f'python factory.py gen --batch "{bdir}" --state "{state}" --out "{out}" '
            f'--confirm-images {n} --parallel 4 --timeout 900')


def plan(data, direction, n, *, fresh=False, executions=None, exclude=(), runneth=False):
    """Партия для одной боли: сначала разные форматы, у каждой картинки свой призыв. fresh: только перенос удачных форматов с других болей."""
    recipes = [r for r in data["recipes"] if r["id"] not in exclude and r.get("status") != "rejected"]
    if executions:
        recipes = [r for r in recipes if r["execution"] in executions]
    if runneth:
        # Метод Max: сначала то, что лучше всего льётся во всех нишах, и только потом наша боль
        recipes = sorted((r for r in recipes if r.get("runneth_rank")), key=lambda r: r["runneth_rank"])
    native = [r for r in recipes if r["direction"] == direction]
    copy = [dict(hook=r["hook"], why=r.get("why", "")) for r in native if plain_copy(r)] + data["copy_bank"].get(direction, [])
    seen_copy, bank = set(), []
    for c in copy:
        if c["hook"] not in seen_copy:
            seen_copy.add(c["hook"])
            bank.append(c)
    picks, used_exec, used_hook = [], set(), set()
    if not fresh:
        for r in native:
            if len(picks) >= n or r["execution"] in used_exec:
                continue
            picks.append(compose(r, direction))
            used_exec.add(r["execution"])
            used_hook.add(r["hook"])
    foreign = [r for r in recipes if r["direction"] != direction and portable(r)]
    for r in foreign:
        if len(picks) >= n:
            break
        if r["execution"] in used_exec:
            continue
        # сцена с причиной получает фразу с причиной, иначе в картинке осталась бы пустая надпись
        c = next((c for c in bank if c["hook"] not in used_hook and (c["why"] or not r.get("why"))), None)
        if c is None:
            continue
        picks.append(compose(r, direction, hook=c["hook"], why=c["why"] if r.get("why") else ""))
        used_exec.add(r["execution"])
        used_hook.add(c["hook"])
    pool = collections.deque(data["ctas"])
    used = collections.Counter()
    out = []
    for p in picks:
        if used[p["cta"].casefold()] >= 1:
            r = next(x for x in recipes if x["id"] == p["recipe"])
            for _ in range(len(pool)):
                candidate = pool[0]
                pool.rotate(-1)
                if used[candidate.casefold()] == 0:
                    p = compose(dict(r, scene=p["scene"], hook=p["hook"], why=p["why"], cta=p["cta"]), direction, cta=candidate)
                    break
        used[p["cta"].casefold()] += 1
        out.append(p)
    return out


def checks(picks, one_format=False):
    """Жёсткие проверки партии. Возвращает список замечаний; пустой — можно рисовать.
    one_format: один формат × разные углы, поэтому повтор формата не замечание."""
    bad = []
    ctas = collections.Counter(p["cta"].casefold() for p in picks)
    limit = max(1, len(picks) // 10)
    for cta, n in ctas.items():
        if n > limit:
            bad.append(f"призыв повторяется {n} раз, можно {limit}: {cta}")
    execs = collections.Counter(p["execution"] for p in picks)
    for name, n in (() if one_format else execs.items()):
        if n > 1:
            bad.append(f"формат повторяется {n} раз: {name}")
    for p in picks:
        if "" in quoted(p["scene"]):
            bad.append(f'{p["recipe"]}: пустая надпись в сцене')
        words = len(" ".join(x for x in (p["hook"], p.get("why", ""), p["cta"]) if x).split())
        if words > MAX_MAIN_WORDS and p["execution"] not in LONG_FORMATS:
            bad.append(f'{p["recipe"]}: {words} слов, можно {MAX_MAIN_WORDS}')
        low = p["cta"].lower()
        if "free" not in low or "email" not in low and "check" not in low:
            bad.append(f'{p["recipe"]}: призыв не ведёт на бесплатную проверку: {p["cta"]}')
        for field in ("hook", "why"):
            if re.search(r"\bfree\b", p.get(field) or "", re.I):
                bad.append(f'{p["recipe"]}: free вне призыва: {p[field]}')
        if "PersProtect" not in p["cta"] and "PERSPROTECT" not in p["cta"] and "PersProtect" not in p["scene"]:
            bad.append(f'{p["recipe"]}: нет бренда')
    return bad


def build_batch(picks, batch_id, angle, reviewer, evidence, start):
    items = []
    for i, p in enumerate(picks):
        prompt = HEAD + "SCENE: " + p["scene"] + "\n" + RULES
        visible = sorted(set(quoted(prompt)))
        main = {p["hook"], p.get("why", ""), p["cta"]}
        copy = dict(hook=p["hook"], sub=p.get("why", ""), cta=p["cta"], labels=[s for s in visible if s not in main], story=None, awareness="PA")
        approved = dict(strings=visible, **copy)
        items.append(dict(index=i, id=f"MX_{start + i:03d}_v1_1x1", concept="MX" + angle[:6].upper().replace("_", ""), angle=angle, format=p["execution"], hook=p["hook"], style="pain_matrix", persona=None, model="chatgpt_imagegen", ratio="1:1", prompt=prompt,
                          params={}, est_credits=0, risk_flags=[], refs=[], hook_id=None, copy=copy, scene_source="pain_matrix:" + p["recipe"],
                          copy_approval=dict(reviewer=reviewer, evidence=evidence, copy=approved, sha256=digest(approved)),
                          request_review=dict(reviewed_by=reviewer, evidence=evidence, request_sha256=digest(dict(model="chatgpt_imagegen", payload=dict(prompt=prompt, aspect_ratio="1:1"))), visible_text=visible, spoken_text=[])))
    return dict(batch_id=batch_id, created=datetime.now().astimezone().isoformat(timespec="seconds"), prefix="MX", est_credits=0, items=items, mode="pain_matrix", note=evidence)


def preflight(batch, bdir):
    """Те же проверки, что перед отправкой, но заранее: иначе партия останавливается на середине и картинка зависает с неизвестным исходом."""
    from copy import deepcopy
    import provider_request as PR
    from outputs import copy_policy
    from pack import planner
    from production import check_submission
    from prompt_builder import load_presets
    presets = load_presets()
    schema = dict(job_type="chatgpt_imagegen", params=[dict(name=n) for n in ("prompt", "aspect_ratio", "image_references")])
    bad = []
    for item in batch["items"]:
        found = []
        try:
            check_submission([item], presets["guardrails"])
        except Exception as e:  # noqa: BLE001 - показать человеку любую причину отказа
            found.append(str(e))
        found += list(copy_policy(item))
        found += list(planner().lint_items([deepcopy(item)], presets, False)[1])
        actual = deepcopy(item)
        actual["params"] = {"aspect_ratio": item["ratio"]}
        try:
            from refs import checked_path, record
            copies = [dict(path=str(checked_path(record(r["id"])))) for r in item.get("refs") or []]
            PR.validate("chatgpt_imagegen", ["--prompt", item["prompt"], "--aspect_ratio", item["ratio"]], schema, batch, actual, Path(bdir), copied_refs=copies)
        except Exception as e:  # noqa: BLE001
            found.append(str(e))
        if found:
            bad.append(item["scene_source"] + ": " + " | ".join(found))
    return bad


def references(direction_code, limit=12, db=ADRADAR, vocab=ADRADAR_VOCAB):
    """Статика конкурентов по боли: одна на формат, дольше всего живущие сверху. Только чтение базы AdRadar."""
    labels = {}
    try:
        fm = json.loads(Path(vocab).read_text(encoding="utf-8"))["formats"]
        labels = {k: x.get("label_ru") or x.get("label") for k, x in (fm.items() if isinstance(fm, dict) else [(x["id"], x) for x in fm])}
    except (OSError, ValueError, KeyError):
        pass
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        rows = con.execute("""select a.asset_id,a.still_path,a.first_seen,a.last_seen,f.value_id,
          (select b.canonical_name from ads x join brands b on b.id=x.brand_id where x.asset_id=a.asset_id limit 1),
          (select x.library_url from ads x where x.asset_id=a.asset_id limit 1)
          from assets a join creative_dna n on n.asset_id=a.asset_id
          join creative_dna_labels d on d.asset_id=a.asset_id and d.dim='direction' and d.rank=0 and d.value_id=?
          join creative_dna_labels f on f.asset_id=a.asset_id and f.dim='format' and f.rank=0
          where n.carrier='static' and a.has_still=1""", (direction_code,)).fetchall()
    finally:
        con.close()
    best = {}
    for aid, still, first, last, fmt, brand, url in rows:
        try:
            days = (date.fromisoformat(last[:10]) - date.fromisoformat(first[:10])).days
        except (TypeError, ValueError):
            days = 0
        if fmt not in best or days > best[fmt]["days"]:
            best[fmt] = dict(format_code=fmt, format=labels.get(fmt, fmt), days=days, brand=brand, asset=aid, still=still, library_url=url)
    return sorted(best.values(), key=lambda r: -r["days"])[:limit]


def _print(args, value, text):
    print(json.dumps(value, ensure_ascii=False, indent=1) if getattr(args, "json", False) else text)
    return 0


def meaning_gate(a):
    """Разбор смысла перед размножением (Никита и Max 05.11.2026). None: отказ, причина уже напечатана."""
    sys.path.insert(0, str(ROOT))
    import meaning
    try:
        return meaning.gate(getattr(a, "meaning", ""), getattr(a, "no_meaning", ""))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return None


def cmd_list(a):
    data = load()
    table = collections.defaultdict(list)
    for r in data["recipes"]:
        table[r["direction"]].append(r)
    lines = []
    value = {}
    for key, d in data["directions"].items():
        rs = table[key]
        names = sorted({r["execution"] for r in rs})
        value[key] = dict(name=d["name"], recipes=len(rs), executions=names, portable=sum(portable(r) for r in rs))
        lines.append(f'{d["name"]} ({key}): {len(rs)} рецептов, можно переносить {value[key]["portable"]}. Форматы: {", ".join(names)}')
    return _print(a, value, "\n".join(lines))


def cmd_refs(a):
    data = load()
    if a.direction not in data["directions"]:
        print("неизвестная боль: " + a.direction, file=sys.stderr)
        return 3
    if not ADRADAR.exists():
        print("нет базы AdRadar: " + str(ADRADAR), file=sys.stderr)
        return 3
    rows = references(data["directions"][a.direction]["code"], a.limit)
    text = "\n".join(f'{r["format"]} · {r["brand"] or "бренд не указан"} · {r["days"]} дн. · {r["library_url"] or r["asset"]}' for r in rows)
    return _print(a, rows, text + "\nМесяцы показа не доказывают результат. Смотреть сами картинки, также runneth.com/alysha/visual-formats и Ads Library.")


def cmd_plan(a):
    data = load()
    if a.direction not in data["directions"]:
        print("неизвестная боль: " + a.direction, file=sys.stderr)
        return 3
    picks = plan(data, a.direction, a.n, fresh=a.fresh, executions=set(a.executions.split(",")) if a.executions else None, exclude=set(a.exclude.split(",")) if a.exclude else (), runneth=a.runneth)
    if len(picks) < a.n:
        print(f"рецептов хватило на {len(picks)} из {a.n}: добавьте фраз в copy_bank или новых форматов", file=sys.stderr)
    bad = checks(picks)
    sys.path.insert(0, str(ROOT))
    from outputs import copy_policy
    for p in picks:
        rules = copy_policy(dict(copy=dict(hook=p["hook"], sub=p["why"], cta=p["cta"], labels=[]), hook=p["hook"], angle=a.direction, persona=None))
        if rules:
            bad.append(f'{p["recipe"]}: {rules}: {p["hook"]} | {p["why"]} | {p["cta"]}')
    lines = [f'{p["recipe"]} · {p["execution"]} | {p["hook"]} | {p["why"]} | {p["cta"]}' for p in picks]
    if bad:
        print("\n".join(lines))
        print("ПРОВЕРКИ НЕ ПРОЙДЕНЫ:\n" + "\n".join(bad), file=sys.stderr)
        return 2
    if not a.batch_id:
        return _print(a, picks, "\n".join(lines) + "\nПросмотр. Партию пишет --batch-id с --reviewer и --evidence.")
    if os.environ.get("FACTORY_UNATTENDED"):
        print("в автономном запуске партия по этой команде не пишется: нужны слова Max", file=sys.stderr)
        return 3
    if not (a.reviewer and a.evidence and a.evidence.strip()):
        print("нужны --reviewer и --evidence: настоящие слова Max", file=sys.stderr)
        return 3
    if not re.fullmatch(r"[A-Z]{2}-\d{8}-\d{2}", a.batch_id) and a.batch_id != "auto":
        print("--batch-id вида MX-20261103-01", file=sys.stderr)
        return 3
    passed = meaning_gate(a)
    if passed is None:
        return 3
    from core import next_creative_number
    out = Path(a.out)
    if a.batch_id == "auto":
        a.batch_id = next_batch_id(out, date.today())
    bdir = out / a.batch_id
    if bdir.exists():
        print("партия уже есть: " + str(bdir), file=sys.stderr)
        return 3
    state = Path(getattr(a, "state", ROOT / "state"))
    start = next_creative_number(out, None, "MX", state)
    batch = build_batch(picks, a.batch_id, a.direction, a.reviewer, a.evidence, start)
    bad = preflight(batch, bdir)
    if bad:
        print("\n".join(lines))
        print("ПРОВЕРКИ НЕ ПРОЙДЕНЫ:\n" + "\n".join(bad), file=sys.stderr)
        return 2
    batch.update(passed)
    bdir.mkdir(parents=True)
    (bdir / "batch.json").write_text(json.dumps(batch, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))
    print(f'Партия {bdir}. Дальше: {gen_command(bdir, state, out, len(picks))}')
    return 0


def cmd_formats(a):
    if not RUNNETH.exists():
        print("нет банка форматов Runneth: " + str(RUNNETH) + ". Соберите: python runneth_bank.py build --from DIR", file=sys.stderr)
        return 3
    formats = load_runneth()["formats"]
    if a.static:
        formats = [f for f in formats if f.get("static_possible")]
    rows = [dict(slug=f["slug"], name=f["name"], medium=f["medium"], funnel=f.get("funnel", ""), examples=len(f["examples"]),
                 static_examples=sum(1 for e in f["examples"] if e["kind"] == "image")) for f in formats]
    lines = [f'{r["slug"]} · {r["name"]} · {r["medium"]} · static examples {r["static_examples"]}' for r in rows]
    return _print(a, rows, "\n".join(lines))


def cmd_format(a):
    if not RUNNETH.exists():
        print("нет банка форматов Runneth: " + str(RUNNETH) + ". Соберите: python runneth_bank.py build --from DIR", file=sys.stderr)
        return 3
    bank = load_runneth()["formats"]
    f = next((x for x in bank if x["slug"] == a.slug), None)
    if f is None:
        print("неизвестный формат: " + a.slug, file=sys.stderr)
        return 3
    images = [e for e in f["examples"] if e["kind"] == "image"][:a.limit]
    value = dict(slug=f["slug"], name=f["name"], definition=f["definition"], when_to_use=f["when_to_use"], funnel=f["funnel"],
                 refreshed=f["refreshed"], mechanics=f["mechanics"], examples=images)
    lines = [f'{f["name"]} ({f["slug"]})', "Определение: " + f["definition"], "Когда брать: " + f["when_to_use"],
             "Воронка: " + f["funnel"], "Свежесть: " + f["refreshed"]]
    lines += [f'{e["brand"]} · {e["category"]} · {e["media_url"]}\n  хуки: {e["hooks"][:200]}' for e in images]
    return _print(a, value, "\n".join(lines))


def cmd_concepts(a):
    path = Path(getattr(a, "concepts", "") or CONCEPTS)
    if not path.exists():
        print("нет банка концептов формата: " + str(path), file=sys.stderr)
        return 3
    rows = [dict(id=c["id"], format=c.get("runneth_format") or "", brand=(c.get("reference") or {}).get("brand") or "",
                 variants=len(c.get("variants") or [])) for c in load_concepts(path)["concepts"]]
    lines = [f'{r["id"]} · {r["format"] or "формат не указан"} · {r["brand"] or "бренд не указан"} · вариантов {r["variants"]}' for r in rows]
    return _print(a, rows, "\n".join(lines))


def cmd_coverage(a):
    path = Path(getattr(a, "concepts", "") or CONCEPTS)
    if not path.exists():
        print("нет банка концептов формата: " + str(path), file=sys.stderr)
        return 3
    data = load_concepts(path)
    labels = load_labels()
    if a.concept:
        if a.concept not in {c["id"] for c in data["concepts"]}:
            print("неизвестный концепт: " + a.concept, file=sys.stderr)
            return 3
        data = dict(data, concepts=[c for c in data["concepts"] if c["id"] == a.concept])
    rows = coverage(data, labels)
    return _print(a, rows, coverage_text(rows, labels))


def cmd_multiply(a):
    path = Path(getattr(a, "concepts", "") or CONCEPTS)
    if not path.exists():
        print("нет банка концептов формата: " + str(path), file=sys.stderr)
        return 3
    concept = next((c for c in load_concepts(path)["concepts"] if c["id"] == a.concept), None)
    if concept is None:
        print("неизвестный концепт: " + a.concept, file=sys.stderr)
        return 3
    variants = [x.strip() for x in a.variants.split(",") if x.strip()] if a.variants else None
    directions = [x.strip() for x in (getattr(a, "directions", "") or "").split(",") if x.strip()]
    out = Path(a.out)
    drawn = drawn_variants(out) if getattr(a, "not_drawn", False) else set()
    ids = [v["id"] for v in concept["variants"]
           if (not variants or v["id"] in variants) and (not directions or v.get("direction") in directions) and v["id"] not in drawn]
    if not ids:
        print("нечего рисовать: все варианты уже есть")
        return 0
    picks = concept_picks(concept, ids)
    if not picks:
        print("у концепта нет таких вариантов: " + a.concept, file=sys.stderr)
        return 3
    bad = checks(picks, one_format=True)
    bad += label_errors(concept)
    sys.path.insert(0, str(ROOT))
    from outputs import copy_policy
    for p in picks:
        rules = copy_policy(dict(copy=dict(hook=p["hook"], sub=p["why"], cta=p["cta"], labels=[]), hook=p["hook"], angle=p["direction"], persona=None))
        if rules:
            bad.append(f'{p["recipe"]}: {rules}: {p["hook"]} | {p["why"]} | {p["cta"]}')
    lines = [f'{p["recipe"]} · {p["direction"]} · {p["angle"]} | {p["hook"]} | {p["why"]} | {p["cta"]}' for p in picks]
    if bad:
        print("\n".join(lines))
        print("ПРОВЕРКИ НЕ ПРОЙДЕНЫ:\n" + "\n".join(bad), file=sys.stderr)
        return 2
    if not a.batch_id:
        return _print(a, picks, "\n".join(lines) + "\nПросмотр. Партию пишет --batch-id с --reviewer и --evidence.")
    if os.environ.get("FACTORY_UNATTENDED"):
        print("в автономном запуске партия по этой команде не пишется: нужны слова Max", file=sys.stderr)
        return 3
    if not (a.reviewer and a.evidence and a.evidence.strip()):
        print("нужны --reviewer и --evidence: настоящие слова Max", file=sys.stderr)
        return 3
    if not re.fullmatch(r"[A-Z]{2}-\d{8}-\d{2}", a.batch_id) and a.batch_id != "auto":
        print("--batch-id вида MX-20261103-01", file=sys.stderr)
        return 3
    passed = meaning_gate(a)
    if passed is None:
        return 3
    from core import next_creative_number
    if a.batch_id == "auto":
        a.batch_id = next_batch_id(out, date.today())
    bdir = out / a.batch_id
    if bdir.exists():
        print("партия уже есть: " + str(bdir), file=sys.stderr)
        return 3
    state = Path(getattr(a, "state", ROOT / "state"))
    start = next_creative_number(out, None, "MX", state)
    batch = build_batch(picks, a.batch_id, picks[0]["direction"], a.reviewer, a.evidence, start)
    by_id = {v["id"]: v for v in concept["variants"]}
    # Партия может смешивать боли: угол у каждой позиции свой, а концепт формата один на всю партию.
    for item, p in zip(batch["items"], picks):
        item["angle"] = p["direction"]
        item["labels_standard"] = dict(format=concept.get("label_format"), direction=by_id[p["recipe"]]["direction"], angle=p["angle"])
        item["reference"] = concept.get("reference") or {}
        item["scene_source"] = "format_concept:" + p["recipe"]
    bad = preflight(batch, bdir)
    if bad:
        print("\n".join(lines))
        print("ПРОВЕРКИ НЕ ПРОЙДЕНЫ:\n" + "\n".join(bad), file=sys.stderr)
        return 2
    batch.update(passed)
    bdir.mkdir(parents=True)
    (bdir / "batch.json").write_text(json.dumps(batch, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))
    print(f'Партия {bdir}. Дальше: {gen_command(bdir, state, out, len(picks))}')
    return 0


SAMPLES = ROOT / "format_samples"
GROUP_A = ["manual", "fyxer", "ourplace", "patel", "butcher", "hoot", "rocket", "superside", "seed", "fiverr2", "prose", "calm", "bark", "mammoth", "noom", "headspace", "hers", "pixel", "primal", "armra2"]
GROUP_B = ["mind", "ag1list", "ag1week", "ryze", "upwork", "vista", "clickup", "qure", "hum", "burga", "hawke", "sans", "byredo", "liven", "onnit", "flow", "grove", "rheal", "loop", "stone", "atlas", "orgain", "bonobos", "motion", "function"]
GROUP_C = ["cat", "billo", "ollie", "bb", "hollow"]


def sample_command(key):
    """Какой скрипт рисует образец. Модель не вызывается: основа уже готова, текст ставит браузер."""
    if key in GROUP_A:
        return ["render_20.py", key]
    if key in GROUP_B:
        return ["render_25b.py", key]
    if key == "hollow":
        return ["hollow_more.py", "render"]
    if key in GROUP_C:
        return ["tpl_round3.py"]
    return None


def cmd_samples(a):
    value = dict(sample_keys=GROUP_C + GROUP_A + GROUP_B)
    return _print(a, value, "\n".join(value["sample_keys"]))


def cmd_draw(a):
    import subprocess
    cmd = sample_command(a.sample)
    if not cmd:
        print("неизвестный образец: " + a.sample, file=sys.stderr)
        return 3
    passed = meaning_gate(a)
    if passed is None:
        return 3
    print("Разбор смысла: " + (passed.get("meaning") or "обход, причина: " + passed.get("no_meaning", "")))
    r = subprocess.run([sys.executable, *cmd], cwd=SAMPLES, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=a.timeout)
    print((r.stdout or "")[-1500:])
    if r.returncode or "ЗАМЕЧАНИЕ" in (r.stdout or ""):
        print((r.stderr or "")[-800:], file=sys.stderr)
        return 2
    print("Картинки: " + str(SAMPLES / "out") + ". Перед показом: рядом с образцом и matrix meaning.")
    return 0


def register(sp, common=None):
    parser = sp.add_parser("matrix", help="static by Max's method: one pain in many executions, style from competitors; plan and checks, no spend")
    actions = parser.add_subparsers(dest="matrix_action", required=True)
    p = actions.add_parser("samples", help="samples drawn from a measured template, no model and no money")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_samples)
    p = actions.add_parser("draw", help="draw six directions of one sample: same base, exact text set by the browser")
    p.add_argument("--sample", required=True, help="sample key from matrix samples, like cat or noom")
    p.add_argument("--meaning", default="", help="meaning card approved by a human")
    p.add_argument("--no-meaning", default="", help="skip the meaning review, with the reason")
    p.add_argument("--timeout", type=int, default=900, help="seconds to wait for the browser")
    p.set_defaults(fn=cmd_draw)
    import copy_meaning
    copy_meaning.register(actions)
    import trends
    trends.register(actions)
    import adapt_static
    adapt_static.register(actions)
    import adheart_search
    adheart_search.register(actions)
    import meaning_chain_tool
    meaning_chain_tool.register(actions)
    import static_cards
    static_cards.register(actions)
    p = actions.add_parser("list", help="pains, recipes, executions")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_list)
    p = actions.add_parser("refs", help="long-running competitor statics for a pain, one per format (AdRadar, read only)")
    p.add_argument("--direction", required=True, help="pain: spam_calls, scammers, leaks, data_brokers, fake_sites, identity_theft")
    p.add_argument("--limit", type=int, default=12, help="how many formats to show")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_refs)
    p = actions.add_parser("plan", help="preview a batch for a pain and run the checks; --batch-id writes it")
    p.add_argument("--direction", required=True, help="pain: spam_calls, scammers, leaks, data_brokers, fake_sites, identity_theft")
    p.add_argument("--n", type=int, default=8, help="images in the batch")
    p.add_argument("--fresh", action="store_true", help="only move executions from other pains")
    p.add_argument("--executions", default="", help="comma list: only these executions")
    p.add_argument("--exclude", default="", help="recipe ids to skip")
    p.add_argument("--runneth", action="store_true", help="only formats that lead Runneth across all niches, best first")
    p.add_argument("--batch-id", default="", help="write the batch under this id, like MX-20261103-01, or auto for the next free MX-<today>-NN")
    p.add_argument("--reviewer", default="", help="who approved the copy")
    p.add_argument("--evidence", default="", help="Max's actual words")
    p.add_argument("--meaning", default="", help="meaning card approved by a human, needed to write a batch")
    p.add_argument("--no-meaning", default="", help="skip the meaning review: the reason is written into the batch")
    p.add_argument("--out", default=str(ROOT / "out"), help="batches folder")
    p.add_argument("--state", default=str(ROOT / "state"), help="factory state folder")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_plan)
    p = actions.add_parser("formats", help="Runneth format bank: medium, funnel and how many static examples each format has")
    p.add_argument("--static", action="store_true", help="only formats a static image can carry")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_formats)
    p = actions.add_parser("format", help="one Runneth format: definition, when to use, funnel, refresh and static examples")
    p.add_argument("--slug", required=True, help="format slug from the bank, like statistic or meme")
    p.add_argument("--limit", type=int, default=5, help="how many static examples to show")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_format)
    p = actions.add_parser("concepts", help="format concepts from presets/format_concepts.json: Runneth format, reference brand, how many variants")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_concepts)
    p = actions.add_parser("coverage", help="concept × direction: how many variants in each of the 7 directions and what is missing")
    p.add_argument("--concept", default="", help="only this concept, like FC02")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_coverage)
    p = actions.add_parser("multiply", help="one format in many angles: preview and checks; --batch-id writes the batch")
    p.add_argument("--concept", required=True, help="concept id from presets/format_concepts.json, like FC01")
    p.add_argument("--variants", default="", help="comma list: only these variant ids, like FC01_1,FC01_3")
    p.add_argument("--directions", default="", help="comma list: only variants in these direction codes, like SP,LK")
    p.add_argument("--not-drawn", action="store_true", help="skip variants already drawn: a batch.json under --out has format_concept:<variant id> and img/<item id>.png next to it")
    p.add_argument("--batch-id", default="", help="write the batch under this id, like MX-20261103-01, or auto for the next free MX-<today>-NN")
    p.add_argument("--reviewer", default="", help="who approved the copy")
    p.add_argument("--evidence", default="", help="Max's actual words")
    p.add_argument("--meaning", default="", help="meaning card approved by a human, needed to write a batch")
    p.add_argument("--no-meaning", default="", help="skip the meaning review: the reason is written into the batch")
    p.add_argument("--out", default=str(ROOT / "out"), help="batches folder")
    p.add_argument("--state", default=str(ROOT / "state"), help="factory state folder")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(fn=cmd_multiply)
