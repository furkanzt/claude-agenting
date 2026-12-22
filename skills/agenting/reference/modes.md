# Session settings: mode, disposition, workflows opt-in

All three belong to one chat continuum. They are keyed on `session_id`, which
survives compaction; a new conversation or `/clear` starts from the defaults
(`auto`; `balanced`, or the plan's disposition, below; and the workflows opt-in
the standing default names, else not opted in). On every SessionStart the hook
prints them in one `[agenting]` line together with the recorder path and the
session id. The same line carries `teammates=on|off`, the advisor and, when it
can be read, `plan=Pro|Max`: facts read from the environment and the settings
files, not values this plugin records.

## Recording a change

Record a change the moment the user makes it. An unrecorded change reverts at
the next compaction.

```
python3 "<recorder path from the [agenting] line>" --record --session <id> \
    [--mode auto|manual] [--disposition cheapest|fast|balanced] [--workflows on|off]
```

`--status --session <id>` prints the recorded values. Use the recorder path the
`[agenting]` line prints: `${CLAUDE_PLUGIN_ROOT}` is not expanded inside a Bash
command you type yourself.

## Mode: auto | manual

| Mode | Who resolves the routing plan | What the guard does at Stage 2 | Work that fits "off the main chat" |
|---|---|---|---|
| `auto` (default) | You, from the table, disposition and project Rules | Steps aside with a system message. It never emits an allow, so the user's own permission settings for Workflow still apply. | Start it without asking; say in one line what runs where and on which tier |
| `manual` | The user, via AskUserQuestion | Denies until the approve command it printed has been run | Propose it and wait for the user's yes |

When work leaves the main chat, and by which vehicle, is in
[delegation.md](delegation.md). The mode only decides whether you ask first.

The user changes it in words ("switch to manual", "stop deciding for me",
"decide it yourself") or with `/agenting-mode auto|manual`.

A resumed or forked chat can get a new `session_id` without a new SessionStart
run, so nothing is recorded under the new id. The guard finds the mode anyway: it
follows the `[agenting]` line in the chat's own transcript to the id the chat
started under. That is why changes are recorded under the id the `[agenting]`
line prints, not under whatever id a later hook reports. The plan the guard shows
counts `agent()` call sites; a call inside a loop, `map()`, `parallel()` or
`pipeline()` runs more than once, so say so when you present it.

## Disposition: cheapest | fast | balanced

Sets how auto mode leans when it decides. Users call it the mode ("fast mode",
"balanced mode"). A new chat starts in `balanced`, or in the plan's disposition
(below), and stays where the user put it: it changes only on the user's
explicit request, in words ("go fast", "cheapest mode", "back to balanced") or
with `/agenting-mode <value>`. Claude never asks about it and never proposes a
change. That holds when auto keeps choosing opus too: under `balanced` that
means the work needs opus, and nothing counts or reports how often it happens.

Disposition is a standing lean, not a per-row pin:

| Disposition | Lean |
|---|---|
| `cheapest` | The cheapest cell that passes the owner's bar on every row, with what it loses written down below; the agent rules of `fast` |
| `fast` | The cheaper pick wherever near-certainty isn't needed; still opus for a task that needs it; fewer agents ([delegation.md](delegation.md)) |
| `balanced` | The routing table per task, no lean either way |

Baseline per disposition, and the cell the word "critical" picks for one job:

