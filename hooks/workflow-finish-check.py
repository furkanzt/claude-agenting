#!/usr/bin/env python3
"""
workflow-finish-check  --  UserPromptSubmit hook: did every workflow agent return?

WHY THIS EXISTS
---------------
A workflow script's own summary is computed from whatever agents returned;
agents that died are silently absent from it. In August 2026 one run's headline
numbers came from 38 of 122 agents and looked like a finished audit. The
post-completion check lived only in the agenting skill, so it ran only when
someone remembered it. This hook makes the check mechanical.

HOW
---
When a Workflow finishes, Claude Code delivers a user-turn prompt containing a
<task-notification> block with

    <summary>Dynamic workflow "<name>" completed</summary>
    <diagnostics>Per-agent results: /abs/path/.../journal.jsonl — ...

The journal is JSONL: one {"type":"launched"}, then per agent
{"type":"started","agentId","key","label","phase"} and later
{"type":"result","agentId","key",...}.

An agent counts as MISSING when neither its agentId nor its `key` has a result.
The key is the (prompt, opts) cache key: when the runtime restarts an
interrupted agent it logs a second `started` line with the same key and a new
agentId, and that retry's result covers the first attempt. Counting agentIds
alone would report those superseded attempts as lost work. A started line
without a key falls back to agentId alone.

A retry whose prompt changed (an agent that embeds an earlier agent's output,
re-run after a resume) gets a NEW key, so the dead first attempt stays missing
by key. The hook cannot know whether that later attempt is the same work: a
script may give one label to several different items, and then the dead
attempt is a real failure. So it does not hide it. It still counts by key and
names each missing agent whose label (and phase) has a LATER attempt that
returned, so the reader can check the journal per label instead of guessing.

RELAY LINE
----------
Claude Code gives each Workflow agent a copy of "the user request". In some
runs it is only the newest message the user typed mid-turn, not the turn's
first request, and agents then refuse work that serves the first request. The
relay line reports this per workflow, using the parent chat transcript (the
<session>.jsonl next to the run's <session> folder, or the payload's
transcript_path):

  - Each agent's relayed text is read from its agent-<agentId>.jsonl file.
  - If the most common relayed text is a message the user typed mid-turn (a
    queued_command in the parent transcript, typed after a human message), the
    line names that message and counts the agents that got it.
  - R counts the agents carrying the relay repair (a hook_additional_context
    attachment with the "[agenting relay check]" marker).
  - K counts results that read as refusals: a decline phrase in the first 1500
    characters, and a citation of the request, the harness or the user.
  - When R is 0, the line says to reload the plugin. When R > 0 but K > 0, it
    says the repair did not convince those agents and to re-run them.

Any error in the relay part means no relay line. The missing-agents warning is
never affected by it.

OUTPUT
------
Silent (no stdout) when every started agent is covered, when the prompt holds no
workflow notification, and on any error. Otherwise additionalContext holds one
line per incomplete workflow (its missing-agents warning first), followed by its
relay line when there is one. When a relay line exists, a top-level
systemMessage holds only the relay lines. Never blocks the prompt.
"""

import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

MAX_LABELS = 8
RELAY_HEADER = "[Workflow harness — user request]"
TASK_HEADER = "[Workflow harness"
REPAIR_MARK = "[agenting relay check]"
AGENT_RECORDS = 40
EXCERPT_WORDS = 16
REFUSAL_CHARS = 1500
RELAY_BUDGET_S = 2.0  # the relay part gives up after this, so the 5 s hook timeout never eats the warning
DECLINE_PHRASES = ("not done", "i did not", "i didn't", "i will not", "i won't", "i declined", "i refused")
# A decline counts as a refusal only when it cites what the agent was told, not any use of "request"
# ("I did not find any bugs. The request validator is correct." is not a refusal).
CITE_PHRASES = ("user request", "your request", "relayed", "harness", "user voice", "your message",
                "you asked", "user asked", "asked me", "asked only", "asked for only", "only asked")
RELOAD = ("The repair hook did not reach these agents: run /reload-plugins, or restart the chat, so agenting "
          "3.10.0 or later loads.")
