# The `balanced` re-check with Opus Low and Medium: report, 2026-12-17

Rules: [`PREREGISTERED-2026-12-16-balanced-recheck.md`](PREREGISTERED-2026-12-16-balanced-recheck.md), committed before
any run; three later deviations are dated in it. Record: the lines of `runs.jsonl` and `scores.jsonl` with
`harness_version` `recheck-2026-12-16`, the lines of `code-runs.jsonl` with that `round_tag`, and the owner's blind
picks (private). Every cost is a list price.

**Status: all eight rows are decided.** The round cost $151.44 of the $250 cap.

## 1. Outcome

Three rows move to Opus 5.5 at `medium` and one to Opus 5.5 at `low`. Four keep their Sonnet cell.

| Row | Old `balanced` cell | New cell | Why |
|---|---|---|---|
| Synthesize | `opus`/`xhigh` | `opus`/`medium` | the rule: 43% cheaper, 77% faster, 9 of 9 runs passed |
| UI/UX design | `opus`/`xhigh` | `opus`/`medium` | the rule as changed before the picks were read: preferred in 13 of 24 blind pairs (10 needed) |
| Review a build | `sonnet`/`high` | `opus`/`medium` | the owner's exception: 58% dearer, 15 of 15 runs passed; the old cell failed 1 of 9 |
| Architecture decision | `sonnet`/`xhigh` | no change | Opus `medium` failed 2 of 6 confirmation runs |
| Mechanical cleanup | `sonnet`/`low` | no change | Opus cost 64% (`low`) and 107% (`medium`) more |
| Classify, judge | `sonnet`/`medium` | no change | Opus cost 139% and 91% more |
| Adversarial verify | `sonnet`/`high` | no change | Opus cost 61% and 68% more |
| Plan and tests | `opus`/`high` | `opus`/`low` | the rule and two extra checks: 57% cheaper, 67% faster, as many usable suites, its tests catch as many planted bugs |

By the owner's decision of 17 December, `cheapest` and `fast` also take `opus`/`medium` on synthesize (until now
`opus`/`high`) and UI/UX design (until now `opus`/`xhigh`). "critical" does not change on any row.

## 2. The six evalkit rows

Means per run over the screening runs. The old cell was run again beside the candidates.

| Row | Cell | Runs failed | Cost | Time |
|---|---|---|---|---|
| cleanup | `sonnet-5-5@low` | 0 of 3 | $0.124 | 42 s |
| | `opus-5-5@low` | 0 of 3 | $0.203 | 59 s |
| | `opus-5-5@medium` | 0 of 3 | $0.257 | 82 s |
| classify | `sonnet-5-5@medium` | 0 of 3 | $0.036 | 10 s |
| | `opus-5-5@low` | 0 of 3 | $0.086 | 14 s |
| | `opus-5-5@medium` | 0 of 3 | $0.069 | 19 s |
| adversarial-verify | `sonnet-5-5@high` | 0 of 3 | $0.099 | 24 s |
| | `opus-5-5@low` | 0 of 3 | $0.161 | 17 s |
| | `opus-5-5@medium` | 0 of 3 | $0.167 | 22 s |
| review | `sonnet-5-5@high` | 1 of 9 | $0.056 | 13 s |
| | `opus-5-5@low` | 1 of 9 | $0.062 | 10 s |
| | `opus-5-5@medium` | 0 of 9 | $0.088 | 15 s |
| design-decision | `sonnet-5-5@xhigh` | 0 of 3 | $1.098 | 423 s |
| | `opus-5-5@low` | 1 of 3 | $0.904 | 110 s |
| | `opus-5-5@medium` | 0 of 3 | $1.327 | 214 s |
| synthesize | `opus-5-5@xhigh` | 0 of 3 | $1.938 | 431 s |
| | `opus-5-5@low` | 1 of 3 | $0.970 | 52 s |
| | `opus-5-5@medium` | 0 of 3 | $1.100 | 101 s |

Confirmation runs of `opus-5-5@medium`, two unseen tasks, three runs each: synthesize 6 of 6 passed, review 6 of 6,
design-decision 4 of 6.

**Review.** By the rule alone the row would have kept its cell: the old cell failed its row, and Opus `medium` is
dearer than the rule allows. The owner accepted the price (about 3 cents a review) on the condition that every
confirmation run passed.

