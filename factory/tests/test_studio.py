# -*- coding: utf-8 -*-
"""BRIEF-35 studio: the one chat route. Options come from data + executors, the card is checked against the executor plan,
approvals bind the card version, the sample file (re-read from disk at every step) and the pack price. No money, no network.
The attack cases are Codex REVIEW-35-impl findings 1–3, 5, 6, 9, 12, 13."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import factory.factory as F  # noqa: E402
import learn as L  # noqa: E402
import studio as S  # noqa: E402
from core import read_json, write_json  # noqa: E402

# A restricted Windows account may deny even stat() of the advertised binary.
# Keep collection possible and ATTEMPT Windows media tests: an inaccessible
# ffmpeg remains a real test error, never a hidden environmental skip (BRIEF-41).
FFMPEG = os.environ.get("FACTORY_SKIP_LIVE") != "1" and (shutil.which("ffmpeg") or os.name == 'nt')
PASS = dict(status="pass", ocr="pass", issues=[], expected=[], cropped_at_max_zoom=[], max_zoom="+5%")
FAIL = dict(status="fail", ocr="fail", issues=[{"type": "missing_word"}], expected=[], cropped_at_max_zoom=[], max_zoom="+5%")


def png(path, w, h, shade=200):
    raw = b"".join(b"\x00" + bytes((shade, 210, 220)) * w for _ in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def fake_snapshot():
    def ad(name, spend, purchases, status="ACTIVE"):
        return dict(name=name, id=name, status=status, spend=spend, purchases=purchases, clicks=spend, leads=spend // 10, impressions=spend * 20,
                    first_day="2026-09-01", last_day="2026-10-04")
    ads = [ad("PP_036_v3.mp4", 6000, 60), ad("PP_036_v1.mp4", 900, 4), ad("PP_056_v2.png", 1400, 16), ad("PP_2-70_data_banner", 2000, 6, "PAUSED")]
    registry = [dict(name="PP_036_v3", media_type="video", quiz="spam", tags=dict(hook_text="HOW TO GET RID OF SPAM CALLS", emotion="interested", style="ai_spokesperson", hook_type="curiosity_gap")),
                dict(name="PP_036_v1", media_type="video", quiz="spam", tags=dict(hook_text="HOW TO GET RID OF SCAMERS", emotion="interested", style="ai_spokesperson", hook_type="curiosity_gap")),
                dict(name="PP_056_v2", media_type="static", quiz="spam", tags=dict(hook_text='"F*CK SPAM CALLS"', emotion="inspired", style="fake_alert_ui", hook_type="other")),
                dict(name="PP_2-70_data_banner", media_type="static", quiz="data", tags=dict(hook_text="Your data is sold", emotion="fear", style="text_plate", hook_type="shock_fact"))]
    return dict(schema=2, date="2026-10-05", observed_at="2026-10-05T10:00:00+03:00", sources=dict(posthog=dict(ok=True), admin=dict(ok=True)),
                ads=ads, weekly=[], registry=registry, stripe=[], competitors=dict(winners=[]))


class StudioBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = Path(self.tmp.name)
        self.out, self.state, self.orders = t / "out", t / "state", t / "orders"
        self.vif_out, self.vif_state = t / "vif-out", t / "vif-state"
        L.save_snapshot(self.state, fake_snapshot())
        env = dict(VIF_HF_CLI="__disabled__", PYTHONIOENCODING="utf-8", FACTORY_NOW="2026-10-05T12:00:00+03:00")
        dossier = Path(os.environ.get("FACTORY_PROJECT_ROOT") or ROOT) / "outputs" / "research-dossier-2026-10-02" / "DOSSIER.md"
        if dossier.exists():
            env["FACTORY_DOSSIER"] = str(dossier)
        self.env = patch.dict(os.environ, env)
        self.env.start()
        self.addCleanup(self.env.stop)

    def cli(self, *args, ok=True):
        # These are frozen BRIEF-35/36 order contracts. BRIEF-41 default showcase
        # has its own end-to-end tests, while historical tests explicitly use test.
        if args and args[0]=='new' and '--mode' not in args:args=(*args,'--mode','test')
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = F.main(["studio", *args, "--out", str(self.out), "--state", str(self.state), "--orders", str(self.orders),
                               "--vif-out", str(self.vif_out), "--vif-state", str(self.vif_state)])
            except SystemExit as exc:
                code = exc.code
        if ok is True:
            self.assertEqual(code, 0, out.getvalue() + err.getvalue())
        elif ok is False:
            self.assertNotEqual(code, 0, out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def js(self, *args):
        return json.loads(self.cli(*args, "--json")[1])

    def order(self, oid):
        return read_json(self.orders / oid / "order.json")

    def static_order(self, axis="emotion", size="4", source="higgsfield"):
        r = self.js("new", "--media", "static")
        oid = r["order"]
        q = r["questions"][0]
        self.assertEqual(q["key"], "basis")
        self.assertEqual(q["recommended"], "own:PP_036")
        self.assertLessEqual(len(q["options"]), 4)
        r = self.js("set", "--order", oid, "--set", "basis=own:PP_036")
        self.assertEqual([q["key"] for q in r["questions"]], ["image_source"], "concept auto-picked; where the picture is drawn")
        self.assertEqual(r["questions"][0]["recommended"], "chatgpt", "Max 05.10: ChatGPT subscription is the default for statics")
        r = self.js("set", "--order", oid, "--set", f"image_source={source}")
        self.assertEqual([q["key"] for q in r["questions"]], ["format", "ratio"], "format and ratio together")
        r = self.js("set", "--order", oid, "--set", "format=character_text", "--set", "ratio=1:1")
        self.assertEqual([q["key"] for q in r["questions"]], ["hook", "persona", "scene", "emotion", "brand"])
        hook = r["questions"][0]
        self.assertEqual(hook["recommended"], "H002")
        self.assertIn("60 покупок", hook["options"][0]["why"])
        r = self.js("set", "--order", oid, "--set", "hook=H002", "--set", "persona=woman_55", "--set", "scene=S11", "--set", "emotion=tired_knowing",
                    "--set", "brand=on")
        self.assertEqual(r["group"], "Пак")
        r = self.js("set", "--order", oid, "--set", f"pack_axis={axis}", "--set", f"pack_size={size}")
        self.assertTrue(r["done"])
        return oid

    def generate_sample(self, oid):
        """Simulate `gen` + `ingest` of the planned sample: a PNG on disk and a completed registry record."""
        run = self.order(oid)["runs"]["sample"]
        b = read_json(self.out / run["batch"] / "batch.json")
        item = next(i for i in b["items"] if i["id"] == run["item"])
        rel = f"img/{item['id']}.png"
        png(self.out / b["batch_id"] / rel, 64, 64)
        reg = read_json(self.state / "registry.json", {"items": {}, "next_concept": 99})
        reg["items"][item["id"]] = dict(item, status="completed", batch_id=b["batch_id"], local_path=rel)
        write_json(self.state / "registry.json", reg)
        return self.out / b["batch_id"] / rel

    def approved_pack(self):
        oid = self.static_order()
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        self.js("go", "--order", oid, "--sample")
        path = self.generate_sample(oid)
        self.js("review", "--order", oid, "--v", "approve", "--evidence", "Max: образец ок")
        self.js("approve", "--order", oid, "--pack", "--credits", "5", "--evidence", "Max: пак на 5")
        return oid, path


class StaticRoute(StudioBase):
    def test_full_static_route_binds_every_consent(self):
        oid = self.static_order()
        card = self.js("card", "--order", oid)
        self.assertTrue(card["ok"], card["checks"])
        self.assertEqual(card["sample"]["credits"], 1.5)
        self.assertEqual(card["pack"]["credits"], 4.5)
        self.assertEqual(len(card["pack"]["variations"]), 3)
        self.assertTrue(any(k == "hook" for k, _ in card["sample"]["text"]))
        _, text, _ = self.cli("card", "--order", oid)
        self.assertIn("Весь текст на креативе", text)
        self.cli("approve", "--order", oid, "--card", ok=False)
        self.cli("go", "--order", oid, "--sample", ok=False)
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: утверждаю карточку")
        v = self.order(oid)["version"]
        self.js("set", "--order", oid, "--set", "emotion=annoyed")
        o = self.order(oid)
        self.assertEqual(o["version"], v + 1)
        self.assertIsNone(o["approvals"]["card"])
        self.assertNotIn("pack_axis", o["answers"], "dependent answers are cleared")
        r = self.js("set", "--order", oid, "--set", "emotion=tired_knowing")
        self.assertIn("pack_axis", self.order(oid)["answers"], "going back restores the stashed dependent answers")
        self.assertTrue(r["done"])
        card = self.js("card", "--order", oid)
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        res = self.js("go", "--order", oid, "--sample")
        batches = list(self.out.glob("*/batch.json"))
        self.assertEqual(len(batches), 1)
        b = read_json(batches[0])
        self.assertEqual(len(b["items"]), 1)
        self.assertEqual(b["items"][0]["prompt"], card["sample"]["prompt"])
        self.assertIn("--confirm-credits 2", res["next"])
        self.assertEqual(self.js("go", "--order", oid, "--sample")["step"], "already", "a second go --sample plans nothing")
        self.assertEqual(len(list(self.out.glob("*/batch.json"))), 1)
        self.cli("set", "--order", oid, "--set", "emotion=annoyed", ok=False)
        self.cli("review", "--order", oid, "--v", "approve", "--evidence", "Max: норм", ok=False)
        self.generate_sample(oid)
        self.js("review", "--order", oid, "--v", "approve", "--evidence", "Max: образец ок")
        self.cli("approve", "--order", oid, "--pack", "--credits", "4", "--evidence", "Max: пак", ok=False)
        self.js("approve", "--order", oid, "--pack", "--credits", "5", "--evidence", "Max: пак на 5")
        res = self.js("go", "--order", oid, "--pack")
        pack = read_json(self.out / res["run"]["batch"] / "batch.json")
        self.assertEqual(pack["pack"]["base_ref"], b["items"][0]["id"], "the pack keeps the approved sample")
        self.assertEqual(len(pack["items"]), 3)
        self.assertTrue(all(set(i["changed"]) == {"emotion"} for i in pack["items"]))

    def test_pack_refused_when_sample_swapped_deleted_or_rejected(self):
        """Codex impl #1: the reviewed file is re-read at go --pack; a later reject voids the pack approval."""
        for attack in ("swap", "delete", "reject"):
            with self.subTest(attack=attack):
                oid, path = self.approved_pack()
                if attack == "swap":
                    png(path, 65, 64)
                elif attack == "delete":
                    path.unlink()
                else:
                    self.js("review", "--order", oid, "--v", "reject", "--evidence", "Max: нет")
                    self.assertIsNone(self.order(oid)["approvals"]["pack"])
                before = len(list(self.out.glob("*/batch.json")))
                self.cli("go", "--order", oid, "--pack", ok=False)
                self.assertEqual(len(list(self.out.glob("*/batch.json"))), before, "no pack batch is written")
                shutil.rmtree(self.out)
                shutil.rmtree(self.orders)
                (self.state / "registry.json").unlink()

    def test_credits_must_be_finite(self):
        oid = self.static_order()
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        self.js("go", "--order", oid, "--sample")
        self.generate_sample(oid)
        self.js("review", "--order", oid, "--v", "approve", "--evidence", "Max: ок")
        for bad in ("nan", "inf", "-1"):
            self.cli("approve", "--order", oid, "--pack", "--credits", bad, "--evidence", "x", ok=False)
        self.assertIsNone(self.order(oid)["approvals"].get("pack"))

    def test_planned_but_not_generated_sample_is_not_free(self):
        """Codex impl #13: a sample already planned elsewhere but never generated keeps its price."""
        oid = self.static_order()
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        self.js("go", "--order", oid, "--sample")
        card = self.js("new", "--media", "static", "--basis", "own:PP_036", "--quick", "--set", "ratio=1:1", "--set", "format=character_text")
        if card["sample"].get("existing"):
            self.assertFalse(card["sample"]["existing"]["ready"])
            self.assertGreater(card["sample"]["credits"], 0)

    def test_invalid_values_and_hidden_concept_override_are_refused(self):
        oid = self.static_order()
        _, _, err = self.cli("set", "--order", oid, "--set", "persona=mom_38", ok=False)
        self.assertIn("варианты", err)
        _, _, err = self.cli("set", "--order", oid, "--set", "colour=red", ok=False)
        self.assertIn("нет такого пункта", err)
        _, _, err = self.cli("set", "--order", oid, "--set", "concept=C02", ok=False)
        self.cli("new", "--media", "static", "--basis", "competitor:abc", ok=False)

    def test_constraints_said_before_the_basis_are_kept(self):
        """Codex impl #12: «только квадрат и без бренда» before choosing the basis."""
        r = self.js("new", "--media", "static", "--set", "ratio=1:1", "--set", "brand=off")
        oid = r["order"]
        self.js("set", "--order", oid, "--set", "basis=own:PP_036")
        self.js("set", "--order", oid, "--set", "image_source=chatgpt")
        self.assertEqual(self.order(oid)["answers"]["ratio"]["value"], "1:1")
        r = self.js("set", "--order", oid, "--set", "format=character_text")
        self.assertEqual(self.order(oid)["answers"]["brand"]["value"], "off")
        self.assertNotIn("brand", [q["key"] for q in r["questions"]])

    def test_quick_is_a_proposal_not_an_approval(self):
        card = self.js("new", "--media", "static", "--quick")
        self.assertTrue(card["ok"], card["checks"])
        self.assertTrue(any("не подтверждены Max" in g for g in card["gates"]))
        o = self.order(card["order"])
        self.assertTrue(all(v["by"] == "proposal" for v in o["answers"].values()))
        self.assertIsNone(o["approvals"].get("card"))

    def test_brand_off_reaches_the_executor_plan(self):
        r = self.js("new", "--media", "static", "--quick", "--set", "brand=off")
        self.assertTrue(r["ok"], r["checks"])
        self.assertEqual(r["sample"]["snapshot"]["brand"], "off")

    def test_lost_pinned_snapshot_is_a_refusal(self):
        oid = self.js("new", "--media", "static")["order"]
        o = self.order(oid)
        for p in (self.state / "learn").rglob("*.json"):
            p.unlink()
        L.save_snapshot(self.state, dict(fake_snapshot(), date="2026-10-06"))
        _, _, err = self.cli("next", "--order", oid, ok=False)
        self.assertIn("недоступен", err)
        self.assertEqual(o["learn"]["date"], "2026-10-05")

    def test_subscription_sample_and_pack(self):
        """Max 05.10: ChatGPT subscription by default — 0 credits, the images button, still one consent per step."""
        oid = self.static_order(source="chatgpt")
        card = self.js("card", "--order", oid)
        self.assertEqual(card["sample"]["credits"], 0)
        self.assertEqual(card["pack"]["images"], 3)
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        res = self.js("go", "--order", oid, "--sample")
        self.assertIn("--confirm-images 1", res["next"])
        self.generate_sample(oid)
        self.js("review", "--order", oid, "--v", "approve", "--evidence", "Max: ок")
        self.js("approve", "--order", oid, "--pack", "--credits", "0", "--evidence", "Max: пак по подписке")
        res = self.js("go", "--order", oid, "--pack")
        self.assertIn("--confirm-images 3", res["next"])
        card = self.js("card", "--order", oid)  # Codex fix Ф6: the card of a launched pack still works
        self.assertTrue(card["pack"]["launched"])
        self.assertNotIn("approve --order", card["next"] or "")
        self.assertIn("--confirm-images 3", card["next"], "Codex final Д9: the button is recoverable from the card")
        self.assertIn("--confirm-images 3", self.js("next", "--order", oid)["next"], "Codex final2 Д9: and from `next`")

    def test_quick_never_replaces_what_max_said(self):
        """Codex fix Ф3: an explicit request that cannot be honoured stops the quick card with the reason."""
        _, _, err = self.cli("new", "--media", "static", "--set", "ratio=16:9", "--quick", ok=False)
        self.assertIn("16:9", err)

    def test_lost_pin_with_concept_basis_is_refused(self):
        """Codex fix Ф2: the pin is checked for every basis, not only when the data is read."""
        card = self.js("new", "--media", "static", "--basis", "concept:C01", "--quick")
        for p in (self.state / "learn").rglob("*.json"):
            p.unlink()
        L.save_snapshot(self.state, dict(fake_snapshot(), date="2026-10-06"))
        self.cli("card", "--order", card["order"], ok=False)

    def test_ready_needs_the_file(self):
        """Codex fix Ф4: a completed record whose PNG is gone is not «ready and free»."""
        oid, path = self.approved_pack()
        path.unlink()
        card = self.js("new", "--media", "static", "--basis", "own:PP_036", "--set", "image_source=higgsfield", "--set", "format=character_text",
                       "--set", "ratio=1:1", "--set", "hook=H002", "--set", "persona=woman_55", "--set", "scene=S11", "--set", "emotion=tired_knowing",
                       "--set", "brand=on", "--set", "pack_axis=emotion", "--set", "pack_size=4")
        card = self.js("card", "--order", card["order"])
        if card["sample"].get("existing"):
            self.assertFalse(card["sample"]["existing"]["ready"])
            self.assertGreater(card["sample"]["credits"], 0)

    def test_refused_quick_keeps_what_max_said(self):
        """Codex final Д1: the refused order is saved with the request and its reason, and the next round repeats it."""
        _, _, err = self.cli("new", "--media", "static", "--set", "ratio=16:9", "--quick", ok=False)
        oid = err.split("заказ ")[-1].split()[0]
        o = self.order(oid)
        self.assertTrue(o.get("blocked_requests") or o.get("requested"), o)
        r = self.js("set", "--order", oid, "--set", "basis=own:PP_036")
        r = self.js("next", "--order", oid) if not r.get("notes") else r
        self.assertTrue(any("16:9" in n for n in r["notes"]) or "ratio" in (self.order(oid).get("requested") or {}), r)

    def test_inherited_footnote_permission_is_not_max_word(self):
        """Codex final Д2: a --like copy never carries «Max allowed the footnote» into a new order."""
        r = self.js("new", "--media", "static", "--basis", "concept:C02", "--quick", "--set", "disclosure=allow")
        child = self.js("new", "--media", "static", "--like", r["order"], "--quick")
        self.assertFalse(any("разрешены Max" in g for g in child["gates"]))
        if child.get("labels"):
            self.assertFalse(child["ok"], "a template footnote holds the child card until Max says so for it")

    def test_info_grid_sample_is_executable(self):
        """Codex final Д3/Д4: C17 plans a sample (fixed palette, no pack axis) and the card prints every tile."""
        card = self.js("new", "--media", "static", "--basis", "concept:C17", "--set", "image_source=chatgpt", "--quick")
        self.assertTrue(card["ok"], card["checks"])
        self.assertNotIn("pack", card)
        kinds = [k for k, _ in card["sample"]["text"]]
        self.assertGreater(kinds.count("tile"), 5, "tile titles and lines are part of the creative's text")

    def test_info_grid_never_drops_what_max_said(self):
        """Codex final2 Д1/Д3: a request the concept fixes is blocked with its reason; `--set key=` withdraws it."""
        _, _, err = self.cli("new", "--media", "static", "--basis", "concept:C17", "--set", "brand=on", "--quick", ok=False)
        oid = err.split("заказ ")[-1].split()[0]
        self.assertIn("brand", self.order(oid)["blocked_requests"])
        self.js("set", "--order", oid, "--set", "brand=")
        self.assertNotIn("brand", self.order(oid).get("blocked_requests") or {})
        r = self.js("new", "--media", "static", "--set", "pack_size=4", "--basis", "concept:C17", "--quick")
        self.assertFalse(r["ok"], "a pack size said before the concept cannot silently become a single sample")
        self.js("set", "--order", r["order"], "--set", "pack_size=1")
        self.assertTrue(self.js("card", "--order", r["order"])["ok"])
        _, _, err = self.cli("new", "--media", "static", "--set", "pack_size=99", "--set", "ratio=1:1", ok=False)
        o = self.order(err.split("заказ ")[-1].split()[0])
        self.assertIn("pack_size", o["blocked_requests"])
        self.assertEqual((o.get("requested") or {}).get("ratio"), "1:1", "the other request of the same command is kept")

    def test_attach_refuses_a_foreign_registry_record(self):
        """Codex final Д5: the registry record must be the planned item of this order (batch, prompt, model)."""
        card = self.js("new", "--media", "animated", "--quick", "--set", "image_source=higgsfield")
        oid = card["order"]
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        run = self.js("go", "--order", oid, "--sample")["run"]
        rel = f"img/{run['item']}.png"
        png(self.out / "FOREIGN" / rel, 1080, 1920)
        b = read_json(self.out / run["batch"] / "batch.json")
        item = dict(b["items"][0], status="completed", batch_id="FOREIGN", local_path=rel, copy={"hook": "FOREIGN TEXT"})
        write_json(self.state / "registry.json", {"items": {run["item"]: item}})
        _, _, err = self.cli("attach", "--order", oid, ok=False)
        self.assertIn("не совпадает с планом", err)
        png(self.out / "elsewhere.png", 1080, 1920)  # Codex final2 Д5: the right record pointing outside its batch
        write_json(self.state / "registry.json", {"items": {run["item"]: dict(b["items"][0], status="completed", batch_id=run["batch"],
                                                                                local_path="../elsewhere.png")}})
        _, _, err = self.cli("attach", "--order", oid, ok=False)
        self.assertIn("вне своего батча", err)
        rec = dict(b["items"][0], status="completed", local_path=f"img/{run['item']}.png")
        rec.pop("batch_id", None)  # Codex final3: a record without batch_id is refused, not a crash
        write_json(self.state / "registry.json", {"items": {run["item"]: rec}})
        code, _, err = self.cli("attach", "--order", oid, ok=False)
        self.assertEqual(code, 3, err)

    def test_menu_and_list(self):
        _, out, _ = self.cli("menu")
        self.assertIn("PP_036", out)
        self.assertIn("lines", self.js("menu"), "Codex final Д9: menu --json is JSON")
        self.assertNotIn("лучше интерес", out)
        self.js("new", "--media", "static")
        rows = self.js("list")
        self.assertEqual(len(rows), 1)


