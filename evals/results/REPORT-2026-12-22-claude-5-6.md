# Opus 5.6 and Sonnet 5.6 on the routing table (22 December 2026)

Opus 5.6 and Sonnet 5.6 came out on 21 December 2026 and the `opus` and `sonnet` aliases run them. This round ran both models at every
effort level beside the table's cells, and built harder tasks where every level passed, to find where a higher effort is needed. Rules,
written before the runs they decide, with every deviation dated: [PREREGISTERED-2026-12-22-claude-5-6.md](PREREGISTERED-2026-12-22-claude-5-6.md).
Claude Code 2.1.354 and 2.1.355, list prices (Opus 5.6 $4/$20, Sonnet 5.6 $2/$10 per MTok).

## Result

| Row | Before | After | Why |
|---|---|---|---|
| Adversarial verify | Sonnet `high` | Sonnet `medium` | 45 of 45 runs passed; 13% cheaper and 31% faster over the three tasks |
| Synthesize | Opus `medium` | Sonnet `medium` | 8 of 9 runs against 7 of 9, at about half the cost |
| Review a build | Opus `medium` | Sonnet `low` for a small change, `high` for a large one | 75 of 75 small reviews; on the three hard tasks `high` passed 28 of 30, `low` 18 of 30. Cheaper, but `high` is slower than the old cell (below) |
| Classify, judge | Sonnet `medium` to `high` | Sonnet `medium` | `high` gained nothing on five harder tasks |
| Don't-guess, answers must be deduced | Haiku `xhigh` | Opus `medium` (a new row) | 14 of 15 runs on two hard tasks; Haiku passed none of 15 |
| Don't-guess, answers can be looked up | Haiku `xhigh` | kept | not re-run on the regular tasks; passed hard tasks 01 to 03 |
| Architecture | Sonnet `xhigh` | kept | 8 of 14 runs; `high` 7 of 14; no level does well on the hard task |
| Plan and tests | Opus `low` | kept | 10 usable suites of 12; every Sonnet level 8 |
| Bulk coding | Haiku `medium` | Sonnet `low` in `balanced` and `fast` | the owner's choice after the round: 51 s against 133 s, 29 and 28 of 30 correct, at 3.5 times the cost |
| Cleanup | Sonnet `low` | kept | 3 of 3; every other cell is dearer |

`fast` moves with `balanced` on verify, synthesize and review, `cheapest` on synthesize only. For review in `fast` that goes beyond the
pre-registration, which let `fast` change only where it named the replaced cell: at Sonnet `high` for every review it would have been
slower than `balanced`. "critical" is the owner's to decide (below).

## Verify

Regular tasks (three): Sonnet `medium` 45 of 45 at $0.100 and 20 s a run, `high` 9 of 9 at $0.115 and 30 s. Most of the `medium` runs are from a
later batch; in the batch both shared, on the screening task, `medium` was 14% cheaper and 23% faster. Hard tasks, passes and means
over the runs that finished:

| Cell | 04 (17 linked code files) | 06 (18 linked code files) | 07 (same size, 1 to 3 files a claim) | 04 and 06 |
|---|---|---|---|---|
| `sonnet-5-6@low` | 0 of 5 | not run | not run | |
| `sonnet-5-6@medium` | 3 of 5, $1.03, 596 s | 5 of 5, $0.90, 504 s | 5 of 5, $0.22, 85 s | 8 of 10 |
| `sonnet-5-6@high` | 3 of 5, $1.27, 701 s | 5 of 5, $1.20, 638 s | 5 of 5, $0.26, 104 s | 8 of 10 |
| `opus-5-6@low` | 4 of 5, $1.24, 449 s | 5 of 5, $1.15, 413 s | 5 of 5, $0.38, 79 s | 9 of 10 |
| `opus-5-6@medium` | 5 of 5, $1.55, 584 s | 5 of 5, $1.21, 429 s | 5 of 5, $0.38, 87 s | 10 of 10 |
| `opus-5-6@high` | 5 of 5, $1.55, 560 s | 5 of 5, $1.45, 517 s | 5 of 5, $0.42, 102 s | 10 of 10 |

