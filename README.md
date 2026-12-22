# agenting

**Subagents let one session use several model tiers at once. This plugin makes that deliberate.**

A `PreToolUse` gate refuses to run a Workflow until every `agent()` call carries an explicit `model` and `effort`, and a second guard denies an `Agent` start that would take its tier by accident. In manual mode it then asks you to approve the routing plan, offering *cheaper* **and** *higher quality*, not just cheaper. When a Workflow finishes, a second hook checks its journal and warns if any agent never returned.

---

## The problem

Inside a workflow script, `agent(prompt)` with no `opts.model` / `opts.effort` **inherits the main-loop model and the session effort**. Nothing warns you.

Measured on one machine, 2026-08-06: a 16-agent research workflow burned **4.45M subagent tokens (~$320 at Opus list rates)** because every `agent()` call omitted both options. Three of those agents did nothing but count files.

On the same machine, across ~45k API calls: **Opus was 44% of calls but 82% of cost.**

## The insight that shapes the design

Your main session runs at **one** model and **one** effort. Subagents are the only way to use several at once:

```
SESSION: sonnet / medium          ← fast, cheap baseline for the conversation
   ├─ agent(…, {model:'haiku',  effort:'low'})    ← reach DOWN: don't spend sonnet on counting
   └─ agent(…, {model:'opus',   effort:'xhigh'})  ← reach UP: buy Opus only where it earns it
```

So this is **not** a cost-cutting tool. Which direction is risky depends on where your session sits:

| Session tier | Real risk | The gate leads with |
|---|---|---|
| opus / xhigh | over-spending on trivial work | *"drop these to haiku?"* |
| sonnet / medium | **under-powering a hard task** | ***"raise the design step to opus?"*** |

The gate **never offers only "cheaper."**

## What it does

**Stage 1: routing.** Any `agent()` call missing `model`/`agentType` or missing `effort` blocks the Workflow, naming the offending line numbers. No mode bypasses this.

**Stage 2: plan approval.** In manual mode, even a fully routed Workflow blocks until you approve *this particular routing plan* in *this session*. Re-running the same plan is silent; changing any tier asks again. In auto mode (the default) Claude decides the plan itself and the gate steps aside.

```
STAGE 2/2 — PLAN APPROVAL: 9 agent() call sites, all routed. Waiting on the user
(mode is manual). Procedure: the agenting skill.

      4 call site(s)   haiku            effort: low
      3 call site(s)   sonnet           effort: medium
      2 call site(s)   opus             effort: xhigh

9 agent() call sites -- call sites, not runs: a call inside a loop, map(),
parallel() or pipeline() runs once per item, so the script launches more agents than this.
Plan signature: haiku/lowx4|opus/xhighx2|sonnet/mediumx3
```

**Agent guard.** A single `Agent` start is checked too (`hooks/agent-routing-guard.py`, `PreToolUse` on `Agent`). A one-off agent needs a `model` and an `effort`, on the call or pinned by its agent file; otherwise the start is denied with a reason the model can act on, so it retries routed and you are not asked. A fork passes, and so does a prompt line `routing: inherit` (offered only when you asked for the agent to run on the chat's own tier). A **teammate** (a start with a `name`, with agent teams on) takes its model from the call but its effort **only from an agent file**: an effort written on its call was ignored in every measured start. So a teammate needs an agent file, such as an `agenting:` agent. It only ever denies or says nothing; it never allows. Replayed against 165 real `Agent` starts from the owner's last 21 days, it passes 78 and denies 87. Rules: the skill's "Agent starts: what the agent guard denies".

**Finish check.** A workflow script's own summary is computed from whatever agents returned; agents that died are silently missing from it. When a Workflow completes, `workflow-finish-check.py` reads the run's `journal.jsonl` and, only if something is missing, adds a line like:

```
[agenting] Workflow "Phase 4 classify": 13 of 18 agents returned; missing: classify:MAT.7.1-1,
classify:MAT.7.2, verify:MAT.7.4-1, verify:MAT.7.6, verify:MAT.7.7. The workflow's own summary
was built without them. Read <journal> and report the real count before presenting or acting on
this result (agenting skill: "When the finish check fires").
```

**Session settings.** Three values, carried per chat across compaction and printed as one line at every SessionStart:

```
[agenting] mode=auto · disposition=balanced · workflows=not opted in (session <id>). Record changes: …
```

| Setting | Values | Meaning |
|---|---|---|
| mode | `auto` *(default)* / `manual` | Who resolves Stage 2: Claude, or you via a question |
| disposition | `cheapest` / `fast` / `balanced` *(default)* | How auto leans on borderline tiers (what you would call the mode). A new chat starts in `fast` on a Pro plan and in `balanced` on a Max plan when the plugin can read the plan, and you are told in one line; after that it changes only when you say so. `cheapest` is never a starting point: it takes the cheapest cell that passes the owner's bar on every row, and you choose it yourself. Never asked about, never suggested |
| workflows | `on` / `off` / not opted in | Makes "use workflows for this session" survive compaction. Routing is unaffected |

The line ends with `teammates=on` or `teammates=off` (agent teams switched on through `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`, read from the environment and the settings files). When they are off, the line tells the model to mention once how to turn them on if a job fits them. Its closing pointer also names the cases the skill decides: moving bulk work off the chat, and starting an agent, a teammate or a Workflow.

Change them in plain language or with `/agenting-mode` (e.g. `/agenting-mode manual fast`, `/agenting-mode workflows on`). No argument reports the recorded values. `/agenting-mode workflows always` opts in once for every chat (a chat seen for the first time is seeded from it; one that already has a record is left alone, and a per-chat setting wins); `workflows never-default` removes it.

**Fan-out view.** A clean run (`scripts/cleanrun.py`; or `clean_runtime.mjs`, an external runner this plugin does not ship, which runs each `agent()` call of a Workflow script as its own cleanrun and is recognised as `node …/clean_runtime.mjs <script.js> --out DIR`) is a set of separate `claude -p` processes, so Claude Code's bottom panel and `/workflows` never list it. The plugin's hooks module (`hooks/fanouts/`) shows it the same way: one row per running clean run above the prompt, laid out like the bottom panel's Workflow row, and a `/fanouts` pane laid out like `/workflows` (phases on the left, the chosen phase's agents with model, effort, tokens and time on the right). It finds runs on its own: `scripts/fanout_scan.py` reads `ps` and the run folders every 3 s while one runs, every 15 s otherwise, and writes nothing. A toast says when a run ends. **A chat shows only its own runs**, as a Workflow is shown only in the chat that started it: the scanner works for its `claude` process and lists a run that descends from it, or whose `summary.json` names it as `owner` (`cleanrun.py` writes the field from `CLAUDE_PID`, so `cmd &` or `nohup` does not lose the run; a `clean_runtime.mjs` that lost its parent counts through its calls). A run started outside any chat, or by an older `cleanrun.py` after losing its parent, is listed in no chat; `fanout_scan.py --all` lists every run on the machine.

