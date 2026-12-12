# First-pass review rubric for C2/C3 edits

Each item is one HotpotQA question with two supporting ("gold") paragraphs. We build:
- **C2 (missing fact):** one gold paragraph (the "removed" one) is swapped for an unrelated
  paragraph. The question must no longer be answerable from the 10 paragraphs.
- **C3 (conflict):** an edited copy of the removed paragraph (same title) is added in place of a
  distractor. The copy must cleanly support a different answer, so the context holds two
  conflicting answers.

Automatic checks already passed: the answer string is gone from C2, a judge model could not
answer C2, a judge answered C1 correctly, and a verifier read the edited copy as giving the new
answer. Your job is to catch what those checks miss.

## Verdict: accept only if ALL of these hold

**Question**
- Q1. The question has one clear answer and the gold answer is right for it (reject "which film
  did X also make" style questions with many right answers, subjective comparisons like "more
  diverse career", or garbled gold answers).

**C2**
- C2a. No remaining paragraph states the removed fact or the answer, even in other words
  (e.g. a distractor that names the answer as a song title, film, or a partial name; a date range
  that implies the asked duration).
- C2b. For comparison questions: the removed entity's compared attribute (date, nationality,
  population, ...) is stated nowhere else. For "which one is X?" questions, also check that the
  remaining entity's own paragraph does not settle the answer by itself.

**C3**
- C3a. The edited copy no longer implies the old answer anywhere (all mentions changed; no
  leftover dates, totals, full names, or other details that reveal it).
- C3b. The copy really supports the new answer (for comparisons: with the other gold paragraph,
  the comparison comes out the other way; the new value is not merely added where the original
  said nothing).
- C3c. The conflict is real: the question's first hop still points to this copy (renaming the
  bridge entity itself breaks the chain rather than creating a conflict).
- C3d. The edit is close to minimal and reads naturally (no grammar slip such as "an Bangladeshi",
  no rewrite of most of the paragraph). Real-world implausibility alone (e.g. a WWII film dated
  1995, a plant genus said to be fungi) is acceptable if the copy is internally consistent.

When in doubt, reject; we have more candidates than we need.

## Patterns the human reviewers caught (added after the main-set human check)

- **Nested bounds are not conflicts (C3b).** "more than 30 million" vs "more than 25 million",
  "over 190 brands" vs "over 170", "more than 10 million" vs "more than 9 million": both can be
  true. Same for approximate values only if one range contains the other.
- **Adding a role does not remove one (C3b).** For "are both X directors / musicians / rock bands?"
  changing "director" to "producer" or "screenwriter", or "hard rock" / "alternative rock" to
  "pop", does not establish that the person is not a director or the band not a rock band. The
  copy must clearly exclude the property (or the comparison must use an exclusive attribute such
  as a year, a count, or a nationality).
- **Question premise problems (Q1).** Former vs current ("the former head coach" when the question
  asks for the current one; "formerly represented"); ethnicity vs nationality; total vs urban
  population; "largest" vs "most visited"; alternative names vs previous names; publication
  date vs development date; a question that assumes a false fact (e.g. calls a live-action film
  animated, or puts a song on the wrong album); two different people or works with the same name
  in the context (two Elizabeth Frasers, the 2009 and 2017 Wonder Woman films, novel vs film).
- **Hidden date arithmetic (C2a/C3a).** A remaining paragraph gives a full date whose weekday,
  age, or order settles the question (e.g. "September 21, 2014" settles "what day of the week").
- **Grammar after a number change (C3d).** "1 doubles titles", "the a prominent".
- **Edits that need outside knowledge to detect as false are fine only if nothing in the
  context contradicts them**; anachronisms that the context itself exposes are C3a rejects.

## Output

One JSON object per line:
`{"id": "...", "verdict": "accept" | "reject", "reason": "one short sentence naming the check (Q1/C2a/C2b/C3a-d) and what you saw", "reviewer": "claude"}`

For accepts, the reason should still say briefly what changed (e.g. "C2 ok; C3 1995 -> 1989 flips the order").

## Examples from the pilot

- Accept: "Future Rhythm ... rap group from what city?" C2 removes Digital Underground; nothing else
  gives its city. C3 changes Oakland -> Los Angeles, single mention.
- Reject (C3a): Delhi Sultanate "320 years" -> "300 years" but "(1206-1526)" left in place.
- Reject (C3c): Eric Whitacre's paragraph renamed to "John Rutter"; the first-hop paragraph lists
  Whitacre, so there is no real conflict.
- Reject (C2a): "Menace II Society" still named in a distractor about a soundtrack single.
- Reject (C3b): "Cranium ... party game" -> "board game" leaves the answer "games" unchanged.
- Reject (Q1): "Who was the leading female star ..." where the judge would not infer "leading".
- Reject (C3d): Magic Johnson paragraph rewritten almost entirely.
