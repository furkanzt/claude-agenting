# Report: stage 1 of the Antigravity model screen (2026-11-20)

Pre-registration: `PREREGISTERED-2026-11-19-antigravity-stage1.md` (with its dated notes). Instrument:
`evals/probes/agy_bench.py`, agy 1.5.12, Google AI Pro. Runs: `agy-runs.jsonl`; scores: `agy-scores.jsonl`.

## The result in plain words

**96 of 96 Gemini and Argon runs were valid. Gemini 4 Neon (Medium) was the only cell that passed all 16.**
Every other Gemini cell failed at least one silent-damage task, mostly the design decision (design-01).
Stage 1 is a screen: it removes cells from a job type and decides no routing. The routing needs stage 2
(confirmation tasks, and the Claude baseline measured in Antigravity).

| Cell | Passed |
|---|---|
| Gemini 4 Neon, Medium | 16 / 16 |
| Gemini 4 Hydrogen, High (stands in for the `flash` helper tier) | 15 / 16 |
| Gemini 4 Argon, Medium | 14 / 16 |
| Gemini 4 Hydrogen, Medium (agy's default chat model) | 14 / 16 |
| Gemini 4 Hydrogen, Extra-high (stands in for the `pro` helper tier) | 13 / 16 |
| Gemini 3.8 Flash, Medium | 13 / 16 |

Claude: 5 valid spot checks (Sonnet 5.5 Medium on classify, cleanup and design; Opus 5.5 Medium on
classify and cleanup). The other 11 Claude runs were not made: the Claude weekly meter fell under its
stop line (note of 2026-11-19).

## Passes per job type

Each Gemini cell ran each screening task twice. "Out" means the cell is eliminated for that job type
by the owner's pre-registered bar. "–" means not run.

| Job type (task) | Neon M | Argon M | Hydrogen M | Hydrogen H | Hydrogen XH | Flash M | Sonnet M | Opus M |
|---|---|---|---|---|---|---|---|---|
| scan (scan-01) | 2/2 | 1/2 out | 2/2 | 2/2 | 2/2 | 2/2 | – | – |
| read-report (read-report-01) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | – | – |
| cleanup (cleanup-01) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 0/1 | 1/1 |
| classify (classify-01) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 1/1 | 1/1 |
| adversarial-verify (verify-01) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | – | – |
| dont-guess (dont-guess-01) | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | – | – |
| design-decision (design-01) | 2/2 | 2/2 | 0/2 out | 1/2 out | 0/2 out | 0/2 out | 1/1 | invalid |
| synthesize (synthesize-01) | 2/2 | 1/2 out | 2/2 | 2/2 | 1/2 out | 1/2 out | – | – |

How the bar was applied (pre-registration, "The owner's decision rule"):
- **Silent-damage job types** (scan, classify, synthesize, dont-guess, adversarial-verify,
  design-decision): one failed screening run eliminates the cell for that job type.
- **Noticed job types** (cleanup, read-report): a cell is eliminated if it fails more than one run beyond
  the Claude baseline, or passes fewer than half. No Gemini cell failed a run here, so none is eliminated
  whatever the baseline turns out to be.

**Not eliminated after stage 1 (n = 2 per cell, so only large gaps are visible):**

| Job type | Cells still in |
|---|---|
| scan | Neon M, Hydrogen M, Hydrogen H, Hydrogen XH, Flash M |
| read-report, cleanup, classify, adversarial-verify, dont-guess | all six Gemini cells |
| design-decision | Neon M, Argon M |
| synthesize | Neon M, Hydrogen M, Hydrogen H |

What the failures were:
- **design-01** (judge-graded): the mean scores of the failing cells were 0.60 (Hydrogen M), 0.75
  (Hydrogen H), 0.60 (Hydrogen XH) and 0.40 (Flash M). Neon and Argon scored 0.80, which is a pass.
- **synthesize-01** (judge-graded): each failing run found 5 of the 6 key points (0.83). None claimed a
  decoy or invented a point.
- **scan-01**, Argon: one run got 5 of the 6 inventory figures right.
- **Claude Sonnet M on cleanup-01** kept 4 header words of the page (`header_leak`). In Claude Code,
  Sonnet 5.5 Low passed this task 3 of 3.

### Two findings worth acting on later (no rule changes here)

1. **Agy's default chat model, Gemini 4 Hydrogen Medium, failed the design decision twice.** Until the
   routing is set, Antigravity helpers inherit the chat model. So a design question asked in a default agy
   chat runs on a cell this screen eliminated for that job.
2. **More thinking did not help Hydrogen.** Extra-high used about 5 times the output tokens of Medium and
   passed fewer runs (13 vs 14). The `pro` helper tier runs Hydrogen Extra-high (measured 2026-11-19), and
   its stand-in failed design-01 twice and synthesize-01 once.

## Cost

Meter percent is reported as the drop over a block of runs (pre-registration, rule 3). The meters show
whole percents only.

| Meter (weekly) | Before the first run | After the last run | Runs in the block | Points per run |
|---|---|---|---|---|
| Gemini models | 99% (13:18 UTC) | 78% (21:48 UTC) | 80 (the five Gemini cells) | about 0.26 |
| Gemini 4 Argon | 100% | 83% | 17 (16 valid, 1 invalid) | about 1.0 |
| Claude and GPT | 99% | 34% | 6 | Opus design-01 alone: 74% → 34% |

- **The Gemini 5-hour window is the tighter one for heavy tasks.** It fell from 85% to 58% over the last 23
  Gemini runs (scan, synthesize and verify, 20:28–21:48 UTC), about 1.2 points per run. Over the same
  runs the weekly meter fell about 0.35 points per run.
- **The Gemini block also holds a few probe turns** made on 2026-11-19 while the round was paused (hook
  probes on Gemini 3.8 Flash Low). They were small. The 0.26 points per run is a slight overestimate.
- **Argon's meter is separate but small.** One Argon run took about 1 point of its weekly meter. One
  Gemini run took about 0.26 points of the Gemini weekly meter. At this rate the Argon meter holds about
  100 runs a week, and the Gemini meter about 380.
- The built-in `report` command prints only the meter reading before each run, so its last Claude line
  (74%) hides the fall to 34%. The figures above use the reading after the last run.

**Tokens as a relative cost signal.** The meters cannot split a block by model, so tokens stand in. Google
publishes no price per model on these meters, so these averages compare effort, not price:

| Cell | Input / run | Cache read / run | Output / run | of which thinking | Minutes / run |
|---|---|---|---|---|---|
| Hydrogen M | 34,541 | 56,168 | 9,264 | 7,154 | 0.9 |
| Argon M | 35,830 | 31,324 | 4,034 | 1,228 | 1.1 |
| Neon M | 37,665 | 57,699 | 11,925 | 9,578 | 1.8 |
| Hydrogen H | 44,190 | 86,858 | 19,745 | 16,638 | 1.6 |
| Flash M | 59,274 | 448,202 | 23,437 | 20,481 | 3.5 |
| Hydrogen XH | 64,593 | 251,731 | 46,060 | 41,868 | 3.6 |

Per run, Neon used about 30% more output than Hydrogen Medium and took twice as long. Flash Medium was
the most expensive Gemini cell, not the cheapest: it made the most tool calls (246) and read the most
cache.

## Validity

- **All 96 Gemini and Argon runs were valid** after one retry: one Argon read-report-01 run ended in
  `status_error` and was rerun. Of the Claude runs, 5 were valid; the Opus design-01 run was invalid
  (`status_error`) and was not retried.
- **One agy version** (1.5.12) in all 103 runs. **One global-state fingerprint** in all 72 runs that
  record it.
- **Every run ran the model it asked for** (`model_id` matches the cell in all 103 runs). Every run had
  its own working directory.
- **The installed guard is the repository's guard**: the file under `private/work/.agents/` is identical
  to `evals/agy/eval_hook.py`.
- **Command replay against the tightened guard.** All 432 distinct shell commands and 385 absolute paths
  from the 101 valid runs were replayed through today's guard:
  - Post-fix runs (70): every command the guard refuses today was refused when it ran.
  - Pre-fix runs (31): the replay flagged 6 commands in 4 runs (`python3 -c`, `which`, a `find` over the
    home directory with `2>/dev/null`, and a `python3` heredoc). Each of those runs has exactly as many
    denies in its hook log as it has flagged commands, so the old guard refused them too.
  - One flagged path was a cut-off copy of its own run directory's name inside agy's binary
    conversation store, not a real read.
  - In 5 pre-fix cleanup-01 runs, the command text could not be extracted from the store. Each was a
    single `run_command` on a task that allows no tools, and the hook log shows it denied.
- **Only one cell's repeats straddle the guard fix:** Argon on design-01 (one run before, one after;
  both passed). Every other pre-fix run was classify-01, cleanup-01 or design-01 with both repeats on
  the same side.