```
1: ◯ nightly-review  ▰▰▰▰▰▰▰▰▰▰▱▱▱▱▱▱▱▱▱▱  10/20 · 25m12s · ↓ 1.4m tokens · clean fan-out
```

Keys: type a row's digit (`1`, `2`, `3`) into the empty prompt to open the pane on that run, also while Claude is working, as a survey's digits answer it; `/fanouts` opens or closes the pane, also mid-turn; ↑↓ picks a phase; esc closes it. (ctrl+x tab, then enter, reaches a row too.) While a row shows, a `1` typed first into an empty prompt opens the pane instead of starting your message. Colours are theme keys, so they follow your theme, and the bar takes the engine's glyphs by the engine's own rule (`█░` when `TERM` is `xterm-ghostty` or `TERM_PROGRAM` is `ghostty`, `▰▱` otherwise); the layout is copied from Claude Code 2.1.317 into `hooks/fanouts/look.ts`, and the pane notes in a dim line when the running version differs. A plugin cannot add rows to the engine's own panel or `/workflows`, which is why the view is its own.

**What stays on screen.** The `/fanouts` pane lists running runs only: a run leaves its tabs on the first scan that reports it ended, and with nothing running the pane says so. The row above the prompt keeps an ended run for five minutes, and its toast says how it ended; pressing that row (or typing its digit) opens the pane on the ended run, which then stays there beside the running ones until you pick another tab or open the pane with `/fanouts`.

**Clean fan-out spend in your status line.** Claude Code's own cost (`cost.total_cost_usd` in a status line's input) already counts Workflow agents, which run inside the chat's process, but never a clean run: those are separate `claude -p` processes. The fan-out view keeps this chat's total for them (every run folder it has seen, a re-run in the same folder added to the run before it, never going down) and writes it to `<AGENTING_STATE_DIR or ~/.claude>/.agenting-fanout-cost/<session id>.json` as `{"v": 1, "session_id": …, "usd": 1.2345, "runs": 2, "updated_at": …}`, only when the total changes. Nothing is written before a clean run has cost something. A status line command adds it to the figure it shows, for example:

```bash
SID=$(jq -r '.session_id // empty' <<<"$INPUT")
F="${AGENTING_STATE_DIR:-$HOME/.claude}/.agenting-fanout-cost/$SID.json"
FANOUT_USD=$( [[ "$SID" =~ ^[A-Za-z0-9_-]+$ && -f "$F" ]] && jq -r '.usd | numbers' "$F" || echo 0)
jq -r --argjson fanout "${FANOUT_USD:-0}" '((.cost.total_cost_usd // 0) + $fanout)' <<<"$INPUT"
```

One small file per chat that ran a clean fan-out stays in that folder; the plugin deletes none of them.

**Project rules.** A project can keep hand-written routing rules in `agenting/AGENTING.md` at its root: a `## Rules` section (e.g. *"always route the synthesis step to opus/xhigh here"*) and a `## Config` section with one knob, `auto-disposition-default`. Claude reads it in full before the first Workflow of a session; its Rules override the disposition and the routing table. The template is `templates/AGENTING.md`.

## Install

```
/plugin marketplace add furkanzt/claude-agenting
/plugin install agenting@agenting
```

Then verify it actually works:

```
/agenting-check
```

Upgrading from 2.x: see the 3.0.0 entry in [CHANGELOG.md](CHANGELOG.md).

## What ships

| | |
|---|---|
| `evals/` | The measurement harness behind the routing table: real tasks, isolated `claude -p` runs, a pinned judge, a decision bar. Incremental by design: a new model costs only its missing runs. |
| `hooks/workflow-routing-guard.py` | The two-stage gate (`PreToolUse` on `Workflow`). |
| `hooks/agent-routing-guard.py` | The agent guard (`PreToolUse` on `Agent`): denies a start that would take its model or effort by accident. |
| `hooks/workflow-finish-check.py` | The finish check (`UserPromptSubmit`). Silent unless a finished Workflow lost agents or its agents were relayed a mid-turn message. |
| `hooks/workflow-relay-repair.py` | The relay repair (`SubagentStart`). Gives every Workflow agent the turn's typed messages. Silent unless the relay is wrong. |
| `hooks/session-continuity.py` | `SessionStart`: seeds and re-injects mode, disposition and the workflows opt-in; also the `--record` / `--status` CLI. |
| `hooks/cache-tripwire.py` | Reports the tokens re-written after a mid-session model or effort switch, and what that cost. Fires once per switch, never blocks. |
| `skills/agenting/` | `SKILL.md` (where the work runs, routing table, launch procedure, agent guard rules, finish-check response), `reference/delegation.md` (vehicles, teammates), `reference/modes.md`, `reference/evidence.md` (how each routing-table cell was measured), `reference/project-rules.md`, `external-model-options.md`. |
| `templates/AGENTING.md` | The per-project rules file. |
| `agents/` | **22 tiered agent definitions**, every one carrying `model` + `effort`. |
| `commands/` | `/agenting-check`, `/agenting-mode`. |
| `scripts/check-setup.py` | End-to-end health check (55 checks): it *runs* things rather than reading config, including real payloads through the agent guard. |
| `evals/probes/think_first_analysis.py` | The rule checker for the two think-first rows (design-decision, ux-design): applies the pre-registered rules to the stored runs and scores. |
| `evals/probes/architecture_analysis.py` | The rule checker for the architecture round of 2026-11-15: Opus `xhigh` against Sonnet `xhigh` on three design tasks, counted under two judge models. Reads the public run and score files only. |
| `evals/probes/advisor_pairs_analysis.py` | The rule checker for the advisor-pairs test of 2026-11-14 (Opus with a Fable advisor, Sonnet with an Opus advisor, each against Opus alone): applies the pre-registered rules to the stored runs and scores. |
| `evals/probes/ux_blind.py` | The blind UI/UX comparison: builds sanitised pages, pairs them, and applies the pre-registered verdict rules. |
| `evals/probes/code_bench.py` | The tool of the coding experiment of 2026-11-14 (who writes the tests, who writes the code): a model gets file tools in a throwaway copy of a project, the tool runs the tests itself in a macOS sandbox, and the public record holds fixed words and numbers only. macOS only. |
| `evals/probes/code_bench_analysis.py` | The rule checker for that experiment: applies the pre-registered rules to the public record alone. |
| `scripts/quality/check_ux_pages.py` | Loads every built page in headless Chromium inside the sandboxed frame; fails a page that throws or renders nothing. |
| `scripts/measure-tokenomics.py` | Recomputes the main/agent cost split (advisor spend included), spawn tax, and effort distribution from real transcripts; `anatomy` breaks down what a Workflow agent costs to start. Dated per-model price table, list price. |
| `scripts/cleanrun.py` | Runs a fan-out of self-contained tasks as clean `claude -p --restricted` processes instead of Workflow agents: explicit model and effort, a check of the model that answered, process-group kills, a budget cap, resume with re-validation. 63% cheaper per task at list price on one measured pipeline. `plan`, `run`, `status`. |
| `hooks/fanouts/` | The fan-out view, a hooks module (`register.tsx`, `look.ts`, `view.ts`): the band row and the `/fanouts` pane for clean runs. Its state contract is `types/index.d.ts`. |
| `scripts/fanout_scan.py` | The fan-out view's read-only scanner: one JSON snapshot of the clean runs of the chat it runs under (`--all`: of the machine) from `ps` and their run folders. |
| `tests/` | Pipe tests for the stateful hooks and the tokenomics meter; `fanouts.test.tsx` for the fan-out view (run with `scripts/quality/run_plugin_tests.py`). |

