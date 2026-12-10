# -*- coding: utf-8 -*-
"""Studio — the one chat route for creatives (BRIEF-35, after Codex REVIEW-35 design + implementation rounds).

«Хочу статику / анимированную статику / видео» → a few grouped questions whose options the factory computes (ad results from
`learn`, the marketing dossier, the hook bank, and only values the executor can really render — `pack.menu`) → an order card
checked against the executor's real plan (a mismatch is a refusal before any money) → Max approves the card → ONE sample →
Max reviews the exact file → Max approves the pack and its price → the pack.

The studio never spends and never renders paid media: the static sample/pack become ordinary `pack` batches (money: `gen
--confirm-credits` after Max's button), the Tixu zoom runs the local `creative_control/tixu_zoom.py` (0 credits), video becomes
a `vif.py` plan (money: its ledger). Consents are bound and re-checked at every step (not only when given):
- the card approval → the order version and the executor-plan fingerprint;
- the sample review → the SHA-256 of the sample file, recomputed from the file on disk whenever it matters;
- the pack approval → the pack plan fingerprint, a finite credit sum, and a still-valid «approve» of the same sample file.
A content change bumps the version and voids the card and pack approvals; a new review / new image voids what depended on it.

studio menu | new | next | options | set | card | approve | go | attach | preview | review | list   (see docs/studio.md)
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import concepts as C  # noqa: E402
import learn  # noqa: E402
from core import EXIT_ARGS, EXIT_RESULTS, load_registry, now_iso, read_json, state_lock, write_json  # noqa: E402
from prompt_builder import GuardrailError, load_presets  # noqa: E402

MEDIA = ("static", "animated", "video")
MEDIA_RU = {"static": "статика", "animated": "анимированная статика (зум)", "video": "видео"}
CONTENT = ("format", "ratio", "hook", "persona", "scene", "emotion", "brand")
import studio_formats as SF41
GROUPS = {
    "static": [("Основа", ["basis", "concept", "image_source"]), ("Формат", ["format", "ratio"]),
               ("Текст и визуал", ["hook", "persona", "scene", "emotion", "brand"]), ("Пак", ["pack_axis", "pack_size"])],
    "animated": [("Основа", ["basis", "concept", "image_source"]), ("Формат", ["format", "ratio"]),
                 ("Текст и визуал", ["hook", "persona", "scene", "emotion", "brand"]),
                 ("Движение, звук и пак", ["zoom_profile", "duration", "music", "pack_axis", "pack_size"])],
    "video": [("Основа", ["basis", "concept"]), ("Тип видео", ["recipe", "duration", "ratio"]),
              ("Текст и герой", ["hook", "persona", "scene", "brand"])],
}
KEY_RU = {"basis": "Основа", "concept": "Концепт", "image_source": "Откуда картинка", "format": "Формат", "ratio": "Пропорции",
          "hook": "Текст (хук)", "persona": "Герой", "scene": "Сцена", "emotion": "Эмоция героя", "zoom_profile": "Движение",
          "duration": "Длительность", "music": "Музыка", "brand": "Бренд", "pack_axis": "Что меняется в паке", "pack_size": "Размер пака",
          "recipe": "Тип видео"}
KEY_RU.update(text_layout='Раскладка текста',render_style='Стиль исполнения',typography='Шрифт')
QUESTION_RU = {"basis": "От чего отталкиваемся?", "concept": "Какой концепт завода берём?", "image_source": "Где рисуем картинку?",
               "format": "Какой формат?", "ratio": "Какие пропорции?", "hook": "Какой текст на креативе (точно, из банка хуков)?",
               "persona": "Кто герой?", "scene": "Какая сцена?", "emotion": "Какая эмоция у героя?", "zoom_profile": "Как движется кадр?",
               "duration": "Сколько секунд?", "music": "Музыка?", "brand": "Фирменный стиль PersProtect на креативе?",
               "pack_axis": "Что меняем в вариациях пака?", "pack_size": "Сколько креативов в паке (с образцом)?", "recipe": "Какой тип видео?"}
# A key is asked only after the keys it depends on are answered.
DEPENDS = {"concept": ("basis",), "image_source": ("concept",), "format": ("concept",), "ratio": ("concept",), "recipe": ("concept",),
           "duration": ("recipe",),
           "hook": ("format", "ratio", "recipe"), "persona": ("format", "ratio", "recipe"), "scene": ("format", "ratio", "recipe"),
           "emotion": ("format", "ratio"), "brand": ("format", "ratio", "recipe"),
           "pack_axis": ("hook", "persona", "scene", "emotion", "brand")}
# Changing a key voids the answers computed from it (they are stashed and come back if the key returns to the old value).
RESETS = {"basis": ("concept", "image_source", "format", "ratio", "hook", "persona", "scene", "emotion", "brand", "pack_axis", "recipe", "duration"),
          "concept": ("image_source", "format", "ratio", "hook", "persona", "scene", "emotion", "brand", "pack_axis", "recipe", "duration"),
          "image_source": ("pack_axis",),
          "format": ("hook", "persona", "scene", "emotion", "pack_axis"), "ratio": ("hook", "persona", "scene", "emotion", "pack_axis"),
          "hook": ("pack_axis",), "persona": ("pack_axis",), "scene": ("pack_axis",), "emotion": ("pack_axis",), "brand": ("pack_axis",),
          "recipe": ("duration",)}
DIRECTION_ANGLE = {"Спам-звонки": "spam_calls", "Мошенники": "scammers", "Фейковые сайты и ссылки": "fake_sites", "Брокеры данных": "data_brokers"}
FORMAT_STYLE = {"alert_card": "fake_alert_ui", "chat_screenshot": "screenshot_proof", "meme_text": "text_plate", "story_note": "native_post"}
AXIS_ACC = {"persona": "героя", "scene": "сцену", "emotion": "эмоцию героя", "hook": "текст (хук)", "style": "стиль", "format": "формат",
            "archetype": "тип героя", "framing": "кадр", "text_side": "сторону текста", "text_density": "объём текста", "vibe": "типаж",
            "formula": "формулу"}
PRICE_ALT = 1.5   # presets/models.json alt (GPT Image 2.5), shown only as a hint; the card's price comes from the executor plan
# where the picture is drawn → the static model profile (presets/models.json). Max 05.10: ChatGPT subscription is the default for statics.
SOURCE_MODEL = {"chatgpt": "chatgpt", "higgsfield": "alt", "grid": "grid"}
MODEL_NAME = {"chatgpt": "chatgpt_imagegen", "alt": "gpt_image_2_5", "grid": "gpt_image_2"}
GRID_FIXED = ("format", "hook", "persona", "scene", "emotion", "brand")
STATUS_RU = {"intake": "вопросы", "card": "карточка готова", "approved": "карточка утверждена", "sample": "образец в работе",
             "review": "образец ждёт оценки", "pack_ready": "образец одобрен — пак", "pack": "пак в работе", "closed": "закрыт"}
COPY_KEYS = ("hook", "sub", "explain", "bullets", "story", "cta", "labels")
# Max 05.10.2026 (20:43, after «Illustrative example» appeared on a creative): no unrequested footnotes on creatives — the visible
# disclosure is empty by default; a format that truly needs one is decided by Max for that order BEFORE production; a template that
# adds one silently holds the route. The studio shows every label the executor would print and refuses the card until Max decides.
DISCLOSURE = ("allow", "none")


class Refusal(Exception):
    """A studio refusal with a human reason (exit 3)."""


class PinLost(Refusal):
    """The data snapshot the order was built on is gone — never answered from another snapshot silently."""


# ---------------------------------------------------------------- order storage

def orders_root(a) -> Path:
    return Path(getattr(a, "orders", None) or (HERE / "out-studio"))


def order_path(root: Path, oid: str) -> Path:
    if not oid or "/" in oid or "\\" in oid or not oid.startswith("STU-"):
        raise Refusal(f"неизвестный заказ {oid!r}")
    p = Path(root) / oid / "order.json"
    if not p.exists():
        raise Refusal(f"заказа {oid} нет в {root}")
    return p


def load_order(root, oid) -> dict:
    return read_json(order_path(root, oid))


def save_order(root, order) -> None:
    order["updated"] = now_iso()
    json.dumps(order, allow_nan=False, default=str)  # a NaN must never reach an order (it would void a money bound)
    write_json(Path(root) / order["id"] / "order.json", order)


def new_id(root: Path) -> str:
    date = now_iso()[:10].replace("-", "")
    n = 1
    while (Path(root) / f"STU-{date}-{n:03d}").exists():
        n += 1
    return f"STU-{date}-{n:03d}"


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def file_sha(path) -> str:
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def event(order, kind, **detail):
    order.setdefault("history", []).append(dict(at=now_iso(), event=kind, **detail))


def money(value) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise Refusal(f"сумма {value!r} — не число")
    if not math.isfinite(v) or v < 0:
        raise Refusal(f"сумма {value!r} — нужна конечная неотрицательная")
    return v


def ceil_credits(v) -> int:
    return int(math.ceil(float(v) - 1e-9))


# ---------------------------------------------------------------- context

class Ctx:
    """Everything an order is evaluated against: presets, the pinned learn snapshot, the dossier, the factory paths."""

    def __init__(self, order, out, state, orders=None):
        self.order, self.out, self.state = order, Path(out), Path(state)
        self.orders_root = Path(orders or (HERE / "out-studio"))
        self.vif_out, self.vif_state = HERE / "out-vif", HERE / "state-vif"
        self.presets = load_presets()
        self.concepts = {c["id"]: c for c in C.load_concepts(self.presets)}
        self._analysis = None
        self._menu = {}
        self.notes = []
        if not order.get("learn"):
            self.notes.append("Данных рекламы нет (learn sync не запускался) — варианты без цифр результатов.")

    def check_pin(self):
        pin = self.order.get("learn") or {}
        if pin.get("sha256") and not (learn.load_pin(self.state, pin["sha256"]) or learn.load_snapshot(self.state, sha256=pin["sha256"])):
            raise PinLost(f"снимок данных заказа ({pin.get('date')}) недоступен — продолжить можно новым заказом: "
                          f"studio new --like {self.order['id']} (по текущему снимку, с новой сверкой)")

    @property
    def analysis(self):
        """The snapshot pinned when the order was created (state/learn/pins/<sha>.json). Lost → refusal, never a silent swap."""
        if self._analysis is None:
            pin = self.order.get("learn") or {}
            if not pin.get("sha256"):
                self._analysis = False
            else:
                snap = learn.load_pin(self.state, pin["sha256"]) or learn.load_snapshot(self.state, sha256=pin["sha256"])
                if snap is None:
                    raise PinLost(f"снимок данных заказа ({pin.get('date')}) недоступен — продолжить можно новым заказом: "
                                  f"studio new --like {self.order['id']} (по текущему снимку, с новой сверкой)")
                self._analysis = learn.analyze(snap, state_dir=self.state)
        return self._analysis or None

    def answer(self, key):
        return ((self.order.get("answers") or {}).get(key) or {}).get("value")

    def concept_id(self):
        return self.answer("concept")

    def changes(self, upto=None):
        """The --change set of the answered content keys (with their companions), in answer order."""
        if SF41.enabled(self):
            result=SF41.changes(self,upto);result.setdefault('format','F43');return result
        out = {}
        for key in CONTENT:
            if key == upto:
                break
            a = (self.order.get("answers") or {}).get(key)
            if a and key != "ratio":
                out.update(a.get("changes") or {key: a["value"]})
        if not is_grid(self):  # an info grid has a fixed palette: the planner refuses any brand change (Codex final Д3)
            out.setdefault("brand", "on")
        return out

    def menu(self, upto=None):
        cid, ratio = self.concept_id(), self.answer("ratio")
        changes = self.changes(upto)
        k = (cid, ratio, json.dumps(changes, sort_keys=True))
        if k not in self._menu:
            import pack as P
            with contextlib.redirect_stderr(io.StringIO()):
                data, card, slot, _ = P.menu(self.presets, cid, C.parse_changes([f"{a}={v}" for a, v in changes.items()]), [ratio] if ratio else None)
            self._menu[k] = (data, slot[2]["effective_snapshot"])
        return self._menu[k]


def option(value, label, why="", recommended=False, **extra):
    return dict(value=value, label=label, why=why, recommended=recommended, **extra)


def fmt_usd(v):
    return learn.fmt_usd(v) if v is not None else "—"


# ---------------------------------------------------------------- basis and concept

def own_rows(ctx):
    return learn.own_bases(ctx.analysis, ctx.presets) if ctx.analysis else []


def basis_candidates(ctx, basis):
    """basis → (factory concept candidates, human note). Raises Refusal when the basis has no executable concept."""
    kind, _, ref = str(basis).partition(":")
    format_zoom = SF41.enabled(ctx) and ctx.order['media']=='animated'
    if ctx.order["media"] != "static" and not format_zoom and (ctx.concept_id() in ("C24", "C25", "C26")
                                          or (kind == "concept" and ref in ("C24", "C25", "C26"))):
        raise Refusal("C24–C26: одобрены только статические заказы (media=static)")
    for cid in (ctx.concept_id(), ref if kind == "concept" else None):
        allowed_media = ctx.concepts.get(cid, {}).get("studio_media")
        if allowed_media and ctx.order["media"] not in allowed_media and not (format_zoom and 'static' in allowed_media):
            raise Refusal(f"{cid}: declared media scope is {', '.join(allowed_media)}")
    if kind == "winner":
        kind = "own"
    if kind == "concept":
        if ref not in ctx.concepts:
            raise Refusal(f"концепта {ref} нет; есть: {', '.join(sorted(ctx.concepts))}")
        return [ref], f"концепт завода {ref}"
    if kind == "own":
        row = next((r for r in own_rows(ctx) if r["id"] == ref), None)
        if not row:
            raise Refusal(f"{ref}: в снимке данных нет такого своего концепта с оценкой CP 2–5")
        if not row["factory_concepts"]:
            raise Refusal(f"{ref}: в заводе нет концепта с его текстом — нужен новый концепт (задача разработки); выберите другую основу")
        bv = row["best_version"]
        media = (bv.get("tags") or {}).get("media_type")
        note = (f"наш концепт {ref} (оценка CP {row['cp_score']}: {fmt_usd(row['spend'])}, {row['purchases']} покупок Meta, CPA "
                f"{learn.fmt_cpa(row['cpa'])}; продавала {bv['name']}) → концепт завода по тому же тексту хука")
        return row["factory_concepts"], note + (f"; источник — {'видео' if media == 'video' else media}" if media else "")
    if kind == "competitor":
        raise Refusal("механику конкурента завод пока не переносит: на неё нужен новый концепт (бриф CP или задача разработки). "
                      "Ближайший концепт по направлению — не адаптация референса")
    raise Refusal(f"основа {basis!r}: ожидаю own:PP_036 или concept:C01")


def basis_options(ctx):
    opts, notes, used = [], [], set()
    if ctx.analysis:
        for r in [r for r in own_rows(ctx) if r["factory_concepts"]][:2]:
            used.update(r["factory_concepts"])
            bv = r["best_version"]
            why = (f"оценка CP {r['cp_score']}: {fmt_usd(r['spend'])}, {r['purchases']} покупок Meta, CPA {learn.fmt_cpa(r['cpa'])} (всё время); "
                   f"продавала {bv['name']}" + (f" «{bv['hook_text'][:60]}»" if bv.get("hook_text") else "")
                   + f"; в заводе — {', '.join(r['factory_concepts'])}; данные {ctx.analysis['date']}")
            opts.append(option(f"own:{r['id']}", f"Развить наш концепт {r['id']} (CP {r['cp_score']})", why, kind="own"))
        comp = learn.competitor_rows(ctx.analysis)[:2]
        if comp:
            notes.append("30 % — механики конкурентов (" + "; ".join(f"{r['brand']} «{(r['hook'] or r['title'] or '')[:50]}», {r['signal']}" for r in comp)
                         + "): на них нужен новый концепт — бриф CP или задача разработки, из студии не делаются.")
        seasonal = [e for e in learn.explore_angles(ctx.analysis, ctx.presets) if e["season"] and not e["factory_concepts"]]
        for e in seasonal[:1]:
            notes.append(f"Сезон: {e['id']} «{e['title']}» {e['season']['window']} ({'идёт' if e['season']['state'] == 'on' else 'скоро'}) — "
                         "концепта в заводе нет, это задача разработки.")
    for c in sorted(ctx.concepts.values(), key=lambda c: (c["status"] != "approved", c["id"])):
        if len(opts) >= 4:
            break
        if c["id"] in used:
            continue
        opts.append(option(f"concept:{c['id']}", f"Концепт {c['id']} «{c['name']}»",
                           f"досье {c.get('dossier_angle')}; {'текст одобрен' if c['status'] == 'approved' else 'черновик текста'}; результатов в рекламе нет",
                           kind="concept"))
    if opts:
        opts[0]["recommended"] = True
    return opts[:4], notes


def concept_options(ctx):
    cands, note = basis_candidates(ctx, ctx.answer("basis"))
    return [option(c, f"{c} «{ctx.concepts[c]['name']}»", f"досье {ctx.concepts[c].get('dossier_angle')}; "
                   + ("текст одобрен" if ctx.concepts[c]["status"] == "approved" else "черновик текста"), i == 0)
            for i, c in enumerate(cands)], []


# ---------------------------------------------------------------- content (from pack.menu: only renderable values)

def _element(ctx, axis, upto):
    data, snap = ctx.menu(upto)
    el = next(e for e in data["elements"] if e["axis"] == axis)
    return el, snap


def _evidence_format(ctx, fmt):
    if not ctx.analysis or fmt not in FORMAT_STYLE:
        return ""
    r = learn.slice_row(ctx.analysis, "style", FORMAT_STYLE[fmt])
    return f"в рекламе (стиль {FORMAT_STYLE[fmt]}): {r['files']} файлов, CPA {learn.fmt_cpa(r['cpa'])}, {r['label']}" if r else ""


def format_options(ctx):
    el, _ = _element(ctx, "format", "format")
    allowed = ctx.concepts[ctx.concept_id()]["formats"]
    cur = el["current"]
    opts = []
    for v in [cur] + [a for a in el["alternatives"] if a["id"] in allowed]:
        if any(o["value"] == v["id"] for o in opts):
            continue
        comp = v.get("companion_changes") or {}
        why = "; ".join(x for x in (("формат концепта по умолчанию" if v is cur else ""),
                                    ("вместе с: " + ", ".join(f"{k}={x}" for k, x in comp.items())) if comp else "",
                                    _evidence_format(ctx, v["id"])) if x)
        opts.append(option(v["id"], v["label_ru"], why, v is cur, changes=v.get("change") or {"format": v["id"]},
                           description=ctx.presets['formats'][v['id']].get('description', '')))
    return opts, []


def ratio_options(ctx):
    """Ratios any of the concept's formats can render (asked together with the format; the card checks the pair)."""
    allowed = []
    for f in ctx.concepts[ctx.concept_id()]["formats"]:
        for r in ctx.presets["formats"].get(f, {}).get("ratios", []):
            if r not in allowed:
                allowed.append(r)
    pref = "9:16" if ctx.order["media"] in ("animated", "video") or "9:16" in allowed else allowed[0]
    labels = {"9:16": "вертикаль: Reels / Stories", "4:5": "лента", "1:1": "квадрат: лента"}
    opts = [option(r, f"{r}", labels.get(r, ""), r == pref) for r in allowed]
    opts.sort(key=lambda o: not o["recommended"])
    return opts, []


