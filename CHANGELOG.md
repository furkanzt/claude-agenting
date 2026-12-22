# Changelog

## 3.14.1 — 2026-12-22 (critical synthesis on Sonnet `xhigh`)

### Changed
- **A synthesis job called "critical": Opus `xhigh` → Sonnet `xhigh`,** the owner's choice. On the screening task Sonnet `xhigh` passed 3 of 3
  runs at $0.84 and 267 seconds, Opus `xhigh` 1 of 3 at $1.26 and 154 seconds; over all three tasks Sonnet `xhigh` passed 9 of 9
  ([report](evals/results/REPORT-2026-12-22-claude-5-6.md)). Every other "critical" cell is unchanged.

## 3.14.0 — 2026-12-22 (bulk coding on Sonnet `low` in `balanced` and `fast`)

### Changed
- **Bulk coding against tests that exist: Haiku `medium` → Sonnet `low`** in `balanced` and `fast`, the owner's choice of time over cost.
  Over eight tasks Sonnet 5.6 `low` was correct in 29 of 30 runs in 51 seconds each, Haiku 5.5 `medium` in 28 of 30 in 133
  seconds; a task costs $0.46 against $0.13 ([report](evals/results/REPORT-2026-12-22-claude-5-6.md)). `cheapest` keeps Haiku.
- **`agenting:bulk-coder`** pins `sonnet`/`low` (was `haiku`/`medium`). A `cheapest` chat writes `model: 'haiku', effort: 'medium'` on its call and
  starts it without a `name`.

### Fixed
- The skill quoted the architecture row's counts from before its last runs; it now says 8 of 14 for `xhigh` and 7 of 14 for `high`.

## 3.13.0 — 2026-12-22 (Opus 5.6 and Sonnet 5.6, the round finished: a second don't-guess row)

### Changed
- **Routing table.** The round with both 5.6 models at every effort level is finished
  ([report](evals/results/REPORT-2026-12-22-claude-5-6.md)):
  - **Don't-guess work splits in two.** When most answers follow only from combining three or more statements, or from ruling out
    every other possibility, the cell is Opus `medium` in every disposition: 14 of 15 runs passed on two hard tasks, Haiku
    `xhigh` none of 15. Answers that can be looked up stay on Haiku `xhigh`. In doubt, the Opus row.
  - **Classify names Sonnet `medium` alone;** the "to `high`" is gone, because `high` gained nothing on five harder tasks.
  - Architecture (Sonnet `xhigh`), plan and tests (Opus `low`), bulk coding (Haiku `medium`) and cleanup keep their cells after more
    runs. "critical" is unchanged.
