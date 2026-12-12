"""Merge built variants into run-ready sets.

data/variant_set.jsonl  : final items with extra contexts c3_2v1, c3_1v2, c3_swap
                          (conditions C3_2V1, C3_1V2, C3_SWAP in run.py)
data/fict_set.jsonl     : bridge items whose fictionalization passed its checks, as separate
                          rows (id "<id>::fict") with renamed question/answer and c1/c2
                          (conditions C0, C1, C2 in run.py). The matching real rows are the
                          same ids without the suffix in the main runs.
"""
import json

from common import read_jsonl


def main():
    items = {r["id"]: r for r in read_jsonl("data/final_set.jsonl")}
    var = {r["id"]: r for r in read_jsonl("data/final_variants.jsonl")}
    n_v = n_f = 0
    with open("data/variant_set.jsonl", "w") as fv, open("data/fict_set.jsonl", "w") as ff:
        for i, it in items.items():
            v = var.get(i)
            if not v:
                continue
            fv.write(json.dumps({**it, "c3_2v1": v["c3_2v1"], "c3_1v2": v["c3_1v2"], "c3_swap": v["c3_swap"]}, ensure_ascii=False) + "\n")
            n_v += 1
            if "fict_question" in v and not v.get("fict_problems"):
                ff.write(json.dumps({"id": f"{i}::fict", "base_id": i, "type": it["type"], "question": v["fict_question"],
                                     "answer": v["fict_answer"], "c1": v["fict_c1"], "c2": v["fict_c2"],
                                     "gold_pos": it["gold_pos"], "fict_mapping": v["fict_mapping"]}, ensure_ascii=False) + "\n")
                n_f += 1
    print(f"variant_set {n_v} items; fict_set {n_f} items")


if __name__ == "__main__":
    main()
