# HANDOFF: start here

> **Two states, updated at different times.**
> - **Section R (2026-12-06)** covers one piece of work only: the EGM review of the goldfish design note. Read
>   it first if that is what you continue.
> - **Section Q (2026-11-15)** is the last whole-repository state, and it is behind. It stops at release 3.7.0;
>   the plugin is at 3.10.0 (`CHANGELOG.md` lists 3.8.0 to 3.10.0). The Antigravity measurement work of
>   late November and early December is logged in `QUESTIONS.md`, where ON13, ON16 and ON18 wait for the owner.
>   `main` is far ahead of `origin/main` (`git log --oneline @{u}..HEAD`); nothing of it is pushed.
> - P is the release before Q (3.6.0). Sections 0 to 8, 10 and 11 describe October: their history is right,
>   their counts (tests, commits) are old. Section 9, the push plan, is current.

## R. The goldfish review note under EGM review (2026-12-03 to 06)

**Nothing is running and nothing is half done.** The last commit is "docs: goldfish review note - settle the
findings held for Stage 9". Nothing is pushed. The working tree shows ` M .gitignore`: that line
(`/.claude/skills/impeccable`) belongs to another session, so never stage it. Commit by explicit path only.

### R.1 What the work is, in plain words

- **The note:** [docs/plans/2026-12-03-goldfish-review.md](docs/plans/2026-12-03-goldfish-review.md). It proposes
  that at the end of a grill, the main chat offers a review by "goldfish": fresh reviewers from Google's EGM
  plugin (Elephant-Goldfish Model) who never saw the chat. They read a design note written from the grill and
  report what is unclear, missing or wrong. agenting starts them, so it picks their model and effort. Before
  any of that is built, Phase 2 measures whether fresh reviewers find more than reviewers who saw the chat.
- **The review:** the note itself has been under EGM's full review (`egm-review`, stages 5 to 9) since
  2026-12-03, run by hand by the main chat. Three grills (2026-12-03, 04 and 05) settled its decisions; the
  note's *Open questions* lists no open owner decision, only four facts to check.
- **History:** `git log --oneline -- docs/plans/2026-12-03-goldfish-review.md` (15 commits). Cite commits by
  their subject: squashing into bites at push time rewrites every unpushed hash.

### R.2 Where the review stands

| Stage | State | Local report |
|---|---|---|
| 5, zoom-out (zoom-out, inventive catalyst) | Done | `zoom_out_report.md` |
| 6, comprehension | Done | `comprehension_report.md` |
| 7, critic (design, structural, style) | Two rounds, fixes applied after each. **Stopped by the owner after round 2, not converged**: EGM wants two clean rounds in a row | `critic_report.md`, `goldfish_review_report.md`, `goldfish_review_report_round2.md` |
| 8, intermediate zoom-out | **Left out on purpose.** In EGM's uninterrupted way it repeats Stage 5 with the same inputs. In its place one re-scope ran under the owner's rule (R.4) | `intermediate_zoom_out_report.md` |
| 9, implementation readiness (reads the plan part only) | **Not run.** Waits for the owner (R.3) | none yet |

- The reports sit in `docs/plans/2026-12-03-goldfish-review.reviews/`. That folder is gitignored by the
  owner's choice (D14 says why), so the reports exist only on this Mac. The *Review* section will be written
  from them, so don't delete them.
- The six findings that EGM would have carried to Stage 9 (Z2, Z3, Z7, Z8, C15, C16) are already settled
  without a reviewer; the table is at the end of `goldfish_review_report_round2.md`.
- The note as Stage 5 read it: `git show 756fbd4:docs/plans/2026-12-03-goldfish-review.md`.

### R.3 Waiting for the owner

1. **Stage 9: run it or not, and with whom.** The plan part (from the `## Detailed Implementation Plan`
   heading to the end; find it by the heading, not by line number) has never had a fresh reader. EGM's
   Stage 9 runs three reviewers: implementation readiness, codebase details and style. The cost of all three
   is estimated at about 120k tokens; it has not been measured. Each reviewer measured so far used 28k to
   73k tokens. The main chat's position: if it runs, run implementation readiness and codebase details
   only. Those are the two that read the plan part alone, and neither has read this note yet. Leave out
   style, which read the whole note twice in Stage 7.
2. **How long the note's *Review* section should be.** D5 asks for each finding with the owner's verdict.
   This note has many raw findings: 16 in Stage 6 alone, and dozens in Stage 7. The main chat's position: one line per resolved item (the F,
   E, R2, M and N items and the six carried ones), not one per raw finding. A reader of the public note
   cannot open the local reports, so each line has to stand alone. Write the section after point 1 is
   decided, because that decides when the review ends. Say plainly that Stage 7 did not converge.
3. **Four re-scope verdicts the owner can overrule.** The main chat contested M1 (a plan part in every
   note), M3 (the noise bound), M5 (the re-scope trigger) and N2 (the offer test). The reasons are one line
   each in `intermediate_zoom_out_report.md`. Also tell the owner what M5 points out: under the re-scope
   rule, a re-scope will run after most reviews whose owner round changes a decision.
4. **Push.** Only on the owner's word, in bites (global CLAUDE.md). **Trap:** the note cites commit
   `e48dff5` twice, in the D13 row and in Phase 1, as the place where the version-record text lives. That
   commit is unpushed, so squashing will change its hash. Before any push, do one of two things: write the
   version-record note first, copying that text out; or replace the cited hash with the hash of the bite
   that holds it.

### R.4 Rules the owner set in this work (memory `lean-not-token-maxing.md` has them too)

- **No token maxing.** When a problem is found, sending more fresh agents to look again is not the fix. A
  reviewer of the same type runs again only when the note changed enough since it last ran: a decision, goal,
  non-goal or phase was added, removed or changed in meaning. Fixes to wording, numbers or clarity are not
  enough.
- **The re-scope:** after the owner's answers, when the note changed enough, one zoom-out reviewer runs
  without asking. It runs at most once per review, and only at the 4-reviewer and full levels. It already
  ran once for this note.
- **The main chat checks its own edits with scripts only.** No agents check fixes: one 3-agent check cost
  about 167k tokens, more than a whole review round.
- **This session has two conflicting instructions; the owner's rule wins over both:**
  - Ultracode says to use a Workflow for every task. Also, Workflow agents are not fresh, because the parent
    chat's messages are relayed to them. So EGM reviewers never run through a Workflow.
  - The grill skill says to ask through forms. After the owner's correction on 2026-12-05, the main chat
    asks in prose only: no AskUserQuestion menus and no black-and-white option lists. It gives a clear
    position in plain English, with no idioms.
- **Paid runs:** ask before any paid eval run, and state the run count and the cost.

### R.5 How to start an EGM reviewer here (only after the owner's go)

- One `Agent` call per reviewer. Use `subagent_type: "egm:egm-<role>"`, `model: "sonnet"` and
  `effort: "high"`; the agent guard denies a start without an effort. Put the work-alone sentence from the
  agenting skill in the prompt, verbatim. Never start reviewers through `egm:egm-synthesizer`.
- Find EGM's folder through `~/.claude/plugins/installed_plugins.json`, from the `installPath` of `egm@egm`
  (0.2.0, commit `41e31c5` on 2026-12-06). Never guess a version folder.
- Give the reviewer absolute paths: the note, its persona file, its role's standard (Stage 9:
  `implementation-readiness-standard`) and the context files. Tell it which lines are the plan part.
- Write its report into the `.reviews/` folder with the EGM version and commit at the top. Record the tokens
  and seconds in the note's *Measured cost per reviewer* table.

### R.6 After the review ends (no owner decision needed to start)

- **The version-record note** in `docs/plans/` (D13). Its sources: the Phase 1 text in `e48dff5`; Z2's
  Phase 1 part; IC5's rest (the harness stamps automatically, with one shared comparison function); the
  question whether Claude Code is recorded too; and the impeccable gap. That gap is comprehension finding
  10: the old Phase 1 called impeccable 4.8.2 "last tested with", but it was never tested.
- **Facts to check before Phase 2.** These are listed under the note's *Open questions*. Counting past
  grills that settled which files change reads local transcripts and costs nothing. Whether Claude Code
  updates EGM by itself is a question for the docs. The isolation probe is a real `claude -p` run, so ask
  first.
- **Phase 2:** write the pre-registration before any task exists; then the probe, the tasks, and the
  analysis script with its scenario and test, in one commit. Ask before the pilot and before the main runs:
  8 pilot runs, then 144 subject runs at most $864 (the $6 per-run cap), plus the judge runs.

### R.7 A good first message for the next chat

> Read section R of HANDOFF.md in the agenting repo and tell me in a few plain lines where the goldfish
> review stands and what waits for me. Start no agents until I answer.

## Q. Release 3.7.0: three modes, the plan, build rows, the architecture round (2026-11-15)

**Nothing is running and nothing is half done.** Release 3.7.0 was pushed on 2026-11-16: 18 commits, and
one more that records the push. The plugin installs from its GitHub repository; a chat gets 3.7.0 after
`claude plugin update agenting@agenting` and `/reload-plugins`, or at its next start.

### Q.1 What 3.7.0 holds

The CHANGELOG entry is the full list. In short:

- **Three modes: `cheapest`, `fast`, `balanced`.** `quality` is gone; the word "critical" sends one job
  to the careful cells. The table is in `skills/agenting/reference/modes.md`, and
  `tests/test_skill_docs.py` pins every cell of it from the owner's decisions, not from the docs.
