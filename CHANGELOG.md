# Changelog

Related: [SKILL.md](skills/careerwright/SKILL.md), [RESEARCH.md](RESEARCH.md), [LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md).

## 0.4.0 (2026-12-31)
- New `cr.py offer OFFERS.json`: job offers side by side as a yearly mean, with cash, bonus and stock in columns of their own and the grant paid out by its vesting schedule. It says when an offer leads only through its stock and at what value of the stock the two are level, how much salary the other one would need, and what each offer leaves open (vesting, repayment of the signing bonus, strike price, deadline, writing); a deadline that has passed is said. An hourly rate as salary and a bonus of 10 or 0.1 (for 10%) are refused. references/offer.md: before you compare, what to ask for, the risk, declining. Reason: `offer` was a stage with a follow-up date and no help at all. [R-20261231-1](RESEARCH.md).
- `track due` lists a closed entry that has a date of its own. `track move 1 --stage rejected --follow-up 2027-06-30` promised a reminder that never came. A date that is none is refused, and one that is in the file already is named; it had made every `due` stop with an error. `track add --follow-up` keeps the date (it was ignored).
- `score` notes a late start: more than half of the answer goes by before the person does something. It counts any "I" + verb of doing as an action (before, 17 fixed verbs), and a number near the end as a result, unless the sentence only tells a step ("I ran 12 tests"); before, a digit anywhere beside words such as "which" would do. On 263 sample answers from 40 public repositories a stated result was seen in 167 of 178 (before, 99); with the result cut off, 60 of 263 still pass (before, 53), so a point for the result is a hint and not a proof. In a sample of 117 the action was seen in 110 (before, 30). Older lines in `practice.jsonl` keep their scores, so `weak` mixes both for a while.

## 0.3.1 (2026-12-30)
- `score --log` puts in the missing end of the last line in `practice.jsonl`. Without it two answers became one line that `weak` left out in silence; now `weak` says how many lines it cannot read. A log or tracker that is not UTF-8 is named and left as it is, and a byte order mark is read. Found with testwright's `badfile`.

## 0.3.0 (2026-12-23)
- `cr.py score --type failure` and `--type tradeoff` note an answer that never looks back. Both questions ask for it ("what did you change afterwards", "would you choose the same again"), and an answer that skipped that half scored 4 of 4. The score itself does not change; `--json` gains `reflection`. Reason: [R-20261221-2](RESEARCH.md).
- Interview prep asks whether AI tools are allowed, and says what to practise for either answer. Reason: [R-20261221-1](RESEARCH.md).

## 0.2.0 (2026-12-03)
- Mock interviews now remember weak spots. `cr.py score --log [--type T] [--app ID]` appends the STAR part scores to `CAREERWRIGHT_HOME/practice.jsonl`, `cr.py weak [--last N]` ranks STAR parts and question types by lowest mean score, and `cr.py interview --focus-weak` puts the weakest logged type first. Reason: practice left no trace, so each mock interview started blind. Idea from the Apache-2.0 awesome-llm-apps ADK career coach (store facts about the person, read them back before acting), written fresh with no LLM. Bad log rows are skipped, `--last` must be 1 or more, and unknown types get a stderr note. 15 tests.

## 0.1.0 (2026-11-25)
- First version: hub skill (tailor, cover letter, tracker, interview prep), references for letters and prep notes, `cr.py` (keywords, lint, render, track, interview, score) with 12 tests. An eval found a tailored resume could carry its own gaps list and fake full keyword coverage; the skill now keeps gaps in the reply.
