# Split test writing: result (15 December 2026)

Rules: [PREREGISTERED-2026-12-15-split-tests.md](PREREGISTERED-2026-12-15-split-tests.md) (final, with one
deviation: the cap was raised from $60 to $100 after the pilot, by the owner). Record:
`split-runs.jsonl`; one-writer side: the stored `code-runs.jsonl`. Claude Code 2.1.347 throughout.

## Verdict: DROP

The split (Opus writes the `.feature` scenarios and the acceptance tests, Sonnet writes the unit tests, Opus
reviews them in its resumed session, Haiku codes) is **not** adopted, and the skill no longer offers it as a
trial path. Two reasons, either of which is enough:

1. **Cost.** K, the cost per correct task, is **$3.15 against $1.27** for the one-writer path, a ratio of
   **2.48**. Rule 3 keeps a path on request only at 1.25 times, or at 2 times with clearly better tests. The
   split is above both bars on its own, whatever its test quality.
2. **Quality, as registered.** WR-all (how often a suite rejects a correct copy, an unfit suite counting as
   rejecting every one) is **28.4%** (75 of 264) against **15.3%** (27 of 176). That is more than 5 points
   above, so rule 1 fires first.

Rule 1's quality figure is weaker than it looks (below). With it corrected, rule 1 no longer fires, but rule 4
(DROP otherwise) does, through the cost. The verdict is the same either way.

## The numbers

| measure | one writer | split |
|---|---|---|
| coding runs ended | 24 | 18 |
| correct | 24 (100%) | 18 (100%) |
| correct at the first try | 24 | 17 |
| escaped (finished but wrong) | 0 of 22 | 0 of 17 |
| WR-fit (fit suites rejecting correct copies) | 12 of 161 (7.5%) | 0 of 189 (0.0%) |
| WR-all (unfit suites count as rejecting all) | 27 of 176 (15.3%) | 75 of 264 (28.4%) |
| catches a wrong copy | 4 of 4 | 6 of 6 |
| K, cost per correct task | $1.27 | $3.15 |
| wall minutes a path (mean) | 5.0 | 7.5 |

Per task (correct, K, WR-all; one writer vs split):

| task | correct | K | WR-all |
|---|---|---|---|
| code-01 | 4/4 vs 3/3 | $0.86 vs $2.61 | 0.0% vs 66.7% |
| code-02 | 4/4 vs 3/3 | $0.88 vs $3.10 | 0.0% vs 0.0% |
| code-03 | 4/4 vs 3/3 | $2.99 vs $4.61 | 50.0% vs 0.0% |
| code-04 | 4/4 vs 3/3 | $1.14 vs $3.05 | 0.0% vs 0.0% |
| code-05 | 4/4 vs 3/3 | $0.69 vs $2.63 | 40.0% vs 100.0% |
| code-06 | 4/4 vs 3/3 | $1.08 vs $2.89 | 0.0% vs 0.0% |

Every split set's step R resumed warm (no deviation). Step R changed the unit tests in 18 of 18 sets. 21 of
108 model processes overlapped an Antigravity bench unit. Version check valid (code-01 $0.76, code-05 $0.63,
both inside their bands). Spend **$59.65** of the $100 cap; nothing was cut.

**Where the cost went.** The registered estimate for one split set was $1.63 on code-01; the pilot measured
$2.92. Step R, Opus resumed with all of step S's context, cost about three times its estimate ($1.29 against
$0.44): every turn of a resumed session reads the whole earlier context, even when the cache is warm.

## Why 5 split suites are unfit, and what that does to the quality figure

13 of 18 split suites fit (pass the reference, fail the start). The 5 that do not carry all 75 of the split's
wrong rejections. Each was re-run by hand on a copy of the reference and on the stored correct copies (three
agents, one adversarial; no model call, nothing in the record changed):

| suite | fails on the reference | cause |
|---|---|---|
| code-01 set 1 | 1 of 81 | **test fault.** It checks that "Ayla" appears nowhere in a whole phase file; the unchanged script's stage label carries it, and the brief does not ask to scrub that label |
| code-01 set 3 | 2 of 36 | **test fault,** the same whole-file check (acceptance and unit test) |
| code-05 set 1 | 4 of 45 | **reference gap.** The brief asks for caller changes in `worker/game-room.ts` and `app/api/rooms/route.ts`; the stored reference changes only `lib/` (its task file lists those two files as left out). The tests are faithful to the brief |
| code-05 set 2 | 9 of 133 | **mixed:** the same reference gap, one wrong test, and an **environment fault**: the harness's Node 26.15 cannot load `worker/game-room.ts` (TypeScript parameter properties are not supported in strip-only mode), so its 6 game-room tests fail on every copy |
| code-05 set 3 | 1 of 135 | **test fault** (a legacy seatless-leave test) |

No fault was found in the eval tool: `split_bench`'s fit step and `code_bench`'s use the same check on the
same trees. But the exposure is not even. The one-writer suites on code-05 test `lib/` only, inside what the
reference implements; the split writer covers the whole brief, so it alone runs into the reference gap and
the Node fault. The code-01 trap hits both arms: two stored one-writer suites fail on the same label.

**Measured instead of assumed.** Run on the 15 stored correct copies, the 5 unfit suites reject **49** of the
75 pairs, not 75. That puts the split's WR-all at about **18.6%** (49 of 264), still above the one writer's
15.3% but under the 20.3% DROP line of rule 1. Rule 3 then still fails (K ratio 2.48, above 1.25, and WR-all
not at or below 10.3%), so rule 4 gives DROP. **The verdict does not depend on the artifacts.**

What the split did well: its fit suites never rejected a correct copy (WR-fit 0 of 189, against 7.5%), and
every split coding run ended correct. Its tests are not worse where they fit; the path is simply too
expensive for what it buys.

## Limits

- Three split rounds and four one-writer runs a task, six tasks: large gaps only. A cost ratio of 2.48 is a
  large gap.
- The one-writer side is the stored record of 2026-11-15 (Claude Code 2.1.325), checked by the version check,
  not re-run.

## Follow-ups (not part of this verdict)

- **code-05's reference is incomplete against its brief.** Any suite that tests the caller half fails on it.
  Either complete the reference (`worker/game-room.ts`, `app/api/rooms/route.ts`) or narrow the brief, before
  code-05 is used again.
- **Node 26 cannot load `worker/game-room.ts`** in the harness sandbox. A suite that imports it is unrunnable
  whatever the solution. Pin a Node that can, or run those tests through a TypeScript loader.
- **code-01's stage label** ("Faz 1+2 (Ayla Hoca promptuyla ...)") traps test writers in both arms. Worth a
  line in the brief, or scrubbing it in the start state.
