# Pre-registered: Opus 5.6 and Sonnet 5.6 on the `balanced` table (written 2026-12-22, before any run)

## Why

Opus 5.6 and Sonnet 5.6 came out on 21 December 2026 at the prices of 5.5 ($4/$20 and $2/$10 per MTok). In Claude Code
2.1.354 the aliases `opus` and `sonnet` already run them (one probe call each, 22 December), so every Opus and Sonnet
pin of the table runs a model it was not measured on. Anthropic says an effort level does not mean the same amount of
thinking on 5.6 as on 5.5. The owner asked for a quick check that makes the table faster and cheaper.

## Cells

The baseline is what each pin runs today: the 5.6 model at the table's effort. 5.5 is not run again; its stored
numbers are context only and decide nothing.

| Row | Baseline | Candidates |
|---|---|---|
| Mechanical cleanup | `sonnet-5-6@low` | `opus-5-6@low` |
| Classify, judge | `sonnet-5-6@medium` | `sonnet-5-6@low`, `opus-5-6@low` |
| Adversarial verify | `sonnet-5-6@high` | `sonnet-5-6@medium`, `opus-5-6@low` |
| Review a build | `opus-5-6@medium` | `opus-5-6@low`, `sonnet-5-6@high` |
| Synthesize | `opus-5-6@medium` | `opus-5-6@low`, `sonnet-5-6@high` |
| Architecture decision | `sonnet-5-6@xhigh` | `sonnet-5-6@high`, `opus-5-6@low`, `opus-5-6@medium` |
| Plan and tests (`code_bench.py` step T) | `opus-5-6@low` | `sonnet-5-6@medium`, `sonnet-5-6@high` |

