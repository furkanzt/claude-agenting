# Questions and overnight decisions

Decisions made while the owner was away, newest first. Each one says what was done, why, and how to
undo it. Answer on the **A:** line.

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