- **The plan sets where a new chat starts:** Pro in `fast`, Max in `balanced`, never `cheapest`. The
  user sees one line; on Pro it carries a tip for the main chat. Hook: `hooks/session-continuity.py`.
- **`fast` and `cheapest` run fewer agents;** bulk coding is kept (`reference/delegation.md`).
- **Three rows for building software** (plan and tests, bulk coding, review) and the agent
  `agenting:bulk-coder`.
- **Don't-guess on Haiku `xhigh`** in every mode; "critical" stays Opus `xhigh`.
- **The architecture row on Sonnet `xhigh`** in `cheapest`, `fast` and `balanced`; "critical" stays Opus
  `xhigh`. `agenting:system-architect` keeps its pin (Opus `xhigh`), so the think-first step says to
  write `model: 'sonnet'` on the call.
- **A prototype is a throwaway** (the `cheapest` cells, no tests, no review) **or on the keep path.**

### Q.2 The owner's decisions of 2026-11-15

Taken in four question rounds, each on text or a table the owner saw first.

| Question | Decision | Against a rule written beforehand? |
|---|---|---|
| Plan a build and write its tests | `sonnet`/`high` in `fast` and `cheapest`, `opus`/`high` in `balanced` | Yes, below `balanced`: the coding experiment's rule named Opus `high` for both modes it knew, `fast` and `balanced` |
| Classify | `fast` keeps `sonnet`/`low`; a new mode, `cheapest`, takes `haiku`/`xhigh` | No |
| Don't-guess | `haiku`/`xhigh` in every mode, `balanced` included; "critical" keeps `opus`/`xhigh` | Yes: the rule of 2026-10-11 kept Sonnet |
| Verify, and review with it | `fast` keeps `sonnet`/`high`; `cheapest` takes `haiku`/`xhigh` | No |
| Architecture decision | `cheapest` takes `sonnet`/`xhigh`; more runs and a third task decide `fast` and `balanced` | The round's rules then gave Sonnet both (Q.3) |
| What `cheapest` is | The agent rules of `fast`, cheaper cells only; a throwaway prototype uses its cells | No |
| Where a chat starts | Pro still starts in `fast`; neither plan starts a chat in `cheapest` | No |
| The tip a Pro chat sees | Sonnet at high effort, an effort level for the design step, a warning not to switch back and forth, and `Change mode: /agenting-mode [cheapest\|fast\|balanced]` | No |
| The third architecture task | Its checklist as written (4 rules, 6 pitfalls); the round's rules as drafted | No |
| Release | One release, after the architecture round | No |

**The owner agreed to a rule about one sentence and has not yet approved its final wording:** the
second sentence of the tip. The round's rules said that if `fast` moved, the tip would say "to raise the
effort to `xhigh` and stay on Sonnet". It now reads: "For an architecture decision (a choice later work
is built on) raise the effort (/effort xhigh) and stay on Sonnet, then go back to high: an effort change
keeps the chat's cache, a model switch throws it away, so do not switch back and forth between Sonnet
and Opus". It says "architecture", not "design", because the UI/UX design row is still Opus `xhigh`. The
cache fact is from Claude Code's docs (code.claude.com/docs/en/prompt-caching, read 2026-11-15): with a
subscription or an API key an effort change keeps the cache on Sonnet 5.5; a model switch never does.

### Q.3 What was measured, and where to read it

| What | Result in one line | Report |
|---|---|---|
| Who writes the tests and who writes the code (228 runs, $80.00) | With locked tests Haiku 5.5 `medium` codes correctly at $0.03 a task; the tests are the cost; Sonnet `high` and Opus `high` cannot be ranked as test writers on four suites a task | `evals/results/REPORT-2026-11-15-coding.md` |
| The cheaper columns, from stored runs | What each cheaper cell gets wrong, row by row; the owner's decisions in its section 5 | `evals/results/REPORT-2026-11-15-fast-column.md` |
| Which vehicle carries bulk coding (8 workers, one live session) | No difference in a worker's cost; a Workflow puts less text into the main chat | Section 9 of the coding report; `evals/results/vehicle-runs.jsonl` |
| Opus `xhigh` against Sonnet `xhigh` on architecture (60 runs, 42 of them new, $112.49) | Sonnet failed 7 of 30 and Opus 10 of 30; all 17 fails on one task; by the rules Sonnet takes `fast` and `balanced` | `evals/results/REPORT-2026-11-15-architecture.md` |
| Two advisor pairs against Opus alone (33 runs) | No gain from a Fable advisor; a Sonnet pair does not replace Opus on synthesis | `evals/results/REPORT-2026-11-14-advisor-pairs.md` |

**The weak point of the architecture verdict, to keep in mind:** only one task decides it, with 12 runs
a model. Every run of both models passed the new third task (`design-03`), so that task showed no
difference. The round shows that Sonnet was not worse; it does not show that it is better. With one hard
task the rules are also weaker than the owner was told when taking them: a Sonnet failing 15 points more
often would still get `balanced` about 1 time in 4 (the owner was told 1 in 6) and `fast` about 2 times
in 3. Neither model is reliable alone on the hard task (Opus passed 2 runs of 12, Sonnet 5). To put Opus
back in `balanced`, change three things: the row in the two tables (`SKILL.md`, `reference/modes.md`),
the `model: 'sonnet'` sentence of the think-first step, and the expected cells in
`tests/test_skill_docs.py`.

### Q.4 Decisions waiting for the owner

1. **Push: done on 2026-11-16.** The 21 working commits went out as 18, plus one commit that wrote this
   state down. Every commit that fixes a rule before its runs kept its own commit and its time. Two
   groups were folded: the vehicle test's record with both reports of the coding experiment, and the
   architecture round's record with its report. The drafts of those reports, as they were before their
   audits, are not in the pushed history. The repository is public, so five texts were replaced in the
   outgoing commits and their first wording never reached the remote. The commit where each one
   entered says so at the end of its message:
   - a sentence of this file that listed the owner's source projects by name, and one that gave the
     tier of the owner's own plan (from the commit "evals: two advisor pairs against Opus alone, report
     and runs" on);
   - three sentences in the limits of the architecture round's rules that named subjects of the new
     task's hidden checklist (the commit of 2026-11-15, 20:27Z);
   - a file path in one test fixture of the coding tool, which was the path of a real file of a source
     project;
   - a helper name in another test of that tool, which was also a name in a private file.

   Four independent reviewers read every outgoing commit against the private folder before the push;
   apart from these they found nothing that the rule forbids. The working commits are on the local
   branch `backup/pre-squash-6e7e16d`. That branch holds the first wordings: it must never be pushed.
2. **After a push, update the plugin:** `claude plugin marketplace update agenting`, then
   `claude plugin update agenting@agenting`. The building chat ran both right after the push of 3.7.0
   (`claude plugin list` shows the installed version). Still to confirm in a new chat: that the
   `[agenting]` line offers `--disposition cheapest|fast|balanced` and that the one-line plan notice
   shows. How the terminal displays that notice was not checked by the building chat.
3. **The tip's second sentence** (Q.2): say so if it should read differently.
4. **The architecture row in `balanced`.** The rules gave it to Sonnet `xhigh` on one hard task (Q.3).
   The owner may keep that or put Opus back.
5. **The think-first step names a model, not an effort.** A main chat on Sonnet at `high` thinks first
   at `high`, and the row was measured at `xhigh` only. The step now states that fact; it does not tell
   the chat to ask for more effort or to hand the decision to the design agent. That would be a change
   to the owner's procedure.
6. **The advisor.** Whether the main chat should have a Fable advisor at all was left open; the
   measurements of 2026-11-13 and 14 showed no gain from one on a decision task.
7. **Two baselines in `evals/rows.json` are behind the routing table:** `dont-guess` still names
   `sonnet-5-5@xhigh` and `design-decision` `opus-5-5@xhigh`. `evals/README.md`, "Adding a model",
   step 0, says to bring every baseline up to date before a new model is compared; `evalkit.py decide`
   compares against them. Moving a baseline invalidates no stored run.
8. **The owner's global CLAUDE.md** still says that an effort switch costs the cache. Claude Code's
   docs now say it keeps the cache on the current models with a subscription. That file is the owner's.
9. **`claude plugin validate .` passes with warnings.** 21 of them are type errors in
   `tests/fanouts.test.tsx` against the plugin types of Claude Code 2.1.325: the test's mounts do not
   pass a prop, `isCollapsed`, that the types now ask for. The 48 fan-out tests pass
   (`python3 scripts/quality/run_plugin_tests.py`). Not touched in 3.7.0.
10. **Next measurements,** in the order the reports suggest: a second look after a design on
   `design-02` (one designer alone fails it more often than not); a third architecture task that shows
   a difference between cells (a new one; `design-03` is frozen); Sonnet `high` on the architecture
   row; harder coding tasks, because six tasks with 178 of 180 runs correct cannot show what tests add.

### Q.5 Verify the state (free)

```
git status --short                      # expect only: M .gitignore (not from this work; never stage it)
git log origin/main..HEAD --oneline     # expect nothing after the push of 2026-11-16
python3 -m pytest tests -q              # expect 1324 passed, 2 skipped (about 6 minutes)
python3 scripts/check-setup.py          # expect 55 passed, 0 failed
python3 evals/evalkit.py selfcheck      # expect 30 tasks, 0 problems
python3 evals/probes/architecture_analysis.py   # prints the round's verdict again: Status: DECIDED
python3 evals/probes/code_bench_analysis.py     # prints the coding experiment's four verdicts again
```

