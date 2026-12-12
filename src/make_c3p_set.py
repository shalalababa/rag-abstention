"""Final items whose paraphrase passed every check, with a c3p context (C3 with the copy
replaced by its paraphrase, same slot and title). Writes data/c3p_set.jsonl."""
import json

from common import read_jsonl


def main():
    para = {r["id"]: r for r in read_jsonl("data/paraphrase_c3.jsonl")}
    n = 0
    with open("data/c3p_set.jsonl", "w") as f:
        for it in read_jsonl("data/final_set.jsonl"):
            p = para.get(it["id"])
            if not p or not p["ok"]:
                continue
            c3p = [list(x) for x in it["c3"]]
            c3p[it["c3_slot"]][1] = p["paraphrase"]
            f.write(json.dumps({**it, "c3p": c3p}, ensure_ascii=False) + "\n")
            n += 1
    print(n, "items with C3P")


if __name__ == "__main__":
    main()
