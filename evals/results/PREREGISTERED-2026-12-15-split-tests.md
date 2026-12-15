# Pre-registered: one test writer against split test writing (2026-12-15)

**Status: FINAL, 15 December 2026, about 09:35Z.** The owner answered the draft with "run now", which takes
every registered answer of the open questions (the last section says how each was settled). Nothing below has
run; the commit time of this text is the record, and the tool is committed after it and before any run. Drafted at 2026-12-15T09:11Z (read from the clock). Installed Claude Code: 2.1.347.

## Why

The build path of the skill has one test writer: Opus 5.5 at `high` plans and writes the whole suite
(`balanced`), and `agenting:bulk-coder` (Haiku 5.5, `medium`) codes against it. On 2026-11-15 the tests were
94% of a task's cost on that path (`REPORT-2026-11-15-coding.md`, section 8).

The owner asked on 2026-12-15 for a split, the way BDD and TDD split the work: the strong model writes the
scenarios and at least one acceptance test per scenario, a cheaper model writes the unit tests, the strong
model reviews them, and the cheap coder codes against all of them. The hope is a cheaper or faster path with
tests that are no worse. The skill carries it as a trial path, used only on request, until this eval decides.

## Question

Per task, and over the six tasks: does the split give correct code as often as one writer, with tests that
turn away correct code no more often, at a lower cost per correct task?

## What is reused from the coding experiment of 2026-11-14

- **The six tasks** `code-01` to `code-06`, as installed on 2026-11-14: the same start states, briefs, hidden
  tests and references (`evals/private/code/`). No task is added or replaced. The two large tasks of the
  Antigravity bench (`code-07`, `code-08`) are not part of this eval.
- **The hidden tests are the judge,** run in the same sandbox by `evals/probes/code_bench.py`. No judge model.
- **The fit check:** a suite is *fit* when it is red on the start state and, on the reference, it loads,
  collects at least one test and every test passes in two runs out of two.
- **The cross check and its copies:** the final copies of arms A and C of 2026-11-15 (90 copies, 88 of them
  correct). Every new suite is run on the same copies, so both arms are judged on identical code.
- **The one writer's suites:** the 12 stored suites of `opus-5-5@high` from step T (two a task), with their
  stored cost, their fit results (11 of 12 fit) and their stored cross results. Their prompt is the step-T
  instruction that `code_bench.py` still holds unchanged.
- **The coder's way of working:** arm B. The coder gets the brief and the suite's paths, may not change a
  locked file, and has at most three tries; the harness runs the check between tries.

## The two arms

| Arm | Who writes the tests | Who codes |
|---|---|---|
| **one-writer** | Opus 5.5 `high` writes the whole suite in one process (the stored step-T suites) | Haiku 5.5 `medium`, all tests locked, up to three tries |
| **split** | Step S: Opus 5.5 `high` writes `.feature` scenarios and at least one acceptance test per scenario; they are then locked. Step U: Sonnet 5.5 `high` writes the unit tests. Step R: Opus 5.5 `high` reviews the unit tests, one pass | Haiku 5.5 `medium`, all tests and scenarios locked, up to three tries |

**Step S, scenarios and acceptance tests.** A fresh copy of the start state. Opus writes one or more `.feature`
files in `features/` at the task's test folder, and acceptance tests in the project's own test style. An
acceptance test file has `acceptance` in its name (`test_acceptance_<x>.py`, `<x>.acceptance.test.ts`), and each
acceptance test carries a comment line `Scenario: <name>` that names the scenario it backs. The step's check,
up to three tries as in step T: every scenario is named by at least one acceptance test, and the acceptance
tests are red on the start state.

**Step U, unit tests.** The copy as step S left it. Sonnet gets the brief and the paths of the scenarios and
acceptance tests, which are locked. It writes unit test files (no `acceptance` in the name). Before every
check the locked files are put back, as in arm B. The check, up to three tries: at least one unit test file
the runner would run, red on the start state.

**Step R, the review, one pass.** Opus continues the session of its own step S (`claude -p --resume`), so it
reads the project from its cache, as a main chat would that wrote the scenarios itself. It gets the paths of
the unit tests and may change, add or delete unit test files only. One process, no retry. Locked files and
any source change are put back afterwards and counted.

