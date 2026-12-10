# -*- coding: utf-8 -*-
"""BRIEF-10: reviewer command regressions, semantic audit and frozen old path."""
import argparse
import contextlib
import copy
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "factory"))
from factory import factory as f
import prompt_builder as pb
from factory.tests.audit_cache import cached_audit
from concepts import (AXES, RULES, audit_concepts, attribution_flags, concept_slots, conflict_flags,
                      iteration_slots, parent_snapshot, prompt_sections, snapshot_diff, transition_changes, validate_concepts)


class ConceptAuditTests(unittest.TestCase):
    def setUp(self):
        self.p = pb.load_presets()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "out"
        self.state = Path(self.tmp.name) / "state"
        self.env = dict(os.environ, FACTORY_NOW="2026-10-02T12:00:00+03:00", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("FACTORY_UNATTENDED", None)

    def cli(self, *args, unattended=False):
        env = dict(self.env)
        if unattended:
            env["FACTORY_UNATTENDED"] = "1"
        return subprocess.run([sys.executable, "-B", str(ROOT / "factory/factory.py"), *args,
                               "--out", str(self.out), "--state", str(self.state)], env=env, capture_output=True, text=True, encoding="utf-8")

    def batch(self):
        return json.loads(sorted(self.out.glob("*/batch.json"))[-1].read_text("utf-8"))

    def plan(self, cid, *args):
        result = self.cli("plan", "--concept", cid, "--n", "1", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.batch()["items"][0]

    def memory(self, cid, axis="hook", n=6, change=None, fmt=None):
        c = copy.deepcopy(next(c for c in self.p["concepts"] if c["id"] == cid))
        if fmt:
            c["formats"] = [fmt] + [x for x in c["formats"] if x != fmt]
        with contextlib.redirect_stderr(io.StringIO()):
            slots = concept_slots(self.p,c,n,axis,["1:1","9:16","4:5"],change or {})
        return f.plan_items(self.p,slots,1,"AIF",False,None,c["awareness"])

    def test_finding_01_hook_only_freezes_staging_and_composition(self):
        # REVIEW-12 audit.py --all-formats and scenarios.py recipe.
        for cid in ("C01","C02"):
            items = self.memory(cid)
            self.assertGreater(len(items),1)
            for a,b in zip(items,items[1:]):
                self.assertEqual(attribution_flags(a,b),[])
                sa,sb = prompt_sections(a["prompt"]),prompt_sections(b["prompt"])
                self.assertEqual({k for k in sa if sa[k] != sb[k]}, {"TEXT OVERLAY"})
                self.assertEqual(b["changed"], {"hook":[items[0]["hook"],b["hook"]]})
        parent = self.plan("C01")
        result = self.cli("iterate","--from",parent["id"],"--change","hook=H004")
        self.assertEqual(result.returncode,0,result.stderr)
        child = self.batch()["items"][0]
        self.assertEqual(set(child["changed"]),{"hook"})
        self.assertEqual(prompt_sections(child["prompt"])["ENVIRONMENT"],prompt_sections(parent["prompt"])["ENVIRONMENT"])

        # A hook pin must be skipped when a hook-only experiment locks another scene.
        parent = self.plan("C03", "--vary", "ratio", "--change", "hook=H109", "scene=S02", "emotion=calm")
        result = self.cli("iterate", "--from", parent["id"], "--vary", "hook", "--n", "6")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Hook subject=missed_call conflicts with scene subject=recovery", result.stderr)
        self.assertTrue(all(item["scene"] == "S02" for item in self.batch()["items"]))
        self.assertTrue(all(item["hook_id"] != "H139" for item in self.batch()["items"]))

    def test_finding_02_object_emotion_rejected_and_null(self):
        # C06 was dropped; execute the same objects scenario on C10/before_after.
        parent = self.plan("C10")
        self.assertIsNone(parent["persona"])
        self.assertIsNone(parent["emotion"])
        result = self.cli("iterate","--from",parent["id"],"--change","emotion=calm")
        self.assertEqual(result.returncode,3,result.stderr)
        self.assertIn("not applicable",result.stderr)
        result = self.cli("plan","--concept","C10","--change","emotion=calm")
        self.assertEqual(result.returncode,3)
        result = self.cli("iterate","--from",parent["id"],"--change","style="+parent["style"])
        self.assertEqual(result.returncode,3)
        self.assertIn("the change does not alter the prompt",result.stderr)
        self.assertEqual(len(list(self.out.glob("*/batch.json"))),1)

    def test_finding_03_legacy_parent_reconstructs_sections_and_discloses_migration(self):
        result = self.cli("plan","--angle","spam_calls","--format","character_text","--hook-id","H139","--ratios","1:1")
        self.assertEqual(result.returncode,0,result.stderr)
        parent = self.batch()["items"][0]
        path = sorted(self.out.glob("*/batch.json"))[-1]
        batch = self.batch()
        for key in ("concept_ref","formula","scene","emotion","parent_id","changed","locked","vary","kind"):
            batch["items"][0].pop(key,None)
        path.write_text(json.dumps(batch),encoding="utf-8")
        snapshot = parent_snapshot(self.p,batch["items"][0])
        self.assertEqual(snapshot["emotion"],"annoyed")
        self.assertEqual(snapshot["emotion_source"],"persona_default")
        self.assertIsNone(snapshot["scene"])
        self.assertTrue(snapshot["scene_source"].startswith("legacy:"))
        result = self.cli("iterate","--from",parent["id"],"--change","persona=grandpa_68")
        self.assertEqual(result.returncode,0,result.stderr)
        child = self.batch()["items"][0]
        self.assertEqual(child["emotion"],"annoyed")
        self.assertEqual(child["changed"]["staging"],["legacy","S10"])
        self.assertTrue({"persona","emotion","scene","staging","composition"} <= child["changed"].keys())
        self.assertNotIn("emotion",child["locked"])
        self.assertNotIn("scene",child["locked"])
        self.assertNotIn("looking worried",prompt_sections(child["prompt"])["HERO"])

    def test_finding_04_effective_scene_matches_rendered_staging(self):
        for cid,sid in (("C01","S11"),("C02","S14")):
            item = self.plan(cid)
            self.assertEqual(item["scene"],sid)
            self.assertIn(self.p["scenes"][sid]["moment"],item["prompt"])
            self.assertEqual(item["scene_source"],"concept")
            self.assertEqual(item["prompt"],pb.build_concept_prompt(self.p,item["effective_snapshot"]))
        parent = self.memory("C01",n=1)[0]
        result = self.cli("iterate","--from",parent["id"],"--change","scene=S01")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(self.batch()["items"][0]["changed"],{"scene":["S11","S01"]})

    def test_finding_05_full_audit_zero_and_check_runs_it(self):
        result = cached_audit(self.p)
        self.assertEqual(result["conflicts"],0,result["records"])
        self.assertEqual(set(result["rules"]),set(RULES))
        self.assertGreater(result["items"],300)
        self.assertGreater(result["pairs"],400)
        for action in ("audit","check"):
            command = self.cli("concepts",action)
            self.assertEqual(command.returncode,0,command.stderr)
            self.assertIn("0 conflicts",command.stdout)
        self.assertFalse(self.out.exists())
        self.assertFalse(self.state.exists())

    def test_finding_06_gender_state_and_selfie_are_coherent(self):
        result = self.cli("plan","--concept","C01","--vary","persona","--n","2")
        self.assertEqual(result.returncode,0,result.stderr)
        man = self.batch()["items"][1]
        self.assertEqual(man["persona"],"grandpa_68")
        self.assertNotIn("she has just picked up",man["prompt"])
        result = self.cli("plan","--concept","C03","--vary","scene","--change","hook=H139")
        self.assertEqual(result.returncode,3)
        items = self.memory("C11","emotion",fmt="ugc_selfie")
        self.assertTrue(any(i["emotion"] == "determined" for i in items))
        for item in items:
            self.assertNotIn("worried or relieved face",item["prompt"])
            self.assertEqual(conflict_flags(self.p,item),[])

    def test_finding_07_single_screen_allowlist_and_status_stamp(self):
        item = self.plan("C03", "--prompt-rev", "1")
        env = prompt_sections(item["prompt"])["ENVIRONMENT"]
        self.assertEqual(env.count("any phone screen shows only"),1)
        self.assertIn("generic words 'Unknown'",env)
        self.assertNotIn("no readable text on",env)
        item = self.plan("C09", "--vary", "ratio", "--change","scene=S09", "hook=H111", "--disclosure", "allow")
        self.assertIn("Removal requested",item["prompt"])
        self.assertNotIn("no readable details or status words",item["prompt"])
        self.assertEqual(conflict_flags(self.p,item),[])

    def test_finding_08_scene_replaces_location_and_validates_cast(self):
        result = self.cli("plan","--concept","C03","--vary","ratio","--change","hook=H109","scene=S08","--n","1")
        self.assertEqual(result.returncode,0,result.stderr)
        env = prompt_sections(self.batch()["items"][0]["prompt"])["ENVIRONMENT"]
        self.assertIn("a porch",env)
        self.assertNotIn("a lived-in kitchen",env)
        result = self.cli("plan","--concept","C03","--vary","ratio","--change","hook=H109","scene=S07")
        self.assertEqual(result.returncode,3)
        self.assertIn("cast",result.stderr)
        result = self.cli("plan","--concept","C03","--vary","ratio","--change","hook=H109","scene=S07","persona=grandpa_68","emotion=calm","--n","1")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(conflict_flags(self.p,self.batch()["items"][0]),[])

    def test_finding_09_neutral_look_emotion_and_pain_arc(self):
        for pid in ("widower_62","grandma_74"):
            item = self.memory("C08",n=1,change={"persona":pid,"emotion":"calm","scene":"S02"})[0]
            hero = prompt_sections(item["prompt"])["HERO"]
            self.assertIn(self.p["emotions"]["calm"]["face"],hero)
            self.assertNotIn("tired, thoughtful face",hero)
            self.assertNotIn("slightly shaken expression",hero)
            self.assertIn("after an unsettling encounter",hero)
            self.assertNotIn("dealing with this:",hero)

    def test_finding_10_panels_follow_scene_subject(self):
        for cid,sid in (("C09","S06"),("C10","S03"),("C12","S05")):
            item = self.plan(cid)
            comp = prompt_sections(item["prompt"])["COMPOSITION"]
            panels = self.p["scenes"][sid]["panels_illustrated"]
            for key in ("left","right"):
                self.assertIn(panels[key],comp)
            self.assertNotIn("blurred generic broker listing on the left",comp)
        result = self.cli("plan","--concept","C10","--change","scene=S01")
        self.assertEqual(result.returncode,3)
        self.assertIn("no panels",result.stderr)

    def test_finding_11_summary_mixed_and_items_csv_preserves_axes(self):
        result = self.cli("plan","--concept","C03","--vary","emotion","--n","6")
        self.assertEqual(result.returncode,0,result.stderr)
        batch = self.batch()
        bdir = sorted(self.out.glob("*/batch.json"))[-1].parent
        result = self.cli("csv","--batch",str(bdir))
        self.assertEqual(result.returncode,0,result.stderr)
        with (bdir/"concepts.csv").open(encoding="utf-8",newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(rows[0]["emotion"],"mixed")
        with (bdir/"items.csv").open(encoding="utf-8",newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows),len(batch["items"]))
        self.assertEqual([r["emotion"] for r in rows],[i["emotion"] for i in batch["items"]])
        self.assertEqual(rows[1]["changed"],"emotion:worried>annoyed")
        self.assertEqual(rows[1]["kind"],"variation")
        self.assertEqual(rows[1]["vary"],"emotion")
        self.assertNotIn("emotion",rows[1]["locked"].split(";"))

    def test_finding_12_content_hypotheses_reclassified(self):
        result = self.cli("concepts","list","--json")
        self.assertEqual(result.returncode,0)
        cards = {c["id"]:c for c in json.loads(result.stdout)}
        self.assertNotIn("C06",cards)
        self.assertEqual(cards["C07"]["hook_ids"],["H100"])
        self.assertEqual(cards["C12"]["dossier_angle"],"S10.5")
        self.assertTrue({"H108","H123"} <= set(cards["C10"]["hook_ids"]))

    def test_finding_13_move_chat_override_lints_and_is_labelled(self):
        result = self.cli("concepts","show","C05")
        self.assertEqual(result.returncode,0,result.stderr)
        item = self.memory("C05",n=1)[0]
        self.assertEqual(len(item["copy"]["story"]),3)
        self.assertIn("moved",item["copy"]["story"][0])
        self.assertIn("New records",item["copy"]["story"][1])
        self.assertNotIn("Three before lunch",item["prompt"])
        self.assertEqual(item["copy"]["labels"], [])
        _,blocks = f.lint_items([item],self.p,False)
        self.assertEqual(blocks,[])

    def test_finding_14_formula_is_explicitly_intended(self):
        item = self.plan("C01")
        self.assertEqual(item["formula"],"PAS")
        self.assertEqual(item["formula_status"],"intended")
        self.assertNotIn("intended_formula",item)
        bdir = sorted(self.out.glob("*/batch.json"))[-1].parent
        self.assertIn("PAS (intended)",self.cli("show","--batch",str(bdir)).stdout)
        self.assertEqual(self.cli("gallery","--batch",str(bdir)).returncode,0)
        self.assertIn("PAS (intended)",(bdir/"gallery.html").read_text("utf-8"))

    def test_finding_15_manual_unchanged_adhoc_parent_allowed_only_manually(self):
        result = self.cli("plan","--angle","spam_calls","--format","character_text","--hook","The phone keeps interrupting dinner","--ratios","1:1")
        self.assertEqual(result.returncode,0,result.stderr)
        parent = self.batch()["items"][0]
        result = self.cli("iterate","--from",parent["id"],"--change","emotion=calm", "scene=S02")
        self.assertEqual(result.returncode,0,result.stderr)
        child = self.batch()["items"][0]
        self.assertEqual(child["hook"],parent["hook"])
        self.assertIsNone(child["hook_id"])
        _,blocks = f.lint_items([child],self.p,False)
        self.assertEqual(blocks,[])
        result = self.cli("iterate","--from",parent["id"],"--change","emotion=calm",unattended=True)
        self.assertEqual(result.returncode,3)
        result = self.cli("iterate","--from",parent["id"],"--change","hook=another ad hoc text")
        self.assertEqual(result.returncode,3)
        self.p["guardrails"]["forbidden_claims"].append("keeps interrupting")
        slots = iteration_slots(self.p,parent,1,None,["1:1"],{"emotion":"calm","scene":"S02"})
        with self.assertRaises(pb.GuardrailError):
            f.plan_items(self.p,slots,1,"AIF",False,None)

    def test_finding_16_kind_is_independent_of_version(self):
        result = self.cli("plan","--concept","C03","--vary","emotion","--n","3")
        self.assertEqual(result.returncode,0,result.stderr)
        batch = self.batch()
        self.assertEqual([i["kind"] for i in batch["items"]],["base","variation","variation"])
        self.assertTrue(all(not i["reroll"] for i in batch["items"]))
        parent = batch["items"][0]
        result = self.cli("iterate","--from",parent["id"],"--change","emotion=determined")
        self.assertEqual(result.returncode,0,result.stderr)
        child = self.batch()["items"][0]
        self.assertIn("_v4_",child["id"])
        self.assertEqual(child["kind"],"iteration")
        self.assertFalse(child["reroll"])
        bdir = sorted(self.out.glob("*/batch.json"))[-1].parent
        shown = self.cli("show","--batch",str(bdir)).stdout
        self.assertIn("iteration (emotion)",shown)
        self.assertNotIn("(re-roll)",shown)
        self.assertEqual(self.cli("gallery","--batch",str(bdir)).returncode,0)
        self.assertIn("iteration (emotion)",(bdir/"gallery.html").read_text("utf-8"))
        slot = (("spam_calls","alert_card",None,"screenshot_ui",self.p["hooks"][0]["text"]),"1:1")
        items = f.plan_items(self.p,[slot,slot],1,"AIF",False,None)
        self.assertEqual(items[1]["kind"],"reroll")
        self.assertTrue(items[1]["reroll"])
        self.assertEqual(items[0]["prompt"],items[1]["prompt"])

    def test_finding_17_scene_owns_props_and_phone_pose(self):
        # Former C03 scene sweep now correctly rejects the pinned hook.
        result = self.cli("plan","--concept","C03","--vary","scene","--n","3")
        self.assertEqual(result.returncode,3)
        item = self.plan("C01","--change","scene=S01")
        self.assertIn("face-down",prompt_sections(item["prompt"])["ENVIRONMENT"])
        self.assertNotIn("phone at the ear",item["prompt"])
        self.assertNotIn("such as a phone face down",item["prompt"])
        item = self.plan("C01","--change","scene=S02","emotion=calm")
        self.assertIn("face-up",item["prompt"])
        self.assertNotIn("such as a phone face down",item["prompt"])

    def test_finding_18_stable_schema_legacy_and_mixed(self):
        result = self.cli("plan","--spread","--n","2")
        self.assertEqual(result.returncode,0,result.stderr)
        legacy = self.batch()
        bdir = sorted(self.out.glob("*/batch.json"))[-1].parent
        self.assertEqual(self.cli("csv","--batch",str(bdir)).returncode,0)
        with (bdir/"concepts.csv").open(encoding="utf-8",newline="") as file:
            rows = list(csv.reader(file))
        self.assertTrue(all(len(r)==17 for r in rows))
        self.assertTrue(all(r[12:]==[""]*5 for r in rows[1:]))
        concept = self.memory("C01",n=1)[0]
        concept["id"] = "AIF_999_v1_1x1"
        concept["concept"] = "AIF_999"
        concept["index"] = 2
        legacy["items"].append(concept)
        (bdir/"batch.json").write_text(json.dumps(legacy),encoding="utf-8")
        self.assertEqual(self.cli("csv","--batch",str(bdir)).returncode,0)
        with (bdir/"concepts.csv").open(encoding="utf-8",newline="") as file:
            rows = list(csv.reader(file))
        self.assertTrue(all(len(r)==17 for r in rows))

    def test_finding_19_transition_repairs_are_executable(self):
        for c in self.p["concepts"]:
            with contextlib.redirect_stderr(io.StringIO()):
                base = concept_slots(self.p,c,1,None,["1:1","9:16","4:5"],{})[0][2]["effective_snapshot"]
            for target in c["formats"]:
                if target == base["format"]:
                    continue
                changes = transition_changes(self.p,c,base,"format",target)
                self.assertIsNotNone(changes,(c["id"],target))
                normalized = {k:str(v) if v is not None else "none" for k,v in changes.items()}
                axis = next(a for a in AXES if a not in changes and (a not in ("persona","emotion") or base["persona"] is not None))
                with contextlib.redirect_stderr(io.StringIO()):
                    items = f.plan_items(self.p,concept_slots(self.p,c,1,axis,["1:1","9:16","4:5"],normalized),1,"AIF",False,None,c["awareness"])
                self.assertEqual(items[0]["format"],target)
        result = self.cli("concepts","check")
        self.assertIn("transition C01 format: one-axis unavailable",result.stdout)
        self.assertIn("--change format=ugc_selfie --change ratio=9:16",result.stdout)

    @unittest.skipUnless(os.environ.get('FACTORY_FULL_AUDIT') == '1', 'Full mutation sweep; default has the mandatory CLI audit gate and targeted rendered mutations')
    def test_audit_detects_reintroduced_critic_conflicts(self):
        # Mutation regressions prevent replacing the critic's rules with unconditional success.
        mutations = [
            ("screen_Unknown_vs_unreadable","scenes","S11","moment","the phone shows Unknown; no readable text on it"),
            ("recipe_gender_vs_persona","scenes","S11","moment","a woman in her 60s in her kitchen"),
            ("scene_phone_face_down_vs_recipe_pose","scenes","S11","moment","a phone face-down on the table"),
            ("recipe_fixed_emotion","scenes","S11","moment","the hero has a tired, knowing look"),
            ("selfie_fixed_emotion","formats","ugc_selfie","layout_prompt_concept","the adult's worried or relieved face"),
            ("persona_fixed_emotion","personas","widower_62","look_neutral","a man with a tired, thoughtful face"),
            ("scene_subject_vs_fixed_listing_panels","formats","before_after","layout_prompt_concept","blurred generic broker listing on the left"),
            ("scene_vs_persona_setting","scenes","S01","location","a porch and a lived-in kitchen"),
            ("scene_no_status_words_vs_Removal_requested_stamp","scenes","S09","moment","no readable details or status words"),
        ]
        for rule,table,key,field,value in mutations:
            with self.subTest(rule=rule):
                presets = copy.deepcopy(self.p)
                presets[table][key][field] = value
                result = cached_audit(presets)
                self.assertGreater(result["rules"][rule],0,result["records"])
        broken = copy.deepcopy(self.p)
        broken["formats"]["character_text"]["layout_prompt_concept"] = "invented staged reaction"
        original_builder = pb.build_concept_prompt
        def mutated_builder(presets, snap):
            # Keep the original legacy-renderer mutant consistent across legacy
            # transitions; grid/static contracts have their own prompt schema.
            if snap.get('grid_recipe') or snap.get('static_execution') == 41:
                return original_builder(presets, snap)
            return pb.build_prompt(presets["angles"][snap["angle"]],presets["formats"][snap["format"]],presets["personas"].get(snap["persona"]),presets["styles"][snap["style"]],snap["hook"],snap["ratio"],snap["copy"],presets["guardrails"])
        with patch("prompt_builder.build_concept_prompt", side_effect=mutated_builder):
            result = cached_audit(broken)
        self.assertGreater(result["conflicts"],0)
        with patch("concepts.audit_concepts",return_value=dict(result,conflicts=1)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.cmd_concepts(argparse.Namespace(action="audit",id=None,json=False)),2)

    def test_legacy_object_parent_rebuilds_panel_labels(self):
        parent = self.plan("C09", "--vary", "ratio", "--change", "scene=S09", "hook=H111", "--disclosure", "allow")
        path = sorted(self.out.glob("*/batch.json"))[-1]
        batch = self.batch()
        batch["items"][0].pop("effective_snapshot")
        batch["items"][0]["scene_override"] = True
        path.write_text(json.dumps(batch), encoding="utf-8")
        result = self.cli("iterate", "--from", parent["id"], "--change", "scene=S05")
        self.assertEqual(result.returncode, 0, result.stderr)
        child = self.batch()["items"][0]
        self.assertEqual(child["copy"]["labels"], ['DIY', 'DONE FOR YOU', 'Illustrative example'])
        self.assertNotIn("Removal requested", child["prompt"])
        self.assertIn("copy", child["changed"])
        self.assertIn("staging", child["changed"])
        self.assertEqual(conflict_flags(self.p, child), [])

    def test_audit_compatibility_conflict_exits_two(self):
        presets = copy.deepcopy(self.p)
        presets["scenes"]["S10"]["time_state"] = "after"
        result = cached_audit(presets)
        self.assertGreater(result["conflicts"], 0)
        self.assertGreater(result["rules"]["library_validation"], 0)
        with patch.object(f, "load_presets", return_value=presets), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(f.cmd_concepts(argparse.Namespace(action="audit", id=None, json=False)), 2)

    def test_validation_enforces_states_cast_angles_and_panels(self):
        for table,key,field,value in (("scenes","S10","time_state","after"),("scenes","S10","cast","hero+granddaughter"),
                                      ("scenes","S06","angles",["spam_calls"]),("scenes","S06","panels",None),
                                      ("emotions","worried","arc_role","nonsense")):
            with self.subTest(table=table,field=field):
                presets = copy.deepcopy(self.p)
                presets[table][key][field] = value
                self.assertTrue(validate_concepts(presets))

    def test_old_path_152_spread_and_1983_explicit_slots_byte_identical(self):
        # Frozen original planner enumerates every supplied format; opt-in grids
        # are deliberately excluded from this legacy-only byte contract.
        legacy = dict(self.p, formats={k:v for k,v in self.p["formats"].items() if not v.get("opt_in")},
                      hooks=[h for h in self.p["hooks"] if int(h["id"][1:]) <= 169])
        from production import configure
        legacy = configure(copy.deepcopy(legacy), prompt_rev=1, disclosure='allow')
        for fmt in legacy['formats'].values():
            if 'disclosure_fixed_labels' in fmt:
                fmt['fixed_labels'] = list(fmt.get('fixed_labels', [])) + fmt.pop('disclosure_fixed_labels')
        old = dict(vars(pb))
        old.update(vars(f))
        fixtures = Path(__file__).parent / "fixtures"
        for path in fixtures.glob("original-*.py"):
            exec(compile(path.read_text("utf-8"),str(path),"exec"),old)
        ratios = ["1:1","9:16","4:5"]
        count = 0
        with patch.dict(os.environ,FACTORY_NOW=self.env["FACTORY_NOW"]):
            for n,variants in ((12,1),(100,1),(40,3)):
                a = old["spread_combos"](legacy,n,False,ratios)
                b = f.spread_combos(legacy,n,False,ratios)
                sa,_ = old["fill_slots"](legacy,old["slots_for"](legacy,a,ratios,False),n,variants)
                sb,_ = f.fill_slots(legacy,f.slots_for(legacy,b,ratios,False),n,variants)
                self.assertEqual(sa,sb)
                before = old["plan_items"](legacy,sa,1,"AIF",False,None)
                after = f.plan_items(legacy,sb,1,"AIF",False,None)
                self.assertEqual([it["prompt"].encode() for it in before],[it["prompt"].encode() for it in after])
                count += len(after)
        self.assertEqual(count,152)
        count = 0
        for hook in legacy["hooks"]:
            if not hook.get("use",True):
                continue
            for fmt in legacy["formats"]:
                if hook.get("allowed_formats") and fmt not in hook["allowed_formats"]:
                    continue
                combo = (hook["angle"],fmt,None if fmt in f.NO_PERSON_FORMATS else f.persona_for_hook(legacy,hook["text"],list(self.p["personas"]),0),f.default_style(fmt),hook["text"])
                for slot in f.slots_for(legacy,[combo],ratios,False):
                    try:
                        before = old["plan_items"](legacy,[slot],1,"AIF",False,None)[0]
                    except pb.GuardrailError:
                        with self.assertRaises(pb.GuardrailError):
                            f.plan_items(legacy,[slot],1,"AIF",False,None)
                        continue
                    after = f.plan_items(legacy,[slot],1,"AIF",False,None)[0]
                    self.assertEqual(before["prompt"].encode(),after["prompt"].encode(),(hook["id"],fmt,slot[1]))
                    count += 1
        self.assertEqual(count,1983)


if __name__ == "__main__":
    unittest.main()