def content_options(ctx, key):
    """Current base value (recommended) + the executor's valid alternatives for this axis, given the earlier answers."""
    el, snap = _element(ctx, key, key)
    if key == "hook":
        return hook_options(ctx, el, snap)
    cur = el["current"]
    opts = []
    for v in [cur] + el["alternatives"]:
        if any(o["value"] == v["id"] for o in opts):
            continue
        comp = v.get("companion_changes") or {}
        why = ("сейчас в базе концепта" if v is cur else "") + (("вместе с: " + ", ".join(f"{k}={x}" for k, x in comp.items())) if comp else "")
        opts.append(option(v["id"], v["label_ru"], why, v is cur, changes=v.get("change") or {key: v["id"]}))
    if key in ("persona", "emotion") and not any(o["value"] for o in opts):
        return [], ["в этом формате нет человека — герой и эмоция не задаются"]
    return opts, []


def hook_options(ctx, el, snap):
    cur = el["current"]
    pool = [cur] + el["alternatives"]
    hooks = {h["id"]: h for h in ctx.presets["hooks"]}
    rows = []
    for v in pool:
        h = hooks.get(v["id"], {})
        ev = learn.hook_evidence(ctx.analysis, h.get("text") or v.get("text")) if ctx.analysis else None
        bits = []
        if ev and ev["spend"] > 0:
            bits.append(f"этот текст в рекламе (по тегам админки): {', '.join(ev['concepts'])} — {fmt_usd(ev['spend'])}, {ev['purchases']} покупок, "
                        f"CPA {learn.fmt_cpa(ev['cpa'])}")
        bits.append(f"банк: {h.get('signal', '?')}" + (f", {h.get('source')}" if h.get("source") else ""))
        if ctx.analysis and h.get("type"):
            rtype = next((k for k, t in learn.learn_map()["hook_type"].items() if t == h["type"] and k != "note"), None)
            r = learn.slice_row(ctx.analysis, "hook_type", rtype) if rtype else None
            if r and r["purchases"]:
                bits.append(f"тип «{h['type']}» в рекламе: CPA {learn.fmt_cpa(r['cpa'])} ({r['label']})")
        rows.append((ev["purchases"] if ev else 0, v is cur, option(v["id"], f"«{h.get('text') or v.get('text')}»", "; ".join(bits),
                                                                       changes=v.get("change") or {"hook": v["id"]},
                                                                       learn=ev, angle=h.get('angle'), awareness=h.get('awareness') or ['PA'])))
    rows.sort(key=lambda r: (-r[0], not r[1]))
    opts = [r[2] for r in rows]
    if opts:
        opts[0]["recommended"] = True
    weak = set()
    if ctx.analysis:
        for btype, rtype in (("fear_warning", "fear_warning"), ("data", "shock_fact")):
            r = learn.slice_row(ctx.analysis, "hook_type", rtype)
            if r and r["purchases"] and (r["cpa"] or 1e9) > 250:
                weak.add(btype)
    top = opts[:3]
    explore = next((o for o in opts[3:] if hooks.get(o["value"], {}).get("signal") in ("dossier", "test", "draft")
                    and hooks.get(o["value"], {}).get("type") not in weak), None)
    if explore:
        explore = dict(explore, why="разведка: новый текст из досье, в рекламе ещё не был; " + explore["why"])
        opts = top + [explore] + [o for o in opts[3:] if o is not explore]
    return opts, ["Текст — только из банка хуков (решение Max 02.10); прежний CPA текста не переносится на новое исполнение."]


def pack_axis_options(ctx):
    data, snap = ctx.menu()
    person = bool(snap.get("persona"))
    prefer = ("persona", "scene", "emotion", "hook", "style") if person else ("hook", "scene", "style", "emotion", "persona")
    opts = []
    for axis in prefer + tuple(e["axis"] for e in data["elements"]):
        el = next((e for e in data["elements"] if e["axis"] == axis), None)
        if not el or any(o["value"] == axis for o in opts) or axis in ("ratio", "brand"):
            continue
        clean = [a for a in el["alternatives"] if not a.get("companion_changes")]
        if not clean:
            continue
        sample = ", ".join(a["label_ru"].replace("Хук: ", "«") + ("»" if axis == "hook" else "") for a in clean[:3])
        opts.append(option(axis, "Меняем " + AXIS_ACC.get(axis, axis), f"доступно вариаций: {len(clean)} — {sample}…", available=len(clean)))
    opts.sort(key=lambda o: o["available"] < 3)
    opts = opts[:4]
    if opts:
        opts[0]["recommended"] = True
    return opts, ["Одна ось на пак — чтобы было понятно, что сработало (правило книги CP)."]


def fixed_options(ctx, key):
    if key == "pack_size":
        return [option(4, "4 — образец + 3 вариации", "рекомендованный размер пака (решение Max 03.10)", True),
                option(3, "3 — образец + 2 вариации", ""), option(6, "6 — образец + 5 вариаций", "больше вариаций — больше расход"),
                option(1, "1 — только образец", "пак решим после просмотра")], []
    if key == "brand":
        return [option("on", "Да: фирменный стиль PersProtect", "шрифт Geist и цвета сайта; логотип-картинку модель не рисует", True,
                       changes={"brand": "on"}),
                option("off", "Нет: без фирменного стиля", "нейтральная типографика", changes={"brand": "off"})], []
    if key == "image_source":
        models = ctx.presets["models"]
        opts = [option("chatgpt", "ChatGPT по подписке Max", "0 кредитов, расходуется квота подписки; модель по умолчанию для статики (решение Max 05.10); "
                       "кнопка «Сгенерить (N картинок по подписке)»", True),
                option("higgsfield", "Higgsfield GPT Image 2.5", f"≈{models.get('alt', {}).get('cost_credits', PRICE_ALT)} кр. за картинку; меньше дефектов текста "
                       "на исторической проверке (0/11)")]
        if is_grid(ctx):
            opts.append(option("grid", "Higgsfield GPT Image 2 (2k)", f"≈{models.get('grid', {}).get('cost_credits', 6.5)} кр.; так рисовали одобренные G01/G02"))
        return opts, []
    if key == "zoom_profile":
        return [option("breathe", "Приближение и возврат", "как у Tixu: весь кадр плавно +5% и обратно за ролик", True),
                option("push", "Медленное приближение", "весь кадр плавно +5% без возврата")], []
    if key == "duration":
        if ctx.order["media"] == "video":
            rec = recipe_info(ctx.answer("recipe"))
            durs = (rec or {}).get("durations") or [15]
            opts, notes = [], []
            for d in durs[:4]:
                try:
                    video_preview(ctx, duration=d)
                    opts.append(option(d, f"{d} с", "длительность рецепта; текст концепта помещается"))
                except ValueError as exc:
                    notes.append(f"{d} с нельзя: {exc}")
            if opts:
                opts[0]["recommended"] = True
            return opts, notes
        return [option(15, "15 с", "как у Tixu", True), option(20, "20 с", "")], []
    if key == "music":
        return music_options(), []
    if key == "recipe":
        return recipe_options(ctx), []
    raise Refusal(f"нет вариантов для {key}")


def music_options():
    reg = read_json(HERE / "assets" / "music" / "registry.json", {"tracks": []})
    opts = [option("none", "Без музыки", "можно в рекламу сразу; прав на трек не нужно", True)]
    approved = [t for t in reg["tracks"] if t.get("status") == "approved" and t.get("paid_ads_allowed")]
    for t in approved[:2]:
        opts.append(option(t["track_id"], f"Трек «{t['title']}»", f"одобрен для рекламы ({t.get('approved_by')}, {t.get('approved_at')})"))
    proto = [t for t in reg["tracks"] if t.get("status") == "prototype_only"]
    if proto:
        t = proto[0]
        opts.append(option(t["track_id"], f"Прототип «{t['title']}»", "только превью — в рекламу нельзя (прототипная лицензия)"))
    if not approved:
        opts[0]["why"] += ("; одобренных для рекламы треков пока нет — с музыкой в рекламу только после того, как Max даст трек с лицензией "
                           "(anim music import / approve)")
    return opts[:4]


def recipe_info(rid):
    if not rid:
        return None
    import vif_recipes
    return vif_recipes.load_recipes()["recipes"].get(rid)


def recipe_options(ctx):
    import vif_recipes
    lib = vif_recipes.load_recipes()
    rows = [r for r in lib["recipes"].values() if r.get("status") == "production_tested" and r["id"] in ("ugc_presenter_sandwich", "faceless_voiced_montage")]
    ev = learn.slice_row(ctx.analysis, "style", "ai_spokesperson") if ctx.analysis else None
    opts = []
    for r in rows:
        why = f"проверен в работе; {', '.join(str(d) for d in r.get('durations', []))} с"
        if r["id"] == "ugc_presenter_sandwich" and ev:
            why += f"; AI-ведущий в рекламе: CPA {learn.fmt_cpa(ev['cpa'])} ({ev['label']})"
        opts.append(option(r["id"], r.get("title") or r["id"], why))
    if opts:
        opts[0]["recommended"] = True
    return opts


def video_options(ctx, key):
    import pack as P
    c = ctx.concepts[ctx.concept_id()]
    if key == "persona":
        ids = [k for k, v in ctx.presets["personas"].items() if v.get("dossier") in c["personas"]]
        ids.sort(key=lambda k: k != "grandpa_68")
        return [option(k, P.LABELS["persona"].get(k, k), f"досье {ctx.presets['personas'][k].get('dossier')}", i == 0) for i, k in enumerate(ids[:4])], []
    if key == "scene":
        sc = [c["scene"]] + c.get("alt_scenes", [])
        return [option(s, P.LABELS["scene"].get(s, s), "сцена концепта" if i == 0 else "запасная сцена концепта", i == 0) for i, s in enumerate(sc)], []
    if key == "hook":
        hooks = {h["id"]: h for h in ctx.presets["hooks"]}
        return [option(h, f"«{hooks[h]['text']}»", f"банк: {hooks[h].get('signal')}", i == 0) for i, h in enumerate(c["hook_ids"]) if h in hooks], []
    if key == "ratio":
        return [option("9:16", "9:16", "вертикаль: Reels/Stories", True), option("4:5", "4:5", "лента"), option("1:1", "1:1", "")], []
    raise Refusal(f"нет вариантов для {key}")


def is_grid(ctx):
    c = ctx.concepts.get(ctx.concept_id() or "")
    return bool(c and c.get("grid"))


def options_for(ctx, key):
    if SF41.enabled(ctx):
        result=SF41.options(ctx,key)
        if result is not None:return result
    fixed = {} if SF41.enabled(ctx) else ctx.concepts.get(ctx.concept_id(), {}).get("studio_fixed", {})
    if key in fixed:
        value = fixed[key]
        changes = {key: value} if key in CONTENT and key != "ratio" else None
        label = ctx.presets["personas"][value]["label"] if key == "persona" else str(value)
        return [option(value, label, "точно согласовано Max; заморожено", changes=changes)], []
    if is_grid(ctx) and key in GRID_FIXED:
        return [], ["инфографика-сетка: текст и визуал авторские (G-рецепт), меняются только пропорции и модель"]
    if is_grid(ctx) and key == "pack_axis":
        return [], ["у инфографики вариаций нет: текст и визуал авторские (G-рецепт), второй формат — 9:16 или 4:5 — отдельным заказом; "
                    "смена модели — тоже отдельный заказ (Codex final Д3)"]
    if is_grid(ctx) and key == "pack_size":
        return [option(1, "1 — только образец", "у инфографики вариаций нет", True)], []
    if key == "pack_values":
        cast = C.authored_pack_values(ctx.concepts.get(ctx.concept_id(), {}))
        return ([option(",".join(cast), " · ".join(ctx.presets["personas"][pid]["label"] if pid in ctx.presets["personas"] else C.editorial_variants(ctx.concepts[ctx.concept_id()])[pid] for pid in cast),
                        "V01 sample first; exact user-chosen casting intent; no recommendation default")] if cast else []), ["--set pack_values=" + ",".join(cast)]
    if key == "basis":
        return basis_options(ctx)
    if key == "concept":
        return concept_options(ctx)
    if key in ("brand", "pack_size", "image_source", "zoom_profile", "duration", "music", "recipe"):
        return fixed_options(ctx, key)
    if ctx.order["media"] == "video" and key in ("persona", "scene", "hook", "ratio"):
        return video_options(ctx, key)
    if key == "format":
        return format_options(ctx)
    if key == "ratio":
        return ratio_options(ctx)
    if key in ("hook", "persona", "scene", "emotion"):
        return content_options(ctx, key)
    if key == "pack_axis":
        return pack_axis_options(ctx)
    raise Refusal(f"нет вариантов для {key}")


