# Pre-registered: stage 1 of the Antigravity model screen (2026-11-19)

Written on 2026-11-19, before any eval task has been run through Antigravity. The commit time is the
record. Antigravity CLI (`agy`) 1.5.12, user plan Google AI Pro.

## Why

The owner now also works in Google Antigravity, and the agenting plugin is being ported to it (a new
repository, `antigravity-agenting`). In Antigravity, a helper agent can only run on the chat's own model
(`inherit`) or on two Gemini tiers (`flash` and `pro`). There are two separate usage meters, one for Claude
and one for Gemini, plus a weekly meter for Gemini 4 Argon. On 2026-11-19 the owner decided that the routing
for Antigravity is set **from measurements, not guesses**. Stage 1 is the first round: a cheap screen of every
model family. Stage 2 is sized from stage 1's real cost and needs the owner's approval before it starts.

## Question

On each row's screening task, how often does each Antigravity model get the answer right? And what does
one run cost, in tokens and in meter percent?

## What is fixed

- **Instrument.** `evals/probes/agy_bench.py`. Each run executes
  `agy --agent eval-runner --model <id> --settings '{"allowNonWorkspaceAccess":false}' -p=<prompt>`
  in a fresh copy of the task material. agy has no `--system-prompt` or `--tools` flag, so the
  eval-runner agent file supplies two things: the system prompt, which is the Claude runner's text from
  `harness.json` word for word, and the tools, which are `read_file` and `run_command` (none for inline
  tasks). The guard hook `evals/agy/eval_hook.py` runs before every tool call. It allows reads and a
  read-only shell allowlist (`find`, `grep`, `ls`, `wc`, `cat` and similar) inside the run directory, and
  denies everything else. No file of the instrument sits inside the run directory.
- **Global state, frozen for the round.** The old global rules file `~/.gemini/GEMINI.md` was removed
  before the first run. Nothing is installed into `~/.gemini/config` until stage 1 ends: no plugin, no
  rules, no hooks. The global skill list stays as it is.
- **Tasks.** Each row's screening task, unchanged: `scan-01`, `cleanup-01`, `read-report-01`,
  `classify-01`, `synthesize-01`, `dont-guess-01`, `verify-01`, `design-01`.
- **Cells** (`evals/agy/bench.json`):
  - Gemini 4 Neon, Gemini 4 Argon, Gemini 4 Hydrogen and Gemini 3.8 Flash, each at Medium.
  - Gemini 4 Hydrogen at High and at XHigh. These two stand in for the helper tiers `flash` and `pro`.
    A probe showed those tiers run as `gemini-4-hydrogen-tiered-high` and `-xhigh`, which `--model`
    cannot select.
  - Claude Sonnet 5.5 and Claude Opus 5.5, each at Medium.
  - GPT-OSS 120B is not run: Google marks it for removal, and it draws on the Claude meter.
- **Repeats.** Two per Gemini cell. One per Claude cell: these are spot checks against the 1,260 Claude
  Code runs, not a re-measure. That makes 6 × 8 × 2 + 2 × 8 × 1 = 112 runs.
- **Grading.** Code-graded tasks are graded at once by their own graders. The two judge-graded tasks
  (`synthesize-01` and `design-01`) are judged afterwards by the pinned judge in Claude Code, which runs on
  the owner's Claude plan, not on an Antigravity meter.

## Rules

1. **Validity.** A run is invalid in any of these cases, and an invalid run is retried in a later
   invocation:
   - it times out;
   - its output is not JSON;
   - its status is not SUCCESS (a quota error is recorded as `quota`);
   - its response is empty;
   - it left no hook log;
   - the hook log names another model;
   - its workspace is not its own run directory;
   - a second conversation started in its directory.

   A denied tool call does not make a run invalid. It is counted.
2. **Stop lines.** Before each run the bench reads `agy -p /usage`. It starts no run on a meter whose
   weekly remaining is below 70% (Claude) or 40% (Gemini and Argon). A quota error stops that pool for the
   invocation. Runs are sequential.
