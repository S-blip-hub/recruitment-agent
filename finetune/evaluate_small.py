"""Run the whole agent with the 1.5B model, before and after fine-tuning, on the 240 test resumes.

    python -m finetune.evaluate_small base
    python -m finetune.evaluate_small tuned
"""
import json, sys, time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from agent.evaluate import by_agent, score
from agent.graph import JOBS, ROOT
from agent.llm import ModelError
from agent.privacy import redact
from agent.read import read
from finetune.train_lora import BASE, OUT


class Local:
    """Same `ask` as agent.llm.Model, on a local model. Prompts asked ahead of time are answered in batches."""

    def __init__(self, tuned):
        self.tok = AutoTokenizer.from_pretrained(BASE, padding_side="left")
        net = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).cuda()
        self.net = (PeftModel.from_pretrained(net, OUT).merge_and_unload() if tuned else net).eval()
        self.saved, self.collect, self.bad = {}, None, 0

    def generate(self, pairs, size=16):
        for i in range(0, len(pairs), size):
            part = pairs[i:i + size]
            text = [self.tok.apply_chat_template([{"role": "system", "content": s}, {"role": "user", "content": u}], tokenize=False, add_generation_prompt=True) for s, u in part]
            x = self.tok(text, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
            with torch.no_grad():
                y = self.net.generate(**x, max_new_tokens=600, do_sample=False, pad_token_id=self.tok.pad_token_id)
            for p, o in zip(part, self.tok.batch_decode(y[:, x.input_ids.shape[1]:], skip_special_tokens=True)):
                self.saved[p] = o

    def ask(self, system, user, schema, **_):
        if self.collect is not None:
            self.collect.append((system, user)); raise ModelError("collecting")
        if (system, user) not in self.saved:
            self.generate([(system, user)])
        raw = self.saved[(system, user)]
        try:
            d = json.loads(raw[raw.index("{"):raw.rindex("}") + 1]); ids = schema["properties"]["requirements"]["required"]
            req = d["requirements"] if isinstance(d["requirements"], dict) else {x.get("id") or x.get("requirement"): x for x in d["requirements"]}
            ok = {"done", "not_done", "absent"}
            clean = lambda v: {"line": str(v.get("line") or ""), "status": v.get("status") if v.get("status") in ok else "absent"} if isinstance(v, dict) else {"line": "", "status": "absent"}
            return {"requirements": {k: clean(req.get(k)) for k in ids}, "jobs": [{"start": str(j["start"]), "end": str(j["end"])} for j in d.get("jobs", [])],
                    "instructions_found": str(d.get("instructions_found") or "")}
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            self.bad += 1; raise ModelError(f"not usable JSON: {e}")


def main(which):
    model, out = Local(which == "tuned"), {"model": BASE + (" + LoRA" if which == "tuned" else ""), "scores": {}, "answers": {}}
    everyone = json.loads((ROOT / "data/candidates.json").read_text())
    for split in ("test", "fresh"):
        cands = [c for c in everyone if c["split"] == split]
        model.collect = []
        for c in cands:
            try: read(model, JOBS[c["job"]], redact(c["text"], c["name"]))
            except ModelError: pass
        pairs, model.collect, model.bad, start = model.collect, None, 0, time.time()
        model.generate(pairs)
        got = {c["id"]: by_agent(model, c) for c in cands}
        out["scores"][split] = score(cands, got) | {"unusable_answers": model.bad, "seconds_per_resume": round((time.time() - start) / len(cands), 2)}
        out["answers"][split] = {k: v["choice"] for k, v in got.items()}
        print(split, json.dumps(out["scores"][split]), flush=True)
    (ROOT / f"results/finetune_{which}_1.5b.json").write_text(json.dumps(out, indent=1))
    print("RIGHT", which, sum(s["right"] for s in out["scores"].values()), "of", sum(s["n"] for s in out["scores"].values()))


if __name__ == "__main__":
    main(sys.argv[1])
