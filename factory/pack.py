# -*- coding: utf-8 -*-
"""Chat packs over the existing concept planner; no preset or rendering rules."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import shlex
import sys
from pathlib import Path

import concepts as C
from core import (EXIT_ARGS, EXIT_GUARDRAIL, EXIT_RESULTS, _batch, load_registry,
                  next_batch_id, now_iso, read_json, state_lock, write_json)
from prompt_builder import GuardrailError, load_presets
from production import request_key

AXIS_RU = dict(hook="хук", persona="персона", style="стиль", scene="сцена", emotion="эмоция",
               format="формат", ratio="пропорции", archetype="архетип", text_density="объём текста",
               text_side="положение текста", framing="кадрирование", vibe="типаж", brand="бренд", formula="формула", model="модель")
AXIS_WITH_RU = dict(hook="хуком", persona="персоной", style="стилем", scene="сценой", emotion="эмоцией",
                    format="форматом", ratio="пропорциями", archetype="архетипом", text_density="объёмом текста",
                    text_side="положением текста", framing="кадрированием", vibe="типажом", brand="брендом", formula="формулой", model="моделью")
LABELS = {
    "emotion": dict(annoyed="раздражённая", worried="тревожная", ashamed="смущённая", determined="решительная",
                    relieved="облегчение", in_control="уверенная", calm="спокойная", tired_knowing="усталая",
                    skeptical="скептическая", ashamed_but_composed="смущённая, собранная", shaken_but_relieved="потрясение и облегчение"),
    "scene": dict(zip([f"S{i:02}" for i in range(1, 19)], ["Телефон экраном вниз на рассвете", "Телефон спустя недели",
        "Стопка неизвестных вызовов", "Телефонная книга и планшет", "Бумаги своими руками", "Календарь повторных проверок",
        "Помощь у ноутбука", "Табличка на крыльце и звонок", "Иллюстрация запроса", "Ожидание врача", "Звонящий и герой",
        "Признание с телефоном", "Список испробованных способов", "Прямое уведомление", "Новый дом, незнакомый звонящий",
        "Один номер на десятилетия", "Ограничения запрета звонков", "Блокировка и источник: типографика"])),
    "persona": dict(woman_55="Женщина 60–72 лет", man_48="Мужчина 50–62 лет", mom_38="Дочь 40–50 лет",
                    grandpa_68="Мужчина 68–78 лет", woman_29="Женщина 25–34 лет", dad_52="Взрослый ребёнок 42–58 лет",
                    widower_62="Одинокий мужчина 58–68 лет", grandma_74="Женщина 72–80 лет"),
    "style": dict(iphone_ugc="Фото на смартфон", editorial="Редакционное фото", dark_dramatic="Тёмный драматичный",
                  flat_illustration="Плоская иллюстрация", screenshot_ui="Интерфейс", flash_lit="Вспышка",
                  cinematic="Кинематографичный", vintage_film="Плёнка", studio="Студия"),
    "format": dict(character_text="Герой и текст", alert_card="Карточка уведомления", chat_screenshot="Переписка",
                   casting_card="Карточка персонажа", story_note="Заметка-история", before_after="До и после", meme_text="Текстовый мем", ugc_selfie="Селфи", info_grid="Инфографика-коллаж"),
    "archetype": dict(peer="Равный", aspirational="Пример для подражания", expert="Эксперт", striking="Яркий герой", object="Предмет", stylized="Стилизованный герой"),
    "text_density": dict(hook="Только хук", hook_sub="Хук и подзаголовок", hook_sub_cta="Хук, подзаголовок и призыв", explainer="Объяснение", story="История"),
    "text_side": dict(left="Слева", right="Справа", top="Сверху", bottom="Снизу"),
    "framing": dict(headshot="Лицо", half_body="По пояс", full_body="В полный рост"),
    "vibe": dict(african_american="Афроамериканский", east_asian="Восточноазиатский", latino="Латиноамериканский", european="Европейский", south_asian="Южноазиатский", mixed="Смешанный"),
    "brand": dict(on="Включён", off="Выключен"),
    "formula": dict(PAS="Проблема → усиление → решение", BAB="До → после → переход", FAB="Свойства → преимущества → польза", HSO="Хук → история → предложение", contrast="Контраст"),
}
AXIS_RU.update(text_layout='раскладка текста', typography='шрифт', render_style='стиль исполнения')
AXIS_WITH_RU.update(text_layout='раскладкой текста', typography='шрифтом', render_style='стилем исполнения')

LABELS["persona"].update(exposure_woman_75="Женщина, 75 лет", exposure_man_75="Мужчина, 75 лет",
                         exposure_woman_40_50="Женщина, 40–50 лет", exposure_man_40_50="Мужчина, 40–50 лет")
LABELS["scene"]["S19"] = "Дома, смотрит на смартфон"
LABELS["emotion"]["mild_concern"] = "лёгкая обеспокоенность"


def planner():
    return C._planner()


def value_record(presets, axis, value):
    from static_format_plan import value_label
    label = value_label(presets, axis, value)
    if label is not None:
        return {'id': value, 'label_ru': label}
    if axis == "hook":
        h = next((hook for hook in presets["hooks"] if hook["id"] == value), None) or planner().bank_hook(presets, value) or {}
        text = h.get("text", value)
        return {"id": h.get("id", value), "label_ru": "Хук: " + str(text), "text": text}
    return {"id": value, "label_ru": "Не задано" if value is None else LABELS.get(axis, {}).get(value, "Пропорции " + value if axis == "ratio" else str(value))}


def base_slot(presets, cid, changes=None, ratios=None):
    from static_formats import enabled
    if enabled(changes=changes):
        from static_format_plan import base_snapshot, as_slot
        card = next(c for c in presets['concepts'] if c['id'] == cid)
        return card, as_slot(base_snapshot(presets, cid, changes, (ratios or [None])[0]))
    errors = C.validate_concepts(presets)
    if errors:
        raise SystemExit("Invalid concept library: " + "; ".join(errors))
    card = next((c for c in C.load_concepts(presets) if c["id"] == cid), None)
    if not card:
        raise SystemExit(f"Unknown concept {cid}")
    ratios = ratios or presets["models"]["ratios"]
    changes = changes or {}
    parent = presets.get('_like_parent') or {}
    inherited = parent.get('effective_snapshot')
    if inherited and parent.get('concept_ref') == cid:
        # Replaying a historical base must not silently activate the newer
        # formula projection or replace its authored body copy.
        actual = {axis: value for axis, value in changes.items()
                  if str(value_record(presets, axis, inherited.get(axis))['id']
                         if inherited.get(axis) is not None else 'none') != str(value)}
        with contextlib.redirect_stderr(io.StringIO()):
            return card, C._slots(presets, card, inherited, 1, None, ratios, actual,
                                  frozen_copy=inherited.get('copy'))[0]
    # concept_slots defaults to a hook sweep; a singleton always selects its base.
    with contextlib.redirect_stderr(io.StringIO()):
        slot = C.concept_slots(presets, card, 1, None, ratios, {})[0]
        if changes:
            slot = C._slots(presets, card, slot[2]["effective_snapshot"], 1, None, ratios, changes)[0]
        snapshot = slot[2]["effective_snapshot"]
        # A formula pack must share one implemented base so only TEXT OVERLAY changes.
        if not card.get("grid") and not card.get("text_slots") and not snapshot.get("formula_ast") and "formula" not in changes:
            try:
                projected = C._slots(presets, card, snapshot, 1, None, ratios,
                                     {"formula": snapshot["formula"]})[0]
                item = planner().plan_items(presets, [projected], 1, "AIF", False, None)[0]
                if not C.conflict_flags(presets, item):
                    slot = projected
            except (SystemExit, GuardrailError):
                pass
    return card, slot


def alternatives(presets, card, slot, axis, ratios=None):
    """All explicit one-factor targets, checked by the unchanged rendered oracle."""
    base = slot[2]["effective_snapshot"]
    if card.get("grid") and axis not in ("ratio", "model"):
        return [], [{"id": base.get(axis), "reason": "info_grid supports ratio/model only; authored staging and copy are fixed"}]
    ratios = ratios or presets["models"]["ratios"]
    values = (["PAS", "BAB", "FAB", "HSO", "contrast"] if axis == "formula" else
              C.explicit_candidates(presets, card, base, axis, ratios))
    options, refused = [], []
    base_item = planner().plan_items(presets, [slot], 1, "AIF", False, None)[0]
    seen = {base_item["prompt"]}
    for value in dict.fromkeys(values):
        if value == base.get(axis):
            continue
        target = value_record(presets, axis, value)
        change = {axis: str(target["id"]) if target["id"] is not None else "none"}
        if axis != "brand":
            change["brand"] = base["brand"]  # keep implicit brand activation from adding a factor
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                candidate = C._slots(presets, card, base, 1, None, ratios, change)[0]
            snap = candidate[2]["effective_snapshot"]
            if set(C.snapshot_diff(base, snap)) != {axis}:
                raise SystemExit("The target also changes another element; repair requires multiple --change values")
            item = planner().plan_items(presets, [candidate], 1, "AIF", False, None)[0]
            _, blocks = planner().lint_items([item], presets, False)
            flags = C.conflict_flags(presets, item) + C.attribution_flags(base_item, item)
            if blocks or flags:
                raise SystemExit("; ".join(blocks + flags))
            if item["prompt"] in seen and not (card.get("grid") and axis == "model"):
                raise SystemExit("the change does not alter the prompt")
            options.append((target, candidate))
            seen.add(item["prompt"])
        except (SystemExit, GuardrailError) as exc:
            refused.append({**target, "reason": str(exc)})
    return options, refused


def change_values(presets, changes):
    return {axis: str(value_record(presets, axis, value)["id"]) if value is not None else "none"
            for axis, value in changes.items()}


def menu_alternatives(presets, card, slot, axis, opts, refused, ratios):
    """Repairs are base controls, never mislabeled one-factor experiments."""
    base = slot[2]["effective_snapshot"]
    records, unavailable = [], []
    for record, _ in opts:
        change = {axis: record["id"]}
        if axis != "brand":
            change["brand"] = base["brand"]
        records.append({**record, "change": change_values(presets, change), "companion_changes": {}})
    for record in refused:
        target = record.get("text", record["id"])
        repair = C.transition_changes(presets, card, base, axis, target) if axis != "formula" else None
        if not repair:
            reason = record["reason"]
            if reason == "attribution_truth":
                reason = "Изменение перестраивает также композицию/героя; совместимый набор --change не найден"
            unavailable.append({**record, "reason": reason})
            continue
        reason = record["reason"]
        # Enabling authored controls may also rebuild composition/hero directives.
        # Make brand activation explicit instead of hiding it as an implicit factor.
        trials = [repair]
        if base.get("brand") == "off" and axis != "brand":
            trials.append({**repair, "brand": "on"})
        for trial in trials:
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    candidate = C._slots(presets, card, base, 1, None, ratios, change_values(presets, trial))[0]
                snap = candidate[2]["effective_snapshot"]
                diff = C.snapshot_diff(base, snap)
                if snap.get(axis) != target:
                    raise SystemExit("Requested target was changed by the repair")
                item = planner().plan_items(presets, [candidate], 1, "AIF", False, None)[0]
                base_item = planner().plan_items(presets, [slot], 1, "AIF", False, None)[0]
                _, blocks = planner().lint_items([item], presets, False)
                flags = C.conflict_flags(presets, item)
                if len(diff) == 1:
                    flags += C.attribution_flags(base_item, item)
                if flags or blocks or item["prompt"] == base_item["prompt"]:
                    raise SystemExit("; ".join(flags + blocks) or "the change does not alter the prompt")
                exact = change_values(presets, {key: pair[1] for key, pair in diff.items()})
                if axis != "brand":
                    exact["brand"] = snap["brand"]
                # Re-execute the advertised set, including formula and brand controls.
                with contextlib.redirect_stderr(io.StringIO()):
                    replay = C._slots(presets, card, base, 1, None, ratios, exact)[0]
                if planner().plan_items(presets, [replay], 1, "AIF", False, None)[0]["prompt"] != item["prompt"]:
                    raise SystemExit("Repair cannot be reproduced by explicit --change values")
                records.append({key: value for key, value in record.items() if key != "reason"} |
                               {"change": exact, "companion_changes": {key: value for key, value in exact.items()
                                if key != axis and key in diff}})
                break
            except (SystemExit, GuardrailError) as exc:
                reason = str(exc)
        else:
            if reason == "attribution_truth":
                reason = "Изменение перестраивает также композицию/героя; совместимый набор --change не найден"
            unavailable.append({**record, "reason": reason})
    return records, unavailable


def rank_options(presets, card, base, axis, records):
    if axis == "hook":
        order = {hook["id"]: i for i, hook in enumerate(planner().rank_hooks(presets["hooks"]))}
        return sorted(records, key=lambda record: order.get(record["id"], len(order)))
    preferred = C._candidates(presets, card, base, axis, presets["models"]["ratios"])
    order = {value: i for i, value in reversed(list(enumerate(preferred)))}
    return sorted(records, key=lambda record: (bool(record.get("companion_changes")),
                                               order.get(record["id"], len(order))))


def menu(presets, cid, changes=None, ratios=None, companions=True):
    from static_formats import enabled
    if enabled(changes=changes):
        from static_format_plan import menu
        return menu(presets,cid,changes,ratios)
    card, slot = base_slot(presets, cid, changes, ratios)
    elements, candidates = [], {}
    for axis in C.PLANNING_AXES:
        opts, refused = alternatives(presets, card, slot, axis, ratios)
        if axis == "hook":
            order = {h["id"]: i for i, h in enumerate(planner().rank_hooks(presets["hooks"]))}
            opts.sort(key=lambda pair: order.get(pair[0]["id"], len(order)))
        candidates[axis] = opts
        records = [record for record, _ in opts]
        if companions:
            records, refused = menu_alternatives(presets, card, slot, axis, opts, refused,
                                                 ratios or presets["models"]["ratios"])
        records = rank_options(presets, card, slot[2]["effective_snapshot"], axis, records)
        elements.append({"axis": axis, "label_ru": AXIS_RU[axis],
                         "current": value_record(presets, axis, slot[2]["effective_snapshot"].get(axis)),
                         "changeable": bool(records), "needs_paid_image": True,
                         "alternatives": records, "refused": refused,
                         "top": records[:5], "more_count": max(0, len(records) - 5)})
    result = {"concept": cid, "elements": elements, "refs": __import__("refs").capabilities()}
    if card.get("grid"):
        result["status"] = card["status"]
    return result, card, slot, candidates


def refusal(presets, card, slot, axis, candidates, need=1):
    opts, refused = alternatives(presets, card, slot, axis)
    reason = refused[0]["reason"] if refused else "No compatible distinct variations"
    repair = None
    if refused and axis != "formula":
        target = refused[0].get("text", refused[0]["id"])
        repair = C.transition_changes(presets, card, slot[2]["effective_snapshot"], axis, target)
    nearest = next((a for a in ("scene", "style", "hook", "formula", "emotion") if a != axis and candidates.get(a)), None)
    suffix = "; repair: " + " ".join(f"--change {a}={v if v is not None else 'none'}" for a, v in repair.items()) if repair else ""
    return f"Cannot vary {axis}: {len(opts)} valid alternatives, need {need}; {reason}{suffix}" + (f"; nearest alternative: --vary {nearest}" if nearest else "")


def plan_pack(presets, concept, changes, ratios_arg, size, vary=None, mix=None, model=None, rebase=False, max_credits=None,
              out=None, state=None, write=True, log=None, prompt_rev=None, disclosure=None, refs=None, parent=None, values=None, mode='test'):
    """The planning body of `pack`, shared with the studio (BRIEF-35). write=False plans the same batch without writing anything
    (the studio compares that plan with the agreed order card before any money). size 1 = the base alone (a sample) for every
    concept; if that base is already planned, no new batch is made and `existing_base` says where it is."""
    from production import configure
    from static_formats import enabled
    if enabled(changes=changes, mode=mode) or vary in ('text_layout', 'typography', 'render_style'):
        from static_format_plan import plan_pack as plan_formats
        return plan_formats(presets,concept,changes,ratios_arg,size,vary,mix,model,rebase,max_credits,out,state,write,mode,values)
    if any(v is not None for v in (prompt_rev, disclosure, refs, parent)) or "_production" not in presets:
        presets = configure(presets, prompt_rev, disclosure, refs, parent)
    log = log or sys.stdout
    is_grid = any(c.get("grid") for c in presets["concepts"] if c["id"] == concept)
    if not (1 <= size <= 9 if is_grid else 1 <= size <= 6):
        raise SystemExit("--size must be 1..6 (1 = sample: the base only; recommended pack 3–4)")
    if size == 1 and (vary or mix):
        raise SystemExit("--size 1 is the base alone; --vary/--mix need a pack of 2 or more")
    if size not in (1, 3, 4):
        print("warning: рекомендуемый размер пакета 3–4", file=sys.stderr)
    ratios = planner().parse_ratios(ratios_arg or ("9:16,4:5" if is_grid else "1:1"), presets)
    data, card, slot, candidates = menu(presets, concept, changes, ratios, companions=False)
    if values is None:
        candidates['persona'] = [pair for pair in candidates['persona'] if not (
            presets['personas'].get(pair[0]['id'], {}).get('custom') and
            not presets['personas'][pair[0]['id']].get('dossier'))]
    if is_grid and vary == "model" and model:
        raise SystemExit("--vary model cannot be combined with --model; use --change model=profile")
    casts = C.authored_pack_values(card)
    authored_axis = (card.get("studio_fixed") or {}).get("pack_axis")
    if casts and model != "chatgpt":
        raise SystemExit("Approved character concept requires the ChatGPT subscription profile")
    if casts and size > 1 and (vary != authored_axis or mix or values != casts or size != len(casts)):
        raise SystemExit("Approved character pack requires explicit exact persona values including the sample; no default or cosmetic delta")
    if size == 1:
        axes = []
    elif vary:
        axes = [vary] * (size - 1)
    elif mix:
        axes = [x.strip() for x in mix.split(",")]
        if len(axes) != size - 1 or len(set(axes)) != len(axes) or any(x not in C.PLANNING_AXES for x in axes):
            raise SystemExit("--mix requires size-1 distinct known axes (one per variation)")
    else:
        preferred = ("hook", "emotion" if slot[2]["effective_snapshot"]["persona"] else "scene", "formula", "scene", "style", "persona", "ratio") + C.PLANNING_AXES
        axes = list(dict.fromkeys(x for x in preferred if candidates[x]))[:size - 1]
        if len(axes) != size - 1:
            raise SystemExit("Not enough valid axes for this pack; lower --size")
        print("default mix: " + ",".join(axes), file=log)
    if is_grid and model and "model" in axes:
        raise SystemExit("model variation cannot be combined with --model; use --change model=profile")
    if values is not None:
        if not vary or mix or len(values) != size or len(set(values)) != size:
            raise SystemExit("Explicit pack values need one axis, size entries including the base, and no duplicates")
        base_value = slot[2]["effective_snapshot"].get("hook_id" if vary == "hook" else vary)
        if values[0] != base_value:
            raise SystemExit("First explicit pack value must match the sample")
    slots, used = [slot], {}
    for index, axis in enumerate(axes, 1):
        pos = used.get(axis, 0)
        if pos >= len(candidates[axis]):
            raise SystemExit(refusal(presets, card, slot, axis, candidates, axes.count(axis)))
        if values is not None:
            target = values[index]
            chosen = next((candidate[1] for candidate in candidates[axis]
                           if candidate[1][2]["effective_snapshot"].get("hook_id" if axis == "hook" else axis) == target), None)
            if chosen is None:
                raise SystemExit(f"Explicit {axis}={target} is not a compatible one-factor variation")
            slots.append(chosen)
        else:
            slots.append(candidates[axis][pos][1])
        used[axis] = pos + 1
    f, out, state = planner(), Path(out), Path(state)
    lock_out = state_lock(out) if write else contextlib.nullcontext()
    from core import numbering_lock
    with numbering_lock(out, state) if write else contextlib.nullcontext(), lock_out:
        registry = load_registry(state)
        planned = f.planned_batches(out)
        existing = {}
        for path, previous in planned:
            for it in previous["items"]:
                existing.setdefault(request_key(it), (path.parent, it))
        items = f.plan_items(presets, slots, f.next_concept_number(out, registry, "AIF", state), "AIF", False, model)
        if len(items) != size:
            raise SystemExit("Distinct prompts do not fill the requested pack")
        reused = existing.get(request_key(items[0]))
        base = items[0]
        ready, reason = None, None
        if reused and not rebase:
            base = reused[1]
            items[0] = base.copy()
            ready, reason = base_readiness(registry["items"].get(base["id"]), reused[0].name, reused[0])
            if size == 1:
                return {"batch": None, "axes": [], "base_item": base,
                        "existing_base": {"id": base["id"], "batch": reused[0].name, "ready": ready, "status": reason, "item": base}}
            if not ready:
                print(f"база {base['id']} спланирована в {reused[0].name}, но не готова ({reason}): сгенерируйте её батч (своя кнопка) или --rebase", file=sys.stderr)
        elif reused:
            if write:
                f.reserve_iterations(items[:1], reused[1], out, registry)
            items[0]["reroll"] = True
            items[0]["same_prompt"] = True
            items[0]["parent_id"] = reused[1]["id"]
        f.attribute_experiments(items, [("base", None, 0, 1)] + [(f"{axis}-{i}", "base", i, i+1) for i, axis in enumerate(axes, 1)])
        items[0].update(kind="base", changed={}, vary=None)
        for i, axis in enumerate(axes, 1):
            items[i]["vary"] = axis
            if set(items[i]["changed"]) != {axis}:
                raise GuardrailError("Pack attribution has more than one factor")
            flags = C.attribution_flags(items[0], items[i])
            if flags:
                raise GuardrailError("; ".join(flags))
        for i, it in enumerate(items):
            if i and not is_grid and request_key(it) in existing:
                raise SystemExit(f"Prompt already planned as {existing[request_key(it)][1]['id']}; duplicate refused")
            flags = C.conflict_flags(presets, it)
            if flags:
                raise GuardrailError("Semantic audit blocked: " + "; ".join(flags))
        _, blocks = f.lint_items(items, presets, False)
        if blocks:
            raise GuardrailError("Dossier compliance lint blocked: " + "; ".join(blocks))
        pack = {"concept": concept, "size": size, "axes": axes}
        if size == 1 and not is_grid:
            pack["sample"] = True
        if reused and not rebase:
            pack.update(base_ref=base["id"], base_batch=reused[0].name, base_ready=ready, base_status=reason)
            items = items[1:]
            print(f"{base['id']}: база (уже есть), без новой платной картинки", file=log)
        for i, it in enumerate(items):
            it["index"] = i
        est = sum(it["est_credits"] for it in items)
        cap = max_credits if max_credits is not None else presets["models"]["max_credits_per_batch"]
        if est > cap:
            raise SystemExit(f"Batch would cost ~{est} credits, above the cap of {cap}")
        created = now_iso()
        bid = next_batch_id(out, created[:10].replace("-", ""))
        batch = dict(batch_id=bid, created=created, prefix="AIF", presets_hash=f.presets_fingerprint(),
                     planner_version=f.PLANNER_VERSION, est_credits=est, items=items,
                     pack=pack)
        if items and all(it["model"] == "chatgpt_imagegen" for it in items):
            pack.update(summary=f"{len(items)} картинок по подписке · 0 кр.",
                        generate_button=f"Сгенерить ({len(items)} картинок по подписке · 0 кр.)",
                        generate_command=f"gen --confirm-images {len(items)}")
        if write:
            __import__('core').reserve_numbers(out, items, state)
            write_json(out / bid / "batch.json", batch)
    return {"batch": batch, "axes": axes, "existing_base": None, "base_item": base}


def cmd_pack(a):
    try:
        presets = load_presets()
        if a.action == "options":
            if not a.id:
                raise SystemExit("pack options requires a concept id")
            changes = C.parse_changes(a.change or [])
            if getattr(a,'mode','test')=='showcase':changes.setdefault('format','F43')
            data, _, _, _ = menu(presets, a.id, changes)
            if a.axis:
                data["elements"] = [el for el in data["elements"] if el["axis"] == a.axis]
            if a.json:
                print(json.dumps(data, ensure_ascii=False, indent=1))
            else:
                from static_formats import enabled
                print(f"{a.id}: сцена без текста и локальный оверлей; 0 кредитов" if enabled(changes=changes) else f"{a.id}: все изменения требуют новой платной картинки")
                print('refs: до 3 изображений; роли layout, style, identity (только разрешённые при регистрации)')
                for ref in data['refs']['items']:
                    print(f"  {ref['id']}: {', '.join(ref['allowed_roles'])}")
                for el in data["elements"]:
                    print(f"{el['axis']} ({el['label_ru']}): {el['current']['id']} — {el['current']['label_ru']}")
                    for v in el["alternatives"] if a.all else el["top"]:
                        companions = ", ".join(AXIS_WITH_RU[key] + ": " + value_record(presets, key, None if value == "none" else value)["label_ru"]
                                               for key, value in v["companion_changes"].items())
                        command = " ".join(f"--change {key}={value}" for key, value in v["change"].items())
                        print(f"  {v['id']}: {v['label_ru']}" + (f" — вместе с {companions}" if companions else "") + f"; {command}")
                    for v in el["refused"]:
                        print(f"  {v['id']}: {v.get('label_ru', v['id'])} — недоступно: {v['reason']}")
                    if not a.all and el["more_count"]:
                        print(f"  ещё {el['more_count']}: pack options {a.id} --axis {el['axis']} --all")
            return 0
        from production import cli_controls
        parent = selected_item(a) if a.action == "like" and a.id and a.batch else None
        presets = cli_controls(a, presets, parent)
        planner().check_static_planning(presets, a.model)
        if a.action == "like":
            if not a.id or not a.batch:
                raise SystemExit("pack like requires an item id and --batch <dir>")
            parent = selected_item(a)
            cid, changes, companions = resolved_controls(presets, parent, C.parse_changes(a.change))
            if companions:
                print("companion changes: " + ", ".join(f"{k}={v}" for k, v in companions.items()), file=sys.stderr)
            a = argparse.Namespace(**vars(a))
            a.concept, a.action = cid, None
            a.change = [f"{k}={v}" for k, v in changes.items()]
            a.ratios = a.ratios or parent["effective_snapshot"]["ratio"]
            if not a.model:
                # A new pack follows static_default; old batch items stay untouched.
                changes.pop("model", None)
                a.change = [f"{k}={v}" for k, v in changes.items()]
        if a.action or not a.concept:
            raise SystemExit("Use pack --concept C01, pack options C01 or pack like <id> --batch <dir>")
        if a.axis or a.all:
            raise SystemExit("--axis/--all require pack options")
        result = plan_pack(presets, a.concept, C.parse_changes(a.change), a.ratios, a.size, a.vary, a.mix, a.model,
                           a.rebase, a.max_credits, Path(a.out), Path(a.state), write=True, log=sys.stderr if a.json else sys.stdout, mode=getattr(a,'mode','test'))
        batch = result["batch"]
        if batch is None:
            existing = result["existing_base"]
            msg = (f"образец уже спланирован: {existing['id']} в {existing['batch']} ("
                   + ("готов" if existing["ready"] else f"не готов: {existing['status']}") + "); новый батч не нужен")
            if a.json:
                print(json.dumps({"sample_existing": {k: v for k, v in existing.items() if k != "item"}}, ensure_ascii=False, indent=1))
            else:
                print(msg)
            return 0
        bid, est, items, out = batch["batch_id"], batch["est_credits"], batch["items"], Path(a.out)
        if a.json:
            print(json.dumps(batch, ensure_ascii=False, indent=1))
        else:
            price = (f"{len(items)} картинок по подписке · 0 кр." if items and all(it["model"] == "chatgpt_imagegen" for it in items)
                     else f"{len(items)} items, ~{est} credits")
            print(f"{bid}: {price} -> {out / bid / 'batch.json'}")
        return 0
    except GuardrailError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_GUARDRAIL
    except (OSError, ValueError, TimeoutError) as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_RESULTS
    except SystemExit as exc:
        if not isinstance(exc.code, str):
            raise
        print(exc.code, file=sys.stderr)
        return EXIT_ARGS


def caption(presets, item):
    if item.get('profile_id'):
        return ' · '.join((item['profile_id'], item.get('persona') or 'без людей', item.get('scene') or '—', item['style']))
    changed = item.get("changed", {})
    if item.get("copy", {}).get("tiles"):
        from outputs import tile_text
        return ("????" if not changed else "; ".join(AXIS_RU.get(a,a) for a in changed)) + "\n" + tile_text(item)
    if not changed:
        return "база"
    return "; ".join(AXIS_RU.get(axis, axis) + ": " + value_record(presets, axis, pair[1])["label_ru"].removeprefix("Хук: ")
                     for axis, pair in changed.items())[:120]


def base_issues(rec):
    issues = []
    if rec.get("text_check", {}).get("status") == "fail" or "text_fail" in rec.get("risk_flags", []):
        issues.append("text_fail")
    if "image_error" in rec.get("risk_flags", []) or rec.get("image", {}).get("error"):
        issues.append("image_error")
    if rec.get("status") == "failed":
        issues.append(rec.get("error") or "failed")
    return issues


def base_readiness(rec, batch_id, bdir=None):
    if not rec:
        return False, "not ingested"
    issues = base_issues(rec)
    if rec.get("status") != "completed":
        return False, ", ".join(issues) or rec.get("status") or "not_completed"
    if rec.get("batch_id") != batch_id:
        return False, "stale batch binding"
    if bdir is not None and not (rec.get("local_path") and (Path(bdir) / rec["local_path"]).is_file()):
        return False, "file missing"  # a completed record whose PNG is gone is not a ready base (Codex REVIEW-35-final Д6)
    return (False, ", ".join(issues)) if issues else (True, "completed")


def referenced_base(bdir, batch):
    """Resolve only a real item in a sibling batch; never trust a supplied path."""
    info = batch.get("pack", {})
    iid = info.get("base_ref")
    if not iid:
        return None
    for path, b in planner().planned_batches(Path(bdir).parent):
        if b["batch_id"] == info.get("base_batch") and path.parent.name == info.get("base_batch"):
            item = next((it for it in b["items"] if it["id"] == iid), None)
            if item:
                return path.parent, b, item
    raise ValueError(f"Referenced base {iid} is missing from its source batch")


def album(bdir, state):
    import jobs as J
    import outputs as O
    bdir = Path(bdir).resolve()
    b = _batch(argparse.Namespace(batch=str(bdir)))
    registry, presets = load_registry(Path(state))["items"], load_presets()
    images, blocked = [], []
    source = referenced_base(bdir, b)
    sources = []
    if source:
        source_dir, source_batch, base = source
        sources.append((source_dir, source_batch, base, True))
    sources.extend((bdir, b, item, False) for item in b["items"])
    batch_id = b["batch_id"]
    for bdir, b, item, reused in sources:
        journal = J.load_jobs(bdir, b)
        evidence = J.evidence_map(b, registry, read_json(bdir / "results.json"))
        rec, job = registry.get(item["id"], {}), journal["jobs"].get(str(item["index"]), {})
        path = (bdir / rec["local_path"]).resolve() if rec.get("local_path") else None
        reason = job.get("blocked") or ("disputed job" if job.get("job_id") in journal.get("disputed_jobs", []) else None)
        if evidence[item["index"]]["status"] == "conflict" and not J._resolved(job, evidence[item["index"]]):
            reason = reason or "conflicting sources"
        if rec.get("batch_id") != b["batch_id"] or not rec.get("job_id") or rec.get("job_id") != job.get("job_id"):
            reason = reason or "missing or stale job binding"
        if rec.get("status") != "completed" or job.get("status") != "completed":
            status_reason = rec.get("status") if rec.get("status") != "completed" else job.get("status")
            reason = reason or job.get("error") or rec.get("error") or status_reason or "not_completed"
        if path is None or not O._inside(path, bdir) or path.suffix.lower() != ".png":
            reason = reason or "no safe PNG file"
        qa = O._qa(rec, bdir, item=item)
        if qa != ["ok"]:
            reason = reason or ",".join(qa)
        if not reason and not O.verify_image(path)["ok"]:
            reason = "invalid PNG"
        entry = {"id": item["id"], "path": str(path) if path and not reason else None,
                 "caption_ru": ("база (уже есть)" if base_readiness(rec, b["batch_id"])[0] else "база (не готова)") if reused else caption(presets, item), "text_check": rec.get("text_check", {}).get("status", "unavailable"),
                 "blocked_reason": reason, "hint": f"textcheck --batch {bdir}" if any(f in qa for f in ("text_unchecked", "text_fail", "forbidden_text")) else None}
        if item.get('profile_id'):
            entry['flags'] = rec.get('risk_flags', [])
            if entry['flags']:
                entry['caption_ru'] += ' · ⚠ ' + ','.join(entry['flags'])
        (blocked if reason else images).append(entry)
    return {"batch_id": batch_id, "items": images, "blocked": blocked}


def cmd_album(a):
    try:
        data = album(a.batch, a.state)
        batch = _batch(a)
        if batch.get('mode')=='explore':
            import jobs as J
            s = J.batch_status(batch,J.load_jobs(Path(a.batch),batch),load_registry(Path(a.state))['items'],read_json(Path(a.batch)/'results.json'))
            if not s['all_terminal']:
                raise ValueError('разведка: album только после завершения gen; используйте status')
        if getattr(a,'page',None) is not None:
            import math
            import jobs as J
            batch = _batch(a)
            status = J.batch_status(batch,J.load_jobs(Path(a.batch),batch),load_registry(Path(a.state))['items'],read_json(Path(a.batch)/'results.json'))
            if not status['all_terminal']:
                raise ValueError('album pages: generation has not finished; use status')
            page, per_page = a.page, a.per_page
            if page < 1 or not 1 <= per_page <= 10:
                raise ValueError('--page >= 1; --per-page 1…10')
            ordered = ([data['items'][0]['id']] if batch.get('pack',{}).get('base_ref') and data['items'] else []) + [it['id'] for it in batch['items']]
            pages = math.ceil(len(ordered)/per_page)
            if page > pages:
                raise ValueError(f'страницы {page} нет; всего {pages}')
            selected = set(ordered[(page-1)*per_page:page*per_page])
            data.update(page=page,per_page=per_page,pages=pages,total=len(ordered))
            data['items'] = [row for row in data['items'] if row['id'] in selected]
            data['blocked'] = [row for row in data['blocked'] if row['id'] in selected]
        if a.json:
            print(json.dumps(data, ensure_ascii=False, indent=1))
        else:
            for row in data["items"]:
                print(f"{row['id']} | {row['caption_ru']} | {row['path']} | text_check={row['text_check']}")
            for row in data["blocked"]:
                print(f"BLOCKED {row['id']}: {row['blocked_reason']}" + (f"; {row['hint']}" if row.get("hint") else ""))
        return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_RESULTS


def selected_item(a):
    b = _batch(a)
    parent = next((it for it in b["items"] if it["id"] == a.id), None)
    if parent is None and b.get("pack", {}).get("base_ref") == a.id:
        _, _, parent = referenced_base(Path(a.batch), b)
    if parent is None:
        raise SystemExit("id is not in this batch")
    return parent


def resolved_controls(presets, parent, more):
    """Replay every parent control, repairing a single incompatible override."""
    snapshot, cid = parent.get("effective_snapshot"), parent.get("concept_ref")
    if not snapshot or not cid:
        raise SystemExit(f"Item has no effective_snapshot/concept_ref; use iterate --from {parent['id']} --change axis=value")
    if snapshot.get("grid_recipe"):
        changes = {axis: snapshot[axis] for axis in ("ratio", "model")}
        changes["model"] = next((k for k in ("default", "alt", "grid", "chatgpt") if presets["models"][k]["model"] == parent.get("model")), snapshot["model"])
        changes.update(more)
        base_slot(presets, cid, changes, [snapshot["ratio"]])
        return cid, changes, {}
    changes = {axis: str(value_record(presets, axis, snapshot.get(axis))["id"])
               if snapshot.get(axis) is not None else "none" for axis in C.PLANNING_AXES if axis != "model"}
    changes.update(more)
    companions = {}
    try:
        base_slot(presets, cid, changes, [snapshot["ratio"]])
    except SystemExit:
        if len(more) != 1:
            raise
        axis, target = next(iter(more.items()))
        card = next(c for c in C.load_concepts(presets) if c["id"] == cid)
        raw_target = C._hook(presets, target)["text"] if axis == "hook" else target
        repair = C.transition_changes(presets, card, snapshot, axis, raw_target)
        if not repair:
            raise
        repair = {key: str(value) if value is not None else "none" for key, value in repair.items()}
        companions = {key: value for key, value in repair.items() if key not in more and changes.get(key) != value}
        changes.update(repair)
        base_slot(presets, cid, changes, [snapshot["ratio"]])
    return cid, changes, companions


def followup_command(a):
    """Quote using the platform shell; this only returns text, never executes."""
    more = C.parse_changes(shlex.split(a.more))
    parent = selected_item(a)
    if parent.get("effective_snapshot") and parent.get("concept_ref"):
        resolved_controls(load_presets(), parent, more)
        argv = ["python", "factory/factory.py", "pack", "like", a.id, "--batch", Path(a.batch).resolve().as_posix(),
                "--size", "4", "--change", *(f"{axis}={value}" for axis, value in more.items())]
    else:
        argv = ["python", "factory/factory.py", "iterate", "--from", a.id, "--n", "4", "--vary", "hook", "--change", *shlex.split(a.more)]
    argv += ["--out", Path(a.batch).resolve().parent.as_posix(), "--state", Path(a.state).resolve().as_posix()]
    if sys.platform == "win32":
        return " ".join("'" + x.replace("'", "''") + "'" if any(c.isspace() or c in "'\"`$;&|()" for c in x) else x for x in argv)
    return shlex.join(argv)
