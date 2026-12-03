#!/usr/bin/env python3
"""agy_store  --  read agy's own record of a conversation (read-only, no model call).

agy (measured on 1.5.14, 2026-11-23) keeps one SQLite file per conversation:
<agy home>/conversations/<id>.db. `steps.step_payload` and `trajectory_metadata_blob.data` hold
protobuf. The fields this module reads:

    metadata blob   5 = the conversation that started this one (helpers only)
                    6 = the chat it belongs to (itself for a chat the user opened)
    step payload    5.9 = the usage of one model call: 2 input, 3 output, 5 cache read, 9 thinking
                    20.1 = the model's text (step type 15)
    gen_metadata    1.19 = the model family of one call, 1.3 = a number for family and effort, 1.4 = its usage
                    (same numbers as the steps in 230 of 231 stored conversations)

The second record is <agy home>/brain/<id>/.system_generated/logs/transcript.jsonl: one line per step, and a
PLANNER_RESPONSE line names the model of its call with the effort (gemini-4-neon-xhigh). The two records had
the same number of calls in 223 of 224 stored conversations, and every model id one family and number
(2026-11-24). model_calls() refuses when they do not agree, because in an Orchestrator chat they are the only
proof of which model did what.

Summed over a conversation these are the `usage` numbers of `agy --output-format json` (equal in 101
of 102 stage 1 runs; the one that differed was an Argon run with another cache split). A chat's JSON
usage does not include its helpers; they have records of their own. AGY_BENCH_HOME overrides the home
directory, as in agy_bench.
"""

import json
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import quote

ID_RE = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
PARENT_FIELD, CHAT_FIELD = 5, 6
STEP_META, STEP_USAGE, STEP_TEXT = 5, 9, 20
MODEL_STEP = 15
USAGE_FIELDS = {"input_tokens": 2, "output_tokens": 3, "cache_read_tokens": 5, "thinking_tokens": 9}


class StoreError(Exception):
    """A conversation record that is missing or cannot be read."""


def conversations_dir():
    home = Path(os.environ.get("AGY_BENCH_HOME") or Path.home())
    return home / ".gemini" / "antigravity-cli" / "conversations"


def _varint(blob, at):
    value = shift = 0
    while True:
        byte = blob[at]
        at += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, at
        shift += 7


def fields(blob):
    """[(field number, int or bytes)] of one protobuf message. Stops at what it cannot read."""
    out, at = [], 0
    try:
        while at < len(blob):
            key, at = _varint(blob, at)
            number, wire = key >> 3, key & 7
            if wire == 0:
                value, at = _varint(blob, at)
            elif wire == 2:
                length, at = _varint(blob, at)
                value, at = blob[at:at + length], at + length
            elif wire in (1, 5):
                size = 8 if wire == 1 else 4
                value, at = blob[at:at + size], at + size
            else:
                break
            out.append((number, value))
    except IndexError:
        pass
    return out


def _sub(blob, number):
    return [v for n, v in fields(blob) if n == number and isinstance(v, bytes)]


def path_of(conversation_id):
    if not isinstance(conversation_id, str) or not ID_RE.fullmatch(conversation_id):
        raise StoreError(f"not a conversation id: {conversation_id!r}")
    return conversations_dir() / f"{conversation_id}.db"


def query(conversation_id, sql):
    path = path_of(conversation_id)
    if not path.is_file():
        raise StoreError(f"no record of conversation {conversation_id}")
    try:
        con = sqlite3.connect(f"file:{quote(str(path))}?mode=ro", uri=True, timeout=5)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()
    except sqlite3.Error as e:
        raise StoreError(f"conversation {conversation_id}: {e}")


def _metadata(conversation_id, number):
    rows = query(conversation_id, "SELECT data FROM trajectory_metadata_blob WHERE id = 'main'")
    for value in _sub(bytes(rows[0][0]), number) if rows and rows[0][0] else []:
        text = value.decode("utf-8", "replace")
        if ID_RE.fullmatch(text):
            return text
    return None


def chat_of(conversation_id):
    """The chat a conversation belongs to (itself for a chat), or None when the record has none."""
    return _metadata(conversation_id, CHAT_FIELD)


def parent_of(conversation_id):
    """The conversation that started this one, or None."""
    return _metadata(conversation_id, PARENT_FIELD)


def steps(conversation_id):
    """[(idx, step type, payload bytes)] in order."""
    rows = query(conversation_id, "SELECT idx, step_type, step_payload FROM steps ORDER BY idx")
    return [(idx, kind, bytes(payload or b"")) for idx, kind, payload in rows]