3. **Cost.** Tokens come from the run's JSON `usage` (input, output, thinking, cache read). Meter percent is
   reported only as the drop over a whole block of runs, because the meter shows whole percents and the
   owner's own use moves it too.
4. **Pass.** A run passes when its task's registered pass rule holds, the same rule as for the Claude
   runs.

## What this can change

Nothing in the routing on its own. Stage 1 produces a report: pass counts and tokens per (row, cell),
and the meter drop per pool. From that report the owner sizes stage 2 (which cells, which efforts, how many
runs). The Antigravity routing table is decided after stage 2, with the decision bar in `evals/README.md`.

## Limits known beforehand

- **This instrument is not the Claude Code instrument.** The model is the same, but the tools (agy's
  `read_file` and a guarded shell instead of Read, Grep and Glob), the harness prompt around the system
  prompt, and the global skill list all differ. The Claude spot checks measure that difference. They do
  not remove it.
- **Two repeats** show only large gaps.
- **The helper tiers are measured through stand-ins.** `gemini-4-hydrogen-high` is not proven identical to
  `gemini-4-hydrogen-tiered-high`.
- **Antigravity sends the task material to Google.** The owner approved this on 2026-11-19 for all 30 tasks.
- **agy can update itself.** Each run records the version. A version change within the round is reported.

## Note added during the round (no rule changed)

Written while stage 1 ran, before any result was read.

- **The Orchestrator models are not run.** "Orchestrator (Neon)" and "Orchestrator (Argon)" plan with
  one model and hand the work to Gemini 4 Hydrogen helpers. A run that starts a second conversation is
  invalid by rule 1, so this instrument cannot measure them as one cell. They are a vehicle, not a model,
  and are left for a separate decision.
- **The helper tiers are not run through real helpers here.** Stage 1 measures `gemini-4-hydrogen-high`
  and `-xhigh` directly, as stand-ins. A small check that a real helper (`model: flash` or `pro` in an
  agent file) gives the same results is part of sizing stage 2, so it is put to the owner then.
- **Public record.** `results/agy-runs.jsonl` carries each run's agy `conversation_id`. That id moves
  to the private side before the file is committed.

## The owner's decision rule for the Antigravity routing (set during the round, before any result was read)

The owner leans toward Gemini in Antigravity: Gemini has its own meter, and in this round's first runs
one Claude run took about 3% of the Claude 5-hour meter, while one Gemini run took about 0.5% of the
Gemini 5-hour meter. So wherever a Gemini cell does a job type well enough, it gets that job.
"Well enough" uses the decision bar of `evals/README.md`, unchanged. The Claude result on the same
tasks is the baseline:

- **Silent-damage job types** (scan, classify, synthesize, dont-guess, adversarial-verify,
  design-decision): the Gemini cell passes every screening run, then every run of the confirmation
  tasks.
- **Noticed job types** (cleanup, read-report): the Gemini cell fails at most one screening run more
  than the Claude baseline, and passes at least half.

The README's "cheaper" condition is read in meter terms. Gemini counts as cheaper because it draws on
a separate, larger meter. Ties and doubt go to Gemini only when the bar above is met; otherwise the
job keeps the Claude cell. Stage 1 alone decides no job: it screens. Confirmation runs belong to
stage 2.

## Note added during the round: the guard was tightened after 31 runs (no pass rule changed)

A pre-install review on 2026-11-19 found ways around the guard. Each finding was verified
adversarially. The ways round were:
- a mid-word `#`;
- a `..` that the shell builds (`..{,}`, `.[.]`);
- `sort -o` and similar options that write files;
- under zsh, which agy's `run_command` turns out to use, glob qualifiers and `=(...)`.

The round was paused after 31 valid runs, and the guard and runner were fixed in commit 8ea353f.

- **The 31 earlier runs stand.** Their 13 distinct shell commands were scanned. None contains a
  pattern the tightened guard denies, and no `read_file` left its own run directory. The new guard
  would have answered every one of their tool calls the same way.