# ---------------------------------------------------------------- the flow

def flow_groups(order):
    return SF41.groups(order) if order.get('execution_version')==41 and order['media'] in ('static','animated') else GROUPS[order['media']]


def media_keys(order):
    return [k for _, keys in flow_groups(order) for k in keys]


def pending(ctx):
    """The current group: unanswered keys whose dependencies are answered (other keys of the group wait their turn)."""
    answers = ctx.order.get("answers") or {}
    skipped = ctx.order.get("skipped") or []
    keys_all = media_keys(ctx.order)
    for title, keys in flow_groups(ctx.order):
        open_keys = [k for k in keys if k not in answers and k not in skipped]
        if not open_keys:
            continue
        ready = [k for k in open_keys if all(d in answers or d in skipped or d not in keys_all for d in DEPENDS.get(k, ()))]
        return title, ready
    casts = C.authored_pack_values(ctx.concepts.get(ctx.concept_id(), {}))
    if casts and not SF41.enabled(ctx) and (answers.get("pack_values") or {}).get("value") != casts:
        return "Точный состав пака", ["pack_values"]
    return None, []


def next_round(ctx):
    """Ask the ready keys of the current group. A value Max already said (requested before it could be checked) is applied
    when it is among the options; a key with a single sensible value (one concept) is answered silently and shown as a note."""
    if ctx.order.get('mode') == 'explore':
        return dict(done=True, group=None, questions=[], notes=['Разведка: карточка всех элементов → согласие → 4 образца → оценка → остаток'])
    notes = list(ctx.notes)
    for k, v in (ctx.order.get("blocked_requests") or {}).items():
        notes.append(f"Max просил {KEY_RU.get(k, k)} = {v['value']!r} — так нельзя; выберите из вариантов")
    for _ in range(8):  # auto-answers can open the next keys
        title, keys = pending(ctx)
        questions, progressed = [], False
        for key in keys:
            try:
                opts, n = options_for(ctx, key)
            except PinLost:
                raise
            except Refusal as exc:
                notes.append(f"{KEY_RU.get(key, key)}: {exc}")
                continue
            if not opts or all(o["value"] in (None, "None") for o in opts):
                ctx.order.setdefault("skipped", []).append(key)
                notes += n
                want = (ctx.order.get("requested") or {}).pop(key, None)
                if want is not None and not (key == "brand" and str(want) == "off" and is_grid(ctx)):
                    why = "; ".join(n) or "этот пункт задаёт концепт"
                    ctx.order.setdefault("blocked_requests", {})[key] = dict(value=want, options=[], reason=why)
                    notes.append(f"{KEY_RU.get(key, key)}: просили {want!r} — так нельзя ({why}); убрать просьбу: studio set --order "
                                 f"{ctx.order['id']} --set {key}=")
                progressed = True
                continue
            ctx.order.setdefault("offered", {})[key] = [dict(value=o["value"], changes=o.get("changes")) for o in opts]
            want = (ctx.order.get("requested") or {}).get(key)
            if want is not None:
                hit = next((o for o in opts if str(o["value"]) == str(want)), None)
                ctx.order["requested"].pop(key)
                if hit:
                    set_answer(ctx, key, hit["value"], by="max")
                    notes.append(f"{KEY_RU.get(key, key)}: {hit['label']} — как Max сказал")
                    progressed = True
                    continue
                ctx.order.setdefault("blocked_requests", {})[key] = dict(value=want, options=[o["value"] for o in opts][:12],
                                                                          reason="такого значения нет среди исполнимых вариантов")
                notes.append(f"{KEY_RU.get(key, key)}: просили {want!r} — так нельзя для этого концепта/формата; выберите из вариантов")
            if key == "concept" and len(opts) == 1:
                set_answer(ctx, key, opts[0]["value"], by=(ctx.order["answers"].get("basis") or {}).get("by", "max"))
                notes.append(f"Концепт завода: {opts[0]['label']}")
                progressed = True
                continue
            notes += n
            shown = opts[:4]
            rec = next((o for o in opts if o["recommended"]), None)
            if rec and rec not in shown:
                shown = [rec] + shown[:3]
            questions.append(dict(key=key, title=KEY_RU.get(key, key), question=QUESTION_RU.get(key, key), options=shown,
                                  more=max(0, len(opts) - len(shown)), allow_custom=False, recommended=rec["value"] if rec else None))
        if questions or not progressed:
            break
    title, _ = pending(ctx)
    if title is None and (ctx.order.get("runs") or {}).get("sample"):
        nxt = stage_next(ctx, {"progress": sample_progress(ctx)})
    else:
        nxt = ("studio card --order " + ctx.order["id"]) if title is None else ("studio set --order " + ctx.order["id"] + " --set key=value …")
    return dict(order=ctx.order["id"], version=ctx.order["version"], media=ctx.order["media"], group=title,
                questions=questions if title else [], notes=list(dict.fromkeys(notes)), done=title is None, next=nxt)


def deps_ready(ctx, key):
    answers = ctx.order.get("answers") or {}
    skipped = ctx.order.get("skipped") or []
    keys_all = media_keys(ctx.order)
    return all(d in answers or d in skipped or d not in keys_all for d in DEPENDS.get(key, ()))


def set_answer(ctx, key, raw, by="max"):
    if ctx.order.get('mode') == 'explore':
        from studio_explore import set_answer as explore_set
        return explore_set(ctx,key,raw,by)
    fixed = {} if SF41.enabled(ctx) else ctx.concepts.get(ctx.concept_id(), {}).get("studio_fixed", {})
    if key in fixed and raw not in ("", None) and str(raw) != str(fixed[key]):
        raise Refusal(f"согласованный character pack фиксирует {key}={fixed[key]}")
    if key == "pack_values" and raw not in ("", None):
        if ctx.order.get("lock_runs"):
            raise Refusal("образец уже запущен — менять список нельзя")
        cast = C.authored_pack_values(ctx.concepts.get(ctx.concept_id(), {}))
        values = str(raw).split(",")
        if not cast or values != cast or len(set(values)) != len(values):
            raise Refusal("pack_values: нужен точный согласованный список героя, с образцом первым: " + ",".join(cast or []))
        answers = ctx.order.setdefault("answers", {})
        old = (answers.get(key) or {}).get("value")
        answers[key] = dict(value=values, by=by, at=now_iso())
        if old != values:
            bump(ctx.order, "pack_values=" + raw)
        event(ctx.order, "set", key=key, value=values, by=by)
        return []
    order = ctx.order
    if raw in ("", None):
        if order.get("lock_runs"):
            raise Refusal("образец уже запущен — менять заказ нельзя; новый заказ: studio new --like " + order["id"])
        had = [d for d in ("answers", "requested", "blocked_requests") if key in (order.get(d) or {})]
        for d in had:
            order[d].pop(key, None)
        if had:
            bump(order, f"{key} убран")
        event(order, "unset", key=key, by=by, where=had)
        ctx._menu.clear()
        return []
    if key == "basis" and str(raw).startswith("winner:"):
        raw = "own:" + str(raw).split(":", 1)[1]
    if key == "disclosure":
        if raw not in DISCLOSURE:
            raise Refusal("disclosure: allow (Max разрешил приписку для этого заказа) или none")
        if order.get("lock_runs"):
            raise Refusal("образец уже запущен — менять заказ нельзя; новый заказ: studio new --like " + order["id"])
        old = ((order.get("answers") or {}).get("disclosure") or {}).get("value")
        order.setdefault("answers", {})["disclosure"] = dict(value=raw, by=by, at=now_iso())
        if old != raw:
            bump(order, f"disclosure={raw}")
        event(order, "set", key=key, value=raw, by=by)
        return []
    if key not in media_keys(order) and key != "pack_values":
        raise Refusal(f"{key}: для {MEDIA_RU[order['media']]} нет такого пункта; есть: {', '.join(media_keys(order))} (и disclosure)")
    if order.get("lock_runs"):
        raise Refusal("образец уже запущен — менять заказ нельзя; новый заказ: studio new --like " + order["id"])
    if not deps_ready(ctx, key):
        order.setdefault("requested", {})[key] = raw  # applied (or refused with a reason) when the question comes up
        event(order, "requested", key=key, value=raw, by=by)
        return []
    offered = (order.get("offered") or {}).get(key) or []
    hit = next((o for o in offered if str(o["value"]) == str(raw)), None)
    if hit:
        match = option(hit["value"], str(hit["value"]), changes=hit.get("changes"))
    else:
        opts, _ = options_for(ctx, key)
        if key in ("persona", "scene", "emotion", "hook") and order["media"] != "video" and not SF41.enabled(ctx):
            el, _ = _element(ctx, key, key)
            opts = opts + [option(a["id"], a["label_ru"], changes=a.get("change") or {key: a["id"]}) for a in el["alternatives"]
                           if not any(o["value"] == a["id"] for o in opts)]
        match = next((o for o in opts if str(o["value"]) == str(raw)), None)
        if key == "basis" and not match:
            basis_candidates(ctx, raw)  # raises a human reason when not executable
            match = option(raw, raw)
        if not match:
            listed = ", ".join(str(o["value"]) for o in opts[:12])
            raise Refusal(f"{KEY_RU.get(key, key)}: {raw!r} нельзя — исполнитель этого не отрисует или значения нет; варианты: {listed}")
    value, changes = match["value"], match.get("changes")
    (order.get("blocked_requests") or {}).pop(key, None)
    if key in ("pack_size",):
        value = int(value)
    answers = order.setdefault("answers", {})
    old = (answers.get(key) or {}).get("value")
    answers[key] = dict(value=value, by=by, at=now_iso(), **({"changes": changes} if changes else {}))
    cleared, restored = [], []
    if old is not None and str(old) != str(value):
        stash = order.setdefault("stash", {})
        saved = {}
        for dep in RESETS.get(key, ()):
            if dep in answers:
                saved[dep] = answers.pop(dep)
                cleared.append(dep)
            (order.get("offered") or {}).pop(dep, None)
        if saved:
            stash[f"{key}={old}"] = saved
        back = stash.pop(f"{key}={value}", None)
        for dep, ans in (back or {}).items():
            if dep not in answers:
                answers[dep] = ans
                restored.append(dep)
        order["skipped"] = []
    if old is None or str(old) != str(value):
        bump(order, f"{key}={value}")
    event(order, "set", key=key, value=value, by=by, cleared=cleared, restored=restored)
    ctx._menu.clear()
    return [k for k in cleared if k not in restored]


def bump(order, why):
    order["version"] = int(order.get("version") or 0) + 1
    ap = order.setdefault("approvals", {})
    for k in ("card", "pack"):
        if ap.get(k):
            ap[k] = None
            event(order, "approval_voided", what=k, why=why)
    order["status"] = "intake"


def quick_fill(ctx):
    """--quick: every open question gets its recommended option, marked by='proposal' (not Max's approval)."""
    for _ in range(16):
        rnd = next_round(ctx)
        blocked = ctx.order.get("blocked_requests") or {}
        if blocked:
            raise Refusal("сказанное Max нельзя выполнить: " + "; ".join(f"{KEY_RU.get(k, k)} = {v['value']!r} (варианты: {', '.join(map(str, v['options']))})"
                                                                       for k, v in blocked.items()) + " — уточните пункт, рекомендацией не подменяю")
        if rnd["done"]:
            break
        if not rnd["questions"]:
            title, keys = pending(ctx)
            for k in keys:
                if k not in (ctx.order.get("answers") or {}):
                    ctx.order.setdefault("skipped", []).append(k)
            if not keys:
                break
            continue
        for q in rnd["questions"]:
            if q["recommended"] is not None and q["key"] not in (ctx.order.get("answers") or {}):
                set_answer(ctx, q["key"], q["recommended"], by="proposal")


# ---------------------------------------------------------------- executor plans and the card

def static_plan(ctx, size=1, vary=None, write=False):
    if SF41.enabled(ctx):return SF41.plan(ctx,size,vary,write)
    import pack as P
    changes = ctx.changes()

    def plan(rebase=False):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return P.plan_pack(ctx.presets, ctx.concept_id(), C.parse_changes([f"{a}={v}" for a, v in changes.items()]), ctx.answer("ratio"),
                               size, vary=vary, model=model_key(ctx), out=ctx.out, state=ctx.state, write=write, rebase=rebase, disclosure=disclosure_mode(ctx), values=ctx.answer("pack_values") if size > 1 else None,
                               prompt_rev=prompt_rev_of(ctx))
    res = plan()
    ex = res.get("existing_base") if size == 1 and res.get("batch") is None else None
    if ex and not ex["ready"]:
        own = ((ctx.order.get("runs") or {}).get("sample") or {}).get("batch")
        items = read_json(ctx.out / ex["batch"] / "batch.json", {"items": []}).get("items") or []
        if ex["batch"] != own and len(items) > 1:
            # the same picture is planned inside a bigger, not generated batch: its button would cover all of it (Codex final Д8)
            res = dict(plan(rebase=True), rebased_from=ex["batch"])
    return res


def static_plan_for_persona(ctx, pid, axis="persona"):
    import pack as P
    changes = ctx.changes()
    changes[axis] = pid
    res = P.plan_pack(ctx.presets, ctx.concept_id(), C.parse_changes([f"{a}={v}" for a, v in changes.items()]),
                      ctx.answer("ratio"), 1, model=model_key(ctx), out=ctx.out, state=ctx.state, write=False,
                      disclosure=disclosure_mode(ctx), prompt_rev=prompt_rev_of(ctx))
    return res["base_item"]["prompt"]


def model_key(ctx):
    return SOURCE_MODEL.get(ctx.answer("image_source") or "chatgpt", "chatgpt")


def subscription(ctx):
    return model_key(ctx) == "chatgpt"


def pictures(n):
    n = abs(int(n))
    return "картинка" if n % 10 == 1 and n % 100 != 11 else "картинки" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "картинок"


def gen_command(ctx, batch_id, n_items, credits):
    if SF41.enabled(ctx):return SF41.button(ctx,batch_id)
    if subscription(ctx):
        # The whole pack at once, up to 4 simultaneous ChatGPT images (Max 09.10.2026; was 2).
        parallel = f' --parallel {min(n_items, 4)}' if n_items > 1 else ''
        timing = f' · {min(n_items, 4)} одновременно' if n_items > 1 else ''
        return (f"Кнопка «Сгенерить ({n_items} {pictures(n_items)} по подписке · 0 кр.{timing})» → gen --batch {ctx.out / batch_id} --confirm-images {n_items}{parallel}")
    return f"Кнопка «Сгенерить ({ceil_credits(credits)} кр.)» → gen --batch {ctx.out / batch_id} --confirm-credits {ceil_credits(credits)}"


def verify_static(ctx, item):
    """The agreed card vs the executor's planned item: every agreed value must be the value that will be rendered."""
    snap = item["effective_snapshot"]
    hooks = {h["id"]: h for h in ctx.presets["hooks"]}
    want = {"format": ctx.answer("format"), "ratio": ctx.answer("ratio"), "persona": ctx.answer("persona"), "scene": ctx.answer("scene"),
            "emotion": ctx.answer("emotion"), "hook_id": ctx.answer("hook"), "brand": None if is_grid(ctx) else (ctx.answer("brand") or "on")}
    got = {"format": snap.get("format"), "ratio": snap.get("ratio"), "persona": snap.get("persona"), "scene": snap.get("scene"),
           "emotion": snap.get("emotion"), "hook_id": snap.get("hook_id"), "brand": snap.get("brand")}
    bad = [f"{k}: согласовано {want[k]!r}, исполнитель сделает {got[k]!r}" for k in want if want[k] is not None and str(want[k]) != str(got[k])]
    h = hooks.get(ctx.answer("hook"))
    if h and (item.get("copy") or {}).get("hook") != h["text"]:
        bad.append(f"текст: согласовано «{h['text']}», в плане «{(item.get('copy') or {}).get('hook')}»")
    want_model = MODEL_NAME.get(model_key(ctx))
    if item.get("model") != want_model:
        bad.append(f"модель: согласована {want_model}, в плане {item.get('model')}")
    return bad