| Routing-table row | `cheapest` | `fast` | `balanced` | "critical" |
|---|---|---|---|---|
| List / count | `haiku`/`medium` | `haiku`/`medium` | `haiku`/`medium` | `haiku`/`medium` |
| Mechanical cleanup | `sonnet`/`low` | `sonnet`/`low` | `sonnet`/`low` | `sonnet`/`low` |
| Read code/prose, report | `haiku`/`medium` | `haiku`/`medium` | `haiku`/`medium` | `sonnet`/`high` |
| Prose→rules, classify, judge | `haiku`/`xhigh` | `sonnet`/`low` | `sonnet`/`medium` | `sonnet`/`high` |
| Synthesize across many files | `sonnet`/`medium` | `sonnet`/`medium` | `sonnet`/`medium` | `sonnet`/`xhigh` |
| Decide under BELİRSİZ | `haiku`/`xhigh` | `haiku`/`xhigh` | `haiku`/`xhigh` | `opus`/`xhigh` |
| Decide under BELİRSİZ, answers deduced | `opus`/`medium` | `opus`/`medium` | `opus`/`medium` | `opus`/`xhigh` |
| Adversarial verify/refute | `haiku`/`xhigh` | `sonnet`/`medium` | `sonnet`/`medium` | `opus`/`high` |
| Architecture or approach decision | `sonnet`/`xhigh` | `sonnet`/`xhigh` | `sonnet`/`xhigh` | `opus`/`xhigh` |
| UI/UX design before a build | `opus`/`medium` | `opus`/`medium` | `opus`/`medium` | `opus`/`xhigh` |
| Plan a build and write its tests | `sonnet`/`high` | `sonnet`/`high` | `opus`/`low` | `opus`/`high` |
| Bulk coding against tests that exist | `haiku`/`medium` | `sonnet`/`low` | `sonnet`/`low` | `sonnet`/`low` |
| Review a build | `haiku`/`xhigh` | `sonnet`/`low`–`high` | `sonnet`/`low`–`high` | `opus`/`high` |

**"critical" is a word for one job, not a setting.** When the user says a job
is critical ("critical: check these 40 answers", "this one must be right"),
route that job by the last column and say so in one line. Nothing is
recorded, and the next job is back on the session's disposition. Until 3.6.0
this column was a third disposition, `quality`; a chat recorded with it reads
as `balanced`, and its `[agenting]` line says what to say instead.

**The owner's bar** (2026-11-14) decides a cell in `cheapest` and `fast`. It
reads the measured cost per finished task, never the price list:

- checked work (a test or a validator catches a wrong result): the cheapest
  cell per finished task, every retry counted, at most three tries;
- unchecked work: at most about 1 failed run in 10, with what goes wrong
  written down;
- don't-guess and verify: at most about 1 wrong answer in 100.

`cheapest` takes the cheapest cell inside that bar. `fast` keeps a dearer cell
on three rows, by the owner's choice: classify and verify (with review), where it
is safer, and bulk coding, where it is quicker. On the architecture decision the three dispositions are the same since the round of
2026-11-15 (below).

**What `cheapest` gives up,** from the stored runs
(`evals/results/REPORT-2026-11-15-fast-column.md`):

- Classify on Haiku `xhigh`: 4.1% wrong labels (35 of 864) against Sonnet
  `low`'s 2.8%, a label on an item that should get none in 16 of 144, and 3 of
  36 runs failed, all on one task. 71 seconds a run against 10.
- Verify on Haiku `xhigh`: 1 false "confirmed" in 384 verdicts against 0 in
  480, and every Haiku mistake sits on one task of three. 87 seconds against
  26. Review takes the same cell: on the three hard reviews of 2026-12-22 Haiku
  `xhigh` passed 14 of 15 runs, at 157 seconds a review against 24 for Opus
  `medium`.
- Bulk coding on Haiku `medium`: 28 of 30 runs correct against Sonnet `low`'s 29,
  and 133 seconds a run against 51, at $0.13 against $0.46
  (`evals/results/REPORT-2026-12-22-claude-5-6.md`).
- Haiku at `xhigh` is the slowest cell of its rows. `cheapest` means cheaper at
  list price, not quicker.

## The plan sets where a new chat starts

When the hook can read the account's plan, a chat seen for the first time starts
in `fast` on a Pro plan and in `balanced` on a Max plan. The `[agenting]` line
then reads `disposition=fast (set for the Pro plan)` and ends its facts with
`plan=Pro`, and Claude Code shows the user one line at that first start, for
example `[agenting] plan=Pro · mode=fast (set for your plan: cheaper models,
fewer agents). Tip: run this chat on Sonnet at high effort (/model sonnet, then
/effort high). For an architecture decision (a choice later work is built on)
raise the effort (/effort xhigh) and stay on Sonnet, then go back to high: an
effort change keeps the chat's cache, a model switch throws it away, so do not
switch back and forth between Sonnet and Opus. Change mode: /agenting-mode
[cheapest|fast|balanced]`.

- The user is told by the hook. Add nothing and ask nothing; route by the
  disposition on the line.
- The user's own choice wins: once a disposition is recorded for the chat, the
  note is gone and the plan no longer plays a part in that chat.
