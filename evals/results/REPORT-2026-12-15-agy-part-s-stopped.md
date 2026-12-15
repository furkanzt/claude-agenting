# Antigravity stage 2, part S: stopped after 2 of 6 tasks (15 December 2026)

The owner stopped part S on 15 December 2026, after code-03 and large-01 (24 units each, 48 in all). The other
four tasks (code-05, large-02, code-06, code-04) were not run. The prereg is
[PREREGISTERED-2026-11-21-antigravity-stage2.md](PREREGISTERED-2026-11-21-antigravity-stage2.md), section
"Part S"; this stop is a deviation from it and is recorded there too.

## Decision

- **Default on Antigravity: one Gemini 4 Neon Medium chat does the whole job** (grilling, `.feature` files,
  tests, code). It was the cheapest setup measured and it was correct on both tasks.
- **The antigravity-agenting plugin is parked.** Its routing has nothing to route between today: every split
  measured cost more than one model alone, at the same correctness. It is disabled in agy, not deleted. Look
  again when Google ships a new model or upgrades Hydrogen or Carbon (part N, "the standing procedure for a
  new model", is the way back in).

## Why stop

- Every code-writing unit was correct (42 of 42), so the tasks did not separate the setups on quality. Only
  cost, time and test fit differed.
- The four remaining tasks would have taken about two more weeks of Gemini quota, and the owner judged they
  would not change the picture enough to rely on.

## What was measured

Weighted tokens are stage 2's second weighting (`setup_w2`); P and O:spec include the tokens of the S unit they
build on. "Fit" is the bench's check that a unit's own tests do not reject correct code. Means per unit, both
tasks pooled.

| Arm | What it is | Units | Correct | Fit | Weighted tokens | Minutes |
|---|---|---|---|---|---|---|
| W:alone | Neon Medium, the full flow | 2 | 2 | 2/2 | 1.20 M | 8.5 |
| W:help | Neon Medium, coding handed to helpers | 2 | 2 | 1/2 | 1.37 M | 10.3 |
| O:spec | Orchestrator, Neon High + Hydrogen High | 2 | 2 | 2/2 | 2.58 M | 9.3 |
| O | Orchestrator, 9 Neon x Hydrogen effort pairs | 18 | 18 | 12/18 | 2.77 M | 12.3 |
| P | Neon writes the spec (S), Hydrogen builds on it | 18 | 18 | 10/18 | 3.57 M | 8.2 |
| S | Neon writes the spec only (no code, by design) | 6 | n/a | n/a | 1.04 M | 8.8 |

By effort, within O and P (mean weighted tokens per unit):

| | Medium | High | Extra-high |
|---|---|---|---|
| O, by Neon effort | 2.13 M | 2.70 M | 3.50 M |
| P, by Neon effort | 2.59 M | 3.79 M | 4.32 M |
| O, by Hydrogen effort | 2.51 M | 2.42 M | 3.39 M |
| P, by Hydrogen effort | 2.12 M | 3.17 M | 5.42 M |

## What it says

1. One Neon Medium chat used about half the tokens of the Orchestrator and a third of the spec-then-build
   split, with the same result.
2. Handing the coding to helpers saved nothing.
3. Higher effort cost more and bought nothing visible: Medium + Medium was the cheapest pair in both O and P.
4. The split the owner had in mind (Neon plans and writes the features, Hydrogen writes unit tests and codes)
   is the P arm. On these tasks it was the dearest arm. The Claude Code split eval of the same day
   ([REPORT-2026-12-15-split-tests.md](REPORT-2026-12-15-split-tests.md)) points the same way.

## Limits

- Two tasks, one run per cell; both tasks were easy enough that every setup was correct. Only gaps of about
  2x are trustworthy.
- Tokens, not money or meter share: Hydrogen's price is not in `bench.json`, so a split could still win if
  Hydrogen draws far less of the Gemini meters per token than Neon. That was not measured.
- Large or long work, where a written plan and test set help most, was not covered.

## Where the data is

`evals/results/agy-s-runs.jsonl` and `agy-s-scores.jsonl` (kept local, uncommitted by the owner's choice),
`evals/private/agy-runs-private.jsonl`, and `python3 -B evals/probes/agy_s.py report` to print the table again.
The runner resumes from code-05 with the same command if part S is ever taken up again.