def prompt_rev_of(ctx):
    """Prompt revision of this order (BRIEF-36): orders created before revision 2 have no field and keep revision 1, so their agreed
    card, plan fingerprint and already generated sample stay valid; new orders record prompt_rev=2 at creation."""
    return int(ctx.order.get("prompt_rev") or 1)


def disclosure_mode(ctx):
    answer = ctx.order.get("answers", {}).get("disclosure", {})
    return "allow" if answer.get("value") == "allow" and answer.get("by") == "max" else "omit"


def video_preview(ctx, duration=None):
    """The vif concept row resolved in memory (no writes): the exact controls, script and price of the video sample."""
    from vif_concepts import resolve_rows
    import vif_plan
    import vif_recipes
    lib = vif_recipes.load_recipes()
    change = {k: ctx.answer(k) for k in ("hook", "persona", "scene") if ctx.answer(k)}
    change["brand"] = ctx.answer("brand") or "on"
    row = dict(label="studio", concept=ctx.concept_id(), recipe=ctx.answer("recipe"), duration_s=duration or ctx.answer("duration"),
               ratio=ctx.answer("ratio") or "9:16", n=1, change=change)
    from production import configure
    outputs, notes = resolve_rows([row], configure(ctx.presets, disclosure=disclosure_mode(ctx)), lib)
    jobs = vif_plan.concept_jobs(lib, outputs[0], 0, [])
    est = sum(j["est_credits"] or 0 for j in jobs)
    unknown = any(j["est_credits"] is None for j in jobs)
    return dict(row=row, outputs=outputs, jobs=len(jobs), est_credits=round(est, 2), cost_unknown=unknown, notes=notes)


def verify_video(ctx, out):
    c = out["effective_snapshot"]["controls"]
    want = {"hook": ctx.answer("hook"), "persona": ctx.answer("persona"), "scene": ctx.answer("scene"), "recipe": ctx.answer("recipe"),
            "ratio": ctx.answer("ratio"), "duration_target_s": ctx.answer("duration"), "brand": ctx.answer("brand") or "on"}
    return [f"{k}: согласовано {want[k]!r}, исполнитель сделает {c.get(k)!r}" for k in want if want[k] is not None and str(want[k]) != str(c.get(k))]


def registry_file(ctx, item_id):
    """(record, path) of a factory item; path None until the item is completed and its file exists."""
    rec = load_registry(ctx.state)["items"].get(item_id)
    if not rec or rec.get("status") != "completed" or not rec.get("local_path") or not rec.get("batch_id"):
        return rec, None
    path = ctx.out / rec["batch_id"] / rec["local_path"]
    return rec, (path if path.is_file() else None)


def full_copy(copy_):
    """Every printed string of a planned item, in overlay order (labels included — Codex impl #4; info-grid tiles — final Д4)."""
    copy_ = copy_ or {}
    if copy_.get("tiles"):
        return ([("hook", copy_.get("hook"))] + [("tile", x) for t in copy_["tiles"] for x in [t.get("title"), *(t.get("lines") or [])] if x]
                + [("cta", copy_.get("cta"))] + [("labels", x) for x in copy_.get("labels") or []])
    out = []
    for k in COPY_KEYS:
        v = copy_.get(k)
        for x in (v if isinstance(v, list) else [v]):
            if x:
                out.append((k, x))
    return out


def planned_item(ctx, item_id):
    """(batch_id, item) of an item of THIS order's sample or pack plan (Codex final Д5: never a registry record alone)."""
    runs = ctx.order.get("runs") or {}
    for run in (runs.get("sample") or {}, runs.get("pack") or {}):
        if run.get("batch"):
            b = read_json(ctx.out / run["batch"] / "batch.json", {"items": []})
            it = next((i for i in b.get("items") or [] if i["id"] == item_id), None)
            if it:
                return run["batch"], it
    raise Refusal(f"{item_id} нет в плане этого заказа")


def bound_file(ctx, item_id):
    """The generated file of a planned item, only when its registry record is bound to the same batch, prompt and model."""
    if SF41.enabled(ctx):return SF41.bound_file(ctx,item_id)
    batch, it = planned_item(ctx, item_id)
    rec, path = registry_file(ctx, item_id)
    if rec and (rec.get("batch_id") != batch or rec.get("prompt") != it.get("prompt") or rec.get("model") != it.get("model")):
        raise Refusal(f"запись {item_id} в реестре не совпадает с планом заказа (батч/промпт/модель) — такую картинку не берём")
    if path is not None:
        root = (ctx.out / batch).resolve()
        if root not in path.resolve().parents:
            raise Refusal(f"файл {item_id} лежит вне своего батча ({path}) — такую картинку не берём")
    return path


def build_card(ctx):
    """The full order card: answers with their sources, the executor's plan for the sample and for the pack, prices, checks."""
    if SF41.enabled(ctx):return SF41.card(ctx)
    if ctx.order.get('mode') == 'explore':
        from studio_explore import card
        return card(ctx)
    order = ctx.order
    title, keys = pending(ctx)
    if title is not None:
        raise Refusal(f"ещё не всё согласовано: группа «{title}» — {', '.join(KEY_RU.get(k, k) for k in keys) or 'ждёт предыдущих ответов'}")
    cid = ctx.concept_id()
    concept = ctx.concepts[cid]
    cast = C.authored_pack_values(concept)
    if cast and ctx.answer("pack_values") != cast:
        raise Refusal("пак не готов: явно выберите точный состав --set pack_values=" + ",".join(cast))
    basis = ctx.answer("basis")
    cands, basis_note = basis_candidates(ctx, basis)
    if cid not in cands:
        raise Refusal(f"концепт {cid} не следует из основы {basis} (подходят: {', '.join(cands)})")
    card = dict(order=order["id"], version=order["version"], media=order["media"], concept=cid, concept_name=concept["name"],
                concept_status=concept["status"], dossier_angle=concept.get("dossier_angle"), basis=basis, basis_note=basis_note,
                answers={k: v["value"] for k, v in (order.get("answers") or {}).items()},
                proposals=[k for k, v in (order.get("answers") or {}).items() if v.get("by") == "proposal"],
                learn=order.get("learn"), checks=[], gates=[], notes=list(ctx.notes))
    status = learn.dossier_status()
    if status:
        card["gates"].append(status)
    if concept.get("copy_approval"):
        card["copy_approval"] = concept["copy_approval"]
    if concept["status"] != "approved":
        if concept.get("copy_approval"):
            card["gates"].append(f"концепт {cid} — новая непроверенная гипотеза; точный текст и casting одобрены Max, но карточка, образец и полный пак требуют отдельных согласий")
        else:
            card["gates"].append(f"концепт {cid} — черновик текста (не одобрен Max)")
    if card["proposals"]:
        card["gates"].append("пункты по рекомендации завода, не подтверждены Max: " + ", ".join(KEY_RU.get(k, k) for k in card["proposals"]))
    if str(basis).startswith("own:"):
        src_media = "видео" if "источник — видео" in basis_note else None
        if src_media and order["media"] != "video":
            card["gates"].append("исходник продавал как видео: статика по его тексту — новая гипотеза, его CPA не наследуется")
    size = 1 if is_grid(ctx) else int(ctx.answer("pack_size") or 1)
    axis = ctx.answer("pack_axis")
    if order["media"] in ("static", "animated"):
        res = static_plan(ctx, 1)
        item = res["batch"]["items"][0] if res["batch"] else res["existing_base"]["item"]
        mism = verify_static(ctx, item)
        chatgpt = subscription(ctx)
        existing = res["existing_base"] and {k: v for k, v in res["existing_base"].items() if k != "item"}
        if existing and existing["ready"] and not registry_file(ctx, existing["id"])[1]:
            existing.update(ready=False, status="файл образца пропал — ingest/скачать заново")  # Codex fix-review Ф4
        credits = 0 if chatgpt or (existing and existing["ready"]) else item.get("est_credits", PRICE_ALT)
        card["sample"] = dict(item=item["id"], prompt=item["prompt"], copy=item.get("copy"), text=full_copy(item.get("copy")),
                              model=item.get("model"), credits=credits, existing=existing,
                              snapshot={k: item["effective_snapshot"].get(k) for k in ("format", "ratio", "persona", "scene", "emotion", "style", "hook_id", "brand", "archetype", "framing", "text_side")})
        if item["effective_snapshot"].get("visual_profile"):
            card["visual_profile"] = item["effective_snapshot"]["visual_profile"]
            card["sample"]["snapshot"]["visual_profile"] = card["visual_profile"]
        if concept.get("casting_presets"):
            card["casting"] = [dict(variant=f"V{index:02d}", persona=pid,
                                     label=ctx.presets["personas"][pid]["label"],
                                     intent=ctx.presets["personas"][pid]["look_neutral"],
                                     prompt=static_plan_for_persona(ctx, pid))
                               for index, pid in enumerate(cast, 1)]
            card["frozen"] = dict(controls=dict(concept["fixed_controls"], archetype=item["effective_snapshot"].get("archetype"), scene=concept["scene"], emotion=concept["emotion"]), text=card["sample"]["text"],
                                  image_source=ctx.answer("image_source"), motion=(dict(profile=ctx.answer("zoom_profile"),
                                                                    amount_percent=5, duration_s=ctx.answer("duration"), music=ctx.answer("music")) if order["media"] == "animated" else None),
                                  target_size=[1080, 1920], provenance="Fictional casting; age intent only; not a testimonial; internal only")
            if card.get("visual_profile"):
                card["frozen"]["visual_profile"] = card["visual_profile"]
            card["notes"].append("Source intent: Codex built-in image_gen through ChatGPT subscription only; no native executor capability is claimed by this planning card.")
            if concept.get("note"):
                card["notes"].append(concept["note"])
        if concept.get("editorial_variants"):
            card["editorial"] = [dict(variant=f"V{index:02d}", hook_id=hid, focus=focus,
                                      prompt=static_plan_for_persona(ctx, hid, "hook"))
                                 for index, (hid, focus) in enumerate(C.editorial_variants(concept).items(), 1)]
            card["frozen"] = dict(controls=concept["fixed_controls"], scene=concept["scene"], cta=item["copy"]["cta"],
                                  image_source=ctx.answer("image_source"), motion=None, target_size=[1080,1920],
                                  comparison="semantic data focus and headline together; fixed layout/brand, not cosmetic variation")
            card["notes"].append(concept["note"])
        own = (order.get("runs") or {}).get("sample") or {}
        if existing and not existing["ready"] and existing.get("batch") != own.get("batch"):
            card["gates"].append(f"такой образец уже спланирован в {existing['batch']}, но не готов ({existing['status']}): "
                                 + ("1 картинка по подписке" if chatgpt else f"≈{credits} кр.") + " — по кнопке того батча")
        card["sample"]["images"] = 1
        card["checks"] += mism or ["✓ образец: формат, пропорции, герой, сцена, эмоция, текст, бренд и модель совпадают с планом исполнителя"]
        card["sample"]["route"] = ("ChatGPT по подписке" if chatgpt else {"alt": "Higgsfield GPT Image 2.5", "grid": "Higgsfield GPT Image 2"}[model_key(ctx)])
        launched = (order.get("runs") or {}).get("pack")
        if launched:
            card["pack"] = dict(size=size, axis=axis, launched=launched, credits=launched.get("credits", 0), variations=[],
                                plan_sha256=((order.get("approvals") or {}).get("pack") or {}).get("plan_sha256"))
        elif size > 1:
            try:
                pres = static_plan(ctx, size, vary=axis)
                items = pres["batch"]["items"]
                var = [i for i in items if i.get("kind") != "base"]
                card["pack"] = dict(size=size, axis=axis, credits=(0 if chatgpt else round(sum(i["est_credits"] for i in var), 2)), images=len(var),
                                    variations=[dict(item=i["id"], value=i["effective_snapshot"].get(axis) if axis != "hook" else i.get("hook_id"),
                                                     label=_axis_label(ctx, axis, i), text=full_copy(i.get("copy"))) for i in var])
                card["pack"]["plan_sha256"] = digest([i["prompt"] for i in var])
            except (SystemExit, GuardrailError) as exc:
                card["pack"] = dict(size=size, axis=axis, refused=str(exc))
                card["checks"].append(f"✗ пак: {exc}")
    if order["media"] == "animated":
        music = ctx.answer("music")
        card["motion"] = dict(profile=ctx.answer("zoom_profile"), amount_percent=5, duration_s=ctx.answer("duration"), music=music)
        if card.get("visual_profile"):
            card["motion"]["fps"] = 30
            if music not in (None, "none"):
                card["motion"]["music_processing"] = dict(loudness_lufs=-18, true_peak_db=-1.5, fade_in_s=0, fade_out_s=1)
            card["frozen"]["motion"] = dict(card["motion"])
        if concept.get("music_requirement"):
            req = concept["music_requirement"]
            card["motion"]["music_requirement"] = req
            t = track(music)
            if not t or t.get("sha256") != req["sha256"] or t.get("status") != "approved" or not t.get("paid_ads_allowed"):
                card["checks"].append("✗ Beautiful Dream: exact source SHA256 has no unique approved ad-license registry evidence; parent must register/verify this source, no substitute")
        if music not in (None, "none"):
            t = track(music)
            if not (t.get("status") == "approved" and t.get("paid_ads_allowed")):
                card["gates"].append(f"трек {music}: прототип — ролик только для просмотра, в рекламу нельзя")
        card["gates"].append("зум делается из картинки образца: после генерации — studio attach (OCR всего текста и проверка обрезки при зуме)")
    if order["media"] == "video":
        pv = video_preview(ctx)
        o = pv["outputs"][0]
        r = o["effective_snapshot"]["resolved"]
        card["sample"] = dict(output=o["id"], recipe=o["recipe"], hook=o["hook"], persona=o["persona"], scene=o["effective_snapshot"]["controls"].get("scene"),
                              duration_s=o["duration_s"], ratio=o["ratio"], script=o["script"], labels=o["labels"],
                              voice=o["effective_snapshot"]["controls"].get("voice"), beats=[dict(role=b.get("semantic_role"), text=b.get("text"))
                                                                                            for b in r.get("beats", []) if b.get("text")],
                              credits=pv["est_credits"], cost_unknown=pv["cost_unknown"], jobs=pv["jobs"])
        mism = verify_video(ctx, o)
        card["checks"] += mism or ["✓ образец: рецепт, хук, герой, сцена, длительность и пропорции совпадают с планом vif"]
        card["gates"].append(f"голос — {card['sample']['voice']} (другого проверенного голоса нет)")
        card["gates"].append("пак видео студия не планирует: после одобренного образца — отдельным заказом (studio new --like) по одной оси")
    for k, v in (order.get("blocked_requests") or {}).items():
        card["checks"].append(f"✗ Max просил {KEY_RU.get(k, k)} = {v['value']!r} — так нельзя"
                              + (f" ({v['reason']})" if v.get("reason") else "")
                              + (f" (варианты: {', '.join(map(str, v['options']))})" if v.get("options") else "")
                              + f"; уточните пункт или уберите просьбу: studio set --order {order['id']} --set {k}=")
    if is_grid(ctx) and str(ctx.answer("pack_size") or 1) != "1":
        card["checks"].append(f"✗ у инфографики пака нет — размер {ctx.answer('pack_size')} не исполнится; studio set --order {order['id']} --set pack_size=1")
    labels = printed_labels(card)
    if labels:
        card["labels"] = labels
        disc = (order.get("answers") or {}).get("disclosure") or {}
        if disc.get("value") == "allow" and disc.get("by") == "max":  # Max's own word for THIS order (Codex final Д2)
            card["gates"].append("приписки на креативе разрешены Max для этого заказа: " + ", ".join(f"«{x}»" for x in labels))
        else:
            card["checks"].append("✗ исполнитель добавит приписку " + ", ".join(f"«{x}»" for x in labels)
                                  + " — по поправке Max 05.10 непрошенных приписок нет: выберите хук/формат без неё, либо Max решает, что этому "
                                    "формату она нужна (studio set --set disclosure=allow); шаблон, который ставит её сам, — задача исправления")
    card["ok"] = not any(c.startswith("✗") or ": согласовано" in c for c in card["checks"])
    card["plan_sha256"] = plan_fingerprint(card)
    card["progress"] = sample_progress(ctx)
    card["next"] = stage_next(ctx, card)
    card["card_sha256"] = digest({k: v for k, v in card.items() if k not in ("notes",)})
    return card