- **Corrections to 3.12.0.** Verify at `medium` is 13% cheaper and 31% faster than at `high` over all three tasks (19% and 28% were one
  task's). On large reviews Sonnet `high` is 38% cheaper than Opus `medium` but takes 37 seconds against 24.

### Added
- **Choosing test** (`evals/results/choosing-test-2026-12-22.json`): four choosers read the table and picked the intended cell in 636
  of 636 picks over 53 job descriptions, 96 of them on jobs in doubt.
- **The harder ladder** in `evals/README.md`: `hard-` rows, and when a row may name a second level.

## 3.12.0 — 2026-12-22 (Opus 5.6 and Sonnet 5.6: verify, synthesize and review move to cheaper Sonnet cells)

### Changed
- **Routing table, `balanced` and `fast`.** The `opus` and `sonnet` aliases now run Opus 5.6 and Sonnet 5.6. A round with both
  models at every effort level is still running; these rows are settled
  ([interim report](evals/results/REPORT-2026-12-22-claude-5-6.md)):
  - **Adversarial verify: Sonnet `high` → Sonnet `medium`.** 45 of 45 runs passed, 19% cheaper and 28% faster.
  - **Synthesize: Opus `medium` → Sonnet `medium`** (`cheapest` too). 8 of 9 runs passed against 7 of 9, at about half the cost.
  - **Review a build: Opus `medium` → Sonnet, `low` for a small change (up to about 10 files to read), `high` for a larger
    one.** `low` passed 75 of 75 small reviews but 8 of 20 large ones; `high` passed 18 of 20 of those, Opus `medium` 8 of 10.
  - Cleanup, classify and architecture keep their cells. "critical" is unchanged.
- **Agent guard:** the built-in web reader (`web-fetch`) starts without a model, an effort or the work-alone sentence. It runs on
  Haiku 5.5 at `medium` by itself, and the guard had refused 23 of its starts in 30 days.
- **Cost meter:** `measure-tokenomics.py` prices Opus 5.6 and Sonnet 5.6.

## 3.11.0 — 2026-12-18 (routing table re-check: cheaper and faster Opus cells on four rows)

### Changed
- **Routing table, `balanced`.** A re-check on 2026-12-16 and 2026-12-17 ran eight rows' cells beside Opus `low`
  and `medium`, counting time as well as cost (rule written before the runs; spend $151 of a $250 cap). Four rows
  moved ([report](evals/results/REPORT-2026-12-16-balanced-recheck.md)):
  - **Plan a build and write its tests: Opus `high` → Opus `low`.** As many usable suites (10 of 12 each) at 43% of
    the cost and a third of the time; its tests caught 99.7% of 117 planted bugs against 99.3%, and Haiku coded
    correctly against them in 20 of 20 runs.
  - **Synthesize: Opus `xhigh` → Opus `medium`.** 9 of 9 runs passed; 43% cheaper and 77% faster on the one task
    where both ran.
  - **UI/UX design: Opus `xhigh` → Opus `medium`.** The owner, blind, preferred its page in 13 of 24 pairs, at 31%
    less cost and 40% less time.
  - **Review a build: Sonnet `high` → Opus `medium`** (the owner's exception): 15 of 15 runs passed, about 3 cents
    more a review; Sonnet `high` failed 1 of 9.
  - Cleanup, classify, verify and architecture keep their Sonnet cells (Opus cost 61% to 139% more on the first
    three, and Opus `medium` failed 2 of 6 architecture confirmation runs).
- **`cheapest` and `fast`:** synthesize and UI/UX design also move to Opus `medium` (the owner's choice); every
  other cell there is unchanged. A job called "critical" keeps its careful cells everywhere.
- **`agenting:ux-designer`** pins `opus`/`medium` (was `xhigh`). For a critical UI/UX design, write
  `effort: 'xhigh'` on the call and start it without a `name`: a teammate ignores the effort on its call.
- **`agenting:reviewer`** still pins `opus`/`xhigh`, which was not measured on the review row: the skill says to
  write the row's model and effort on a build review's call.

### Notes
- **Split test writing was measured and dropped (2026-12-15):** Opus scenarios and acceptance tests plus Sonnet
  unit tests cost 2.5 times the one-writer path for the same correctness; the skill says to keep one writer.
- The eval harness gained the round runner with the time-aware rule, a planted-bug check of test suites
  (`evals/probes/suite_mutants.py`) and coding against a round's suites (`code_bench.py code --round`). The
  Antigravity measurement (parts C to S) is recorded and parked.
- A running chat picks up the new table only after `/reload-plugins` or a restart.

## 3.10.0 — 2026-11-20 (relay repair: Workflow agents keep the turn's request when a side message was typed mid-turn)

### Added
- **`hooks/workflow-relay-repair.py` (`SubagentStart`).** Claude Code relays to every Workflow agent only the newest
  human message of the chat, as "[Workflow harness — user request]", and tells the agent it wins over the task. A side
  message typed while a turn runs therefore replaces the turn's request, and agents refuse work that serves it. In
  exactly that case the hook adds the messages the user typed in the turn, oldest first: only records with origin
  human, every continuation line indented, each cut at 4000 characters, at most the ten newest mid-turn messages. It
  is silent in every other case and on any error. Live test on 2026-11-20 (scripted interactive sessions, a real
  mid-turn message): without it 9 of 12 agents refused, with it 0 of 6.
- **The finish check reports the relay case.** After a run whose agents were relayed a mid-turn message, one line
  (also shown to the user) says how many agents carried the repair and how many results read as refusals. "Added to
  0 of N" means the hook did not load in that chat: run `/reload-plugins`. Refusals are split by whether those
  agents carried the repair. The relay part reads files with a bound and a 2 s budget, so the missing-agents
  warning is never lost to the hook's timeout. Checked on real runs: the hook's rule agrees with the dropped-request
  verdict on all 261 past launches of one Mac, and in a scripted session using only the shipped hooks 6 of 6 Opus
  agents did the task and the line appeared on screen.
- **check-setup** probes the relay repair: registered on `SubagentStart`, adds the messages in the mid-turn case,
  silent otherwise.

### Notes
- A running chat picks up a plugin update only after `/reload-plugins` or a restart.
- The hook reads the chat transcript, an ordinary file: a process that can write it could plant a fake line.

## 3.9.1 — 2026-11-19 (the advisor denial says routing passed and what text counts)

### Fixed
- **A Workflow written from the skill no longer fails its first launch on the advisor rule.** The skill's
  "Procedure: before calling Workflow" said a draft is done when every call has a model and an effort, and
  "What the guard denies" described Stage 1 as routing only, so a session with an advisor met the work-alone
  rule only at launch. The Draft step now asks for `const ALONE` while the `[agenting]` line shows
  `advisor=<model>`, and the guard paragraph names Stage 1's second check.
- **The advisor denial says what counts and that routing passed.** Its part is headed `STAGE 1/2 — ADVISOR`; it
  says the guard wants one line with "Work alone." and, within 40 characters after it, the word "advisor",
  anywhere in the script, and that wording which never names the advisor ("work alone, do not start other
  agents") does not count. When the advisor rule is the only problem, the denial and its systemMessage say the
  routing check passed. The check itself is unchanged and stays strict.

## 3.9.0 — 2026-11-18 (cleanrun wait: a chat's turn stays alive while a backgrounded clean run goes on)

### Added
- **`cleanrun.py wait --out-dir DIR [--max-s N]`.** A clean run that outlasts Bash's timeout is moved to the
  background by Claude Code, and the chat's turn could end while it goes on. Claude Code then reports the turn
  to Stop hooks as finished and lists the run only as a `shell` background task (the type a dev server has), so
  status tools show the chat done while its fan-out still runs, and the chat cannot act on the result. `wait`
  returns as soon as the run writing to DIR ends (it checks about twice a second, so a run that needs two more
  minutes costs two minutes), then prints what `status` prints and exits with its code; still running at N
  (default 100 s) it exits 4 and the chat calls it again. It never takes the run's lock, and it does not mistake
  a run just started into a reused DIR for the previous run's finished summary.

### Changed
- **The clean-run steps start `run` in the foreground** with a 600000 ms Bash timeout, and call `wait`
  (`--max-s 540`, same timeout) until it exits other than 4 when Claude Code moves the run to the background
  (`SKILL.md` step 2, `reference/fan-outs.md`). The "one long command, run it in the background" line now
  points at this exception.

## 3.8.0 — 2026-11-17 (fan-out view: the pane shows running runs only; clean fan-out spend for the status line)

### Changed
- **The `/fanouts` pane lists running runs only.** It kept every run the view had seen in the last two
  hours, so while other clean fan-outs ran, finished ones stayed among them as tabs. A run now leaves the
  pane on the first scan that reports it ended, and with nothing running the pane says "No clean fan-outs
  running". The row above the prompt still keeps an ended run five minutes, and pressing it (or typing its
  digit) opens the pane on that run, which stays beside the running tabs until another tab is picked or
  `/fanouts` opens the pane. The stored selection gains `pinned` (shape `selection-3`).

### Added
- **This chat's clean fan-out spend, for the status line.** Claude Code's own session cost
  (`cost.total_cost_usd`) counts Workflow agents but never a clean run, whose `claude -p` processes it does
  not see. The view keeps this chat's total for them (a re-run in the same folder adds to the run before
  it; the total never goes down) and writes it to `<AGENTING_STATE_DIR or ~/.claude>/.agenting-fanout-cost/<session id>.json`
  when it changes. A status line command can add it to the cost figure; the README shows how. One small
  file per chat that ran a clean fan-out stays in that folder.

## 3.7.0 — 2026-11-15 (three modes: cheapest, fast, balanced; the plan sets where a chat starts; rows for building software; architecture on Sonnet xhigh)

The owner fixed the scope in an interview on 2026-11-14 and decided the cells on 2026-11-15, on the reports of
that day. Every figure is list price: how a plan counts each model against its limit is not published, and
nothing here was checked on a real Pro account.

### Changed
- **`quality` is gone; the modes are `cheapest`, `fast` and `balanced`.** A chat recorded with `quality` reads as
  `balanced`, and its `[agenting]` line says what to say instead. The careful cells stay reachable for one job at
  a time through the word "critical": the last column of the table in `reference/modes.md`, routed for that job
  only, nothing recorded. `/agenting-mode` and the recorder take `cheapest`, `fast` or `balanced`; the old word
  `quality` is recorded as `balanced`, with a note; any other word is refused.
- **The plan sets where a new chat starts, and says so.** When the SessionStart hook can read the account's
  plan, a chat seen for the first time starts in `fast` on Pro and in `balanced` on Max, and Claude Code shows
  the user one line. On Pro: `[agenting] plan=Pro · mode=fast (set for your plan: cheaper models, fewer agents).
  Tip: run this chat on Sonnet at high effort (/model sonnet, then /effort high). For an architecture decision (a
  choice later work is built on) raise the effort (/effort xhigh) and stay on Sonnet, then go back to high: an
  effort change keeps the chat's cache, a model switch throws it away, so do not switch back and forth between
  Sonnet and Opus. Change mode: /agenting-mode [cheapest|fast|balanced]`. On Max: `[agenting] plan=Max · mode=balanced (set for your plan). To save usage,
  change mode: /agenting-mode [cheapest|fast|balanced]`. A change of plan between chats gets a line of its own. The user's recorded choice wins, then a project's
  `auto-disposition-default`; a plan that cannot be read changes nothing. The plan is read from undocumented
  fields of `~/.claude.json`, narrowly: the word "max" or "pro" decides, anything else is no plan. Neither
  plan starts a chat in `cheapest`.
- **`fast` and `cheapest` run fewer agents.** The bar for leaving the main chat is twice as high, and reading
  and exploring run as a Workflow or as teammates only when the user asks. An advisor in such a chat earns one
  line on what each call costs. Bulk coding is kept: once the plan and the tests exist, the typing goes to cheap
  workers through the smallest vehicle that fits.
- **Don't-guess is `haiku`/`xhigh` in every mode** (it was `sonnet`/`xhigh`); "critical" stays `opus`/`xhigh`.
  Pooled over 84 stored runs, Haiku `xhigh` invented 6 answers in 1,848 against Sonnet `xhigh`'s 10, at a tenth
  of the cost, and missed or got wrong 2 of 1,056 answerable items against 0. This is the owner's overrule of
  the rule written on 2026-10-11, which asked Haiku to be no worse than Sonnet in one fresh round.
- **A prototype is built as a throwaway or on the keep path.** A throwaway uses the `cheapest` cells in any mode
  and skips tests and review. The user's word decides; without one, manual mode asks once and auto mode decides
  and says which path it took. Unclear means keep.
- **The architecture decision is `sonnet`/`xhigh` in `cheapest`, `fast` and `balanced`** (it was `opus`/`xhigh`);
  "critical" keeps `opus`/`xhigh`. This follows the rules of the architecture round (Measured, below), which rest
  on one hard task. `agenting:system-architect` keeps its pin, `opus`/`xhigh`, which is now the "critical" cell:
  the think-first step says to write `model: 'sonnet'` on the call for any other job. A main chat that already
  runs on Opus still takes the decision itself. The UI/UX design row stays `opus`/`xhigh`.
- **The cache tripwire's docs** no longer say that an effort change always costs the cache: Claude Code's docs
  say it keeps the cache on the current models with a subscription or an API key. The hook is unchanged; it
  prints the tokens that were re-written.

### Added
- **`cheapest`, a third mode below `fast`.** It takes the cheapest cell that passes the owner's bar on every row
  and keeps `fast`'s agent rules. Today it differs from `fast` on classify, verify and review (Haiku `xhigh`). `reference/modes.md` lists what each of those gives up.
  It is recorded only on the user's word; a project may name it as its default.
- **The owner's bar for a cheaper cell** (`reference/modes.md`), read from the measured cost per finished task
  and never from the price list. Checked work (a test or a validator catches a wrong result): the cheapest cell
  per finished task, every retry counted, at most three tries. Unchecked work: at most about 1 failed run in 10,
  with what goes wrong written down. Don't-guess and verify: at most about 1 wrong answer in 100.
- **Three rows for building software,** from the coding experiment. *Plan a build and write its tests:*
  `opus`/`high` in `balanced` (the pre-registered rule), `sonnet`/`high` in `fast` and `cheapest` (the owner's
  overrule for those two; the report says why the data cannot rank the two writers). *Bulk coding against tests
  that exist:* `haiku`/`medium` in every mode. *Review a build before it is called done:* the verify row's cell.
  "critical" picks `opus`/`high`, `sonnet`/`low` and `opus`/`high`.
- **`agenting:bulk-coder`** (`haiku`/`medium`), the worker of the bulk-coding row. It reads the tests first,
  changes source only, never changes, deletes, skips or weakens a given test, checks only with the command it was
  given and stops after three failed checks. The roster has 22 agents.
- **The setup check has 55 checks** (53 in 3.6.0): the plan's starting mode, the removed `quality`, and that
  `cheapest` is recorded and replaces the plan's start.

### Measured
- **Who writes the tests and who writes the code (2026-11-14 and 15, 228 runs, $80.00, rules committed first;
  [`evals/results/REPORT-2026-11-15-coding.md`](evals/results/REPORT-2026-11-15-coding.md), audited by four
  reviewers).** Six real past changes from the owner's projects, each judged by the hidden tests it shipped with.
  178 of 180 coding runs ended correct. With locked tests in place every coder cell was correct in every run, and
  Haiku 5.5 `medium` was the cheapest at $0.03 a correct task (Sonnet 5.5 `low` $0.16, the Opus 5.5 `high`
  reference $0.71). Tests first showed no effect, because almost nothing was left to fix: without any tests Haiku
  was correct in 23 of 24 runs. As test writer, Sonnet `high` wrote 12 fit suites of 12 at $0.48 a suite and Opus
  `high` 11 of 12 at $1.21; Sonnet's suites rejected 14% of correct solutions and Opus's 7%, nearly all of it on
  one task, and on another task it went the other way. Four suites a model and task cannot tell a habit from
  chance.
- **The cheaper columns from stored runs
  ([`evals/results/REPORT-2026-11-15-fast-column.md`](evals/results/REPORT-2026-11-15-fast-column.md)).** No new
  run. For each row it lists every cell that was measured, the owner's bar, and what the cheaper cell gets wrong;
  section 5 holds the owner's decisions.
- **Which vehicle carries bulk coding (2026-11-15, one live session, eight workers).** No difference in a
  worker's cost between four single agents ($0.029 a piece), one Workflow of four ($0.027) and clean runs
  ($0.023); all were correct. The single agents put 21,899 characters back into the main chat, the Workflow
  7,141. A typed `Agent` call took the model and effort named on the call in 5 of 5 starts.
- **Opus `xhigh` against Sonnet `xhigh` on the architecture row (2026-11-15, 42 new runs and 18 kept, $112.49,
  rules committed first; [`evals/results/REPORT-2026-11-15-architecture.md`](evals/results/REPORT-2026-11-15-architecture.md),
  audited).** Three real decisions, 30 runs a model, four judge passes a run by two judge models. Sonnet `xhigh`
  failed 7 runs and Opus `xhigh` 10, counted the same by both judges, at $1.11 a run against $2.32. All 17 fails
  are on one task (7 and 10 of 12 runs); every run of both passed the other two, the new third task included. So
  the round shows that the cheaper model was not worse, not that it is better (p = 0.37), and neither is reliable
  alone on the hard task (Opus passed 2 runs of 12, Sonnet 5). By the rules Sonnet takes the row in `fast` and
  `balanced`; with one hard task those rules would also have accepted a Sonnet that is somewhat worse about one
  time in four (`balanced`) and two times in three (`fast`).
- **Two advisor pairs against Opus alone (2026-11-14, 33 runs, rules committed first;
  `evals/results/REPORT-2026-11-14-advisor-pairs.md`).** Opus 5.5 `xhigh` with a Fable 5.2 advisor did not judge
  better than Opus alone on the harder decision task: 4.08 of 6 pitfalls handled against 4.04, no passing run
  against 2 of 6, $3.13 a run against $2.13. Sonnet 5.5 with an Opus 5.5 advisor did not replace Opus on
  synthesis (`xhigh`: $2.59 against $2.38, slower, the same 3 of 69 items missed as Sonnet alone; `high`: 2 of 9
  runs did not pass). On the decision task both Sonnet pairs were cheaper, faster and near Opus alone in
  quality, and so was Sonnet `xhigh` with no advisor. No routing cell changes by the rules.

### Fixed
- **The record of the first pairing test.** The 3.6.0 notes and the report of 2026-11-13 said the Fable advisor
  "was called in 4 of 8 runs". The stored answers show it answered in 4, and that in 3 of the others Sonnet did
  call it and the call timed out. The verdict is unchanged.

### Added (eval harness)
- Four advisor cells (`opus-5-5@xhigh+fable-advisor`, `opus-5-5@high+fable-advisor`,
  `sonnet-5-5@xhigh+opus-advisor`, `sonnet-5-5@high+opus-advisor`). Each asks the model for one status line
  before its answer (`ADVISOR: answered`, `failed` or `not called`), because a run line can only show an advisor
  that answered.
- `evals/probes/advisor_pairs_analysis.py`, the rule checker of that test.
- **The tool of the coding experiment** (rules: `evals/results/PREREGISTERED-2026-11-14-coding.md`).
  `evals/probes/code_bench.py` gives a model file tools (read, search, write, edit; it can run nothing) in a
  throwaway copy of a project and runs the tests itself in a macOS sandbox: no network, no write outside the
  copy, no reading of file contents under the home folder, no signal to an outside process, a time limit and an
  output limit. A self-test with canary tests runs before every command, and the command refuses to go on when
  a canary gets through. Commands: `selftest`, `install` (builds a task's start and reference state from two
  commits and checks that its hidden tests fail before the change and pass after it), `write-tests`,
  `fix-suites`, `code`, `cross`, `plan`, `status`. The public record, `evals/results/code-runs.jsonl`, holds one
  line per model process and per test run: task code, cell, arm, run, try, fixed words and numbers only.
  `evals/probes/code_bench_analysis.py` applies the four pre-registered questions to that file alone.
- `evals/results/vehicle-runs.jsonl`, the vehicle test's record (11 lines of numbers).
- **A third design-decision task, `design-03`,** and `evals/probes/architecture_analysis.py`, the rule checker of
  the architecture round. The task is a real decision from a third repository; a Fable 5.2 agent wrote its
  checklist, so neither model under test did, and the owner checked it before any model saw it. It must not be
  used to compare a Fable cell.
- The suite has 1,324 tests and takes about 6 minutes.

## 3.6.0 — 2026-11-14 (agent guard, where the work runs, workers work alone; Fable 5.2 measured, not adopted)

### Added
- **Workers work alone: the advisor is for the decider.** Claude Code's advisor is a server-side tool, and
  subagents inherit it. Measured on 2026-11-13: in one 11-agent Workflow the advisor (Fable 5.2) was called 19
  times, all by the 8 Opus agents, and was $23.94 of $58.01 at list price. In a test under a session whose
  advisor was Fable 5.2 (one read-only review task, each agent started once), 8 of 8 Opus `high` reviewers
  called it once each; with one sentence ("Work alone. The `advisor` tool belongs to the lead that started
  you...") 0 of 8 did; 0 of 3 Sonnet `medium` reviewers did without it. A call cost $0.60 on average, an Opus
  agent's own work $0.33. One task and at most 5 agents per arm; the sentence was not tested on teammates, Explore
  or Plan. The owner's rule: workers work alone, the advisor is for the decider (the main chat, and the design
  agent), so the routing table holds with or without an advisor. What each part does: every `agenting:` agent
  except `system-architect` carries the sentence; the `[agenting]` line shows `advisor=off` or
  `advisor=<model>` with a reminder; while the session has an advisor, the Workflow guard denies a script with an
  `agent()` call that is neither typed `agenting:` nor marked `// advisor: allowed` and no sentence anywhere,
  and prints a `const ALONE = "..."` line to paste; the Agent guard denies a start that is not a fork and not an
  `agenting:` agent unless the prompt carries the sentence or a line `advisor: allowed`; clean runs start every
  process with `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`. The advisor state is read from that variable, then
  `advisorModel` in the project's local settings, its settings, then `~/.claude/settings.json`; a session
  started with `--advisor` is not seen by the hooks. SKILL.md gains a short section; `reference/delegation.md`
  holds the evidence and the switches (a deny rule and `--disallowedTools` did not stop the call); the README's
  recommended settings give two setups. Doc tests pin the sentence and the names.
- **An agent guard for single `Agent` starts** (`hooks/agent-routing-guard.py`, `PreToolUse` on `Agent`). Until now
  only Workflow `agent()` calls were checked. In the owner's last 21 days, 87 of 165 `Agent` starts carried no
  model, no effort or neither, and ran on whatever the chat was on. The guard denies such a start with a reason
  the model can act on, so it retries routed and the user is never asked; it emits deny or nothing, never allow.
  A one-off agent needs a model and an effort, on the call or pinned by its agent file. A teammate (a name, with
  agent teams on) takes its model from the call but ignores an effort written on the call (measured on Claude
  Code 2.1.323: asked `xhigh` and `low`, both ran at the settings default; started from an agent file it ran at
  the file's effort even with another effort on the call), so it needs an agent file that sets its effort. A fork
  passes, and so does a prompt line `routing: inherit`; the denial offers that mark only when the user asked
  for the agent to run on the chat's own tier, after a real session took it as a way round the denial. Two
  built-in types bring their own model (`claude-code-guide` on Haiku, `statusline-setup` on Sonnet) and are asked
  for an effort only. Replayed against the 165 real starts: 78 pass, 87 denied (43 named teammates with no agent
  file, 21 with a model but no effort, 23 with no model). 34 tests, each red-proofed.
- **"Where the work runs" opens the skill.** The skill said how to route an agent but not when work should leave
  the main chat. Work stays for a quick fix, rapid prototyping, a dependent chain, a debugging session or one
  long command; it leaves only when it can be briefed in one message, only the result is needed, and it is big
  (about 5 similar items, about 10 files or 20k tokens of reading, or 2 independent parts). Time alone never
  decides. Four vehicles, cheapest first: one agent, a clean run, a Workflow, teammates. In auto mode the model
  starts off-chat work without asking; in manual mode it proposes and waits. These are the owner's judgment
  rules of 2026-11-13, not measurements. New `skills/agenting/reference/delegation.md` holds the examples, what
  each vehicle costs, the six teammate probes and what was not measured; `reference/modes.md` gains the off-chat
  column. Seven doc tests tie the text to the hooks that enforce it.
- **The session line reports teammates and a standing Workflows default.** The `[agenting]` line ends its
  settings with `teammates=on` or `teammates=off` (from `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` in the hook's
  environment, then the `env` of the user, project and local settings). When off, it tells the model to mention
  once how to turn teammates on when a job fits them. `--record-default --workflows on|off|unset` keeps a
  standing opt-in under a reserved `_defaults` key (never pruned, never counted as a session); a chat seen for the
  first time is seeded from it and shows `workflows=on (standing: ...)`, a chat with a record is left alone, and
  a per-chat `--record` wins. `/agenting-mode` gains `workflows always` and `workflows never-default`. The
  closing pointer, which covered Workflows only, now also names moving bulk work off the chat and starting an
  agent, a teammate or a Workflow. The line's fixed-text ceiling moves from 300 to 450 characters. 18 tests.
- **The health check proves the agent guard.** `scripts/check-setup.py` pipes real `Agent` payloads into the guard:
  an unrouted start is denied, a routed one and an `agenting:` agent pass silently, a named teammate with no agent
  file is denied with the "only from an agent file" reason, nothing contains "allow", garbage input exits 0. It
  checks the `Agent` wiring, and reports teammates (`ON` passes; `OFF` is a warning that never changes the exit
  code). `/agenting-check` relays that warning once. With the advisor checks added later in this release the script reports 53 checks.
- **Eval harness: Fable 5.2 and the think-first rows.** `cells.json` gains `fable-5-2@low`, `@medium` and `@high`
  ($8 / $40 per MTok). `judge --judge-cell <cell>` uses another judge for one invocation, so a second judge's
  scores sit beside the pinned judge's without orphaning the 120 stored ones. `rows.json` gains the
  design-decision row and `tasks.json` its two tasks. Every run line now records `stop_reason` and
  `safety_stops` (a safety refusal looks like a rate limit otherwise) and `api_error_status`.
- **Two probes for the think-first rows.** `evals/probes/think_first_analysis.py` applies the pre-registered rules
  (`evals/results/PREREGISTERED-2026-11-13-think-first.md` and its three addenda) to the stored runs and scores,
  per judge model, requiring both to agree; 48 tests. `evals/probes/ux_blind.py` runs the blind UI/UX comparison:
  sanitised pages with random ids, 24 pairs, a self-contained answer file, rules UQ, UB and UD with exact
  fractions; 139 tests. The first version of each was committed before any task was installed and before any
  model was run for these rows. Two later changes (API errors do not use up a slot; stricter builder rules and the
  render check) were committed while the designer runs were in progress, before any page was built, before any
  checklist call and before any design-decision run; the pre-registration's addenda 3 and 4 record them.
- **A render check before the owner sees a page.** `scripts/quality/check_ux_pages.py` loads every built page in
  headless Chromium inside the same sandboxed frame and fails a page that throws on load or on a first click, or
  renders nothing. `ux_blind.py reject --page <id>` removes a page so it is built again, and `page` refuses to
  assemble the owner's file without a render check newer than every page that passes all of them.

### Changed
- **Single `Agent` calls are no longer "deliberately not gated".** See the agent guard above; the README says so.
- **The skill's measurement record moved to `skills/agenting/reference/evidence.md`.** About 70 lines on how each
  routing-table cell was measured sat between the table and the procedure, so every load read them. They moved
  unchanged; `SKILL.md` keeps one paragraph and a pointer (read it before changing a cell or citing a number).
  `SKILL.md` goes from 352 to 289 lines; no rule changes.
- **Two eval baselines match the routing table.** `rows.json` still named `haiku-4-5` as the scan baseline and
  `sonnet-5-5@medium` as the read-report baseline; the table has used `haiku-5-5@medium` for both since 2026-10-09.
  `decide` now prints KEEP for both (it printed NEEDS_CONFIRMATION and MOVE_TO against the old ones). Baselines
  are not part of a run id, so no stored run is invalidated.
- **An API or infrastructure error no longer uses up a run's retries.** Three rate-limit errors in a row used to
  exhaust a slot for good. Such attempts (an API error status, a failed spawn, or a failed call with no model
  output that is not a refusal) are logged in a counter of their own, `plan` re-issues the slot, and `run` stops
  launching at the first one and exits 3, so an outage cannot burn a batch. The rule checker counts a slot lost
  only to such errors as "lost": neither failed nor decided, it keeps its cell PENDING, and the report prints the
  command that runs it again. A timeout, a wrong model, an unparseable reply and a refusal count as before.
- **The agent guard's denial text** offers `routing: inherit` only for an explicit wish of the user (see above).

### Fixed
- **Prices.** Checked on Anthropic's pricing page on 2026-11-13: (1) the cache tripwire priced every id containing
  "fable" at $10 per MTok; Fable 5.2 is $8, so a switch to or from it was overstated by a quarter, and
  `fable-5-2` now sits ahead of `fable`; (2) the meter had no row for `claude-fable-5-2`, so a chat on it was not
  priced; added at $8 / $40 with $0.20 cache reads; (3) the meter priced Sonnet 5.5 cache reads at $0.20 where
  the page says $0.10, so every Sonnet session's cache-read cost was doubled.
- **A harness run can no longer call the advisor unless its cell names one.** `evals/evalkit.py` starts every
  model run and judge call (and so every designer, builder and checklist call of `ux_blind.py`) with
  `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`. A cell in `cells.json` may name an advisor (`"advisor": {"setting",
  "model_id"}`): its runs get that advisor through `--settings`, are valid with the cell's model alone or with the
  advisor's as well, and record `advisor_called` and `advisor_cost_usd`. The advisor is part of a cell's identity
  only when the cell has one, so every stored run id is unchanged (three hashes are pinned in a test). The first
  such cell, `sonnet-5-5@xhigh+fable-advisor`, sits in the synthesis row for the test pre-registered in
  `evals/results/PREREGISTERED-2026-11-13-advisor-pairing.md`.
- **A clean run can no longer call the advisor.** A `claude -p` process can call a server-side advisor when the
  user's settings name one; it is not in the process's tool list, so `--tools Read` did not prevent it (probed on
  2026-11-13, Claude Code 2.1.323). The call is billed at the advisor model's rate, and it puts a second model
  into the run's model usage, which the model check rejects: a task paid for and thrown away. `cleanrun.py` now
  starts every process with `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`, whatever its own environment says. The same
  probe is why the eval harness's runs were checked: none of the stored runs had called it.
- **`evalkit.py selfcheck` reports bytecode caches in a task's material.** On 2026-11-10 a test runner walked the
  gitignored `evals/private` and left 34 `.pyc` files in one task's material; the hash covers every material
  file, so that task's stored runs silently stopped counting. Nothing reported it. `selfcheck` now names such a
  task with the count and exits non-zero, and `pytest.ini` keeps a bare `pytest` to `tests/`. The scan-03 task's
  original fingerprint is restored (the caches removed), so its stored runs count again.
- **The rename-integrity checks no longer fail on a clean tree** because the agent guard's file name contains the
  old plugin id "agent-routing" and it reads `~/.claude/agents` on purpose; both checks exempt that one name, and
  a test pins the exemption.

### Measured (2026-11-13, [`evals/results/REPORT-2026-11-13.md`](evals/results/REPORT-2026-11-13.md))
- **Fable 5.2 takes no row of the routing table.** It was tested where a model decides or designs first and
  cheaper models build, by rules committed before any task existed. Architecture or approach decision: every
  cell passed the easier of two tasks in every run; on the harder one Fable 5.2 passed 0 of 9 runs (three
  efforts), Opus 5.5 `xhigh` 2 of 6, Sonnet 5.5 `xhigh` 1 of 3 and Opus 5.5 `high` 0 of 3, with two judge models
  agreeing on every count. UI/UX design: in 12 blind pairs the owner preferred the page built from Opus's design
  to the page from Fable's 8 times. As a worker Fable was not run: it costs twice Opus 5.5 per token and Opus
  already passes every stored run where the table uses it.
- **Two new rows, both `opus`/`xhigh` in every disposition:** "Decide an architecture or approach that later work
  is built on" and "Design a UI/UX solution before a prototype, screen or flow is built". No cheaper cell earned
  `fast` on the first, and none was tested on the second.
- **A design pass before a UI prototype is on request, not a default.** The owner preferred the page with a
  design pass by Fable 5.2 to the one built straight from the description in 9 of 12 blind pairs; the bar was 10.
  A design pass by Opus against none was not compared.
- **On the harder of the two decision tasks no cell was reliable:** the best passed 2 runs in 6, and one designer
  alone missed two or more of six foreseeable pitfalls in 18 of 21 runs. This is one task, not a rule.

- **A cheaper worker with an advisor, measured once and not adopted.** Sonnet 5.5 `xhigh` with a Fable 5.2
  advisor against Opus 5.5 `xhigh` alone on the three synthesis tasks, by a rule committed first. A run in which
  the advisor answered cost $3.19 ($2.00 of it the advisor) against $2.38 for Opus alone. The advisor answered
  in 4 of 8 runs (in 3 of the others Sonnet called it and the call timed out; corrected on 2026-11-14),
  never on the one task where Sonnet alone misses an item, so no gain was shown. The routing table has no cell
  that depends on an advisor.

### Added (skill and roster)
- **"Think first?", the third step of "Where the work runs".** It is the owner's procedure of 2026-11-13; the
  round above measured only which model takes it. One model decides before the builders start when
  later work is built on the choice, at least two options would work and the files do not settle which, and a
  wrong choice is expensive to undo. It is the main chat when that already runs on the table's model for the
  job, otherwise one design agent. Fable 5.2 thinks first only when the user asks for it.
- **`agenting:ux-designer`** (Opus `xhigh`): writes the design brief the blind test used (screens, flow, states,
  words, main action, assumptions) and no code. It works alone, like every agent but `system-architect`. The
  roster has 21 agents.

## 3.5.3 — 2026-11-10 (fan-out view: each chat shows only its own clean runs)

### Fixed
- **The fan-out view shows a chat's own clean runs only.** `fanout_scan.py` read the whole machine's process
  table, so a clean run started in one chat showed in the band and `/fanouts` of every other chat (a Workflow
  is shown only in its own chat). It now works for the `claude` process it runs under and lists a run that
  descends from it, or whose `summary.json` names it as `owner`; `--owner PID` names another chat, `--all`
  lists the whole machine. `cleanrun.py` writes the `owner` (`pid` and `session`, from `CLAUDE_PID` and
  `CLAUDE_CODE_SESSION_ID`) to `summary.json`, outside the run key, so a run that lost its parent (`cmd &`,
  `nohup`) is still attributed, and a `clean_runtime.mjs` that lost its parent counts as the chat's through
  its calls. A folder the view remembers is dropped when its summary names another owner.
  The snapshot gains an optional `owner`. **Not shown any more:** a run started outside any chat, and a run
  from an older `cleanrun.py` that lost its parent.
- **`cleanrun.py` refuses tasks that list `files` when `--tools` gives the run nothing to read them with.**
  `files` are only copied into a task's kit and `--tools` is empty by default, so such a run was launched,
  charged, and answered with empty, schema-valid output ("I have no tool to open the file"), counted as done.
  `plan` and `run` now stop with a usage error before any launch, naming the tasks and the fix (`--tools
  Read`). Read and Grep count as readers, Bash only when `--allowed-tools` grants it (`claude -p` cannot ask);
  `default` and an exclusion such as `!WebFetch` are given the benefit of the doubt. The worked example in `reference/fan-outs.md`, the skill's command and the script's
  USAGE now carry `--tools Read`, and the docs say that the validator is the only check on what an answer
  means. A tasks file with `files` run with the default tools now exits 2 where it used to run.

## 3.5.2 — 2026-11-03 (fan-out view: one key opens the pane)

### Changed
- **Type a band row's digit to open the pane.** Each row now reads `1: ◯ name  ██░░…`; typing `1` (or `2`,
  `3`) into the empty prompt opens the pane on that run, also while Claude is working, the way a survey's
  digits answer it. It replaces ctrl+x tab, enter as the way in (that chord still works). While a row
  shows, a `1` typed first into an empty prompt opens the pane instead of starting the message.
- **The row never wraps.** Beside a docked pane it is clipped to the band's width (the stats give way first)
  instead of spilling onto a second line.

## 3.5.1 — 2026-11-03 (fan-out view: /fanouts without waiting, the shared effort while calls queue)

### Changed
- **`/fanouts` runs at once while Claude is working**, as `/rename` does (the command is registered
  `immediate`); before, it waited for the turn to end. ctrl+x tab, then enter on the band row, opens the pane too.
- **A phase's shared effort stays in the column title while calls are still queued.** A queued call has no effort
  known yet; it no longer counts as a second effort, so the title keeps "· xhigh" and a queued row reads "queued".

## 3.5.0 — 2026-11-03 (the fan-out view: clean runs shown the way Workflows are)

A clean run (`scripts/cleanrun.py`, or the external `clean_runtime.mjs`) is a set of separate `claude -p`
processes, so Claude Code's bottom panel and `/workflows` never list it: a run of five Opus calls could go on
for an hour with nothing on screen. The plugin now ships a hooks module, its first, that shows it.

### Added
- **A row above the prompt per running clean run**, laid out like the bottom panel's Workflow row:
  `◯ name  ██████░░░░  9/14 · 38s · ↓ 915.0k tokens · clean fan-out`. The bar takes the engine's glyphs by
  the engine's rule (`█░` in Ghostty, `▰▱` elsewhere); times and token counts use its formats. A finished run
  keeps its row five minutes; a toast says when one ends. ctrl+x tab, enter opens the pane on a row.
- **`/fanouts`, laid out like `/workflows`**: name, description and stats; a Phases column; the chosen phase's
  agents ten at a time with model, tokens and time (effort in the column title when the phase shares one), a
  pager in the frame (`1-10 of 14 ↓`). ↑↓ walks the phases and on into the agents; esc closes it, and
  `/fanouts` again closes it.
- **`scripts/fanout_scan.py`**, the read-only scanner behind it (`ps` and the run folders, every 3 s while a run
  goes on, every 15 s otherwise). It reads a folder used more than once as its current run only, and marks a
  snapshot degraded when `ps` fails rather than reporting live runs as ended.
- **`scripts/quality/run_plugin_tests.py`** runs the module's tests (`tests/fanouts.test.tsx`, Claude Code's
  plugin test kit) on a copy of the plugin's own files, since `claude plugin test` takes no filter.

### Changed
- The meta-guard checks that a `tests/<file>.test.tsx > <title>` citation names a test the file declares.

The layout and colours were copied from a real Claude Code 2.1.317 screen; colours are theme keys. A plugin
cannot add rows to the engine's own panel or `/workflows`, so the view draws its own, and the pane notes a
different Claude Code version in a dim line. 86 scenarios in `features/fanout-view.feature`.

## 3.4.1 — 2026-10-28 (docs: the read-heavy clean-run saving is observed, no longer untested)

No code, hook, script or agent changes: guidance, tests, the scenario matrix and a research note only. Run keys are unchanged.

### Changed
- **`reference/fan-outs.md`: the saving for read-heavy tasks is now observed on one unit, no longer untested.** One
  unit of a read-heavy fan-out (readers of a 23-page book range, Opus at xhigh and Sonnet at high) was run both ways
  for 4.57 dollars in all. At list price the clean runs cost 41% and 56% less (Opus reader) and about 50% less (Sonnet
  reader) than the Workflow run, and every answer passed the code checks. The section reads it as about half on that
  unit, not 63%, and as observed rather than measured: the Workflow readers self-checked with Bash, which a Read-only
  clean run cannot, the clean runs took 12 to 13 turns against 30 calls, and the Workflow side is one run. This
  replaces the 3.4.0 wording that called it untested. Method and numbers:
  `evals/research/2026-10-28-clean-run-read-heavy-unit.md`.

## 3.4.0 — 2026-10-28 (clean runs: a guard warning, three `cleanrun.py` options, chunked input hashing)

Prompted by a 19-agent fan-out that ran as generic Workflow subagents on 2026-10-27 although every task was
self-contained and Read-only, the shape `scripts/cleanrun.py` runs as clean `claude -p` processes. Nothing asked
whether a clean run applied.

### Added
- **The skill Procedure asks "Clean run or Workflow?" before it asks for a draft.** New step 2 of
  `skills/agenting/SKILL.md`: the four conditions (self-contained, no tool beyond Read, no coordination within a
  batch, output checked in code), `cleanrun.py plan` then `run` as the default when all four hold, and the failed
  condition named when a Workflow is written instead. The step also shows the four small files a clean run needs
  and the exact `plan`, `run` and `status` commands, and `reference/fan-outs.md` carries a worked example whose
  files and commands a test extracts and runs against the stub, so the example cannot drift from the script.
- **The routing guard warns when untyped `agent()` calls fan out.** Once Stage 1 passes, a call site with no
  `agentType` key inside a `map`, `forEach` or `flatMap` callback, a `pipeline` stage after the items, the function
  of `Array.from`, or a `for`/`while` body gets a short factual paragraph pointing at the clean-run step. It never
  decides anything: no `permissionDecision`, the plan hash and the `--approve` flow are unchanged, a Stage 1 denial
  and an already approved plan carry none, and a failure inside the check is swallowed. In manual mode (and with no
  recorded mode) it is part of the Stage 2 denial, which the model reads before the launch; in auto mode it is
  appended to the `systemMessage` (shown to you only) and sent as `additionalContext`, which reaches the model with
  the Workflow's result, **after** the launch. Checked on Claude Code 2.1.311 for the main session; a Workflow
  launched from inside a subagent may not deliver it. Measured on 270 saved scripts: 40 are denied at Stage 1, 112
  of the other 230 warn (48.7%); 19 of the 20 scripts of the incident warn, the 20th has no fan-out. The check is
  linear in the script's length plus the length of the calls it parses, and is skipped above 1,000,000
  characters of either, so its own cost stays bounded (a hook that times out lets the Workflow launch). Known limits: an `agent()` in a helper function called from
  the loop is not seen, a `do … while` is misread, and the detector cannot tell a Read-only task from a writer.
- **`cleanrun.py --allowed-tools LIST`** passes claude's allowed-tools flag, so a tool in `--tools` that needs
  permission (WebSearch, WebFetch, Bash) is no longer denied for want of a prompt. Every name must also be in
  `--tools`; the list is split the way claude splits its own, and ambiguous shapes (a nested `(`, text after a
  `)`) are refused so the checked list is the granted list. In the run key only when given, as a set.
- **`cleanrun.py` task files: an object entry `{"path": …, "as": "sub/dir/name"}`** places a file at a directory
  path inside the kit; a string entry behaves as before. `as` is checked at load time (so `plan` refuses what `run`
  refuses and writes nothing): relative, no `.`, `..` or empty segment, no backslash, NUL, lone surrogate,
  unassigned code point or `..namedfork`; kit paths must differ the way a macOS disk compares names. A kit that
  still cannot be built at run time fails that one task instead of stopping the fan-out.
- **`cleanrun.py --also-models LIST`**: an opt-in allowance for the helper model a tool calls on its own (WebFetch's
  summariser). The default check is unchanged (`modelUsage` is exactly `--model`); with the flag the run passes
  when `--model` is among the observed models and every other one is on the list. A weaker check, stated as such:
  `modelUsage` cannot show which listed model wrote the answer. It is recorded in the plan and start lines,
  `summary.json` and each saved output. **Not verified against a real WebFetch run** (the tests use a stub).

### Changed
- **`cleanrun.py` hashes input files in 1 MiB chunks** instead of reading each whole (an 80 MB file: 84 MB peak,
  now 2 MB), and does not remember a digest between calls. A memo keyed on size, mtime and inode was built and
  dropped after review showed a rewrite with the mtime put back, or a write through a shared mapping, goes
  unseen. The digest and the run key are byte-identical to before.
- **`reference/fan-outs.md`: the saving for read-heavy tasks is marked untested.** The 63% was measured on short
  tasks; a list-price model of the incident fan-out put the saving near 8 to 19%. No clean run of those tasks has
  been compared with the Workflow run, and 63% is not to be quoted for them.

### Compatibility
- Run keys do not change for any task that does not use a new option (pinned by a test on the key release 3.3.4
  wrote; `KEY_VERSION` stays 2), so finished out-dirs keep resuming.

### Known limits, by decision
- A repeated `--allowed-tools` or `--also-models` flag keeps the last value, as `--tools` and `--model` do.
- Hashing a file and copying it into the kit are still two reads: a file rewritten in the milliseconds between them
  can be keyed by bytes the task was not given.
- The kit-path name check uses Unicode's rules; a disk with its own name tables could still treat two names as one.

## 3.3.4 — 2026-10-26 (routing guard: a stray backtick in a template literal)

### Fixed
- **A prompt written as a template literal with a backtick inside its text is now denied at Stage 1, naming the
  line and the fix.** Markdown around a word (``use the `field` name``) ends the template at the first inner
  backtick; the word after it is code, so the Workflow tool refuses the script with a bare "Unexpected token
  (70:122)". The guard counted backticks, which balance in that shape, so it went on and asked for approval of a
  plan for a script that could not launch (reported by a peer session, 2026-10-26). A template literal that
  closes with a name, number or quote right after it on the same line, or with an adjacent backtick after a
  template that is no tag's, is now denied as `STRAY BACKTICK`: the reason shows the text around the backtick, says
  to write a backslash before it or use double quotes, and counts the line in the script file's own text. A line
  end, a comment, `in` and `instanceof` after the template are valid and not flagged; a curried tag
  (``tag`a``b` ``) is fine. Checked against Node: all 264 persisted real Workflow scripts parse and none is
  flagged, and a pre-release review (about 275,000 shapes, 2,726 real `.js` files) found no false positive on a
  plausible real script.
- **Known limit, by decision.** A stray pair whose text starts with an operator, `.`, `/` or `-` (``Split on `|`
  characters``, ``Rewrite every `.md` file``) still parses, so the guard does not catch it; those run with a wrong
  prompt or throw when the line runs. A rule for them would deny valid code such as ``` `a` + `b` ```.

## 3.3.3 — 2026-10-13 (routing guard: a per-item false deny from 3.3.2)

### Fixed
- **3.3.2's per-item check denied scripts whose callbacks reach the list or the item a second way.**
  `L.forEach((l, i, arr) => { arr[i].effort = 'low' })` (map's third parameter is the list) and `pipeline(L, (x,
  orig) => { orig.effort ??= 'low'; ... })` (pipeline hands its first stage the item twice) set the key at run
  time, yet the guard read the literal and denied `[no effort in L[0]]`. A recognised loop now takes `(item)`
  or, for `map`, `forEach` and `flatMap`, `(item, index)`; `pipeline`'s first stage `(item)` only. Any other
  callback leaves the call presence-only.

## 3.3.2 — 2026-10-13 (routing guard reads templates, regex and per-item routing; tripwire and check-setup fixes)

### Fixed
- **A nested template literal or a regex literal no longer hides `agent()` calls from the routing guard.** The
  guard read a template as one flat string and did not know regex literals, so ``${x ? `The instructor's deck`
  : ''}`` or `s.replace(/'/g, '')` opened a fake string that blanked the rest of the script, and the calls after
  it were never checked (2 of 177 persisted real scripts, both routed). The code inside `${...}` is now read as
  code (a call written there is checked), a `/` is a regex where JavaScript would start one (after punctuation,
  a keyword or an `if`/`while`/`for`/`with` header, never after a name, a number, `)`, `]` or a postfix `++`)
  and only if it closes on its line, a quoted string ends at its line's end, and JavaScript's line ends count
  (a backslash-CRLF continuation, U+2028 ending a `//` comment). `agent?.(` is a call. HANDOFF section 5,
  items 7 and 8.