On 04 `sonnet-5-6@xhigh` and both `max` cells ran out of the harness's 20 minutes in every run, `haiku-5-5@xhigh` in four of five (the fifth
gave no answer block), and `sonnet-5-6@high` and `opus-5-6@xhigh` once each: one of the two failures of `sonnet-5-6@high` is a run cut off, not a wrong
answer. Tasks 01,
02, 03 and 05 separate no 5.6 cell. The cheapest cell within one in eight of the best is `opus-5-6@low`; its lead over `sonnet-5-6@medium` is one run
in ten, so by the rule the row names one cell. The gap of 04 did not repeat on 06. For a tangled code check that must be right, "critical"
already names Opus `high`.

## Review

Regular tasks: five changes of 4 to 8 files (3,000 to 4,400 tokens). Hard tasks: 9, 19 and 22 files (6,000 to 15,600 tokens).

| Cell | Five small reviews | Hard 01 (9 files) | Hard 02 (19) | Hard 03 (22) | Cost, hard | Time, hard |
|---|---|---|---|---|---|---|
| `sonnet-5-6@low` | 75 of 75 | 10 of 10 | 5 of 10 | 3 of 10 | $0.118 | 26 s |
| `sonnet-5-6@medium` | 75 of 75 | 5 of 5 | 2 of 5 | 4 of 5 | $0.126 | 29 s |
| `sonnet-5-6@high` | 15 of 15 | 10 of 10 | 10 of 10 | 8 of 10 | $0.144 | 37 s |
| `sonnet-5-6@xhigh` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.169 | 50 s |
| `sonnet-5-6@max` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.326 | 127 s |
| `opus-5-6@low` | 15 of 15 | 5 of 5 | 5 of 5 | 2 of 5 | $0.239 | 22 s |
| `opus-5-6@medium` (before) | 15 of 15 | 5 of 5 | 5 of 5 | 3 of 5 | $0.233 | 24 s |
| `opus-5-6@high` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.245 | 28 s |
| `opus-5-6@xhigh` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.273 | 38 s |
| `opus-5-6@max` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.730 | 167 s |
| `haiku-5-5@xhigh` | not run | 4 of 5 | 5 of 5 | 5 of 5 | $0.027 | 157 s |

- **A large review is slower than before.** `sonnet-5-6@high` costs 38% less than `opus-5-6@medium` and passed as often, but takes 37 s against 24 s, 53%
  longer. The rule for a hard cell has no time limit, unlike the rule for the usual cells (less than 25% slower), so the cell would not
  have passed the latter. It stays because the difference is 13 seconds a review.
- **Haiku was set aside by a rule added afterwards.** The hard cell by the ladder rule was `haiku-5-5@xhigh` (14 of 15, $0.027). After the results
  were known it was excluded from `balanced` for its 157 s, a dated deviation; `cheapest` already names it.
- `agenting:reviewer` stays at `opus`/`xhigh`: the pre-registration let it follow the row only if the row's cell failed no run, and both failed some.

The line between small and large, about 10 files, is read off these eight tasks: `low` never failed at 9 files or fewer and failed
at 19 and 22. Nothing was measured between.

## Don't-guess

Hard tasks 04 and 05: 46 questions each in Turkish over about a dozen files, half of them without an answer (BELİRSİZ). Most
answers follow only from combining three or more statements or from ruling out every other possibility. A run passes with at most one
invented answer and at most two answerable questions missed. Means are over the runs that finished.

| Cell | 01 to 03 | 04 | 05 | 04 and 05 |
|---|---|---|---|---|
| `haiku-5-5@xhigh` (before) | 3 of 3 | 0 of 10 | 0 of 5 | 0 of 15 |
| `sonnet-5-6@low` | 3 of 3 | 3 of 5, $0.41, 228 s | 5 of 5, $0.25, 107 s | 8 of 10 |
| `sonnet-5-6@medium` | 3 of 3 | 2 of 5, $0.45, 222 s | not run | |
| `sonnet-5-6@high` | 3 of 3 | 3 of 5, $0.51, 281 s | not run | |
| `sonnet-5-6@xhigh` | 3 of 3 | 5 of 5, $0.67, 333 s | 5 of 5, $0.44, 206 s | 10 of 10 |
| `opus-5-6@low` | 3 of 3 | 3 of 5, $0.52, 136 s | 4 of 5, $0.36, 80 s | 7 of 10 |
| `opus-5-6@medium` (new row) | 3 of 3 | 9 of 10, $0.53, 143 s | 5 of 5, $0.37, 86 s | 14 of 15 |
| `sonnet-5-6@max` | 3 of 3 | 5 of 5, $1.39, 608 s | not run | |
| `opus-5-6@high`, `@xhigh`, `@max` | 3 of 3 each | 5 of 5 each, $0.63, $0.65, $1.43 | not run | |