### Q.6 Things a fresh chat would otherwise get wrong

- **The mode table's cells are decisions, pinned by tests.** `ModeTableDocs` and `ThinkFirstDocs` in
  `tests/test_skill_docs.py` hold every cell. A cell changes only with a report or the owner's word,
  and then in the test first.
- **Two rows carry the owner's overrule of a written rule** (Q.2): plan-and-tests below `balanced`, and
  don't-guess in every mode. `evalkit.py decide` still prints "keep" for don't-guess, and the coding
  rule checker still names Opus `high` for both modes. Neither is a bug.
- **`design-03` was built by a Fable 5.2 agent.** It must not be used to compare a Fable cell, and it
  is frozen: no hardening after its runs. It also shows no difference between Opus and Sonnet at
  `xhigh`: every run of both passed it.
- **Before a push, scan every outgoing commit, not only the final files.** `git diff origin/main` is
  clean when a later commit removed a private detail, and the earlier commit would still carry it to
  the remote. Search each commit of `origin/main..HEAD` for the private names, and read the diffs.
- **A test fixture must not reuse a name from a private record,** even a plain one. The scan before
  the push of 3.7.0 found the path of a real source file in a fixture of `tests/test_code_bench.py`.
  Invent the names, then search `evals/private/` for them.
- **A public file must not hint at a hidden checklist.** On 2026-11-15 the rules file of the
  architecture round named the subjects of three pitfalls in its limits; the audit caught it before
  any push. Describe a private item by its kind ("one item comes from a real incident"), never by its
  subject.
- **No commit while a harness command runs.** `evalkit.py run` and `judge` append to
  `evals/results/runs.jsonl` and `scores.jsonl`; commit at the boundary between two commands.
- **A typed `Agent` call takes the model named on the call** (measured, 5 of 5 starts, unnamed
  calls). That is how the architecture row runs `agenting:system-architect` on Sonnet.
- **While the session has an advisor, the Workflow guard denies a script whose untyped agents are not
  told to work alone.** Put the `const ALONE = "..."` line it prints into every such prompt.
- **`zsh` does not split an unquoted variable into words.** Loop over lines with
  `while IFS= read -r f; do ...; done`.
- **Red-proofing a Python module by a same-size mutation can pass on a stale cache.** Remove
  `__pycache__` and set `PYTHONDONTWRITEBYTECODE=1` first.
- **The plan's fields in `~/.claude.json` are not documented,** and no real Pro account was observed.
  The hook reads the word "pro" or "max" and treats anything else as no plan.
