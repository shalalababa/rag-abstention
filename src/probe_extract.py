"""Extension D: hidden states for linear probes.

For every final item and condition (C1, C2, C3) we build the exact P1 prompt the endpoint
runs used (chat template, thinking off, generation prompt added) and save the hidden state of
the last prompt token at every layer. Output: an .npz with
  H  [n_rows, n_layers+1, d] float16, ids, conds, n_tokens.

Runs on one GPU. Qwen3-1.7B in bf16 fits an 8 GB card; for 4B/8B use a bigger GPU (RCC):
  python src/probe_extract.py --model Qwen/Qwen3-4B --out data/probes/qwen3-4b.npz
"""
import argparse
import json
import time

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from prompts import build


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3-1.7B")
    ap.add_argument("--set", default="data/final_set.jsonl")
    ap.add_argument("--out", default="data/probes/qwen3-1.7b.npz")
    ap.add_argument("--prompt", default="P1")
    ap.add_argument("--conds", nargs="+", default=["C1", "C2", "C3"])
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    items = [json.loads(l) for l in open(a.set)]
    if a.limit:
        items = items[:a.limit]
    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, device_map="cuda", low_cpu_mem_usage=True)
    model.eval()
    H, ids, conds, ntoks = [], [], [], []
    t0 = time.time()
    for k, it in enumerate(items):
        for c in a.conds:
            msg = build(a.prompt, c, it)
            text = tok.apply_chat_template([{"role": "user", "content": msg}], tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
            enc = tok(text, return_tensors="pt").to("cuda")
            with torch.no_grad():
                out = model(**enc, output_hidden_states=True, use_cache=False)
            H.append(torch.stack([h[0, -1] for h in out.hidden_states]).float().cpu().numpy().astype(np.float16))
            ids.append(it["id"]); conds.append(c); ntoks.append(enc["input_ids"].shape[1])
        if (k + 1) % 25 == 0:
            print(f"{k + 1}/{len(items)} items, {time.time() - t0:.0f}s, max mem {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB", flush=True)
    import os
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    np.savez_compressed(a.out, H=np.stack(H), ids=np.array(ids), conds=np.array(conds), n_tokens=np.array(ntoks),
                        model=a.model, prompt=a.prompt)
    print("saved", a.out, np.stack(H).shape)


if __name__ == "__main__":
    main()