def printed_labels(card):
    """Footnote-like strings the executor would print: static copy `labels` (sample and pack) and video on-screen labels."""
    s = card.get("sample") or {}
    out = [x for k, x in s.get("text") or [] if k == "labels"]
    out += list(s.get("labels") or []) if card["media"] == "video" else []
    for v in (card.get("pack") or {}).get("variations") or []:
        out += [x for k, x in v.get("text") or [] if k == "labels"]
    return list(dict.fromkeys(out))


def _try(fn, *args):
    try:
        return fn(*args), None
    except Refusal as exc:
        return None, str(exc)


def sample_progress(ctx):
    """After go --sample: each step with its state re-checked from disk (a stale approval is never shown as valid)."""
    order, runs, ap = ctx.order, ctx.order.get("runs") or {}, ctx.order.get("approvals") or {}
    s = runs.get("sample")
    if not s:
        return None
    o, lines, st = order["id"], [], dict(review_valid=False)
    if order["media"] in ("static", "animated"):
        f, ferr = _try(bound_file, ctx, s["item"]) if s.get("item") else (None, None)
        manual = ((runs.get("images") or {}).get("base") or {}).get("origin") == "manual"
        lines.append(f"образец {s.get('item')} (батч {s.get('batch')}): " + ("картинка готова" if f else ferr if ferr else
                                                                           "не генерировался — картинка приложена вручную" if manual else
                                                                           "картинки ещё нет — " + (s.get("button") or "кнопка батча → gen → album")))
    if order["media"] == "animated":
        img, err = _try(current_image, ctx, "base")
        if img:
            lines.append(f"картинка для зума приложена ({'вручную' if img.get('origin') == 'manual' else 'из реестра'}), текст: {(img.get('text') or {}).get('status')}")
            rev = ap.get("image_review") or {}
            if rev.get("v"):
                lines.append(f"оценка картинки: {rev['v']}" + ("" if rev.get("sha256") == img["sha256"] else " — к прежней картинке, не действует"))
        elif (runs.get("images") or {}).get("base"):
            lines.append(f"картинка: {err}")
        r = (runs.get("renders") or {}).get("base")
        if r:
            _, err = _try(verified_render, ctx, "base", r)
            lines.append("ролик образца: " + ("готов" if not err else err))
    if order["media"] == "video" and s.get("file"):
        lines.append(f"ролик приложен: {Path(s['file']).name}")
    rev = ap.get("sample_review") or {}
    if rev.get("v"):
        art, err = _try(sample_artifact, ctx)
        valid = bool(art) and art[1] == rev.get("file_sha256")
        st["review_valid"] = valid and rev["v"] == "approve"
        if st["review_valid"]:
            # The card hash must bind pack consent to the viewed file, not just "approve".
            st["reviewed_files"] = [dict(file=str(art[0]), sha256=art[1])]
        lines.append(f"оценка образца Max: {rev['v']}" + ("" if valid else f" — не действует: {err or 'файл изменился после оценки'}"))
    pk = ap.get("pack") or {}
    if pk.get("version") == order["version"]:
        lines.append(f"согласие на пак: до {pk.get('credits')} кр.")
    return dict(lines=lines, **st)


def stage_next(ctx, card):
    """What to do next at this stage of the order (after the sample is launched the card never offers to approve it again)."""
    order, runs, ap = ctx.order, ctx.order.get("runs") or {}, ctx.order.get("approvals") or {}
    o = order["id"]
    if not runs.get("sample"):
        return None
    if runs.get("pack"):
        return ("Дальше: пак запущен — " + (runs["pack"].get("button") or "кнопка пака") + " → album / verdict"
                + (" / attach --variant и go --render" if order["media"] == "animated" else "")
                + " (после частичной генерации — status --batch: N = оставшиеся)")
    prog = card.get("progress") or {}
    if (ap.get("sample_review") or {}).get("v") == "approve" and not prog.get("review_valid"):
        return f"Дальше: образец изменился после оценки — покажите Max текущий файл и studio review --order {o} заново"
    if (ap.get("sample_review") or {}).get("v") == "approve":
        return (f"Дальше: пак — studio approve --order {o} --pack --credits N --evidence \"<слова Max>\" → studio go --order {o} --pack"
                if order["media"] != "video" else f"Дальше: пак видео — новым заказом studio new --like {o} с одной изменённой осью")
    button = (runs.get("sample") or {}).get("button")
    return (f"Дальше: образец запущен — {button or 'генерация по кнопке'} → (анимация: attach, оценка картинки, go --render) → studio review --order {o}"
            if order["media"] != "video" else f"Дальше: видео по docs/video.md → studio attach --order {o} --file <итоговый mp4> → studio review --order {o}")


def track(track_id):
    reg = read_json(HERE / "assets" / "music" / "registry.json", {"tracks": []})
    if str(track_id).startswith("source_sha256:"):
        sha = str(track_id).split(":", 1)[1]
        matches = [t for t in reg["tracks"] if t.get("sha256") == sha]
        return matches[0] if len(matches) == 1 else {}
    return next((t for t in reg["tracks"] if t["track_id"] == track_id), {})


def plan_fingerprint(card):
    """What the approval binds: the content the executor will render (prompt, exact copy, model, controls, motion), not the
    item ids — another batch planned meanwhile shifts the AIF numbering without changing the creative."""
    s = card.get("sample") or {}
    keep = {k: s.get(k) for k in ("prompt", "copy", "model", "snapshot", "recipe", "hook", "persona", "scene", "duration_s", "ratio", "script", "voice", "labels")}
    return digest(dict(sample=keep, motion=card.get("motion"), media=card["media"], concept=card["concept"], labels=card.get("labels"),
                       pack={k: (card.get("pack") or {}).get(k) for k in ("size", "axis", "plan_sha256")}))


def _axis_label(ctx, axis, item):
    import pack as P
    if axis == "hook":
        h = next((h for h in ctx.presets["hooks"] if h["id"] == item.get("hook_id")), {})
        return f"«{h.get('text', item.get('hook_id'))}»"
    v = item["effective_snapshot"].get(axis)
    return P.LABELS.get(axis, {}).get(v, str(v))


def render_card(card) -> str:
    if card.get('execution_version')==41:return SF41.render(card)
    if card.get('mode') == 'explore':
        from studio_explore import render
        return render(card)
    import pack as P
    lab = lambda ax, v: P.LABELS.get(ax, {}).get(v, v)  # noqa: E731
    a = card["answers"]
    L = [f"Заказ {card['order']} · {MEDIA_RU[card['media']]} · версия {card['version']}",
         f"Основа: {card['basis_note']} — концепт {card['concept']} «{card['concept_name']}» (досье {card['dossier_angle']})"]
    s = card.get("sample") or {}
    if card["media"] in ("static", "animated"):
        snap = s.get("snapshot", {})
        L.append(f"Формат: {lab('format', snap.get('format'))} · {snap.get('ratio')} · стиль {lab('style', snap.get('style'))} · "
                 f"бренд PersProtect: {'да' if snap.get('brand') == 'on' else 'нет'}")
        L.append("Весь текст на креативе (точно):")
        L += [f"  {k}: «{x}»" for k, x in s.get("text") or []]
        L.append(f"Герой: {lab('persona', snap.get('persona')) if snap.get('persona') else 'без человека'} · сцена «{lab('scene', snap.get('scene'))}»"
                 + (f" · эмоция {lab('emotion', snap.get('emotion'))}" if snap.get("persona") else ""))
        if card["media"] == "animated":
            m = card.get("motion") or {}
            L.append(f"Движение: {'приближение и возврат' if m.get('profile') == 'breathe' else 'медленное приближение'} +{m.get('amount_percent')}% · "
                     f"{m.get('duration_s')} с · музыка: {'нет' if m.get('music') == 'none' else m.get('music')}")
        if (card.get("motion") or {}).get("music_processing"):
            L.append("Обработка музыки: loudnorm -18 LUFS / -1.5 dBTP; fade-in 0 с, fade-out 1 с; подтвердите обработку утверждением этой карточки (не утверждена автоматически).")
        price = s.get("credits")
        L.append(f"Образец: 1 картинка {s.get('item')} · {s.get('route')}"
                 + (f" (уже спланирован: {s['existing']['batch']}, {'готов' if s['existing']['ready'] else 'не готов'})" if s.get("existing") else "")
                 + f" · {('≈' + str(price) + ' кр.') if price else '0 кр.'}")
    else:
        L.append(f"Видео: {s.get('recipe')} · {s.get('duration_s')} с · {s.get('ratio')} · герой {lab('persona', s.get('persona'))} · "
                 f"сцена «{lab('scene', s.get('scene'))}» · голос {s.get('voice')} · бренд: {'да' if a.get('brand', 'on') == 'on' else 'нет'}")
        L.append("Сценарий (говорит ведущий / голос):")
        L += [f"  {b['role']}: «{b['text']}»" for b in s.get("beats") or []] or [f"  «{s.get('hook')}»"]
        if s.get("labels"):
            L.append("Надписи на экране: " + " · ".join(f"«{x}»" for x in s["labels"]))
        L.append(f"Образец: 1 ролик · ≈{s.get('credits')} кр." + (" (часть цены неизвестна)" if s.get("cost_unknown") else ""))
    if card.get("casting"):
        L.append("Точный согласованный состав (возраст — casting intent, не проверенный факт):")
        L += [f"  {v['variant']}: {v['persona']} — {v['label']} | {v['intent']}" for v in card["casting"]]
        L.append("Заморожено: " + json.dumps(card["frozen"], ensure_ascii=False))
    if card.get("editorial"):
        L.append("Точный согласованный semantic focus и хук (без портрета):")
        L += [f"  {v['variant']}: {v['hook_id']} — {v['focus']}" for v in card["editorial"]]
        L.append("Заморожено: " + json.dumps(card["frozen"], ensure_ascii=False))
    p = card.get("pack")
    if p:
        if p.get("launched"):
            L.append(f"Пак запущен: {p['launched'].get('batch') or 'промпты вариаций'} · {len(p['launched'].get('items') or [])} шт.")
        elif p.get("refused"):
            L.append(f"Пак: ✗ {p['refused']}")
        else:
            price = (f"≈{p['credits']} кр." if p.get("credits") else
                     f"{p['images']} {pictures(p['images'])} по подписке · 0 кр." if p.get("images") else "0 кредитов")
            L.append(f"Пак после одобрения образца: всего {p['size']} (образец + {len(p['variations'])}), меняется {KEY_RU.get(p['axis'], p['axis'])}: "
                     + ", ".join(v.get("label") or str(v.get("value")) for v in p["variations"]) + f" · {price}")
    L += [f"Проверка: {c}" for c in card["checks"]]
    L += [f"⚠ {g}" for g in card["gates"]]
    if card.get("progress"):
        L.append("Ход заказа:")
        L += [f"  {x}" for x in card["progress"]["lines"]]
    if card.get("learn"):
        L.append(f"Данные рекламы: снимок {card['learn'].get('date')}")
    L += [f"· {n}" for n in card.get("notes") or []]
    L.append(card.get("next") or ("Дальше: «утверждаю» → studio approve --order {o} --card --evidence \"<слова Max>\" → studio go --order {o} --sample".format(o=card["order"])
             if card["ok"] else "Дальше: поправьте пункты (studio set) — карточку с расхождением утвердить нельзя."))
    return "\n".join(L)


# ---------------------------------------------------------------- the sample artifact (always read from disk)

def sample_artifact(ctx):
    """(path, sha256) of the current sample file, recomputed from disk. Refusal with the reason when there is none or it does
    not match its records (Codex impl #1, #2): a file swapped, deleted, re-rendered or re-attached is never the reviewed one."""
    if ctx.order.get('mode') == 'explore':
        from studio_explore import artifact
        return artifact(ctx)
    order, runs = ctx.order, ctx.order.get("runs") or {}
    media = order["media"]
    if media == "static":
        item = (runs.get("sample") or {}).get("item")
        if not item:
            raise Refusal("образца нет: studio go --sample")
        path = bound_file(ctx, item)
        if not path:
            raise Refusal(f"файла образца {item} нет (не сгенерирован или не скачан): status / ingest его батча")
        return path, file_sha(path)
    if media == "animated":
        r = (runs.get("renders") or {}).get("base")
        if not r:
            raise Refusal("ролика образца нет: studio go --render")
        return verified_render(ctx, "base", r)
    s_ = runs.get("sample") or {}
    v = s_.get("file")
    if not v:
        raise Refusal("файла видео-образца нет: после сборки по docs/video.md — studio attach --order … --file <итоговый mp4>")
    path = Path(v)
    if not path.is_file():
        raise Refusal(f"файла видео-образца нет: {path}")
    sha = file_sha(path)
    if sha != s_.get("file_sha256"):
        raise Refusal("ролик изменён после attach — после новой сборки и QA приложите заново (studio attach)")
    video_qa(path)  # the QA still holds for the file as it is now (Codex final2 Д7)
    return path, sha


def verified_render(ctx, key, r):
    """Image on disk = the attached one; spec recomputed from the order = the spec the manifest was rendered from; output = manifest."""
    man_path = Path(r["out"]) / "manifest.json"
    man = read_json(man_path)
    img = current_image(ctx, key)
    spec, _ = zoom_spec(ctx, key, img, image_evidence(ctx, key))
    if spec_hash(spec) != r.get("spec_sha256") or (man or {}).get("spec_sha256") != r.get("spec_sha256"):
        raise Refusal(f"ролик {key} собран не по текущей спецификации заказа — нужен новый рендер (studio go --render)")
    if not man or man.get("status") != "complete":
        raise Refusal(f"рендер {key} не завершён: {man_path}")
    out = Path(man.get("output") or "")
    if not out.is_file():
        raise Refusal(f"файла ролика {key} нет: {out}")
    sha = file_sha(out)
    if sha != man.get("output_sha256"):
        raise Refusal(f"ролик {key} изменён после рендера (хеш не совпал с манифестом)")
    if man.get("source_sha256") != img.get("sha256"):
        raise Refusal(f"ролик {key} сделан не из текущей картинки — нужен новый рендер (studio go --render)")
    return out, sha


def spec_hash(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True, allow_nan=False).encode("utf8")).hexdigest()


def image_evidence(ctx, key):
    ap = ctx.order.get("approvals") or {}
    if key == "base":
        rev = ap.get("image_review") or {}
        img = ((ctx.order.get("runs") or {}).get("images") or {}).get("base") or {}
        if not (rev.get("v") == "approve" and rev.get("sha256") == img.get("sha256")):
            raise Refusal("картинку образца сначала оценивает Max: studio review --order … --stage image --v approve --evidence \"…\"")
        return rev["evidence"]
    pack = ap.get("pack") or {}
    if pack.get("version") != ctx.order["version"]:
        raise Refusal("вариации рендерятся только после согласия на пак")
    return pack["evidence"]