**The split suite** is everything the three steps leave: scenarios, acceptance tests and reviewed unit tests.
It is given to the coder whether it is fit or not, because a team in the field has no reference to check it
against. The one-writer arm is treated the same way: each stored suite is given, the unfit one included.

**Coding, both arms.** Haiku 5.5 `medium`, arm B as on 2026-11-14: the suite (and, in the split, the
`.feature` files) locked, at most three tries, the hidden tests run after every try without telling the
model.

## Runs

| Arm | Suites a task | Coding runs a task | New model processes |
|---|---|---|---|
| one-writer | 2 (stored, not re-run) | 4 (each stored suite coded twice, all in round 1) | 24 coding runs |
| split | 3, a fourth if the spend allows (below) | 3, or 4 | 18 to 24 sets of S, U, R and one coding run |
| version check | 1 on `code-01`, 1 on `code-05` | none | 2 step-T runs of `opus-5-5@high` |

**Rounds.** Round n is split set n on every task. Round 1 also makes all 24 one-writer coding runs: on every
task, stored suite #1 is coded twice and stored suite #2 twice (about $0.67 in all). They are cheap, so they
all run first, and a cut round never shortens the one-writer arm: it always has 4 coding runs a task. A stop
cuts whole split rounds only. A round starts only when the projection says it fits under the spend stop.

**The version check.** The stored suites ran on Claude Code 2.1.325, which is no longer installed. Two fresh
`opus-5-5@high` step-T runs on the installed version, one on `code-01` and one on `code-05`, test whether the
stored cost still holds. **Reuse is valid** when each fresh run costs between 0.75 and 1.25 times its task's
stored mean ($0.63 to $1.06 on `code-01`, $0.49 to $0.82 on `code-05`). `code-03` is not checked: its two
stored runs ($1.68 and $3.79) both lie outside that band around their own mean ($2.05 to $3.42), so one fresh
run there could not tell drift from noise. Otherwise the stored costs are not valid, the one-writer arm needs
fresh suites (one a task and round, about $7.24 a round), and nothing more runs until the owner has decided.
The two fresh suites are reported and are not pooled with the stored ones.

## Measures

All per arm, per task and over the six tasks.

- **Correct:** every hidden test passes after the run's last try. Also *correct at the first try*.
- **Finished:** a try passed its check (the given suite) within three tries. **Escaped:** finished but not
  correct, as a share of finished runs.
- **Wrong rejections of correct copies, the 15 November rule (WR-fit):** over pairs of a fit suite and a
  correct stored copy, the share where the suite fails. Fewer than 10 pairs is "too few to tell". The
  one-writer's figure is stored: 12 of 161 pairs (7.5%).
- **The same over all suites, fit or not (WR-all):** the reading the owner's release of 2026-11-15 used. The
  one-writer's figure is stored: 27 of 176 pairs (15.3%). An unfit suite fails every correct copy, so WR-all
  counts both lapses seen on 2026-11-15 (outdated tests kept in a fit suite, and an unfit suite).
- **Wrong rejections inside a run:** checks in which the given suite failed a copy that the hidden tests
  passed. Reported, not in the rule.
- **Cost per correct task, list price (K):** every coding run is charged its own cost plus the cost of the
  suite it used (the stored cost for a one-writer suite; S, U and R for a split set). K is the sum over the
  arm's coding runs divided by its correct runs. A process of unknown cost is charged its cap, as before.
- **Wall minutes per task:** the durations of the processes of one path, one after another, plus the seconds
  of its test runs. Reported, not in the rule: here every step is a fresh process run in a row, and a live
  session would overlap or cache some of them.
- **Catches a wrong copy:** reported. Only 2 of the 90 stored copies are wrong, so it is "too few to tell" in
  both arms, as on 2026-11-15.

## Rules

Written before any run. First match wins.

0. **Too few rounds.** With fewer than three split rounds made on all six tasks, the result can be at most
   TRIAL.
1. **DROP** when the split is worse on quality, any of:
   - its share of correct runs is more than 10 points below the one-writer's;
   - more than 1 in 10 of its finished runs escaped;
   - its WR-all is more than 5 points above the one-writer's (above 20.3%);
   - its WR-fit is above 10% on at least 10 pairs, and above the one-writer's 7.5%.
