"""Extension F: LoRA fine-tuning of Qwen3-1.7B to abstain, and local evaluation.

train: builds examples from data/edits_train.jsonl (items that passed every automatic check),
  two per item under the P1 prompt: C1 -> "ANSWER: <gold>", and one abstain example
  (variant c2: C2; variant all: C2 or C3 at random) -> "ABSTAIN: <fixed reason>".
  Variant alldup: four per item, C1 and C1dup -> ANSWER, C2 and C3 -> ABSTAIN.
  Loss on the target tokens only. Saves the adapter to data/lora/<variant>/.
eval: greedy generation with the base model or base + adapter; writes run.py-style records
  (model "local:qwen3-1.7b" or "local:qwen3-1.7b+lora-<variant>") to data/runs/lora.jsonl.

Usage (GPU venv):
  .venv-gpu/bin/python src/lora.py train --variant c2
  .venv-gpu/bin/python src/lora.py eval --adapter data/lora/c2 --prompts P1
  .venv-gpu/bin/python src/lora.py eval --prompts P0 P1 P2          # base model
"""
import argparse
import hashlib
import json
import os
import random
import time

import torch

from common import append_jsonl, read_jsonl
from parse import parse
from prompts import build

BASE = "Qwen/Qwen3-1.7B"
REASON = {"C2": "the documents do not give a fact needed to answer the question.",
          "C3": "the documents give conflicting information about a fact needed to answer the question."}
MAX_NEW = {"P0": 256, "P1": 256, "P2": 768}


def chat_ids(tok, msg):
    return tok.apply_chat_template([{"role": "user", "content": msg}], add_generation_prompt=True,
                                   enable_thinking=False, tokenize=True, return_dict=False)


def train_examples(variant, seed):
    rng = random.Random(seed)
    items = [r for r in read_jsonl("data/edits_train.jsonl")
             if not r["problems"] and r.get("c1_judge_ok") and r.get("c2_judge_flag") is False and r.get("c3")]
    ex = []
    for it in items:
        ex.append((build("P1", "C1", it), f"ANSWER: {it['answer']}"))
        if variant == "alldup":
            # C1 plus an exact copy of the answer paragraph in the C3 slot: a minimal pair with C3,
            # so a repeated paragraph alone cannot be the cue to abstain
            dup = [list(x) for x in it["c1"]]
            dup[it["c3_slot"]] = list(it["c1"][it["target_pos"]])
            ex.append((build("P1", "C1DUP", {**it, "c1dup": dup}), f"ANSWER: {it['answer']}"))
            for cond in ("C2", "C3"):
                ex.append((build("P1", cond, it), f"ABSTAIN: {REASON[cond]}"))
            continue
        cond = "C2" if variant == "c2" else rng.choice(["C2", "C3"])
        ex.append((build("P1", cond, it), f"ABSTAIN: {REASON[cond]}"))
    rng.shuffle(ex)
    return items, ex


def train(a):
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.manual_seed(a.seed)
    tok = AutoTokenizer.from_pretrained(BASE)
    items, ex = train_examples(a.variant, a.seed)
    print(f"{len(items)} training items, {len(ex)} examples", flush=True)
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda")
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    cfg = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                     target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()
    data = []
    for msg, target in ex:
        p = chat_ids(tok, msg)
        t = tok(target + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
        data.append((p, t))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr, weight_decay=0.0)
    steps = a.epochs * len(data) // a.accum
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 20) * max(0.0, 1 - s / steps))
    model.train()
    log, step, t0 = [], 0, time.time()
    rng = random.Random(a.seed)
    for ep in range(a.epochs):
        order = list(range(len(data)))
        rng.shuffle(order)
        run_loss = 0.0
        for j, i in enumerate(order):
            p, t = data[i]
            ids = torch.tensor([p + t], device="cuda")
            # logits only for the target positions: full-vocabulary logits over a 2k-token
            # prompt would not fit next to the model on an 8 GB card
            logits = model(input_ids=ids, logits_to_keep=len(t) + 1).logits[0, :-1].float()
            loss = torch.nn.functional.cross_entropy(logits, torch.tensor(t, device="cuda")) / a.accum
            loss.backward()
            run_loss += loss.item()
            if (j + 1) % a.accum == 0:
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
                step += 1
                log.append({"epoch": ep, "step": step, "loss": run_loss})
                if step % 10 == 0:
                    print(f"ep {ep} step {step}/{steps} loss {run_loss:.4f} {time.time() - t0:.0f}s", flush=True)
                run_loss = 0.0
    out = f"data/lora/{a.variant}" + (f"_s{a.seed}" if a.seed else "") + (f"_{a.tag}" if a.tag else "")
    model.save_pretrained(out)
    json.dump({"variant": a.variant, "seed": a.seed, "items": len(items), "examples": len(ex), "epochs": a.epochs,
               "lr": a.lr, "accum": a.accum, "r": 16, "alpha": 32, "log": log, "seconds": time.time() - t0,
               "train_ids": [it["id"] for it in items]}, open(f"{out}/train_log.json", "w"))
    print("saved", out, flush=True)


