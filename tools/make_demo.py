"""Builds docs/demo.json for the public demo from a recorded evaluation run:  python tools/make_demo.py results/test_qwen2.5_7b.json"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.decide import ORDER  # noqa: E402
from agent.privacy import redact  # noqa: E402

run = json.loads(Path(sys.argv[1]).read_text())
jobs, cands = json.loads((ROOT / "data/jobs.json").read_text()), json.loads((ROOT / "data/candidates.json").read_text())
out = []
for job in jobs:
    mine = [c for c in cands if c["job"] == job["id"] and c["split"] == run["split"]][:12]      # the first twelve, right or wrong
    for c in mine:
        a = run["answers"]["agent"][c["id"]]
        out.append({"id": c["id"], "job": c["job"], "name": c["name"], "clean": redact(c["text"], c["name"]).strip(), "facts": a["facts"], "advice": {k: a[k] for k in ("choice", "score", "months", "why")}})
out.sort(key=lambda c: (ORDER[c["advice"]["choice"]], -c["advice"]["score"]))
(ROOT / "docs/demo.json").write_text(json.dumps({"model": run["model"], "jobs": jobs, "candidates": out}, ensure_ascii=False))
print(len(out), "candidates")