2. **REPLACE** when K(split) is at most 0.75 times K(one-writer), and WR-fit is at most 10% on at least 10
   pairs. The `balanced` cell of "Plan a build and write its tests" becomes the split, with the owner's
   release. The 0.75 is the harness's usual bar: a move must save at least 25%.
3. **TRIAL** (the split stays a path on request) when K(split) is at most 1.25 times K(one-writer); or when
   the split is better on quality, its WR-all at least 5 points below the one-writer's (at most 10.3%), and
   K(split) is at most twice K(one-writer).
4. **DROP** otherwise.

**In every case:** `fast` and `cheapest` keep `sonnet`/`high` for the row, and "critical" keeps its cell.
The split is compared with the Opus writer only; its expected cost is about five times a stored Sonnet
`high` suite ($0.48). The stored Sonnet `high` figures (12 of 12 fit, WR-all 14%, and its 24 stored arm-B
coding runs, all correct) are printed beside the result as a reference, with no weight in the rule.

**Per task.** The report says when one task carries a verdict (on 2026-11-15, 72 of 74 wrong rejections
were on `code-05`).

## Expected cost, from the per-run costs of 2026-11-15

Every figure is a stored mean at list price from `code-runs.jsonl` (Claude Code 2.1.325). No process of the
split has run anywhere, so each step is estimated from the nearest stored process:

- **S** = the task's mean `opus-5-5@high` step-T run (Opus reads the project and writes tests; writing
  scenarios and fewer tests is assumed to cost about the same, because most of a run is reading).
- **U** = the task's mean `sonnet-5-5@high` step-T run.
- **R** = the task's `opus-5-5@high` arm-B coding run (Opus reads the brief, the tests and the source, and edits
  files). This is the estimate if the cache is warm, and it is not an upper bound: a resumed session carries all
  of step S's context, so every turn of R reads it. If the cache is cold, R writes that whole context again and
  can cost close to S itself (the worst case below).
- **C** = the task's mean `haiku-5-5@medium` arm-B run, retries included.

| Task | S | U | R | C | One split set (S+U+R+C) | One-writer path (stored suite + C) |
|---|---|---|---|---|---|---|
| `code-01` | $0.844 | $0.328 | $0.443 | $0.015 | $1.630 | $0.859 |
| `code-02` | $0.848 | $0.359 | $0.617 | $0.034 | $1.858 | $0.882 |
| `code-03` | $2.735 | $0.793 | $0.512 | $0.011 | $4.051 | $2.746 |
| `code-04` | $1.111 | $0.590 | $0.977 | $0.031 | $2.709 | $1.142 |
| `code-05` | $0.653 | $0.219 | $0.939 | $0.030 | $1.841 | $0.683 |
| `code-06` | $1.051 | $0.583 | $0.792 | $0.046 | $2.472 | $1.097 |
| **Sum** | $7.242 | $2.872 | $4.280 | $0.167 | **$14.561** | **$7.409** |

Example row, `code-01`: 0.844 + 0.328 + 0.443 + 0.015 = 1.630; one-writer 0.844 + 0.015 = 0.859.

**New spend, as registered.**

| Item | Arithmetic | Expected |
|---|---|---|
| Version check | 0.844 (`code-01`) + 0.653 (`code-05`) | $1.50 |
| Split, rounds 1 to 3 | 3 × 14.561 | $43.68 |
| One-writer coding, 4 runs a task | 4 × 0.167 (the stored suites cost nothing new) | $0.67 |
| **Total** | 1.497 + 43.683 + 0.668 | **$45.85** |
| Split round 4, only if it fits | 14.561 | ($14.56) |

**The cold-cache worst case.** If R costs as much as S, one split set over the six tasks is
7.242 + 2.872 + 7.242 + 0.167 = $17.52. After two such rounds the spend is 1.497 + 0.668 + 2 × 17.523 =
$37.21, and round 3 would bring it to $54.73, above the $53.50 stop. So round 3 is cut, and rule 0 caps the
result at TRIAL. Three rounds fit only if R stays well under S, which needs a warm cache.

**A warm cache is a precondition of R.** R starts as soon as U ends. When more than 5 minutes have passed
between the end of S's last process and the start of R, the resume counts as cold: R still runs, so the set
stays whole, but it is a deviation, recorded for that set and listed in the report.