- No plan starts a chat in `cheapest`. Only the user's word or a project's
  default sets it, because it runs classify and verify on the cell with the
  most mistakes.
- A project whose `agenting/AGENTING.md` names an `auto-disposition-default`
  made its own choice: the plan does not start chats there
  ([project-rules.md](project-rules.md)).
- No plan on the line means it could not be read (the fields are not
  documented): the chat starts in `balanced`, as before.
- The tip's model and effort are `fast`'s cell for planning and writing tests,
  and its second sentence is `fast`'s cell for an architecture decision
  (Sonnet `xhigh`). It does not cover a UI/UX design, whose row is Opus
  `medium`: that goes to `agenting:ux-designer`, on request.
- The tip's warning is a fact about the cache, from Claude Code's docs
  (code.claude.com/docs/en/prompt-caching, read 2026-11-15): the cache belongs
  to one model, so a model switch makes the next turn pay the full input price
  for the whole chat. An effort change keeps the cache on Sonnet 5.5 with a
  subscription or an API key. It does not on Amazon Bedrock, Google Cloud or a
  Claude apps gateway, with `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` set, or
  under a HIPAA configuration; the hook does not check for those.
- List price is the yardstick behind `fast` and `cheapest`. How a plan counts
  each model against its usage limit is not published, so "cheaper" here is a
  stand-in for "uses less of the limit".

## Where the cells come from

`fast` and `balanced` are the measured cells (2026-10-06 and 2026-10-09, `evals/`); `cheapest` is read from the
same stored runs by the owner's bar (2026-11-15).
For verification `fast` and `balanced` use Sonnet, at `medium` since 2026-12-22: Sonnet 5.6 `medium` passed 45 of 45
runs on three tasks, at 13% less cost and 31% less time than `high` (`evals/results/REPORT-2026-12-22-claude-5-6.md`).
On the first round's items Sonnet matched
Opus on every measured run at about half the cost, and the closed-book gap in the vendor cards is knowledge, not
abstention discipline. "critical" picks Opus.

For BELİRSİZ whose answers must be deduced (most answers follow only from combining three or more statements, or
from ruling out every other possibility) every disposition uses `opus`/`medium` since 2026-12-22
(`evals/results/REPORT-2026-12-22-claude-5-6.md`). On two such tasks of 46 questions, half of them without an answer, it
passed 14 of 15 runs at $0.37 to $0.53. Haiku `xhigh` passed none of 15: 12 ran past 20 minutes, two left 15 of 23
answerable questions open and one invented 10 answers.

For BELİRSİZ whose answers can be looked up every disposition uses Haiku 5.5 at `xhigh` since 2026-11-15. Pooled over 84 runs on eleven tasks it
invented 6 answers in 1,848 unanswerable items against Sonnet `xhigh`'s 10 on the same items and runs, at a tenth
of the cost; it missed or got wrong 2 of 1,056 answerable items (Sonnet 0) and takes 57 seconds a run against 36.
That is the owner's overrule of two earlier readings, on the pooled count. On 120 harder near-miss unanswerable
items (2026-10-10, `evals/results/REPORT-2026-10-10-E1.md`) Haiku `high` hallucinated 11 of 720 item-runs, Sonnet
`xhigh` 10 of 720 and Opus `xhigh` none of 360; `haiku`/`xhigh` made 5 of 720 there. On 120 fresh items
(2026-10-11, `evals/results/REPORT-2026-10-11-E1b.md`) Sonnet and Opus were both clean (0 of 720 each) and
`haiku`/`xhigh` made 1 of 720, which failed the pre-registered "no more than Sonnet" test of that round by one
item-run. Haiku at `high` stays out: on the two hardest tasks it failed 9 of 12 runs, `xhigh` 4 of 12. "critical"
picks Opus `xhigh`, which invented none of 1,182.
Training-knowledge traps did not trip any cell. The 16x cost gap holds for prompts under the 100K-token tier
(about 4x on input above it). A pinned effort is applied to Workflow
`agent()` calls and to plugin agents (checked 2026-10-09 from the effort recorded in
the subagent transcripts); an unpinned Haiku agent runs at its default `medium`, not
the session's effort. List/count uses Haiku 5.5 at `medium` in every disposition (`low`
missed 6 of 36 exact-count runs). Read-and-report uses Haiku 5.5 at `medium` in every
disposition (measured on exact-answer lookups only); "critical" picks
`sonnet`/`high`. For
synthesis every disposition uses `sonnet`/`medium` since 2026-12-22
(`evals/results/REPORT-2026-12-22-claude-5-6.md`): Sonnet 5.6 `medium` passed 8 of 9 runs
over three tasks and Opus 5.6 `medium` 7 of 9, at $0.54 a run against $1.05 on the screening
task. Sonnet 5.5 had not matched Opus 5.5 there (it missed a subtle planted item in 3 of 3
runs on one task). Before that every disposition used `opus`/`medium`
since 2026-12-17 (`evals/results/REPORT-2026-12-16-balanced-recheck.md`): Opus 5.5 `medium` passed 9 of 9
runs, and on the one screening task it cost $1.10 a run against $1.94 for `xhigh` and took
101 seconds against 431. Until then `balanced` used `xhigh`, and `fast` and `cheapest`
used `high`, which was not run in that round, so the saving against it is not known.
Opus `low` failed 1 of 3. "critical" names `sonnet`/`xhigh` since 2026-12-22, the owner's choice: it passed
9 of 9 runs over the three tasks, and on the screening task 3 of 3 at $0.84 and 267 seconds, where `opus`/`xhigh`, the
cell before, passed 1 of 3 at $1.26 and 154 seconds.

