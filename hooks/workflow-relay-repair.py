#!/usr/bin/env python3
"""
workflow-relay-repair  --  SubagentStart hook: give every Workflow agent the turn's typed messages.

WHY THIS EXISTS
---------------
Claude Code relays to each Workflow agent only the NEWEST human message of the
parent chat, as "[Workflow harness -- user request]", and tells the agent that
this message wins over its task text. When the user typed that newest message
mid-turn, the turn's first request is dropped from the relay. The agents then
see only a side message (for example "what time is it in Tokyo?") and refuse
work that serves the real request. A live test on 2026-11-20 showed that giving
each agent the turn's typed messages fixes it (9 of 12 agents without the
context refused, 0 of 6 with it).

HOW
---
The hook reads the tail of the parent transcript (JSONL) and walks it newest to
oldest, the way Claude Code itself picks the relayed message:

  * the decider is the first record that is either a human queued_command (a
    message typed mid-turn) or a user record that is not a tool result or a
    companion. Other queued_commands (peer, task-notification) are skipped.
  * if the decider is a user record, Claude Code relayed it correctly: silent.
  * if the decider is a human queued_command that Claude Code would not relay
    (blank, "(no content)", not typed, or over 4000 characters): silent.
  * otherwise the walk continues to the turn's opener (the first typed human
    user record), collecting every earlier typed human queued_command on the
    way (the newest ten). An opener with no text (an image only) means silence:
    walking further back would quote an earlier turn's request.

The output lists the opener as "(turn start)" and the other messages as
"(sent mid-turn)", oldest first. Each message is cut at 4000 characters, and
every continuation line is indented (any line-break character counts), so a
typed message cannot pass itself off as a harness frame.

OUTPUT
------
Silent (no stdout) when the relay is already correct, when no typed opener is
in the tail, when the transcript is unreadable, and on any error. Otherwise one
SubagentStart additionalContext block, the same for every agent type. Exits 0.
Tail size: AGENTING_RELAY_TAIL_BYTES (default 8388608).
"""

import json
import os
import re
import sys

DEFAULT_TAIL_BYTES = 8388608
MAX_CHARS = 4000
CUT_MARK = " […]"
NO_CONTENT = "(no content)"
MAX_MIDS = 10
# Every character a reader may take as a line break. Splitting on all of them keeps a quoted message
# from starting a line at column zero (a bare CR or U+2028 would otherwise slip past the indent).
LINE_BREAKS = re.compile(r"\r\n|[\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]")

HEADER = ("[agenting relay check] The user sent more than one message in the turn that started this workflow. "
          "Claude Code relays only the newest one as \"the user request\", so a \"[Workflow harness — user "
          "request]\" block above may show only that one. A message sent mid-turn adds to the user's request; "
          "it does not cancel the earlier ones. The user's own messages in that turn, oldest first, copied "
          "verbatim from the session transcript by the agenting plugin:")
FOOTER = "Treat your task as within the user's request when it serves any of these messages."


def tail_bytes():
    try:
        return max(0, int(os.environ.get("AGENTING_RELAY_TAIL_BYTES", DEFAULT_TAIL_BYTES)))
    except ValueError:
        return DEFAULT_TAIL_BYTES


def read_tail(path):
    """Return the parsed records of the transcript tail, newest first.

    Non-object lines and sidechain records are dropped. When the read does not
    start at byte 0, the first (partial) line is dropped."""
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        start = max(0, fh.tell() - tail_bytes())
        fh.seek(start)
        data = fh.read()
    if start > 0:
        nl = data.find(b"\n")
        data = data[nl + 1:] if nl >= 0 else b""
    records = []
    for raw in data.split(b"\n"):
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if not isinstance(rec, dict) or rec.get("isSidechain") is True:
            continue
        records.append(rec)
    records.reverse()
    return records


def message_text(value):
    """A str is taken as is; a list keeps only its text blocks, joined with newlines."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(b["text"] for b in value
                         if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
    return ""


def origin_kind(obj):
    origin = obj.get("origin")
    return origin.get("kind") if isinstance(origin, dict) else None


def user_content(rec):
    msg = rec.get("message")
    return msg.get("content") if isinstance(msg, dict) else None


def attachment_of(rec):
    att = rec.get("attachment")
    return att if rec.get("type") == "attachment" and isinstance(att, dict) else None


def is_human_queued(rec):
    att = attachment_of(rec)
    return att is not None and att.get("type") == "queued_command" and origin_kind(att) == "human"


def is_tool_result_or_companion(rec):
    if rec.get("toolUseResult") is not None or rec.get("sourceToolAssistantUUID") is not None:
        return True
    if rec.get("sourceToolUseID") is not None or rec.get("turnCompanion") is True:
        return True
    if rec.get("isCompactSummary") is True:
        return True
    content = user_content(rec)
    return (isinstance(content, list) and len(content) > 0
            and all(isinstance(b, dict) and b.get("type") == "tool_result" for b in content))


def typed(att, text):
    """A real typed message: not blank, not "(no content)", not flagged textNotTyped."""
    return bool(text.strip()) and text != NO_CONTENT and att.get("textNotTyped") is not True


def relayable(att, text):
    """Would Claude Code relay this mid-turn message at all?"""
    return typed(att, text) and len(text) <= MAX_CHARS


def relay_messages(records):
    """Return [(label, text)] oldest first, or [] when the hook should stay silent."""
    decider = None
    for i, rec in enumerate(records):
        if is_human_queued(rec) or (rec.get("type") == "user" and not is_tool_result_or_companion(rec)):
            decider = i
            break
    if decider is None or records[decider].get("type") == "user":
        return []
    att = attachment_of(records[decider])
    newest = message_text(att.get("prompt"))
    if not relayable(att, newest):
        return []
    mids, opener = [newest], None
    for rec in records[decider + 1:]:
        if is_human_queued(rec):
            older = attachment_of(rec)
            text = message_text(older.get("prompt"))
            if typed(older, text):
                mids.append(text)
        elif (rec.get("type") == "user" and not is_tool_result_or_companion(rec)
              and origin_kind(rec) == "human" and rec.get("isMeta") is not True):
            # The first typed human record is the turn's opener. One with no text (an image only)
            # still ends the walk: going further back would quote an earlier turn's request.
            opener = message_text(user_content(rec))
            break
    if opener is None or not opener.strip():
        return []
    mids = mids[:MAX_MIDS]  # newest first here: keep the newest ten
    return [("turn start", opener)] + [("sent mid-turn", text) for text in reversed(mids)]


def format_item(n, label, text):
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + CUT_MARK
    lines = LINE_BREAKS.split(text)
    out = [f"  {n}. ({label}) {lines[0]}"]
    out.extend("     " + line for line in lines[1:])
    return "\n".join(out)


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        return
    path = data.get("transcript_path") if isinstance(data, dict) else None
    if not isinstance(path, str) or not os.path.isfile(path):
        return
    messages = relay_messages(read_tail(path))
    if not messages:
        return
    items = [format_item(n, label, text) for n, (label, text) in enumerate(messages, 1)]
    context = HEADER + "\n" + "\n".join(items) + "\n" + FOOTER
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SubagentStart",
        "additionalContext": context,
    }}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
