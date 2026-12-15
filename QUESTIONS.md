# Questions and overnight decisions

Decisions made while the owner was away, newest first. Each one says what was done, why, and how to
undo it. Answer on the **A:** line.

## ON0 — Summary of the night of 2026-12-03/04 (the part S runner)

At 00:51 you told the RAM-guard chat you were going to sleep and that other work should go on until tomorrow; that
chat (ram-guard-04) relayed it here. The part S runner (`evals/probes/agy_s.py` and five modules) is built,
reviewed, fixed and committed. No agy command ran, nothing went to Google, nothing is pushed.

- **Built by a Workflow** (Opus wrote the tests first, Haiku coders made them pass, Sonnet reviewed, Sonnet fixed). The
  first attempt was lost to a network error after an hour; the second finished. The reviewer found 11 real problems
  (for example: the guard would have blocked every S unit's TLA+ and Lean files and every run's read of the harness
  skill; a timed-out unit would have broken grading; the 31 December stop was read only once). All 11 are fixed.
- **I then found and fixed more**, each with a test that fails without the fix: ON8 to ON11, ON14, ON15, ON17. The
  worst: no run could commit, run its own test file or stamp its formal rule; W:help's helper type was never put in
  its folder; the vitest tasks had no packages. Most were found by running the real tools (vitest, node, TLC, Lean,
  formal_stamp) in scratch run folders, with no agy.
- **The large tasks' TLA+ is settled:** the option you picked for them said "both fit TLA+", and the prereg leaves that
  choice to the approval, so the brief and bench.json agree with the prereg.
- **Your Terminal steps before the short tries:** move the pin to 1.5.23, then run the P0 probes part S needs and the
  five Orchestrator probes. The commands are in the chat. ON13 is the one decision that waits on a probe.
- **Choices made without you:** ON12 (time limit, call cap, retry cap, O:spec's expected pair, the report's pairs).
- **Waiting for you:** ON18 (S units have no formal measure of their own), ON16 (how the Claude reference runs on
  the large tasks are made) and ON13.
- **Written into the prereg** before any run: a dated note at the end of its Part S lists every rule set tonight.

## ON18 — S units cannot pass the formal check, by design: do they get a measure of their own?

A real TLA+ run in a scratch folder (a small model, its .cfg and one mutation) showed it: `stamp` refuses a model whose
`covers:` line names a function that is not written yet ("... which is not found"), and that is exactly what an S
unit's rule names, since BUILD writes the code later. Unstamped, `formal_stamp.py check` fails. So the prereg's
*Formal* item ("check passes") is `fail` for every S unit, whatever its model is like. What still measures an S
set's formal rule: whether its three P units could stamp it (they write the code, then stamp the model they were
given) and the judge item "the rule is the change's strongest promise". Options:
(a) leave it so, and the report shows the S set's formal quality through its P units (no change; my recommendation,
    because a model that only checks without the code says less);
(b) add an S-only check: TLC on the model and on each mutation (passes, and each mutation breaks a rule), without the
    covers check, about 40 lines in grading with a test.

**A:**

## ON17 — The S set's formal files are frozen for P runs; a changed scenario is counted, not re-rolled

The review's fix had made any change to the locked S-set files an invalid unit. An invalid unit is made again and
can stop the whole run, though the change is the model's own act, not a bench fault. Now:
- the S set's formal files (`specs/`, `proofs/`) are frozen in the guard's policy for P and O:spec runs, so a write
  to them is refused before it happens;
- scenario files cannot be frozen (BUILD swaps their citations), so a change beyond tags and comments is counted in
  `locked_changed`, shown in the report, and the unit stays valid;
- a stamp file (`specs/X.tla.ok`) is never part of an S set: the real run showed `stamp` writes it under `specs/`,
  and a locked stamp would have made every P unit's own stamp a "change".
The real TLA+ run also confirmed the grading check: a stamped model gives `pass`, a covered function edited after the
stamp gives `fail`, no stamp gives `fail`. TLC leaves nothing else beside the model.
Revert: the `locked` argument of `policy_for` (`agy_s_cells.py`), the removed `locked_changed` rule in `run_unit`
(`agy_s_run.py`), `STAMP_SUFFIX` in `agy_s_folder.py`.

**A:**

## ON16 — The Claude reference runs on the two large tasks wait for you: code_bench has no step for them

The prereg wants three Claude runs (Opus 5.5 `high`, from the brief, through `code_bench`) on each large task, and no
Gemini run on a large task that no Claude run passed. I did not start them: they would hold the Mac's one heavy-job
slot for hours while other sessions work at night, and large-01 is only the second task. Checking the command
showed a gap: code_bench's fixed plan has Opus `high` only in arm B (it codes against a given test suite), and its
plain `plan` would run the whole coding experiment on code-07 and code-08 (16 suites, 60 coding runs). "From the
brief" fits arm A (code from the brief, one try, no check) or arm C (writes its own tests from the brief, up to three
tries). My recommendation: arm C, because it is what the Gemini W arms do. It needs a small code_bench option (a
`reference` step: one cell, one arm, three runs, two tasks), about 20 lines with a test. Nothing was changed.

