# -*- coding: utf-8 -*-
"""TEST DOUBLE ONLY: a stand-in for the `higgsfield` CLI used by factory/tests/test_hf_cli.py through VIF_HF_CLI.
It mimics the shapes observed from the real CLI 1.1.26 on 2026-10-03 (`generate cost --json` -> {"credits": n},
`generate get <id> --json` -> {id, status, result_url, params, ...}, `Error: Job not found` exit 3). It never produces media and is
never used outside unit tests. Scenario: FAKE_HF_DIR/scenario.json; every call is appended to FAKE_HF_DIR/calls.jsonl.
"""
import json
import os
import sys
import uuid
from pathlib import Path

D = Path(os.environ["FAKE_HF_DIR"])
SC = json.loads((D / "scenario.json").read_text(encoding="utf-8")) if (D / "scenario.json").exists() else {}
DB = D / "jobs.json"
SCHEMAS = {
    # BRIEF-39 fixture schema, not a claim about the live provider interface.
    "seedance_2_0": [("duration",None),("aspect_ratio",["9:16","16:9","1:1","4:5"]),("prompt",None),("image_references",None)],
    "nano_banana_pro": [("aspect_ratio", ["1:1", "4:5", "9:16", "16:9"]), ("image_references", None), ("prompt", None), ("resolution", ["1k", "2k", "4k"])],
    "gpt_image_2_5": [("aspect_ratio", ["1:1", "4:5", "9:16"]), ("prompt", None), ("quality", ["low", "medium", "high"]), ("resolution", ["1k", "2k"])],
    "elevenlabs_v4": [("batch_size", None), ("dialogue", None), ("similarity_boost", None), ("stability", None)],
    "wan2_7": [("aspect_ratio", ["16:9", "9:16"]), ("audio_references", None), ("duration", None), ("end_image", None), ("prompt", None),
               ("resolution", ["720p", "1080p"]), ("start_image", None)],
}


def db():
    return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else {}


def save(d):
    DB.write_text(json.dumps(d), encoding="utf-8")


def log(entry):
    with open(D / "calls.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def flags(argv):
    out, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--") and a != "--json":
            val = argv[i + 1] if i + 1 < len(argv) else ""
            if val.startswith("@") and Path(val[1:]).exists():
                val = json.loads(Path(val[1:]).read_text(encoding="utf-8"))
            out.setdefault(a[2:], []).append(val)
            i += 2
        else:
            i += 1
    return {k: (v[0] if len(v) == 1 else v) for k, v in out.items()}


def main(argv):
    log({"argv": argv})
    if argv[:2] == ["model", "get"]:
        jst = argv[2]
        if jst not in SCHEMAS:
            print("Error: Not found", file=sys.stderr); return 3
        print(json.dumps({"job_type": jst, "params": [{"name": n, "enum": e, "required": n == "prompt"} for n, e in SCHEMAS[jst]], "rules": []}))
        return 0
    if argv[:2] == ["generate", "cost"]:
        if SC.get("cost") == "error":
            print("Error: cost service unavailable", file=sys.stderr); return 1
        print(json.dumps({"credits": SC.get("cost_credits", {}).get(argv[2], 2)}))
        return 0
    if argv[:2] == ["generate", "create"]:
        jst, f = argv[2], flags(argv[3:])
        if SC.get("check"):
            chk = SC["check"]
            jobs = json.loads((Path(chk["bdir"]) / "jobs.json").read_text(encoding="utf-8"))
            ledger = json.loads((Path(chk["state"]) / "ledger" / "ledger.json").read_text(encoding="utf-8"))
            log({"seen_at_create": {"submitting": sorted(k for k, r in jobs["jobs"].items() if r["status"] == "submitting"),
                                    "reserved": sorted(e["item_id"] for e in ledger["entries"].values() if e["status"] == "reserved")}})
        mode = SC.get("create_modes", {}).get(jst) or SC.get("create", "ok")
        if mode == "validation":
            print("Error: Invalid values: aspect_ratio=99:99 (allowed: 1:1, 9:16)", file=sys.stderr); return 3
        jid = str(uuid.uuid4())
        d = db()
        d[jid] = {"id": jid, "job_type": jst, "status": "queued", "polls": 0, "params": {"prompt": f.get("prompt")}, "created_at": SC.get("created_at", "2026-10-02T23:00:30Z")}
        save(d)
        if mode == "garbage":
            print("Submitted! (rich progress output, not json)"); return 0
        if mode == "crash":
            print("Error: connection reset by peer", file=sys.stderr); return 1
        print(json.dumps([{"id": jid, "job_type": jst, "status": "queued"}]))
        return 0
    if argv[:2] == ["generate", "get"]:
        d = db()
        j = d.get(argv[2])
        if not j:
            print("Error: Job not found", file=sys.stderr); return 3
        j["polls"] += 1
        finish_after = SC.get("finish_after", 2)
        if SC.get("never_finish"):
            j["status"] = "in_progress"
        elif j["polls"] >= finish_after:
            j["status"] = SC.get("final_status", {}).get(j["job_type"], "completed")
        else:
            j["status"] = "in_progress"
        save(d)
        url = f"https://cdn.example.test/{j['id']}.{ {'elevenlabs_v4': 'mp3', 'wan2_7': 'mp4'}.get(j['job_type'], 'png') }" if j["status"] == "completed" else None
        print(json.dumps({"id": j["id"], "job_type": j["job_type"], "status": j["status"], "result_url": url, "params": j["params"]}))
        return 0
    if argv[:2] == ["generate", "list"]:
        print(json.dumps([{"id": j["id"], "job_type": j["job_type"], "status": j["status"], "created_at": j["created_at"], "params": j["params"]}
                          for j in db().values()]))
        return 0
    print(f"Error: unsupported fake command {argv}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