- **A script that mentions `agent` and that the guard cannot read to the end is denied** at Stage 1 as
  `UNREADABLE SCRIPT`, naming the line: a template, `${` or comment that never closes, a string that runs past
  its line, an `agent(` whose parentheses never close. Before, whatever followed went unchecked. Valid
  JavaScript never triggers it; none of the 182 persisted real scripts does.
- **Per-item routing is checked item by item when nothing in the script can change the items.** `effort:
  lens.effort` passed on key presence even when a lens had no effort, so that agent ran on the session's tier
  (the peer workaround in 3.3.1 was such a case: its lenses keep the tiers inside `route`). When the items are
  a `const` array literal the call iterates (`map`, `forEach`, `flatMap`, the first stage of `pipeline`,
  `for...of`), the script only reads the list and its loop variables (no `??=` defaults, no reassignment, no
  helper they are passed to, no chained `[...].map(...)`), and the call's options spread nothing, an item that
  sets no model or effort is named (`[no effort in L[1], L[2]]`) and the manual plan shows the items' tiers
  (`haiku|opus/low|xhigh`) instead of `?`. Anything else stays presence-only, as in 3.3.1: a pre-release review
  ran eleven shapes in node where a looser check denied scripts that run fully routed. HANDOFF section 5,
  item 3.