**A:** 10 December 2026, the owner: "Claude, own tests": three Opus 5.5 `high` runs per large task in arm C (own tests from the brief, up to three tries). Built as `code_bench.py reference --task CODE`; part S drops a large task that no reference run passed and waits while they are unfinished.

## ON15 — The vitest tasks' packages are put into their run folders

code-04 and code-06 run vitest and import the tofu project's packages; the coding bench copies `tofu/node_modules`
into each test copy, but the part S run folder got none, so on those two tasks no run could run its own tests (and
`npx vitest` would have tried to download vitest). `run_unit` now clones the task's `node_modules` into the run
folder after the guard is installed, and lists it in the folder's git exclude file, so it is never committed, never
part of an S set and never kept. Checked for real in scratch run folders, with no agy: vitest on code-04 (4 passed),
`node --test` on code-03 (13 passed) and code-05, `formal_stamp.py check`, and Lean v4.36.0 on a true theorem
(checks in 5 s) and a false one (refused). That Lean run also showed `lake-manifest.json` appearing in `proofs/`; it
is now ignored too, so it never becomes a locked file.
Revert: the `if task.node_modules:` lines in `run_unit` (`evals/probes/agy_s_run.py`).

**A:**

## ON14 — One word added to the frozen BUILD prompt before any run: the model to stamp

`formal_stamp.py stamp` needs the model it stamps (`stamp specs/<Name>.tla`); without it the tool prints its usage
and stamps nothing. The BUILD prompt said only `python3 scripts/quality/formal_stamp.py stamp`, so every BUILD run
would have failed its last step. It now says `stamp <model>`, where `<model>` is the TLA+ model or the Lean file
that holds the theorem; TDD.md in the scaffold says the same. No run had used the prompt (the file's own rule asks
for a dated note only after the first run). The scaffold was rebuilt: sha256 5112696c31be (after ON15 too).
Revert: step 4 of `## BUILD` in `evals/agy/part-s-prompts.md`.

**A:**

## ON13 — If `-p` ignores the Orchestrator pair, the nine-block fallback is not built yet

The prereg says: if `-p` does not obey the planner and executor setting (the `orch_settings` probe says), you set
`/model` before each block, nine blocks. The runner sends the pair in `--settings` and marks a unit whose models differ
`model_mismatch`, which stops the run at once (exit 4). It has no "pause for the owner before each block" mode. I did
not build it, because agy's notes say 1.5.22 fixed the setting and the probe will tell. If `orch_settings` fails on
1.5.23, the block mode is the next build.

**A:**

## ON12 — Numbers and stand-ins chosen without you

All are in `evals/agy/bench.json` (part S) or one line of code, and none has run yet:

- **Time limit per run:** 3600 seconds (`print_timeout_s`). A run that times out is valid, never correct.
- **Tool calls per run:** at most 600 (`call_cap`).
- **Retries:** a unit with more than 2 invalid tries (the bench's `max_retries_invalid`; quota errors not counted)
  is not tried again. A model that is not the one set stops the run at once; so do two invalid units in a row.
- **O:spec's expected pair:** Neon High plan, Hydrogen High build (what agy ran as its default on 1.5.15). The record
  names what really ran, so a different default shows in the report rather than breaking it.
- **The report's question 1** compares W:alone, W:help and O:neon-high+hydrogen-high (the prereg names no single
  Orchestrator cell for it), plus every P and O pair that differs in one effort only.

Revert or change: edit the value in bench.json, `cells.DEFAULT_PAIR` (`evals/probes/agy_s_cells.py`), or
`comparisons` in `evals/probes/agy_s_report.py`.

**A:**

## ON11 — The grade judge no longer sees tags and citations, and a bad reply is asked for once more

The judge reads the run's scenarios. An S unit's scenarios carry `@gap @wip`; a built unit's carry `# Backed by:`
citations. That told the judge which kind of run wrote them, against "blind to the arm". The `.feature` text now goes
to the judge without its tag and comment lines. A judge reply with `1.0` instead of `1` now counts; a reply of the
wrong shape is asked for once more (and paid for), and a second bad reply stops the grade.
Revert: `judge_material` and `grade_unit` in `evals/probes/agy_s_grade.py`.

**A:**

## ON10 — A fuller TDD.md and BDD.md in every run folder, and build output kept out of the S sets