### The shipped roster

Address them as `agenting:<name>`: `agentType: 'agenting:researcher'` inside a workflow script, `subagent_type: "agenting:researcher"` for a single `Agent` call. If you still have user-level copies of the same agents from an older install, delete them; every session would list each agent twice.

| Tier | Agents |
|---|---|
| `haiku` / `medium` | `scanner` |
| `sonnet` / `low` | `coder`, `bulk-coder`, `tech-writer`, `git-specialist`, `text-mechanic` |
| `sonnet` / `medium` | `researcher`, `frontend-dev`, `cicd-engineer`, `performance-engineer`, `tester-tdd` |
| `sonnet` / `high` | `coder-ts`, `database-architect`, `ml-developer`, `refactoring-specialist` |
| `opus` / `medium` | `ux-designer` |
| `opus` / `high` | `coordinator`, `swarm-coordinator` |
| `opus` / `xhigh` | `reviewer`, `security-architect`, `system-architect`, `incident-responder` |

> **This roster is one person's opinionated setup.** Delete the ones that don't fit how you work; the gate doesn't depend on any of them. The 2026-10-06 and 2026-10-09 measurements covered the seven routing-table rows only: `scanner` and `text-mechanic` follow their rows, while the architecture, security, incident and orchestration agents are unmeasured and keep their pins.

Two are worth keeping regardless, because they encode a discipline rather than a role:

- **`scanner`** (haiku/medium): counts, lists, measures. Carries a *no silent zeroes* rule: a search returning 0 must be cross-checked and the gap explained, never reported as success.
- **`text-mechanic`** (sonnet/low): mechanical text repair with a hard **output ⊆ input** invariant, and a mandatory closing audit (`words in input but missing from output: 0`) that refuses delivery if it isn't zero.

One carries a measured path: **`bulk-coder`** (sonnet/low) codes against tests that already exist, may not change them, and stops at a pass or after three failed checks. Over eight tasks Sonnet 5.6 at `low` was correct in 29 of 30 runs in 51 seconds each, Haiku 5.5 at `medium` in 28 of 30 in 133 seconds at a third of the cost; `cheapest` runs it on Haiku ([report](evals/results/REPORT-2026-12-22-claude-5-6.md)).

## Where the work runs

The main chat is the **decider**. What it reads stays in its context and is re-read every turn, at the session's own tier, usually the most expensive one. So bulk work leaves the chat, and the chat keeps the decisions.

- **Stays in the main chat:** a quick fix, rapid prototyping, a dependent chain, a debugging session, one long command.
- **Leaves** only when it can be briefed in one message, only the result is needed, and it is big: about 5 similar items, about 10 files or 20k tokens of reading, or 2 independent parts. Time alone never decides.
- In `auto` mode the model starts off-chat work without asking; in `manual` mode it proposes and waits.
- **Workers work alone.** The `advisor` tool belongs to the main chat (and the one design agent); every worker is told not to call it. See "Recommended settings".

Four vehicles, cheapest first:

| Vehicle | Fits when |
|---|---|
| One agent | One question or piece of work; only its summary returns |
| Clean run | Many similar, self-contained, read-only items with output checkable in code |
| Workflow | Many items or stages that need tools or the web, or a stage that depends on an earlier one |
| Teammates | 3 to 5 long-running workers that must talk to each other or be steered |

