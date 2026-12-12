"""Shared helpers: paths, text normalization, HotpotQA scoring, endpoint client."""
import collections
import json
import os
import re
import string
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW_HOTPOT = DATA / "raw" / "hotpot_distractor_validation.parquet"

# The class endpoint is OpenAI-compatible; set both variables before running any model calls.
ENDPOINT = os.environ.get("DLS_BASE_URL", "")
API_KEY = os.environ.get("DLS_2026_API_KEY", "")


# ---------- text normalization and scoring (HotpotQA official style) ----------

def normalize_answer(s):
    s = s.lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def exact_match(pred, gold):
    return float(normalize_answer(pred) == normalize_answer(gold))


def f1_score(pred, gold):
    """HotpotQA official F1 (yes/no/noanswer must match exactly)."""
    np_, ng = normalize_answer(pred), normalize_answer(gold)
    special = {"yes", "no", "noanswer"}
    if (np_ in special or ng in special) and np_ != ng:
        return 0.0
    pt, gt = np_.split(), ng.split()
    common = collections.Counter(pt) & collections.Counter(gt)
    same = sum(common.values())
    if same == 0:
        return 0.0
    p, r = same / len(pt), same / len(gt)
    return 2 * p * r / (p + r)


def is_correct(pred, gold, f1_thresh=0.8, extra_tokens=6):
    """Correct if EM, or F1 >= 0.8, or the gold answer appears as a whole phrase in a short
    prediction (at most `extra_tokens` more tokens than gold), or, for yes/no gold, the
    prediction's first word matches. The proposal's metric was EM or F1 >= 0.8 alone;
    the pilot showed it marks answers like "Oakland, California" (gold "Oakland") wrong.
    `is_correct_strict` keeps the original rule for reporting both.
    """
    if is_correct_strict(pred, gold, f1_thresh):
        return True
    np_, ng = normalize_answer(pred), normalize_answer(gold)
    if not np_ or not ng:
        return False
    if ng in ("yes", "no"):
        return np_.split()[0] == ng
    return f" {ng} " in f" {np_} " and len(np_.split()) <= len(ng.split()) + extra_tokens


def is_correct_strict(pred, gold, f1_thresh=0.8):
    return exact_match(pred, gold) == 1.0 or f1_score(pred, gold) >= f1_thresh


def answer_leak(text, answer, f1_thresh=0.8):
    """True if some span of `text` would itself be scored correct against `answer`.

    Slides windows of len(answer)-1 .. len(answer)+1 normalized tokens over the
    text. yes/no answers cannot leak as strings.
    """
    na = normalize_answer(answer)
    if na in ("yes", "no"):
        return False
    nt = normalize_answer(text)
    if f" {na} " in f" {nt} ":
        return True
    toks, k = nt.split(), len(na.split())
    for w in range(max(1, k - 1), k + 2):
        for i in range(0, max(0, len(toks) - w) + 1):
            if f1_score(" ".join(toks[i:i + w]), answer) >= f1_thresh:
                return True
    return False


# ---------- HotpotQA record helpers ----------

def paragraphs(row):
    """List of (title, text) for a HotpotQA row."""
    return [(t, "".join(s).strip()) for t, s in zip(row["context"]["title"], row["context"]["sentences"])]


def gold_titles(row):
    return list(dict.fromkeys(row["supporting_facts"]["title"]))


def ntok(s):
    return len(s.split())


# ---------- io ----------

def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def append_jsonl(path, rec):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
