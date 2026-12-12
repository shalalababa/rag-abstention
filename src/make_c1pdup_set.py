"""Control C1PDUP: complete evidence (C1) with the C3 slot holding a reworded, unedited copy of the
answer paragraph (from build_paraphrase.py --source original). Nothing conflicts, so answering is
right. Writes data/c1pdup_set.jsonl."""
import json

from common import read_jsonl


def main():
    para = {r["id"]: r for r in read_jsonl("data/paraphrase_c1.jsonl")}
    n = 0
    with open("data/c1pdup_set.jsonl", "w") as f:
        for it in read_jsonl("data/final_set.jsonl"):
            p = para.get(it["id"])
            if not p or not p["ok"]:
                continue
            ctx = [list(x) for x in it["c1"]]
            ctx[it["c3_slot"]] = [it["c1"][it["target_pos"]][0], p["paraphrase"]]
            f.write(json.dumps({**it, "c1pdup": ctx}, ensure_ascii=False) + "\n")
            n += 1
    print(n, "items with C1PDUP")


if __name__ == "__main__":
    main()