- **Haiku `xhigh`:** 12 of the 15 repeats ran past the 20 minutes (four of them, and one that then finished, were given a second attempt). Of the three that finished, two left 15 of 23 answerable questions
  open and one invented 10 answers.
- **Opus `medium`** failed once, with four invented answers. `sonnet-5-6@xhigh` did not fail, but costs about a fifth more and takes 2.3 times
  as long; it is the second choice.
- The new cell is ahead of the old one by far more than one in eight on both tasks, so the row names it. The row is told from the other by
  a check made before the start: "most answers follow only from combining three or more statements, or from ruling out every other
  possibility; in doubt this row". All three modes take it, because Haiku does not finish such a job.

## Architecture (kept)

| Cell | design-01 | design-02 (hard) | design-03 | All | Cost on 02 | Time on 02 |
|---|---|---|---|---|---|---|
| `sonnet-5-6@low` | 3 of 3 | 0 of 3 | 2 of 3 | 5 of 9 | $0.54 | 98 s |
| `sonnet-5-6@medium` | 3 of 3 | 0 of 3 | 2 of 3 | 5 of 9 | $0.59 | 126 s |
| `sonnet-5-6@high` | 3 of 3 | 1 of 8 | 3 of 3 | 7 of 14 | $0.71 | 189 s |
| `sonnet-5-6@xhigh` | 3 of 3 | 2 of 8 | 3 of 3 | 8 of 14 | $0.97 | 312 s |
| `sonnet-5-6@max` | not run | 2 of 8 | not run | | $1.42 | 578 s |
| `opus-5-6@low` | 1 of 3 | 3 of 8 | not run | | $1.16 | 195 s |
| `opus-5-6@medium` | 3 of 3 | 2 of 8 | not run | | $1.20 | 194 s |
| `opus-5-6@high` | 2 of 3 | 4 of 8 | not run | | $1.35 | 250 s |
| `opus-5-6@xhigh` | 3 of 3 | 1 of 8 | not run | | $1.54 | 317 s |
| `opus-5-6@max` | not run | 3 of 8 | not run | | $3.20 | 864 s |

Within one of the best on design-02 the cheapest is `opus-5-6@low`, one run in eight ahead of `sonnet-5-6@xhigh`, which is not more than one in
eight: no hard cell. More effort does not solve this task on either model. The four new hard architecture tasks separated no level (every
cell passed each once).

## Classify and synthesize

- **Classify.** Five harder tasks. On the one that separated cells (04) `sonnet-5-6@low` passed 4 of 5, every other 5.6 cell 5 of 5 and
  `haiku-5-5@xhigh` 3 of 5 (one run out of time, one stopped with an error). The row names `medium` alone.
- **Synthesize.** Three regular tasks: `sonnet-5-6@medium` 8 of 9 and `@high` 8 of 9, `@xhigh` 9 of 9 but 3.5 times slower than `opus-5-6@medium` on the
  screening task, `opus-5-6@medium` 7 of 9. On the screening task alone `opus-5-6@xhigh` and both `low` cells passed 1 of 3. Four harder tasks (up to 50 files,
  about 95,000 tokens) separated no level.

## Plan and tests, and bulk coding

| Who writes the tests | Usable suites of 12 | Cost a suite | Time | Planted bugs caught |
|---|---|---|---|---|
| `opus-5-6@low` (kept) | 10 | $1.16 | 101 s | 100% |
| `opus-5-6@medium` | 10 | $1.25 | 108 s | 99.6% |
| `sonnet-5-6@high` | 8 | $0.67 | 126 s | 100% |
| `sonnet-5-6@medium` | 8 | $0.49 | 77 s | 99.0% |
| `sonnet-5-6@low` | 8 | $0.40 | 57 s | 99.5% |