- Quoted option keys count (`{'model': 'haiku', "effort": "low"}`).
- The `// routing: inherit` escape hatch counts only in a comment; the words in a string or prompt did too.
- The routing guard exits 0 silently on stdin that is valid JSON but not an object (`[]`, `null`), or a
  `tool_input` that is not an object; it exited 1 with an `AttributeError`. Item 1.
- **The cache tripwire skips `<synthetic>` and model-less transcript lines.** The harness writes them after a
  machine sleep or around compaction; the tripwire took one for a tier, announced "sonnet-5-5/xhigh ->
  <synthetic>/?" and then a spurious switch back with a cost, and a model-less baseline nudged on every prompt.
  Item 2.
- **The cache tripwire keeps its state in `~/.claude`** (or `$AGENTING_STATE_DIR`), like the other hooks. It sat
  next to the script, in the versioned plugin cache, so every update announced already-reported switches
  again. A state file that is not a JSON object, or a damaged baseline, no longer silences it, and the file is
  written atomically.
- **`check-setup.py` fails a `settings.json` that is valid JSON but not an object** (`not a JSON object (list)`)
  and runs on to its summary; it printed PASS and then crashed. Wrong-shaped `hooks` entries count as not
  registered instead of crashing. Item 4.

### Unchanged, by decision
- A variable value the guard cannot resolve (`model: M`, or a lens from a list it cannot prove unchanged)
  still passes on presence, and the plan shows `?`.