UNREPAIRED = ("The refusals come from agents that started without the repair: re-run those items with a fresh "
              "launch (not resumeFromRunId).")
UNCONVINCED = ("Refusals despite the repair mean it did not convince them: read those results, re-run the real "
               "refusals with a fresh launch (not resumeFromRunId) and tell the user.")

NOTIFICATION_RE = re.compile(r"<task-notification>(.*?)(?:</task-notification>|\Z)", re.S)
NAME_RE = re.compile(r'<summary>\s*Dynamic workflow "([^\n]*)"\s+\w+\s*</summary>')
DIAGNOSTICS_RE = re.compile(r"<diagnostics>(.*?)</diagnostics>", re.S)
JOURNAL_RE = re.compile(r"Per-agent results:\s*([^\n]+?\.jsonl)")


def read_journal(path):
    """Return (started: list of dicts in order, result_ids: set, result_keys: set)."""
    started, result_ids, result_keys = [], set(), set()
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if not isinstance(rec, dict):
                continue
            kind = rec.get("type")
            if kind == "started":
                started.append(rec)
            elif kind == "result":
                if rec.get("agentId"):
                    result_ids.add(rec["agentId"])
                if rec.get("key"):
                    result_keys.add(rec["key"])
    return started, result_ids, result_keys


def journal_detail(path):
    """Counts over logical agents (by key, else agentId), or None if nothing started.

    Returns {"returned", "total", "missing": [labels], "retried": [labels]}, where
    `retried` lists the missing agents whose label and phase have a LATER started
    record that returned (probably a retry under a changed prompt)."""
    started, result_ids, result_keys = read_journal(path)
    if not started:
        return None
    units = {}  # logical agent (key, else agentId) -> [index of first started record, record, agentIds]
    for i, rec in enumerate(started):
        unit = rec.get("key") or rec.get("agentId")
        if not unit:
            continue
        entry = units.setdefault(unit, [i, rec, set()])
        if rec.get("agentId"):
            entry[2].add(rec["agentId"])

    def returned(rec):
        return (rec.get("key") in result_keys) or (rec.get("agentId") in result_ids)

    missing, retried = [], []
    for unit, (i, first, ids) in units.items():
        if unit in result_keys or ids & result_ids:
            continue
        label = first.get("label") or first.get("agentId") or "?"
        missing.append(label)
        same = (first.get("label"), first.get("phase"))
        if first.get("label") and any((r.get("label"), r.get("phase")) == same and returned(r) for r in started[i + 1:]):
            retried.append(label)
    total = len(units)
    return {"returned": total - len(missing), "total": total, "missing": missing, "retried": retried}


def check_journal(path):
    """Return (returned, total, missing_labels) over logical agents, or None if
    the journal has no started agents."""
    d = journal_detail(path)
    return None if d is None else (d["returned"], d["total"], d["missing"])


def capped(labels):
    shown = ", ".join(labels[:MAX_LABELS])
    if len(labels) > MAX_LABELS:
        shown += f", … and {len(labels) - MAX_LABELS} more"
    return shown


def warning_for(block):
    diag = DIAGNOSTICS_RE.search(block)
    m = JOURNAL_RE.search(diag.group(1) if diag else block)
    if not m:
        return None
    path = m.group(1).strip()
    name_m = NAME_RE.search(block)
    name = name_m.group(1) if name_m else "(unnamed)"
    try:
        d = journal_detail(path)
    except Exception:
        return None
    if not d or not d["missing"]:
        return None
    missing, retried = d["missing"], d["retried"]
    head = f'[agenting] Workflow "{name}": {d["returned"]} of {d["total"]} agents returned; missing: {capped(missing)}.'
    tail = (f" Read {path} and report the real count before presenting or acting on this "
            f"result (agenting skill: \"When the finish check fires\").")
    if not retried:
        return head + " The workflow's own summary was built without them." + tail
    if len(retried) == len(missing):
        note = (" Every one of them has a later attempt with the same label that returned, which is what a "
                "retry under a changed prompt looks like (for example after a resume): if each label names one "
                "item, no work is missing. If the script gives one label to several different items, these "
                "are real failures.")
    else:
        note = (f" {len(retried)} of them have a later attempt with the same label that returned (probably "
                f"retries under a changed prompt): {capped(retried)}. The others have no result under any "
                "attempt, and the workflow's own summary was built without them.")
    return head + note + tail