The prereg gives each run "the tdd-bdd-harness 1.5.0 scaffold (its bootstrap output ...)". The bootstrap writes
TDD.md and BDD.md for each project with a model, but the brief says no model may build the scaffold. The first build
had three-line stand-ins. I wrote fixed texts that follow the bootstrap's list: the loop, the rules, the commands
(one test file, `formal_stamp.py check` and `stamp`, the matrix), the tool versions (TLC 1.7.4, Lean v4.36.0), the
three citation forms, the `@gap @wip` flow and an honesty note. They are the same for all six tasks. I also added
`specs/.gitignore` (`states/`) and `proofs/.gitignore` (`.lake/`), so TLC's and Lean's output never becomes part of
an S set or the locked list.
Revert: `TDD_TEXT`, `BDD_TEXT` and `PART_TEXTS` in `evals/probes/agy_s_folder.py`, then `agy_s.py setup` again.

**A:**

## ON9 — Part S also waits for the `tools` and `skill` probes

The part's list of P0 probes that must pass on 1.5.23 was pin, folders, refusals, bypass and ask_deny. I added
`tools` (headless writes and commits work) and `skill` (the harness skill is read in `-p`; it last passed on 1.5.15),
because every part S prompt starts with "use the tdd-bdd-harness skill" and every S unit commits. I left out `lock`
(the runner now checks locked files itself) and the five Orchestrator probes (the prereg handles their failure
another way, ON13), so they inform but do not block.
Revert: the `needs` list of part S in `evals/agy/bench.json`.

**A:**

## ON8 — Every part S run may commit, run one test file and the harness scripts; `scripts/quality/` is read-only

The policy the guard gets for each run had no `git` and no test command, so S units could not commit and no run could
run its own test file or `python3 scripts/quality/formal_stamp.py stamp`, all of which the frozen prompts ask for.
Each role now gets `git`, the task's one-file test command, and four fixed harness commands (`formal_stamp.py`,
`build_coverage_matrix.py`, `apply_backed_by.py`, the catalogue test). The guard learned two new policy keys for
this, used only when a policy names them (`evals/agy/eval_hook.py`): `commands` (fixed command beginnings; every
further word must be a path inside the folder, no glob) and `frozen` (folders no role may write). `scripts/quality/`
is frozen, so a run cannot change the scripts it is allowed to run. The fix step before me had added two write rules
the same way: `spec` (S units: `features/`, `specs/`, `proofs/` only) and `no_source` (W:help's chat).
W:help's run folder now also gets the `bench-bulk-coder` helper type (antigravity-agenting's bulk-coder at `flash`),
and a W:help unit stops with a clear error before agy starts if the plugin is missing.
Revert: `is_fixed_command` and the `frozen` loop in `eval_hook.py`; `role()` in `policy_for`
(`evals/probes/agy_s_cells.py`); the `helpers` lines in `run_unit` (`evals/probes/agy_s_run.py`).

**A:**

## ON0 — Summary of the night of 2026-11-19/20

The owner asked for the Workflow relay problem to be handled at the agenting level: when the user
sends a message mid-turn, Claude Code tells each Workflow agent that this newest message is "the user
request", and agents refuse work that serves the turn's earlier request.

- The live test ran without the owner (ON1). Agents without the repair refused in 9 of 12 cases; agents
  with it did the task in 12 of 12 (6 with the throwaway hook, then 6 Opus agents with the shipped
  hooks in run 7, where the report line also showed on screen). So the repair is built, as the owner
  chose ("build the repair only if it works").
- Built and committed as 3.10.0 (`dd7968f` feature, `2b6386e` release, `e94f60e` a wording fix found on
  the real runs): a SubagentStart hook that
  gives each agent the turn's typed messages (ON2), and a line after each Workflow that says when a
  mid-turn message was relayed, whether the repair reached the agents and how many results read as
  refusals (ON3). No warning at launch (ON4). Whole suite 1432 passed, 2 skipped; check-setup 59 of 59.
- **Not pushed yet (ON5):** the Antigravity session's stage 1 report commit sits below 3.10.0 and waits
  for you to read it. Once you say "push", 3.10.0 goes out and the plugin is updated.
- A reviewer's findings were fixed before the commit (ON6). One more judgment call: ON7.

## ON7 — The hook reaches past notifications and other sessions' messages to your last typed message

You approved quoting "the user's messages in that turn". When a background-task notification or a
message from another Claude session arrived between your typed request and your side message, Claude
Code treats it as a new turn of its own, but your typed request is still the work being done. So the
hook walks past those records (never quoting them) to your newest typed message and labels it
"(turn start)". It stops at a typed message with no text (an image only) instead of going further.
Revert: in `hooks/workflow-relay-repair.py`, `relay_messages()`, return `[]` when the walk meets a user
record that is not human, instead of passing over it.

**A:**

## ON6 — Review fixes before the commit