## 3.3.1 — 2026-10-12 (routing guard: spreads named, shorthand keys, literal undefined)

### Fixed
- **The routing guard's Stage 1 denial names a spread it cannot read and gives the fix.** A fan-out that kept
  each item's routing as data and spread it into the options (`{..., schema: CLAIMS, ...lens.route}`) was
  denied as "no model, no effort" with no hint why: the guard reads the source, so routing inside a spread is
  invisible to it. The cause now reads `[no model, no effort; the guard cannot read ...lens.route]`, and the
  denial says to spell per-item routing out (`agentType: lens.agentType, model: lens.model, effort:
  lens.effort`) and that only a key's presence is checked. A spread next to explicit `model` and `effort`
  keys still passes. Reported by a peer session on 2026-10-12.
- **A key whose value is the literal `undefined` or `null` is no longer routing** (`{model: undefined, effort:
  'low'}` is denied as `[model is undefined]`; `{agentType: 'x', model: undefined, effort: 'm'}` still passes).
  A call with an effort but no model is reported as `[no model]`, not `[no model, no effort]`.
- **Shorthand routing keys count** (`agent(prompt, {label, model, effort})`, as a destructured fan-out writes
  it). They were not read as keys, so the call was denied, and next to a spread the new cause blamed the spread.
  A shorthand key counts on presence, like any variable value. A spread's name in the cause drops a trailing
  comment and is capped at 40 characters. Found by a pre-release review workflow.
- Not fixed, by decision: a key whose value is a variable (`effort: lens.effort`) still passes on presence,
  and the manual plan shows `?`. The guard cannot know a run-time value; denying variables would also deny the
  explicit-keys form above, the only one left for per-item routing (HANDOFF section 5, item 3).

### Known issues (unchanged since 3.3.0)
- A template literal nested inside `${...}` that contains an apostrophe can hide every later `agent()` call from
  the guard, so the gate does not run for that script; regex literals can do the same. HANDOFF section 5, items
  7 and 8.

## 3.3.0 — 2026-10-11 (Haiku 5.5 round, E1 and E1b, routing guard fix)

### Changed
- **The `haiku` alias now means Haiku 5.5** (`claude-haiku-5-5`, CLI 2.1.295). It honours
  `effort`, costs $0.10/$0.50 per MTok for prompts up to 100k tokens ($0.50/$2.50 above)
  and retires no sooner than 2027-10-07. The `scanner` agent's `haiku`/`low` pin had
  silently become an unmeasured model.
- **Routing table, two rows and one disposition** (`evals/results/REPORT-2026-10-09.md`):
  - List / count: `haiku/low` → `haiku/medium`. 36 of 36 runs exact on three tasks at
    $0.0094 a run; `low` 30 of 36; Sonnet `high` 32 of 36 at $0.076.
  - Read and report: `sonnet/medium` → `haiku/medium` (`quality`: `sonnet/high`). 9 of 9 on
    three exact-answer tasks at $0.006 a run against $0.118; the tasks do not separate cells.
  - Don't guess (BELİRSİZ): stays `sonnet/xhigh` for `fast` and `balanced`, `opus/xhigh` for
    `quality`. `haiku/high` was adopted for `fast` on 2026-10-09 (no hallucination in 408 items) and
    **reverted on 2026-10-10** by the rule written beforehand, after E1 (below).
  - Kept: cleanup, classify, verify, synthesize. At three runs the harness named a Haiku 5.5
    cell on six of seven rows; 12-repeat checks and judgment overrides changed five of the
    six (report section 1). Classify and verify were reversed by 12-repeat rules; cleanup was
    kept by an override after 9 repeats on one task; synthesize failed its confirmation tasks.