def zoom_dims(w, h, target=1080):
    """Even output size near `target` width whose ratio stays within the compositor's 0.0001 of the source (no crop, no pad):
    ChatGPT draws 941×1672 for «9:16» — 1084×1926 keeps its exact proportions."""
    r = w / h
    for width in range(target, target + 64, 2):
        height = round(width / r / 2) * 2
        if abs(width / height - r) <= 0.00009:
            return width, height
    return w // 2 * 2, h // 2 * 2


def current_image(ctx, key):
    img = ((ctx.order.get("runs") or {}).get("images") or {}).get(key)
    if not img:
        raise Refusal(f"картинки {key} нет: studio attach")
    p = Path(img["path"])
    if not p.is_file() or file_sha(p) != img["sha256"]:
        raise Refusal(f"картинка {key} изменена или удалена после attach — приложите заново")
    return img


# ---------------------------------------------------------------- approvals and runs

def check_card_expectations(card, expect_version=None, expect_card_sha256=None):
    """Called inside the CLI order lock, before any consent mutation."""
    if ((expect_version is not None and expect_version != card['version']) or
            (expect_card_sha256 is not None and expect_card_sha256 != card['card_sha256'])):
        raise Refusal('Карточка изменилась; обновите карточку и подтвердите заново')


def approve(ctx, what, evidence, credits=None, images=None, *, expect_version=None, expect_card_sha256=None):
    if ctx.order.get('mode') == 'explore':
        from studio_explore import approve as explore_approve
        return explore_approve(ctx,what,evidence,credits,images,
                               expect_version=expect_version, expect_card_sha256=expect_card_sha256)
    if not evidence or not evidence.strip():
        raise Refusal("нужны слова Max (--evidence), иначе согласия нет")
    order = ctx.order
    card = build_card(ctx)
    check_card_expectations(card, expect_version, expect_card_sha256)
    ap = order.setdefault("approvals", {})
    if what == "card":
        if not card["ok"]:
            raise Refusal("карточка с расхождениями: " + "; ".join(c for c in card["checks"] if not c.startswith("✓")))
        for k, v in (order.get("answers") or {}).items():
            if v.get("by") == "proposal":
                v["by"] = "max"  # Max approved the whole card, recommendations included
        card = build_card(ctx)
        ap["card"] = dict(version=order["version"], card_sha256=card["card_sha256"], plan_sha256=card["plan_sha256"], evidence=evidence, at=now_iso())
        order["status"] = "approved"
        event(order, "approve_card", version=order["version"])
        return ap["card"]
    if what == "pack":
        if order["media"] == "video":
            raise Refusal("пак видео студия не планирует: после одобренного образца — studio new --like " + order["id"] + " с осью вариаций")
        check_review(ctx)
        p = card.get("pack")
        if not p or p.get("refused"):
            raise Refusal("пак не спланирован: " + str((p or {}).get("refused") or "размер пака 1"))
        need = p.get("credits") or 0
        given = money(credits) if credits is not None else None
        if given is None or given + 1e-9 < need:
            raise Refusal(f"пак стоит ≈{need} кр.; согласие нужно на эту сумму (--credits {ceil_credits(need)})")
        ap["pack"] = dict(version=order["version"], card_sha256=card['card_sha256'], plan_sha256=p["plan_sha256"], credits=given, evidence=evidence,
                          sample_sha256=ap["sample_review"]["file_sha256"], at=now_iso())
        event(order, "approve_pack", credits=given)
        return ap["pack"]
    raise Refusal("approve: --card или --pack")


def check_review(ctx):
    """The sample review still holds: same version, «approve», and the file on disk is the reviewed one."""
    ap = ctx.order.get("approvals") or {}
    rev = ap.get("sample_review")
    if not rev or rev.get("v") != "approve":
        raise Refusal("пак — только после одобренного образца (studio review … --v approve)")
    if rev.get("version") != ctx.order["version"]:
        raise Refusal("оценка образца относится к другой версии заказа")
    _, sha = sample_artifact(ctx)
    if sha != rev.get("file_sha256"):
        raise Refusal("файл образца изменился после оценки — нужна новая оценка")
    return rev


def require_card(ctx, current=None):
    ap = (ctx.order.get("approvals") or {}).get("card")
    if not ap or ap.get("version") != ctx.order["version"]:
        raise Refusal("карточка не утверждена (или изменилась после утверждения): studio card → «утверждаю» → studio approve --card")
    card = current if current is not None else build_card(ctx)
    if card["plan_sha256"] != ap["plan_sha256"]:
        raise Refusal("план исполнителя изменился после утверждения карточки — покажите карточку заново")
    return card


def execution_button(ctx, stage):
    """Recheck studio consent when a transport displays/presses an already planned executor button.

    This is read-only: the command and price remain those issued by go, and the executor
    still owns its journal, quota and final pre-send gates. Console/Hermes must not derive prices.
    """
    ctx.check_pin()
    if stage not in ('sample', 'pack'):
        raise Refusal('этап: sample или pack')
    run = (ctx.order.get('runs') or {}).get(stage)
    if not run:
        raise Refusal('сначала studio go --' + stage)
    if ctx.order.get('mode') == 'explore':
        from studio_explore import authorize, button
        authorize(ctx, stage)
        return button(ctx, run, _authorized=True)
    card = require_card(ctx)
    if stage == 'pack':
        rev = check_review(ctx)
        consent = (ctx.order.get('approvals') or {}).get('pack') or {}
        pack = card.get('pack') or {}
        if (consent.get('version') != ctx.order['version'] or consent.get('sample_sha256') != rev['file_sha256']
                or consent.get('plan_sha256') != pack.get('plan_sha256')
                or money(consent.get('credits')) < money(pack.get('credits'))):
            raise Refusal('студия требует нового согласия на точный пак и текущий образец')
    if run.get('route') != 'factory':
        raise Refusal('Студия выдала план видео без команды с подтверждением суммы. Следуйте next студии.')
    return run.get('button') or ''


def go(ctx, stage):
    if ctx.order.get('mode') == 'explore':
        from studio_explore import go as explore_go
        return explore_go(ctx,stage)
    order = ctx.order
    runs = order.setdefault("runs", {})
    if stage == "sample":
        if runs.get("sample"):
            return dict(step="already", run=runs["sample"], next="образец по этому заказу уже запущен: studio card / review (повторно не планирую)")
        card = require_card(ctx)
        if order["media"] == "video":
            return go_video(ctx, card)
        res = static_plan(ctx, 1, write=True)
        if res["batch"] is None:
            ex = res["existing_base"]
            ready = ex["ready"] and bool(registry_file(ctx, ex["id"])[1])
            credits = 0 if ready or subscription(ctx) else ex["item"].get("est_credits", PRICE_ALT)
            runs["sample"] = dict(route="factory", model=model_key(ctx), item=ex["id"], batch=ex["batch"], credits=credits, existing=True, at=now_iso())
            if not ready:
                runs["sample"]["button"] = gen_command(ctx, ex["batch"], 1, credits)
            nxt = ("образец уже готов → album --batch … и оценка" if ready
                   else f"образец спланирован раньше ({ex['batch']}), не готов: status, затем " + runs["sample"]["button"])
        else:
            b = res["batch"]
            credits = b["est_credits"]
            runs["sample"] = dict(route="factory", model=model_key(ctx), item=b["items"][0]["id"], batch=b["batch_id"], credits=credits, at=now_iso())
            runs["sample"]["button"] = nxt = gen_command(ctx, b["batch_id"], 1, credits)
        nxt += " → album → " + ("studio attach (возьмёт картинку образца) → review --stage image → go --render → review" if order["media"] == "animated"
                                else "studio review")
        order["lock_runs"] = True
        order["status"] = "sample"
        event(order, "go_sample", **{k: v for k, v in runs["sample"].items() if k != "at"})
        return dict(step="static_sample", run=runs["sample"], next=nxt)
    if stage == "render":
        return go_render(ctx)
    if stage == "pack":
        if order["media"] == "video":
            raise Refusal("пак видео студия не планирует (см. карточку)")
        if runs.get("pack"):
            return dict(step="already", run=runs["pack"], next="пак по этому заказу уже запущен (повторно не планирую)")
        ap = (order.get("approvals") or {}).get("pack")
        if not ap or ap.get("version") != order["version"]:
            raise Refusal("пак не согласован: studio approve --order … --pack --credits N --evidence \"…\"")
        rev = check_review(ctx)
        if rev["file_sha256"] != ap.get("sample_sha256"):
            raise Refusal("согласие на пак дано для другого файла образца — согласуйте пак заново")
        card = build_card(ctx)
        p = card.get("pack") or {}
        if p.get("plan_sha256") != ap["plan_sha256"]:
            raise Refusal("план пака изменился после согласия — покажите карточку заново")
        res = static_plan(ctx, int(ctx.answer("pack_size")), vary=ctx.answer("pack_axis"), write=False)
        b = res["batch"]
        sample = (runs.get("sample") or {}).get("item")
        if b["pack"].get("base_ref") != sample:
            raise Refusal(f"пак не опирается на одобренный образец ({b['pack'].get('base_ref')} ≠ {sample}) — так не запускаем")
        if b["est_credits"] > ap["credits"] + 1e-9:
            raise Refusal(f"пак дороже согласованного: {b['est_credits']} > {ap['credits']}")
        b = static_plan(ctx, int(ctx.answer("pack_size")), vary=ctx.answer("pack_axis"), write=True)["batch"]
        runs["pack"] = dict(route="factory", model=model_key(ctx), batch=b["batch_id"], credits=b["est_credits"], items=[i["id"] for i in b["items"]],
                            button=gen_command(ctx, b["batch_id"], len(b["items"]), b["est_credits"]), at=now_iso())
        order["status"] = "pack"
        event(order, "go_pack", batch=b["batch_id"], credits=b["est_credits"])
        tail = (" → studio attach --variant <item> (по каждой) → go --render" if order["media"] == "animated" else " → verdict по картинкам")
        return dict(step="static_pack", run=runs["pack"], next=gen_command(ctx, b["batch_id"], len(b["items"]), b["est_credits"]) + " → album" + tail)
    raise Refusal("go: --sample, --render или --pack")


def go_video(ctx, card):
    import vif_plan
    row = video_preview(ctx)["row"]
    with contextlib.redirect_stdout(io.StringIO()):
        plan = vif_plan.plan_concepts([row], ctx.vif_out, ctx.vif_state, disclosure=disclosure_mode(ctx))
    runs = ctx.order.setdefault("runs", {})
    runs["sample"] = dict(route="vif", request=plan.get("request_id"), batch=(plan.get("batches") or [{}])[0].get("batch_id"),
                          est_credits=(plan.get("totals") or {}).get("est_credits"), plan=plan.get("path"), at=now_iso())
    ctx.order["lock_runs"] = True
    ctx.order["status"] = "sample"
    event(ctx.order, "go_sample", route="vif", request=runs["sample"]["request"])
    return dict(step="vif_plan", run=runs["sample"],
                next="Дальше — по docs/video.md: бюджет в леджере → «go» Max на сумму → vif.py submit по фазам (не повторять при неизвестном "
                     f"исходе) → сборка → studio attach --order {ctx.order['id']} --file <итоговый mp4> → studio review")


def attach(ctx, src=None, variant=None):
    """An image for the Tixu zoom (ChatGPT file, or — on the Higgsfield route — the generated sample/pack item), or the final mp4
    of a video sample. Copies/hashes, OCR against every printed string, crop safety at the max zoom; voids what depended on the
    previous image (its review, render, sample review and pack approval)."""
    order = ctx.order
    runs = order.setdefault("runs", {})
    sample = runs.get("sample") or {}
    if order["media"] == "video":
        if not src:
            raise Refusal("attach для видео: --file <итоговый mp4 из сборки vif>")
        path = Path(src).resolve()
        if not path.is_file():
            raise Refusal(f"нет файла {path}")
        batch = sample.get("batch")
        root = (Path(ctx.vif_out) / "video" / str(batch)).resolve() if batch else None
        if path.suffix.lower() != ".mp4":
            raise Refusal("видео-образец — итоговый .mp4 сборки")
        if not root or root not in path.parents:
            raise Refusal(f"видео-образец должен лежать в выходе своего запроса ({root}), а не {path}")
        if path.stat().st_size == 0:
            raise Refusal("пустой файл")
        qa = video_qa(path)
        sample.update(file=str(path), file_sha256=file_sha(path), qa=qa, attached_at=now_iso())
        _void_after_sample(order, "новый файл видео-образца")
        event(order, "attach_video", sha256=sample["file_sha256"])
        return dict(path=str(path), sha256=sample["file_sha256"], text=dict(status="not_checked", note="видео проверяет vif qa и человек"))
    key = variant or "base"
    if not sample:
        raise Refusal("сначала образец: studio go --sample")
    item = variant or sample.get("item")
    if variant and variant not in ((runs.get("pack") or {}).get("items") or []):
        raise Refusal(f"{variant}: такого варианта пака нет")
    if src:
        src, origin = Path(src), "manual"  # fallback: the same exact prompt drawn by hand (ChatGPT app), when the executor is unavailable
    else:
        src = bound_file(ctx, item)
        origin = "factory"
        if not src:
            raise Refusal(f"картинки {item} ещё нет (не сгенерирована или не скачана): status / ingest её батча")
    if not src.is_file():
        raise Refusal(f"нет файла {src}")
    tz = tixu()
    meta = tz.inspect_source(src)
    _, plan_item = planned_item(ctx, item)
    copy_ = plan_item.get("copy") or {}
    w, h = meta["width"], meta["height"]
    if not SF41.enabled(ctx) and C.authored_pack_values(ctx.concepts.get(ctx.concept_id(), {})) and w * 16 != h * 9:
        raise Refusal("approved character pack requires exact 9:16 source for 1080x1920 output; no crop or silent near-ratio resize")
    want = ctx.answer("ratio")
    rw, rh = (int(x) for x in want.split(":"))
    if abs(w / h - rw / rh) > 0.01:
        raise Refusal(f"пропорции картинки {w}×{h} ≠ {want}: перегенерируйте нужного размера (обрезать нельзя — уедет текст)")
    dest = Path(ctx.orders_root) / order["id"] / "images" / f"{key}-{meta['sha256'][:12]}{src.suffix.lower()}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    sha = file_sha(dest)
    check = text_check(dest, plan_item, w, h)
    rec = dict(path=str(dest), sha256=sha, width=w, height=h, text=check, source=str(src), origin=origin, item=item, at=now_iso())
    old = (runs.setdefault("images", {}).get(key) or {}).get("sha256")
    runs["images"][key] = rec
    if old != sha:
        (runs.get("renders") or {}).pop(key, None)
        if key == "base":
            ap = order.setdefault("approvals", {})
            if ap.pop("image_review", None):
                event(order, "approval_voided", what="image_review", why="новая картинка образца")
            _void_after_sample(order, "новая картинка образца")
    order["status"] = "review"
    event(order, "attach", variant=key, sha256=sha, text=check.get("status"))
    return dict(rec, next=attach_next(order["id"], key, check))


