"""Part S, what is happening now: the `watch` screen and the live line of `run` (agy_s.py).

Read only. Nothing here starts agy (no --version, no `agy models`, no /usage), takes the bench lock or writes a file,
so `watch` can run in a second Terminal tab while `run` works. What it reads:
- the unit running now: a part S run folder in the guarded folder (private/work-guarded/<run id>) that has its policy
  file (policy/<run id>.json, written just before agy starts; both are removed when the unit ends);
- its progress: the guard's hook logs (hooklogs/<conversation>.jsonl) whose lines ran in that folder;
- the plan: agy_s_cells.plan_task with the seed of private/s/plan.json (never drawn here) and the valid lines of
  results/agy-s-runs.jsonl;
- whether `run` is alive: a python process running "agy_s.py run" (ps).
"""

import json
import os
import shutil
import subprocess
import sys
import textwrap
import unicodedata
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_s_cells as cells  # noqa: E402
import agy_s_folder as folder  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import evalkit as ev  # noqa: E402

RUNS_FILE = "agy-s-runs.jsonl"
SHELLS = {"sh", "bash", "zsh", "dash", "fish", "pgrep", "grep", "ugrep", "rg", "ps"}
EVERY_S = 5.0                 # how often watch redraws and the live line of run updates
SLACK_S = 5.0                 # a hook log written this long before the unit's policy file still counts
STATE_WORDS = {"done": "done", "running": "RUNNING", "next": "next", "todo": "to do", "waits": "waits",
               "invalid": "invalid", "stale": "stale"}


def read_lines(path):
    """The JSON object lines of a file, silently skipping a torn or garbled one (the hook and the runner append while
    this reads; evalkit.read_jsonl would print a warning into the screen). [] when the file cannot be read."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict):
            out.append(x)
    return out


def fit(text, columns=None):
    """`text` cut to the terminal's width less one, so that a line redrawn in place never wraps."""
    columns = columns or shutil.get_terminal_size((120, 24)).columns
    room = max(20, columns - 1)
    return text if len(text) <= room else text[:room - 1] + "…"


def wrap(head, text, columns, indent):
    """`head` + `text` as lines no wider than `columns` - 1 (none of it cut): `text` breaks between its " · " parts
    first, then at spaces, then anywhere (a long path); every line after the first starts with `indent` spaces, or
    with 2 when that would leave fewer than 20 columns. With no `columns`, the one line as it is."""
    if not columns:
        return [(head + text).rstrip()]
    room = max(20, columns - 1)
    pad = " " * (indent if room - indent >= 20 else 2)
    lines, cur, fresh = [], head, True              # fresh: no part on the current line yet
    for part in (text.split(" · ") if text else []):
        sep = "" if fresh else " · "
        if len(cur) + len(sep) + len(part) <= room:
            cur, fresh = cur + sep + part, False
            continue
        if not fresh or room - len(cur) < 10:       # the part goes on a line of its own
            lines.append(cur.rstrip())
            cur = pad
            if len(cur) + len(part) <= room:
                cur, fresh = cur + part, False
                continue
        # one wrap of the part from the current line on, so a word broken across lines gets no space inside it
        # (joining two wraps with " " put one there: review of 8 December)
        got = textwrap.wrap(part, width=room, initial_indent=cur, subsequent_indent=pad, break_long_words=True,
                            break_on_hyphens=False) or [cur]
        lines += [x.rstrip() for x in got[:-1]]
        cur, fresh = got[-1], False
    lines.append(cur.rstrip())
    return lines


def clock(seconds):
    """4:07, or 1:04:07 from an hour on."""
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


WHAT_MAX = 400          # characters of a call's command or path on the screen; wrap shows them all, over lines


def _printable(text):
    """`text` with every control character (a newline, a tab, an escape sequence's ESC: the model chooses these
    strings) shown as "?", so nothing it writes can move the cursor or recolour the owner's terminal."""
    return "".join("?" if unicodedata.category(c) == "Cc" else c for c in text)