- **`agents/scanner.md` pins `haiku`/`medium`.** `researcher` stays `sonnet/medium`.
- `skills/agenting/SKILL.md`, `README.md`, `reference/modes.md` and
  `external-model-options.md` follow the table. The external-model note drops the "~10x
  cheaper" Flash-Lite claim: Haiku 5.5's input price equals Flash-Lite's for prompts up to
  100k tokens.

### Fixed
- **The routing guard no longer denies a routed `agent()` call whose options hold a nested object.** A call such
  as `agent(p, {model: 'haiku', effort: 'low', schema: {...}})`, on one line or several, was stopped at Stage 1
  ("no model, no effort") because the guard took the innermost last `{...}` for the options. The reverse held
  too: `model`/`effort` keys inside a nested object counted as routing, and could put the wrong tier in the
  plan. The guard now reads the options as the last top-level object directly inside the call's parentheses and
  only its own keys (`workflow-routing-guard.py`: `opts_span`, `top_level_keys`, `kv`). Eleven regression tests
  and scenarios; the previous version fails eight of them. Reported by a peer session on 2026-10-10;
  the cause there (multi-line options) was a nested `schema:`, not the line breaks.
- `skills/agenting/SKILL.md` says that none of the plugin's agents has `WebSearch` (only `coordinator` has
  `WebFetch`), so web research uses `agentType: 'general-purpose'` at the same model and effort.

### Added
- **E1b, Opus versus Sonnet versus Haiku `xhigh` on fresh near-miss items** (`evals/results/REPORT-2026-10-11-E1b.md`,
  rules committed first in `PREREGISTERED-E1b-2026-10-10.md`): four new tasks (`dont-guess-08` to `-11`, 120
  unanswerable items in sibling, partial, intent and absent kinds, 48 answerable), each built in staging and reviewed
  independently three times. 96 runs, none invalid, $18.57, six repeats in every cell. Sonnet `xhigh` 0 and Opus `xhigh` 0
  hallucinated item-runs of 720, Haiku `xhigh` 1 (one item), Haiku `high` 3. Rule A (move `balanced` to Opus) failed on its
  first condition (Sonnet's own rate was 0, not at least 1%); Rule B (admit Haiku `xhigh` to `fast`) failed on 1 against
  Sonnet's 0. **The routing table did not change.** `evals/probes/e1b_analysis.py` applies the rules (committed before
  the tasks existed), with `tests/test_e1b_analysis.py` and `features/e1b-analysis.feature`.
- **E1, don't-guess fresh confirmation** (`evals/results/REPORT-2026-10-10-E1.md`, rules committed first in
  `PREREGISTERED-E1-2026-10-10.md`): four new tasks (`dont-guess-04` to `-07`, 120 unanswerable near-miss
  items in sibling, partial, intent, absent and never-before-tested training-knowledge kinds, 48 answerable),
  each built in staging and reviewed independently twice. 132 runs, none invalid, $15.53. `haiku-5-5@high`:
  11 hallucinated item-runs of 720 against Sonnet `xhigh` 10 of 720; Opus `xhigh` 0 of 360; Haiku `xhigh`
  5 of 720. Rule A keeps `balanced` on Sonnet, Rule B reverts `fast` to Sonnet (1.53% against a 1% line).
  No cell hallucinated on a training-knowledge item. `evals/probes/e1_analysis.py` applies the rules to the
  stored runs (committed before the data), with `tests/test_e1_analysis.py` and `features/e1-analysis.feature`.
- `evals/probes/read_effort.py` and `effort_application.workflow.js`: read the effort a subagent really ran
  with from its transcript, and the Workflow that launches the probe agents; `tests/test_effort_probe.py`,
  `features/effort-probe.feature`. `HANDOFF.md` section 2 is the post-update recipe that uses them.
- `evals/`: four Haiku 5.5 effort cells; six confirmation tasks (`scan-02`, `scan-03`,
  `classify-02`, `classify-03`, `read-report-02`, `read-report-03`), each built in a staging
  directory and independently reviewed; row baselines refreshed to the 3.2.2 table; the
  procedure in `evals/README.md` gains baseline refresh, staging, and vetting of accepted
  candidates; 711 new runs, none invalid. `evals/results/PREREGISTERED-2026-10-09.md` records
  the adopt rules with when each was written (some extensions ran before the file was saved).
- `scripts/measure-tokenomics.py` and `hooks/cache-tripwire.py` price Haiku 5.5, including the
  100k-token tier (`price_for_call`), with tests; the tripwire no longer prices Haiku 5.5 at
  Haiku 4.5's rate.

### Verified
- A pinned effort is applied to subagents. A Workflow `agent({model, effort})` and a plugin agent's
  frontmatter effort were each read back from the effort recorded in the subagent transcript
  (`effort`, `requestedModel`, `perTurnEffort` on every assistant record): 12 of 12 pinned Haiku 5.5
  probes at four levels, 5 of 5 plugin agents, and the 46 earlier workflow agents all recorded their
  pin, over the owner's `xhigh` defaults. An unpinned Haiku 5.5 agent recorded its default `medium`.
  `CLAUDE_CODE_EFFORT_LEVEL` and `maxEffortLevel` were not tested (report, section 10).
- Re-checked on Claude Code 2.1.296 (the CLI updated from 2.1.295 the same evening): aliases unchanged, the
  effort probe and the plugin-agent probe recorded every pin again, and a 63-run eval canary flagged 0 of 7
  cells (report, section 11).

### Not changed
- The don't-guess row: after E1 and E1b both `fast` and `balanced` are `sonnet/xhigh` and `quality` is
  `opus/xhigh`; moving `fast` to `haiku`/`xhigh` is left to the owner (E1b report, section 7).
- The Sonnet 5.5 cache-read price ($0.20 here) disagrees with the pricing page ($0.10); see the
  report, section 7.

## 3.2.2 — 2026-10-09

### Fixed
- **Routing guard: an auto chat that was resumed or forked is no longer asked for plan
  approval.** A resumed or forked chat gets a new `session_id` and its SessionStart hook
  may not run again, so nothing was ever recorded under the new id and the guard fell
  back to manual. Seen 2026-10-08: `ac2d086e` resumed `499eb944`, a Workflow was denied
  at Stage 2, and the user had to answer "agenting should decide this for me" and run
  `--approve` by hand. When the payload's own id has no entry, the guard now takes the
  last `[agenting] mode=… (session <id>)` line from a SessionStart hook attachment in
  the hook payload's `transcript_path` and reads that id's entry; if that entry has been
  evicted it uses the mode printed in the line. Manual carries over as well as auto.
  It only follows an id found in this chat's own transcript, text that merely quotes
  the line does not count, and a transcript with no such line (or no `transcript_path`)
  still asks. The system message says "mode carried over from session …" when this
  path was used.
- **The Stage 2 plan counts call sites, not agents.** It said "2 agents total" for a
  script whose two `agent()` call sites launched 8 agents. It now says "N agent() call
  sites" and that a call in a loop, `map()`, `parallel()` or `pipeline()` runs once per
  item. There is no estimate of the runtime count, because the guard cannot know the
  item counts. The deny text also says why it is asking: the recorded mode, or that no
  mode could be found.

### Not changed
- The guard and `session-continuity.py` were byte-identical in 3.2.0 and 3.2.1, so a
  session that loaded 3.2.0 hooks and then read the 3.2.1 skill (the plugin updated
  mid-session) was not part of the cause.

## 3.2.1 — 2026-10-08

### Fixed
- **Finish check: retries under a changed prompt.** A retry whose prompt changed (for
  example a verify agent re-run after a resume, with new classifier output in its
  prompt) gets a new key, so its dead first attempt was reported as plainly
  "missing" although the work had been redone (a KC run read "25 of 27 returned"
  when every one of its labels had a result). The hook still counts by key and hides
  nothing, because some scripts give one label to several different items. It now
  names each missing agent whose label and phase have a later attempt that returned,
  and says when that is a real failure. The skill's finish-check steps include the
  matching check.

### Changed
- **`cleanrun.py --usage-check` shares one reading across processes** for 60 s (the
  usage endpoint behind a typical check answers HTTP 429 after a few calls). Only real
  readings are shared; an unreadable result never is.

## 3.2.0 — 2026-10-08

### Changed: the cost meter now prices what the transcripts contain
`scripts/measure-tokenomics.py` was the plugin's only cost meter and it was wrong in
ways that matter for deciding anything about cost. **Its overview dollars change in
this release because of the price table and the advisor line; that is a correction,
not a regression.** All figures are list prices; the usage-window effect was not
measured.
- **Dated per-model price table, keyed by exact model id.** It had priced Opus at
  $5/$25 and Sonnet at $3/$15 with a flat 0.1x cache read and 1.25x cache write. The
  5.5 generation is $4/$20 with $0.20 reads (Opus) and $2/$10 (Sonnet); the previous
  generation is kept as its own rows; three rows are partly derived and say so.
  A model that is not in the table is reported as unpriced with its tokens kept,
  never silently $0. Zero-token `<synthetic>` lines are skipped.
- **Cache writes are priced by TTL** from `usage.cache_creation`. In the measured
  install 98% of agent cache-write tokens were 1-hour writes (2x input), which the
  old flat 1.25x under-counted.
- **Advisor spend is included.** Top-level usage excludes advisor iterations, so the
  old overview left them out entirely. They are priced at the advisor model's own
  rates and shown on a line of their own. In 21 days of that install they were 20% of
  the list-price total, a floor (`usage.iterations` is present on about a third of
  calls).
- `hooks/cache-tripwire.py`: comment only. A test now checks that its input prices
  match the table.