def attach_next(oid, key, check):
    st = check.get("status")
    if st == "fail":
        miss = [str(i.get("word") or "?") for i in check.get("issues") or [] if i.get("type") == "missing_word"]
        extra = [str(i.get("word") or "?") for i in check.get("issues") or [] if i.get("type") == "extra_word"]
        kinds = {"order": "порядок слов другой", "duplicated_word": "слово повторено"}
        other = [kinds.get(i.get("type"), i.get("type")) for i in check.get("issues") or [] if i.get("type") not in ("missing_word", "extra_word")]
        why = "; ".join(x for x in (
            ("нет: " + ", ".join(miss[:8]) + (" …" if len(miss) > 8 else "")) if miss else "",
            ("лишнее: " + ", ".join(extra[:8]) + (" …" if len(extra) > 8 else "")) if extra else "",
            ", ".join(dict.fromkeys(other)) if other else "",
            ("уедет за край при зуме: " + ", ".join(map(str, check["cropped_at_max_zoom"][:8]))) if check.get("cropped_at_max_zoom") else "") if x)
        return (f"картинка не годится — текст не совпал с карточкой ({why}). Ролик из неё не собирается: новая генерация "
                f"(redo по кнопке) или другая картинка — studio attach --order {oid} --file <png>")
    if st == "unavailable":
        hint = "OCR недоступен — Max сверяет весь текст и края кадра глазами; "
    else:
        hint = ""
    if key == "base":
        return f"{hint}покажите картинку Max → studio review --order {oid} --stage image --v approve|rework|reject --evidence \"<слова Max>\""
    return f"{hint}вариация {key} приложена → studio go --order {oid} --render"


