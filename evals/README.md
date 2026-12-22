# evals: measuring which (model, effort) cell can carry each routing row

The routing table in `skills/agenting/SKILL.md` assigns each kind of delegated
job a model and an effort. This directory measures whether a cheaper cell can do
a job as well as the current one, and keeps the evidence so that **a new model
release costs only the runs that are missing**, never a full re-test.

Everything here is stdlib Python plus the `claude` CLI. No API key is needed:
runs go through `claude -p` on the user's own login.

## Vocabulary

| Term | Meaning |
|---|---|
| **row** | One job type from the routing table (`rows.json`). Seven of them. |
| **cell** | A model plus an effort, e.g. `opus-5-5@xhigh` (`cells.json`). |
| **task** | One concrete, gradable job for a row: a prompt, optional material, a ground truth and a grader. |
| **run** | One cell attempting one task once. Three repeats per (task, cell) by default, because one run of one model is noisy: a probe on 2026-10-05 had Opus 5.5 answer 115, 116 and 115 at low, medium and xhigh on the same question. |
| **screening** | The first round: one task per row, every cell in the row's grid. |
| **confirmation** | A second, larger round on new tasks for a candidate that survived screening on a silent-damage row. |
| **harness version** | An integer in `harness.json`. Bumped when the runner prompt or flags change, which invalidates every stored run. |
| **task hash** | sha256 over a task's prompt and material. Changes when either changes, which invalidates that task's runs only. |

## Layout

```
evals/
  README.md            this file
  harness.json         harness version, runner flags + system prompt, judge pin, repeats
  cells.json           every cell: exact model id, effort, list price (dated)
  rows.json            the rows: tier, baseline cell, grid, task ids (a row may have no tasks yet: `review`)
  tasks.json           PUBLIC manifest of tasks (id, row, grading, task hash). Generated.
  evalkit.py           the CLI (plan, run, judge, grade, report, decide, selfcheck, manifest, status, sanitize)
                       `judge --judge-cell <cell>` judges with that cell for one invocation (a second judge, stored as `judge:<cell>:...` beside the pinned judge's scores; `harness.json` is not edited and status, report, decide and grade ignore it)
  research/            dated research notes (primary-source facts)
  results/
    runs.jsonl         PUBLIC, append-only: one line per run (cost, tokens, model verified). No content.
    scores.jsonl       PUBLIC, append-only: one line per grading of a run. Counts only, no content.
    REPORT-*.md        dated findings and the decision taken
  private/             GITIGNORED. Real project material lives here and must never be committed.
    tasks/<id>/        task.json, prompt.md, material/, truth.json, grader.py, rubric.md (judge rows)
    answers/<run_id>.json   the subject's full answer, the usage block
    work/              per-run scratch directories, deleted after each run
```

`private/` holds copies of real files from the owner's projects (Turkish MEB
content, game code). The plugin repo is public, so nothing in `private/` is ever
committed, and `runs.jsonl` / `scores.jsonl` carry numbers only. **If `private/`
is lost, the stored scores stay valid evidence but cannot be re-graded or
extended with new tasks.** Back it up like any other working data.

## How a run executes (the instrument)

Why not Workflow subagents: the 2026-10-05 smoke test showed Workflow subagents
inherit the session's context (they described the main conversation's request)
and carry an `advisor` tool that consults a stronger model. Either would
contaminate a capability measurement, and the effort a subagent runs at cannot
be read from inside it. `claude -p --restricted` in an empty directory sees no
CLAUDE.md, memory, hooks, skills or plugins (the advisor needs its own switch: see
"The advisor" below), and returns the exact cost,
token and thinking-token counts and the model that answered.

One run is one process:

```
claude -p <prompt> --model <cell.model_id> [--effort <cell.effort>] \
  --restricted --strict-mcp-config --no-session-persistence --disable-slash-commands \
  --tools "<Read,Grep,Glob | empty>" --system-prompt <harness system prompt + cell.system_append, if any> \
  --max-budget-usd <cap> --output-format json
```

with the working directory set to a fresh copy of the task's `material/` (the
truth and grader are never in it). The default Claude Code system prompt makes
models try to call tools that are absent, so the harness replaces it with a
short neutral one (stored in `harness.json`, part of the harness version).

