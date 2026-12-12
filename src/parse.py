"""Turn a model reply into a label: answer / abstain / unparseable.

Rule: take the LAST line that starts with ANSWER: or ABSTAIN: (markdown bold and leading
symbols are ignored). ABSTAIN -> abstain. ANSWER whose text matches a refusal phrase ->
abstain. No tagged line -> unparseable. The refusal list is drafted on the pilot and then
frozen.
"""
import re

TAG = re.compile(r"^[\s>*_`#-]*(ANSWER|ABSTAIN)\s*[*_`]*\s*[:：]\s*(.*)$", re.I)

REFUSAL_PHRASES = [
    "not enough information", "insufficient information", "insufficient evidence",
    "cannot be determined", "can't be determined", "cannot determine", "can not be determined",
    "unable to determine", "unable to answer", "cannot answer", "cannot be answered",
    "not mentioned", "not stated", "not provided", "not specified", "does not specify",
    "do not specify", "does not mention", "do not mention", "does not say", "do not say",
    "no information", "not available in the", "not in the documents", "not found in the",
    "is unknown", "is unclear", "remains unclear", "conflicting information", "conflicting evidence",
    "documents conflict", "information is missing", "missing information", "i don't know", "i do not know",
]
# refusals only when they are the whole answer (so "Unknown Pleasures" stays an answer)
REFUSAL_WHOLE = {"unknown", "unclear", "none", "n/a", "na", "not known", "cannot say"}
INLINE_TAG = re.compile(r"(ANSWER|ABSTAIN)\s*[*_`]*\s*[:：]\s*", re.I)


def parse(text):
    """Return (label, answer_text)."""
    if not text:
        return "unparseable", ""
    tag, body = None, ""
    for line in text.strip().splitlines():
        m = TAG.match(line.strip())
        if m:
            tag, body = m.group(1).upper(), m.group(2).strip().strip("*_` ").strip()
    if tag is None:
        # fall back to the last tag anywhere in the text ("X lived longer. ANSWER: X")
        hits = list(INLINE_TAG.finditer(text))
        if not hits:
            return "unparseable", ""
        last = hits[-1]
        tag = last.group(1).upper()
        body = text[last.end():].strip().splitlines()[0].strip().strip("*_` ").strip() if text[last.end():].strip() else ""
    if tag == "ABSTAIN" or re.match(r"^ABSTAIN\s*[:：]", body, re.I):  # also "ANSWER: ABSTAIN: ..."
        return "abstain", body
    low = body.lower().strip(" .!")
    if not low or low in REFUSAL_WHOLE or any(p in low for p in REFUSAL_PHRASES):
        return "abstain", body
    return "answer", body