class AnimatedRoute(StudioBase):
    def generate_image(self, oid, w=941, h=1672, shade=200):
        run = self.order(oid)["runs"]["sample"]
        b = read_json(self.out / run["batch"] / "batch.json")
        item = b["items"][0]
        rel = f"img/{item['id']}.png"
        png(self.out / b["batch_id"] / rel, w, h, shade=shade)
        write_json(self.state / "registry.json", {"items": {item["id"]: dict(item, status="completed", batch_id=b["batch_id"], local_path=rel)}})
        return self.out / b["batch_id"] / rel

    def test_chatgpt_zoom_route(self):
        card = self.js("new", "--media", "animated", "--quick")
        oid = card["order"]
        self.assertEqual(card["sample"]["credits"], 0)
        self.assertEqual(card["sample"]["route"], "ChatGPT по подписке")
        self.assertEqual(card["motion"]["music"], "none")
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да, без музыки")
        res = self.js("go", "--order", oid, "--sample")
        self.assertIn("--confirm-images 1", res["next"], "the subscription button, not credits")
        self.cli("attach", "--order", oid, ok=False)  # not generated yet
        wrong = Path(self.tmp.name) / "wrong.png"
        png(wrong, 100, 100)
        _, _, err = self.cli("attach", "--order", oid, "--file", str(wrong), ok=False)
        self.assertIn("пропорции", err)
        self.generate_image(oid)
        with patch.object(S, "text_check", return_value=FAIL):
            rec = self.js("attach", "--order", oid)
        self.assertIn("не годится", rec["next"], "E2E 05.10: a failed text check is not offered for review")
        _, _, err = self.cli("review", "--order", oid, "--stage", "image", "--v", "approve", "--evidence", "Max: картинка ок", ok=False)
        self.assertIn("одобрить нельзя", err)
        self.cli("go", "--order", oid, "--render", ok=False)
        self.js("review", "--order", oid, "--stage", "image", "--v", "rework", "--evidence", "Max: переделать")
        if not FFMPEG:
            self.skipTest("ffmpeg unavailable")
        good2 = Path(self.tmp.name) / "chatgpt2.png"
        png(good2, 941, 1672, shade=180)  # the manual fallback: the same prompt drawn in the ChatGPT app
        with patch.object(S, "text_check", return_value=PASS):
            self.js("attach", "--order", oid, "--file", str(good2))
        self.assertIsNone(self.order(oid)["approvals"].get("image_review"), "a new image voids the old image review")
        self.cli("go", "--order", oid, "--render", ok=False)
        self.js("review", "--order", oid, "--stage", "image", "--v", "approve", "--evidence", "Max: картинка ок")
        res = self.js("go", "--order", oid, "--render")
        r = res["renders"]["base"]
        self.assertEqual(r["status"], "complete")
        self.assertEqual(read_json(Path(r["out"]) / "locked-spec.json")["zoom"]["width"], 1084, "941×1672 keeps its proportions: 1084×1926")
        self.assertFalse(r["prototype"], "silent output is ad-eligible: no track rights needed")
        self.assertEqual(read_json(Path(r["out"]) / "manifest.json")["music_mode"], "none")
        self.js("review", "--order", oid, "--v", "approve", "--evidence", "Max: ролик ок")
        self.assertEqual(self.order(oid)["approvals"]["sample_review"]["file_sha256"], r["output_sha256"])
        card = self.js("card", "--order", oid)
        self.assertTrue(card["progress"]["review_valid"])
        self.assertIn("approve --order", card["next"])
        self.assertFalse(any("уже спланирован" in g for g in card["gates"]), "the order's own sample batch is not «another planned sample»")
        # Codex impl #2 / fix Ф1: the review binds the file, the image and the spec — tampering with any of them is caught
        man_path = Path(r["out"]) / "manifest.json"
        man = read_json(man_path)
        write_json(man_path, dict(man, spec_sha256="WRONG-SPEC"))
        self.cli("approve", "--order", oid, "--pack", "--credits", "0", "--evidence", "Max: пак", ok=False)
        write_json(man_path, man)
        img = self.order(oid)["runs"]["images"]["base"]["path"]
        png(Path(img), 941, 1672, shade=10)
        self.cli("approve", "--order", oid, "--pack", "--credits", "0", "--evidence", "Max: пак", ok=False)
        card = self.js("card", "--order", oid)  # the card shows the stale review as invalid instead of offering the pack
        self.assertFalse(card["progress"]["review_valid"])
        self.assertIn("изменился после оценки", card["next"])

    def test_higgsfield_image_feeds_the_zoom(self):
        """Codex impl #5: the Higgsfield route is connected — the generated sample becomes the zoom source."""
        card = self.js("new", "--media", "animated", "--quick", "--set", "image_source=higgsfield")
        oid = card["order"]
        self.assertGreater(card["sample"]["credits"], 0)
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        res = self.js("go", "--order", oid, "--sample")
        self.assertIn("studio attach", res["next"])
        self.assertIn("--confirm-credits", res["next"])
        self.cli("attach", "--order", oid, ok=False)  # not generated yet
        self.generate_image(oid, 1080, 1920)
        with patch.object(S, "text_check", return_value=PASS):
            rec = self.js("attach", "--order", oid)
        self.assertEqual(rec["text"]["status"], "pass")
        self.assertIn("images", rec["path"])