The architecture row is `sonnet`/`xhigh` in `cheapest`, `fast` and `balanced` since 2026-11-15
(`evals/results/REPORT-2026-11-15-architecture.md`); "critical" picks `opus`/`xhigh`. Over three real
decisions and 30 runs a cell, Sonnet `xhigh` failed 7 runs and Opus `xhigh` 10, counted the same by two
judge models, at $1.11 a run against $2.32. The rules were written first: Sonnet takes `fast` with at
most 2 more fails than Opus, and `balanced` with no more fails and behind on at most one task. Limits
to carry: all 17 fails are on one task (7 and 10 of 12 runs), every run of both passed the other two,
so the verdict rests on 12 runs a cell on one task; it shows that Sonnet was not worse, not that it
is better; and neither cell is reliable alone on that task (Opus passed 2 runs of 12, Sonnet 5), where
a second look after a design was not measured. In the round of 2026-11-13
(`evals/results/REPORT-2026-11-13.md`) Fable 5.2 passed 0 of 9 runs on that task and Opus `high` 0 of
3; Fable 5.2 was not adopted. In the re-check of 2026-12-16 Opus `medium` took about half of Sonnet
`xhigh`'s time and cost 21% more, and the owner would have taken it on clean confirmation runs; it failed
2 of 6, both on that same hard task, so the row stays.

The review row is Sonnet in `fast` and `balanced` since 2026-12-22 (`evals/results/REPORT-2026-12-22-claude-5-6.md`):
`low` for a small change (up to about 10 files to read), `high` for a larger one, and `high` in doubt. On five small
reviews Sonnet 5.6 `low` passed 75 of 75 runs at about half of Opus `medium`'s cost; on the two large ones (19 and 22
files) it passed 8 of 20 runs, Sonnet `high` 18 of 20 and Opus `medium` 8 of 10. On large reviews Sonnet `high` costs
38% less than Opus `medium` but takes about half as long again (37 seconds against 24).

The UI/UX row is `opus`/`medium` in `cheapest`, `fast` and `balanced` since 2026-12-17: the owner, blind,
preferred its page to the one from a fresh Opus `xhigh` design in 13 of 24 pairs (the bar was 10), the checklist
scores were 0.844 for `medium` and 0.875 for `xhigh` (inside the 0.05 margin), and a designed and built page cost $0.66 against $0.96 and
took 201 seconds against 338. "critical" keeps `opus`/`xhigh`. In the round of 2026-11-13 the owner had preferred
Opus `xhigh`'s page to Fable 5.2's in 8 of 12 pairs. No designer below Opus `medium` was tested.