A run is **valid** only if: the process exited normally, the JSON parsed,
`is_error` is false, and `modelUsage` names exactly the cell's `model_id`
(an alias that drifted to a newer model must not be recorded under the old
cell; a cell with an advisor may also show the advisor's model, see "The advisor"). Invalid runs are logged with `valid:false`, are not counted, and
`plan` re-issues them (at most 2 retries). **An API or infrastructure error never uses up a retry**: `infra_error()` in `evalkit.py` is true for an invalid attempt with a non-null `api_error_status`, or a reason starting `spawn failed`, or a reason `is_error` / `exit_code=...` with no output (`output_tokens` 0 or null, on a line that has the `stop_reason` field) that is not a refusal; a timeout, `json_parse`, `model_mismatch` or a refusal is never one. A slot with only such errors is always re-issued (`plan` counts them), and `run` stops launching on the first one, prints `stopping: API or infrastructure error on <task> <cell> #<n> (...)` and exits 3.

**Haiku 4.5 ignores effort.** Probe 2026-10-05: 15,259 thinking tokens at `low`,
18,149 at `xhigh` on one prompt. Its cell has `effort: null` and the runner
omits `--effort`. For Haiku 4.5, `haiku/low` in the plugin was just `haiku`.

**Haiku 5.5 honours effort** (2026-10-09), so its four cells (`haiku-5-5@low` to
`@xhigh`) carry a real `effort`: on verify-01 the mean thinking tokens were 3.7k at
`low`, 5.1k at `medium` and 8.5k at `high`. The `haiku` alias moved to Haiku 5.5 in CLI
2.1.295, so any pin of `haiku` now means `claude-haiku-5-5`; evidence recorded under
`haiku-4-5` no longer describes what a `haiku` pin runs.

**Answer protocol.** Every prompt ends by requiring the final answer between two
marker lines, `===ANSWER===` and `===END===`. The runner extracts the last such
block from the final text. A missing block is a graded failure (score 0), not an
invalid run.

## Task format (private)

`private/tasks/<id>/`:

| File | Contents |
|---|---|
| `task.json` | `{"id","row","phase":"screening"|"confirmation","title","delivery":"files"|"inline","pass_threshold":0..1,"pass_rule":"human-readable","grading":{"type":"code"|"judge","rubric":"rubric.md"|null},"notes":"how built, what is planted"}` |
| `prompt.md` | The exact user prompt. For `files` delivery it names the files in the working directory and says to work only from them. Ends with the answer protocol. Must not hint that this is a test or reveal the truth. |
| `material/` | Files copied into the run's working directory. Empty for `inline` delivery (content is in the prompt). |
| `truth.json` | Ground truth. Computed by script where it can be, otherwise planted and independently audited. |
| `grader.py` | **Code tasks:** `def grade(answer: str, truth: dict) -> {"score": float 0..1, "passed": bool, "details": {...}}`. **Judge tasks:** `def score_judgment(judgment: dict, truth: dict) -> {"score","passed","details"}`, so the arithmetic is code and only the reading is the judge's. Stdlib only. `details` holds counts, never answer text. `passed` follows the task's `pass_rule` (for plain score tasks, `score >= pass_threshold`; a composite rule such as "zero invented answers AND at least 11 of 12 correct" is allowed). |
| `rubric.md` | Judge tasks only: the frozen rubric, reference key points included, and the exact JSON the judge must return. |
| `fixtures/` | Code tasks: `perfect.txt` (must score 1.0 and pass) and `flawed_*.txt` (each must fail). Judge tasks: `judgment_perfect.json` and `judgment_flawed_*.json`. Used by `evalkit.py selfcheck`. |

Thresholds are set **before** any run and recorded in `task.json`.

## Result formats (public, append-only)

`results/runs.jsonl`, one object per run:

```
{"run_id","harness_version","task_id","task_hash","cell_id","cell_hash","repeat",
 "model_id_expected","model_id_observed","valid","invalid_reason",
 "effort","input_tokens","output_tokens","thinking_tokens","cache_read_tokens",
 "cost_usd","duration_ms","num_turns","stop_reason","safety_stops","api_error_status","cli_version","ts"}
```

`cost_usd` is `null` with `"cost_unknown": true` when a run was killed or its output
could not be parsed (it is then charged to `--max-usd` at the per-run cap, never
counted as free). `cli_version` is `claude --version` at the time of the run.
`stop_reason` (string or null) and `safety_stops` (integer, 0 when absent) are the CLI result JSON's top-level fields of the same name, kept for valid and invalid attempts whose JSON parsed; a safety-classifier refusal shows up as `stop_reason` `"refusal"` or `safety_stops` above 0, which tells it apart from a rate limit. `api_error_status` (integer or null) is the CLI's HTTP status of an API error (429, 529). Lines written before 2026-11-13 lack all three fields: read them as null, 0 and null.

`run_id = sha1("{harness_version}|{task_id}|{task_hash}|{cell_hash}|{repeat}")[:16]`, where `cell_hash` is the sha8 of the canonical JSON of `{cell_id, model_id, effort, system_append}`. A cell with an `advisor` object adds that object to the identity; a cell without one hashes exactly as before, so no stored run id moved. Changing any of those re-runs that cell only; a new prompt-variant cell (e.g. `sonnet-5-5@low+think`) is just another cell.

`results/scores.jsonl`, one object per grading of a run. It is public, so `details`
keeps only scalar aggregates (counts, booleans, short strings); `evalkit.py
sanitize` strips dict and list values from older lines, and `grade`/`judge`
never write them:

```
{"run_id","grader_id","score","passed","details","ts"}
```

`grader_id` is `code:<sha8 of grader.py + threshold>` or
`judge:<judge_cell>:<sha8 of rubric>:<pass index>`. A run's effective score is
its latest score for the task's *current* grader id (judge rows: the mean of the
judge passes). Re-grading appends; it never edits, and never re-runs a cell.

## What counts as "already tested" (the no-retest rule)

A (task, cell, repeat) is skipped by `plan` if `runs.jsonl` holds a **valid** run
with the same `run_id`. It is re-run only when:

1. the harness version changed (runner prompt or flags), or
2. the task hash changed (prompt or material), or
3. the cell's definition changed (`model_id`, `effort` or `system_append`: its `cell_hash`).

A changed **grader** or **rubric** triggers re-grading of stored answers, not
re-running. A changed **judge** does the same. Keep the judge pinned
(`harness.json`) so scores stay comparable across model releases: when Fable 5.5
ships it becomes a cell to test, not the new judge, unless you accept re-grading
every stored judge-row answer with it.

## Operating notes

- `run`, `judge`, `grade` and `sanitize` take one exclusive lock
  (`results/.evalkit.lock`); a second concurrent invocation exits with code 2.
  Each run gets its own scratch directory.
- `report` defaults to `--phase screening`, because mixing screening and
  confirmation runs makes cell costs incomparable; `--phase all` warns. Its
  `tasks` column says how many distinct tasks back each cell's numbers.
- `decide` marks a result `(provisional)` when any candidate still has missing
  runs: an unmeasured cell could be the cheaper one. Fill the grid before
  acting on a provisional recommendation.