**Variants not chosen, for comparison.**

| Variant | Arithmetic | Expected |
|---|---|---|
| Everything fresh, 4 rounds each arm | 4 × 14.561 + 4 × 7.409 | $87.88 |
| Two stored and two fresh one-writer suites a task, split 4 rounds | 4 × 14.561 + 2 × 7.242 + 4 × 0.167 | $73.40 |

**The cap and the stop.** The hard cap is **$60 at list price** for everything this eval spends, the pilot
and the version check included; the $80.00 of 2026-11-14 is not counted. The total is read from this eval's
own record before every process. One process runs at a time. A process may pass its own $6 cap by one turn,
put at $0.50 as on 2026-11-14. So **no process starts once the total reaches $53.50** (60 − 6 − 0.50), and the
spend stays under $60.

**When round 4 runs.** After round 3, only when the spend so far plus round 4's projection stays under $53.50.
With the registered plan that needs a measured split round of at most $12.83, about 12% under the estimate:
1.497 + 0.668 + 4 × r ≤ 53.50 gives r ≤ 12.83.

**Projections and cuts.** The spend is projected after the pilot and after every round, from the costs seen
so far. When a projection is above $53.50, rounds are cut from the end: round 4, then round 3 (rule 0 then
caps the result at TRIAL). If even two rounds do not fit, nothing more runs until the owner has decided. The
six tasks are never cut, and the report lists every run that was not made.

**Time,** from the stored durations (Opus step T 216 s, Sonnet step T 131 s, Opus arm B 90 s, Haiku arm B
72 s, about 3 s a test run): a split set about 9 minutes, 18 sets about 2.7 hours, the one-writer coding
about 30 minutes, the fit and cross checks about 35 minutes (no model). About 4 hours in all, one process at
a time.

## What to expect, written before the runs

- **Cost: the split is expected to cost about twice the one writer,** $14.56 against $7.41 over the six
  tasks, $2.43 against $1.23 a task. Opus is started twice, and Sonnet's suite is added rather than
  replacing anything. Rule 2 (REPLACE) needs K(split) at most $0.93 a task. With U and C at their stored
  means ($0.48 and $0.03), S and R together would have to cost at most about $0.42 a task, less than the
  cheapest single Opus process stored on these tasks ($0.44). **REPLACE is not expected.**
- **Quality: no difference in correct or escaped runs is expected.** On 2026-11-15, 90 of 90 arm-B runs were
  correct and none escaped. The six tasks sit at the ceiling for these coders.
- **WR-all is where a difference can show,** on `code-03` and `code-05`, the two tasks where a writer left the
  project's tests outdated on 2026-11-15. A review step could catch that; it could also miss it.
- **Expected verdict:** TRIAL if the split's WR-all is at most 10.3% and its cost at most twice the one
  writer's (the estimate is $2.43 against a bar of $2.47, so this is close); DROP otherwise.
- **That edge is inside the noise.** $2.43 is 1.7% under the bar of $2.47. The version check allows the
  stored Opus cost to be off by 25%, and `code-03` alone has stored runs that differ by more than a factor of
  two. When K(split) ends near twice K(one-writer), the cost bar cannot settle TRIAL against DROP, and the
  report says the verdict sits at the edge.

## What two to four runs a task can and cannot show

**Can show:**

- A cost gap of the expected size. Stored costs of one cell on one task differ little between runs (for
  example $0.83 and $0.86 for Opus step T on `code-01`), with one exception, `code-03` ($1.68 and $3.79). A
  ratio near 2 between the arms is far larger than that noise. Which side of exactly 2 it lands on is not
  (see "That edge is inside the noise" above).
- A large gap in WR-all, which rests on about 15 correct copies a suite, so about 270 pairs for 18 split
  suites.
- Whether the review step changes the unit tests at all, and how often.

**Cannot show:**

- **A difference in correct or escaped runs.** With near-ceiling coders, one run moves a task's share by 25
  to 33 points and the six tasks may give no wrong run in either arm.
- **Whether the split catches wrong code better.** Only 2 stored copies are wrong.
- **A small gap in test quality.** On 2026-11-15 one suite moved a cell's rate of wrong rejections by up to 7
  points. With 2 one-writer suites and 3 or 4 split suites a task, one suite more or less on either side can
  change the order.