## How the instrument shaped the results

- **The guard refused many shell commands on scan-01:** 11 to 26 refusals per cell (two runs each).
  The models reached for `2>/dev/null`, `$(...)`, `-exec`, parentheses, and commands outside the
  allowlist (`xargs` in 9 runs, `rg` in 5, then `rev`, `sed`, `python3`, `awk`, `node`), all of which the
  read-only guard refuses. Every cell except Argon still passed both scan runs.
- **6 runs tried to read agy's own overflow file.** When a command's output is long, agy saves it under
  `~/.gemini/antigravity-cli/brain/<conversation>/.system_generated/steps/<n>/output.txt` and points the
  model there. The guard refused those reads, because they lie outside the run directory. Normal
  Antigravity use would allow them. They happened on scan-01 (Argon twice, Hydrogen H once, Hydrogen XH
  twice) and on dont-guess-01 (Hydrogen XH once). Five of the six runs still passed. The sixth is
  Argon's failed scan-01 run (5 of 6 figures right).
- So the scan results are, if anything, a little pessimistic for every cell. **Argon's elimination on
  scan may be partly caused by the instrument.** The rule still removes it at this stage. A rerun under
  a guard that allows the overflow read would settle it.

## Claude Code on the same tasks (context only, not the baseline)

The baseline the bar compares with is pinned per job type and is measured **in Antigravity** in
stage 2 (note of 2026-11-19). For orientation, here are the Claude Code results on these screening
tasks for the cells its routing table uses:

| Task | Claude Code routing cell: passed |
|---|---|
| scan-01 | Haiku 5.5 Medium 15/15 |
| read-report-01 | Haiku 5.5 Medium 9/9 |
| cleanup-01 | Sonnet 5.5 Low 3/3 |
| classify-01 | Sonnet 5.5 Medium 12/12 |
| verify-01 | Sonnet 5.5 High 15/15 |
| dont-guess-01 | Haiku 5.5 Extra-high 12/12 |
| design-01 | Sonnet 5.5 Extra-high 6/6 |
| synthesize-01 | Opus 5.5 Extra-high 3/3 |

## Judging

The two judge-graded tasks were judged by the pinned judge (`fable-5-1@high`, two passes per answer):
50 passes for $13.74, on the owner's Claude plan, not on an Antigravity meter.

## Departures from the pre-registration

All were recorded as dated notes before any result was read:
- **The guard was tightened after 31 runs.** The earlier runs stand; see the replay above.
- **11 Claude runs were not made**, because of the Claude weekly meter. The invalid Opus design-01 run
  was not retried.
- **Argon's pool was corrected mid-round** to the Argon meter only. No run was blocked by the error.
- **The meter figures in this report** were computed from each block's last `meters_after` reading,
  because the built-in report reads only `meters_before` (see Cost).

## What stage 2 needs (for the owner to size)

Meters now: Gemini weekly 78% and Argon 82%, both resetting on 2026-11-26. Claude weekly is 34%, under
its 70% stop line until that reset. Stopping at 40% leaves about 38 Gemini points (roughly 100 to 140
runs, depending on the task mix) and about 42 Argon points (about 40 runs).

1. **Confirmation runs** for the cells still in, on each job type's confirmation tasks (the -02 and -03
   tasks), on the Gemini and Argon meters.
2. **The Claude baseline.** In Antigravity it is costly: one Sonnet design-01 run took about 9 weekly
   points, and one Opus run about 40. It can be measured after the 2026-11-26 reset, measured on small
   tasks only, or taken from the Claude Code results above with the instrument difference stated.
3. **A real-helper check:** a few runs through an agent file with `model: flash` and `model: pro`, to see
   whether the stand-ins (Hydrogen H and XH) behave like the real tiers.
4. **Optionally, a looser guard for stage 2** (allow `2>/dev/null`, and reads of agy's own overflow
   file), pre-registered as a new instrument version.