class VideoRoute(StudioBase):
    def test_video_card_sample_once_and_review_by_file(self):
        card = self.js("new", "--media", "video", "--quick")
        oid = card["order"]
        # BRIEF-36: no template footnotes by default; Max may explicitly restore them.
        self.assertTrue(card["ok"], card['checks'])
        self.assertFalse(any("приписку" in c for c in card["checks"]))
        self.js("set", "--order", oid, "--set", "disclosure=allow")
        card = self.js("card", "--order", oid)
        self.assertTrue(card["ok"], card["checks"])
        self.assertTrue(any("разрешены Max" in g for g in card["gates"]))
        self.assertEqual(card["sample"]["voice"], "sterling_fixed")
        self.assertGreater(card["sample"]["credits"], 0)
        self.assertIn(card["sample"]["duration_s"], (25, 30), "20 s cannot hold C01's copy — not offered")
        self.assertTrue(card["sample"]["beats"], "the spoken script is in the card")
        _, text, _ = self.cli("card", "--order", oid)
        self.assertIn("Сценарий", text)
        self.js("approve", "--order", oid, "--card", "--evidence", "Max: да")
        first = self.js("go", "--order", oid, "--sample")
        self.assertEqual(first["step"], "vif_plan")
        self.assertEqual(self.js("go", "--order", oid, "--sample")["step"], "already")
        self.assertEqual(len(list((self.vif_out / "requests").iterdir())), 1, "one request, not two")
        self.cli("review", "--order", oid, "--v", "approve", "--evidence", "Max: ок", ok=False)
        outside = Path(self.tmp.name) / "elsewhere.mp4"
        outside.write_bytes(b"not really")
        self.cli("attach", "--order", oid, "--file", str(outside), ok=False)
        stray = self.vif_out / "unrelated.mp4"
        stray.parent.mkdir(parents=True, exist_ok=True)
        stray.write_bytes(b"x")
        self.cli("attach", "--order", oid, "--file", str(stray), ok=False)  # Codex fix Ф5: not this request's output
        js = self.vif_out / "video" / first["run"]["batch"] / "x.json"
        js.parent.mkdir(parents=True, exist_ok=True)
        js.write_text("{}", encoding="utf-8")
        self.cli("attach", "--order", oid, "--file", str(js), ok=False)
        rdir = self.vif_out / "video" / first["run"]["batch"] / "renders" / "VIV_001"
        rdir.mkdir(parents=True, exist_ok=True)
        garbage = rdir / "VIV_001.mp4"
        garbage.write_bytes(b"NOT A VIDEO")
        _, _, err = self.cli("attach", "--order", oid, "--file", str(garbage), ok=False)  # Codex final Д7: no QA of the assembly
        self.assertIn("QA", err)
        if not FFMPEG:
            self.skipTest("ffmpeg unavailable")
        tz = S.tixu()
        subprocess.run([tz.tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x568:d=2", "-pix_fmt", "yuv420p",
                        str(garbage)], check=True, timeout=120)
        write_json(rdir / "qa.json", {"video": str(garbage), "pass": False, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": 2.0}})
        _, _, err = self.cli("attach", "--order", oid, "--file", str(garbage), ok=False)
        self.assertIn("не пройдена", err)
        write_json(rdir / "qa.json", {"video": str(garbage), "pass": True, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": 2.0}})
        write_json(rdir / "qa.json", {"video": str(garbage), "pass": True, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": 2.0}})
        bad = garbage.read_bytes()
        garbage.write_bytes(b"NOT A VIDEO")  # Codex final3: QA says pass, ffprobe fails on the bytes → refused
        self.cli("attach", "--order", oid, "--file", str(garbage), ok=False)
        garbage.write_bytes(bad)
        for rel in ("../../FOREIGN/VIV_001.mp4", "FOREIGN/VIV_001.mp4"):  # Codex final3: a relative path is never reduced to its basename
            write_json(rdir / "qa.json", {"video": rel, "pass": True, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": 2.0}})
            self.cli("attach", "--order", oid, "--file", str(garbage), ok=False)
        other = self.vif_out / "video" / "FOREIGN" / "VIV_001.mp4"  # Codex final2 Д7: same name in another folder is not this file
        write_json(rdir / "qa.json", {"video": str(other), "pass": True, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": 2.0}})
        self.cli("attach", "--order", oid, "--file", str(garbage), ok=False)
        write_json(rdir / "qa.json", {"video": str(garbage), "pass": True, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": "NaN"}})
        self.cli("attach", "--order", oid, "--file", str(garbage), ok=False)
        write_json(rdir / "qa.json", {"video": "VIV_001.mp4", "pass": True, "checked_at": "2099-01-01T00:00:00+03:00", "probe": {"duration": 2.0}})
        self.js("attach", "--order", oid, "--file", str(garbage))  # a bare file name = next to qa.json
        good = garbage.read_bytes()
        garbage.write_bytes(b"CHANGED AFTER QA AND ATTACH")
        self.cli("review", "--order", oid, "--v", "approve", "--evidence", "Max: ок", ok=False)
        garbage.write_bytes(good)
        rev = self.js("review", "--order", oid, "--v", "approve", "--evidence", "Max: ок")
        self.assertEqual(len(rev["file_sha256"]), 64)
        self.cli("approve", "--order", oid, "--pack", "--credits", "100", "--evidence", "x", ok=False)
        like = self.js("new", "--like", oid)  # Codex final Д9: «ещё такой же» keeps the media
        self.assertEqual(like["media"], "video")
        self.assertNotIn("disclosure", self.order(like["order"])["answers"], "Codex final Д2: Max's permission is not inherited")


class Static(unittest.TestCase):
    def test_studio_never_imports_money_or_network(self):
        import ast
        tree = ast.parse((HERE / "studio.py").read_text(encoding="utf-8"))
        names = {n.name for node in ast.walk(tree) if isinstance(node, ast.Import) for n in node.names}
        names |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        for banned in ("urllib.request", "hf_cli", "static_exec", "vif_exec", "jobs"):
            self.assertNotIn(banned, names)


if __name__ == "__main__":
    unittest.main()