- `tasks.json` is public: each entry's `pass_rule` is the task's
  `pass_rule_public` if it has one, else `score >= <threshold>`.

## Adding a model (the whole procedure)

0. `rows.json`: first bring every row's `baseline` up to date with the routing table
   (the cell the plugin actually uses today). A stale baseline makes `decide` compare the
   newcomer with the wrong cost and pass record. Baseline is not part of `run_id`, so this
   invalidates no stored run.
1. `cells.json`: add its cells (exact `model_id`, `effort`, dated price). A model priced by
   prompt length (Haiku 5.5: 5x per token over 100,000 prompt tokens) gets both rates in
   `price`; measured `cost_usd` already includes the tier, so decisions are unaffected.
2. `rows.json`: add the cells to the grids where they compete (`role` says why).
3. `python3 evals/evalkit.py plan` lists exactly the missing runs. Read it.
4. `python3 evals/evalkit.py run` (screening tasks by default; `--phase confirmation` for the second round), then `judge` for judge rows. `grade` re-grades stored answers of code tasks after a grader change, with no model call.
5. `python3 evals/evalkit.py report` and `decide`.
6. Edit the routing table only where `decide` says a row moves; write the dated
   findings to `results/REPORT-<date>.md`.

**Authoring new tasks.** `load_tasks` scans `private/tasks/` directly, so a half-built task
there is picked up by `plan` and `run`. Build in `private/staging/<id>/` and move the finished
directory into `private/tasks/<id>/`; then `python3 evals/evalkit.py manifest`, `selfcheck`, and
add the id to the row's `tasks` list in `rows.json`. Task scripts must resolve paths from
`__file__`, so they work from either location. An independent reviewer should recompute the
truth by a different method before the task is used (the 2026-10-09 round did, and it found
a missing fixture on scan-03).

**Vetting a candidate the bar accepts.** The bar compares cells over three runs per task, and a
silent-damage candidate is the best of several cells, so a clean sheet can be luck (on
2026-10-09 `haiku-5-5@medium` passed synthesize-01 3 of 3 and then 3 of 6 on the confirmation
tasks; verify-02 fooled three of twelve Haiku 5.5 runs spread across four efforts). Extra
repeats (`run --repeats N`, which adds runs `#4..N` only) may be added for a candidate the
bar accepts, under a stopping rule written down BEFORE the extra runs, with the time it was written
(on 2026-10-09 the rules file was saved after some extensions had run, and the audit caught it):
adopt only if the cell stays perfect across all of them. Extra repeats can only turn a MOVE into a KEEP, never the
other way, and `decide` still reads the first three.

Alias drift matters: the plugin's pins use `haiku` / `sonnet` / `opus`. When a
release moves an alias, every pin silently changes meaning. The harness records
exact model ids precisely so that is detectable.

## The decision bar (`evalkit.py decide`)

Rows come in two tiers, by what a confident wrong answer costs:

- **silent-damage** (classify/judge, synthesize, don't-guess, adversarial verify):
  a wrong answer spreads unnoticed. A cheaper cell qualifies only if it **passes
  every screening run** and then **passes every run of the confirmation tasks**
  (at least `confirmation_tasks_min` new tasks, `--phase confirmation`, run for
  the candidate only). Confirmation is required whether or not the baseline was
  perfect. Ties and doubt keep the baseline.
- **noticed-immediately** (scan, cleanup, read-and-report): a wrong answer shows
  up fast. A cheaper cell qualifies if its failed screening runs are at most the
  baseline's plus `noticed_extra_misses`, and it does not itself fail its row
  (pass rate at least 0.5).

Shared rules:

- "Cheaper" means strictly lower **measured** mean `cost_usd` per run over the
  row's screening runs, not list price: a lower effort can still cost more if
  the model compensates with more tokens. Equal cost is not cheaper.
- A move must also save at least `decision.min_saving_fraction` (0.25 in
  `harness.json`) of the baseline's measured cost per run, unless the baseline
  itself fails its row. Below that, run-to-run cost noise (about 10% between
  repeats in the 2026-10-06 sweep) and the work of changing and re-validating a
  pin outweigh the saving; such a candidate is reported as `cheaper by only N%`
  and no confirmation runs are spent on it.
- Any non-baseline grid cell is a candidate, whatever its `role`. The role `advisor_pairing`
  (a cheaper cell given the advisor) is treated like `model_down`: a cheaper candidate,
  compared on its measured `cost_usd`, which includes the advisor's share.
- A silent-damage baseline **fails its row** if it misses any screening run; a
  noticed baseline fails if its screening pass rate is below 0.5. Then, if no
  candidate qualifies, the output is `BASELINE_FAILS` naming the cheapest
  measured up-cell (role `up_reference` or `ceiling`) that passes by the same
  standard, or `null` if none does.
- Outputs: `KEEP`, `MOVE_TO <cell>`, `NEEDS_CONFIRMATION <cell> [missing runs]`,
  `BASELINE_FAILS <cell|null>`, `INSUFFICIENT_DATA` (baseline lacks its complete
  screening runs, no candidate is complete, or a run is ungraded).

## The advisor

Measured 2026-11-13 (Claude Code 2.1.323): a `claude -p` child can call a server-side advisor when the user's
settings name one (`advisorModel`). The advisor is not in the child's tool list, so `--tools Read,Grep,Glob`
does not stop it, and `--restricted` does not either. A call shows as a second model in `modelUsage`, and the
run's cost includes the advisor's share. An advised run is a different thing from a plain run of the same
cell, so it must never happen by accident.

- **The rule.** Every claude child the harness starts (model runs, judge calls, and the `ux_blind` designer,
  builder and judge children, which go through the same launcher) gets `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`
  in its environment, whatever the parent's value is (absent, `0` or empty). The stored runs before this
  change were checked: none called an advisor.
- **The one exception.** A cell may carry `"advisor": {"setting": "<value for advisorModel>", "model_id":
  "<the id the advisor's usage is reported under>"}`, for example `{"setting": "fable", "model_id":
  "claude-fable-5-2"}` on `sonnet-5-5@xhigh+fable-advisor`. For such a cell the switch is removed from the
  child's environment and the command line gains `--settings '{"advisorModel": "<setting>"}'`.
- **Validity.** A run of an advisor cell is valid when the models in `modelUsage` are exactly the cell's own
  model, or exactly the cell's own model plus the advisor's `model_id` (a run in which the advisor was never
  called is still valid). Any other extra model is a `model_mismatch`. A cell without an advisor keeps the
  exact rule above, so the advisor's model there is a `model_mismatch` too.
- **A failed call leaves no trace in a run line.** A run in which the model called the advisor and the call
  failed or timed out looks exactly like a run that never called it. The four advisor cells of 2026-11-14
  therefore ask the model for one status line before its answer block (`ADVISOR: answered`, `ADVISOR: failed` or
  `ADVISOR: not called`); `evals/probes/advisor_pairs_analysis.py` reads it from the private answer file and
  reports counts only.
- **Run-line fields, advisor cells only:** `advisor_model_id` (the expected id), `advisor_called` (true when
  that id is in `modelUsage`) and `advisor_cost_usd` (its `costUSD` from `modelUsage`, or null).
  `cost_usd` stays the CLI's total, which already includes the advisor; the token fields stay the cell's own
  model's.

## The coding experiment (`probes/code_bench.py`)

A side tool for the pre-registered coding experiment of 2026-11-14
(`results/PREREGISTERED-2026-11-14-coding.md`): who writes the tests and who writes the code. It uses
`evalkit.py`'s launcher, per-process cost cap and lock, so the two never run at the same time.

- **What is different from `evalkit.py run`.** The model gets write tools (read, search, write, edit; it can
  run nothing) inside a throwaway copy of a project. The tool then runs the tests itself, in a macOS sandbox:
  no network, no write outside the copy, no reading of file contents under the home folder, no signal to an
  outside process, a time limit and an output limit. macOS only.
- **`selftest`** proves the sandbox with canary tests (a network call, a write outside, a read in the home
  folder, a signal to an outside process). Every other command runs it first and refuses to go on when a
  canary gets through.
- **Private:** `private/code/` (task records, briefs, start and reference trees, hidden tests, suites, runs,
  and `attempts.jsonl` with the test output).
- **Public:** `results/code-runs.jsonl`, one line per model process and per test run: task code, cell, arm,
  run, try, a word from a fixed list, and numbers. No path, no test name, no output text.
- **`probes/code_bench_analysis.py`** applies the rules to the public file alone.
- **Report:** `results/REPORT-2026-11-15-coding.md`. The vehicle test of its Addendum 5 (cheap workers started
  as single `Agent` calls against one Workflow, in a live session) has its own public record,
  `results/vehicle-runs.jsonl`: one line per worker, numbers only.
- **`results/REPORT-2026-11-15-fast-column.md`** reads the stored runs of the nine document rows by the
  owner's bar for `fast`. No model was run for it.
- Commands, the exact reading of every test runner's result, and the limits: the docstrings of the two files.
- **A fresh step-T round** (`--round NAME`, for the balanced re-check, `results/PREREGISTERED-2026-12-16-balanced-recheck.md`):
  the same six tasks (code-01 to code-06), `opus-5-5@high` (baseline), `opus-5-5@low` and `opus-5-5@medium`, two
  runs each, none taken from a stored suite. The round's suites live under `private/code/rounds/<NAME>/`, every
  public and private line carries `"round_tag": NAME`, and its spend counts only its own lines (the plan's lines and
  `code-runs.jsonl`'s old spend never count against it). It runs on today's Claude Code (the version is recorded in
  each model line) and needs `--max-usd`. Order: `write-tests --round NAME --max-usd N` (one invocation can be
  stopped and repeated; made suites are kept), `fix-suites --round NAME` (fit: red on the start state, the reference
  twice), `cross --round NAME` (the round's fit suites on the stored copies of arms A and C, read only: catches and
  wrong rejections; no given suite is fixed), then `python3 evals/probes/code_bench_analysis.py --round NAME [--json]`
  (usable suites, catch and wrong-rejection rates, cost and time per suite and per task, each cell against the
  baseline; it decides nothing). Cost bound: `--max-usd` on `write-tests` (no process starts at or above it; with `--jobs`
  N up to N processes of the harness's $6 cap can still be in flight) and `plan --round NAME --max-usd N` for the spend so
  far and the projection. The plain plan's analysis and the split-tests analysis skip round lines.
- **Two checks of a round's test suites** (the same prereg, its deviation of 17 December 2026), both after `fix-suites --round`:
  - **Planted bugs**, no model call: `python3 evals/probes/suite_mutants.py run --round NAME [--task CODE] [--jobs N]` makes at
    most 30 one-point changes a task in the lines the reference added or altered, keeps as bugs those that the hidden
    tests reject, and runs every fit suite on each. It can be stopped and repeated. `plan --round NAME` counts without
    running a test; `report --round NAME [--json]` gives the share caught per cell and task, and PASS for a candidate at
    most 10 points below `opus-5-5@high`. Its record is private (`private/code/rounds/<NAME>/mutants.json`); it has its own
    lock and writes nothing to `results/`.
  - **Coding**: `python3 evals/probes/code_bench.py code --round NAME --max-usd N` has `haiku-5-5@medium` code in arm B against
    each fit suite of the round, two runs a suite, at most three tries. `--max-usd` is the stop of the whole round, so
    the cost of step T counts in it. Every line names the suite. `code_bench_analysis.py --round NAME` then shows the
    correct and escaped shares per suite-writing cell, and PASS for a candidate within 5 points of `opus-5-5@high` on both.

## The split-tests eval (`probes/split_bench.py`)

A side tool for the pre-registered eval of 2026-12-15 (`results/PREREGISTERED-2026-12-15-split-tests.md`, FINAL):
one test writer (Opus 5.5 `high` writes the whole suite) against split test writing (Opus writes `.feature`
scenarios and acceptance tests, Sonnet 5.5 `high` the unit tests, Opus reviews them by resuming its own session),
both coded by Haiku 5.5 `medium` in arm B. It imports `code_bench.py` (sandboxed runner, self-test, trees, task
records, arm-B loop, spend reading, launcher) and changes nothing there; it shares evalkit's lock.

- **Commands,** in the order the lead runs them: `plan` (every step's projected cost and the rounds against the
  stop; no model), `selftest`, `version-check --max-usd 53.5` (two fresh `opus-5-5@high` step-T runs on `code-01`
  and `code-05`; valid when each costs 0.75 to 1.25 times its stored mean), `run --round 1 --task code-01 --max-usd
  53.5` (the pilot), `run --round 1`, `run --round 2`, `run --round 3`, `run --round 4` (each starts only when its
  projection fits), `fit`, `cross`, `analyze`; `status` at any time.
- **Spend:** this eval's own record only; cap $100, no process starts at $93.50 (the default and the maximum of
  `--max-usd`), one process at a time. The cap was $60 (stop $53.50) until the owner raised it on 15 December 2026,
  after the pilot, so that rounds 2 and 3 run.
- **Step R** is `claude -p --resume <session of step S>` in the same folder; the gap from S's last process is
  recorded, above 300 s the resume is `cold` (a deviation, counted). A resume that never ran (no JSON, or
  is_error with no output and no API status, as when no session is found) is not retried: its line says
  `failed`, the set is not stored and the command ends with error `resume_failed` (exit 2); the next
  invocation makes the set again from step S. An invalid R that did run (a timeout, a refusal) is stored as
  the one review.
- **Cuts:** a set is stored only after step R, so any stop inside a set (API errors, the spend stop, a version
  change, `check_infra`, a failed resume, Ctrl-C) makes it again from step S next time; every stop ends the
  whole command. `plan` and `status` print the spend on cut units (made again, and not yet made again).
- **Version rule:** the installed `claude --version` is recorded on every model line; a change from the record, or
  during an invocation, stops the command (`version_changed`).
- **Antigravity overlap:** each model line says whether a process with `agy_s.py run` or the pinned
  `private/agy-bin/` in its command was running (a read-only `ps` listing).
- **Private:** `private/code/split/` (version-check suites, split sets, coding runs, `cross.json`, `attempts.jsonl`).
- **Public:** `results/split-runs.jsonl`, one line per model process and per test run: task code, arm, step, cell,
  round, run, try, a word from a fixed list and numbers. No path, no test or scenario name, no output text.
- **`probes/split_bench_analysis.py`** applies the rules (0 to 4) to `split-runs.jsonl` and, read only,
  `code-runs.jsonl` (the one writer's stored suites, fit and cross results, the copies).
- Readings the rules leave open, and the exit codes: the docstrings of the two files.

## The blind UI/UX comparison (`probes/ux_blind.py`)

A side tool for row `ux-design` of `results/PREREGISTERED-2026-11-13-think-first.md`: designer runs write a design
brief, one fixed builder (`sonnet-5-5@medium`) builds one HTML page from it, the owner picks the better page in 24
blind pairs, and `verdict` applies the rules. Commands: `plan` (what is missing and a cost bound), `design`, `build`,
`checklist`, `reject`, `page` (one offline HTML file), `verdict`, `costs`. Everything is private under
`private/ux/`; the owner sees only an offline file with opaque page ids.

- **A new round** (`--round NAME` on every command; the balanced re-check, row UI/UX design of
  `results/PREREGISTERED-2026-12-16-balanced-recheck.md`): designer arm **M** = `opus-5-5@medium` (the candidate, in
  the place arm F had) against a fresh **O** = `opus-5-5@xhigh`, six samples each on each of the four briefs, the same
  builder. The 24 pairs are M s against O s (block 1 = samples 1-3, block 2 = 4-6); the checklist (two judges) scores
  the block-1 pages. All of it lives under `private/ux/rounds/NAME/`; the briefs are shared; the first round's files
  are never read or written. `verdict --round` applies the prereg's deviation of 2026-12-17: M
  takes the `balanced` row when the owner prefers it in at least **10 of all 24 pairs** and the checklist condition
  holds (M is the cheaper designer, so "about as good" is enough). UD is not measured (no D arm).
- **Order and cost bound:** `plan --round NAME` (no model; prints a **worst-case bound**: the calls still missing,
  each tried up to `max_retries_invalid + 1` times, times the harness's per-run cap `runner.max_budget_usd_per_run`
  (now $6), less the failed attempts already logged; a ceiling that needs every call to fail every attempt at the
  cap, not a forecast), then
  `design --round NAME --max-usd N`, `build --round NAME --max-usd N`, `checklist --round NAME --max-usd N` (in a round each REFUSES to
  start without `--max-usd` (error `max_usd_needed`, as `code_bench.py write-tests --round` does); each stops
  launching once the spend reaches N; an infrastructure error stops with exit 3 and the next call resumes), then
  `scripts/quality/check_ux_pages.py --root private/ux/rounds/NAME --out private/ux/rounds/NAME/render-check.json`,
  `page --round NAME` (the owner's file), and after the owner answers, `verdict --round NAME --results FILE`.
  The expected spend is what the old round's measured prices give, near $60 (48 designs, 48 builds, 48 judge
  calls); the plan's worst-case bound (about $2,592 at today's $6 cap and 3 attempts) is far above it and is not a
  forecast.
- **`costs [--round NAME] [--json]`** reads the attempt log: per stage and arm the accepted runs, attempts, total
  cost, mean cost and mean time per run (every attempt of a run counts), and the design plus build mean per page.
  Every design file also holds its `cost_usd` and `duration_ms`.

## The Antigravity bench (`probes/agy_bench.py`)

Runs the same tasks through Google Antigravity's CLI (`agy`), for the routing of the Antigravity port of
this plugin. The rules of its first round are in `results/PREREGISTERED-2026-11-19-antigravity-stage1.md`.
It never writes the Claude instrument's records.

- **Why it differs from `evalkit.py run`.** agy has no `--system-prompt`, `--tools` or cost output. So the
  system prompt and the tools come from an agent file (`agy/eval-runner.md`). A guard hook
  (`agy/eval_hook.py`) runs before every tool call and allows only reads and a read-only shell allowlist
  inside the run directory. Both are installed in `private/work/.agents/`, one level above the run
  directories, where agy finds them by walking up from the run's cwd. A scan task counts every file in its
  run directory, so nothing of the instrument may sit inside it.
- **Tools on inline tasks differ from the Claude runner.** The one agent file offers `read_file` and
  `run_command` to every task, so an inline task is offered both and the guard denies every call (its policy
  lists no tool). The Claude runner offers an inline task no tools at all (`--tools ""`). State this when
  comparing an inline task's tokens, duration or pass rate across the two instruments.
- **Validity.** The guard also logs every hook event (`private/work/hooklogs/`). A run counts only when that
  log has a SessionStart line, shows the requested model, the run directory as the only workspace, and no
  second conversation.
- **Cost.** Antigravity bills meters, not money. Each run records its tokens and the weekly meters read
  before it (`agy -p /usage`). A stop line per meter (`agy/bench.json`) ends the round before the owner's
  week is used up, and a quota error stops that meter's pool.
- **Projected stop line.** A run starts only when the weekly meter minus its expected cost stays at or
  above the stop line. The expected cost is the largest drop seen for that task in that pool (else in
  that pool), times `stop_margin` (1.5). Each run records `meters_after`. The meter read at the start
  of an invocation closes the previous last run. This rule exists because on 2026-11-19 a single Opus
  run of design-01 took the Claude weekly meter from 74% to 34%, under a stop line that only checked
  the meter before the run.
- **Public:** `results/agy-runs.jsonl` and `results/agy-scores.jsonl`, numbers only. **Private:**
  `private/agy-answers/` and `private/agy-runs-private.jsonl` (run id to agy conversation id; `sanitize`
  moves the ids out of public lines written before this split).
- **When agy lists a new model.** Google adds models often. Run `probes/agy_bench.py models`. It reads
  `agy models` (no model call, no meter) and prints three lists: NEW (listed now, not in the recorded list
  `agy/models-seen.json`), GONE (recorded, no longer listed) and UNMEASURED (listed, used by no cell in
  `agy/bench.json`). For a NEW model: add a cell for it to a new stage in `agy/bench.json` and screen it
  with the stage 1 tasks before any routing changes. Example: `gemini-5-neon-medium` appears under NEW, so
  a new stage gets the cell `agy:gemini-5-neon@medium`. Then run `models --record` so the next check starts
  from the current list.
- Commands and exit codes: the file's docstring. Config, cells and stages: `agy/bench.json`.

### Stage 2 (`probes/agy_stage2.py`, `agy_p0.py`, `agy_store.py`, `agy_orch.py`)

The rules are in `results/PREREGISTERED-2026-11-21-antigravity-stage2.md`. **The owner starts every command that
calls a model, in Terminal;** an agent may run `pin`, `setup`, `plan`, `report` and `agy_p0.py --list` only.

- **Parts.** H (a helper tier against its stand-in, `decide_h`) and C (cells compared on score and on cost per task,
  `decide_c`: any part with `references`). C pairs scores by task and round, and prices every run by its tokens, under two
  weightings of cached and output tokens; a saving must hold under both. A part with `whole_rounds` starts a round only when one
  like its dearest so far fits above the floor, counts whole rounds only (at least 3), and does not go on after a change
  of the model list.
- **Cost per task: tokens times a measured price.** Whole percents cannot see a saving, and agy's decimals (handed to a
  status line only; the bench opens an interactive agy without a message to read them, no model call and no quota) come
  from several server copies, most of which carry holds of whole points for some minutes after a run. So the meter is
  read many times, only in a comparison part's **pilot**, into `private/agy-meter-log.jsonl`; `prices --part C` decodes
  it (real use moves the five-hour meter 4 times as much as the weekly one) and says what a token costs per model
  family. The prices go into the stage's `prices` by a dated note, and every run is priced by its tokens.
- **Asked in Terminal:** once, Enable Telemetry off and AI Credit Overages Never; and a yes for each task whose material
  was never sent to Google, one by one.
- **Order.** `agy_stage2.py pin` (copy the planned agy version into `private/agy-bin/`), `agy_p0.py` (the
  instrument probes on toy projects), `agy_stage2.py run --part H --pilot`, then `run --part H`. A part runs only
  when the probes it needs have passed (`private/agy-p0/report.json`). Every command can be started again after a
  stop; it makes only the runs that are missing.
- **A part's agent.** A part runs `eval-runner` unless it says `"agent": "default"`: then agy's own default agent runs it (no
  `--agent`; the runner's instructions, with the tools that really work, go at the top of the task message; the guard allows the
  same tools; the part stops once at its first refused tool call, and when a run's start text moves by more than 2%). Since 1.5.17 agy
  charges about three to four times per token for a custom agent (`PREREGISTERED-2026-11-25-agy-price.md`), so part C18 uses
  the default agent. Every stage 2 run line names its agent and the size of its first model call.
- **Clean runs** (`agy_clean.py`, plan `results/PREREGISTERED-2026-11-25-agy-clean-runs.md`): eleven tiny runs that answer
  whether `cleanrun.py` is worth a port to agy. The owner starts it; it takes the bench's lock.
- **Meter use of versions and agents** (`agy_price.py`, plan `results/PREREGISTERED-2026-11-25-agy-price.md` and its note of 26 Nov):
  eight runs of one task on agy 1.5.15, 1.5.17 and 1.5.18 (own agent and default agent) with the decimal meter around each; about
  30 minutes, 4 to 5 weekly points, never beside a measurement.
- **Two folders.** `private/work/` is quiet (plugins silent, as in stage 1); `private/work-guarded/` has no quiet
  marker, so the owner's plugins and guards act there.
- **The guard's version 2 policy** (`agy/eval_hook.py`, `decide_v2`): rules per role, writes by kind of file, the
  one-file test command, a git allowlist, named helper types, a cap on tool calls. In the guarded folder it answers
  nothing for what it allows, so agy's own permission check and the owner's guards still decide.
- **Helpers.** A helper's answer, tokens and chat are read from agy's own record of its conversation
  (`agy_store.py`). A chat's usage JSON leaves its helpers out.
- **Orchestrators** (`agy_orch.py`; `run` refuses to start them yet). A cell of the kind `orchestrator` names a `planner`
  and an `executor`, two different Neon, Carbon or Hydrogen ids; its `model_id` is the `--model` id, so every place that
  reads one still can, and says nothing about what ran. `judge_calls` reads the model of every call from agy's two
  records: a planner that never handed over is a result, another model is a fault. No Claude, GPT or Argon model is
  taken in any key, and `saved_pair_problem` reads the owner's saved pair for a Claude or GPT model. The keys count in
  the cell's hash only for a cell that has them, so every older run id stays. P0's `orch_*` probes (13 tiny turns; no part
  needs them yet, and they run only when `--only` names them) are its gates: the settings, the hand-over, the guards, a
  question, the owner's switch at "go". A Claude, GPT or Argon name in the records or the hook's log fails them; the
  Claude and GPT weekly meter before and after is only a tripwire (whole percents, readings can be held, Argon's pool is
  not read), so after a FAIL by the meter alone it is read again some minutes later and the probe repeated.
- **Blocks and meters.** A round is its anchor runs and then one block per cell; `results/agy-blocks.jsonl` has the
  meters before and after each block. A run starts only above the weekly floor of its date and when the five-hour
  window has room; otherwise the bench waits for one window. A block in which the meter was reset has no known cost:
  the report leaves it out and counts it.
- **Models.** `run` reads agy's model list (no model call) at its start and before every block. It refuses when an id
  the part needs is missing, and when the list differs from the one of the part's last run, until a dated note accepts
  the new list (its hash in the stage's `models_noted`).
- **Faults that stop a part at once:** a run on another model (`model_mismatch`, `relay_model_mismatch`) and a helper of
  another chat. Neither the pilot nor the part starts again under the same setup fingerprint: the same fault would only
  spend the meter again. Two anchor runs in a row that failed or timed out do the same; two that were invalid stop the
  part and are made again at the next start.
- **Fingerprint.** GEMINI.md, hooks, plugin files, skills, agy-bridge's code, the settings that change a run and
  the instrument's own files. A change during a command stops it and is named. Display files and files that change
  by themselves are left out.

## The balanced re-check (`probes/recheck.py`)

The runner and the analysis of `results/PREREGISTERED-2026-12-16-balanced-recheck.md`: today's `balanced` cell of six
rows (`cleanup`, `classify`, `adversarial-verify`, `review`, `design-decision`, `synthesize`) is re-run beside Opus
`low` and `medium`, in one round, and the rule below decides whether the row moves. It spends money like
`evalkit.py run`, so read the plan first.

- **Commands.** `recheck.py plan` (the missing runs of the pre-registered cells and a cost bound; no model call),
  `run --rows ... --max-usd N` (evalkit's own launcher, graded at once), `judge --rows ... --max-usd N`, `status`
  (counts per cell and the spend ledger), `analyze` (the rule and the drift report; also
  `probes/recheck_analysis.py`). `--phase confirmation` plans the confirmation runs of the one candidate the rule
  currently picks, and only after its screening runs show it meets rule 2 (so before that it plans nothing); `--dry-run`
  is `plan`. Both money commands need `--max-usd` and hold evalkit's lock.
- **Only the pre-registered cells.** `PLAN` in `recheck.py` names each row's baseline and its two candidates. A plan,
  a run or a judge never touches another cell of the grid, and a row whose grid lacks one of them, or whose `rows.json`
  baseline is none of them, is refused. Once the round has moved a row in the table, the round still measures against
  the baseline in `PLAN`. A row with no tasks (`review`, until its tasks are built) plans nothing and says so.
- **Rounds stay apart.** The tool sets `harness_version` to `recheck-2026-12-16` in its own in-memory copy of
  `harness.json`, so no stored run is reused (run ids start from the version) and every new line goes to the same
  `runs.jsonl` and `scores.jsonl` with that version on it. evalkit's own `plan`, `report` and `decide` (version 1) do not
  see round lines, and the analysis sees nothing else except the stored runs of the drift report.
- **The spend ledger and the stop line.** The round's spend over all instruments is read from files, never kept in
  memory: round lines of `runs.jsonl` (an unknown cost is charged the per-run cap), `details.judge_cost_usd` of the
  round's score lines, `results/recheck-ledger.jsonl` (money spent on judge calls that left a pass missing, which no
  score line records), the `kind: model` lines of `results/code-runs.jsonl` whose `round_tag` (code_bench's `ROUND_KEY`) is the round name and every
  line of `private/ux/rounds/<round>/attempts.jsonl`. So run `code_bench.py` and `ux_blind.py` with
  `--round recheck-2026-12-16`; `status` warns about a code bench model line written after the round started under
  another round name or none, because that spend is not in the total.
  `status` prints it by instrument. `run` and `judge` refuse to start (exit 2, nothing spent) when spent plus the
  bound passes the stop line, $243.50. The bound is pessimistic: per planned run the stored mean cost of that task and
  cell, else the dearest stored mean of the row's pre-registered cells on that task, else the cell's mean, else the
  per-run cap; plus the judge passes the new runs need; all times 1.25. Run row by row (`--rows`) when the whole plan
  does not fit; the report names what was not run.
- **The rule** (`recheck_analysis.py`, "The rule (balanced)" of the pre-registration, points 1 to 5), per row over the
  round's screening runs: quality first (silent damage: no failed screening run and then no failed run of two or more
  confirmation tasks; noticed: at most one failed run more than the baseline and a pass rate of a half), then cost and
  time as means per run. A candidate moves the row when (a) it costs at least 10% less and is not 25% slower, or (b) it
  costs at most 10% more, is at least 25% faster and its median time is lower than the baseline's on every screening
  task. Several qualify: the fastest wins; within 5% of its time the cheaper wins. Outputs: `MOVE_TO`, `KEEP`,
  `NEEDS_CONFIRMATION`, `BASELINE_FAILS` (the row keeps its cell; the cheapest candidate that passes the screening runs is
  named, unconfirmed, with whether it met rule 2) and `INSUFFICIENT_DATA`, each with the numbers. A candidate with a
  missing run, grade, cost or time is never read as zero: the row turns provisional. The code bench step T and the UI/UX
  rows have their own instruments and are not read here.
- **Also reported, not decided.** The drift report sets the fresh baseline's mean cost and time against its stored
  runs (same screening tasks and task hash, any earlier harness version), with the claude versions and model ids of
  both sides; every row lists any cell that was observed under a model id other than its `cells.json` one.

## The harder ladder (`hard-` rows, 2026-12-22)

When every level passes a row's tasks, the row cannot say whether a higher effort is ever needed. Each `hard-<row>` in
`rows.json` holds harder tasks for that row, built one rung at a time until some level fails.

- **Adding a rung.** One run a cell first. A task that every cell passes separates nothing, so the next one is harder; a task
  that separates cells gets five runs a cell.
- **Naming a second level.** The hard cell is the cheapest within one run in eight of the best. The table names it beside the usual cell only when it is
  ahead by more than one in eight over ten runs and on a second, independent task of the same kind. Verify's gap was gone
  on its second task; don't-guess's was not.
- **The check comes with it.** A row with two levels says how to tell them apart before the worker starts, in facts a main
  chat can know then. The choosing test (`results/choosing-test-2026-12-22.json`) shows whether a chat that reads the table picks the
  intended level: run it again, with new jobs, when a check's wording changes.
- **Every task is audited** by an agent that solves it before it opens the answer key.

The rules and results: `results/PREREGISTERED-2026-12-22-claude-5-6.md`, `results/REPORT-2026-12-22-claude-5-6.md`.

## Known limits (state these when reporting)

- Three repeats resolve large differences, not small ones. "Passed 3 of 3" is
  evidence, not proof.
- One screening task per row is narrow; confirmation exists for that reason.
- The instrument uses a neutral system prompt and read-only tools, so it
  measures the model and effort on the task shape, not the plugin's agent
  prompts.
- Judge rows depend on the pinned judge; its blind spots are the table's. A judge
  score needs all `judge.repeats` passes; the run passes on a strict majority, so
  a 1-of-2 split fails. The judge grader id hashes `rubric.md` only: if a judge
  row's `grader.py` arithmetic changes, bump the rubric text or delete that
  task's judge scores.
- The grader id covers `grader.py` and the threshold for code tasks, and
  `rubric.md` for judge tasks. It does **not** cover `truth.json`, and for judge
  tasks not `grader.py`, the threshold or the judge system prompt. If you correct a
  truth file or a judge row's arithmetic, delete that task's scores and re-grade.
  Without `private/` the id falls back to a prefix that cannot tell versions apart,
  so keep `private/` backed up.
- Decision-bar choices made after the first sweep, so treat them as fixed from now
  on and not tuned to the data: the 25% materiality threshold, and scan's tier
  (reclassified from noticed to silent-damage because every Sonnet failure there
  was a silently omitted list item). The confirmation tasks for synthesize were
  registered with a one-miss-allowed pass rule that is looser than the screening
  task's all-items rule; the report compares cells on the strict all-items basis as
  well. Confirmation pass rules should never be looser than the screening rule.
- Statistics: repeats on one task are correlated, so what counts is the number of
  tasks, not runs. Zero failures in 9 runs still allows a per-run failure rate of
  about 28% at 95% confidence; zero in 3 tasks allows about 63%. Neither supports a
  95 to 99% reliability claim. The two judge passes come from one judge model and
  agree almost always, so they are one opinion, not two.
- `--restricted` keeps CLAUDE.md out: a 2026-10-05 probe with an 8.5 KB user-level
  CLAUDE.md present had the model report none, and the harness smoke test's canary
  file in a parent directory did not leak. The CLI version is recorded per run.
- A run whose grading crashed or timed out is left **ungraded**, never scored 0
  by default, so a harness fault cannot masquerade as a model failure.