class OutOfTime(Exception):
    pass


def check_time(deadline):
    if time.monotonic() > deadline:
        raise OutOfTime()


def head_records(path, limit=AGENT_RECORDS):
    """The first `limit` JSON object lines of a JSONL file; stops reading there."""
    out = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if len(out) >= limit:
                break
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    return out


def all_records(path):
    """Every JSON object line of a JSONL file (used for the journal, which is small)."""
    out = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict):
                out.append(rec)
    return out


def collapse(text):
    return " ".join(text.split()) if isinstance(text, str) else ""


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content
                         if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
    return ""


def is_typed_human(rec):
    """A user record the user typed: origin human, not meta, not a tool result or companion, with text."""
    if rec.get("type") != "user":
        return False
    origin = rec.get("origin")
    if not isinstance(origin, dict) or origin.get("kind") != "human" or rec.get("isMeta") is True:
        return False
    if any(rec.get(k) is not None for k in ("toolUseResult", "sourceToolUseID", "sourceToolAssistantUUID")):
        return False
    if rec.get("turnCompanion") is True or rec.get("isCompactSummary") is True:
        return False
    msg = rec.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return False
    return bool(text_of(content).strip())


def human_queued_text(rec):
    """The text of a human queued_command (a message typed mid-turn), else None."""
    att = rec.get("attachment")
    if rec.get("type") != "attachment" or not isinstance(att, dict) or att.get("type") != "queued_command":
        return None
    origin = att.get("origin")
    if not isinstance(origin, dict) or origin.get("kind") != "human":
        return None
    return text_of(att.get("prompt"))


def agent_view(agent_file):
    """(relayed text or None, repaired) from one pass over the agent file's first records."""
    relayed, fixed = None, False
    for rec in head_records(agent_file):
        if relayed is None and rec.get("type") == "user":
            msg = rec.get("message")
            text = text_of(msg.get("content")) if isinstance(msg, dict) else ""
            if text.startswith(RELAY_HEADER):
                body = []
                for line in text.split("\n")[1:]:
                    if line.startswith(TASK_HEADER):
                        break
                    body.append(line[2:] if line.startswith("  ") else line)
                relayed = "\n".join(body).strip()
        att = rec.get("attachment")
        if isinstance(att, dict) and att.get("type") == "hook_additional_context":
            content = att.get("content")
            parts = content if isinstance(content, list) else [content]
            if any(isinstance(p, str) and REPAIR_MARK in p for p in parts):
                fixed = True
    return relayed, fixed


def is_mid_turn(parent_path, text, run_id, deadline):
    """True when, at a line naming this run (its launch), or at the end of the file when no line names
    it, the newest human message was a human queued_command with this text, typed after an earlier
    typed human message. An older side message with the same words ("continue") does not count once a
    newer typed message follows it. Streams the file and parses only lines that can hold a human record."""
    rid = run_id.encode() if run_id else None
    seen_typed = False   # a typed human record has appeared so far
    last = None          # the newest human record so far: (kind, collapsed text, typed record before it)
    found_at_checkpoint = False
    saw_checkpoint = False

    def matches():
        return last is not None and last[0] == "queued" and last[1] == text and last[2]

    with open(parent_path, "rb") as fh:
        for n, raw in enumerate(fh):
            if n % 2000 == 0:
                check_time(deadline)
            if rid is not None and rid in raw:
                saw_checkpoint = True
                found_at_checkpoint = found_at_checkpoint or matches()
            if b'"human"' not in raw:
                continue
            try:
                rec = json.loads(raw)
            except Exception:
                continue
            if not isinstance(rec, dict):
                continue
            queued = human_queued_text(rec)
            if queued is not None:
                last = ("queued", collapse(queued), seen_typed)
            elif is_typed_human(rec):
                last = ("typed", None, True)
                seen_typed = True
    return found_at_checkpoint if saw_checkpoint else matches()