def _what(line, wd):
    """The command or the path of a hook line, printable (_printable): a path inside the run folder is shown relative
    to it; one longer than WHAT_MAX characters is cut there with "..."."""
    if line.get("command"):
        text = " ".join(str(line["command"]).split())
    elif line.get("path"):
        path = str(line["path"])
        if path.startswith("file://"):
            path = path[7:]
        try:
            text = os.path.relpath(os.path.realpath(path), wd) if os.path.isabs(path) else path
        except ValueError:
            text = path
        if text.startswith(".."):
            text = path
    else:
        return ""
    text = _printable(text)
    return text if len(text) <= WHAT_MAX else text[:WHAT_MAX - 3] + "..."


def unit_progress(guarded, wd, since):
    """{"calls", "denied", "models", "last"} of the unit whose run folder is `wd`, from the hook logs written since
    `since` (seconds since the epoch, less SLACK_S) by calls that ran in that folder (the chat's and its helpers').
    "last" is {"tool", "what", "t", "denied"} of the latest tool call, or None before the first one."""
    out = {"calls": 0, "denied": 0, "models": [], "last": None}
    hook_dir = Path(guarded) / "hooklogs"
    want = os.path.realpath(wd)
    try:
        names = os.listdir(hook_dir)
    except OSError:
        return out
    latest = None
    for name in names:
        path = hook_dir / name
        try:
            if path.stat().st_mtime < since - SLACK_S:
                continue
        except OSError:
            continue
        lines = read_lines(path)
        for x in lines:
            cwd = x.get("cwd")
            if not isinstance(cwd, str) or os.path.realpath(cwd) != want:
                continue
            model = x.get("modelName")
            if model and model not in out["models"]:
                out["models"].append(model)
            if x.get("event") != "PreToolUse":
                continue
            out["calls"] += 1
            denied = x.get("decision") == "deny"
            out["denied"] += denied
            if latest is None or (x.get("t") or 0) >= (latest.get("t") or 0):
                latest = x
    if latest is not None:
        out["last"] = {"tool": latest.get("tool"), "what": _what(latest, want), "t": latest.get("t"),
                       "denied": latest.get("decision") == "deny"}
    return out


def limit_text(limit):
    """A limit in seconds as "60 min", or "30 s" under a minute."""
    return f"{limit / 60:g} min" if limit >= 60 else f"{limit:g} s"


def calls_text(progress):
    return f"{progress['calls']} calls" + (f" ({progress['denied']} denied)" if progress["denied"] else "")


def last_text(progress, now):
    """The latest call first (when, what, denied or not), then the latest model: the part a narrow terminal cuts."""
    last = progress["last"]
    if not last:
        text = "no tool call yet"
    else:
        when = f"last {clock(now - last['t'])} ago" if last.get("t") else "last"
        text = f"{when}: {last['tool']} {last['what']}".rstrip() + (" DENIED" if last["denied"] else "")
    if progress["models"]:
        text += " · " + progress["models"][-1]
    return text


def live_text(progress, elapsed, limit, now):
    """The one line `run` shows while a unit works: time used of the limit, tool calls, the last call, the model.
    The counts are every chat that ran in the unit's folder (helpers too); the result line counts the main chat."""
    return f"{clock(elapsed)} of {limit_text(limit)} · {calls_text(progress)} · {last_text(progress, now)}"


def running_units(ctx, part):
    """[(run id, started)] of the part S units running now: a folder in the guarded folder with its policy file,
    whose name is a unit id of part S. `started` is the policy file's time."""
    guarded = s2m.guarded_dir(ctx)
    ids = set()
    for task in part["tasks"]:
        for cell in cells.expected_cells():
            for short in (False, True):
                ids.add(cells.unit_id(task["label"], cell, short))
    out = []
    try:
        names = os.listdir(guarded / "policy")
    except OSError:
        return out
    for name in names:
        rid = name[:-len(".json")] if name.endswith(".json") else None
        if rid in ids and (guarded / rid).is_dir():
            try:
                out.append((rid, (guarded / "policy" / name).stat().st_mtime))
            except OSError:
                continue
    return sorted(out, key=lambda x: x[1])


def is_runner(command):
    """True when a command line is python running agy_s.py's `run`, also behind caffeinate, nohup or env (not a
    shell or a search that only names it)."""
    words = command.split()
    for i, word in enumerate(words[:-1]):
        if word.endswith("agy_s.py") and words[i + 1] == "run":
            before = [os.path.basename(w).lower() for w in words[:i]]
            return bool(before) and before[0] not in SHELLS and any(w.startswith("python") for w in before)
    return False