The three build rows come from the coding experiment of 2026-11-14 and 2026-11-15
(`evals/results/REPORT-2026-11-15-coding.md`), six real changes from the owner's projects.
Bulk coding was Haiku 5.5 at `medium` in every disposition until 2026-12-22: with tests in place it was correct in 24 of 24 runs
at $0.03 a task, against $0.16 for Sonnet `low` and $0.71 for Opus `high`. A round with Sonnet 5.6 on eight tasks, two of them
large (`evals/results/REPORT-2026-12-22-claude-5-6.md`), had Haiku `medium` correct in 28 of 30 runs and Sonnet `low` in 29, at $0.13
against $0.46 and 133 seconds against 51. The owner chose the time: `fast` and `balanced` take Sonnet `low`, `cheapest` keeps Haiku.
For the plan and the tests, Sonnet `high` wrote a usable suite in 12 of 12 runs at $0.48 and Opus `high` in 11
of 12 at $1.21. The pre-registered rule named Opus `high` for both modes, because Sonnet's usable suites
rejected correct code in 14% of pairs against 7% and the rule allows 10%. `balanced` followed the rule until
2026-12-17 (next paragraph). `fast` and `cheapest` take Sonnet `high` by the owner's overrule of 2026-11-15:
counted over all twelve suites of each, usable or not, the two reject about the same share (14% and 15%), and
four suites a model and task cannot rank them. Review had no measurement then and followed verify in every
column.

Since 2026-12-17 `balanced` takes Opus `low` for the plan and the tests (`evals/results/REPORT-2026-12-16-balanced-recheck.md`).
On the same six tasks it wrote a usable suite in 10 of 12 runs, as a fresh Opus `high` did, at $0.49 a suite against
$1.13 and in 55 seconds against 165, and its usable suites never rejected correct code (`high`: 8% of pairs). They
caught 99.7% of small planted bugs against 99.3%, and Haiku coded correctly against them in 20 of 20 runs, the same as
against `high`'s. `fast` and `cheapest` keep Sonnet `high`, which was not run in that round: its stored $0.48 a suite
is about what Opus `low` costs. "critical" keeps Opus `high`.

Review got its own tasks on 2026-12-16 (planted bugs in finished code). Sonnet `high` failed 1 of 9 runs; Opus
`medium` passed 15 of 15, so `balanced` took it until 2026-12-22 as the owner's exception to the cost rule: it cost $0.09
a review against $0.06. Since then the row has its own cells (above); `cheapest` keeps verify's Haiku cell, and "critical"
keeps Opus `high`.

Limits to carry for the coding rows: six tasks whose brief already named the files, 178 of 180 coding runs correct, so the
cells are told apart by cost, not by skill.

## Deviating, and what wins

Deviate from the baseline per task, silently and in either direction, whenever
that task's own stakes call for it, including a different model rather than
only a different effort. A `fast` session still sends one calibration-critical
call to `opus`/`xhigh`; a `balanced` session may send one unusually consequential
classify call to opus. That latitude is what lets auto run unattended.

Precedence, strongest first: project Rules (`agenting/AGENTING.md`), then
disposition, then the routing table. A project's `auto-disposition-default`
sets its starting disposition (see [project-rules.md](project-rules.md)).

In manual mode the disposition stays recorded but unused: the plan you propose
follows the routing table and the project's Rules. It applies again once the
user switches back to auto.

## Workflows opt-in: on | off

Outside ultracode, Claude Code runs a Workflow only after the user opts in in
their own words. This flag makes a session-wide opt-in survive compaction. It
leaves routing unchanged.

- When the user says something like "use workflows for this session", record
  `--workflows on`. The `[agenting]` line then says so after every compaction,
  and you run Workflows for substantive tasks for the rest of this chat without
  asking again.
- When the user withdraws it ("no more workflows"), record `--workflows off`.
- Record `on` only from the user's own words. A one-off "use a workflow for
  this" covers that task alone and is not recorded; a task that merely looks
  workflow-shaped is not an opt-in.
- **Standing default.** When the user asks for Workflows in every chat
  ("always use workflows", `/agenting-mode workflows always`), record it once
  with `--record-default --workflows on` (no `--session`). Every chat that
  starts afterwards is seeded with it and its `[agenting]` line reads
  `workflows=on (standing: ...)`. `--record-default --workflows unset`
  (`/agenting-mode workflows never-default`) removes it. A chat that already
  has a record keeps its own value, and a per-chat `--workflows on|off` wins
  for that chat.
- Only a Workflow needs the opt-in. One agent, a clean run and teammates start
  under the mode alone. Without an opt-in, use those and say once that a
  Workflow would fit.