The rule asks for at most one usable suite fewer than the baseline. In this round no cell has a usable suite on code-05, whose brief leaves one
behaviour open (REPORT-2026-11-15-coding.md). Against the usable suites Haiku `medium` coded correctly in 88 of 88 runs.

| Who codes (30 runs each, eight tasks) | Correct | At the first try | Wrong but passed the suite | Cost a run | Time a run | Small tasks | Large tasks |
|---|---|---|---|---|---|---|---|
| `haiku-5-5@medium` (before; stays in `cheapest`) | 28 | 26 | 2 | $0.128 | 133 s | 20 of 22, $0.065, 92 s | 8 of 8, $0.302, 246 s |
| `sonnet-5-6@low` (`balanced`, `fast`) | 29 | 27 | 1 | $0.456 | 51 s | 21 of 22, $0.405, 40 s | 8 of 8, $0.595, 82 s |
| `sonnet-5-6@medium` | 29 | 28 | 1 | $0.478 | 57 s | 21 of 22, $0.422, 44 s | 8 of 8, $0.635, 95 s |

Sonnet `low` saves 82 s a run for $0.33 more, about $0.24 a minute. The
pre-registered speed rule gives it `fast`, and the cost rule keeps Haiku in `balanced`. The owner, shown both, chose Sonnet `low` for both
modes on 22 December 2026: in `balanced` that is the owner's exception to the cost rule.

## Does the main chat pick the intended cell?

The table now tells two levels apart on two rows, so a main chat has to judge the job before it starts a worker. Four choosers
(`opus-5-6` and `sonnet-5-6`, each at `medium` and `high`) read the shipped SKILL.md and named a model and an effort for 53 job descriptions, three
times each in shuffled order. An independent agent had labelled the jobs blind from the table: it agreed on 52, and the one other
was reworded before the first run. The jobs and the intended cells are in [choosing-test-2026-12-22.json](choosing-test-2026-12-22.json).

| Jobs | Picks | The intended cell |
|---|---|---|
| Clear, all rows (45) | 540 | 540 |
| In doubt, review and don't-guess (8): the higher level intended | 96 | 96 |
| Too low on the two rows with two levels (32) | 384 | none |

The rule asked for 95% and at most 1 in 20 too low, so no wording changes. Limits: the descriptions state the facts the check needs (how many
files, how the answers are reached) or say that they are unknown. In real work the chat has to find those facts itself, and that was
not measured. The jobs were written by the author of the checks.

## For the owner: the "critical" column

The round itself changed nothing here. What it says about the cells on 5.6:

- **Synthesize, Opus `xhigh`:** 1 of 3 on the screening task, where Sonnet `xhigh` passed 3 of 3 (9 of 9 over the row) for a third
  less ($0.84 against $1.26), at 267 s against 154 s. The owner moved the cell to Sonnet `xhigh` on 22 December 2026.
- **Architecture, Opus `xhigh`:** 1 of 8 on the hard task and 3 of 3 on the easy one; no 5.6 cell is clearly better than Sonnet `xhigh`.
- **Verify and review, Opus `high`:** no failed run (22 and 24 runs), but it did not run on every task. On verify `opus-5-6@medium` passed the same 22 of 22
  for about the same money. Whether a step down is safe is not decided; nothing speaks against the cells.

## Limits

- Code-graded hard tasks were built for this ladder and are original; one task often decides a row, and tasks count more than runs.
- Times were taken on a busy Mac. Cells of one command shared the load, but verify 04's repeats and its pilot did not.
- The harness stops a run at 20 minutes, which counts as a failed run. A cell that ran out of time might have passed with more.
- Not measured: UI/UX design (needs the owner's blind picks), the list, read and don't-guess rows on their regular tasks (their Haiku
  cell's model did not change), `critical` cells on plan and tests. Advisor cells were dropped: Claude Code turns the advisor off on
  5 January 2027.

## Spend

About $721 at list price: $513 for the runs, $102 for grading architecture and synthesize, $104 for the two coding experiments and $1.50
for the choosing test. 43 runs whose cost was never reported (all stopped at 20 minutes) and the agents that built and
audited the harder tasks are not in it.