def runner_pids():
    """The process ids of python running `agy_s.py run` (ps; [] when ps fails)."""
    try:
        r = subprocess.run(["ps", "-axwwo", "pid=,command="], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return []
    pids = []
    for line in r.stdout.splitlines():
        pid, _, command = line.strip().partition(" ")
        if pid.isdigit() and int(pid) != os.getpid() and is_runner(command.strip()):
            pids.append(int(pid))
    return pids


def _seed(ctx):
    try:
        return json.loads((ctx.private / cells.PLAN_FILE).read_text(encoding="utf-8"))["seed"]
    except (OSError, ValueError, KeyError):
        return None


def _unit_of(part, run_id):
    """(task label, short) of a unit id, or None."""
    for task in part["tasks"]:
        for cell in cells.expected_cells():
            for short in (False, True):
                if cells.unit_id(task["label"], cell, short) == run_id:
                    return task["label"], short
    return None


def done_text(line):
    """The result of a unit's line: "ok" or "invalid (<reason>)", minutes, tool calls, the weekly quota left."""
    head = "ok" if line.get("valid") else f"invalid ({line.get('invalid_reason')})"
    if line.get("result") == "timeout":
        head = "ok (timeout)"
    parts = [head]
    if line.get("duration_s") is not None:
        parts.append(f"{line['duration_s'] / 60:.1f} min")
    if line.get("tool_calls") is not None:
        denied = line.get("denied_tool_calls") or 0
        parts.append(f"{line['tool_calls']} calls" + (f" ({denied} denied)" if denied else ""))
    before, after = line.get("weekly_before"), line.get("weekly_after")
    if before is not None and after is not None:
        parts.append(f"weekly left {before}→{after}%")
    return " · ".join(parts)


def _window(blocks, states, focus, room, columns=None):
    """The lines of `blocks` (one list of lines per unit) that fit in `room` lines: always the `focus` block (the
    running or next unit), then up to two blocks just above it, then those below and the rest above as they fit, with
    a line for the units left out above (and their states) and one for those below, both wrapped to `columns` and
    counted in `room`. A focus block taller than `room` is cut to it (markers dropped first). All of them when they
    fit or `room` is None."""
    if room is None or sum(len(b) for b in blocks) <= room:
        return [x for b in blocks for x in b]
    room = max(1, room)

    def above(first):
        if not first:
            return []
        seen = {}
        for s in states[:first]:
            seen[s] = seen.get(s, 0) + 1
        return wrap("", f"  … {first} above (" + ", ".join(f"{n} {STATE_WORDS[s]}" for s, n in seen.items()) + ")",
                    columns, 4)

    def below(last):
        return wrap("", f"  … {len(blocks) - last} more below", columns, 4) if last < len(blocks) else []

    def size(first, last):
        return len(above(first)) + sum(len(b) for b in blocks[first:last]) + len(below(last))
    first, last = focus, focus + 1
    if size(first, last) > room:
        middle = blocks[focus][:room]
        top = above(first) if len(above(first)) + len(middle) <= room else []
        end = below(last) if len(top) + len(middle) + len(below(last)) <= room else []
        return top + middle + end
    for _ in range(2):
        if first > 0 and size(first - 1, last) <= room:
            first -= 1
    while last < len(blocks) and size(first, last + 1) <= room:
        last += 1
    while first > 0 and size(first - 1, last) <= room:
        first -= 1
    return above(first) + [x for b in blocks[first:last] for x in b] + below(last)


def _retry_note(ctx, lines):
    """What happens to a unit whose last line is invalid, as agy_s_run._run decides it."""
    reason = lines[-1].get("invalid_reason")
    if reason in s2m.STOP_FAULTS or reason in cells.S_FAULTS:
        return "a fault stop: find the cause before starting again"
    if reason == "quota":
        return "tried again when the quota allows"
    failed = sum(1 for r in lines if not r.get("valid") and r.get("invalid_reason") != "quota")
    if failed > ctx.harness.get("max_retries_invalid", 2):
        return f"exhausted after {failed} tries: not tried again"
    return "tried again on the next start"


def render(ctx, label=None, short=None, now=None, pids=None, rows=None, columns=None):
    """The watch screen as text. The task shown: the running unit's; else `label` (and `short`); else the task of
    the last line in the runs file; else the short run's task. With `rows`, a plan longer than that shows the units
    around the one at work (or the first not done) and one line each for those above and below. With `columns`, a
    line wider than that wraps (see wrap), a unit's under its own detail column, so nothing is cut."""
    now = time.time() if now is None else now
    _cfg, _s2, part = cells.load_part(ctx)
    guarded = s2m.guarded_dir(ctx)
    runs = read_lines(ctx.root / "results" / RUNS_FILE)
    running = running_units(ctx, part)
    if running:
        label, short = _unit_of(part, running[-1][0])
    elif label is None and short:
        label = cells.SHORT_TASK
    elif label is None and runs:
        label, short = runs[-1].get("task"), runs[-1].get("short")
    elif label is None:
        label, short = cells.SHORT_TASK, True
    short = bool(short)
    if label not in [t["label"] for t in part["tasks"]]:
        raise ev.EvalError(f"part S has no task {label!r}")
    pids = runner_pids() if pids is None else pids
    head = f"Part S · {'short run' if short else 'run'} on {label} · " + time.strftime("%H:%M:%S", time.localtime(now))
    def plain(text):
        return wrap("", text, columns, 2)
    lines = plain(head) + plain("runner: " + (f"running (pid {', '.join(map(str, pids))})" if pids else "not running"))
    seed = _seed(ctx)
    if seed is None:
        lines += plain("no plan yet: run `python3 evals/probes/agy_s.py plan` once")
        return "\n".join(lines) + "\n"
    mine = [r for r in runs if r.get("task") == label and bool(r.get("short")) == short]
    done = {r["run_id"] for r in mine if cells.counts(r)}
    s_sets = cells.kept_s_sets(ctx, label, short, done)
    plan = cells.plan_task(part, label, seed, done, s_sets, short)
    by_unit = {}
    for r in mine:
        by_unit.setdefault(r["run_id"], []).append(r)
    now_ids = {rid: started for rid, started in running}
    counts = {"done": 0, "running": 0, "to do": 0}
    blocks, states = [], []
    width = max(len(e["cell"]) for e in plan)
    limit = part["print_timeout_s"]
    pad = " " * (2 + 7 + 1 + 2 + 1)                       # under the cell column

    def row(state, entry, detail):
        head = f"  {STATE_WORDS[state]:<7} {entry['index'] + 1:>2} {entry['cell']:<{width}} "
        # under the detail column while 30 columns are left there, else under the cell column
        return wrap(head, detail, columns, len(head) if not columns or columns - len(head) > 30 else len(pad))

    def under(text):
        return wrap(pad, text, columns, len(pad))
    for entry in plan:
        rid = entry["run_id"]
        state = entry["state"]
        if rid in now_ids:
            state = "running" if pids else "stale"
            progress = unit_progress(guarded, guarded / rid, now_ids[rid])
            block = (row(state, entry, f"{clock(now - now_ids[rid])} of {limit_text(limit)} · {calls_text(progress)}")
                     + under(last_text(progress, now)))
            if not pids:
                block += under("left by a run that stopped (no runner process found)")
        elif state == "done":
            block = row(state, entry, done_text(by_unit[rid][-1]))
        elif rid in by_unit:
            state = "invalid"
            block = row(state, entry, done_text(by_unit[rid][-1]) + " · " + _retry_note(ctx, by_unit[rid]))
        elif state == "waits":
            block = row(state, entry, f"waits for {entry['waits_for']}")
        else:
            block = row(state, entry, "")
        counts[{"done": "done", "running": "running", "stale": "running"}.get(state, "to do")] += 1
        blocks.append(block)
        states.append(state)
    lines += plain(f"units: {counts['done']} done · {counts['running']} running · {counts['to do']} to do "
                   f"(of {len(plan)})")
    foot = []
    if mine:
        first, last = mine[0].get("weekly_before"), mine[-1].get("weekly_after")
        if first is not None and last is not None:
            foot = [""] + plain(f"Gemini weekly quota left: {first}% at this task's start, {last}% after its last unit")
    focus = next((i for i, s in enumerate(states) if s in ("running", "stale")),
                 next((i for i, s in enumerate(states) if s != "done"), len(states) - 1))
    room = None if rows is None else rows - len(lines) - 1 - len(foot)
    lines += [""] + [y for x in _window(blocks, states, focus, room, columns) for y in wrap("", x, columns, 2)] + foot
    return "\n".join(lines) + "\n"


def cmd_watch(ctx, args, sleep=time.sleep, out=None):
    """`watch`: draw the screen every args.every seconds until Ctrl-C, which leaves quietly with 0 (the run is a
    different process and goes on). With args.once: draw once and return 0 (an error raises, as in the other
    commands). In the loop a screen that cannot be read (bench.json being rewritten, say) is shown as one line and
    tried again; on a terminal the screen fits the window: long lines wrap (nothing is cut) and a long plan shows the
    units around the one at work."""
    out = out or sys.stdout
    every = max(1.0, float(getattr(args, "every", None) or EVERY_S))
    tty = out.isatty()
    label, short = getattr(args, "task", None), (True if getattr(args, "short", False) else None)
    if getattr(args, "once", False):              # wrapped to the terminal's width, all units (no window)
        columns = shutil.get_terminal_size((120, 24)).columns if tty else None
        out.write(render(ctx, label=label, short=short, columns=columns))
        out.flush()
        return 0
    try:
        while True:
            size = shutil.get_terminal_size((120, 24))
            columns = size.columns if tty else None
            footer = wrap("", f"redraws every {every:g} s · Ctrl-C leaves this screen (the run goes on)", columns, 2)
            try:                        # the screen's rows: less a blank line, the footer and the cursor's line
                text = render(ctx, label=label, short=short, rows=size.lines - 2 - len(footer) if tty else None,
                              columns=columns)
            except Exception as e:      # the screen must outlive a file caught mid-write
                text = f"watch: could not read the state ({type(e).__name__}: {e}); trying again\n"
            text += "\n" + "\n".join(footer) + "\n"
            if tty:
                text = "\x1b[H\x1b[2J" + "\n".join(y for x in text.split("\n") for y in wrap("", x, size.columns, 2))
            out.write(text)
            out.flush()
            sleep(every)
    except KeyboardInterrupt:
        out.write("\nwatch closed; the run goes on.\n")
        out.flush()
        return 0


class Live:
    """The live line of `run` while one unit works: a thread redraws `live_text` in place every EVERY_S seconds on a
    terminal (nothing when `enabled` is false, as when the output goes to a file), cut to the terminal's width. It
    shows "setting up the run folder" until the unit's policy file exists (written just before agy starts) and counts
    the time from that file, as watch does. It never stops or changes the run: any error inside it only ends the
    line, and leaving the block (also on an error or Ctrl-C) stops the thread."""

    def __init__(self, guarded, wd, limit, enabled, out=None, every=None):
        self.guarded, self.wd, self.limit, self.enabled = guarded, wd, limit, enabled
        self.out = out or sys.stdout
        self.every = EVERY_S if every is None else every
        self.started = time.time()
        self._stop = threading.Event()
        self._thread = None
        self._drawn = False
        self.policy = Path(guarded) / "policy" / f"{Path(wd).name}.json"
        self.agy_started = None

    def __enter__(self):
        self.started = time.time()
        if self.enabled:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return self

    def _loop(self):
        try:
            while not self._stop.wait(self.every):
                now = time.time()
                if self.agy_started is None:
                    try:
                        self.agy_started = self.policy.stat().st_mtime
                    except OSError:
                        pass
                if self.agy_started is None:
                    text = f"setting up the run folder ({clock(now - self.started)})"
                else:
                    text = live_text(unit_progress(self.guarded, self.wd, self.agy_started),
                                     now - self.agy_started, self.limit, now)
                self.out.write("\r\x1b[K" + fit("    " + text))
                self.out.flush()
                self._drawn = True
        except Exception:       # a display fault must never touch the run
            return

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2 * self.every + 1)
        if self._drawn:
            self.out.write("\r\x1b[K")
            self.out.flush()
        return False