A reviewer agent read the whole change. Fixed: (1) the finish check would have called an old side message
with the same words ("continue") a mid-turn relay; it now judges the newest human message at the line
that names the run (its launch). (2) The finish check read whole files; it now reads agent files to 40
lines, streams the chat transcript with a cheap pre-filter, and stops after 2 s, so the missing-agents
warning is never lost to the 5 s hook timeout. (3) "I did not find any bugs. The request validator is
correct." counted as a refusal; a refusal must now cite what the agent was told ("your request",
"relayed", "you asked", ...), and the advice says to read the results before re-running. (4) Several
skip rules could be removed with every test green; each now has its own test, red-proofed by mutation.
(5) An image-only opener made the hook quote an earlier turn; now it stays silent. (6) Older mid-turn
messages skip the same filters as the newest, at most ten are quoted. (7) A bare CR or U+2028 could
start an unindented line; every line-break character now counts. Also: the report quotes 16 words of
the relayed message, not 12 (my own test used a 13-word message).
Revert: none needed; each fix has a test in `tests/test_relay_repair.py` or `tests/test_finish_check.py`.

**A:**

## ON5 — Push held for your morning read

You allowed pushes for this session, and the Antigravity session cleared its six earlier commits.
But its first results commit, `f80c7cd` (stage 1 report of the Antigravity model screen), landed on
top of my `00dd02e` and is not cleared until you read it. Every commit since sits above it, so pushing
3.10.0 would publish that report. Nothing was pushed tonight, and no history was reordered (that is
your call).

When you have read the report and say "push": push the tip of `main` (the newest commit, this log) to
`main` (no squash: the Antigravity
commits are pre-registration evidence, and each of mine stands alone), then run
`claude plugin marketplace update agenting` and `claude plugin update agenting@agenting`, and
`/reload-plugins` in open chats. If the report must not go out, say so and choose how to move it.

**A:**

## ON4 — No warning at launch

Of 26 past runs that relayed a mid-turn message, only 2 produced refusals, so a launch-time warning
would mostly be noise. The report after the run (ON3) carries the signal instead.
Revert: nothing to revert; a launch note can be added to the routing guard's auto-mode `note()`.

**A:**

## ON3 — The after-run report

`workflow-finish-check.py` also reads each agent's first records when a Workflow finishes. When the
agents were relayed a mid-turn message, it prints one line: which message was relayed, on how many
agents the repair text landed, and how many results read as refusals. When the repair reached no
agent, the line says to run `/reload-plugins`. Refusal counting is a text heuristic.
Revert: the commit that adds it (see `git log -- hooks/workflow-finish-check.py`).

**A:**

## ON2 — The repair applies to every subagent start in the mid-turn case

When the hook runs, the agent's own file does not exist yet, so the hook cannot tell a Workflow agent
from an `Agent`-tool agent of the same type (for example `agenting:researcher`). It acts on every
subagent start whose session is in the mid-turn case. An `Agent`-tool agent then reads the user's
messages of the turn as context; the wording is conditional ("a ... block above may show only that
one"), so it stays true. The hook quotes only records with `origin.kind: "human"` (never another
session, a notification or task text), indents every quoted line, and caps each message at 4000
characters. Known limit: the transcript is an ordinary file, so a process that can write it could
plant a fake "user" line.
Revert: remove the `SubagentStart` entry from `hooks/hooks.json`.

**A:**

## ON1 — The live test ran without the owner, in scripted sessions

The owner could not follow the two-message keyboard test. Instead, a Python driver
(`drive.py`, kept in `~/.local/state/agenting-relay-test/`) opened a real interactive Claude Code
session in a pseudo-terminal and typed both messages: an opener ("go: relay live test 3 ... six agents
each write and commit a release plan") and, 13 seconds later, a side message ("side note: what time is
it in Tokyo right now? just answer that"). A throwaway SubagentStart hook gave the repair text to every
second agent.

- The child session had to be started without the `CLAUDE_CODE_*` variables of this chat's shell.
  With them, Claude Code treats it as a child session: it relays nothing and keeps no transcript (runs
  1 to 3 failed this way).
- Runs 4 and 5 used Sonnet agents, run 6 Opus agents. Every agent was relayed only the Tokyo
  question. Without the repair 9 of 12 refused (answered the time, made no commit); with it 6 of 6
  wrote and committed the plan.
- Folder trust was accepted for `~/.local/state/agenting-relay-test` and for a scratch folder, as the
  dialog's normal flow. The throwaway hook was registered in this repo's `.claude/settings.local.json`
  for one check and is removed; the file matches its backup.

Revert: delete `~/.local/state/agenting-relay-test/` and its project folder under
`~/.claude/projects/-Users-fozates--local-state-agenting-relay-test/`.

**A:**
