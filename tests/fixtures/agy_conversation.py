"""A conversation record in agy's own format (agy 1.5.14), for tests: an SQLite file whose step payloads
and metadata blob are protobuf. Only the fields evals/probes/agy_store.py reads are written."""

import json
import sqlite3
from pathlib import Path


def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def num(field, value):
    return varint(field << 3) + varint(value)


def ld(field, data):
    data = data.encode() if isinstance(data, str) else data
    return varint(field << 3 | 2) + varint(len(data)) + data


def model_step(text, usage):
    """One model call: usage = (input, output, cache read, thinking)."""
    block = num(1, 1530) + num(2, usage[0]) + num(3, usage[1]) + num(5, usage[2]) + num(9, usage[3])
    return num(1, 15) + ld(5, num(3, 1) + ld(9, block)) + ld(20, ld(1, text) + ld(3, "thinking aloud"))


def calls(folder, conv, models, transcript=None):
    """The model calls of an existing record: `models` is [(model id, family, number, usage)]. The transcript gets
    the ids, or `transcript` when it is given."""
    folder = Path(folder)
    con = sqlite3.connect(folder / f"{conv}.db")
    con.execute("CREATE TABLE gen_metadata (idx integer, data blob, size integer)")
    for i, (_, family, number, usage) in enumerate(models):
        block = num(2, usage[0]) + num(3, usage[1]) + num(5, usage[2]) + num(9, usage[3])
        data = ld(1, num(3, number) + ld(4, block) + ld(19, family))
        con.execute("INSERT INTO gen_metadata VALUES (?, ?, ?)", (i, data, len(data)))
    con.commit()
    con.close()
    path = folder.parent / "brain" / conv / ".system_generated" / "logs" / "transcript.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"type": "USER_INPUT"}, {"type": "CONVERSATION_HISTORY", "model": "not-a-call"}] + [{"type": "PLANNER_RESPONSE", "step_index": i, "model": m} for i, m in enumerate(
        [m[0] for m in models] if transcript is None else transcript)]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows) + "not json\n")


def make(folder, conv, chat, parent=None, steps=(), workspace="/tmp/x"):
    """Write <folder>/<conv>.db. `steps` is [(text, usage)]; a text of None is a step without the model."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    blob = ld(1, f"file://{workspace}") + ld(3, "0" * 36)
    if parent:
        blob += ld(5, parent)
    blob += ld(6, chat) + num(9, 1)
    path = folder / f"{conv}.db"
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE steps (idx integer, step_type integer, status integer, step_payload blob)")
    con.execute("CREATE TABLE trajectory_metadata_blob (id text DEFAULT 'main', data blob, PRIMARY KEY (id))")
    con.execute("CREATE TABLE trajectory_meta (trajectory_id text, cascade_id text)")
    con.execute("INSERT INTO trajectory_metadata_blob VALUES ('main', ?)", (blob,))
    con.execute("INSERT INTO trajectory_meta VALUES ('t', ?)", (conv,))
    for i, (text, usage) in enumerate(steps):
        kind, payload = (15, model_step(text, usage)) if text is not None else (101, ld(5, num(3, 1)) + ld(99, usage))
        con.execute("INSERT INTO steps VALUES (?, ?, 3, ?)", (i, kind, payload))
    con.commit()
    con.close()
    return path