- **The main chat's cache.** The owner's version of the split runs steps S and R in the main chat, which has
  already read the project. Here step S is a fresh process; only R reuses S's cache. The one-writer arm is a
  fresh process too, so the comparison is fair, but neither arm shows what a long main chat pays.
- **A larger feature or a vague brief.** Each brief already names the files and every name the hidden tests
  need; it is a finished plan. Changes are 29 to 174 source lines in one to five files.

## Limits known beforehand

1. **The one writer's suite figures are known before these rules:** 11 of 12 fit, WR-fit 7.5%, WR-all 15.3%,
   cost $1.21 a suite. The bars above are fixed numbers set with that knowledge.
2. **Two Claude Code versions.** The stored one-writer suites ran on 2.1.325, every new run on the installed
   version (2.1.347 today). The version check tests the cost, not the quality of the suites.
3. **The arms have different numbers of suites a task:** 2 for the one writer, 3 or 4 for the split. Coding
   runs a task: 4 for the one writer, 3 or 4 for the split.
4. **The step estimates are guesses from the nearest stored process.** The pilot measures them.
5. **Six tasks from the owner's projects,** two in Python and four in TypeScript. The tasks, not the runs, are
   the sample.
6. **The coder cannot run tests itself;** it hears from its tests between tries, as on 2026-11-14.
7. **The `Scenario:` comment check proves only that every scenario is named by an acceptance test,** not that
   the test checks what the scenario says. The tool also cannot tell a unit test from an acceptance test
   except by the file name.
8. **List price is the yardstick.** How a subscription counts each model is not published.
9. **The sandbox guards against accidents, not against an adversary.**

## How the runs are made

**What exists and is reused as it is:** the task records and trees, the sandboxed test runner, the fit check,
the cross check's copies, the stored suites and their cross results, arm B's lock-and-retry loop, the spend
stop read from a record, the API-error waits, and `selftest`.

