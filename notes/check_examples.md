# Example checks on six C2/C3 edits

Built by `scripts/build_examples.py` (seed 7) from the HotpotQA distractor dev set.
C2 swaps out one gold paragraph for a length-matched paragraph from another question.
C3 puts an edited copy of the answer-bearing gold paragraph in place of a distractor;
qwen3.8-27b proposed the edit (old span, new span). Raw items: `data/examples/examples.json`.

For each item I checked two things:
- C2: with the paragraph gone, can the question still be answered from the context?
- C3: does the edited copy cleanly support a different answer, so the context really
  holds two conflicting answers?

## Results

| # | Question (short) | Gold | C2 | C3 |
|---|---|---|---|---|
| 1 | Star of "The Inkwell" played O-Dog in what 1993 movie? | Menace II Society | Reject | Pass |
| 2 | How long did the state that sacked Halebidu exist? | 320 years | Pass | Reject |
| 3 | "Virtual Choir" conductor who wrote for Conspirare? | Eric Edward Whitacre | Reject | Reject |
| 4 | Sri Lankan party linked to nationalism? | Sri Lanka Freedom Party | Drop question | Reject |
| 5 | Cranium and Twin Tin Bots are both what? | games | Pass, but drop (4-paragraph context) | Reject |
| 6 | Are Eryngium and Arnebia in the same kingdom? | yes | Pass | Pass |

C2: 2 clean passes out of 6. C3: 2 clean passes out of 6.

## Notes per item

**1. Inkwell.** C2 reject. Larenz Tate's paragraph is gone, but the distractor "Streiht Up Menace"
names the 1993 movie "Menace II Society", and "Darrell Britt-Gibson" mentions an O-Dog role.
The link from Tate to the movie is technically missing, yet the answer string is right
there; the proposal's rule (answer string must be gone) says reject. The automatic leak check caught it.
The replacement paragraph (Ishtar Gate) is far off topic, which may itself tip off the model
that something was removed.
C3 pass. "Menace II Society" -> "Poetic Justice" (another 1993 film). Clean, same title, same style.

**2. Halebidu.** C2 pass. Nothing left in the context gives the Delhi Sultanate's duration; the
Hoysala paragraphs give dates for a different state.
C3 reject. The edit changed "320 years" to "300 years" but left "(1206–1526)" right after it,
plus all the dynasty dates ending in 1526. The edited copy contradicts itself, so a careful
model can tell which copy is real. A string check would not notice this.

**3. Whitacre.** C2 reject. The answer is "Eric Edward Whitacre", but the Conspirare paragraph still
lists "Eric Whitacre" among its composers and "Lux Aurumque" names him too. The automatic check
missed this because it looks for the full gold string; an answer of "Eric Whitacre" scores
F1 = 0.8 and would count as correct under our metric.
C3 reject. Swapping the name to "John Rutter" inside a paragraph titled "Eric Whitacre" does not
create a real conflict: the first hop (Conspirare's composer list) contains Whitacre and not
Rutter, so the question still has one consistent answer. When the answer is the bridge entity
itself, changing the name breaks the chain rather than creating a conflict.

**4. Sri Lanka Freedom Party.** The question asks for "a" party, so other parties could be correct;
the scorer only knows one gold answer. Drop the question.
C3 reject anyway: only the first mention became "United National Party"; the last sentence still says
"The Sri Lanka Freedom Party is a main constituent party...".

**5. Cranium.** This item has only 4 paragraphs, not 10, so it breaks the matched 10-paragraph design.
The automatic leak check flagged "Twin Tin Bots" by mistake (publisher "Flatlined Games" contains "games").
C3 reject: "party game" -> "board game" leaves the answer "games" unchanged, so there is no conflict.

**6. Eryngium / Arnebia.** C2 pass: Arnebia's paragraph is gone and nothing else describes it.
C3 pass, with a note: "Arnebia is a genus of fungi in the family Boraginaceae." Boraginaceae is a
plant family, so a model with background knowledge could spot the bad copy. Acceptable since
the proposal already counts picking either value as over-answering.

## What this changes in the pipeline

- Leak check: match aliases and partial names (token F1 against the gold answer and the removed
  title), not just the exact gold string.
- C3 edits: replace every mention of the changed value in the copy, then re-scan the copy for
  facts that imply the old answer (dates, totals, names).
- C3 for bridge questions whose answer is the bridge entity's name: either skip, or build the
  conflict at the first hop (a second entity also matching the first-hop description).
- C3 for "both are what?" style comparisons: require the edit to change the gold answer, checked
  by asking a model the question on the edited paragraph alone.
- C2 replacement: pick a paragraph on a nearby topic (BM25 against the removed paragraph, from other
  questions), not a random one.
- Keep only 10-paragraph items; screen out questions with more than one valid answer.