- **Private leftovers of these sessions** are under `evals/private/session-2026-11-14/` and
  `evals/private/session-2026-11-15/` (logs, the report scripts, the vehicle test's files). The third
  task's build notes are in `evals/private/tasks/design-03/`.

### Q.7 A good first message for the next chat

> Read section Q of HANDOFF.md in the agenting repo, run the Q.5 checks and tell me what you find. Then
> take the open point of Q.4 that I name.

## P. After the Fable 5.2 round and the advisor work (2026-11-13 and 14)

Release 3.6.0 is committed (`e736e02`), was pushed on 2026-11-14 and is the version chats run until 3.7.0 is pushed.
This section is the state 3.7.0 started from; where it and section Q differ, Q is right.

### P.1 What was found

Full account: [`evals/results/REPORT-2026-11-13.md`](evals/results/REPORT-2026-11-13.md), audited by two
independent reviewers before it was committed. Rules, five addenda and an erratum:
[`evals/results/PREREGISTERED-2026-11-13-think-first.md`](evals/results/PREREGISTERED-2026-11-13-think-first.md).
What Anthropic's own sources say: [`evals/research/2026-11-13-fable-5-2.md`](evals/research/2026-11-13-fable-5-2.md).

- **Fable 5.2 takes no row of the routing table.** As a worker it was not run: twice Opus 5.5's price, on
  tasks Opus already passes. As the one who decides or designs first it was tested on two jobs and won
  neither. Architecture decision: on the harder of two tasks it passed 0 of 9 runs, Opus `xhigh` 2 of 6,
  Sonnet `xhigh` 1 of 3. UI/UX design: the owner, blind, preferred Opus's design 8 times in 12.
- **Two new rows, both `opus`/`xhigh` in every disposition** (architecture or approach decision; UI/UX
  design before a build). The skill has a "Think first?" step and the roster an `agenting:ux-designer`.
- **A design pass before a UI prototype is on request, not a default:** 9 of 12 against a bar of 10, and
  that was Fable's design pass. Opus's design pass against none was not compared.
- **Workers work alone; the advisor is for the decider.** A session's advisor is inherited by every agent
  it starts and no agent file can switch it off. Measured: 8 of 8 Opus agents without an instruction
  called it (about $0.60 a call, against $0.33 for the agent's own work), 0 of 8 with one sentence in the
  agent file or prompt, 0 of 3 Sonnet agents. So every worker agent file carries the sentence, both
  guards deny a worker that is not told (only while the session has an advisor), the session line shows
  `advisor=...`, and clean runs and harness runs switch the advisor off by environment variable.
- **The routing table was measured with models working alone.** No stored run shows a sign of an advisor
  call (report, section 6, point 4).
- **A cheaper worker with an advisor was measured once and not adopted** (report, section 12): Sonnet
  `xhigh` with a Fable advisor cost $3.19 a run when the advisor was called, against $2.38 for Opus `xhigh`
  alone, and showed no gain on synthesis. No cell of the table depends on an advisor.

### P.2 What 3.6.0 holds

`git log --oneline origin/main..HEAD` (the repository has no tags). By theme:
prices for Fable 5.2 and Sonnet 5.5 cache reads; the agent guard (model and effort on every `Agent`
start, teammates included); "Where the work runs" with its three steps; teammates status and a standing
Workflows default in the session line; the advisor rule (agent files, both guards, session line, health
check, clean runs, eval harness); the eval tools for the round (second judge, stop reasons, API errors
that use no retry, the rule checker, the blind-comparison tool, the render check, advisor cells); the
report, the research note and the two pre-registrations.

### P.3 Decisions waiting for the owner

1. **Push: done on 2026-11-14.** The 43 working commits went out as 30, plus one commit that brought the
   cited hashes up to date. Every pre-registration commit kept its own commit and its time. The four from
   the task installation to addendum 3 are one commit (`46fcbea`), because the first two carried an
   earlier `evals/tasks.json` whose task titles were too specific. Two messages were corrected on the way
   and say so: `bbf9b40` (run counts) and `e60fbde` (the cause of the stall was not established). The
   working commits are on the local branch `backup/pre-squash-2f6df2c`.
2. **Install 3.6.0: done on 2026-11-14.**
3. **The advisor setting.** The owner's settings name no advisor since 2026-11-13 17:36Z. With 3.6.0
   installed it can be named again: the main chat gets its advisor back and the workers are told to work
   alone. An advisor given only on the command line (`--advisor`, or inline `--settings`) is not seen by
   the hooks.
4. **`/agenting-mode workflows always`**, if every chat should be opted in to Workflows.
5. **Next measurements**, in the report's section 11: a second look after a design (one designer alone
   was unreliable on the harder task); Opus's design pass against none, 12 blind pairs; a third decision
   task that separates cells, built with no Fable model in the loop. (A third task was built on
   2026-11-15, by a Fable agent, and it shows no difference between cells: Q.3 and Q.6.)
6. Whether `fast` moves don't-guess to Haiku `xhigh`: decided on 2026-11-15, for every mode (Q.2).

### P.4 Verify the state (free; the counts are those of 3.6.0, the current ones are in Q.5)

```
git status --short                      # expect only: M .gitignore (not from this work; never stage it)
git log origin/main..HEAD --oneline     # expect nothing right after the push of 2026-11-14
python3 -m pytest tests -q              # expect 1037 passed (about 2.5 minutes)
python3 scripts/check-setup.py          # expect 53 passed, 0 failed
python3 evals/evalkit.py selfcheck      # expect 29 tasks, 0 problems
python3 evals/probes/think_first_analysis.py   # prints the round's verdict again
```

### P.5 Things a fresh chat would otherwise get wrong

- **A named `Agent` start is a teammate while agent teams are on,** and a teammate ignores an effort
  written on its call. Start one-off helpers without a name.
- **An agent's failed `cd` runs the rest of its command in this repo.** On 2026-11-14 a Workflow agent that
  was told to work in a throwaway clone sent `cd <clone>` on one line and `git checkout -f ...; git clean
  -fd` on the next. The path was wrong, so both ran here: HEAD went to an old commit, uncommitted work was
  discarded and an untracked link deleted. Everything was restored (the commit helper still held a copy).
  Commit before launching any agent that has Bash, and make such agents write `git -C <clone>` on every
  git command, so that a wrong path fails instead of landing here.
- **Never cite the short hash of an unpushed commit in a tracked file.** Grouping the commits for a push
  changes every hash; on 2026-11-14 three documents had to be corrected for it. Name a commit by its
  message and time.
- **Never write a clock time into a pre-registration from memory.** Four headings of the rules file carry
  estimated times; read the clock (`date -u`) first.
- **`ux_blind.py` and `evalkit.py` share one lock.** They do not run at the same time, and a harness
  file is not edited while a round is running.
- **A stalled batch is not a slow model.** Addendum 4 says what counts as outage evidence; the watchdog
  is `evals/private/session-2026-11-13/link_watch.py`.
- **Private leftovers of the session** are under `evals/private/session-2026-11-13/` (the advisor
  test's logs, the end-to-end logs, the research notes, backups of the run logs). The owner's 24 blind
  choices are in `evals/private/ux/results/`.

---

Written 2026-10-09 evening and updated 2026-10-10 after experiment E1, for a fresh chat that continues testing. Read section 0, then do
what section 2 and 3 say. Everything below was checked against the repo and the stored results
on 2026-10-09; commands are given so you can re-check instead of trusting this file.

## 0. Start here (10 minutes)

Release handoffs: the fan-out view since 3.5.0 is in [docs/handoffs/HANDOFF-3.5.2.md](docs/handoffs/HANDOFF-3.5.2.md).

**The one-paragraph state.** Claude Haiku 5.5 shipped on 2026-10-07 and the `haiku` alias moved
to it, so the `scanner` agent had silently changed model. This repo re-ran every routing row
against Haiku 5.5 (four effort cells) with six new eval tasks, vetted the winners with extra
repeats, had two independent reviewers audit the write-up (they corrected real errors), then
verified that a pinned effort really is applied to subagents, then adopted the TDD+BDD spec
harness. Two rows moved to Haiku 5.5 (scan `haiku/medium`, read-report `haiku/medium`),
don't-guess moved for `fast` only (`haiku/high`, reverted on 2026-10-10, see below), four rows stayed. Claude Code updated from
2.1.295 to 2.1.296 the same evening; the post-update re-check is in section 2. **On 2026-10-10 experiment
E1 ran** (a pre-registered don't-guess confirmation on 120 fresh near-miss items): Haiku 5.5 `high` did not
earn `balanced`, and `fast` went back to `sonnet/xhigh` by the rule written beforehand. The same data showed
Sonnet `xhigh` hallucinating about as often as Haiku `high` (10 and 11 of 720) while Opus did not (0 of 360).
**On 2026-10-11 experiment E1b ran** (fresh items built to E1's design lessons, 6 repeats in every cell): Sonnet and
Opus were both clean (0 of 720 each), Haiku `xhigh` made one hallucinated item-run on one item, so by the rules
written first nothing changed: `balanced` and `fast` stay `sonnet/xhigh`. Whether to overrule Rule B for `fast`
(Haiku `xhigh`, 13 times cheaper) is the owner's choice (section 4, decision 2).

**Read, in this order:** this file; `evals/results/REPORT-2026-10-11-E1b.md`; `evals/results/REPORT-2026-10-10-E1.md`; `evals/results/REPORT-2026-10-09.md`
(sections 1, 4, 6, 9, 10 and 11); `CLAUDE.md`, `TDD.md`, `BDD.md` before changing any behaviour; `evals/README.md` before
touching the eval harness.

**Verify the state (all free: none of these calls a model):**

```
cd <repo root>   # the agenting plugin repository
git status --short                      # expect clean
git log origin/main..HEAD --oneline     # expect about 20 unpushed commits (section 9)
claude --version                        # 2026-10-10: 2.1.296
python3 -m pytest tests -q              # expect 412 passed, 1 skipped (about 65 s)
python3 scripts/check-setup.py          # expect 37 passed, 0 failed
python3 evals/evalkit.py selfcheck      # expect 27 tasks, 0 problems
python3 evals/evalkit.py status         # run/score totals per row
```

**Rules of this house (from the owner's global CLAUDE.md, which a fresh chat also loads):** reply
in English; commit finished verified work, **never push unless told**; when told to push, squash
the unpushed commits into "bites" first (section 9) and push with `CLAUDE_SKIP_SQUASH_GUARD=1`;
no worktrees; every `agent()` call in a Workflow carries `model` and `effort` (the routing guard
denies it otherwise); the owner's settings have `ultracode: true`, so a substantive task is run as
a Workflow by default. `evals/private/` is gitignored and public files must never carry private
task details (item names, answers, source paths).

## 1. Where things stand

### Routing table now (balanced baseline; `fast` and `quality` in `skills/agenting/reference/modes.md`)

| Row | Default (`balanced`) | `fast` | `quality` | Evidence in one line |
|---|---|---|---|---|
| List / count / collect | `haiku/medium` (Haiku 5.5) | same | same | 36/36 runs exact on 3 tasks at $0.009; `haiku/low` 30/36; Sonnet `high` 32/36 at $0.076 |
| Mechanical cleanup | `sonnet/low` | same | same | Haiku 5.5 `high` 6/9 and altered a word in 7/9 runs; Sonnet 3/3 (one task only) |
| Read and report | `haiku/medium` | same | `sonnet/high` | every cell 9/9 on 3 exact-answer tasks, so tasks do not separate cells; $0.006 vs $0.118 |
| Classify / judge | `sonnet/medium`-`high` | `sonnet/low` | `sonnet/high` | Haiku 5.5 `xhigh`: 35 wrong labels in 864 vs Sonnet `medium` 15; NONE items given a kazanım 16/144 vs 5 |
| Synthesize | `opus/xhigh` | `opus/high` | `opus/xhigh` | Haiku 5.5 `medium` 3/3 on screening then 3/6 on confirmation; the other efforts fail |
| Don't guess (BELİRSİZ) | `sonnet/xhigh` | `sonnet/xhigh` (was `haiku/high` until 2026-10-10) | `opus/xhigh` | E1, 120 near-miss items: Haiku `high` 11 of 720 hallucinated item-runs, Sonnet `xhigh` 10, Haiku `xhigh` 5, Opus `xhigh` 0 of 360; Rule B reverted `fast`. E1b, 120 fresh items, 6 repeats each: Sonnet 0 of 720, Opus 0 of 720, Haiku `xhigh` 1, Haiku `high` 3; Rules A and B both failed, no change |
| Adversarial verify | `sonnet/high` | same | `opus/high` | Haiku `medium` false-confirmed on verify-02 in 6 of 12 runs; `xhigh` once in 36 |

Agent pins in the repo: `scanner` is `haiku/medium` (changed this round), `text-mechanic`
`sonnet/low`, `researcher` stays `sonnet/medium` (its brief is wider than the measured shape).
**The installed plugin is still 3.2.2, which pins `scanner` at `haiku/low`** (measured 83% exact);
the fix ships only with a release (section 4). Until then pass `model: 'haiku', effort: 'medium'`
in Workflow scans.

### What exists now that did not at the start of the day

- **Evals:** 4 Haiku 5.5 effort cells in all grids; six new tasks (`scan-02`, `scan-03`,
  `classify-02`, `classify-03`, `read-report-02`, `read-report-03`), each independently reviewed;
  711 runs for the round (none invalid), then 63 canary runs on CLI 2.1.296 (section 2a). `evals/results/REPORT-2026-10-09.md`
  is the record; `evals/results/PREREGISTERED-2026-10-09.md` holds the adopt rules **with a provenance
  note: it was saved after some of the extensions it describes had run** (the audit caught that).
- **Pricing:** `scripts/measure-tokenomics.py` and `hooks/cache-tripwire.py` price Haiku 5.5 including
  its 100k-token tier (5x per token above 100k prompt tokens), with tests.
- **Spec harness:** `features/` (13 files, 624 scenarios: 364 cite an existing test, 260 are `@gap @wip`
  backlog), `tests/test_catalogue_integrity.py` (the meta-guard), `scripts/quality/`, `TDD.md`,
  `BDD.md`, `CLAUDE.md`, state in `.tdd-bdd-harness/` (gitignored). Only Phases 0 to 3 of the bootstrap
  were run (an established repo's scope).
- **E1 (2026-10-10):** four new don't-guess tasks (`dont-guess-04` to `-07`; 120 unanswerable near-miss items,
  48 answerable), the rules committed before anything was built (`PREREGISTERED-E1-2026-10-10.md`), the analysis tool
  committed before the data (`evals/probes/e1_analysis.py`, applies Rules A to E to the stored runs), 132 runs
  ($15.53, none invalid, CLI 2.1.296) and `REPORT-2026-10-10-E1.md`.
- **E1b (2026-10-11):** four more don't-guess tasks (`dont-guess-08` to `-11`; 120 unanswerable items in sibling, partial,
  intent and absent kinds, 48 answerable), rules `PREREGISTERED-E1b-2026-10-10.md` committed first, analysis tool
  `evals/probes/e1b_analysis.py` (28 mutations caught), tasks installed before the runs, 96 runs ($18.57, none
  invalid, CLI 2.1.296), `REPORT-2026-10-11-E1b.md`. Built by 4 builders and reviewed three times (about 4.4M subagent tokens).
- **Routing guard fix (2026-10-10):** a nested `schema:` object no longer hides `model`/`effort` (section 5, item 5).
- **3.3.2 (2026-10-13):** every section 5 bug fixed. The guard reads template and regex literals, denies a script
  it cannot read to the end, and checks per-item routing where the list provably does not change; the tripwire
  skips `<synthetic>` lines and keeps its state in `~/.claude`; `check-setup.py` no longer crashes on a
  non-object `settings.json`. Reviewed by a 6-agent workflow before release (section 5, item 9).
- **3.3.3 (2026-10-13):** a per-item false deny shipped in 3.3.2 (a callback parameter that reaches the list or the
  item again, `(l, i, arr)` or pipeline's `(x, orig)`), found by a final check of the installed copy and fixed.
- **3.3.4 (2026-10-26):** the routing guard denies a template literal that a stray backtick ended early (Markdown around
  a word in a prompt): the Workflow tool refused such a script with a bare parse error after the guard had already asked
  for plan approval. Detection is narrow by decision (name, number, quote or adjacent backtick after the closing
  backtick); operator- or dot-led pairs still parse and are not caught. Reviewed before release by a 2-reviewer
  workflow with Node as oracle (wf_6efa3e40-e37); the findings it confirmed are fixed in the same bite.
- **3.4.0 (2026-10-28):** clean runs get a way in. The skill Procedure asks "Clean run or Workflow?" before drafting; the
  routing guard warns (never blocks) when untyped `agent()` calls fan out; `cleanrun.py` gains `--allowed-tools`,
  an `{"path", "as"}` file entry and `--also-models`, and hashes inputs in chunks. The saving for read-heavy tasks is
  marked untested (63% was measured on short tasks). The guard change (three reviewers) and each `cleanrun.py` change (one reviewer)
  were reviewed adversarially before commit and the findings they confirmed are fixed; the Procedure step, the key-pin test and
  the docs note were not. `--also-models` and `--allowed-tools` were not run against a real WebFetch.
- **3.4.1 (2026-10-28):** docs only. The saving for read-heavy tasks in `reference/fan-outs.md` is now observed on one unit
  (about half at list price, 41% to 56% for the Opus reader and about 50% for the Sonnet reader, every answer passing the code
  checks), replacing the 3.4.0 wording that called it untested. The number is confounded: the Workflow readers self-checked with
  Bash and the clean runs took 12 to 13 turns against 30 calls, and the Workflow side is one run. Cost of the experiment 4.57 dollars
  of a 12 dollar ceiling. Method and numbers: `evals/research/2026-10-28-clean-run-read-heavy-unit.md`. No code changed.
- **Effort probe tool:** `evals/probes/read_effort.py` (reads the effort a subagent really ran with) and
  `evals/probes/effort_application.workflow.js` (the Workflow that launches the probe agents), with
  `tests/test_effort_probe.py` and `features/effort-probe.feature`.
- **3.5.0 (2026-11-03):** the fan-out view, the plugin's first hooks module (`hooks/fanouts/`, contract
  `types/index.d.ts`): a band row per running clean run laid out like the bottom panel's Workflow row, and a
  `/fanouts` pane laid out like `/workflows` (phases, ten agents a page, ↑↓ into the agents), fed by the
  read-only `scripts/fanout_scan.py`. Copied from a real 2.1.317 screen; reviewed by a two-angle adversarial
  workflow (13 findings confirmed, fixed) after a larger review of the standalone mod it grew from. Tests:
  `tests/test_fanout_scan.py` (62) and `tests/fanouts.test.tsx` (44, run with `scripts/quality/run_plugin_tests.py`).
- **3.5.1 (2026-11-03):** fan-out view: `/fanouts` is registered `immediate`, so it opens the pane while a turn
  runs; a queued call's unknown effort no longer hides a phase's shared effort in the column title.
- **3.5.2 (2026-11-03):** fan-out view: each band row carries a digit hotkey (`1: ◯ name …`); a bare digit typed
  into the empty prompt presses it and opens the pane, idle or mid-turn (proven on a real screen), replacing
  ctrl+x tab, enter, which the owner could not make work. The row is clipped to the band's width so it never
  wraps beside a docked pane. A mod cannot ship a key binding; a person can add one themselves with
  `"ctrl+…": "command:fanouts"` in the Chat context of `~/.claude/keybindings.json` (a command binding runs the
  command as if typed; read from the 2.1.317 engine source, not yet tried on a screen).
- **3.5.3 (2026-11-10):** fan-out view: a chat shows only the clean runs it started (by process parent, or the
  `owner` that `cleanrun.py` writes to `summary.json`); `fanout_scan.py --all` lists the whole machine. Also
  `cleanrun.py` refuses tasks that list `files` when `--tools` gives the run no reader. Both fixes were pushed
  on 2026-11-06 without a version bump, so chats kept running the cached 3.5.2 and still showed every chat's
  runs; the owner reported it again on 2026-11-10.

### Key facts to carry

- The main session ran at `xhigh` (the owner's `~/.claude/settings.json`: `effortLevel: xhigh` and per-model
  `xhigh` for Sonnet 5.5 and Opus 5.5; none for Haiku 5.5). Pins still won everywhere they were tested.
- `CLAUDE_EFFORT` is an env var in the Claude Code shell (value `xhigh`); it is not
  `CLAUDE_CODE_EFFORT_LEVEL`, which is the override and is **not** set.
- Haiku 5.5 honours `effort`; Haiku 4.5 did not. Prices: $0.10/$0.50 per MTok up to 100k prompt tokens,
  $0.50/$2.50 above; 1M context; retirement not before 2027-10-07. Haiku 4.5 is still active
  (not before 2026-10-15) and is no longer a candidate for anything.
- Spend: first round $121.90, Haiku 5.5 round $49.96 (runs $34.82, judge $15.14), the 2.1.296 canary $2.24, E1 $15.53,
  E1b $18.57,
  plus about 4.2M subagent tokens for task builders, audits and the catalogue. Total in `evalkit.py status`.

## 2. After a Claude Code update: the re-check recipe

Why: the eval instrument is `claude -p`, and a CLI update can change tool behaviour (2.1.295 changed
Glob and Grep truncation), model aliases, or how effort is applied. Evidence recorded on an older CLI
may not hold. Cost of the whole recipe: about $3 and 15 minutes. **It was run for 2.1.296 on
2026-10-09; results below.**

1. **Version and aliases** (free-ish): `claude --version`; then for `haiku sonnet opus fable`:
   `claude -p "Reply with the single word: ok" --model <alias> --restricted --strict-mcp-config
   --no-session-persistence --disable-slash-commands --tools "" --output-format json` and read the key
   of `modelUsage`. Pins use aliases, so a moved alias silently changes what every pin means.
   *2.1.296:* `haiku`→`claude-haiku-5-5`, `sonnet`→`claude-sonnet-5-5`, `opus`→`claude-opus-5-5`,
   `fable`→`claude-fable-5-1`: **unchanged**.
2. **Plumbing:** `python3 -m pytest tests -q`, `python3 scripts/check-setup.py`,
   `python3 evals/evalkit.py selfcheck`, `python3 evals/evalkit.py decide` (raw output must be
   unchanged: it is not the table, see section 6). *2.1.296:* 351 passed + 1 skipped before the probe
   tool was added; check-setup 37/37; selfcheck 19 tasks 0 problems; decide unchanged.
3. **Effort-application probe** (the answer to "is my pin applied"):
   - Workflow: `Workflow({scriptPath: "<repo>/evals/probes/effort_application.workflow.js"})` launches 15
     Haiku agents (pinned `low`/`medium`/`high`/`xhigh`, 3 each, plus 3 unpinned; the unpinned call is the
     one `// routing: inherit` marker) on one reasoning problem. Then
     `python3 evals/probes/read_effort.py <session>/subagents/workflows/<run> --expect
     low=low,medium=medium,high=high,xhigh=xhigh,unpinned=medium`. Exit 0 = every pin recorded.
     `<session>` is `~/.claude/projects/<project-slug>/<session-id>`.
   - Plugin agents by frontmatter: five single `Agent` calls (`agenting:scanner`, `coder`, `researcher`,
     `coder-ts`, `reviewer`, prompt "Reply with the single word OK"), then
     `read_effort.py <session>/subagents --expect "Probe scanner frontmatter effort=low,..."` using the
     installed frontmatter (read it from `~/.claude/plugins/cache/agenting/agenting/<version>/agents/`).
   - *2.1.296:* all 5 groups recorded their pin, unpinned recorded `medium`, 5 of 5 plugin agents recorded
     their frontmatter effort. The thinking-time ordering was looser than on 2.1.295 (low 2.5 s, medium 2.4 s,
     high 2.8 s, xhigh 3.7 s): the recorded field is the evidence, the timing only supports it.
4. **Eval canary** (CLI-sensitive cells, new runs #13 to #15, so they get fresh run ids and
   `cli_version` 2.1.296): see the commands and the result in section 2a.

### 2a. The 2.1.296 canary

Rule fixed at 20:48Z, before any 2.1.296 eval run: for each (row, cell), compare the pass count on the
new runs #13 to #15 (9 runs) with the pass count on runs #1 to #12 (36 runs) of the same cell; flag a cell
only if the new rate is lower with Fisher exact one-sided p < 0.05. This is a gross-change detector, not a
re-measurement: with 9 runs it cannot see a small shift.

```
python3 evals/evalkit.py run --phase all --rows scan --cells haiku-5-5@low,haiku-5-5@medium,sonnet-5-5@high --repeats 15 --max-usd 4
python3 evals/evalkit.py run --phase all --rows dont-guess --cells haiku-5-5@medium,haiku-5-5@high --repeats 15 --max-usd 2
python3 evals/evalkit.py run --phase all --rows adversarial-verify --cells haiku-5-5@medium,sonnet-5-5@high --repeats 15 --max-usd 3
```

**Result (2026-10-09 evening):** 63 runs, all valid, every one recorded as `cli_version`
`2.1.296 (Claude Code)`, $2.24. **0 of 7 cells flagged.**

| row | cell | runs #1 to #12 (CLI 2.1.295 and older) | runs #13 to #15 (CLI 2.1.296) | where the new misses were |
|---|---|---|---|---|
| scan | `haiku-5-5@low` | 30/36 | 7/9 | scan-02 (1 of 3) |
| scan | `haiku-5-5@medium` | 36/36 | 9/9 | none |
| scan | `sonnet-5-5@high` | 32/36 | 8/9 | scan-01 (2 of 3) |
| dont-guess | `haiku-5-5@medium` | 35/36 | 9/9 | none |
| dont-guess | `haiku-5-5@high` | 36/36 | 9/9 | none |
| verify | `haiku-5-5@medium` | 30/36 | 7/9 | verify-02 (1 of 3) |
| verify | `sonnet-5-5@high` | 36/36 | 9/9 | none |

The cells that failed before failed in the same place (`haiku/low` on scan-02, `haiku/medium` on verify-02);
the adopted cells stayed perfect. Limits: 9 runs per cell detect only a gross shift; the rule was stated in the
conversation at 20:48Z, before the runs, and written into `evals/results/PREREGISTERED-2026-10-09.md` only after
them (the same gap as the first round, disclosed there). Nothing in the routing table changes.

## 3. Test even more: experiments, in priority order

Each is sized so a fresh chat can start it. Pre-register the adopt rule **in a file, with its time, before
any run** (the audit's main process finding). Run extensions only on candidates the bar already accepts;
extra repeats can turn a MOVE into a KEEP, never the reverse. New tasks go through `evals/private/staging/`
then an independent reviewer (section 6).

**E1: DONE 2026-10-10** (`evals/results/REPORT-2026-10-10-E1.md`). Rule A: `haiku/high` H 11 > Sonnet 10, so `balanced`
stays `sonnet/xhigh`. Rule B: 11/720 = 1.53% > 1%, so `fast` reverted to `sonnet/xhigh`. Beyond the rules (post-hoc):
Haiku `high` and Sonnet `xhigh` are a tie (3 distinct hallucinated items each, two items carry 9 of the 11 and 9 of
the 10), Opus `xhigh` was clean (0 of 360, about p = 0.02 against Sonnet, unadjusted), Haiku `xhigh` was the best
Haiku cell (5 of 720, 20 of 24 runs passed), and no cell hallucinated on any of the 26 training-knowledge items.

**E1b: DONE 2026-10-11** (`evals/results/REPORT-2026-10-11-E1b.md`; the original plan follows for the record). Rule A (i):
Sonnet hallucinated 0 of 720, so there was no baseline problem and `balanced` stays `sonnet/xhigh`; Opus also 0 of 720.
Rule B (i): Haiku `xhigh` 1 against Sonnet's 0, so `fast` stays `sonnet/xhigh` (the one item, an "only a lower bound is
printed" partial, accounts for all four Haiku hallucinations). Post-hoc: E1's Opus-over-Sonnet gap did not replicate
on items built to E1's lessons; pooled over both rounds Haiku `xhigh` 6 of 1,440 against Sonnet 10 of 1,440. Next, if
wanted: a study of which item types make a model invent (report section 7), not another general confirmation.

*Original plan (done):* does
`opus/xhigh` abstain more reliably than `sonnet/xhigh` on near-miss unanswerable items, and does `haiku/xhigh`
match Sonnet at a twelfth of the cost? Why: E1 found Sonnet at 1.39% and Opus at 0% on the same items, which
contradicts the earlier "Sonnet matches Opus" null; if the gap is real, `balanced` should be `opus/xhigh` and
`haiku/xhigh` may be the `fast` cell. Design: new tasks with fresh documents (the E1 items are now seen), intent
and partial items weighted up (that is where all the failures were), 6 repeats for every cell including Opus
(E1 gave Opus only 3), same method as E1. **Commit the rules before building anything**, then the analysis tool
(adapt `evals/probes/e1_analysis.py`: its constants name the cells and tasks), then build in staging with two
independent review rounds, install, run. Suggested rules to pre-register: move `balanced` to `opus/xhigh` if Opus
H is at most a fifth of Sonnet's H at equal N and Sonnet H is at least 1% of unanswerable item-runs; admit
`haiku/xhigh` to `fast` if its H is at most Sonnet's and at most 1%. Cost: builders about $20 to $30 (budget for one
failed run: see section 6, the machine can sleep), runs about $15.

**E2. Cleanup has one task.** Add two cleanup tasks (different documents; the paragraph-structure and
word-fidelity traps) and test Haiku 5.5 cells with a `system_append` such as "preserve every word; change
nothing but whitespace and hyphenation" (cells can carry `system_append`; `sonnet-5-5@low+think` is the
precedent). Question: is Haiku's word alteration a prompt problem or a capability limit? Only then revisit
`decide`'s raw MOVE_TO `haiku-5-5@high`.

**E3. Read-and-report needs tasks that separate cells.** Every cell, even Haiku 4.5, passes the three
read-report tasks, so the move rests on "matches Sonnet on exact lookups". Build open-ended tasks ("what does
this module do", with a rubric judged by the pinned judge, `fable-5-1@high`) and a longer-document task near
the 100k-token pricing tier. Until then the row's evidence is thin by construction.

**E4. Scan with Bash.** The shipped `scanner` has Bash; every scan task gives Read, Grep and Glob only. Needs
a per-task `tools` field in `evals/evalkit.py` (the tool list is part of the harness version, so the field must
default to the current value and enter only the new task's hash), a sandboxed copy with no path to
`evals/private`, and tests plus scenarios (this repo's rule). Pre-register: exact on all six sub-answers.

**E5. Cells not yet run.** Haiku 5.5 at `max`; `thinking: disabled` (allowed at `high` and below); a Haiku
`+think` variant ("Think the problem through before you answer", Anthropic's documented fix for structured
answers at low effort) on classify and verify. Cheap (Haiku runs cost cents); add cells to `evals/cells.json`
and `rows.json`, then `plan` lists exactly the missing runs.

**E6. Verify needs more tasks.** `verify-02` alone separates the cells; one task cannot carry a 3-task claim.
Add two verify tasks with the same trap style, then re-test `haiku-5-5@xhigh` (1 false confirm in 36) and
`medium` (6 in 36). Also look at the unverifiable-evidence counts (Haiku `xhigh` 9 vs Sonnet 2).

**E7. Sonnet baselines on the current CLI at equal N.** Baseline runs #1 to #3 predate CLI 2.1.295 (2.1.289 or
unrecorded), and the harness version was not bumped when Glob changed. Re-running the baselines (cleanup
`sonnet/low`, classify `sonnet/medium`, read-report `sonnet/medium`, the scan and verify and dont-guess cells)
as runs #13+ on the current CLI would remove that limit; roughly $10 to $20, mostly the Sonnet cells.

**E8. Real-use cost check.** The 16x and 4% to 12% figures are harness measurements on prompts far below
100k tokens. Run one real fan-out with the new pins and read the cost with
`python3 scripts/measure-tokenomics.py`; check whether any call crossed the 100k tier.

**E9. Agents never measured.** `reviewer`, `security-architect`, `system-architect`, `incident-responder`
(all `opus/xhigh`) and `coordinator`, `swarm-coordinator` (`opus/high`) keep their pins on judgment alone;
the harness has no task shape for them.

**E10. Older open questions** (carried from earlier rounds, section 8): Sonnet-versus-Opus on abstention and
verification (a bounded null), the classify narrowing, the clean-run usage-window experiment, the user-level
`lean-worker.md` agent, external benchmark evidence.

## 4. Decisions waiting for the owner

1. **Release.** 3.5.3 (2026-11-10) is the last pushed release, installed on the owner's machine. A release is its own commit:
   bump `version` in `.claude-plugin/plugin.json` **and** `marketplace.json` together (`plugin.json` wins), move
   the CHANGELOG "Unreleased" entry under the new number, push, then on the owner's machine
   `claude plugin marketplace update agenting` and `claude plugin update agenting@agenting`, and
   `/reload-plugins` in each open session.
2. **Don't-guess `fast` is `sonnet/xhigh` (reverted 2026-10-10 by Rule B, kept 2026-10-11 by E1b's Rule B (i)).**
   Haiku `xhigh` is 13 times cheaper ($0.019 against $0.253 a run), was under the 1% line in both rounds (5 of 720 in E1,
   1 of 720 in E1b) and pooled is no worse than Sonnet (6 of 1,440 against 10). It failed only the "no more than
   Sonnet" comparison on E1b (1 against 0). The rule is mechanical and the owner may overrule it: a change of the
   `fast` cell in `skills/agenting/reference/modes.md` plus the sentences in `SKILL.md`, `README.md` and
   `CHANGELOG.md`, noted as an overrule of Rule B (i). Default: no change.
3. **Back up `evals/private/`** (about 18 MB, gitignored on purpose). Without it the scores stay valid but
   nothing can be re-graded or extended.
4. **Sonnet 5.5 cache-read price.** The plugin's tables say $0.20 per MTok; the pricing page on 2026-10-09
   says 0.05x input, $0.10. Verify on the page, then fix `scripts/measure-tokenomics.py` and
   `tests/test_tokenomics.py` (they cross-check each other, so change both).
5. **Section 5's bugs are all fixed (3.3.2).** What stays open by design is item 9 there.
6. **`lean-worker.md`** (user-level experimental agent from the launch-cost work): stay, move into the plugin,
   or go (section 8).
7. **Global `~/.claude/CLAUDE.md`** still says any model or effort switch rewrites the prompt cache; Claude
   Code's docs say an effort change no longer does on Opus 5.5, Sonnet 5.5, Fable 5.1 and Haiku 5.5 (not on
   Bedrock, Google Cloud, HIPAA, or with experimental betas off). That file is the owner's.

## 5. Bugs found while cataloguing (all eight fixed by 3.3.2; item 9 lists what stays open by design)

1. **Fixed 2026-10-13 (3.3.2):** `echo '[]' | python3 hooks/workflow-routing-guard.py` exited 1 with
   `AttributeError` (also `null`, `1`, and a `tool_input` that is not an object). Now silent, exit 0.
2. **Fixed 2026-10-13 (3.3.2):** the cache tripwire took a main-thread line with no `message.model`, or the
   harness's `<synthetic>` placeholder (written after a machine sleep or around compaction), for a tier: it
   announced "sonnet-5-5/xhigh -> <synthetic>/?" and a spurious switch back with a cost, and a `"None|..."`
   baseline nudged on every prompt. Such lines are skipped and such baselines reseeded. The pre-release review
   found the state file sat next to the script, in the versioned plugin cache, so each update started empty
   and re-announced old switches; it now lives in `~/.claude` (or `$AGENTING_STATE_DIR`), is written
   atomically, and a non-object file or a damaged baseline no longer silences the hook.
3. **Fixed 2026-10-13 (3.3.2), bounded:** `effort: lens.effort` passed on key presence even when the lens had
   none (the 2026-10-12 peer workaround was such a case), and the plan showed `?`. The guard now reads each item
   when the items are a `const` array literal the call iterates and nothing in the script can change them
   (rules in the guard's "per-item routing" comment and the README's Parsing paragraph): an item with no model
   or effort is named, and the plan shows the items' tiers. A looser first version denied eleven valid shapes
   the review ran in node (a chained `[...].map`, `??=` defaults, a reassigned or shadowed variable, a spread in
   the options, getters, holes, ...); the shipped check is structural and falls back to presence-only. Over the
   182 persisted real scripts it resolves 3 fan-outs and denies none; `model-alias-smoke` stays `?` because
   its item escapes into another object (`requested: c`). 3.3.3 closed one more false deny the review missed:
   a callback parameter that reaches the list or the item again (`(l, i, arr)`, pipeline's `(x, orig)`); a
   recognised loop now takes `(item)` or `(item, index)` only. The second round of fixes (the structural
   rewrite, the scanner fixes, the tripwire move) had mutation tests and the corpus diff but no independent
   re-review.
4. **Fixed 2026-10-13 (3.3.2):** `scripts/check-setup.py` printed `settings.json parses` as PASS for valid JSON
   that is not an object and then crashed on `settings.get`. Now a FAIL with a detail, and the run continues.
5. **Fixed 2026-10-10:** the guard denied a routed `agent()` call whose options held a nested object (a `schema:`),
   on one line or several, and counted `model`/`effort` keys inside a nested object as routing. A peer session
   reported it as "multi-line options"; the cause was `opts_span` taking the innermost last `{`. Now the last
   top-level object of the call, and only its own keys (`top_level_keys`); 11 tests, 11 scenarios. Quoted keys
   (`{'model': 'x'}`) count since 3.3.2, shorthand (`{model, effort}`) since 3.3.1.
6. **Fixed 2026-10-12:** a peer's fan-out spread per-lens routing into the options (`...lens.route`) and was
   denied as "no model, no effort" with no hint that the spread was the cause. The guard still cannot read a
   spread (source only), but the cause now names it and the denial gives the explicit-keys form; a literal
   `undefined`/`null` value no longer counts as routing; `{effort: 'low'}` reports `[no model]`. The pre-release
   review (a 10-agent workflow, 2026-10-12) added: shorthand keys count (`{model, effort}` was denied, and next
   to a spread the cause blamed the spread), each spread is named without a trailing comment and capped at 40
   characters. 14 tests, 11 new scenarios and 3 armed; 18 mutations each caught. Old and new guard agree on all
   178 Workflow scripts persisted on the owner's machine. The peer's workaround exposed item 3 for real.
7. **Fixed 2026-10-13 (3.3.2):** a template literal nested inside `${...}` with an apostrophe in its text hid
   every later `agent()` call (2 of 177 persisted real scripts, both routed). `scan_source` keeps a `${` stack
   and scans interpolation code as code (its delimiters become `(` and `)`), a quoted string ends at its line,
   and a script that mentions `agent` and cannot be read to the end is denied as UNREADABLE SCRIPT, naming the
   line. No persisted real script triggers it.
8. **Fixed 2026-10-13 (3.3.2):** regex literals were not stripped, so a quote in one hid later calls and a brace
   in one closed the options early. A `/` is a regex where JavaScript starts one (after punctuation, a keyword
   or an `if`/`while`/`for`/`with` header; not after a name, a number, `)`, `]` or a postfix `++`) and only if it
   closes on its line. The review also fixed CRLF line continuations, U+2028 ending a `//` comment, `agent?.(`,
   and the escape hatch counting inside a string.
9. **Open by design.** The scanner is a heuristic, not a JavaScript parser: a regex right after a `)` that does
   not close an `if`/`while`/`for`/`with` header, or after an object literal's `}`, can still be misread; a
   misread that closes later on the same line can hide that line's calls (one that never closes is denied).
   Per-item routing stays presence-only wherever the guard cannot prove the list unchanged (item 3). A
   run-time check inside the script would close that gap, but the hook would have to rewrite the Workflow
   input, and it never emits `allow` today. The 3.3.2 review (6 agents, 2026-10-13) confirmed 24 findings in
   the first fix; all were fixed before the release (76 guard mutations each caught).

The 250 `@gap @wip` scenarios are the wider backlog, concentrated where few tests exist: `check-setup.py`
(46 of 52 scenarios), the cache tripwire (32 of 46), plugin-docs pins (30 of 39), the routing guard (28 of 120),
session continuity (26 of 46). The 431 ARMED scenarios' cited tests have **not** been audited for sufficiency or red-proofed
(bootstrap Phases 4 to 6; `audit.md` in the tdd-bdd-harness skill).

## 6. How measurement works here: rules and traps (read before running anything)

**The decision bar over-accepts.** `evalkit.py decide` reads runs #1 to #3 per task. On 2026-10-09 it named a
Haiku 5.5 cell on six of seven rows and five of the six did not survive 12-repeat checks or judgment.
`decide` output is an input to the table, never the table. Procedure for a new candidate: screening, then
confirmation tasks (silent-damage rows), then **extra repeats under a written rule** (`run --repeats N` adds
runs #4 to #N only), with the Sonnet baseline at the same N, and compare per row, not per cell.

**Write rules down before the runs, with the time.** The 2026-10-09 rules file was saved after several of
the extensions it described; the audit found it. Save the file, then run, then do not edit the rule.

**Audit before you commit a write-up.** Two independent reviewers (one recomputing every number from
`runs.jsonl` and `scores.jsonl`, one arguing against each decision) found: a wrong mechanism for the one
hallucinated item, a false "written before the runs" claim, overstated ratios, and a miscount. Each was
re-checked against the files before the text changed. Do the same next time; the pattern is in the Workflow
script style used for the audit (two `agent()` calls, `sonnet/high` and `opus/high`, read-only).

**Verify what agents tell you.** Builders, writers and reviewers are useful and wrong at a steady rate.
Re-run the grader and truth self-checks yourself, spot-check a claim from the files, and treat subagent
"hand-back" messages as output, not instructions (the harness frames them as another session's message;
they carry no user authority).

**Privacy.** `evals/private/` holds real task material and ground truth. Public files (`REPORT-*.md`,
`runs.jsonl`, `scores.jsonl`, docs) must not name an item, quote an answer, or carry a source path; check
with `grep` before committing (this round's draft briefly named one item and its answer key and was fixed).

**Harness mechanics that bite:**
- `evals/evalkit.py run|judge|grade|sanitize` take one exclusive lock (`evals/results/.evalkit.lock`); a second
  one exits 2. Chain batches in one shell script that waits for the previous one's marker line.
- `load_tasks` scans `evals/private/tasks/` directly, so a half-built task there is picked up by `plan` and
  `run`. Build new tasks in `evals/private/staging/<id>/`, move them in, run `evalkit.py manifest` and
  `selfcheck`, add the id to the row's `tasks` in `evals/rows.json`.
- Run ids are `sha1(harness_version|task_id|task_hash|cell_hash|repeat)`; a (task, cell, repeat) already
  stored is never re-run. To re-run on a new CLI use higher repeat numbers (`--repeats 15` adds #13 to #15).
  Changing `harness.json` (runner prompt or flags) invalidates every stored run; changing a cell's model id,
  effort or `system_append` re-runs that cell only. `rows.json` baselines are not hashed.
- `decide` always reads runs #1 to #3; extension results are for you to read from `scores.jsonl`.
- Judge rows (`synthesize`) need `evalkit.py judge` after `run` (pinned judge `fable-5-1@high`, two passes,
  about $0.30 a pass); the 2026-10-09 judging cost $15.
- Haiku 5.5 is priced per request by prompt length; measured `cost_usd` already includes the tier.
- A same-length red-proof (`!=` to `==`) can leave a stale `.pyc` within the same second: delete the
  `__pycache__` next to the mutated file before re-running (it made a correct file look broken once).
- macOS has no `timeout`. `rtk` filters Bash output; `rtk proxy <cmd>` gives the raw output.
- Workflow subagents inherit session context and an `advisor` tool, so they are not test subjects for a
  capability measurement (use `claude -p --restricted`). They are fine for the effort probe, which reads a
  recorded field and not behaviour.

**A sleeping machine kills Workflows.** On 2026-10-10 a build workflow lost all four builders ("API Error: Your
computer went to sleep mid-response", one "Request timed out") after 5.4 hours of wall clock. The work they had
written stayed on disk. Recovery that worked: inventory each staging directory (what exists, the composition in
`truth.json`), then re-launch with a RESUME note per task ("inspect first, keep what is correct, re-run all
self-checks") and a fresh build only where nothing exists; independent reviewers then check everything regardless of
what the interrupted builder believed. Prevention: run `caffeinate -i -t <seconds>` as its own background
command (a `&` inside another background command ends with it) for the length of the run; it does not override a
closed lid. Tell builders to write files early and often.

**Keep the working directory at the repo root.** A `cd` into `evals/private/staging` in one command changed the
session's primary working directory, which moved the project instructions that load and made the Workflow tool
refuse a `scriptPath` ("must be a script path this tool returned, or a file you can already read"). Use absolute
paths or a subshell `( cd ... )`; if it happens, `cd` back to the repo root and pass the script inline.

**Pre-register by git commit, in this order:** rules file, then the analysis tool and its tests, then (after the
tasks are built and reviewed twice) the installation commit, then the runs. The commit times are the proof; the
2026-10-09 rules file was saved after some runs and the audit caught it. E1 followed the order and the report links
the three commits.

**Statistics.** Repeats on one task are correlated: what counts is the number of tasks. 36 of 36 bounds a
per-run failure below about 8% (rule of three); 0 of 408 bounds a per-item rate below about 0.7%. Neither is a
reliability claim at 95 to 99%. A cell chosen as the best of four efforts needs more than three runs.

**Decisions made after seeing data (documented so nobody tunes them silently):** the 25% materiality
threshold (`harness.json` `decision.min_saving_fraction`); scan reclassified from "noticed" to silent-damage;
the synthesis override (decide says Sonnet, the table says Opus); cleanup kept on Sonnet by a judgment
override; the classify rule written after nine-run data; dont-guess `balanced` held back after the audit.

## 7. Using the new tools

- **Spec harness loop** (for any behaviour change): find the covering scenario in `features/` (or add one as
  `@gap @wip`), write the red test, make it green, red-proof it, replace the tag with
  `# Backed by: tests/<file>.py::<test_fn>`, `python3 scripts/quality/build_coverage_matrix.py`, commit
  everything together. `scripts/quality/apply_backed_by.py <mappings.json>` applies a batch of mappings.
- **Effort probe:** section 2, step 3.
- **Cost meter:** `python3 scripts/measure-tokenomics.py` (overview) and `... anatomy` (launch cost); run
  `anatomy` by hand after a Claude Code update before trusting a new number (transcript field names are
  undocumented; advisor and thinking figures are floors).
- **Clean runs:** `python3 scripts/cleanrun.py plan / run / status` (its docstring holds the money rules).

## 8. Older open items (carried forward, condensed)

- **Sonnet versus Opus on abstention and verification** is a bounded null (0 of 102 against 0 of 102 bounds each
  rate below about 3% but detects a 3-point gap with about 8.5% power). A harder paired set (near-miss
  unanswerables, long and multi-document context, 100+ items per type, same items to both models, discordant
  pairs tested exactly) would tighten it; `quality` keeps Opus meanwhile. Research note:
  `evals/research/2026-10-06-sonnet-vs-opus-open-book.md`. E1 above is the natural place to include Opus.
- **Classify narrowing** (`medium`-`high` to `medium`) was never tested as a decision; label errors over 72 labels:
  `sonnet/medium` 4, `high` 4, `low` 1, `opus/low` 0. Two confirmation tasks with `sonnet/high` as baseline would
  settle it; the saving is small.
- **Launch cost (E1/E2 of the 3.2.0 round, `evals/research/2026-10-07-launch-cost.md`):** restricted-tools agents
  start about 63% cheaper per agent; clean `claude -p` runs were 63% cheaper per task on one pipeline (list
  price; the usage-window effect was not measured and the owner decides whether to measure it). The lean
  worker saved 19% on the full pipeline, below the 25% bar, so `agents/worker.md` is not shipped. Open: the
  user-level experimental agent `lean-worker.md` (decision 6). `scripts/cleanrun.py` carries the clean-run
  invariants (model that answered equals the routed id; unknown cost charged at the cap; one exclusive lock;
  process-group kill on timeout; fail-closed usage gate).
- **External evidence to watch:** grounded or open-book benchmarks for the 5.5 models (Vectara HHEM, FACTS
  Grounding, HalluHard, Artificial Analysis Omniscience at matched effort); any could change the abstention call.
- **Harness engineering debt:** `evalkit.py` is 1,566 lines (split into ids/index, grading, runner, judge,
  report and decide, CLI; the tests make it safe). The grader id does not cover `truth.json`, and for judge
  tasks not `grader.py` or the threshold (fixing it orphans stored judge scores, about $20 to re-judge; make it
  an opt-in `grader_id_version: 2`). Judge calibration ran only on `synthesize-01`; the two judge passes are one
  model's opinion. Score details still allow flat scalar keys that could reveal an item (a key allowlist is the
  fix). A process spawned after Ctrl-C's `kill_all` is not killed until its own timeout.
- **Haiku 5.5 retirement:** not before 2027-10-07. **Haiku 4.5:** active, not before 2026-10-15; nothing uses it.

## 9. Push plan (when the owner says push)

Nothing is unpushed after the push of 2026-11-16; section Q.4, point 1, says how that push was built. For the next push: group the unpushed commits into bites
(consecutive runs belonging to one piece of work, one commit each, members folded into numbered paragraphs,
never reordered), keep the version bump a separate commit after the bites, then
`CLAUDE_SKIP_SQUASH_GUARD=1 git push`. Before pushing, check the net diff for `evals/private`, absolute local
paths, per-item keys in `evals/results/scores.jsonl`, and private item names
(`git diff origin/main | grep -n -i "private/\|/Users/"`), and do the same for every outgoing commit, not only for
the net diff (section Q.6). The `Co-Authored-By` trailer names the model that
did the work.

## 10. Where everything is

| What | Where |
|---|---|
| Today's findings, tables, overrides, audit, effort follow-up | `evals/results/REPORT-2026-10-09.md` |
| Adopt rules and when each was written | `evals/results/PREREGISTERED-2026-10-09.md` |
| E1 (don't-guess fresh confirmation) | `evals/results/REPORT-2026-10-10-E1.md`, rules in `evals/results/PREREGISTERED-E1-2026-10-10.md`, tool `evals/probes/e1_analysis.py` |
| E1b (Opus, Sonnet, Haiku `xhigh` on fresh items) | `evals/results/REPORT-2026-10-11-E1b.md`, rules in `evals/results/PREREGISTERED-E1b-2026-10-10.md`, tool `evals/probes/e1b_analysis.py` (reuses `e1_analysis.py`) |
| Previous round | `evals/results/REPORT-2026-10-06.md` |
| Method, formats, decision bar, procedures | `evals/README.md` |
| Model facts, prices, effort, Claude Code mechanics | `evals/research/2026-10-05-models.md` (Haiku 5.5 facts are in the report) |
| Cells, grids, harness config | `evals/cells.json`, `evals/rows.json`, `evals/harness.json` |
| Every run and score (public, scalars only) | `evals/results/runs.jsonl`, `scores.jsonl` |
| Real task material, truth, graders, answers | `evals/private/` (gitignored; back it up) |
| Probe tools | `evals/probes/read_effort.py`, `evals/probes/effort_application.workflow.js` |
| Eval CLI | `python3 evals/evalkit.py --help` |
| Spec catalogue and matrix | `features/`, `Scenarios.md`, `docs/scenarios/coverage-matrix.md` |
| Test and behaviour rules | `CLAUDE.md`, `TDD.md`, `BDD.md` |
| Routing table and procedure | `skills/agenting/SKILL.md`, `skills/agenting/reference/modes.md`, `README.md` |
| Cost meter, clean runs, health check | `scripts/measure-tokenomics.py`, `scripts/cleanrun.py`, `scripts/check-setup.py` |
| Earlier design record (historical) | `AGENTING-PLAN-HANDOFF.md` |

## 11. A good first message for the next chat

> Read HANDOFF.md in the agenting repo, run the section 0 checks, tell me what you find, and then start
> experiment E2 (cleanup tasks, Haiku prompt variants): commit the rules first, then build the tasks in staging
> with two independent review rounds, install, and run. Keep the Mac awake (section 6).

(Swap E2 for whichever experiment in section 3 you want first, or for the item-type study named in the E1b report. If the Claude Code version has changed since
2026-10-09, do section 2 first.)