def usage(conversation_id, after=-1):
    """Token sums over the model calls of the steps after index `after`, plus `model_calls`."""
    total = dict.fromkeys(USAGE_FIELDS, 0)
    calls = 0
    for idx, _, payload in steps(conversation_id):
        if idx <= after:
            continue
        for meta in _sub(payload, STEP_META):
            for block in _sub(meta, STEP_USAGE):
                calls += 1
                values = {n: v for n, v in fields(block) if isinstance(v, int)}
                for name, number in USAGE_FIELDS.items():
                    total[name] += values.get(number, 0)
    total["model_calls"] = calls
    return total


def first_call(conversation_id):
    """The usage of the conversation's first model call, from its steps, or None when it has none."""
    for _, _, payload in steps(conversation_id):
        for meta in _sub(payload, STEP_META):
            for block in _sub(meta, STEP_USAGE):
                values = {n: v for n, v in fields(block) if isinstance(v, int)}
                return {name: values.get(number, 0) for name, number in USAGE_FIELDS.items()}
    return None


def transcript_path(conversation_id):
    path_of(conversation_id)                                             # refuses what is not an id
    return conversations_dir().parent / "brain" / conversation_id / ".system_generated" / "logs" / "transcript.jsonl"


def transcript_models(conversation_id):
    """The model id of each model call, in order, from agy's transcript."""
    out = []
    try:
        with open(transcript_path(conversation_id), encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and row.get("type") == "PLANNER_RESPONSE" and isinstance(row.get("model"), str):
                    out.append(row["model"])
    except OSError as e:
        raise StoreError(f"no transcript of conversation {conversation_id}: {e}")
    return out


def recorded_calls(conversation_id):
    """[(model family, number, usage)] of each model call, in order, from the conversation record."""
    out = []
    for (data,) in query(conversation_id, "SELECT data FROM gen_metadata ORDER BY idx"):
        for call in _sub(bytes(data or b""), 1):
            family = next((v.decode("utf-8", "replace") for v in _sub(call, 19)), None)
            number = next((v for n, v in fields(call) if n == 3 and isinstance(v, int)), None)
            usage_block = {}
            for block in _sub(call, 4):
                usage_block = {n: v for n, v in fields(block) if isinstance(v, int)}
            out.append((family, number, {name: usage_block.get(n, 0) for name, n in USAGE_FIELDS.items()}))
    return out


def model_calls(conversation_id, after_call=0):
    """[(model id with effort, usage)] of each model call after the first `after_call`, in order. Both records
    must name the same calls and the same models; anything else is a StoreError."""
    names, calls = transcript_models(conversation_id), recorded_calls(conversation_id)
    if not names or len(names) != len(calls):
        raise StoreError(f"conversation {conversation_id}: {len(names)} calls in the transcript, {len(calls)} in the record")
    pair_of, name_of = {}, {}
    for name, (family, number, _) in zip(names, calls):
        stem = re.sub(r"-(n|trial)$", "", family or "?")
        if name != family and not name.startswith(stem + "-"):
            raise StoreError(f"conversation {conversation_id}: {name} in the transcript, {family} in the record")
        if pair_of.setdefault(name, (family, number)) != (family, number) or name_of.setdefault((family, number), name) != name:
            raise StoreError(f"conversation {conversation_id}: {name} is not one model in both records")
    return [(name, call[2]) for name, call in zip(names, calls)][after_call:]


def usage_by_model(conversation_id, after_call=0):
    """{model id: token sums and `model_calls`}."""
    out = {}
    for name, used in model_calls(conversation_id, after_call):
        total = out.setdefault(name, {**dict.fromkeys(USAGE_FIELDS, 0), "model_calls": 0})
        total["model_calls"] += 1
        for key in USAGE_FIELDS:
            total[key] += used[key]
    return out


def texts(conversation_id, after=-1):
    """The model's text of each of its steps after `after`, empty ones left out."""
    out = []
    for idx, kind, payload in steps(conversation_id):
        if idx > after and kind == MODEL_STEP:
            for step in _sub(payload, STEP_TEXT):
                text = b"".join(_sub(step, 1)).decode("utf-8", "replace")
                if text.strip():
                    out.append(text)
    return out


def final_text(conversation_id):
    """The last text the model wrote, or ""."""
    return (texts(conversation_id) or [""])[-1]


def last_step(conversation_id):
    all_steps = steps(conversation_id)
    return all_steps[-1][0] if all_steps else -1


def raw(conversation_id, after=-1):
    """The payloads of the steps after `after` as one decoded string, to look for a hook's message or a tool result."""
    return "\n".join(p.decode("utf-8", "replace") for idx, _, p in steps(conversation_id) if idx > after)


def helpers(chat_id, since=0.0):
    """The ids of the conversations that belong to `chat_id`, itself left out, whose record changed
    at or after `since` (epoch seconds), sorted."""
    out = []
    for path in conversations_dir().glob("*.db"):
        if path.stem == chat_id or not ID_RE.fullmatch(path.stem) or path.stat().st_mtime < since:
            continue
        try:
            if chat_of(path.stem) == chat_id:
                out.append(path.stem)
        except StoreError:
            continue
    return sorted(out)