def video_qa(path):
    """The assembled mp4 must have passed `vif.py qa` (qa.json next to it, same file, checked after it was written) and still
    decode to the duration QA measured (Codex final Д7: an extension and a folder prove nothing)."""
    qa = read_json(path.parent / "qa.json")
    if not qa:
        raise Refusal(f"у ролика нет QA сборки ({path.parent / 'qa.json'}): сначала python vif.py qa --render {path.parent}")
    qv = Path(str(qa.get("video") or ""))
    # the whole relative path is kept; a bare file name means «next to qa.json» (Codex final3: never reduce a path to its basename)
    candidates = [qv] if qv.is_absolute() else [HERE.parent / qv, HERE / qv] + ([path.parent / qv] if qv.parent == Path(".") else [])
    if not any(c.resolve() == path.resolve() for c in candidates if str(qv)):
        raise Refusal(f"QA в {path.parent} — для другого файла ({qv})")
    if qa.get("video_sha256") and qa["video_sha256"] != file_sha(path):
        raise Refusal("хеш ролика не совпадает с QA — перепроверьте сборку")
    if qa.get("pass") is not True:
        raise Refusal("QA сборки не пройдена — такой ролик Max не показываем как образец")
    if str(qa.get("checked_at") or "") < datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds"):
        raise Refusal("ролик изменён после QA — перепроверьте: python vif.py qa --render " + str(path.parent))
    try:
        out = subprocess.run([tixu().tool("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)],
                             capture_output=True, text=True, encoding="utf8", timeout=120)
        if out.returncode != 0:
            raise ValueError(f"код {out.returncode}: {(out.stderr or '').strip()[:200]}")
        probe = json.loads(out.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise Refusal(f"ролик не читается ffprobe: {exc}")
    try:
        dur = float((probe.get("format") or {}).get("duration"))
        want = float((qa.get("probe") or {}).get("duration"))
    except (TypeError, ValueError):
        raise Refusal("нет длительности ролика в ffprobe или в QA — так не принимаю") from None
    if not any(s.get("codec_type") == "video" for s in probe.get("streams") or []) or not (math.isfinite(dur) and dur > 0):
        raise Refusal("файл не видео (ffprobe не нашёл видеопоток)")
    if not (math.isfinite(want) and want > 0) or abs(dur - want) > 0.2:
        raise Refusal(f"длительность {dur:.2f} с ≠ {want:.2f} с из QA — это не тот ролик")
    return dict(pass_=True, checked_at=qa.get("checked_at"), duration_s=round(dur, 2))


def item_copy(ctx, item_id):
    """The exact copy of the item as planned for THIS order (the approved plan, not the registry — Codex final Д5)."""
    return planned_item(ctx, item_id)[1].get("copy") or {}


def _void_after_sample(order, why):
    ap = order.setdefault("approvals", {})
    for k in ("sample_review", "pack"):
        if ap.get(k):
            ap[k] = None
            event(order, "approval_voided", what=k, why=why)


def text_check(path, item, w, h, amount=5):
    """OCR every printed string (labels and info-grid tiles included) and check that no word leaves the frame at the maximum zoom."""
    import textcheck as T
    copy_ = item.get("copy") or {}
    expected = [x for _, x in full_copy(copy_)]
    data = T.ocr_structured(path)
    if data is None:
        return dict(status="unavailable", note="OCR недоступен — текст и обрезку проверяет человек")
    lines = [ln.get("text", "") for ln in data.get("lines", [])]
    cmp = T.compare_grid(item, lines) if copy_.get("tiles") else T.compare(expected, lines)
    scale = 1 + amount / 100
    vw, vh = w / scale, h / scale
    x0, y0 = (w - vw) * 0.5, (h - vh) * 0.5
    out = []
    for ln in data.get("lines", []):
        for word in ln.get("words", []) or []:
            bx, by, bw, bh = word.get("bbox") or (0, 0, 0, 0)
            if bx < x0 or by < y0 or bx + bw > x0 + vw or by + bh > y0 + vh:
                out.append(word.get("text"))
    return dict(status="pass" if cmp["status"] == "pass" and not out else "fail", ocr=cmp["status"], issues=cmp["issues"],
                expected=expected, cropped_at_max_zoom=out, max_zoom=f"+{amount}% по центру")


def tixu():
    spec = importlib.util.spec_from_file_location("tixu_zoom", HERE / "creative_control" / "tixu_zoom.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def zoom_spec(ctx, key, img, image_evidence):
    ap = ctx.order.get("approvals") or {}
    music = ctx.answer("music")
    if music == "none":
        msec, ad_ok = {"mode": "none", "approved": True, "approval_evidence": ap["card"]["evidence"]}, True
    else:
        t = track(music)
        ad_ok = t.get("status") == "approved" and bool(t.get("paid_ads_allowed"))
        msec = {"path": str(HERE / "assets" / "music" / t["file"]), "sha256": t["sha256"], "approved": True,
                "approval_evidence": ap["card"]["evidence"], "license_evidence": t.get("license_evidence") or t.get("license_name") or "",
                "ad_license_status": "licensed" if ad_ok else "prototype_only", "loudness_lufs": -18, "true_peak_db": -1.5,
                "processing_approval_evidence": "studio: local loudnorm -18 LUFS / -1.5 dBTP", "fade_in_s": 0, "fade_out_s": 1}
    if not SF41.enabled(ctx) and C.authored_pack_values(ctx.concepts.get(ctx.concept_id(), {})):
        if img["width"] * 16 != img["height"] * 9:
            raise Refusal("approved character pack requires exact 9:16 source for 1080x1920 output")
        tw, th = 1080, 1920
    else:
        tw, th = zoom_dims(img["width"], img["height"])
    spec = {"media_type": "living_static", "creative_family": "static_zoom_music", "rendering_route": "chatgpt_static_local_zoom",
            "image_source": "chatgpt_subscription" if ctx.answer("image_source") == "chatgpt" else "import_approved_static",
            "local_route_approval": ap["card"]["evidence"],
            "static_source": {"path": img["path"], "sha256": img["sha256"], "approved": True, "approval_evidence": image_evidence,
                              "copy_review_evidence": f"OCR {img['text'].get('ocr')} ({len(img['text'].get('expected') or [])} строк)",
                              "crop_review_evidence": f"max zoom {img['text'].get('max_zoom')}: за край уходит {img['text'].get('cropped_at_max_zoom')}"},
            "zoom": {"profile": ctx.answer("zoom_profile"), "amount_percent": 5, "anchor_x": 0.5, "anchor_y": 0.5, "whole_frame": True,
                     "fps": 30, "width": tw, "height": th, "duration_s": int(ctx.answer("duration")), "approved": True,
                     "approval_evidence": ap["card"]["evidence"]},
            "music": msec, "prototype_fixture": not ad_ok}
    return spec, ad_ok


def render_jobs(count):
    override = os.environ.get('STUDIO_RENDER_JOBS')
    if override is not None:
        try:
            jobs = int(override)
        except ValueError:
            raise Refusal('STUDIO_RENDER_JOBS должен быть положительным целым') from None
        if jobs < 1:
            raise Refusal('STUDIO_RENDER_JOBS должен быть положительным целым')
        return min(jobs, count)
    return min(4, count, max(1, (os.cpu_count() or 1)//4))


def go_render(ctx):
    """Tixu zoom for the approved image(s): spec from the order, local render (0 credits). A cached render is reused only if its
    file, hash and spec still match; otherwise a fresh directory is rendered."""
    order = ctx.order
    runs = order.setdefault("runs", {})
    ap = order.get("approvals") or {}
    images = runs.get("images") or {}
    pack_ok = bool(ap.get("pack")) and ap["pack"].get("version") == order["version"]
    targets = [k for k in images if k == "base" or pack_ok]
    if not targets:
        raise Refusal("нет картинки для зума: studio attach")
    jobs = render_jobs(len(targets))
    started = time.perf_counter()
    done, failures, timings, prepared = {}, {}, {}, {}
    tz = tixu()
    def prepare(k):
        img = current_image(ctx, k)
        evidence = image_evidence(ctx, k)
        if img["text"].get("status") == "fail":
            raise Refusal(f"{k}: текст не прошёл проверку ({img['text'].get('issues')}; за край уходит {img['text'].get('cropped_at_max_zoom')}) — "
                          "перегенерируйте картинку")
        spec, ad_ok = zoom_spec(ctx, k, img, evidence)
        spec_sha = spec_hash(spec)
        out = Path(ctx.orders_root) / order["id"] / "renders" / f"{k}-{spec_sha[:12]}"
        def cached(directory, selected=None):
            try:
                man = read_json(directory / "manifest.json")
                if not (man and man.get("status") == "complete" and man.get("spec_sha256") == spec_sha
                        and Path(man.get("output") or "").is_file() and file_sha(man["output"]) == man.get("output_sha256")):
                    return None
                if selected and any(selected.get(field) != man.get(field)
                                    for field in ('status', 'spec_sha256', 'output', 'output_sha256')):
                    return None
                return man
            except (OSError, ValueError, TypeError):
                return None

        # A successful retry lives in a suffixed directory. The order's choice
        # is authoritative; checking the canonical directory first can silently
        # replace a sample that Max already reviewed.
        selected = (runs.get('renders') or {}).get(k) or {}
        selected_out = Path(selected['out']) if selected.get('out') else None
        man = cached(selected_out, selected) if selected_out else None
        approval = ap.get('sample_review') or {}
        approved_sample = k == 'base' and approval.get('v') == 'approve'
        if man:
            if approved_sample and (man['output_sha256'] != approval.get('file_sha256')
                                    or Path(man['output']) != Path(approval.get('file') or '')):
                raise Refusal('base: выбранный рендер не совпадает с одобренным образцом; нужно повторное согласование')
            return spec, ad_ok, spec_sha, selected_out, man, True
        if approved_sample:
            raise Refusal('base: одобренный образец изменён или недоступен; нужно повторное согласование перед рендером')
        man = cached(out)
        return spec, ad_ok, spec_sha, out, man, bool(man)

    def render_target(k):
        spec, ad_ok, spec_sha, out, man, reuse = prepared[k]
        if not reuse:
            if out.exists() and any(out.iterdir()):
                out = out.with_name(out.name + "-" + now_iso()[11:19].replace(":", ""))
            man = tz.render(spec, out, confirm_local=True, prototype=not ad_ok)
        return dict(out=str(out), output=man.get("output"), output_sha256=man.get("output_sha256"),
                    status=man.get("status"), prototype=not ad_ok, spec_sha256=spec_sha, at=now_iso())

    # Order checks and all mutations stay on the caller thread.
    for k in targets:
        phase = time.perf_counter()
        try:
            prepared[k] = prepare(k)
        except Exception as exc:
            failures[k] = str(exc)
            timings[k] = time.perf_counter()-phase
    def timed_target(k):
        phase = time.perf_counter()
        try:
            return render_target(k), None, time.perf_counter()-phase
        except Exception as exc:
            return None, str(exc), time.perf_counter()-phase
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = {k: pool.submit(timed_target, k) for k in targets if k in prepared}
        for k in targets:
            if k not in pending:
                continue
            result, error, elapsed = pending[k].result()
            timings[k] = elapsed
            if error is not None:
                failures[k] = error
            else:
                runs.setdefault('renders', {})[k] = result
                done[k] = result
    timings = {k: timings[k] for k in targets}
    total = time.perf_counter()-started
    order["status"] = "review"
    event(order, 'render', items=list(done), failures={k: failures[k] for k in targets if k in failures},
          total_s=total, targets_s=timings)
    print(f"Рендер: всего {total:.2f} с; " + '; '.join(f'{k}: {timings[k]:.2f} с' for k in targets), file=sys.stderr)
    if failures:
        save_order(ctx.orders_root, order)
        raise Refusal('рендер: ' + '; '.join(f'{k}: {failures[k]}' for k in targets if k in failures))
    return dict(step="rendered", renders=done, total_s=total, targets_s=timings,
                next="Посмотрите ролик(и) → studio review --order " + order["id"] + " --v approve|rework|reject --evidence \"…\"")


def preview(ctx, stage=None):
    """Current review target, captured under the same order lock as review."""
    if stage == 'image':
        img = current_image(ctx, 'base')
        files, sha = [dict(file=img['path'], sha256=img['sha256'])], img['sha256']
    else:
        artifact, sha = sample_artifact(ctx)
        files = ([dict(file=r['path'], sha256=r['sha256'], id=r['id']) for r in artifact]
                 if ctx.order.get('mode') == 'explore' else [dict(file=str(artifact), sha256=sha)])
    return dict(order=ctx.order['id'], version=ctx.order['version'], stage=stage or 'video', files=files, sha256=sha)


def check_review_expectations(ctx, files, sha, expect_version=None, expect_file=None, expect_sha=None):
    expected = [expect_file] if isinstance(expect_file, (str, Path)) else expect_file
    if ((expect_version is not None and expect_version != ctx.order['version']) or
            (expect_sha is not None and expect_sha != sha) or
            (expected is not None and [Path(p).resolve() for p in expected] != [Path(p).resolve() for p in files])):
        raise Refusal('образец изменился, обновите просмотр и подтвердите заново')


def review(ctx, verdict, evidence, stage=None, note="", *, expect_version=None, expect_file=None, expect_sha=None):
    if ctx.order.get('mode') == 'explore':
        from studio_explore import review as explore_review
        return explore_review(ctx,verdict,evidence,expect_version=expect_version,expect_file=expect_file,expect_sha=expect_sha)
    if not evidence or not evidence.strip():
        raise Refusal("нужны слова Max (--evidence)")
    if verdict not in ("approve", "rework", "reject"):
        raise Refusal("--v approve | rework | reject")
    order = ctx.order
    if stage == "image":
        img = current_image(ctx, "base")
        check_review_expectations(ctx, [img['path']], img['sha256'], expect_version, expect_file, expect_sha)
        if verdict == "approve" and (img.get("text") or {}).get("status") == "fail":
            raise Refusal("картинка не прошла проверку текста (" + attach_next(order["id"], "base", img["text"]).split("(", 1)[-1].split(")")[0]
                          + ") — одобрить нельзя: rework/reject или новая картинка (studio attach)")
        ap = order.setdefault('approvals', {})
        ap["image_review"] = dict(v=verdict, sha256=img["sha256"], file=img['path'], evidence=evidence, note=note, version=order["version"], at=now_iso())
        if verdict != "approve":
            (order.get("runs") or {}).get("renders", {}).pop("base", None)
            _void_after_sample(order, f"картинка образца: {verdict}")
        event(order, "review_image", v=verdict)
        return ap["image_review"]
    path, sha = sample_artifact(ctx)
    check_review_expectations(ctx, [path], sha, expect_version, expect_file, expect_sha)
    ap = order.setdefault('approvals', {})
    ap["sample_review"] = dict(v=verdict, file_sha256=sha, file=str(path), evidence=evidence, note=note, version=order["version"], at=now_iso())
    if verdict != "approve" and ap.get("pack"):
        ap["pack"] = None
        event(order, "approval_voided", what="pack", why=f"образец: {verdict}")
    order["status"] = "pack_ready" if verdict == "approve" else "review"
    event(order, "review_sample", v=verdict, sha256=sha)
    return ap["sample_review"]


# ---------------------------------------------------------------- menu (what the factory can do now)

def studio_menu(state):
    lines = ["Что можно сделать (заказ — studio new --media …):",
             "  static   — статика: по умолчанию ChatGPT по подписке (0 кр.), Higgsfield — по просьбе (≈1,5 кр. за картинку); образец → пак",
             "  animated — анимированная статика как у Tixu: картинка (ChatGPT по подписке, 0 кр., или Higgsfield) → плавный зум, с музыкой или без; рендер локальный, 0 кр.",
             "  video    — видео по проверенным рецептам (AI-ведущий «сэндвич», безликий монтаж): образец по леджеру видео; пак — следующим заказом"]
    import format_catalog
    lines.append("Форматы из уроков (просьба своими словами — catalog route \"…\"):")
    lines += [f"  {f['title_ru']} — {f['say_ru']}" for f in format_catalog.load()['formats']]
    snap = learn.load_latest(state)
    if snap:
        a = learn.analyze(snap, state_dir=state)
        presets = load_presets()
        own = learn.own_bases(a, presets)[:3]
        lines.append(f"Что работает (данные {a['date']}, всё время" + (", ⚠ старше 3 дней" if a["stale"] else "") + "):")
        for r in own:
            lines.append(f"  {r['id']} · оценка CP {r['cp_score']} · {r['purchases']} покупок, CPA {learn.fmt_cpa(r['cpa'])}"
                         + (f" → концепт {', '.join(r['factory_concepts'])}" if r["factory_concepts"] else " → концепта в заводе нет"))
        fear, interest = learn.slice_row(a, "emotion", "fear"), learn.slice_row(a, "emotion", "interested")
        if fear and interest:
            lines.append(f"  наблюдение: реклама на страхе — CPA {learn.fmt_cpa(fear['cpa'])} ({fear['label']}), на интересе — "
                         f"{learn.fmt_cpa(interest['cpa'])} ({interest['label']}); причина не установлена")
        w = learn.dossier_status()
        if w:
            lines.append("  ⚠ " + w)
    else:
        lines.append("Данных рекламы нет — learn sync (чтение PostHog и админки).")
    return "\n".join(lines)


# ---------------------------------------------------------------- CLI

def _print(obj, as_json, text):
    print(json.dumps(obj, ensure_ascii=False, indent=1, default=str) if as_json else text)


def render_round(r) -> str:
    if r["done"]:
        return "\n".join([f"{r['order']}: все пункты согласованы → {r.get('next') or 'studio card --order ' + r['order']}"] + [f"· {n}" for n in r["notes"]])
    L = [f"{r['order']} · {MEDIA_RU[r['media']]} · {r['group']}"]
    for q in r["questions"]:
        L.append(f"{q['title']} — {q['question']}")
        for o in q["options"]:
            L.append(f"  {'⭐ ' if o['recommended'] else '  '}{o['value']}: {o['label']}" + (f" — {o['why']}" if o.get("why") else ""))
        if q.get("more"):
            L.append(f"    ещё {q['more']}: studio options --order {r['order']} --key {q['key']}")
    L += [f"· {n}" for n in r["notes"]]
    if r["questions"]:
        L.append(f"Ответ: studio set --order {r['order']} " + " ".join(f"--set {q['key']}=…" for q in r["questions"]))
    return "\n".join(L)


MUTATING = ("set", "approve", "go", "attach", "review", "next", "card")


def cmd_studio(a):
    root = orders_root(a)
    try:
        if a.action=='quiz':
            from lesson_quiz import static_step
            if not a.file:raise Refusal('quiz requires --file for its local answers')
            if len(a.set or [])>1:raise Refusal('lesson quiz asks one question at a time')
            key,sep,value=(a.set[0].partition('=') if a.set else (None,None,None))
            result=static_step(a.file,key,value)
            _print(result,a.json,result['item']['prompt'] if result['done'] else result['questions'][0]['question'])
            return 0
        if a.action == "menu":
            text = studio_menu(Path(a.state))
            _print(dict(text=text, lines=text.splitlines()), a.json, text)
            return 0
        if a.action == "list":
            rows = []
            for p in sorted(root.glob("STU-*/order.json")):
                o = read_json(p)
                rows.append(dict(id=o["id"], media=o["media"], status=o.get("status"), version=o.get("version"), created=o.get("created"),
                                 updated=o.get("updated"), basis=((o.get("answers") or {}).get("basis") or {}).get("value")))
            _print(rows, a.json, "\n".join(f"{r['id']} · {MEDIA_RU[r['media']]} · {r['basis'] or 'основа не выбрана'} · "
                                            f"{STATUS_RU.get(r['status'], r['status'])} · v{r['version']} · обновлён {str(r['updated'])[:16]}" for r in rows)
                   or "заказов нет")
            return 0
        if a.action == "new":
            if a.like and not a.media:
                a.media = load_order(root, a.like)["media"]  # «переделать / ещё такой же» keeps the media (Codex final Д9)
            if a.media not in MEDIA:
                raise Refusal(f"--media: {', '.join(MEDIA)}")
            mode = getattr(a,'mode',None)
            if mode=='explore' and a.media!='static':
                raise Refusal('explore разрешён только для --media static')
            root.mkdir(parents=True, exist_ok=True)
            with state_lock(root):
                oid = new_id(root)
                snap = learn.load_latest(Path(a.state))
                pin = dict(date=snap["date"], sha256=learn.pin_snapshot(Path(a.state), snap)) if snap else None
                order = dict(id=oid, media=a.media, version=1, created=now_iso(), status="intake", answers={}, approvals={}, runs={},
                             learn=pin, history=[], prompt_rev=2)
                if a.like:
                    prev = load_order(root, a.like)
                    order['prompt_rev'] = prev.get('prompt_rev',1)
                    mode = mode or prev.get('mode')
                    order["answers"] = {k: dict(v, by="proposal") for k, v in prev["answers"].items() if k != "disclosure"}
                    event(order, "new_like", source=a.like)
                if mode=='explore':
                    order.update(mode='explore',prompt_rev=3)
                    order['answers'].setdefault('brand',dict(value='off',by='proposal',at=now_iso()))
                elif a.media in ('static','animated') and mode!='test':
                    order.update(execution_version=41,mode='showcase')
                    if a.like:order['answers']={}
                save_order(root, order)
            ctx = Ctx(order, a.out, a.state, root)
            ctx.vif_out, ctx.vif_state = Path(a.vif_out), Path(a.vif_state)
            refused = []
            for k, v in ([("basis", a.basis)] if a.basis else []) + [tuple(x.strip() for x in kv.partition("=")[::2]) for kv in a.set or []]:
                try:
                    set_answer(ctx, k, v)
                except PinLost:
                    raise
                except Refusal as exc:  # keep what Max said, with the reason; the next round repeats it (Codex final Д1)
                    ctx.order.setdefault("blocked_requests", {})[k] = dict(value=v, options=[], reason=str(exc))
                    refused.append(str(exc))
            try:
                if a.quick and not refused:
                    quick_fill(ctx)
            except Refusal as exc:
                refused.append(str(exc))
            if refused:
                ctx.order.setdefault("refusals", []).append(dict(reason="; ".join(refused), at=now_iso()))
                save_order(root, ctx.order)
                raise Refusal("; ".join(refused) + f" · заказ {oid} сохранён со сказанным: studio next --order {oid}")
            if a.quick or order.get('mode')=='explore':
                card = build_card(ctx)
                ctx.order["status"] = "card"
                save_order(root, ctx.order)
                _print(card, a.json, render_card(card))
                return 0
            r = next_round(ctx)
            save_order(root, ctx.order)
            _print(r, a.json, render_round(r))
            return 0
        order_path(root, a.order)
        from studio_lock import order_update_lock
        with order_update_lock(root / a.order):
            order = load_order(root, a.order)
            ctx = Ctx(order, a.out, a.state, root)
            ctx.vif_out, ctx.vif_state = Path(a.vif_out), Path(a.vif_state)
            ctx.check_pin()
            if a.action == "next":
                r = next_round(ctx)
                save_order(root, order)
                _print(r, a.json, render_round(r))
                return 0
            if a.action == "options":
                if not a.key:
                    raise Refusal("options --key <пункт>")
                opts, notes = options_for(ctx, a.key)
                if a.key in ("persona", "scene", "emotion", "hook") and order["media"] != "video":
                    el, _ = _element(ctx, a.key, a.key)
                    opts += [option(x["id"], x["label_ru"], "") for x in el["alternatives"] if not any(o["value"] == x["id"] for o in opts)]
                _print(dict(key=a.key, options=opts, notes=notes), a.json,
                       "\n".join(f"{'⭐ ' if o['recommended'] else '  '}{o['value']}: {o['label']}" + (f" — {o['why']}" if o.get('why') else "") for o in opts))
                return 0
            if a.action == "set":
                cleared = []
                if not (a.pairs or a.set):
                    raise Refusal("set: --set key=value (можно несколько)")
                for kv in (a.pairs or []) + (a.set or []):
                    k, eq, v = kv.partition("=")
                    if not eq or not k.strip():
                        raise Refusal(f"{kv!r}: нужно key=value (key= — убрать пункт или просьбу)")
                    cleared += set_answer(ctx, k.strip(), v.strip())
                r = next_round(ctx)
                if cleared:
                    r["notes"].insert(0, "сброшены зависимые пункты: " + ", ".join(KEY_RU.get(k, k) for k in dict.fromkeys(cleared)))
                save_order(root, order)
                _print(r, a.json, render_round(r))
                return 0
            if a.action == "card":
                card = build_card(ctx)
                if order.get("status") == "intake":
                    order["status"] = "card"
                save_order(root, order)
                if getattr(a, "telegram", False):
                    # Max 08.10: a plain-Russian message for Telegram that Hermes forwards verbatim (card_human.py)
                    from card_human import telegram
                    human = (telegram(card, ctx.presets, ctx.answer("angle")) if card.get("mode") == "explore"
                             else render_card(card))
                    _print(dict(card, text=human), a.json, human)
                    return 0 if card["ok"] else EXIT_ARGS
                _print(card, a.json, render_card(card))
                return 0 if card["ok"] else EXIT_ARGS
            if a.action == "approve":
                res = approve(ctx, "card" if a.card else "pack" if a.pack else None, a.evidence, a.credits, getattr(a,'images',None),
                              expect_version=a.expect_version, expect_card_sha256=a.expect_card_sha256)
                save_order(root, order)
                _print(res, a.json, f"{order['id']}: согласие записано ({'карточка' if a.card else 'пак'}, версия {order['version']})")
                return 0
            if a.action == "go":
                stage = "sample" if a.sample else "render" if a.render else "pack" if a.pack else None
                res = go(ctx, stage)
                save_order(root, order)
                _print(res, a.json, res.get("next") or "")
                return 0
            if a.action == "attach":
                res = attach(ctx, a.file, a.variant)
                save_order(root, order)
                t = res.get("text") or {}
                _print(res, a.json, f"{order['id']}: {Path(res['path']).name} · текст {t.get('status')} → "
                       + (res.get("next") or f"studio review --order {order['id']} --v approve|rework|reject --evidence \"…\""))
                return 0
            if a.action == 'preview':
                res = preview(ctx, a.stage)
                _print(res, a.json, '\n'.join(r['file'] for r in res['files']))
                return 0
            if a.action == "review":
                res = review(ctx, a.v, a.evidence, a.stage, a.note or "",
                             expect_version=a.expect_version, expect_file=a.expect_file, expect_sha=a.expect_sha)
                save_order(root, order)
                _print(res, a.json, f"{order['id']}: оценка {a.v} записана"
                       + (" → studio card (пак) → studio approve --pack" if a.v == "approve" and a.stage != "image" and order["media"] != "video" else ""))
                return 0
            raise Refusal(f"неизвестное действие {a.action}")
    except Refusal as exc:
        print(f"studio: {exc}", file=sys.stderr)
        return EXIT_ARGS
    except (SystemExit,) as exc:
        if isinstance(exc.code, str):
            print(f"studio: {exc.code}", file=sys.stderr)
            return EXIT_ARGS
        raise
    except (GuardrailError, ValueError, OSError, TimeoutError) as exc:
        print(f"studio: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_RESULTS


def register(sp):
    s = sp.add_parser("studio", help="the one chat route: grouped questions with computed options → checked order card → sample → pack")
    s.add_argument("--out", default=str(HERE / "out"), help="factory batches root (static samples/packs are planned here)")
    s.add_argument("--state", default=str(HERE / "state"), help="registry and learn snapshots")
    s.add_argument("--orders", default=str(HERE / "out-studio"), help="studio orders root")
    s.add_argument("--vif-out", default=str(HERE / "out-vif"), help="video plans root (vif.py)")
    s.add_argument("--vif-state", default=str(HERE / "state-vif"), help="video state root (vif.py)")
    s.add_argument("action", choices=["menu", "new", "next", "options", "set", "card", "approve", "go", "attach", "preview", "review", "list", "quiz"],
                   help="menu/list read; new/set/approve/review write the order; go plans the executor batch (never spends)")
    s.add_argument("pairs", nargs="*", help="set: key=value pairs")
    s.add_argument("--order", help="order id STU-YYYYMMDD-NNN")
    s.add_argument("--media", choices=list(MEDIA), help="new: static | animated | video")
    s.add_argument('--mode', choices=['explore','showcase','test'], help='new static/animated defaults to showcase; test preserves the legacy one-axis flow')
    s.add_argument('--images', type=int, help='approve --pack in explore: exact remaining PNG count')
    s.add_argument("--basis", help="new: own:PP_036 | concept:C01")
    s.add_argument("--set", action="append", help="new/set: key=value answer said by Max (repeat; authored pack_values=comma-separated exact persona or bank-hook IDs including sample; kept until checked)")
    s.add_argument("--quick", action="store_true", help="new: fill every question with the recommendation (a proposal, not an approval) and show the card")
    s.add_argument("--like", help="new: start from another order's answers (as proposals)")
    s.add_argument("--key", help="options: which question")
    s.add_argument("--card", action="store_true", help="approve: the current card version")
    s.add_argument("--pack", action="store_true", help="approve/go: the pack")
    s.add_argument("--sample", action="store_true", help="go: plan the sample with its executor (no spending; once per order)")
    s.add_argument("--render", action="store_true", help="go: local Tixu zoom render of the approved image(s) (0 credits)")
    s.add_argument("--credits", type=float, help="approve --pack: the credits Max agreed for the pack (finite, >= the pack price)")
    s.add_argument("--evidence", help="approve/review: Max's own words")
    s.add_argument('--expect-version', type=int, help='approve/review: viewed order version; checked under the order lock')
    s.add_argument('--expect-card-sha256', help='approve --card/--pack: viewed card_sha256; checked atomically with consent')
    s.add_argument('--expect-file', action='append', help='review: viewed file path; repeat in preview order for explore')
    s.add_argument('--expect-sha', help='review: viewed preview.sha256; checked atomically with the verdict')
    s.add_argument("--file", help="attach: the ChatGPT image, or the final mp4 of a video sample")
    s.add_argument("--variant", help="attach: the pack item the image is for")
    s.add_argument("--stage", choices=["image", "video"], help="preview/review: image before zoom, or (default) sample file itself")
    s.add_argument("--v", choices=["approve", "rework", "reject"], help="review: Max's verdict")
    s.add_argument("--note", help="review: optional note")
    s.add_argument("--json", action="store_true", help="print structured JSON (for Hermes)")
    s.add_argument("--telegram", action="store_true", help="card: plain-Russian message for Max in Telegram (forward verbatim)")
    s.set_defaults(fn=cmd_studio)