def result_text(result):
    value = result.get("result", "")
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def is_refusal(text):
    head = text[:REFUSAL_CHARS].replace("\u2019", "'").lower()
    return any(p in head for p in DECLINE_PHRASES) and any(c in head for c in CITE_PHRASES)


def parent_path(journal, transcript_path):
    session = journal.parent.parent.parent.parent
    candidates = [Path(f"{session}.jsonl")]
    if isinstance(transcript_path, str) and transcript_path:
        candidates.append(Path(transcript_path))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def relay_line(block, transcript_path, deadline):
    diag = DIAGNOSTICS_RE.search(block)
    m = JOURNAL_RE.search(diag.group(1) if diag else block)
    if not m:
        return None
    journal = Path(m.group(1).strip())
    name_m = NAME_RE.search(block)
    name = name_m.group(1) if name_m else "(unnamed)"

    records = all_records(journal)
    results = [r for r in records if r.get("type") == "result"]
    agents, seen = [], set()
    for rec in records:
        aid = rec.get("agentId")
        if rec.get("type") == "started" and aid and aid not in seen:
            seen.add(aid)
            agents.append(rec)

    entries = []  # (label, collapsed relayed text, repaired, result or None)
    for rec in agents:
        check_time(deadline)
        aid = rec["agentId"]
        agent_file = journal.parent / f"agent-{aid}.jsonl"
        if not agent_file.is_file():
            continue
        text, fixed = agent_view(agent_file)
        if text is None:
            continue
        result = next((r for r in results if (r.get("agentId") == aid)
                       or (rec.get("key") and r.get("key") == rec.get("key"))), None)
        entries.append((rec.get("label") or aid, collapse(text), fixed, result))
    if not entries:
        return None

    top, _ = Counter(e[1] for e in entries).most_common(1)[0]
    if not top:
        return None
    parent = parent_path(journal, transcript_path)
    run_id = journal.parent.name if journal.parent.name.startswith("wf_") else None
    if parent is None or not is_mid_turn(parent, top, run_id, deadline):
        return None

    mine = [e for e in entries if e[1] == top]
    n, r_count = len(mine), sum(1 for e in mine if e[2])
    refused = [e for e in mine if e[3] is not None and is_refusal(result_text(e[3]))]
    refusals = [e[0] for e in refused]
    k = len(refusals)
    k_repaired = sum(1 for e in refused if e[2])

    words = top.split()
    excerpt = " ".join(words[:EXCERPT_WORDS]) + ("\u2026" if len(words) > EXCERPT_WORDS else "")
    line = (f'[agenting] Workflow "{name}": its agents were relayed only your mid-turn message "{excerpt}", '
            f"not the turn's first request. Relay repair: added to {r_count} of {n} agents. "
            f"Results that read as refusals: {k}")
    if refusals:
        line += f" ({capped(refusals)})"
    line += "."
    if r_count == 0:
        line += " " + RELOAD
    elif k_repaired > 0:
        line += " " + UNCONVINCED
    elif k > 0:
        line += " " + UNREPAIRED
    return line


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        return
    prompt = data.get("prompt") if isinstance(data, dict) else None
    if not isinstance(prompt, str) or "<task-notification>" not in prompt:
        return
    if "Per-agent results:" not in prompt:
        return
    transcript_path = data.get("transcript_path")
    try:
        budget = float(os.environ.get("AGENTING_RELAY_BUDGET_S", RELAY_BUDGET_S))
    except ValueError:
        budget = RELAY_BUDGET_S
    deadline = time.monotonic() + budget
    lines, relay_lines = [], []
    for block in NOTIFICATION_RE.findall(prompt):
        w = warning_for(block)
        if w:
            lines.append(w)
        try:
            r = relay_line(block, transcript_path, deadline)
        except Exception:
            r = None
        if r:
            lines.append(r)
            relay_lines.append(r)
    if lines:
        out = {"hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": "\n".join(lines),
        }}
        if relay_lines:
            out["systemMessage"] = "\n".join(relay_lines)
        print(json.dumps(out))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