Teammates are Claude Code agent teams: experimental, off until `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, and the most expensive vehicle (each is a full session that keeps its context). Start each one from an `agenting:` agent, because its effort comes only from an agent file, and shut it down when its part is done.

The thresholds and the vehicle order are the owner's judgment rules from 2026-11-13, not measurements. The teammate effort rule is measured (see Verified facts). Examples, costs and what was not measured: [`skills/agenting/reference/delegation.md`](skills/agenting/reference/delegation.md).

## Choosing a tier

Two questions settle almost every case:

1. **Is the answer *present*, or must it be *constructed*?** Present in one span → cheap. Assembled from distant or unstated pieces → expensive.
2. **What does a confident wrong answer cost?** Noticed immediately → cheap. Silently poisons downstream work → expensive.

| Task shape | Model | Effort |
|---|---|---|
| List files, count pages, collect output | `haiku` | `medium` |
| Mechanical text cleanup (output ⊆ input) | `sonnet` | `low` |
| Read code/prose and report what it does | `haiku` | `medium` |
| Turn prose into rules; classify; judge | `sonnet` | `medium` |
| Synthesize across a document or many files | `sonnet` | `medium` |
| Decide under a "don't guess" constraint, answers can be looked up | `haiku` | `xhigh` |
| Decide under a "don't guess" constraint, answers must be deduced | `opus` | `medium` |
| Adversarially verify a finding | `sonnet` | `medium` |
| Plan a build and write its tests | `opus` | `low` |
| Bulk coding against tests that exist | `sonnet` | `low` |
| Review a build before it is called done | `sonnet` | `low` (small change), `high` (large) |

Since 2026-12-22 the `opus` and `sonnet` aliases run Opus 5.6 and Sonnet 5.6. A round on both at every effort level moved verify from Sonnet `high` and synthesis from Opus `medium` to Sonnet `medium`, and review from Opus `medium` to Sonnet (`low` for a small change, `high` for a large one). Don't-guess work whose answers must be deduced moved from Haiku `xhigh` to Opus `medium`. Bulk coding moved from Haiku `medium` to Sonnet `low` in `balanced` and `fast`, the owner's choice: 2.6 times as fast at 3.5 times the cost, about as often correct ([report](evals/results/REPORT-2026-12-22-claude-5-6.md)).

The first cells were measured on 2026-10-06 (Sonnet 5.5, Opus 5.5, Fable 5.1, Haiku 4.5), not just assumed. Three changed: cleanup moved to Sonnet `low` because Haiku failed it, and don't-guess and verify moved from Opus to Sonnet because Sonnet made no more errors (and no hallucinations) over 102 and 96 measured items. Synthesis stayed on Opus then, because Sonnet 5.5 found fewer real issues. A job you call "critical" gets Opus on don't-guess and verify, and on synthesis Sonnet `xhigh` since 2026-12-22, Opus before (until 3.6.0 that was a third disposition, `quality`).

They were re-measured on 2026-10-09 when Haiku 5.5 shipped, and the `haiku` alias moved to it. Haiku 5.5 honours `effort` (4.5 did not) and costs $0.10/$0.50 per MTok, so it took two rows: list/count (`haiku`/`medium`: exact in 36 of 36 runs; the old `low` pin 30 of 36) and read-and-report (`haiku`/`medium`, 9 of 9 at about 5% of Sonnet's cost, on exact-answer lookups). Don't-guess did not use it at first: Haiku 5.5 `high` looked as safe as Sonnet on the first items, but a pre-registered round on 120 fresh near-miss items (2026-10-10) gave it 11 hallucinated item-runs of 720 against Sonnet's 10 and Opus's 0 of 360. A second pre-registered round on 120 fresh items (2026-10-11) found Sonnet and Opus both clean (0 of 720 each) and Haiku `xhigh` at 1 of 720, so neither rule for changing the row passed. Cleanup, classify, verify and synthesis stayed where they were: at three runs the harness would have moved most of them, and longer runs showed the cheaper cell failing. See [`evals/`](evals/README.md), which also keeps the evidence so that when a new model ships only the missing runs are paid for.

On 2026-11-15 four things changed, each in its own report:

- **Don't-guess moved to Haiku 5.5 at `xhigh`**, in every mode. Pooled over 84 runs on eleven tasks it invented 6 answers in 1,848 unanswerable items against Sonnet `xhigh`'s 10, at a tenth of the cost. It missed 2 of 1,056 answerable items (Sonnet none) and is slower. This is the owner's overrule of the rule of 2026-10-11, on the pooled count ([report](evals/results/REPORT-2026-11-15-fast-column.md)). A job you call "critical" still gets Opus `xhigh`.
- **Three rows for building software.** A coding experiment on six real changes ([report](evals/results/REPORT-2026-11-15-coding.md)) found that with tests in place Haiku 5.5 at `medium` codes correctly at about 3 cents a task (24 of 24 runs; Sonnet `low` 16 cents, Opus `high` 71 cents), and that the tests are where the money goes ($0.48 a suite from Sonnet `high`, $1.21 from Opus `high`). So a stronger model plans and writes the tests, `bulk-coder` codes against them, and a reviewer reads the result. The pre-registered rule named Opus `high` as the test writer; `fast` and `cheapest` take Sonnet `high` by the owner's overrule, and the report says why the data cannot rank the two.
- **A third mode, `cheapest`**, below `fast`: the cheapest cell that passes the owner's bar on every row. It runs classify, verify and review on Haiku `xhigh`, and `reference/modes.md` lists what each of those gives up.
- **The architecture decision moved to Sonnet 5.5 at `xhigh`**, in `cheapest`, `fast` and `balanced`. Over three real decisions and 30 runs a model, Sonnet `xhigh` failed 7 runs and Opus `xhigh` 10, counted the same by two judge models, at $1.11 a run against $2.32 ([report](evals/results/REPORT-2026-11-15-architecture.md)). The rules were written before the runs. All 17 fails are on one task, so the round shows that Sonnet was not worse, not that it is better, and neither model was reliable alone on that task (Opus passed 2 runs of 12, Sonnet 5). A job you call "critical" still gets Opus `xhigh`, and the UI/UX design row stayed Opus `xhigh` in that round.

On 2026-12-16 and 2026-12-17 eight rows were re-checked against Opus `low` and `medium` (UI/UX design against `medium` only), this time counting time as well as cost ([report](evals/results/REPORT-2026-12-16-balanced-recheck.md)):

- **Synthesis and UI/UX design moved to Opus `medium`**, in every mode. Synthesis: 9 of 9 runs on three tasks passed; on the one task where both ran, it cost 43% less and took 77% less time than `xhigh` (a "critical" one uses Sonnet `xhigh` since 2026-12-22). UI/UX: the owner, blind, preferred its page in 13 of 24 pairs, at 31% less cost and 40% less time a page. A UI/UX design you call "critical" still gets Opus `xhigh`.
- **Review moved to Opus `medium`** in `balanced`, the owner's exception: it passed 15 of 15 runs and costs about 3 cents more a review; Sonnet `high` failed 1 of 9.
- **Cleanup, classify, verify and architecture kept their Sonnet cells.** On the first three Opus cost 61% to 139% more. On architecture Opus `medium` failed 2 of 6 confirmation runs.
- **Plan and tests moved to Opus `low`** in `balanced`: as many usable suites as `high` (10 of 12 each) at 43% of the cost and a third of the time. Its tests caught 99.7% of 117 small planted bugs against 99.3% for `high`, and Haiku coded correctly against them in 20 of 20 runs, as with `high`'s. A job you call "critical" still gets Opus `high`.

## Deliberate inheritance

Sometimes an agent genuinely should take the session's tier. Mark it, and the gate skips it while the intent stays visible in the script:

```javascript
// routing: inherit
await agent("wants whatever the session is on", { schema: S })
```

## How enforcement works

**Parsing.** The guard reads the inline `script` (or the file at `scriptPath`), blanks out comments, string bodies, template text and regex literals while preserving offsets, then finds `agent(` calls by balanced parentheses. The code inside a template's `${...}` is read as code, so a call written there is checked; `agent?.(` counts as a call. A script that mentions `agent` and that the guard cannot read to the end (a string that runs past its line, a template literal, `${` or comment that never closes, an `agent(` whose parentheses never close) is denied at Stage 1 as unreadable, since whatever follows would go unchecked. A template literal that closes with a name, number, quote or (after a template that is no tag's) a backtick right after it on the same line is denied at Stage 1 too, as a stray backtick: a backtick inside the template text (Markdown around a word, as in a prompt that names `` `field` ``) ended it early and the Workflow tool would refuse the script. Write a backslash before that backtick, or use double quotes. The check is narrow on purpose: a stray pair whose text starts with an operator, `.`, `/` or `-` still parses, so it is not caught, and a line end or a comment between the template and the name makes the guard read no further. A key's *presence* is checked on the blanked text, so `"model: opus"` inside a prompt is not routing; its *value* is read from the raw text. Only the options object's own keys count, quoted (`'model':`) and shorthand (`{model, effort}`) included. A key whose whole value is the literal `undefined` or `null` is no routing (`[model is undefined]`). A value read from an item (`effort: lens.effort`) is checked item by item when the items are a `const` array literal the call iterates (`map`, `forEach` or `flatMap` with an `(item)` or `(item, index)` callback, the first stage of `pipeline` with `(item)`, `for...of`) and nothing in the script can change them: the list appears only in its declaration, as the list a loop iterates, or as `.length`; every use of a loop variable over it is a property read that assigns nothing; the literal is not chained (`[...].map(...)`) and has no spread element or hole; its items hold only plain keys; and the call's options spread nothing. Then an item without a model or effort is named (`[no effort in LENSES[2]]`) and the plan shows the items' tiers (`haiku|opus/low|xhigh`). Any other variable value counts on presence alone: the guard cannot know what it holds at run time, and the plan shows `?`. Routing inside a spread (`...lens.route`) or an options variable is invisible to it; when routing is missing, the cause names the spread (`[no model, no effort; the guard cannot read ...lens.route]`) and the denial shows the explicit-keys form. `// routing: inherit` in a comment on the call's line or the line above marks deliberate inheritance; the same words in a string do not.

**Agent guard.** `hooks/agent-routing-guard.py` reads the `Agent` payload. It looks up the agent file (this plugin's `agenting:<name>`, the plugin cache, the project, then the user directory) and checks that the call or the file sets both fields. Two built-in types bring their own model (`claude-code-guide` on Haiku, `statusline-setup` on Sonnet) and are asked for an effort only. The built-in web reader (`web-fetch`) passes with nothing set and needs no work-alone sentence: it runs on Haiku 5.5 at `medium` by itself. A teammate whose call effort differs from its file's passes with a note. The check that every `agents/*.md` pins both fields is what makes the `agenting:` exemption sound. While the session has an advisor, it also denies a start that is not a fork and not an `agenting:` agent unless its prompt carries the work-alone sentence or a line `advisor: allowed`.

**Stage 1** denies when any call lacks `model`/`agentType` or lacks `effort`. It is never bypassed, in any mode.

**Stage 2** builds a plan signature from the (model, effort) counts and denies until that signature's hash is approved for this `session_id`. The deny message prints the approve command with the guard's own path: `python3 "<guard>" --approve <hash> --session <id>`. Approvals live in `.routing-approvals.json`.

**Advisor rule.** Only while the session has an advisor (the environment variable `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` is not truthy and an `advisorModel` is set in the project's `.claude/settings.local.json`, `.claude/settings.json` or `~/.claude/settings.json`), the guard denies a script when at least one `agent()` call is neither typed `agenting:` nor marked `// advisor: allowed` and the script carries the work-alone sentence nowhere. The denial prints a line to paste, `const ALONE = "..."`, to append to every worker prompt.

**Relay repair.** Claude Code relays to each Workflow agent only the newest human message of the chat, and says it wins over the task. If you type a side message while a turn runs, it replaces the turn's first request for every agent, and agents may refuse the work. A read-only scan of one Mac's Workflow transcripts (2026-10-29 to 2026-11-19, Claude Code 2.1.304 to 2.1.328) found 26 of 151 runs that relayed a request had relayed a mid-turn message; in 2 of them, agents refused. `hooks/workflow-relay-repair.py` (`SubagentStart`) adds the messages you typed in the turn. It takes only messages with origin human, indents them, cuts each at 4000 characters (the newest ten mid-turn messages at most), and stays silent when the relay is already right. The hook cannot tell a Workflow agent from an `Agent`-tool agent when it starts, so both get it, and an agent started late in a long run can get it after its relay was already right; the wording is conditional, so it stays true. Live test, 2026-11-20: without the hook 9 of 12 agents refused; with it, 0 of 6. Known limit: the chat transcript is an ordinary file, so a process that can write it could plant a fake line. After a run, the finish check reports a line such as `Relay repair: added to R of N agents. Results that read as refusals: K.` A running chat needs `/reload-plugins` (or a restart) before a plugin update reaches it.

**Clean-run warning.** Once Stage 1 passes, the guard counts the `agent()` call sites that have no `agentType` key and run once per item: inside a `map`, `forEach` or `flatMap` callback (any receiver), a `pipeline` stage after the items, the function of `Array.from`, or the body of a `for` or `while` loop. A call marked `// routing: inherit` counts too; any `agentType` key, whatever its value, makes a site silent (web stages use `general-purpose`), and so does a literal list of separate calls. When the count is not zero, a short factual paragraph ("Clean-run check: …") names it, the four conditions for a clean run through `scripts/cleanrun.py` and the "Clean run or Workflow?" step of the skill's Procedure. It never blocks and never changes the plan signature or hash. In manual mode, or with no recorded mode, it is appended to the Stage 2 denial, the one channel the model reads before the launch. In auto mode it is appended to the `systemMessage` (shown to the user only) and also sent as `hookSpecificOutput.additionalContext` with only `hookEventName` beside it, which reaches the model with the Workflow's launch result. An already approved plan and every Stage 1 denial carry no warning, and if the check itself fails, the hook answers as it would without it. A call made in a helper defined outside the loop is not seen. The check's work is linear in the script's length plus the length of the calls it parses, and it is skipped when either passes 1,000,000 characters (nested calls overlap, so their summed length grows with depth times length): its own cost stays bounded, so it does not push the hook toward its 10 s timeout (a hook that times out lets the Workflow launch with no Stage 2 denial).

**Auto mode.** The guard reads this session's recorded mode from `.agenting-session-state.json`, the file `session-continuity.py` writes. Only an explicit `"auto"` drops Stage 2, and it does so with a `systemMessage` and no `permissionDecision`, never `"allow"`; without a clean-run warning (above) the output is the bare `systemMessage`, with no `hookSpecificOutput`. An allow would override your own Claude Code permission settings for the `Workflow` tool, which is not this plugin's decision to make. A missing file, a legacy 2.x mode or anything unreadable keeps the approval requirement, so an install where the continuity hook isn't wired up degrades to asking, not to a bypass nobody configured.

A missing *entry* gets one more look. A resumed or forked chat gets a new `session_id` and its SessionStart hook may not run again, so nothing is ever recorded under the new id. The chat's transcript still holds the `[agenting] mode=… (session <id>)` line the model was given, so the guard reads the hook payload's `transcript_path`, takes the last such line from a SessionStart hook attachment (text that merely quotes it does not count), and uses that id's recorded mode, or the mode printed in the line if that entry has been evicted. It only follows an id found in this chat's own transcript, never "any auto session", and a transcript with no such line still asks.

**Session state.** Keyed on `session_id`, which Claude Code keeps across compaction of the same conversation (verified: three compaction events over ~9 hours shared one id). Resume is assumed to keep the id too, by Claude Code's design; not independently verified here, and a wrong assumption would cost a fresh default, not silent data loss. `/clear` is treated as a new continuum even if the id were reused. The state lives at a fixed user-level path rather than next to the scripts because the installed plugin sits in a versioned cache directory that changes on every update (the cache tripwire's state too, since 3.3.2).

**Finish check.** The hook parses the journal path from the notification's `<diagnostics>Per-agent results: …` line, then compares `started` and `result` records. An agent counts as missing only when neither its `agentId` nor its `key` has a result: the key is the (prompt, opts) cache key, and when the runtime restarts an interrupted agent it logs a second `started` line with the same key and a new `agentId`. A real run with 23 `started` and 18 `result` lines turned out to be complete for exactly this reason (five interrupted attempts, each restarted and returned); counting agentIds alone would have flagged it. It is silent on any error.

**State directory.** Both state files live in `~/.claude/` unless `AGENTING_STATE_DIR` points elsewhere. The tests use that variable so they never touch your real state.

## Tests

```
python3 -m pytest tests          # or, without pytest:
python3 -m unittest discover -s tests
```

1,254 tests; the whole suite takes about 6 minutes (the 160 tests of the coding experiment's tool make real sandboxed test runs and take about 3 of them; they are skipped where macOS `sandbox-exec` or node is missing). `pytest.ini` limits a bare `pytest` to `tests/`, so it never walks into `evals/` (a test runner once left `.pyc` files in a gitignored task's material and silently changed its hash; `evalkit.py selfcheck` now reports such caches).

The fan-out view's hooks module has its own tests, run by Claude Code's plugin test kit (no model is called): `python3 scripts/quality/run_plugin_tests.py`.

Every test pipes JSON into a hook exactly as Claude Code does, with `AGENTING_STATE_DIR` set to a temporary directory. Covered: session-continuity (seeding, record/status, the workflows opt-in across compaction, legacy state, the one-line message), the routing guard (Stage 1, `agenting:<name>` agent types, manual approval round-trip, the auto-mode system message), the agent guard (`test_agent_guard.py`), the eval rule checker (`test_think_first_analysis.py`), the blind-comparison tool (`test_ux_blind.py`), the pytest config (`test_pytest_config.py`), the doc invariants that tie the skill's text to the hooks (`test_skill_docs.py`), and the finish check against three journal fixtures in `tests/fixtures/`. `scripts/check-setup.py` also honours `AGENTING_STATE_DIR`.

## Recommended settings

**Prompt cache TTL: leave `ENABLE_PROMPT_CACHING_1H` unset.**
Claude Code picks a cache TTL per request, in two buckets: the main
conversation, and everything else (subagents, Workflow agents, teammates,
compaction). On a subscription the default already fits: the main conversation
gets 1 hour while inside the plan's included usage and drops to 5 minutes once
usage credits are billed; everything else gets 5 minutes. A 1-hour cache
**write** costs 2x the base input price, a 5-minute write 1.25x, and a read
costs a small fraction either way.

`ENABLE_PROMPT_CACHING_1H=1` asks for 1 hour on **both** buckets, so every
Workflow agent and subagent pays the 2x write too. Those agents run turn after
turn, the 5-minute TTL never lapses between their calls, and the premium buys
nothing. To choose a TTL, set the bucket you mean (Claude Code v2.1.242 or
later):

```json
{ "promptCacheTtl": "1h" }
```

- **5–60 minute gaps between turns** (reading, thinking, back-and-forth with
  a human), on an API key or on paid credits: set `promptCacheTtl` to `"1h"`.
  It covers the main conversation only.
- **Uninterrupted automation** (a workflow running turn after turn): leave
  `subagentPromptCacheTtl` unset. Five minutes is already the default there.

**Agent teams (teammates), off by default.** Add the variable under `"env"` in `~/.claude/settings.json`; the `[agenting]` line then reads `teammates=on`:

```json
{ "env": { "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1" } }
```

Teammates are experimental and use more tokens than subagents; see "Where the work runs".

**Workers work alone; the advisor is for the decider.** The advisor is a server-side tool that a session gets from `advisorModel`, `/advisor` or `--advisor`. Claude Code's docs say subagents inherit it and that there is no setting to cap its calls. Each call re-reads the agent's whole conversation, uncached, at the advisor model's price. Measured on 2026-11-13: in one 11-agent Workflow the advisor (Fable 5.2) was called 19 times, all by the 8 Opus agents, and was $23.94 of $58.01 at list price. In a test of 19 reviewer agents under a session whose advisor was Fable 5.2, 8 of 8 Opus `high` agents without a sentence called it once each, 0 of 8 called it with the sentence "Work alone. The `advisor` tool belongs to the lead that started you, so do not call it...", and 0 of 3 Sonnet `medium` agents called it. A call cost $0.60 on average; an Opus agent's own work cost $0.33. One task, at most 5 agents per arm. The plugin therefore puts the sentence in every `agenting:` agent file except `system-architect` (the design agent) and in every worker prompt it checks, so the routing table holds with or without an advisor. Two setups:

- **Advisor for the main chat, workers told to work alone.** Keep `advisorModel` in your settings. The `[agenting]` line shows `advisor=<model>`, and the Workflow guard and the Agent guard deny a worker start that lacks the sentence. A call that should reach the advisor is marked `// advisor: allowed` in a Workflow script, or `advisor: allowed` in an `Agent` prompt.
- **Advisor fully off.** Set `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` to `1` under `"env"` in your settings. The line shows `advisor=off` and both guards step aside. There is no per-agent switch, and a permissions deny rule and `--disallowedTools` did not stop the call in single probes. A session started with `--advisor` is not seen by the hooks.

```json
{ "env": { "CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1" } }
```

Evidence and limits: [`skills/agenting/reference/delegation.md`](skills/agenting/reference/delegation.md). `scripts/measure-tokenomics.py` recomputes the advisor share from your own transcripts.

**The cache-cost tripwire** (`hooks/cache-tripwire.py`) reports the tokens that
were re-written after a model or effort change mid-session, and what that cost.
A model switch always re-writes the whole chat. An effort change keeps the cache
on Fable 5.1 and later, Opus 5.5, Sonnet 5.5 and Haiku 5.5 with a subscription
or an API key (Claude Code's docs, read 2026-11-15), so the number it prints is
then small. The habit it backs: *pick the model at session start, switch it at
boundaries, not mid-task.* It fires once per switch (state tracked per session)
and never blocks a prompt.

**Per-project delegate-rule template.** Once a codebase has files/reads that
routinely run large (generated docs, extracted corpora, long logs), name the
threshold explicitly in that project's `CLAUDE.md` rather than leaving it to
judgment call each time:

```markdown
## Delegate large reads

Reads expected to exceed ~20k tokens (e.g. `docs/**/extracted/*.txt`) must
not be `Read` directly into the main session — delegate to a one-shot agent
that returns line-referenced findings instead. Targeted short reads (a
specific offset/limit, a known section) stay allowed in the main session.
```

Adjust the threshold and the glob to the project; the point is a named,
written rule instead of a per-session guess about what's "too big."

## History

**2026-11-13: the agent guard, where the work runs, and the think-first rules.** Until then only Workflow `agent()` calls were checked. In the owner's last 21 days, 87 of 165 `Agent` starts carried no model, no effort or neither, and ran on whatever the chat was on; a probe also showed that a named teammate ignores an effort written on its call. So single `Agent` starts got a guard, the skill gained a "Where the work runs" section (when work leaves the main chat, which of four vehicles carries it, how a teammate gets a tier), the session line gained `teammates=on|off` and a standing Workflows default, and three price figures were corrected. The eval harness gained Fable 5.2 cells, a second judge, a rule that an API error does not use up a run's retries, and two tools for the pre-registered think-first rows (design decisions, UI/UX design passes). Those rules were committed before any task or model output existed. The results ([`evals/results/REPORT-2026-11-13.md`](evals/results/REPORT-2026-11-13.md)): Fable 5.2 took neither row. On the harder of two architecture decisions it passed 0 of 9 runs, Opus `xhigh` 2 of 6 and Sonnet `xhigh` 1 of 3; in 12 blind pairs the owner preferred the page built from Opus's design to the one from Fable's 8 times; and a design pass by Fable 5.2 before a UI prototype was preferred to no design pass in 9 of 12 pairs, one short of the bar, so a design pass is on request and not a default. Both rows were `opus`/`xhigh` (the architecture row moved to Sonnet `xhigh` on 2026-11-15, above). The skill gained a "Think first?" step (the owner's procedure; the round measured only which model takes it) and the roster a `ux-designer`. The same day a test showed that every agent of a session with an advisor can call it (8 of 8 Opus reviewers did, at $0.60 a call against $0.33 for the agent's own work), and the owner ruled that workers work alone: agent files and prompts carry one sentence, the session line shows `advisor=off` or `advisor=<model>`, and both guards check for the sentence while the session has an advisor.

**Why the finish check became a hook.** On 2026-08-06/07 three workflows each
reported a coherent-looking summary after completing, built by
`.filter(Boolean)` over whatever *did* return. One run's headline numbers
("6 DÜZELTİLECEK, 12 EDİTÖRE SORULACAK") looked like a finished audit; it was
built from 38 of 122 agents, the other 84 having died mid-run. It was caught
only because the user asked. Version 1.1.0 added a checklist to the skill;
because nothing forced the skill to be re-read at completion time, 3.0.0 moved
the check into a hook.

**Disposition is never asked about: two rejected drafts.** The first draft
asked for a disposition at every SessionStart, in every project, including ones
that never run a Workflow: far too eager. The second asked lazily, once, right
before auto's first self-decided plan: better targeted, still an ask. The
owner's answer was simpler than either: default to `balanced` and stay there.
`balanced` already picks cheap or expensive per task, so there is usually
nothing to ask. A drift tracker ("you keep picking opus, switch to quality?")
was floated and rejected too: if the work needs opus, `balanced` choosing opus
is the mechanism working. *"If it works, it works."*

**Per-project memory became a rules file.** In 2.x the plugin logged every
resolved routing plan per project and promoted repeated answers into
precedents automatically. 3.0.0 replaced that with the hand-written
`agenting/AGENTING.md` described above.

**The auto-mode drop is not an allow.** In 2.1.0 the Stage-2 bypass was first
implemented as `permissionDecision: "allow"`; a review caught that this would
override the user's own permission settings for `Workflow`, and it shipped as a
bare `systemMessage` instead.

## Verified facts (measured 2026-08-10, corrected 2026-10-07)

Measured from three weeks of transcripts. `scripts/measure-tokenomics.py`
recomputes them from whatever transcripts exist now. Figures are as of the
measurement date.

The 2026-08-10 figures are kept as history. They were computed with the script's
old price table (Opus $5/$25 and Sonnet $3/$15 per MTok, flat cache multipliers)
and without advisor spend. The script now prices from a dated per-model table;
lines that later measurement contradicts say "corrected" and point to the
2026-10-07 block at the end of this section. Every dollar is a list price from
one install's transcripts; the effect on a subscription's usage window was not
measured.

- **Dedup method:** in transcript JSONL, a line is NOT one API call. Take the
  LAST line per `message.id` (duplication factor: main session 2.06x, agents
  2.42x).
- Total shadow cost **$2,439** (main $992 / agents $1,447) at list price; under
  a subscription this is a consumption indicator, not a bill.
- Main session: 4,917 calls, avg context **407k**, ~74% of cost is cache-read.
- Agents: 17,454 calls, ~1,700 agents, avg context **60k**, $0.083/call.
- **Spawn tax** (first call's cache-write): median 17k ≈ **$0.11**; three-week
  total ~$190. Delegation break-even: **~2-3 turns**. An agent pays for itself
  by keeping context OUT of the main session; one or two calls of legwork
  don't justify a spawn. *Corrected 2026-10-07:* these are 2026-08-10 figures
  from the old price table, and the dollar basis changed too: the old figure priced
  the whole first call, the new one prices only the cache write at the write rates.
  The first-call write is now measured at a median of about 30k tokens (below), and
  the break-even was derived from the 17k figure and has not been re-derived.
- **Cache key includes model+effort:** a mid-session switch rewrites the whole
  prefix (see `cache-tripwire.py`'s docstring for the measured case). At the
  time, Claude Code showed a confirmation dialog for effort changes; model
  changes were silent. Update 2026-10-05: Claude Code's docs now say that on
  Opus 5.5, Sonnet 5.5 and Fable 5.1 an effort change no longer invalidates the
  cache (not on Bedrock, Google Cloud, HIPAA, or with experimental betas off);
  a model switch still does. Whether that holds for subagent and Workflow
  requests is not documented, so re-measure with `cache-tripwire.py` before
  relying on it.
- Under subscription, the main session gets a 1-hour cache TTL; once usage
  credits are billed it drops to 5 minutes, the cheaper write rate.
  `promptCacheTtl: "1h"` keeps the hour for the main conversation only
  (`ENABLE_PROMPT_CACHING_1H` would also put every agent on 1-hour writes).
  *Corrected 2026-10-07:* A subagent does not simply "start cold with a
  5-minute TTL". In one install's transcripts 98% of agent cache-write tokens
  were 1-hour writes (that install had `ENABLE_PROMPT_CACHING_1H=1` set, which
  is what put agents on 1-hour writes; without it they get 5 minutes), and agents after the first of their workflow typically
  read a shared prefix of about 19k tokens (medians) while still writing 30-34k
  fresh.
- Same-type agent fan-out opened simultaneously is all cold; staggered by a
  few seconds, later ones ride the first one's system-prompt cache.
  *Corrected 2026-10-07:* this is by start order, not a controlled stagger test.
  Agents started after the first in a workflow read about 19k tokens of a shared
  prefix, so they do ride part of the first one's cache, and still wrote most of
  their start-up fresh. Medians of fresh cache-write on the first call: first
  agent 40k tokens, agents 2 and 3 about 34k, agent 4 onward about 30k.
- Effort distribution (cut at the skill's birth, 2026-08-06T22:31): subagent
  `max` 57% → **1%**, `high` 15% → **57%**.
- Limits: the **Opus limit was never hit**; the binding constraint is the
  shared session limit (one incident, 2026-08-06 13:54, pre-skill fan-out).
  Switching models does not restore the shared limit.
- Price ratio, dated 2026-10-05: Sonnet 5.5 is $2/$10 and Opus 5.5 is $4/$20 per
  MTok, so Opus is 2x per token. Sonnet 5's introductory $2/$10 became the
  permanent price (the planned rise to $3/$15 on 2026-09-01 did not happen).
  Per-token ratios mislead because effort changes how many tokens a model uses;
  `evals/` compares measured cost per run instead. Re-check pricing before
  relying on this.
- Vector DB decision: **no** for audit work (comprehensiveness can't be
  established via similarity search, and the bill is already re-read-weighted);
  for kazanım (learning-outcome) mapping, a ready ~100-200 record JSON table is
  enough.

### Launch anatomy, 2026-10-07 (one install's transcripts, 21 days, list price)

Regenerate with `python3 scripts/measure-tokenomics.py anatomy` (per-agent launch
cost, aggregates only) and `python3 scripts/measure-tokenomics.py` (the overview).
These are one install's numbers: 176 Workflows, 2,465 agents (2,353 generic, 112
typed), 38,246 calls. Tags: **measured** is a count or median from the script;
**observed** is a pattern in those numbers that is confounded, not a controlled
comparison. Every dollar is a list price; the usage-window effect was not measured.
Workflow-agent figures come from `anatomy`; the spawn tax, the dollar totals and the
distinct-agent count come from the overview, which scans every agent transcript
(Workflow and Agent-tool subagents), so the two agent counts differ.

- **Measured, cache TTL:** 98% of agent and 100% of main-session cache-write
  tokens were 1-hour writes. The install had `ENABLE_PROMPT_CACHING_1H=1` set,
  which explains the agent figure; without it agents get 5 minutes, and 1 hour
  for the main session is the subscription default.
- **Measured, what a generic agent starts with:** a first-call context median of
  about 43-45k tokens on Sonnet 5.5 at high and Opus 5.5 at high and xhigh, of
  which about 25-27k is written to cache fresh and about 17-19k is read. Sonnet 5.5
  at xhigh is the low outlier (36k of context, 17k fresh); across all generic
  groups the median ranges from 36k to 64k.
  The overview's spawn tax is a median first-call write of 30,608 tokens (about
  $0.22 per spawn at the write rates; about $616 over 2,563 agents, 11% of the
  $5,460 agent spend in the window). That is the first call only: a whole agent
  writes more as it works.
- **Measured, by start order in a workflow:** the first agent started wrote a
  median of 40k tokens fresh (cache-read median 0); agents 2 and 3 wrote 34k and
  read about 19k; agent 4 onward wrote 30k and read about 19k.
- **Observed, typed agents that start without a skill listing start smaller:**
  their first-call context median was 15-16k tokens on Sonnet 5.5 and 14.5k
  (xhigh) to 28.6k (high) on Opus 5.5, against 36-45k for generic agents on the
  same models. Typed agents that did carry a skill listing started at about 37k.
  Confounded: different tasks, sessions and tool sets. The plugin's own agents all
  restrict their tools, and a restricted tool list may be why they carry no
  listing; that is a hypothesis, not something the script measures. A controlled
  test is pending.
- **Measured, the advisor is billed on top:** in this window advisor iterations
  were $1,639 of $8,136 total (20%) over 1,253 advisor calls, priced at the advisor
  model's own rates (overview). The old meter left them out because top-level usage
  does not include them (checked by hand on a sample of records, not counted by the
  script). **Inferred, a floor:** `usage.iterations` is present on only 32% of
  Workflow-agent calls (anatomy), and a missing field may mean either "no advisor
  call" or "not recorded".

### Agent starts and teammates, 2026-11-13 (Claude Code 2.1.323)

One sample per row unless stated. The recorded effort field of each agent's transcript is the evidence.

| Start | Effort asked on the call | Effort it ran at |
|---|---|---|
| Named, no agent file, `model: haiku` | `xhigh` | `medium` (the settings default for that model) |
| Named, no agent file, `model: haiku` | `low` | `medium` |
| Unnamed, `model: haiku` | `xhigh` | `xhigh` |
| Unnamed, `model: haiku` | `low` | `low` |
| Named, from `agenting:coder` (file: `sonnet`/`low`) | none | `low` |
| Named, from `agenting:coder` (file: `sonnet`/`low`) | `xhigh` | `low` |
| Unnamed, from `agenting:coder`, `model: haiku` (2026-11-15, Claude Code 2.1.325, 5 starts) | `medium` | `medium`, on Haiku 5.5 |

- **Measured, a teammate's effort:** it comes only from an agent file; an effort written on its call was ignored. The model is taken from the call. Split-pane teammates were not probed.
- **Measured, built-in types started with no model from a Fable 5.2 `xhigh` chat:** `Explore` ran on Opus 5.5 at `xhigh`, `Plan` on Fable 5.2 at `xhigh`, `claude-code-guide` on Haiku 5.5 at `medium`, `statusline-setup` on Sonnet 5.5 at `medium`.
- **Measured, Workflow `agent()` calls:** 9 of 9 probes ran at the model and effort they named, including an `effort` that overrode a typed agent's file.
- **Measured, replay of the guard:** 165 real `Agent` starts from the last 21 days: 78 pass, 87 denied (43 named teammates with no agent file, 21 with a model but no effort, 23 with no model).
- **Price corrections**, checked on Anthropic's pricing page on 2026-11-13: Fable 5.2 is $8 / $40 per MTok with $0.20 cache reads (the tripwire had priced it at $10, and the meter had no row for it); Sonnet 5.5 cache reads are $0.10 per MTok (the meter had $0.20, which doubled every Sonnet session's cache-read cost).

## Why the health check runs things instead of reading config

On the machine this was built for, four separate things were found configured-but-dead in a single afternoon:

- a CLI's `status` command printed a healthy cached record while its auth had been dead 99 days
- a regex returned **0** matches on the largest file in a corpus and reported success; it was the right pattern for five of six files and the wrong one for the sixth
- a live hook imported a module that had been deleted, throwing on every invocation
- a second-vendor CLI was installed with model configs but no auth, and its agents silently fell back to a paid model

Every one of them looked correct in the config file.

**Configured ≠ working. Only an end-to-end call proves anything.** So `check-setup.py` feeds the guard a real unrouted script and asserts it blocks; it executes the hook rather than checking it's listed.

## License

MIT, see [LICENSE](LICENSE).