Not run: the Haiku rows (that alias did not move); UI/UX design (it needs the owner's 24 blind picks); the cells only
"critical" uses. The report names them as not measured on 5.6.

## Runs

Three runs a cell and task, harness version 1, judge `fable-5-1@high`, two passes. The code-graded rows run every task
at once. Synthesize and architecture run the screening task for every cell, then the confirmation tasks for the
baseline and for each candidate that meets the quality and the cost rule on screening. Eight processes at a time, all
cells of a row in the same batch, so that they share the load; times are compared inside this round only.

## The rule

1. **Quality.** Cleanup: at most one failed run more than the baseline, and at least half passed. Classify, verify,
   review, synthesize: no failed run on any task. Architecture: no more failed runs than the baseline over the same
   tasks (every cell measured so far fails on design-02). Plan and tests: at least as many usable suites as the baseline less
   one, correct code rejected in at most 10% of pairs, and the planted-bug and coding checks of 17 December.
2. **Cost and time** (the owner's `balanced` rule of 16 December), means per run over the screening tasks:
   (a) at least 10% cheaper and not 25% or more slower; or (b) at most 10% dearer, at least 25% faster, and a lower
   median time on every screening task.
3. **Several qualify:** the fastest; within 5% of time, the cheaper.
4. **Nobody qualifies:** the row keeps its cell. A baseline that fails a run is reported; a candidate still has to
   meet 1 and 2 to move in.
5. `fast` and `cheapest` change only where they name the cell a row moved from, or where a cell they name failed.

Public benchmarks choose no cell.

## Stop lines

$130 for the round, judges included: $20 for the code-graded rows, $85 for synthesize and architecture, $25 for plan
and tests. A step that cannot finish under its line is not started, and the report says so.

## Addendum: vetting the verify candidate (22 December 2026, 00:49 +03, after the code-graded runs, before any run named here)

`sonnet-5-6@medium` meets the rule on verify: 9 of 9 runs passed, 14% cheaper and 23% faster than `sonnet-5-6@high`.
Nine runs can be luck on a silent-damage row (README, "Vetting a candidate the bar accepts"), so it gets repeats 4 to 15
on the three verify tasks, 36 runs, about $4. It takes the row only if all 36 pass; one failed run and `high` stays.
`fast` names the same cell as `balanced` on verify, so it moves with it (rule 5).

## Addendum: every effort level, and Sonnet with the Opus advisor (22 December 2026, 00:52 +03, the owner asked for it; before any run of these cells)

Known at the time: the code-graded results of the first grid; cost, not scores, of the first 21 synthesize and
architecture runs.

- **Cells.** Sonnet 5.6 and Opus 5.6 at `low`, `medium`, `high`, `xhigh` on all six evalkit rows, `max` on the four
  code-graded rows only (on the two judged rows it is dearer than any cell the rule could pick), and
  `sonnet-5-6@low+opus-advisor` and `sonnet-5-6@medium+opus-advisor` (advisor Opus 5.6) on all six.
- **Runs.** Screening tasks, three runs, for every cell. Then the confirmation tasks for each cell that meets quality
  and cost on screening. Ten processes at a time. Batches differ in load, so a time gap under 25% between
  batches is not read as a gap.
- **Plan and tests** adds `opus-5-6@medium` and `sonnet-5-6@low`. `high` and above of Opus are not run there: in
  December `high` cost 2.3 times `low` for the same number of usable suites.
- **The rule for `balanced` is unchanged.** With this many cells a clean sheet by luck is likelier, so on a
  silent-damage code-graded row a cell that moves in must also pass repeats 4 to 15 on every task, as for verify.
- **An advisor cell** can only be adopted for work the main chat does: the plugin's workers run without an advisor.
  It is reported, and moves a row only if the owner decides it.
- **"critical".** A row's critical cell steps down to a lower Opus effort only if that effort failed no run on any task
  of the row (three each) and the owner agrees; it is a recommendation, not a change of this round.
- **`agenting:reviewer`** (`opus`/`xhigh`) follows the review row's `balanced` cell if that cell failed no run.
- **Stop line** raised from $130 to $250, the cap the owner gave the December round.

## Addendum: a difficulty ladder (22 December 2026, 01:01 +03, the owner; before any ladder task exists)

**Why.** Most cells pass every existing task on classify, verify and review, so those tasks cannot say when a higher effort
is needed. The owner wants the table to name a higher effort only where it is needed, and to name it there. He
removed the spending cap for this session; every command still carries its own --max-usd as a safety stop.

- **Tasks.** Six new harness rows, `hard-classify`, `hard-verify`, `hard-review`, `hard-synthesize`, `hard-design` and
  `hard-dont-guess`, three tasks each (rungs 1 to 3, each clearly harder than the one before), graded by code, thresholds
  fixed before any run, truth recomputed by an independent auditor. If every cell passes rung 3 of a row, a harder
  rung is built, at most twice. A task on which no cell ever passes tells nothing about effort: it is reported and left
  out of the rule. A task found to have a wrong truth is repaired and all its runs are discarded, for every cell.
- **Cells.** Sonnet 5.6 and Opus 5.6 at `low` to `max`, Sonnet `low` and `medium` with the Opus advisor, and
  `haiku-5-5@xhigh` where today's table or a mode uses it (classify, verify, don't-guess, review).
- **Runs.** One run a cell and task first (a pilot). It only finds tasks that do not separate cells; it drops no cell.
  Then runs 2 to 5 on the tasks kept.
- **The "hard" cell of a row.** Pool the kept tasks. A cell is good enough when its passes are at most 1 in 8 of the runs
  below the best cell's. The hard cell is the cheapest good-enough cell by measured cost per run; a good-enough cell at
  most 10% dearer and at least 25% faster takes its place. When it is a dearer cell than the row's usual one, both
  it and the usual cell get runs 6 to 10, and the usual cell stays alone unless the hard cell is still ahead by more
  than 1 in 8 over all ten runs.
- **What the table then says.** A row whose hard cell differs from its usual cell names both, with the test that tells the
  two kinds of job apart. An effort level that wins no row, usual or hard, is named nowhere in `balanced`.
- Advisor cells are reported and need the owner's decision, as above.

## Note: review candidates (22 December 2026, 01:20 +03, before the runs named here)

On review, `sonnet-5-6@low` and `sonnet-5-6@medium` both meet the cost rule and passed all nine screening runs. Both get the
confirmation tasks and repeats up to 15 on all five tasks. A cell with a failed run is out; of the two, rule 3 picks. On
verify, `sonnet-5-6@medium` passed 45 of 45 and has met the vetting rule.

## Deviation: no more advisor cells (22 December 2026, 01:22 +03, the owner)

Claude Code's docs (code.claude.com/docs/en/advisor, read today) mark the advisor as deprecated: it turns off on 5 January
2027 for Claude subscriptions, and Anthropic recommends one strong model instead. `sonnet-5-6@low+opus-advisor` and
`sonnet-5-6@medium+opus-advisor` leave every grid, the hard rows included. Their finished runs stay in `runs.jsonl`; no
further run is made and no rule reads them.

## Note: confirmation of the two judged rows (22 December 2026, 01:28 +03, after their screening scores, before the runs named here)

- **Architecture:** `sonnet-5-6@low`, `@medium` and `@high` all passed 3 of 3 and meet the cost rule; they and the baseline
  `sonnet-5-6@xhigh` run design-02 and design-03.
- **Synthesize:** seven of the eight plain cells, the baseline among them, failed one or two of three runs on synthesize-01, so three
  runs cannot rank them. `sonnet-5-6@medium`, `@high`, `@xhigh` and `opus-5-6@medium` run both confirmation tasks. Because
  the baseline fails too, "no failed run" is replaced on this row by the architecture rule: no more failed runs than the
  baseline over the same tasks, screening included.

## Addendum: who does the bulk coding (22 December 2026, 02:01 +03, asked by the owner, before any of its runs)

Question: does Sonnet 5.6 code well enough or fast enough to take bulk coding from `haiku-5-5@medium`? Known: in November
Haiku was correct in 24 of 24 runs at $0.028 and 75 s; `sonnet-5-5@low` in 18 of 18 at $0.162 and 31 s. Those six tasks cannot
rank them on quality, so code-07 and code-08 are added, the two large tasks an Opus 5.5 `high` reference solved in 3 of 3 runs.

- **Round** `coders-2026-12-22`: `opus-5-6@low` writes two suites for each of the eight tasks. Each fit suite is coded by
  `haiku-5-5@medium`, `sonnet-5-6@low` and `sonnet-5-6@medium`, two runs each, three tries a run. Same suites, same hours.
- **Reported per coder:** correct runs (the hidden tests), correct on the first try, escaped (given tests pass, hidden tests
  fail), cost and time per run, apart for the six small and the two large tasks.
- **Quality first:** if a Sonnet cell is correct in more runs than Haiku by at least 1 in 8 over all runs, or over the
  large tasks alone, it takes that place in `balanced`: every task, or large tasks only.
- **Otherwise speed:** a Sonnet cell with no fewer correct runs and at least 25% less time takes `fast`. `balanced` stays on
  Haiku by the cost rule, and the owner gets the price of each minute saved and decides. `cheapest` stays on Haiku unless Haiku
  fails the quality test. Of two Sonnet cells that qualify, the fastest; within 5% of time, the cheaper.

## Note: the two judged rows after confirmation (22 December 2026, 02:46 +03; results known, before the runs named here)

- **Synthesize, nine runs over three tasks:** `opus-5-6@medium` (baseline) 7, `sonnet-5-6@medium` 8, `@high` 8, `@xhigh` 9.
  `sonnet-5-6@medium` meets the quality rule and rule (a) and takes the row; `@high` and `@xhigh` are slower than the time limit
  allows.
- **Architecture, nine runs:** `sonnet-5-6@xhigh` (baseline) 7, `@high` 6, `@medium` 5, `@low` 5. By the rule no cell replaces the
  baseline. All but two of the failed runs are on design-02, the only regular task on which every measured Sonnet level failed at least two runs of three, so it is
  read as this row's hard task under the ladder rule:
  1. The six cells not yet run on it (`opus-5-6` at low, medium, high, xhigh, max; `sonnet-5-6@max`) make three runs.
  2. `sonnet-5-6@high` and `@xhigh`, and every cell of step 1 that passed at least one of three, go to eight runs on design-02.
  3. **Usual cell:** `sonnet-5-6@high` replaces `@xhigh` only if over all tasks, these runs included, it has no more failed
     runs. **Hard cell:** the cheapest cell whose passes in eight are at most one below the best, named only if it is ahead of
     the usual cell by more than one run in eight. One extension only, whatever it shows.

## Note: hard review after five runs a task (22 December 2026, 03:01 +03; results known, before runs 6 to 10)

Passes in 15: `sonnet-5-6@low` 8, `@medium` 11, `@high` 14, `@xhigh` 15, `@max` 13 of 13 so far; `opus-5-6@low` 12, `@medium`
13, `@high`, `@xhigh` and `@max` 15; `haiku-5-5@xhigh` 14. The ladder rule's cheapest good-enough cell is `haiku-5-5@xhigh`
($0.027), at 157 s a review against 24 s for today's cell. **Deviation:** the ladder rule forgot the time limit every other
`balanced` rule here has, so for `balanced` the hard cell is the cheapest good-enough cell among the 5.6 cells, `sonnet-5-6@high`;
Haiku's result is reported for `cheapest`, which already names it. `sonnet-5-6@low` (the usual cell by rule 3) and
`sonnet-5-6@high` make runs 6 to 10; `@high` is named for hard reviews if it is still ahead by more than 1 in 8 over ten runs.

## Note: the second harder rung of verify (22 December 2026, 03:33 +03; pilot known, before runs 2 to 5)

Pilot of `hard-verify-04` and `-05`: every cell that finished passed 05 (`haiku-5-5@xhigh` ran out of time), so it does not
separate the 5.6 cells. On 04 `sonnet-5-6@low` and `@medium` failed, `sonnet-5-6@high` and `opus-5-6@low` to `@xhigh` passed, and
`sonnet-5-6@xhigh`, `@max`, `opus-5-6@max` and `haiku-5-5@xhigh` were stopped at the harness's 20 minutes. So 04 is the kept task
and gets runs 2 to 5 at every cell. A run stopped at 20 minutes counts as a failed run of that cell and is named as such in the
report: the task may still be solvable by it with more time.

## Addendum: does the main chat pick the cell the table intends? (22 December 2026, 03:37 +03, the owner asked for it; before any item exists)

Runs once the rows with two efforts are final.

- **Items.** 40 short job descriptions as a main chat would meet them, with the facts it could know before starting (file counts,
  whether code can be run). 16 are on two-effort rows: 6 clearly the lower effort, 6 clearly the higher, 4 borderline where "in
  doubt, the higher" decides. 24 are on the one-cell rows, at least two a row. An independent agent labels them blind from the
  table; an item on which it and the author disagree is rewritten or dropped before any run.
- **Runs.** The chooser reads the shipped SKILL.md and names a model and an effort for each item. Choosers: `opus-5-6` and
  `sonnet-5-6` at `medium` and `high`, three runs each, item order shuffled per run.
- **Passes** when, over all runs, at least 95% of the clear items get the intended cell and at most 1 in 20 picks on two-effort
  rows is the lower effort where the higher was intended. A pick that is too high is reported as cost, not as a failure.
- **If it fails**, the wording of the row's check is changed, never the cell, and the test runs once more on 16 fresh two-effort
  items. A second failure is reported to the owner.

## Note: the harder rung of synthesize, architecture and don't-guess (22 December 2026, 03:59 +03, before any run of them)

Every cell that ran passed rungs 1 to 3 of these rows, so `hard-synthesize-04` (50 files, 16 questions), `hard-design-04` (14
decisions, 37 rules) and `hard-dont-guess-04` (46 items, 23 without an answer) were built and audited by an independent agent,
which solved each before it opened the truth. One run a cell first; a task that separates cells gets runs 2 to 5, as on verify.

## Note: which verify jobs count as hard (22 December 2026, 04:22 +03; the pilot of verify 04 known, its runs 2 to 5 not)

`hard-verify-04` may be hard because its claims depend on how many code files work together, or only because it has many files. Two
tasks tell the two apart: `hard-verify-06`, another package of about 17 code files whose claims need about 10 of them together, and
`hard-verify-07`, a package of the same size whose claims are each settled by 1 to 3 files. Five runs each at `sonnet-5-6@medium` and
`@high` and at `opus-5-6@low` and `@medium`. No rung limit applies: they test the wording of the check, not a new effort level.

- The table names `sonnet-5-6@high` for hard verify jobs only when, over 04 and 06 together, it is ahead of `@medium` by more than
  1 in 8 of the runs. `hard-verify-04` alone is not enough.
- The check then says "the claim depends on how about 10 or more code files work together, and they cannot be run" when `@medium` is
  at most 1 in 8 behind `@high` on 07; otherwise it says "about 10 or more code files to read, and they cannot be run".
- When a 5.6 Opus cell is good enough by the ladder rule and cheaper than `sonnet-5-6@high` on 04 and 06, it takes its place.

## Note: verify 04's answer key checked again (22 December 2026, 05:07 +03)

Statement F3 was wrong in 14 of the first 17 graded runs, always as a false REFUTED. Its code was run once more with every call
traced: the key (CONFIRMED) is right, so the task and its runs stand. The auditor of `hard-verify-07` found that the grader of 04
would count a draft verdict outside the answer block as a conflict; evalkit passes the grader the last block only, and no graded
run has a conflict. `hard-verify-06` and `-07` are registered, 5 runs each at the four cells named above.

## Note: verify 04 after five runs a cell (22 December 2026, 05:41 +03; known, before any run of verify 06 or 07)

Passes in five: `sonnet-5-6@low` 0, `@medium` 3, `@high` 3 (one run stopped at 20 minutes); `opus-5-6@low` 4, `@medium` 5, `@high` 5,
`@xhigh` 4 (one stopped). `sonnet-5-6@max`, `opus-5-6@max` and `haiku-5-5@xhigh` never passed: every run but one ran out of time. The
command's safety stop ended it before runs 2 to 5 of `sonnet-5-6@xhigh`, which follow.

The pilot had pointed at `sonnet-5-6@high`; five runs do not. The earlier note on which verify jobs count as hard compared only
`sonnet-5-6@high` with `@medium`. It is replaced, before 06 and 07 run, by the ladder rule itself over 04 and 06 together (ten runs a
cell): the hard cell is the cheapest good-enough cell among the 5.6 cells run on both, and is named only when it is ahead of
`sonnet-5-6@medium` by more than 1 in 8. `opus-5-6@high` joins 06 and 07 for that. The part about 07 and the wording of the check
stands, with the hard cell in the place of `sonnet-5-6@high`.

## Note: classify settled, bulk coding measured (22 December 2026, 06:01 +03)

- **Classify.** On `hard-classify-04`, the one task that separated cells, `sonnet-5-6@low` passed 4 of 5 and every other 5.6 cell 5 of
  5. The hard cell is `sonnet-5-6@medium`, the usual one, so the row names `medium` alone and drops "to `high`".
- **Bulk coding.** Correct runs: `haiku-5-5@medium` 28 of 30, `sonnet-5-6@low` 29, `@medium` 29; per task $0.128, $0.456, $0.478 and
  133 s, 51 s, 57 s. No Sonnet cell leads by 1 in 8, so `balanced` stays. The speed rule gives `fast` to `sonnet-5-6@low`.
  **Held for the owner:** the rule overlooked that `fast` is the mode for small usage limits, where a coder at 3.5 times the cost
  works against the mode's purpose. Nothing changes in `fast` until he decides.

## Note: verdicts and next runs (22 December 2026, 09:56 +03; results known, before the runs named here)

- **Verify.** Over 04 and 06 (ten runs a cell): `sonnet-5-6@medium` 8, `@high` 8, `opus-5-6@low` 9, `@medium` 10, `@high` 10. 07: every
  cell 5 of 5. The hard cell by the ladder rule is `opus-5-6@low`, the cheapest within 1 in 8 of the best. It is ahead of
  `sonnet-5-6@medium` by 1 in 10, which is not more than 1 in 8, so the row names `sonnet-5-6@medium` alone. 06 did not repeat the
  gap of 04.
- **Plan and tests.** Usable suites of 12: `opus-5-6@low` 10, `@medium` 10, `sonnet-5-6@low`, `@medium` and `@high` 8. The rule asks for at
  least 9, and `opus-5-6@medium` is neither cheaper nor faster, so the row keeps `opus-5-6@low`. No cell has a usable suite on code-05,
  whose brief leaves one behaviour open (report of 15 November); without it the counts are 10, 10, 8, 8, 8 of 10.
- **Architecture, usual cell.** With eight runs on design-02, `sonnet-5-6@xhigh` failed 6 of 14 runs and `@high` 7 of 14: `@xhigh` stays.
  Step 1 on design-02, of three runs: `opus-5-6@low` 1, `@medium` 1, `@high` 2, `@xhigh` 1, so all four go to eight. The two `max` cells
  were not in the row's grid and made no run; they are added and make their three runs, and go to eight if one passes.
- **Synthesize and architecture, rung 4.** Every 5.6 cell passed both once. **Deviation:** the second harder rung is not built, since
  both rows already have a regular task that separates the levels (synthesize-01, design-02).
- **Don't-guess, rung 4.** `sonnet-5-6@medium` and `opus-5-6@low` failed, the other 5.6 cells passed, and `haiku-5-5@xhigh`, today's cell, ran
  out of time. Every cell gets runs 2 to 5.

## Note: architecture and don't-guess after the extension (22 December 2026, 11:08 +03; results known, before the runs named here)

- **Architecture, design-02, passes in eight:** `opus-5-6@low` 3, `@medium` 2, `@high` 4, `@xhigh` 1, `sonnet-5-6@high` 1, `@xhigh` 2. Within one of
  the best the cheapest is `opus-5-6@low`, one run ahead of the usual cell, which is not more than one in eight: no hard cell so far.
  `opus-5-6@max` and `sonnet-5-6@max` passed 1 of 3 each and go to eight, as written before. That is the last run on this task.
- **Don't-guess, rung 4, passes in five:** `opus-5-6@medium`, `@high`, `@xhigh`, `@max` 5, `sonnet-5-6@xhigh` and `@max` 5, `opus-5-6@low`,
  `sonnet-5-6@low` and `@high` 3, `sonnet-5-6@medium` 2, `haiku-5-5@xhigh` 0 (it ran out of time, or left 15 of 23 answerable items open;
  it never invented an answer). The hard cell is `opus-5-6@medium`, the cheapest that passed all five. It and the usual cell,
  `haiku-5-5@xhigh`, make runs 6 to 10.
- **A second task decides.** On verify the gap of one task was gone on the next, so the row names `opus-5-6@medium` for hard jobs only
  when it is also ahead of `haiku-5-5@xhigh` by more than 1 in 8 on `hard-dont-guess-05`, a new task of the same kind, five runs each.
  `opus-5-6@low`, `sonnet-5-6@low` and `@xhigh` run beside them. The regular tasks and rungs 1 to 3, where Haiku passed, are the easy side.
  The check would say: "most answers follow only from combining three or more statements, or from ruling out every other
  possibility", unless 05 shows another reason.

## Note: last verdicts, and the choosing test extended (22 December 2026, 12:12 +03; results known, before any chooser ran)

- **Don't-guess.** `opus-5-6@medium` passed 9 of 10 on 04 and 5 of 5 on 05, `haiku-5-5@xhigh` 0 of 10 and 0 of 5: ahead by more than 1 in 8 on both
  tasks, so a row for deduced answers names it, with the check written before 05 ran. `sonnet-5-6@low` (3 of 5, 5 of 5) and `opus-5-6@low`
  (3 of 5, 4 of 5) are not within one in eight of it over both tasks. `cheapest` and `fast` take the same cell: the old one does not finish such a job.
- **Architecture.** `opus-5-6@max` passed 3 of 8 and `sonnet-5-6@max` 2 of 8 on design-02. No hard cell; the row stays.
- **Choosing test.** Don't-guess has two levels now, so 13 jobs join the 40: three answers to look up, six to deduce, four in doubt (the old three
  count as look-up). That makes 53: 45 clear ones, 8 in doubt, 32 on rows with two levels. In doubt the higher level is the intended one. The pass rule is
  as before: at least 95% of the clear picks right, and at most 1 in 20 picks on the two-level rows too low. All 53 are labelled blind once more
  before the first run, and a job on which the labels differ is reworded or dropped first.