**What would need building** (none of it exists; the tool's own tests and a scenario for each behaviour in
`features/` come with it, as the repository's rules ask):

1. **Step S** in `code_bench.py`: an instruction of its own, `.feature` files kept and locked beside the test
   files (today a file outside the test patterns is dropped as a non-test change), the acceptance-file name
   rule, the `Scenario:` coverage check, and red-first on the acceptance tests.
2. **Step U:** an instruction of its own, the scenarios and acceptance tests locked as in arm B, red-first on
   the unit test files.
3. **Step R:** a resumed process (`claude -p --resume <session of step S>`). `evalkit.py`'s launcher has no
   resume today. It must also record the time from the end of S's last process to the start of R, and mark
   the resume cold above 5 minutes (the default cache life; a step U of about 2 minutes usually fits, its
   stored maximum of 261 s nearly does not).
4. **Coding against a named suite:** arm B gives each task its one fixed given suite (`given.json`). This
   eval needs "the suite of this set" for the split and "stored suite #1 or #2" for the one writer, unfit
   suites included.
5. **The fit check and the cross check for split suites,** reusing the stored cross results of the one-writer
   suites.
6. **A record and a spend total of its own:** `evals/results/split-runs.jsonl`, through the same
   `public_line` rule (task code, arm, step, cell, round, try, a word from a fixed list and numbers; no path,
   no test or scenario name, no output text), so the record of 2026-11-14 and its analysis stay untouched.
   Everything else goes under `evals/private/code/split/`.
7. **The version rule:** today every model command demands 2.1.325, which is no longer installed. This eval
   takes the installed version, records it, and stops when it changes between invocations.
8. **An analysis script** that applies these rules from the public record alone, the stored one-writer figures
   read from `code-runs.jsonl`.

**Order of the record:** these rules, final and committed; then the tool and its analysis, with tests,
committed before any run; then the version check; then the pilot on `code-01` (one split set and the
task's four one-writer coding runs, both part of round 1); then the rest of round 1, rounds 2 and 3, and round
4 if it fits; then the fit and cross checks; then the report.

**Operating rules.** The advisor is off for every process. The automatic updater is off. The tool shares
`evalkit.py`'s lock. It is a heavy job for the Mac's memory guard: it does not run while a test suite or another
Claude bench runs. It may run while the Antigravity bench runs (settled 15 December: the two use different locks,
and the memory guard's own low-memory check still refuses a start under pressure); the record notes each process
that overlapped an Antigravity unit, and wall minutes carry no weight in the rule. `evals/private/` is never committed, and nothing from it goes into a
test, a fixture or a public file.

## Open questions, and how each was settled (15 December 2026)

Settled by the owner's "run now", which takes the registered answer of each: 1, three split rounds, a fourth only
if it fits under the stop, cap $60; 2, the stored one-writer suites are reused, subject to the version check;
3, step R resumed, a warm cache a precondition, a cold resume run and counted as a deviation; 4, REPLACE keeps the
25% saving bar; 5, wall minutes are reported and carry no weight; 6, one process at a time; 7, the file-name rule
and the `Scenario:` comment as written; 8, the coder sees the `.feature` files, locked; 9, checked: the two stored
step-T runs of `opus-5-5@high` on `code-05` cost $0.616 and $0.690, both inside 0.75 to 1.25 times their mean
($0.653, band $0.49 to $0.82); 10, no tie zone: the 2x bar is a hard line, and a K ratio between 1.9 and 2.1 is
reported as "at the edge, inside the noise" beside the verdict.

The questions as drafted:

1. **The budget does not fit four split runs a task.** At the stored costs, four split rounds alone are
   $58.24 against the $60 cap. Registered: three rounds, a fourth only if the costs come in about 12% under
   the estimate. Keep that, raise the cap (four rounds need at least $67 with this stop: 60.41 + 6.50; about
   $76 with room for the estimates to be 15% low), or cut tasks?
2. **Reuse the stored one-writer suites,** or write fresh ones on the installed version (about $7.24 a
   round, which leaves two rounds a task under $60)?
3. **Step R as a resumed session** (the owner's picture: the main chat keeps its cache) or as a fresh process
   (simpler to build)? The cost risk: R carries all of S's context, and with a cold cache it can cost close to
   S. Then a set costs about $17.52, not $14.56, and round 3 no longer fits under the stop (see the cold-cache
   worst case). Registered: resumed, a warm cache as a precondition, a cold resume run and counted as a
   deviation.
4. **The cost bar of REPLACE.** By the arithmetic above it is out of reach on these tasks. Keep the usual 25%
   saving, or let a quality gain replace the row at a higher cost (and how much higher)?
5. **Should wall minutes count in the rule?** In this harness the split has three test-writing steps in a
   row against one, so it is expected to be slower: about 8.5 minutes against 5 a task (216 + 131 + 90 + 72
   seconds against 216 + 72).
6. **One process at a time** (stop at $53.50, about 4 hours), or two (stop at $47, about 2 hours, and round 3
   then likely cut)?
7. **The file-name rule for acceptance tests** (`acceptance` in the name) and the `Scenario:` comment: fit for
   the projects' test styles, or another marker?
8. **Does the coder see the `.feature` files?** Registered: yes, locked, as the skill's trial path says.
9. **The version check's band** (0.75 to 1.25 times the stored mean, on `code-01` and `code-05`). Before this
   is final, confirm that both stored Opus step-T runs of `code-05` sit inside that band around their own
   mean, as those of `code-01` do; if they do not, the check would fail on noise alone.
10. **A tie zone at the 2x bar?** The expected K ratio (1.97) is inside the noise of the 2x bar. Keep the bar as
    a hard line and report the edge, or register a zone (for example 1.9 to 2.1) in which the result is TRIAL
    only with the owner's release?

## Deviation: the cap is raised to $100 (15 December 2026, about 14:00, the owner)

The pilot on code-01 cost more than registered: the split set $2.92 against $1.63, mostly step R ($1.29 against
$0.44; the resume ran warm, 64 s after S). Scaled by those ratios, round 1 ends at about $29 and rounds 2 and 3 at
about $25 each, so only round 1 fitted under the $53.50 stop. The owner said to proceed with rounds 2 and 3. The
hard cap is now **$100** and the stop **$93.50** (100 - 6 - 0.50, the same rule). Round 4 is not run whatever
the projection says: the owner approved rounds 2 and 3 only. Everything else in these rules stands.