**Architecture.** The owner would have accepted 21% more cost for half the time, on the same condition. Both failed
runs are on `design-02`. Every model fails often on that task: in the stored runs Sonnet `xhigh` passed 5 of 12 and
Opus `xhigh` 2 of 12, and here Opus `medium` passed 1 of 3. The round does not show that Opus `medium` is worse at
architecture; it did not earn its higher price.

## 3. UI/UX design

Four briefs, six designs a cell and brief, one builder for every page; the owner judged 24 pairs blind.

| | `opus-5-5@medium` | `opus-5-5@xhigh` |
|---|---|---|
| Preferred page | 13 of 24 (7 of 12, then 6 of 12) | 11 of 24 |
| Checklist score, block 1 | 0.844 | 0.875 |
| Cost a page, design and build | $0.66 | $0.96 |
| Time a page, design and build | 201 s | 338 s |

The left page was chosen 12 of 24 times, so there is no sign of a side bias. The pass mark was changed from "clearly
better" to "about as good" (10 of 24) before any pick was read, because the old one had been set for a dearer
candidate. 13 of 24 means "about as good", not "better".

## 4. Plan and tests

Two suites a cell and task, six tasks.

| Cell | Usable suites | Cost a suite | Time | Correct code rejected |
|---|---|---|---|---|
| `opus-5-5@high` (old cell) | 10 of 12 | $1.13 | 165 s | 8% |
| `opus-5-5@medium` | 9 of 12 | $0.90 | 116 s | 9% |
| `opus-5-5@low` | 10 of 12 | $0.49 | 55 s | 0% |

These numbers alone name `low`. They say too little about what its tests catch (2 pairs), so two checks were fixed
before their runs. `low` passes both.

**Check 1, planted bugs (no model call).** 145 small single-point changes were made in the correct code; 117 of them
count, because the task's hidden tests reject them. Share caught, mean over the usable suites:

| Task | Bugs that count | `high` | `low` | `medium` |
|---|---|---|---|---|
| code-01 | 11 | 100% | 100% | 100% |
| code-02 | 15 | 100% | 100% | 93.3% |
| code-03 | 25 | 96.0% | 98.0% | no usable suite |
| code-04 | 26 | 100% | 100% | 100% |
| code-05 | 13 | 100% | 100% | 100% |
| code-06 | 27 | 100% | 100% | 100% |
| **Mean over tasks** | 117 | 99.3% | 99.7% | 98.7% (five tasks; `high` on those: 100%) |

Pass mark: at most 10 points below `high`. `low` is 0.3 points above it.

**Check 2, coding.** `haiku-5-5@medium` coded against every usable suite, two runs a suite: 20 of 20 correct with
`high`'s suites, 20 of 20 with `low`'s, 18 of 18 with `medium`'s. No wrong code passed a suite. $1.54 in all.

**What this shows and what it does not.** Both checks sit near 100% for every writer. They show that `low`'s tests are
not clearly worse on these six tasks; they do not rank the writers, and small planted bugs are easier to catch than a
misread requirement. Two of `low`'s twelve suites were not usable, as with `high`: a suite must still be run against
the code before anyone trusts it.

"critical" keeps `opus`/`high`. `fast` and `cheapest` keep `sonnet`/`high`, which was not run in this round; its stored
cost, $0.48 a suite, is about `low`'s.

## 5. Was there a hidden update?

No clear sign of one. The old cells cost between 5% less and 10% more than in their stored runs, on the same tasks, and
the model ids are the same. Their times were within 3% on three of the five rows that have stored runs, 17% lower on
classify and 38% lower on cleanup, where one stored run of 120 s against 42 s for the other two makes the gap. Two
candidates moved more, on three runs against three: Opus `medium` on synthesize cost 19% less and took 39% less time
than in its stored runs (which took 94 to 254 s), and Opus `low` on classify cost 29% more. Samples this small cannot
rule an update out.

## 6. Limits

- Three screening runs a cell on one task on most rows, nine on three tasks on review, six confirmation runs on two
  tasks (the old cell was not run on those): only large gaps show.
- `opus-5-5@high` was not run on synthesize, so the saving of `cheapest` and `fast` there is not known.
- The plan-and-tests suites were cross-checked on the correct copies stored in November.
- Screening and synthesize's confirmation ran on Claude Code 2.1.348, the confirmation of review and architecture and
  the coding check on 2.1.352.
- `agenting:reviewer` still runs at `opus`/`xhigh`. Its file covers more than the review row, and that cell was not
  measured on it.
