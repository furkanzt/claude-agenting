# Questions and overnight decisions

Decisions made while the owner was away, newest first. Each one says what was done, why, and how to
undo it. Answer on the **A:** line.

## ON0 — Summary of the night of 2026-11-19/20

The owner asked for the Workflow relay problem to be handled at the agenting level: when the user
sends a message mid-turn, Claude Code tells each Workflow agent that this newest message is "the user
request", and agents refuse work that serves the turn's earlier request.

- The live test ran without the owner (ON1). Across three runs, agents without the repair refused in
  9 of 12 cases and agents with it in 0 of 6, so the repair is built, as the owner chose ("build the
  repair only if it works").
- Planned for 3.10.0: a SubagentStart hook that gives each agent the turn's typed messages (ON2), and
  a line after each Workflow that says when a mid-turn message was relayed, whether the repair reached
  the agents and how many results read as refusals (ON3). No warning at launch (ON4).
- Push: see ON5.

## ON5 — Push

(filled in at the end of the night)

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
