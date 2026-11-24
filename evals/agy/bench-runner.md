---
name: bench-runner-{TIER}
description: Eval runner for one task on the {TIER} tier. Started only by bench-relay.
mainAgent: false
subagent: true
model: {TIER}
tools:
  - read_file
  - run_command
---
{SYSTEM_PROMPT}