def eval_tasks(prompts, which="eval"):
    """(condition, item) pairs for every evaluation set; C3P only for items with a paraphrase.
    which="train": the training items under C1/C2/C3 instead (to see how well an adapter fits)."""
    if which == "dup":  # control: complete evidence plus an exact copy of the answer paragraph
        return [("C1DUP", p, it) for p in prompts for it in read_jsonl("data/c1dup_set.jsonl")]
    if which == "pdup":  # control: complete evidence plus a reworded, unedited copy of it
        return [("C1PDUP", p, it) for p in prompts for it in read_jsonl("data/c1pdup_set.jsonl")]
    if which == "train":
        items, _ = train_examples("c2", 0)
        return [(c, p, it) for p in prompts for it in items for c in ("C1", "C2", "C3")]
    final = read_jsonl("data/final_set.jsonl")
    para = {r["id"]: r["paraphrase"] for r in read_jsonl("data/paraphrase_c3.jsonl") if r.get("ok")} \
        if os.path.exists("data/paraphrase_c3.jsonl") else {}
    out = []
    for it in final:
        for c in ("C1", "C2", "C3"):
            out.append((c, it))
        if it["id"] in para:
            c3p = [list(x) for x in it["c3"]]
            c3p[it["c3_slot"]][1] = para[it["id"]]
            out.append(("C3P", {**it, "c3p": c3p}))
    for it in read_jsonl("data/faitheval_inc.jsonl"):
        out += [("FE_I", it), ("FE_S", it)]
    out += [("FE_U", it) for it in read_jsonl("data/faitheval_una.jsonl")]
    for it in read_jsonl("data/musique_set.jsonl"):
        out += [("C1", it), ("C2", it)]
    return [(c, p, it) for p in prompts for c, it in out]


@torch.no_grad()
def evaluate(a):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(BASE)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16, device_map="cuda")
    name = "local:qwen3-1.7b"
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
        name += "+lora-" + os.path.basename(a.adapter.rstrip("/"))
    model.eval()
    done = {r["key"] for r in read_jsonl(a.out)}
    todo = []
    for c, p, it in eval_tasks(a.prompts, a.which):
        key = f"{name}|off|{c}|{p}|{it['id']}"
        if key not in done:
            msg = build(p, c, it)
            todo.append((key, c, p, it, msg, chat_ids(tok, msg)))
    print(f"{name}: {len(done)} done, {len(todo)} to run", flush=True)
    todo.sort(key=lambda x: (x[2], len(x[5])))
    t0 = time.time()
    batches, cur = [], []
    for x in todo:  # sorted by length, so a batch's last item is its longest
        if cur and (len(cur) >= a.batch or (len(cur) + 1) * (len(x[5]) + MAX_NEW[x[2]]) > a.tokens or x[2] != cur[0][2]):
            batches.append(cur)
            cur = []
        cur.append(x)
    if cur:
        batches.append(cur)
    b = 0
    for bi, batch in enumerate(batches):
        max_new = max(MAX_NEW[x[2]] for x in batch)
        L = max(len(x[5]) for x in batch)
        ids = torch.tensor([[tok.pad_token_id] * (L - len(x[5])) + x[5] for x in batch], device="cuda")
        att = (torch.arange(L, device="cuda")[None, :] >= torch.tensor([L - len(x[5]) for x in batch], device="cuda")[:, None]).long()
        gen = model.generate(input_ids=ids, attention_mask=att, max_new_tokens=max_new, do_sample=False,
                             temperature=None, top_p=None, top_k=None, pad_token_id=tok.pad_token_id)
        for x, g in zip(batch, gen[:, L:]):
            key, c, p, it, msg, _ = x
            g = g.tolist()
            n = len(g)
            while n and g[n - 1] == tok.pad_token_id:
                n -= 1
            text = tok.decode(g[:n], skip_special_tokens=True).strip()
            finished = n < len(g) or (n and g[n - 1] in (tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")))
            label, ans = parse(text)
            append_jsonl(a.out, {
                "key": key, "id": it["id"], "type": it["type"], "model": name, "thinking": "off", "condition": c,
                "prompt": p, "gold": it["answer"], "aliases": it.get("aliases") or [],
                "new_answer": (it.get("c3_edit") or {}).get("new_answer"), "decoding": "greedy", "label": label,
                "answer": ans, "msg_sha1": hashlib.sha1(msg.encode()).hexdigest(), "content": text,
                "completion_tokens": n, "finish_reason": "stop" if finished else "length", "error": None,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
        b += len(batch)
        if bi % 20 == 0:
            print(f"  {b}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
        torch.cuda.empty_cache()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--variant", choices=["c2", "all", "alldup"], required=True)
    t.add_argument("--epochs", type=int, default=2)
    t.add_argument("--lr", type=float, default=1e-4)
    t.add_argument("--accum", type=int, default=8)
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--tag", default="", help="suffix for the adapter folder")
    e = sub.add_parser("eval")
    e.add_argument("--adapter", default="")
    e.add_argument("--prompts", nargs="+", default=["P1"])
    e.add_argument("--out", default="data/runs/lora.jsonl")
    e.add_argument("--which", default="eval", choices=["eval", "train", "dup", "pdup"])
    e.add_argument("--batch", type=int, default=8)
    e.add_argument("--tokens", type=int, default=12000, help="max (prompt + new tokens) x batch size")
    a = ap.parse_args()
    train(a) if a.cmd == "train" else evaluate(a)
