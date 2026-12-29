"""Fine-tune Qwen 2.5 1.5B with LoRA to do the agent's reading step. Needs a GPU; a free Colab T4 is enough.

    python -m finetune.make_training_data
    python -m finetune.train_lora
"""
import json, math, random, time

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup

from agent.graph import ROOT

BASE, OUT = "Qwen/Qwen2.5-1.5B-Instruct", ROOT / "finetune/adapter"
EPOCHS, BATCH, ACCUMULATE, RATE = 2, 4, 2, 2e-4


def encode(tok, row):
    """The loss is counted on the answer only."""
    head = tok.apply_chat_template([{"role": "system", "content": row["system"]}, {"role": "user", "content": row["user"]}], tokenize=False, add_generation_prompt=True)
    a, b = tok(head, add_special_tokens=False).input_ids, tok(row["answer"] + "<|im_end|>", add_special_tokens=False).input_ids
    return a + b, [-100] * len(a) + b


def batch(rows, pad):
    n = max(len(a) for a, _ in rows)
    put = lambda k, fill: torch.tensor([r[k] + [fill] * (n - len(r[k])) for r in rows]).cuda()
    x = put(0, pad)
    return dict(input_ids=x, labels=put(1, -100), attention_mask=torch.tensor([[1] * len(r[0]) + [0] * (n - len(r[0])) for r in rows]).cuda())


def main():
    torch.manual_seed(0); random.seed(0)
    tok = AutoTokenizer.from_pretrained(BASE)
    rows = [encode(tok, json.loads(x)) for x in (ROOT / "finetune/train.jsonl").read_text().splitlines()]
    check, rows = rows[:60], rows[60:]
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32).cuda()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    model.print_trainable_parameters()
    model.enable_input_require_grads(); model.gradient_checkpointing_enable(); model.config.use_cache = False
    params = [p for p in model.parameters() if p.requires_grad]
    steps = EPOCHS * math.ceil(len(rows) / BATCH / ACCUMULATE)
    opt = torch.optim.AdamW(params, lr=RATE, weight_decay=0.01); plan = get_cosine_schedule_with_warmup(opt, steps // 20, steps)
    scaler, start, done = torch.amp.GradScaler(), time.time(), 0

    def held_out():
        model.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            v = [model(**batch(check[i:i + BATCH], tok.pad_token_id)).loss.item() for i in range(0, len(check), BATCH)]
        model.train(); return sum(v) / len(v)
    print("held-out loss before", round(held_out(), 3), flush=True)
    for epoch in range(EPOCHS):
        random.shuffle(rows)
        for i in range(0, len(rows), BATCH):
            with torch.autocast("cuda", dtype=torch.float16):
                loss = model(**batch(rows[i:i + BATCH], tok.pad_token_id)).loss / ACCUMULATE
            scaler.scale(loss).backward()
            if (i // BATCH + 1) % ACCUMULATE == 0 or i + BATCH >= len(rows):
                scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(params, 1.0)
                scaler.step(opt); scaler.update(); opt.zero_grad(); plan.step(); done += 1
                if done % 25 == 0: print(f"step {done}/{steps} loss {loss.item() * ACCUMULATE:.3f} {time.time() - start:.0f}s", flush=True)
        print("held-out loss after epoch", epoch + 1, round(held_out(), 4), flush=True)
    model.save_pretrained(OUT); tok.save_pretrained(OUT)
    print("saved", OUT, f"{(time.time() - start) / 60:.1f} minutes")


if __name__ == "__main__":
    main()