- **What changes for the remaining runs:**
  - The guard is stricter. It also refuses harmless commands with a `#`, a `..`, braces,
    parentheses, or a dot-glob (for example a grep pattern like `(a|b)` or `...`). A refusal is
    counted (`denied_tool_calls`) and never invalidates a run.
  - Runs now record `global_state` (a fingerprint of the global agy setup).
  - A run with no SessionStart in its hook log is invalid (`no_session_start`).
  - A run id that fails 3 times for a reason other than quota is not planned again.
- **The report** shows denied tool calls per cell, so any effect of the stricter guard can be seen.

## Note added during the round: the Claude baseline each job type is compared with (no result read)

Written before any stage 1 score was read. The one exception is the smoke-test run of 2026-11-19, a
single Gemini 3.8 Flash run on classify-01. The decision rule above compares a Gemini cell with "the
Claude result". That result is pinned here: per job type, the cheapest Claude cell in Antigravity at or
above the cell the plugin's routing table gives that job in Claude Code. Antigravity offers Claude only at
Low, Medium and High, with no Haiku and no Extra-high:

| Job type | Claude Code routing cell | Baseline in Antigravity |
|---|---|---|
| scan | haiku / medium | Claude Sonnet 5.5 Low |
| read-report | haiku / medium | Claude Sonnet 5.5 Low |
| cleanup | sonnet / low | Claude Sonnet 5.5 Low |
| classify | sonnet / medium-high | Claude Sonnet 5.5 Medium |
| adversarial-verify | sonnet / high | Claude Sonnet 5.5 High |
| dont-guess | haiku / xhigh | Claude Sonnet 5.5 High |
| design-decision | sonnet / xhigh | Claude Sonnet 5.5 High |
| synthesize | opus / xhigh | Claude Opus 5.5 High |

The baseline is measured **in Antigravity** with this same instrument, on the same tasks and with the
same number of repeats as the Gemini candidate it is compared with. That happens in stage 2, so the
instrument's effects fall on both sides. Stage 1's Claude Medium runs are spot checks of the instrument
against the Claude Code runs. They are not the baseline, except that the Sonnet Medium run counts toward
classify.

## Note added during the round: the Claude meter, and a round without Claude (no rule changed)

- **The stop line failed to protect the Claude week.** It checked the meter before each run only. The
  Claude weekly meter read 74% before the Opus run of design-01. That run used 217k input tokens and
  401k cache-read tokens, then ended in `status_error`. Afterwards the meter read 34%. The Sonnet run
  of design-01 before it took about 9 points. From commit 6114822 on, a run must also leave room for
  its expected cost (README, "Projected stop line").
- **No more Claude runs in this round.** The Claude weekly meter (34%) is under its 70% stop line until
  it resets on 2026-11-26. The previous session ended during the round. It resumed for the six Gemini
  cells only (`--cells`). Stage 1 therefore holds 5 Claude spot checks: Sonnet on classify, cleanup and
  design; Opus on classify and cleanup. The invalid Opus design run is not retried.
- **What this means for stage 2.** Claude runs in Antigravity are expensive on large tasks. The
  baseline runs that the decision rule needs (one Claude cell per job type, pinned above) must be
  budgeted per task with the projected cost, or taken partly from the Claude Code instrument. The
  owner decides this when stage 2 is sized.

## Note added during the round: Argon has its own meter (no rule changed)

The bench configuration counted the Argon cell against both the Gemini Models meter and the Gemini 4
Argon meter. The owner pointed out that the three meters are separate, and the records agree. One Argon
run with readings before and after left the Gemini weekly meter at 89 → 89 while Argon went 89 → 88. The
31-minute Argon design-01 run took Argon from 97 to 93 while Gemini stayed at 94. From the next invocation
on, the Argon cell's only pool is `argon`. No run was blocked by the wrong setting, because the Gemini
meter never came near its stop line. In the report, Argon's cost is read from the Argon meter only, and
the Gemini cells' cost per run is computed without Argon runs.