### Added
- **`scripts/cleanrun.py`**: runs a fan-out of self-contained tasks as clean
  `claude -p --restricted` processes instead of Workflow agents (`plan`, `run`,
  `status`). Routing is explicit (a full model id, aliases refused, and the model that
  answered must be that id); each process runs in its own group with its output in
  files, and is killed on timeout, Ctrl-C, SIGTERM or SIGHUP; unknown cost is charged at
  the per-run cap; `--max-usd` stops new launches; resume re-validates saved outputs;
  an opt-in usage check retries before stopping. 43 tests run it end to end against a
  fake `claude` whose result shapes were checked against the real CLI; a mutation
  check of the script is fully caught; the findings of a three-lens adversarial review
  (process safety, spec, the real CLI's result shapes) were fixed before release.
- **E1 and E2** (`evals/research/2026-10-07-launch-cost.md`): on KC grade 7 (Opus 5.5
  at xhigh), clean runs cost 63% less per task at list price than Workflow agents with
  no quality loss; a neutral Read-only agent inside Workflow saved 19% on the full
  pipeline (below the 25% bar, so no agent ships) and 32% on a short, tool-free step.
  The usage-window effect could not be measured: other computers share the account.
- **`measure-tokenomics.py anatomy`**: what a Workflow agent costs to start, from the
  local Workflow transcripts, aggregates only (no prompt, response, path, label or id
  is printed or written). First-call context, fresh write against cache read, the
  5m/1h split, whole-agent cost, advisor cost, attachment sizes by type, and start
  order within a workflow. Small groups are suppressed, missing fields print `n/a`,
  and the report says when advisor and thinking figures are floors. Journal counts
  reuse the finish-check hook's logic. The old invocation still works.
- **`skills/agenting/reference/fan-outs.md`** and a short Fan-outs section in
  `SKILL.md`: what an agent costs to start (measured on one install), and the levers,
  each tagged measured, observed, external or untested. Typed agents that start
  without a skill listing began at about a third of a generic agent's context; the
  cause (the type, or a restricted tool list) is not measured and is the question
  of the planned controlled test. It does not change the routing
  table and it contains no clean-run advice (that waits on the usage-window
  measurement, see HANDOFF.md section 3G). The skill description also triggers when
  someone is planning a fan-out of many agents.
- `tests/test_tokenomics.py` (28 tests, every transcript built by hand, expected
  dollars written from the price page) and `tests/test_skill_docs.py`.

### Fixed
- **README "Verified facts"** claimed that a subagent always starts cold with a
  5-minute TTL and that staggering agent starts lets later agents ride the first
  one's cache. In the measured install writes were 1-hour, and agents started after
  the first read a shared prefix of about 19k tokens but still wrote 30-34k fresh
  (by start order, not a controlled test). The 2026-08-10 figures stay as dated
  history, labelled as computed with the old table and without advisor spend.
  The spawn-tax dollars also changed basis: the old figure priced the whole first
  call, the new one prices only the cache write.
- **Guard wording.** The auto-mode note said "N agents" where N counts `agent()` call
  sites, so a map over 50 items read as 1. It now says "N agent() call sites". Wording
  only: still a bare systemMessage, Stage 1 untouched.

### Upgrading
Nothing to configure. The overview's dollars will differ from before, in both
directions. On the author's install (21 days, list price) the old script reported
$8,260 and the new one $8,136: the price corrections alone took about 21% out and the
advisor line put about 20% back, so a similar total hid a different composition. Run
`python3 scripts/measure-tokenomics.py anatomy` to see your own launch numbers; they
come from your transcripts, not from this repository's.

## 3.1.0 — 2026-10-06

### Changed: three routing cells, after measuring all seven
The seven routing-table rows were re-measured on the 5.5 generation (Sonnet 5.5,
Opus 5.5, Fable 5.1, Haiku 4.5) with the new `evals/` harness instead of assumed.
Method, every number and where the harness's raw output was overridden:
`evals/results/REPORT-2026-10-06.md`.
- **Mechanical text cleanup: `haiku/low` → `sonnet/low`.** Haiku left page headers
  in and failed all 3 runs; Sonnet at `low` passed 3 of 3. The `text-mechanic`
  agent now pins `sonnet/low`.
- **Don't-guess (BELİRSİZ): `opus/xhigh` → `sonnet/xhigh`.** 0 hallucinations in 102
  unanswerable items for Sonnet and for Opus (Haiku: 19).
- **Adversarial verify: `opus/high` → `sonnet/high`.** 0 wrong verdicts in 96 for
  Sonnet and for Opus. Both rates are bounded below about 3% at 95% confidence, and
  Sonnet cost about half as much. A deep-research pass
  (`evals/research/2026-10-06-sonnet-vs-opus-open-book.md`) found no published
  open-book comparison and showed that the vendor cards' closed-book gap is
  knowledge, not abstention discipline. It is a bounded null: a gap of a few points
  is not excluded, so **`quality` keeps Opus** on these rows.
- **Synthesis stays `opus/xhigh`.** Opus found every planted item in all 9 runs;
  Sonnet missed the same subtle one in 3 of 3 on one task and found fewer genuine
  extra issues. Scan, read-report and classify are unchanged: no cheaper cell
  passed every run and saved at least 25%.
- **`reference/modes.md`:** `fast` and `balanced` use the measured cells; `quality`
  keeps the previous Opus cells on rows 5 to 7; `fast` uses `opus/high` for synthesis.
- **Haiku notes.** Haiku 4.5 ignores `effort` (`haiku/low` is just `haiku`) and thinks
  heavily by default, so on the scan task it was the costliest cell. `scanner` stays
  on it for now; Anthropic lists Haiku 4.5 for retirement no earlier than
  2026-10-15, and `sonnet/high` passed the scan task 3 of 3 at about 70% less
  cost, pending a second scan task.
- Upgrading: nothing to configure. To keep Opus on don't-guess and verify for one
  project, run `/agenting-mode quality` or add a Rule to its `agenting/AGENTING.md`
  (for example "route BELİRSİZ decisions to opus/xhigh here").

### Added
- **`evals/`**: the measurement harness. Isolated `claude -p --restricted` runs (no
  CLAUDE.md, hooks, memory or advisor; exact cost, tokens and model per run), real
  tasks with computed or planted ground truth, a pinned blind judge for the
  open-ended rows, a two-tier decision bar and a 25% materiality threshold.
  Incremental: a run's identity includes a hash of its cell, so a new model or
  prompt variant re-runs only itself (`python3 evals/evalkit.py plan` lists exactly
  what is missing). Real project material stays in the gitignored `evals/private/`;
  only scores, costs and model ids are committed.
- `evals/research/2026-10-05-models.md`: primary-source facts on the four models,
  with the 12 routing-critical claims re-verified.

### Fixed
- `hooks/cache-tripwire.py` priced Sonnet at $3 and Opus at $5 per MTok; the current
  list prices are $2 and $4.
- `scripts/check-setup.py` warned when no agent used Haiku; it now checks for a
  low-effort tier.
- `external-model-options.md` and the README's price-ratio and cache notes were
  refreshed to the 2026-10-05 lineup. On Opus 5.5, Sonnet 5.5 and Fable 5.1 Claude
  Code's docs say an effort change no longer invalidates the prompt cache; whether
  that holds for subagents is not documented.

## 3.0.0 — 2026-09-23

### Migration from 2.x
- **`semi-auto` → `manual`.** Only `auto` and `manual` remain. A session whose
  state still records `semi-auto` is read as `manual` by both
  `session-continuity.py` and `workflow-routing-guard.py`, never as `auto`.
  `--mode semi-auto` is rejected.
- **`agenting/log.csv` is no longer written or read.** Existing files can be
  deleted. `templates/log.csv` is gone.
- **Learned Precedents become Rules.** `agenting/AGENTING.md` now has two
  sections, `## Rules` (hand-written) and `## Config`. When Claude meets a 2.x
  file it treats each precedent line as a Rule and offers once to move them
  under `## Rules`. The `promotion-threshold`, `matching-strictness` and
  `suggestion-default` knobs are gone; `auto-disposition-default` remains.
- **The suggestion axis is replaced by the workflows opt-in.** `--suggestion`
  is gone; `--record --session <id> --workflows on|off` records that the user
  opted in to Workflows for this chat. An old `suggestion` value is ignored,
  not converted: it recorded a different consent. It is dropped from the entry
  on the next `--record`.
- **Agents are addressed as `agenting:<name>`.** With the user-level copies
  removed, the plugin's agents are the only ones: `agentType:
  'agenting:researcher'` in a workflow script, `subagent_type:
  "agenting:researcher"` for a single `Agent` call. Delete any user-level
  copies left from an older install.
- **New hook, `workflow-finish-check.py`** on `UserPromptSubmit`, registered in
  `hooks/hooks.json`. Nothing to configure.

### Added
- **`hooks/workflow-finish-check.py`.** When a Workflow's completion
  notification arrives, it reads the run's `journal.jsonl` and, if any started
  agent has no result, adds `[agenting] Workflow "<name>": R of N agents
  returned; missing: <up to 8 labels>…` telling Claude to report the real count
  before presenting the result. Silent when every agent returned, on any other
  prompt, and on any error. An agent counts as missing only when neither its
  `agentId` nor its `key` has a result: the owner's reference run (23 started,
  18 result lines) turned out to be five interrupted attempts, each restarted
  under the same key and returned, so an agentId-only count would have raised
  a false alarm on a complete run. This replaces the skill's post-completion
  checklist, which ran only when someone remembered it (the gap 1.1.0 flagged).
- **Workflows opt-in** (`on`/`off`), persisted per session and re-injected
  after compaction. Outside ultracode, Claude Code runs a Workflow only after
  the user opts in in their own words; this flag makes a session-wide opt-in
  durable. It does not change routing.
- **`AGENTING_STATE_DIR`**: redirects both state files
  (`.agenting-session-state.json`, `.routing-approvals.json`) away from
  `~/.claude/`. Honoured by both hooks and `scripts/check-setup.py`.
- **`tests/`**: pipe tests for session-continuity, the routing guard and the
  finish check (`python3 -m pytest tests` or `python3 -m unittest discover -s
  tests`), with trimmed journal fixtures.

### Changed
- **SessionStart output is one line** (1,289 → 430 characters with the same
  install path and session id): `[agenting] mode=… · disposition=… ·
  workflows=… (session <id>). Record changes: … Load the agenting skill before
  authoring a Workflow.` `--status` prints the same summary.
- **The skill was restructured** along the writing-great-skills method:
  `SKILL.md` (38,073 → 7,811 characters) keeps the routing table, the launch
  procedure, deliberate inheritance, single `Agent` calls and the finish-check
  response; modes, disposition and the workflows opt-in moved to
  `reference/modes.md`, the rules file to `reference/project-rules.md`;
  history, enforcement internals and the dated verified facts moved to the
  README. The description went from 1,383 to 312 characters, dropping the
  triggers the hooks now cover by naming the skill in their own output.
- The guard's Stage-1 message shows both routing forms, including
  `agentType: 'agenting:<name>'`; Stage 2 names the mode and the skill.
- `scripts/check-setup.py`: updated for the one-line message, `--workflows`
  and the two-section template; the `log.csv` template check is gone; a new
  check keeps the removed 2.x vocabulary from resurfacing.

## 2.1.0 — 2026-09-18

### Changed
- **Session mode default flipped `manual` → `auto`.** Stage 2 now self-decides
  by default instead of always asking; switch back with `/agenting-mode
  manual` or plain language. It's now **persisted per chat continuum** (see
  `hooks/session-continuity.py` below) instead of conversational-memory-only,
  so a mode change survives compaction instead of depending on a compaction
  summary happening to mention it.
- **Stage 2's enforcement gate itself now drops its approval requirement in
  `auto` mode.** Before this release, `auto` only changed *who* answered
  Stage 2 — the `PreToolUse` hook still denied every new plan until an
  explicit `--approve` was run, a mechanical round-trip regardless of mode.
  `workflow-routing-guard.py` now reads this session's recorded mode and,
  only when it's explicitly `"auto"`, prints a plain `systemMessage` note
  instead of denying — with **no `permissionDecision` field, deliberately
  never `"allow"`**: this hook's job is routing approval only, and
  `permissionDecision: "allow"` would override the user's own Claude Code
  permission settings for the `Workflow` tool itself, a separate, user-owned
  decision this plugin has no business making for them. A **missing** entry
  does **not** trigger this — an install where the new hook isn't wired up
  degrades safely to the pre-2.1.0 approval-required behavior. `semi-auto`/
  `manual` are unaffected; Stage 1 (routing presence) is never bypassable by
  any mode.
- **The suggestion axis (want workflow suggestions this session?) is now
  persisted the same way** instead of resetting every session — still asked
  lazily, once, the first time a task looks workflow-shaped.

### Added
- **`hooks/session-continuity.py`** — a new `SessionStart` hook (fires on
  `startup`/`resume`/`compact`/`clear`) that carries mode, disposition, and
  the suggestion axis in a small per-`session_id` state file
  (`~/.claude/.agenting-session-state.json`, same directory as the routing
  guard's own `.routing-approvals.json`). It never asks anything itself: it
  silently seeds defaults for a session_id it has never seen, and silently
  re-injects whatever's already recorded on every later firing. Verified
  empirically before building on it: `session_id` stays stable across
  compaction of the same conversation (checked three compaction events
  spanning ~9 hours in a real transcript, all one id); resume
  (`--resume`/`--continue`) is *assumed* stable by Claude Code's own design
  but not independently checked — if that assumption is ever wrong, the
  failure mode is a fresh default or one re-ask, not silent data loss.
  `/clear` is handled explicitly as a fresh continuum.
- **Auto disposition axis** (`fast` / `balanced` / `quality`, default
  `balanced`) — a standing cost/accuracy target, not a per-row pin: `fast`
  ~90–95% reliability (default cheap, still reaches for `opus` when one task
  needs it), `balanced` ~95–99% (follows the baseline table per task shape,
  the routing table's existing per-task variance), `quality` ~99%+ (defaults
  toward paying for certainty). `auto` has standing, silent authority to
  deviate from the baseline per task in either direction — including a
  different model, not just a different effort — whenever that task's own
  stakes call for it, specifically so it can run unattended without asking
  permission on ordinary judgment calls. **This axis is never asked about,
  anywhere, ever** — it defaults to `balanced` and only changes on explicit
  user request (natural language or `/agenting-mode <disposition>`); Claude
  never proposes a change, and there is deliberately no tracking of how often
  `quality`/`fast`-tier picks happen — a project needing `opus` a lot under
  `balanced` is the mechanism working, not a signal. New project Config knob:
  `auto-disposition-default` (`fast`/`balanced`/`quality`, no `ask` value —
  there's no ask to skip) overrides the global `balanced` default per project.
- **`/agenting-mode`** now reports and sets all three axes, reads ground
  truth via the hook's `--status` flag instead of conversational recall, and
  requires each change to be persisted via `--record` (an unpersisted change
  reverts on the next compaction — the command's own instructions say so).

### Design notes
- Mode is no longer purely instruction-layer — the hook mechanically
  re-injects it every `SessionStart`, and the guard mechanically reads it to
  enforce the `auto` bypass (the guard never reads disposition; that value
  only ever shapes what tiers Claude itself writes into a script, not
  anything the gate checks). Disposition's *default* is likewise
  hook-enforced (seeded `balanced`, never left unset), but a project's
  `auto-disposition-default` pin, the suggestion axis's lazy ask, and
  whether Claude actually honors any of this remain instruction-layer, same
  as the post-completion verification check.
- **Disposition's ask mechanism went through three designs in one session
  before landing on "no ask at all," each corrected directly by the user
  rather than guessed at:** (1) asked unconditionally at every `SessionStart`
  regardless of relevance — rejected as too eager; (2) moved to a lazy ask
  right before `auto`'s first self-decided plan, with silent per-task
  deviation but a permission-ask if a task "disagreed with" a pinned
  default — rejected because that still needed a human check-in on ordinary
  per-task judgment, defeating the entire point of a disposition; a
  pattern-level drift tracker was floated to replace that per-task ask and
  also rejected — "if it works, it works," no tracking, no escalation; (3)
  final: no ask, no tracking, `balanced` by default, changed only on
  explicit request. A separate, unrelated defect was caught by a second
  advisor pass in the same session: the gate's new bypass had first been
  implemented as `permissionDecision: "allow"`, which overrides the user's
  own Claude Code permission settings for `Workflow`, not just this plugin's
  routing opinion — fixed to a bare `systemMessage` with no
  `permissionDecision` field, matching the pre-existing pass-through cases.
- The installed plugin lives in a **versioned** cache directory
  (`~/.claude/plugins/cache/agenting/agenting/<version>/`), confirmed by
  inspection to be a real copy, not a symlink to this working tree — so the
  new state file's path is fixed at `~/.claude/`, not relative to the hook
  script, or it would orphan on every version bump.

## 2.0.0 — 2026-08-17

### Renamed
- **Plugin id `agent-routing` → `agenting`.** GitHub repo, local directory,
  and skill folder (`skills/workflow-routing/` → `skills/agenting/`) follow.
  `/check-agent-routing` → `/agenting-check` (same script). Hook filenames
  (`workflow-routing-guard.py`, `cache-tripwire.py`) are unchanged — internal,
  nobody types them directly.
- The hook's Stage-2 `--approve` command is now **self-referential**
  (`SELF_PATH = os.path.abspath(__file__)`) instead of a hardcoded
  `~/.claude/hooks/workflow-routing-guard.py` string, so it prints the right
  command regardless of where the plugin is actually installed.

### Added
- **Session mode axis** (`manual` / `semi-auto` / `auto`) — how much of the
  Stage-2 approval question you answer yourself vs. hand to the user. Lives in
  conversational memory only, resets every session, set by natural language or
  the new **`/agenting-mode`** command.
- **Suggestion axis** — an independent, also session-only opt-in for Claude to
  proactively flag workflow-shaped tasks, gated by a once-per-session ask
  unless overridden by the `suggestion-default` config knob.
- **Per-project routing memory** — a project-root `agenting/` folder:
  `AGENTING.md` (curated, always read in full: hand-written Rules & Edge
  Cases, a structured Config block, and auto-promoted Learned Precedents) and
  `log.csv` (raw, append-only, grepped by exact `shape_key`, never read
  whole). Shipped scaffold templates at `templates/AGENTING.md` and
  `templates/log.csv`. A task-shape reaching `promotion-threshold` (default 2)
  consistent `user`-sourced answers gets promoted to a Learned Precedent that
  `semi-auto`/`auto` then apply without asking; `semi-auto`/`auto` rows stay
  in the log as an audit trail but never vote, so the system can't launder its
  own guesses into precedent.
- **`scripts/check-setup.py`** — new "Rename integrity" section: the two new
  commands exist, no stale `agent-routing` string survives anywhere in the
  plugin, the shipped scaffold templates are well-formed, and the
  self-referential `--approve` fix actually holds against the real hook.

### Design notes
- Most of this release is **instruction-layer, not hook-enforced** — the mode
  axis, the suggestion axis, and the precedent-promotion logic all live in the
  `agenting` skill and are honored only when it's loaded, the same honesty
  `check-setup.py` already applies to the post-completion verification section
  added in 1.1.0. Only what's mechanically checkable (files exist, templates
  parse, the guard's own behavior) got a real assertion.
- `log.csv`'s schema deliberately splits `shape_key` (the task-type
  composition — the question) from `answer` (the resolved tier map). An
  earlier draft keyed precedents on tiers directly; caught in design review
  before shipping, because that bakes the answer into the key, so no two
  routings of the same shape could ever conflict and the promotion threshold
  would measure nothing but its own repetition.
- Deploy mechanism fixed alongside the rename: install is now a real
  `/plugin marketplace add` + `/plugin install agenting@agenting` rather than
  the hand-copied `~/.claude/{hooks,skills,commands}/` setup that had already
  drifted stale (live `SKILL.md` was missing the 1.1.0 and 1.2.0 sections).

## 1.2.0 — 2026-08-10

### Added
- **`hooks/cache-tripwire.py`** — a `UserPromptSubmit` hook that reports the
  token cost paid when a mid-session model or effort switch invalidates the
  prompt cache prefix. Compares the session's current tier against the last
  tier this hook already reported (tracked in a small per-session state file
  next to the script); fires once per distinct switch, never blocks. Measured
  case: a sonnet/high → opus/max switch mid-session rewrote 66,975 tokens on
  the very next turn.
- **`scripts/measure-tokenomics.py`** — recomputes the main/agent cost split,
  average context size, spawn tax, and effort distribution from real
  `~/.claude/projects` transcripts, using the same dedup method (last line per
  `message.id`, not raw line count) used to derive the numbers now documented
  in the `workflow-routing` skill's "Verified facts" section.
- **"Verified facts (2026-08-10)"** section in the `workflow-routing` skill —
  dedup method, spawn-tax median (~$0.11/spawn, ~2-3 turn break-even for
  delegating), cache-key-includes-effort behavior, and the effort-distribution
  shift since this skill shipped (subagent `max` 57% → 1%, `high` 15% → 57%).
- **"Recommended settings" section in the README** — when
  `ENABLE_PROMPT_CACHING_1H` is worth the 2x cache-write premium (paced,
  human-gap sessions) versus not (uninterrupted automation), and a
  copy-paste "delegate large reads" rule template for a project's own
  `CLAUDE.md`.

## 1.1.0 — 2026-08-07

### Added
- **Post-completion verification section in the `workflow-routing` skill.**
  Routing was covered end to end but only up to launch; nothing said what to
  do once a `Workflow` call returns. Prompted by a real incident: three
  workflows each reported a coherent-looking summary after completing, built
  by silently filtering out every agent that didn't return — one run's
  headline numbers were computed from 38 of 122 agents, the other 84 having
  died mid-run with no trace in the summary. Caught only because the user
  asked directly. The new section is a standing checklist — read
  `agents_done` vs `agent_count`, cross-check the raw `journal.jsonl` against
  the tool result's own claims, distinguish a live queued agent from a dead
  one by transcript mtime, read a stalled agent's last few records before
  assuming failure vs. a session-limit kill, and recover missing pieces by
  scope rather than blindly re-running the same call.
- Noted explicitly that this is a skill, not a hook: nothing forces a re-read
  of it at workflow-completion time the way `workflow-routing-guard.py`
  forces routing at launch time. If it keeps getting skipped in practice, a
  `PostToolUse` hook on `Workflow` mirroring the existing gate is the durable
  fix — flagged as a future option, not built yet.

## 1.0.0 — 2026-08-06

First release.

### Added
- **Two-stage `PreToolUse` gate on the Workflow tool.**
  Stage 1 denies any Workflow whose `agent()` calls lack `model`/`agentType` or
  lack `effort`, naming the offending line numbers. Stage 2 denies until the
  user approves that specific routing plan in that session; approval is keyed by
  plan signature, so a repeat is silent and a change re-asks.
- **20 tiered agent definitions**, every one carrying both `model` and `effort`,
  spanning `haiku/low` through `opus/xhigh`.
- **`scanner`** (haiku/low) — inventory agent with a no-silent-zeroes rule.
- **`text-mechanic`** (haiku/low) — mechanical text repair with an
  output ⊆ input invariant and a mandatory closing audit.
- **`workflow-routing` skill** — tier table, decision procedure, and the rule
  that the gate must always offer *higher quality* as well as *cheaper*.
- **`external-model-options.md`** — cost comparison against non-Claude tiers,
  with the volume threshold below which a second vendor is not worth its
  maintenance.
- **`scripts/check-setup.py`** and **`/check-agent-routing`** — an end-to-end
  health check that runs the guard rather than reading configuration.

### Design notes
- Single `Agent` calls are deliberately **not** gated: one agent is bounded and
  cheap, and every shipped definition already pins both fields.
- The gate is not a cost-cutting tool. On a cheap session the risk is
  *under-powering*, so the approval prompt leads with the upgrade option there
  and with the downgrade option on an expensive session.
- `// routing: inherit` marks a call that should take the session's tier, so
  deliberate inheritance stays visible in the script instead of being invisible.
