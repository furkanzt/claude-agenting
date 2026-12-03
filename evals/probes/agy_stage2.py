#!/usr/bin/env python3
"""agy_stage2  --  stage 2 of the Antigravity measurement (results/PREREGISTERED-2026-11-21-*.md).

The owner starts every command that calls a model, in Terminal. agy_bench.py is the stage 1 bench and
the library this builds on; records go to the same files.

    python3 evals/probes/agy_stage2.py pin                  # copy agy into private/agy-bin (no model)
    python3 evals/probes/agy_stage2.py setup                # install agents and guards (no model)
    python3 evals/probes/agy_stage2.py plan --part H        # the runs still missing (no model)
    python3 evals/probes/agy_stage2.py run --part H --pilot # the pilot runs of a part (models)
    python3 evals/probes/agy_stage2.py run --part H         # the part's rounds (models)
    python3 evals/probes/agy_stage2.py report --part H [--json]   # results and the part's decision

Exit codes: 0 done; 2 an error, also when agy's setup or the instrument changed during a run; 3 a
meter floor, a quota error or the wait for the five-hour window stopped the plan; 4 two anchor
failures in a row; 130 interrupted.

A part's round is: the two anchor tasks on Neon Medium, then one block per cell, in the order
bench.json gives for that round. Around every block the meters are read and a line is added to
results/agy-blocks.jsonl. A run line carries part, round, block and pilot. Pilot runs have repeat 0
and never count in a report.

A *helper* cell (part H) runs a relay chat that starts exactly one helper. The helper's last answer
and tokens are read from agy's own record of its conversation (agy_store) and are what is graded; the
relay's tokens are kept apart, and whether its copy of the answer is the same is recorded. A relay that
starts no helper, or two, is a fault and the run is made again; a timeout is a result, a fail.

`run` asks once, in Terminal, whether agy's Enable Telemetry is off, and sends nothing before that.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import sys
import time
import fcntl
import pty
import select
import signal
import struct
import termios
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_orch as orch  # noqa: E402
import agy_store as store  # noqa: E402
import evalkit as ev  # noqa: E402

BLOCKS_FILE = "agy-blocks.jsonl"
STAGE = "2"
PART_REPORT = "agy-p0/report.json"
METER_LOG = "agy-meter-log.jsonl"
TELEMETRY_FILE = "agy-telemetry-off.json"
CREDITS_FILE = "agy-credits-never.json"
MARGIN = 0.10                      # part C: a score gain the owner would notice
EPS = 1e-9                         # 0.9 - 0.8 is a little under 0.1 in floating point
CHEAPER = 0.75                     # "at least 25% lower", as everywhere in the plan
FORBIDDEN_MODEL = re.compile(r"^(claude|gpt)-")
WAIT_S = 600
WAIT_MAX_S = 5 * 3600 + 1200
STOP_MARGIN = 1.5
ROUND_MARGIN = 1.2
EXACT_WAIT_S = 25
SERIES_EVERY_S, SERIES_START_S, SERIES_AFTER_S = 20, 80, 300
PRIOR_PRICE = 2.4                  # points per million weighted tokens, Neon Medium and Carbon Medium alike (P0 "settle")
# The cost of a run is its tokens times its family's price. (cache read, output) against an input token: the first is the
# API price ratio, the second the plan's older composite; a cost difference must hold under both.
WEIGHTS = ((0.1, 5), (0.25, 4))
KNOWN_QUOTA = ("gemini-weekly", "gemini-5h", "3p-weekly", "3p-5h", "gemini-argon-wtu-weekly")
MIN_ROUNDS = 3
# Faults that the same setup gives again every time: the part stops at the first one, and does not start
# again under the same fingerprint.
STOP_FAULTS = ("model_mismatch", "relay_model_mismatch", "helper_of_another_chat")
DISPLAY_SETTINGS = {"model", "trustedWorkspaces", "statusLine", "colorScheme", "altScreenMode", "copyOnSelect",
                    "notifications", "showTips", "title", "theme", "verbosity"}
BRIDGE_DISPLAY = {"statusline.py"}
CONFIG_DISPLAY = {"themeMode", "voiceName", "remoteControlHostname"}
SKIP_DIRS = {"__pycache__", ".git", "node_modules", "state", "cache", ".pytest_cache"}
INSTRUMENT = ("evals/probes/agy_bench.py", "evals/probes/agy_stage2.py", "evals/probes/agy_store.py",
              "evals/probes/agy_orch.py", "evals/probes/agy_p0.py", "evals/agy/eval_hook.py", "evals/agy/bench.json",
              "evals/agy/eval-runner.md", "evals/agy/bench-relay.md", "evals/agy/bench-runner.md")
RELAY_PROMPT = """Start one helper of type "{helper_type}" with the role "runner". Its prompt is the task text between \
the two marker lines, word for word, without the marker lines. When its answer arrives, reply with that answer \
unchanged.

<<<TASK
{task}
TASK>>>
"""


# -- config ------------------------------------------------------------------

def load(ctx):
    """bench.json with stage 2 applied: the pinned agy, its environment and no stop lines of stage 1."""
    cfg = ab.load_bench(ctx)
    s2 = cfg["stages"].get(STAGE)
    if not s2:
        raise ev.EvalError("bench.json has no stage 2")
    for part in s2["parts"].values():
        for cell, spec in part["cells"].items():
            for key in ("model_id", "relay_model"):
                if FORBIDDEN_MODEL.match(spec.get(key) or ""):
                    raise ev.EvalError(f"stage 2 runs no Claude or GPT model in agy: {cell} names {spec[key]}")
            orch.check_part_cell(cell, spec)
    cfg = dict(cfg, env=s2.get("env") or {})
    return cfg, s2


def part_of(s2, name):
    if name not in s2["parts"]:
        raise ev.EvalError(f"unknown part {name!r}; stage 2 has {sorted(s2['parts'])}")
    return s2["parts"][name]


def pin_path(ctx, s2):
    return ctx.private / "agy-bin" / f"agy-{s2['agy_pin']}"


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cmd_pin(ctx, cfg, s2, args):
    """Copy the installed agy when it is the pinned version, and record its SHA-256."""
    source = args.source or shutil.which("agy")
    if not source:
        raise ev.EvalError("agy is not on PATH; name it with --source")
    version = ab.agy_version(dict(cfg, agy_bin=source))
    if version != s2["agy_pin"]:
        raise ev.EvalError(f"the installed agy is {version}, the plan pins {s2['agy_pin']}")
    target = pin_path(ctx, s2)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(os.path.realpath(source), target)
    digest = sha256_file(target)
    ev.write_json_atomic(target.parent / "pin.json", {"version": version, "sha256": digest})
    print(f"agy_stage2: pinned agy {version} at {target} (sha256 {digest[:12]})")
    return 0


def pinned(ctx, cfg, s2):
    """cfg with agy_bin set to the pinned copy, after checking it is the recorded one."""
    target = pin_path(ctx, s2)
    record = target.parent / "pin.json"
    if not target.is_file() or not record.is_file():
        raise ev.EvalError("no pinned agy; run: python3 evals/probes/agy_stage2.py pin")
    if sha256_file(target) != ev.read_json(record)["sha256"]:
        raise ev.EvalError(f"{target} is not the copy that was pinned")
    out = dict(cfg, agy_bin=ab.shlex.quote(str(target)))
    version = ab.agy_version(out)
    if version != s2["agy_pin"]:
        raise ev.EvalError(f"the pinned agy reports {version}, not {s2['agy_pin']}")
    return out


# -- setup -------------------------------------------------------------------

def guarded_dir(ctx):
    return ctx.private / "work-guarded"


def setup(ctx, cfg):
    """The quiet folder (private/work) and the guarded folder (private/work-guarded), each with the
    guard hook and every bench agent above the run directories."""
    ab.setup(ctx, cfg)
    ab.setup(ctx, cfg, guarded_dir(ctx), quiet=False)
    prompt = ctx.harness["runner"]["system_prompt"]
    runner = ev.read_text(ctx.root / "agy" / "bench-runner.md")
    coder = ab.agy_home() / ".gemini" / "config" / "plugins" / "agenting" / "agents" / "bulk-coder.md"
    for folder in (ctx.work_dir, guarded_dir(ctx)):
        agents = folder / ".agents" / "agents"
        shutil.copyfile(ctx.root / "agy" / "bench-relay.md", agents / "bench-relay.md")
        for tier in ("flash", "pro"):
            text = runner.replace("{TIER}", tier).replace("{SYSTEM_PROMPT}", prompt)
            (agents / f"bench-runner-{tier}.md").write_text(text, encoding="utf-8")
        if coder.is_file():
            text = re.sub(r'(?m)^name:.*$', 'name: "bench-bulk-coder"', ev.read_text(coder), count=1)
            text = re.sub(r"(?m)^model:.*$", "model: flash", text, count=1)
            (agents / "bench-bulk-coder.md").write_text(text, encoding="utf-8")


def install_guard(base, wd, agents=()):
    """Put the guard (and the named bench agents) inside a run directory that is a git repository: agy
    looks for .agents only from its cwd up to the folder that holds .git, and not through a link
    (P0 on 1.5.15, 2026-11-23). The hook command is absolute, so the guard still reads base/policy and
    writes base/hooklogs; git does not see the folder."""
    inside = wd / ".agents"
    (inside / "agents").mkdir(parents=True, exist_ok=True)
    hooks = ev.read_json(base / ".agents" / "hooks.json")
    script = base / ".agents" / "evalhook" / "eval_hook.py"
    text = json.dumps(hooks, indent=2).replace("python3 ./evalhook/eval_hook.py", f"python3 {ab.shlex.quote(str(script))}")
    (inside / "hooks.json").write_text(text + "\n", encoding="utf-8")
    for name in agents:
        shutil.copyfile(base / ".agents" / "agents" / f"{name}.md", inside / "agents" / f"{name}.md")
    with open(wd / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
        f.write("\n/.agents\n")


# -- the fingerprint -----------------------------------------------------------

def _tree(folder, keep=lambda rel: True):
    out = {}
    if not folder.is_dir():
        return out
    for base, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            path = Path(base) / name
            rel = str(path.relative_to(folder))
            if name.endswith(".pyc") or name == ".DS_Store" or not keep(rel):
                continue
            try:
                out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
            except OSError:
                out[rel] = "unreadable"
    return out


def _skills(folder):
    """A folder of skills as a tree. A skill that is a link is read where it points to."""
    out = _tree(folder)
    for skill in sorted(folder.iterdir()) if folder.is_dir() else []:
        if skill.is_symlink() and skill.is_dir():
            out.update({f"{skill.name}/{k}": v for k, v in _tree(skill.resolve()).items()})
    return out


def setup_state(home):
    """{name: content hash or tree} of what can change a run in the owner's agy. Files that change by
    themselves and display files are left out."""
    gemini = Path(home) / ".gemini"
    state = {}
    try:
        state["GEMINI.md"] = hashlib.sha256((gemini / "GEMINI.md").read_bytes()).hexdigest()[:16]
    except OSError:
        state["GEMINI.md"] = "absent"
    try:
        hooks = json.loads((gemini / "config" / "hooks.json").read_text(encoding="utf-8"))
        hooks = {k: v for k, v in hooks.items() if not k.startswith("claude-notch")}
        state["hooks.json"] = ev.sha256_bytes(ev.canon(hooks).encode())[:16]
    except (OSError, ValueError, AttributeError):
        state["hooks.json"] = "absent or unreadable"
    try:
        settings = json.loads((gemini / "antigravity-cli" / "settings.json").read_text(encoding="utf-8"))
        state["settings"] = {k: v for k, v in settings.items() if k not in DISPLAY_SETTINGS}
    except (OSError, ValueError, AttributeError):
        state["settings"] = "absent or unreadable"
    state["plugins"] = _tree(gemini / "config" / "plugins")
    state["skills"] = {**_tree(gemini / "config" / "skills"),
                       **{"~skills/" + k: v for k, v in _tree(gemini / "skills").items()},
                       **{"~agents/" + k: v for k, v in _skills(Path(home) / ".agents" / "skills").items()}}
    try:                                                # how agy runs commands and reaches files outside (not its look)
        user = json.loads((gemini / "config" / "config.json").read_text(encoding="utf-8")).get("userSettings") or {}
        state["config"] = {k: v for k, v in user.items() if k not in CONFIG_DISPLAY}
    except (OSError, ValueError, AttributeError):
        state["config"] = "absent or unreadable"
    try:                                                # agy's own skills and plugins, written by each version at its start
        state["builtin"] = (gemini / "antigravity-cli" / "builtin" / ".checksum").read_text(encoding="utf-8").strip()
    except OSError:
        state["builtin"] = "absent"
    state["agy-bridge"] = _tree(gemini / "config" / "agy-bridge", lambda rel: "/" not in rel
                                and rel.endswith((".py", ".md")) and rel not in BRIDGE_DISPLAY)
    return state


def rules_above(folders):
    """{path: content hash} of the AGENTS.md and GEMINI.md files in the run folders and every folder above them: agy
    reads them into a run."""
    out = {}
    for folder in folders:
        for d in (Path(folder), *Path(folder).parents):
            for name in ("AGENTS.md", "GEMINI.md"):
                if (d / name).is_file():
                    out[str(d / name)] = hashlib.sha256((d / name).read_bytes()).hexdigest()[:16]
    return out


def instrument_state(repo):
    return {rel: hashlib.sha256((repo / rel).read_bytes()).hexdigest()[:16]
            for rel in INSTRUMENT if (repo / rel).is_file()}


def fingerprint(state):
    return ev.sha256_bytes(ev.canon(state).encode("utf-8"))[:12]


def what_changed(before, after):
    """The names whose content differs, for the stop message."""
    out = []
    for key in sorted(set(before) | set(after)):
        a, b = before.get(key), after.get(key)
        if a == b:
            continue
        if isinstance(a, dict) and isinstance(b, dict):
            out += [f"{key}/{k}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
        else:
            out.append(key)
    return out


class Frozen:
    """The setup and the instrument as they were when the command started."""

    def __init__(self, ctx):
        self.repo = ctx.root.parent
        self.folders = (ctx.work_dir, guarded_dir(ctx))
        self.state = self.read()
        self.id = fingerprint(self.state)

    def read(self):
        return {**setup_state(ab.agy_home()), "instrument": instrument_state(self.repo), "above": rules_above(self.folders)}

    def check(self):
        now = self.read()
        if now != self.state:
            names = what_changed(self.state, now)
            raise ev.EvalError("agy's setup or the instrument changed during this command, so the bench stops: "
                               + ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else ""))


# -- meters ------------------------------------------------------------------

def read_gemini(cfg):
    meters = ab.read_meters(cfg).get("gemini") or {}
    if "weekly" not in meters or "five_hour" not in meters:
        raise ev.EvalError("meters unreadable: no weekly or five-hour Gemini meter")
    return meters


def exact_meters(ctx, cfg):
    """{"weekly", "five_hour": points left with decimals, "weekly_reset", "unknown": meters the bench does not
    know} or None. agy gives the decimals only to a status line: an interactive agy is started for some seconds, gets no
    message (no model call, no quota), and its status line is this file. Any failure is None: the whole
    percents of /usage stay."""
    wait = float(os.environ.get("AGY_STAGE2_EXACT_WAIT_S") or EXACT_WAIT_S)
    if wait <= 0:
        return None
    seen = ctx.private / "agy-exact-meters.json"
    seen.unlink(missing_ok=True)
    command = f"cat > {ab.shlex.quote(str(seen) + '.tmp')} && mv {ab.shlex.quote(str(seen) + '.tmp')} {ab.shlex.quote(str(seen))}"
    argv = ab.agy_argv(cfg) + ["--settings", json.dumps({**cfg["settings"], "statusLine": {"type": "command", "command": command, "enabled": True}})]
    pid = fd = None
    try:
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(ctx.root.parent)
                os.execvpe(argv[0], argv, ab.agy_env(cfg))
            finally:
                os._exit(127)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))
        end = time.time() + wait
        while time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    if not os.read(fd, 65536):
                        break
                except OSError:
                    break
            found = read_exact(seen)
            if found:
                return found
        return read_exact(seen)
    except OSError:
        return None
    finally:
        if pid:
            stop_child(pid, fd)
        seen.unlink(missing_ok=True)


def read_exact(path):
    """The meters in one status line payload of agy, or None while it has no quota."""
    try:
        quota = json.loads(path.read_text(encoding="utf-8")).get("quota")
        left = {k: round(quota[k]["remaining_fraction"] * 100, 5) for k in ("gemini-weekly", "gemini-5h")}
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return None
    return {"weekly": left["gemini-weekly"], "five_hour": left["gemini-5h"],
            "weekly_reset": quota["gemini-weekly"].get("reset_time"), "five_hour_reset": quota["gemini-5h"].get("reset_time"),
            "unknown": sorted(k for k in quota if k not in KNOWN_QUOTA)}


def stop_child(pid, fd):
    """Ctrl-C twice, then the terminal is closed, then TERM and KILL; the process is waited for. Its output is
    read while it stops: on macOS a process cannot finish while its terminal holds unread output."""
    def gone(seconds, drain):
        end = time.time() + seconds
        while time.time() < end:
            try:
                if drain and select.select([fd], [], [], 0.05)[0]:
                    os.read(fd, 65536)
            except OSError:
                pass
            try:
                if os.waitpid(pid, os.WNOHANG)[0]:
                    return True
            except OSError:
                return True
            time.sleep(0.02)
        return False

    try:
        os.write(fd, b"\x03\x03")
    except OSError:
        pass
    done = gone(2, True)
    os.close(fd)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if done:
            return
        try:
            os.kill(pid, sig)
        except OSError:
            pass
        done = gone(2, False)


def meter_series(ctx, cfg, label, seconds, sleep=time.sleep):
    """Read the exact meter every SERIES_EVERY_S for `seconds` into private/agy-meter-log.jsonl. One reading says
    little: agy's servers answer from several copies, most of them with whole-point holds for some minutes
    after a run (P0 "settle", 2026-11-24). decode() finds the real use in them afterwards."""
    t0, out = time.time(), []
    while True:
        now = exact_meters(ctx, cfg)
        if now:
            check_pools(now)
            row = {"ts": ev.now(), "label": label, "s": round(time.time() - t0, 1), "weekly_used": round(100 - now["weekly"], 5),
                   "five_hour_used": round(100 - now["five_hour"], 5), "weekly_reset": now["weekly_reset"],
                   "five_hour_reset": now["five_hour_reset"]}
            out.append(row)
            ev.append_jsonl(ctx.private / METER_LOG, row)
        if not now or time.time() - t0 >= seconds:
            return out
        sleep(SERIES_EVERY_S)


def decode(base, row, tolerance=3e-4):
    """The real weekly use since `base` that a reading may stand for: [(use, weekly hold, five-hour hold)], smallest
    holds first. Real use moves the five-hour meter 4 times as much as the weekly one; everything else in a
    reading is a hold of whole points. Both are (weekly used, five-hour used) pairs of one five-hour window; a
    hold of (1, 4) cannot be told from one point of use, so the caller needs a second source."""
    week, five = row[0] - base[0], row[1] - base[1]
    return [(round(week - w, 5), w, f) for w in range(0, 8) for f in range(0, 24)
            if week - w >= -tolerance and abs((five - f) - 4 * (week - w)) < tolerance]


def check_pools(exact):
    if exact and exact["unknown"]:
        raise ev.EvalError(f"agy shows a meter the bench does not know ({', '.join(exact['unknown'])}): a cost read "
                           "from the others could be wrong")


def foreign_chats(ctx, since, mine):
    """How many conversations changed since `since` that are not the bench's own: the owner used agy."""
    folder = store.conversations_dir()
    if not folder.is_dir():
        return 0
    return sum(1 for p in folder.glob("*.db") if store.ID_RE.fullmatch(p.stem) and p.stem not in mine
               and p.stat().st_mtime >= since)


def floor_now(s2, now=None):
    now = now or datetime.now(timezone.utc)
    for rule in s2["floors"]:
        if rule["until"] is None or now < datetime.fromisoformat(rule["until"].replace("Z", "+00:00")):
            return rule["weekly"]
    return s2["floors"][-1]["weekly"]


def largest_drop(runs, part, key):
    """The largest `key` drop ("weekly" or "five_hour") of a single run of the part, or 0: the reading
    before a run minus the reading before the next run of the same block."""
    mine = [r for r in runs if r.get("part") == part and isinstance(r.get(f"{key}_before"), int)]
    drops = [a[f"{key}_before"] - b[f"{key}_before"] for a, b in zip(mine, mine[1:])
             if a.get("block") == b.get("block")]
    return max(drops + [0])


class Stop(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code


def meter_gate(cfg, s2, part, runs, pilot, sleep=time.sleep):
    """The meters before a run, once they allow it. Raises Stop(3) when they do not."""
    waited = 0
    while True:
        meters = read_gemini(cfg)
        floor = floor_now(s2)
        need = max(1, STOP_MARGIN * largest_drop(runs, part, "weekly"))
        if pilot and meters["weekly"] < s2["pilot_floor_weekly"]:
            raise Stop(3, f"no pilot run starts below {s2['pilot_floor_weekly']}% weekly; the meter is at "
                          f"{meters['weekly']}%")
        if meters["weekly"] - need < floor:
            raise Stop(3, f"Gemini weekly {meters['weekly']}% minus an expected {need:g} points is below the "
                          f"{floor}% floor")
        five_need = STOP_MARGIN * largest_drop(runs, part, "five_hour")
        if meters["five_hour"] - five_need >= s2["five_hour_floor"]:
            return meters
        wait = float(os.environ.get("AGY_STAGE2_WAIT_S") or WAIT_S)
        if waited >= WAIT_MAX_S or wait <= 0:
            raise Stop(3, f"the five-hour meter stays at {meters['five_hour']}%; start the same command later")
        print(f"five-hour meter at {meters['five_hour']}%: waiting {wait / 60:g} min for the window "
              "(Ctrl-C is safe; the same command goes on later)", flush=True)
        sleep(wait)
        waited += wait


def block_lines(ctx, part_name):
    """The part's block lines of its rounds (a pilot's round is 0)."""
    return [b for b in ev.read_jsonl(ctx.root / "results" / BLOCKS_FILE) if b.get("part") == part_name and b.get("round")]


def drop(line, key):
    """The points a block took from the `key` meter, or None when they are not known (a reading is missing,
    or the meter was reset inside the block)."""
    before, after = line.get(f"{key}_before"), line.get(f"{key}_after")
    numbers = all(isinstance(x, int) and not isinstance(x, bool) for x in (before, after))
    return before - after if numbers and before >= after else None


def round_gate(ctx, cfg, s2, part_name, block):
    """A part with "whole_rounds" starts a round only when one like its dearest so far fits above the floor,
    so that the points, and not the results, decide how many rounds there are."""
    n = block["round"]
    if not part_of(s2, part_name).get("whole_rounds") or n < 2:
        return
    if any(r.get("part") == part_name and r.get("round") == n for r in read_runs(ctx)):
        return
    cost = {}
    for line in block_lines(ctx, part_name):
        cost[line["round"]] = cost.get(line["round"], 0) + (drop(line, "weekly") or 0)
    need = ROUND_MARGIN * max(cost.values(), default=0)
    weekly, floor = read_gemini(cfg)["weekly"], floor_now(s2)
    if weekly - need < floor:
        raise Stop(3, f"round {n} may need {need:g} points and Gemini weekly is at {weekly}%, so a whole round does not "
                      f"fit above the {floor}% floor")


# -- plan --------------------------------------------------------------------

def make_item(ctx, cfg, tasks, part, cell, task, repeat):
    if task not in tasks:
        raise ev.EvalError(f"part {part} names task {task!r}, which is not built")
    return {"run_id": ab.run_id_of(ctx, cfg, tasks[task], cell, repeat), "task": task, "cell": cell,
            "repeat": repeat, "pools": ab.cells_of(cfg)[cell]["pools"], "part": part,
            "task_hash": tasks[task]["task_hash"]}


def blocks_of(ctx, cfg, s2, part_name, pilot):
    """[{"block", "round", "cell", "anchor", "items"}] of a part in run order, done runs included."""
    part, tasks = part_of(s2, part_name), ev.load_tasks(ctx)
    out = []
    if pilot:
        for cell in part["orders"][0]:
            items = [make_item(ctx, cfg, tasks, part_name, cell, t, 0) for t in part["pilot_tasks"]]
            out.append({"block": f"{part_name}-pilot-{cell}", "round": 0, "cell": cell, "anchor": False,
                        "items": items})
        return out
    anchors = s2["anchors"]
    for n in range(1, part["rounds"] + 1):
        repeat = part["anchor_base"] + n
        items = [make_item(ctx, cfg, tasks, part_name, anchors["cell"], t, repeat) for t in anchors["tasks"]]
        out.append({"block": f"{part_name}-r{n}-anchor", "round": n, "cell": anchors["cell"], "anchor": True,
                    "items": items})
        for cell in part["orders"][(n - 1) % len(part["orders"])]:
            items = [make_item(ctx, cfg, tasks, part_name, cell, t, n) for t in part["tasks"]]
            out.append({"block": f"{part_name}-r{n}-{cell}", "round": n, "cell": cell, "anchor": False,
                        "items": items})
    return out


def read_runs(ctx):
    return ev.read_jsonl(ctx.root / "results" / ab.RUNS_FILE)


def pending(ctx, blocks):
    """(blocks with only the runs still to make, exhausted run ids)."""
    done, failed = set(), {}
    for r in read_runs(ctx):
        if r.get("valid"):
            done.add(r.get("run_id"))
        elif r.get("invalid_reason") != "quota":
            failed[r.get("run_id")] = failed.get(r.get("run_id"), 0) + 1
    limit = ctx.harness["max_retries_invalid"]
    out, exhausted = [], []
    for b in blocks:
        left = []
        for item in b["items"]:
            if item["run_id"] in done:
                continue
            if failed.get(item["run_id"], 0) > limit:
                exhausted.append(item["run_id"])
            else:
                left.append(item)
        if left:
            out.append(dict(b, items=left))
    return out, exhausted


def held(ctx, cfg, s2, part_name, fp):
    """Why the part must not start again under this fingerprint, or None. A run of the part, pilot included,
    that ended on a stop fault, or two anchor runs in a row that failed or timed out: the same setup gives
    the same again and only spends the meter. Invalid anchor runs are made again, so they do not count."""
    mine = [r for r in read_runs(ctx) if r.get("part") == part_name and r.get("fingerprint") == fp]
    for r in mine:
        if r.get("invalid_reason") in STOP_FAULTS:
            return f"run {r['run_id']} ended with {r['invalid_reason']}"
    anchors = [r for r in mine if r.get("cell") == s2["anchors"]["cell"]][-2:]
    if len(anchors) == 2 and all(r.get("valid") and anchor_bad(ctx, cfg, r) for r in anchors):
        return "the last two anchor runs failed"
    return None


def models_needed(cfg, s2, part):
    """The ids agy must list for a part. A helper tier's own id (gemini-4-hydrogen-tiered-high) is not
    listed by `agy models`; its relay's is. An Orchestrator needs its planner, its executor and its --model id."""
    def ids(c):
        if c["kind"] == orch.KIND:
            return [c["planner"], c["executor"], orch.model_arg(c)]
        return [c["relay_model"] if c["kind"] == "helper" else c["model_id"]]
    cells = list(part["cells"].values()) + [ab.cells_of(cfg)[s2["anchors"]["cell"]]]
    return sorted({m for c in cells for m in ids(c)})


def check_models(ctx, cfg, s2, part_name):
    """A short hash of the models agy lists now (no model call). Refuses when an id the part needs is
    missing, or when the list is not the one the part's last run was made with and no dated note accepted
    it (its hash in the stage's "models_noted")."""
    listed = sorted(ab.list_models(cfg))
    missing = [m for m in models_needed(cfg, s2, part_of(s2, part_name)) if m not in listed]
    if missing:
        raise ev.EvalError(f"agy no longer lists {', '.join(missing)}, which part {part_name} needs")
    digest = ev.sha256_bytes("\n".join(listed).encode("utf-8"))[:12]
    before = [r["models_hash"] for r in read_runs(ctx) if r.get("part") == part_name and r.get("models_hash")]
    if before and before[-1] != digest and part_of(s2, part_name).get("whole_rounds"):
        raise ev.EvalError(f"agy's model list changed since the last run of part {part_name}: its rounds are not mixed, so "
                           "the rest is not run")
    if before and before[-1] != digest and digest not in (s2.get("models_noted") or []):
        raise ev.EvalError(f"agy's model list changed since the last run of part {part_name} ({before[-1]} to {digest}); "
                           "it needs a dated note, and the new hash in models_noted")
    return digest


def cmd_plan(ctx, cfg, s2, args):
    blocks, exhausted = pending(ctx, blocks_of(ctx, cfg, s2, args.part, args.pilot))
    if args.json:
        print(json.dumps(blocks))
    else:
        total = sum(len(b["items"]) for b in blocks)
        print(f"part {args.part}{' pilot' if args.pilot else ''}: {total} runs missing in {len(blocks)} blocks"
              + (f"; {len(exhausted)} exhausted their retries" if exhausted else ""))
        for b in blocks:
            print(f"  {b['block']}: {', '.join(i['task'] for i in b['items'])}")
    return 0


# -- runs --------------------------------------------------------------------

def helper_policy(cfg, task, cell, prompt):
    tools = cfg["tools_files"] if task["delivery"] == "files" else cfg["tools_inline"]
    digest = hashlib.sha256(prompt.strip().encode()).hexdigest()
    return {"v": 2, "chat_models": [cell["relay_model"]], "call_cap": cell.get("call_cap", 400),
            "roles": {"chat": {"tools": ["invoke_subagent"], "answer": "allow",
                               "invoke": {"types": [cell["helper_type"]], "max": 1, "prompt_sha256": digest}},
                      "helper": {"v1": True, "tools": tools}}}


def own_logs(ctx, before, wd):
    """{conversation id: hook log lines} of the new conversations that ran in `wd`."""
    hook_dir, want, out = ctx.work_dir / "hooklogs", os.path.realpath(wd), {}
    for name in sorted(ab.hook_log_names(ctx) - before):
        lines = ev.read_jsonl(hook_dir / name)
        if any(os.path.realpath(x["cwd"]) == want for x in lines if x.get("cwd")):
            out[name[:-len(".jsonl")]] = lines
    return out


def judge_helper_run(ctx, cfg, cell, out, timed_out, logs, markers):
    """(reason, data, facts) of a relay run; reason None = valid. A run whose relay started no helper is
    a fault: the tier's model never ran. "timeout" is turned into a result by the caller."""
    facts = {"helpers": 0, "helper_models": [], "relay_same": None}
    if timed_out:
        return "timeout", None, facts
    try:
        data = json.loads(out)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return "json_parse", None, facts
    if data.get("finished_reason") == "print_timeout":
        return "timeout", data, facts            # agy ends by itself at --print-timeout, before the bench's kill
    if data.get("status") != "SUCCESS":
        err = str(data.get("error") or "").lower()
        return ("quota" if any(w in err for w in ab.QUOTA_WORDS) else "status_error"), data, facts
    chat = data.get("conversation_id")
    if chat not in logs:
        return "no_hook_log", data, facts
    if any(x.get("modelName") != cell["relay_model"] for x in logs[chat]):
        return "relay_model_mismatch", data, facts
    others = {c: lines for c, lines in logs.items() if c != chat}
    facts["helpers"] = len(others)
    facts["helper_models"] = sorted({x.get("modelName") or "?" for lines in others.values() for x in lines})
    if len(others) > 1:
        return "extra_helper", data, facts
    if not others:
        return "no_helper", data, facts
    helper = next(iter(others))
    if facts["helper_models"] != [cell["model_id"]]:
        return "model_mismatch", data, facts
    try:
        if store.chat_of(helper) != chat:
            return "helper_of_another_chat", data, facts
        texts = store.texts(helper)
        facts["usage"] = store.usage(helper)
        facts["relay_usage"] = store.usage(chat)
    except store.StoreError:
        return "no_store_record", data, facts
    answer = next((t for t in reversed(texts) if ev.extract_block(t, markers) is not None),
                  texts[-1] if texts else "")
    if not answer.strip():
        return "no_output", data, facts
    facts["answer"] = answer
    facts["relay_same"] = (ev.extract_block(str(data.get("response") or ""), markers)
                           == ev.extract_block(answer, markers))
    return None, data, facts


def run_helper(ctx, cfg, task, item, version, meters_before, extra):
    """One relay run end to end, recorded like a stage 1 run."""
    cell, rid = ab.cells_of(cfg)[item["cell"]], item["run_id"]
    wd = ev.prepare_workdir(ctx, task, rid)
    policy = ctx.work_dir / "policy" / (wd.name + ".json")
    counters = [ctx.work_dir / "callcount" / (wd.name + end) for end in ("", ".helpers", ".chat")]
    try:
        prompt = ev.read_text(task["dir"] / "prompt.md").strip()
        policy.parent.mkdir(parents=True, exist_ok=True)
        policy.write_text(json.dumps(helper_policy(cfg, task, cell, prompt)), encoding="utf-8")
        argv = ab.agy_argv(cfg) + ["--agent", "bench-relay", "--model", cell["relay_model"],
                                   "--settings", json.dumps(cfg["settings"]), "--output-format", "json",
                                   "--print-timeout", f"{cfg['print_timeout_s']}s",
                                   "-p=" + RELAY_PROMPT.format(helper_type=cell["helper_type"], task=prompt)]
        before = ab.hook_log_names(ctx)
        limit = cfg["print_timeout_s"] + cfg.get("kill_grace_s", ab.GRACE_DEFAULT_S)
        out, timed_out, duration = ab.start_agy(cfg, argv, wd, limit)
        logs = own_logs(ctx, before, wd)
        reason, data, facts = judge_helper_run(ctx, cfg, cell, out, timed_out, logs, ctx.harness["answer_markers"])
    finally:
        shutil.rmtree(wd, ignore_errors=True)
        for path in (policy, *counters):
            path.unlink(missing_ok=True)
    result = None if reason else "ok"
    if reason == "timeout":
        reason, result = None, "timeout"
    usage, relay = facts.get("usage") or {}, facts.get("relay_usage") or {}
    lines = [x for ls in logs.values() for x in ls]
    rec = {"ts": ev.now(), "run_id": rid, "task": item["task"], "task_hash": task["task_hash"],
           "cell": item["cell"], "repeat": item["repeat"], "model_id": cell["model_id"], "pools": item["pools"],
           "agy_version": version, "valid": reason is None, "invalid_reason": reason,
           "result": result,
           **{k: usage.get(k) for k in store.USAGE_FIELDS},
           "relay_input_tokens": relay.get("input_tokens"), "relay_output_tokens": relay.get("output_tokens"),
           "relay_cache_read_tokens": relay.get("cache_read_tokens"),
           "helpers": facts["helpers"], "helper_models": facts["helper_models"], "relay_same": facts["relay_same"],
           "duration_s": round(duration, 2),
           "tool_calls": sum(1 for x in lines if x.get("event") == "PreToolUse"),
           "denied_tool_calls": sum(1 for x in lines if x.get("decision") == "deny"),
           "meters_before": meters_before, "meters_after": ab.weekly_after(cfg, item["pools"]), **extra}
    ev.append_jsonl(ctx.root / "results" / ab.RUNS_FILE, rec)
    for conv in logs:
        ev.append_jsonl(ctx.private / ab.PRIVATE_RUNS_FILE, {"run_id": rid, "conversation_id": conv})
    if result == "ok":
        answer = facts["answer"]
        block = ev.extract_block(answer, ctx.harness["answer_markers"])
        ev.write_json_atomic(ctx.private / "agy-answers" / f"{rid}.json",
                             {"run_id": rid, "result": answer, "block": block, "usage": usage,
                              "relay_response": str(data.get("response") or "")})
        if task["grading_type"] == "code":
            ab.score_code(ctx, task, rid, block)
    return rec


def check_needs(ctx, s2, part):
    """The P0 probes a part needs must have passed on the pinned agy."""
    path = ctx.private / PART_REPORT
    found = ev.read_json(path).get("probes", {}) if path.is_file() else {}
    missing = [n for n in part.get("needs") or []
               if (found.get(n) or {}).get("status") != "PASS" or found[n].get("agy") != s2["agy_pin"]]
    if missing:
        raise ev.EvalError(f"P0 has not passed for: {', '.join(missing)} on agy {s2['agy_pin']} (run agy_p0.py first)")


def confirmed_once(ctx, filename, key, lines, word, error, ask=input):
    """The owner's one-time confirmation in Terminal, kept in private/<filename>."""
    path = ctx.private / filename
    if path.is_file() and ev.read_json(path).get(key) is True:
        return
    answer = ""
    if sys.stdin.isatty():
        for line in lines:
            print(line)
        answer = ask(f"Type {word} when it is so, anything else to stop: ").strip().lower()
    if answer != word:
        raise ev.EvalError(error)
    ev.write_json_atomic(path, {key: True, "ts": ev.now()})


def check_telemetry(ctx, ask=input):
    """Real material leaves only after the owner confirmed that agy's Enable Telemetry is off (the switch
    is saved with the account, so nothing here can read it). Asked once, in Terminal."""
    confirmed_once(ctx, TELEMETRY_FILE, "off",
                   ("This sends your own task material to Google. In agy, open /config and look at Enable Telemetry.",),
                   "off", "Enable Telemetry is not confirmed as off, so nothing was sent", ask)


def check_credits(ctx, ask=input):
    """No run may spend bought AI credits after the plan's quota: the owner confirmed AI Credit Overages is
    Never. Asked once, in Terminal."""
    confirmed_once(ctx, CREDITS_FILE, "never",
                   ("In agy, open /config and look at AI Credit Overages. It must be Never, so that no run costs money.",),
                   "never", "AI Credit Overages is not confirmed as Never, so nothing was started", ask)


def check_material(ctx, tasks, ask=input):
    """A task whose material never went to Google is named, and the owner approves it, before it is sent."""
    sent = {r.get("task") for r in read_runs(ctx) if r.get("valid")}
    new = sorted(set(tasks) - sent)
    if not new:
        return
    for task in new:
        answer = ""
        if sys.stdin.isatty():
            print(f"The material of {task} was never sent to Google before.")
            answer = ask(f"Type yes to send {task}, anything else to stop: ").strip().lower()
        if answer != "yes":
            raise ev.EvalError(f"the material of {task} is not approved, so nothing was sent")


def anchor_failed(ctx, cfg, rid):
    scores = [s for s in ev.read_jsonl(ctx.root / "results" / ab.SCORES_FILE) if s.get("run_id") == rid]
    return bool(scores) and not scores[-1].get("passed")


def anchor_bad(ctx, cfg, rec):
    """Whether an anchor run gave no pass: no result, a timeout, or a failed grade."""
    return not rec["valid"] or rec.get("result") == "timeout" or anchor_failed(ctx, cfg, rec["run_id"])


def refuse_orchestrators(cfg, blocks):
    """`run` cannot start an Orchestrator cell yet: as a direct run it would take whatever pair the owner saved."""
    cells = ab.cells_of(cfg)
    found = sorted({i["cell"] for b in blocks for i in b["items"] if cells[i["cell"]].get("kind") == orch.KIND})
    if found:
        raise ev.EvalError(f"`run` does not start Orchestrator cells yet: {', '.join(found)}")


def cmd_run(ctx, cfg, s2, args, sleep=time.sleep):
    part = part_of(s2, args.part)
    with ev.exclusive_lock(ctx.root / "results" / ab.LOCK_FILE):
        cfg = pinned(ctx, cfg, s2)
        run_cfg = part_cfg(ctx, cfg, part)
        check_needs(ctx, s2, part)
        check_telemetry(ctx)
        check_credits(ctx)
        setup(ctx, cfg)
        models = check_models(ctx, cfg, s2, args.part)      # an agy start: it writes its built-in checksum first
        frozen = Frozen(ctx)
        tasks, version = ev.load_tasks(ctx), s2["agy_pin"]
        why = held(ctx, cfg, s2, args.part, frozen.id)
        if why:
            raise ev.EvalError(f"{why} under this same setup, so nothing is started: find the cause first")
        blocks, exhausted = pending(ctx, blocks_of(ctx, cfg, s2, args.part, args.pilot))
        refuse_orchestrators(cfg, blocks)
        check_material(ctx, [i["task"] for b in blocks for i in b["items"]])
        total = sum(len(b["items"]) for b in blocks)
        print(f"part {args.part}{' pilot' if args.pilot else ''}: {total} runs to make, setup {frozen.id}, "
              f"models {models}", flush=True)
        made, code, anchors_bad = 0, 0, 0
        priced, series = bool(args.pilot and part.get("references")), []
        for b in blocks:
            start, made_here, broken, began = None, [], True, time.time()
            logs_before = ab.hook_log_names(ctx)
            models = check_models(ctx, cfg, s2, args.part)
            try:
                round_gate(ctx, cfg, s2, args.part, b)
                if priced and not series:
                    series = meter_series(ctx, cfg, "start", series_s(SERIES_START_S)) or [None]
                for item in b["items"]:
                    meters = meter_gate(cfg, s2, args.part, read_runs(ctx), args.pilot, sleep)
                    start = start or meters
                    frozen.check()
                    cell = ab.cells_of(cfg)[item["cell"]]
                    extra = {"part": args.part, "round": b["round"], "block": b["block"], "pilot": bool(args.pilot),
                             "agent": part.get("agent", "eval-runner"), "fingerprint": frozen.id, "models_hash": models,
                             "weekly_before": meters["weekly"], "five_hour_before": meters["five_hour"]}
                    rec = one_run(ctx, run_cfg, tasks[item["task"]], item, cell, version, meters, extra)
                    made += 1
                    made_here.append(item["run_id"])
                    print(f"  {made}/{total} {item['cell']} {item['task']}: "
                          + ("ok" if rec["valid"] else f"invalid ({rec['invalid_reason']})")
                          + f", {rec['duration_s']:.0f} s", flush=True)
                    frozen.check()
                    if rec["invalid_reason"] == "quota":
                        raise Stop(3, "agy reported a quota error")
                    if priced:
                        meter_series(ctx, cfg, item["run_id"], series_s(SERIES_AFTER_S))
                    if part.get("agent") == "default" and rec["valid"]:
                        why = hand_check(read_runs(ctx), args.part, rec)
                        if why:
                            raise Stop(5, why)
                    if rec["invalid_reason"] in STOP_FAULTS:
                        raise Stop(4, f"{rec['invalid_reason']}: a model or a helper is not the one this part measures. "
                                      "Do not start the command again before the cause is known")
                    if b["anchor"]:
                        anchors_bad = anchors_bad + 1 if anchor_bad(ctx, cfg, dict(rec, run_id=item["run_id"])) else 0
                        if anchors_bad >= 2:
                            raise Stop(4, "two anchor runs in a row failed: a model or the setup may have changed")
                broken = False
            except Stop as stop:
                broken = False
                print(f"agy_stage2: stopped: {stop}", flush=True)
                code = stop.code
            finally:
                if made_here:
                    mine = {n[:-len(".jsonl")] for n in ab.hook_log_names(ctx) - logs_before}
                    close_block(ctx, cfg, args.part, b, start, made_here, frozen.id, interrupted=broken,
                                foreign=foreign_chats(ctx, began, mine))
            if code:
                break
    print(f"agy_stage2: part {args.part}{' pilot' if args.pilot else ''}: {made} of {total} runs made"
          + (f"; {len(exhausted)} run ids exhausted their retries" if exhausted else ""))
    return code


def part_cfg(ctx, cfg, part):
    """cfg for the runs of a part. "agent": "default" runs agy's own default agent (no --agent); agy_bench puts the
    runner's instructions, which the bench's own agent carries as its system prompt, at the top of the task message."""
    agent = part.get("agent", "eval-runner")
    if agent == "eval-runner":
        return cfg
    if agent != "default":
        raise ev.EvalError(f"a part's agent is eval-runner or default, not {agent!r}")
    if any(c["kind"] == "helper" for c in part["cells"].values()):
        raise ev.EvalError("a part with agy's default agent has no helper cells")
    return dict(cfg, agent=None)


DRIFT = 0.02        # a first call this much larger or smaller than round 1's of the same cell and task: the start moved


def hand_check(runs, part_name, rec):
    """Why a default-agent part stops after this run for a look by hand, or None. Once at its first refused tool call
    (the run stays valid; its hook log is read before the part goes on), and whenever the first model call of a cell
    and task is more than 2% off the earliest one of the part (agy's start text moved)."""
    mine = [r for r in runs if r.get("part") == part_name and r.get("run_id") != rec["run_id"] and not r.get("pilot")]
    if rec.get("denied_tool_calls") and not any(r.get("denied_tool_calls") for r in mine):
        return (f"the first refused tool call of part {part_name} ({rec['denied_tool_calls']} in run {rec['run_id']}, which "
                "counts): read its hook log, then start the same command again")
    first = [r["first_call_tokens"] for r in mine if r.get("cell") == rec.get("cell") and r.get("task") == rec.get("task")
             and isinstance(r.get("first_call_tokens"), int)]
    size = rec.get("first_call_tokens")
    if first and isinstance(size, int) and abs(size - first[0]) > DRIFT * first[0]:
        return (f"the first model call of {rec['cell']} on {rec['task']} has {size} tokens, the part's first had {first[0]}: "
                "agy's start text moved; find why before the part goes on")
    return None


def one_run(ctx, cfg, task, item, cell, version, meters, extra):
    before = {"gemini": meters["weekly"]}
    run = run_helper if cell["kind"] == "helper" else ab.run_one
    return run(ctx, cfg, task, item, version, before, extra)


def series_s(default):
    return float(os.environ.get("AGY_STAGE2_SERIES_S") or default)


def close_block(ctx, cfg, part, b, start, run_ids, fp, interrupted=False, foreign=0):
    """One line per block: the meters before and after it, whether a run was cut off in it, and how many chats of
    the owner changed in it."""
    try:
        end = read_gemini(cfg)
    except ev.EvalError:
        end = {}
    ev.append_jsonl(ctx.root / "results" / BLOCKS_FILE, {
        "interrupted": interrupted, "foreign_chats": foreign, "ts": ev.now(), "part": part, "block": b["block"], "round": b["round"], "cell": b["cell"],
        "runs": len(run_ids), "weekly_before": start["weekly"], "weekly_after": end.get("weekly"),
        "five_hour_before": start["five_hour"], "five_hour_after": end.get("five_hour"), "fingerprint": fp})


# -- report ------------------------------------------------------------------

def graded_runs(ctx, cfg, part_name):
    """The part's current, non-pilot run lines, each with "passed" and "score" (None = not graded)."""
    actx, tasks = ab.AgyCtx(ctx.root), ev.load_tasks(ctx)
    scores = ev.scores_by_run(actx)
    out = []
    for r in ev.read_jsonl(actx.runs_path):
        if r.get("part") != part_name or r.get("pilot") or not ab.is_current(actx, cfg, tasks, r):
            continue
        passed = score = None
        if r.get("valid") and r.get("result") == "timeout":
            passed, score = False, 0.0
        elif r.get("valid"):
            eff = ev.effective(actx, tasks[r["task"]], r["run_id"], scores)
            score, passed = eff if eff else (None, None)
        out.append(dict(r, passed=passed, score=score))
    return out


def ratio(a, b):
    return a / b if a and b else None


def anchors_of(runs, anchor_cell):
    """(passes of the graded anchor runs, steady): at least 3 graded, and at most 1 in 4 (and one) failed."""
    anchors = [r["passed"] for r in runs if r["cell"] == anchor_cell and r.get("valid") and r["passed"] is not None]
    return anchors, len(anchors) >= 3 and anchors.count(False) <= max(1, len(anchors) // 4)


def compare(runs, tasks, cell, ref):
    """The paired score difference of two cells (cell minus ref), pairs by task and round. verdict: "gain" (at
    least MARGIN, and above 0 at the 5% bound), "loss" (the mirror), "no gain" (the 95% bound is under MARGIN),
    else "unclear"; None when a task has fewer than 2 pairs."""
    score = {(r["cell"], r["task"], r["round"]): r["score"] for r in runs if r.get("score") is not None}
    rounds = sorted({r["round"] for r in runs})
    means, parts = [], []
    for task in tasks:
        d = [score[cell, task, n] - score[ref, task, n] for n in rounds
             if (cell, task, n) in score and (ref, task, n) in score]
        if len(d) < 2:
            return None
        means.append(statistics.mean(d))
        parts.append(statistics.variance(d) / len(d))
    diff, se = statistics.mean(means), math.sqrt(sum(parts)) / len(tasks)
    low, high = diff - 1.645 * se, diff + 1.645 * se
    verdict = ("gain" if diff >= MARGIN - EPS and low > EPS else "loss" if diff <= -MARGIN + EPS and high < -EPS
               else "no gain" if high < MARGIN - EPS else "unclear")
    return {"diff": diff, "se": se, "low": low, "high": high, "verdict": verdict, "not_worse": low > -MARGIN + EPS,
            "gap_seen_4_in_5": max(MARGIN, 1.645 * se) + 0.85 * se}


def family(model_id):
    return re.sub(r"-(low|medium|high|xhigh)$", "", model_id)


def weighted(run, weights):
    """A run's tokens as input tokens, or None when one count is missing."""
    counts = [run.get(k) for k in ("input_tokens", "cache_read_tokens", "output_tokens")]
    if not all(isinstance(x, int) for x in counts):
        return None
    return counts[0] + weights[0] * counts[1] + weights[1] * counts[2]


def cost_of(runs, cell, model_id, prices):
    """What a run of the cell costs: weekly points per run under both weightings ("points": one number each),
    the first one per passed run, and the tokens. `prices` {model family: [points per million weighted tokens
    under each weighting]}; without its family's price a cell has no points."""
    mine = [r for r in runs if r["cell"] == cell and r.get("valid")]
    price, points, tokens = prices.get(family(model_id)), [], None
    for n, weights in enumerate(WEIGHTS):
        values = [x for x in (weighted(r, weights) for r in mine) if x is not None]
        mean = statistics.mean(values) if values else None
        tokens = mean if n == 0 else tokens
        points.append(mean * price[n] / 1e6 if mean is not None and price else None)
    graded = [r for r in mine if r["passed"] is not None]
    rate = sum(1 for r in graded if r["passed"]) / len(graded) if graded else None
    return {"points": points, "per_pass": points[0] / rate if points[0] is not None and rate else None, "tokens": tokens,
            "seconds": statistics.median([r["duration_s"] for r in mine if isinstance(r.get("duration_s"), (int, float))] or [0]) or None}


def cheaper(a, b):
    """Whether cost `a` is clearly below cost `b`: at least 25% lower under both weightings."""
    return all(x is not None and y and x / y <= CHEAPER + EPS for x, y in zip(a["points"], b["points"]))


def measured_prices(rows, runs):
    """What the pilot says a token costs. `rows` is the meter log, `runs` the pilot's valid run lines in order.
    [{"run_id", "family", "points", "price": [per million weighted tokens, under each weighting]}], points None when
    no reading of a run could be decoded. The base is the last reading before the first run, best in a five-hour window that is not used yet. A run's real use
    is the highest decoded one that is not below the run before it and lies within a factor of 2.5 of what
    its tokens would cost at PRIOR_PRICE: that tells a hold of (1, 4) from a point of real use."""
    start = [r for r in rows if r["label"] == "start"]
    if not start:
        return []
    base, total, out = start[-1], 0.0, []
    # A five-hour window that nobody used yet has no fixed end: its first use sets it.
    window = base["five_hour_reset"] if base["five_hour_used"] else next(
        (r["five_hour_reset"] for r in rows if runs and r["label"] == runs[0]["run_id"]), None)
    for run in runs:
        guess = weighted(run, WEIGHTS[0])
        seen = [use for r in rows if r["label"] == run["run_id"] and r["weekly_reset"] == base["weekly_reset"]
                and r["five_hour_reset"] == window
                for use, _, _ in decode((base["weekly_used"], base["five_hour_used"]), (r["weekly_used"], r["five_hour_used"]))]
        fit = [use - total for use in seen if guess and guess * PRIOR_PRICE / 1e6 / 2.5 <= use - total <= guess * PRIOR_PRICE / 1e6 * 2.5]
        points = max(fit, default=None)
        out.append({"run_id": run["run_id"], "cell": run["cell"], "family": family(run["model_id"]), "points": points,
                    "price": [points / weighted(run, w) * 1e6 for w in WEIGHTS] if points is not None else None})
        total += points if points is not None else 0.0
        if points is None:
            break                                            # later runs would count this one's use as theirs
    return out


def cmd_prices(ctx, cfg, s2, args):
    """The pilot's price per family and how far the runs agree (the plan's 15% rule)."""
    part = part_of(s2, args.part)
    ids = {i["run_id"] for b in blocks_of(ctx, cfg, s2, args.part, True) for i in b["items"]}
    runs = [r for r in read_runs(ctx) if r.get("run_id") in ids and r.get("valid") and r.get("pilot")]
    found = measured_prices(ev.read_jsonl(ctx.private / METER_LOG), runs)
    for x in found:
        print(f"{x['cell']}: " + ("not decoded" if x["points"] is None else
              f"{x['points']:.4f} points, {x['price'][0]:.3f} or {x['price'][1]:.3f} per million weighted tokens"))
    known = [x for x in found if x["points"] is not None]
    families = sorted({x["family"] for x in known})
    print("prices: " + json.dumps({f: [round(statistics.mean(x["price"][n] for x in known if x["family"] == f), 3)
                                       for n in range(len(WEIGHTS))] for f in families}))
    for f in families:
        mine = [x["price"][0] for x in known if x["family"] == f]
        print(f"{f}: {len(mine)} runs, spread {(max(mine) / min(mine) - 1) * 100:.0f}%")
    print(f"decoded {len(known)} of {sum(len(b['items']) for b in blocks_of(ctx, cfg, s2, args.part, True))} pilot runs of part {args.part}"
          + ("" if part.get("references") else " (not a comparison part)"))
    return 0


def whole_rounds(runs, cells, tasks):
    """The rounds in which every cell has a scored run of every task."""
    have = {(r["round"], r["cell"], r["task"]) for r in runs if r.get("score") is not None}
    return sorted(n for n in {r["round"] for r in runs} if all((n, c, t) in have for c in cells for t in tasks))


def decide_c(runs, part, anchor_cell, prices):
    """Part C's rule: what each cell scores, what it costs, and the cell to choose for hard planning work. Whole
    rounds count only, at least MIN_ROUNDS of them. The first cell (the incumbent) stays unless another one is a
    gain against it, or is within 0.05 of the best and clearly cheaper than it. Of several that are a gain and
    within 0.05 of the best, the cheapest when it is clearly cheaper, else the first listed."""
    cells, tasks = part["orders"][0], part["tasks"]
    base = cells[0]
    anchors, steady = anchors_of(runs, anchor_cell)
    rounds = whole_rounds(runs, cells, tasks)
    out = {"anchors": f"{sum(anchors)}/{len(anchors)}", "anchors_steady": steady, "rounds": rounds,
           "measured": len(rounds) >= MIN_ROUNDS, "cells": {}, "against": {}, "choose": None}
    inside = [r for r in runs if r["round"] in rounds and r["cell"] in cells]
    for cell in cells:
        means = [statistics.mean(v) if v else None for v in (
            [r["score"] for r in inside if r["cell"] == cell and r["task"] == task and r.get("score") is not None] for task in tasks)]
        out["cells"][cell] = {"mean": statistics.mean(means) if None not in means else None, "task_means": dict(zip(tasks, means)),
                              "cost": cost_of(inside, cell, part["cells"][cell]["model_id"], prices)}
    for ref in part["references"]:
        out["against"][ref] = {}
        for cell in cells:
            if cell != ref:
                c = compare(inside, tasks, cell, ref) if out["measured"] else None
                a, b = out["cells"][cell]["cost"], out["cells"][ref]["cost"]
                out["against"][ref][cell] = dict(c or {"verdict": "not measured"}, cheaper=cheaper(a, b), dearer=cheaper(b, a))
    if out["measured"] and steady:
        mean = {c: out["cells"][c]["mean"] for c in cells}
        close = [c for c in cells if mean[c] >= max(mean.values()) - 0.05 - EPS]
        gain = [c for c in close if c != base and compare(inside, tasks, c, base)["verdict"] == "gain"]
        group = gain or [base] + [c for c in close if c != base]
        priced = [c for c in group if out["cells"][c]["cost"]["points"][0] is not None]
        low = min(priced, key=lambda c: out["cells"][c]["cost"]["points"][0], default=None)
        out["choose"] = low if low and cheaper(out["cells"][low]["cost"], out["cells"][group[0]]["cost"]) else group[0]
    return out


def decide_h(runs, part, stage1_passes, anchor_cell):
    """Part H's rule (pre-registration, "Decision rules"). {tier cell: {...}} from the graded runs;
    `stage1_passes` is {(model id, task): (passes, runs)}. Stage 1 was measured before Google's change of
    the model list (noted 2026-11-24), so it counts only when the anchors still pass: at least 3 graded, at most 1 failed."""
    out = {}
    anchors, steady = anchors_of(runs, anchor_cell)
    for tier, standin in part["pairs"].items():
        model = part["cells"][tier]["model_id"]
        mine = [r for r in runs if r["cell"] == tier]
        ok = {c: [r for r in runs if r["cell"] == c and r.get("valid") and r["passed"] is not None]
              for c in (tier, standin)}
        started = [r for r in mine if r.get("helpers")]
        wrong = [r for r in mine if r.get("invalid_reason") == "model_mismatch"
                 or (r.get("helpers") and r.get("helper_models") != [model])]
        measured = all(len(ok[c]) >= 6 for c in ok)
        confirmed = bool(started) and not wrong
        ratios = []
        for task in part["tasks"]:
            t, st = (statistics.median(v) if v else None for v in (
                [r["thinking_tokens"] for r in ok[c] if r["task"] == task and r.get("thinking_tokens")]
                for c in (tier, standin)))
            ratios.append(ratio(t, st))
        known = [x for x in ratios if x]
        gmean = math.exp(sum(math.log(x) for x in known) / len(known)) if len(known) == len(ratios) else None
        passes = {c: sum(1 for r in ok[c] if r["passed"]) for c in ok}
        no_gross = (measured and gmean is not None and 0.5 <= gmean <= 2
                    and abs(passes[tier] - passes[standin]) <= 2)
        stable = all(abs(sum(1 for r in ok[standin] if r["task"] == task and r["passed"])
                         - stage1_passes.get((part["cells"][standin]["model_id"], task), (0, 0))[0]) <= 1
                     for task in part["tasks"])
        out[tier] = {"model": model, "confirmed": confirmed, "measured": measured, "thinking_ratio": gmean,
                     "passes": passes[tier], "standin_passes": passes[standin], "graded": len(ok[tier]),
                     "standin_graded": len(ok[standin]), "no_gross_difference": no_gross,
                     "standin_as_in_stage1": stable,
                     "anchors": f"{sum(anchors)}/{len(anchors)}", "anchors_steady": steady,
                     "stage1_counts": bool(confirmed and no_gross and stable and measured and steady),
                     "relay_copies_same": sum(1 for r in ok[tier] if r.get("relay_same")),
                     "no_helper": sum(1 for r in mine if r.get("invalid_reason") == "no_helper"),
                     "timeouts": sum(1 for r in mine if r.get("result") == "timeout"),
                     "invalid": sum(1 for r in mine if not r.get("valid"))}
    return out


def stage1_passes(ctx, cfg):
    rows = ab.report_data(ctx, cfg, "1")["rows"]
    return {(cfg["cells"][r["cell"]]["model_id"], r["task"]): (r["passed"], r["scored"]) for r in rows}


def print_c(d):
    print(f"anchors {d['anchors']}" + ("" if d["anchors_steady"] else " (not steady: a model may have moved, no choice is made)"))
    rows = [[cell, ev.fmt(v["mean"], ".2f"), ev.fmt(v["cost"]["points"][0], ".3f"), ev.fmt(v["cost"]["points"][1], ".3f"),
             ev.fmt(v["cost"]["per_pass"], ".3f"), ev.fmt(v["cost"]["tokens"], ".0f"), ev.fmt(v["cost"]["seconds"], ".0f")]
            for cell, v in d["cells"].items()]
    print(ev.render(["cell", "score", "points/run", "other weights", "points/pass", "weighted tokens", "seconds"], rows, False))
    for ref, cells in d["against"].items():
        for cell, c in cells.items():
            gap = f" ({c['diff']:+.2f}, {c['low']:+.2f} to {c['high']:+.2f})" if "diff" in c else ""
            print(f"{cell} against {ref}: {c['verdict']}{gap}" + (", cheaper" if c["cheaper"] else ", dearer" if c["dearer"] else ""))
    gaps = [c["gap_seen_4_in_5"] for cells in d["against"].values() for c in cells.values() if "gap_seen_4_in_5" in c]
    if gaps:
        print(f"a true difference of {max(gaps):.2f} would be called a gain about 4 times in 5")
    if any(v["cost"]["points"][0] is None for v in d["cells"].values()):
        print("no price for some models yet: no saving can be called")
    print(f"whole rounds {len(d['rounds'])}" + ("" if d["measured"] else f" (fewer than {MIN_ROUNDS}: no verdict, no choice)"))
    print(f"choose: {d['choose'] or 'nothing'}")


def cmd_report(ctx, cfg, s2, args):
    part = part_of(s2, args.part)
    runs = graded_runs(ctx, cfg, args.part)
    cells = list(dict.fromkeys(c for order in part["orders"] for c in order))
    rows = []
    for cell in cells:
        for task in part["tasks"]:
            mine = [r for r in runs if r["cell"] == cell and r["task"] == task]
            valid = [r for r in mine if r.get("valid")]
            rows.append({"cell": cell, "task": task, "attempts": len(mine), "valid": len(valid),
                         "graded": sum(1 for r in valid if r["passed"] is not None),
                         "passed": sum(1 for r in valid if r["passed"]),
                         "median_thinking": ab.median_of(r.get("thinking_tokens") for r in valid),
                         "median_output": ab.median_of(r.get("output_tokens") for r in valid),
                         "denied": sum(r.get("denied_tool_calls") or 0 for r in valid)})
    data = {"part": args.part, "rows": rows}
    if args.part == "H":
        data["decision"] = decide_h(runs, part, stage1_passes(ctx, cfg), s2["anchors"]["cell"])
    if part.get("references"):
        data["decision_c"] = decide_c(runs, part, s2["anchors"]["cell"], s2.get("prices") or {})
    blocks = [b for b in ev.read_jsonl(ctx.root / "results" / BLOCKS_FILE) if b.get("part") == args.part]
    read = [b["weekly_before"] - b["weekly_after"] for b in blocks if isinstance(b.get("weekly_after"), int)]
    data["points"] = sum(d for d in read if d >= 0)
    data["reset_blocks"] = sum(1 for d in read if d < 0)      # the meter was reset inside the block: no cost known
    if args.json:
        print(json.dumps(data, sort_keys=True))
        return 0
    print(ev.render(["cell", "task", "valid", "passed", "think", "out", "denied"],
                    [[r["cell"], r["task"], f"{r['valid']}/{r['attempts']}", f"{r['passed']}/{r['graded']}",
                      ev.fmt(r["median_thinking"], ".0f"), ev.fmt(r["median_output"], ".0f"), str(r["denied"])]
                     for r in rows], False))
    print(f"weekly points over the part's blocks: {data['points']}"
          + (f" (without {data['reset_blocks']} blocks in which the meter was reset)" if data["reset_blocks"] else ""))
    if "decision_c" in data:
        print_c(data["decision_c"])
    for tier, d in (data.get("decision") or {}).items():
        print(f"{tier}: " + ", ".join(f"{k} {v if not isinstance(v, float) else round(v, 2)}" for k, v in d.items()))
    return 0


# -- CLI ---------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(prog="agy_stage2", description="stage 2 of the Antigravity measurement")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("pin", help="copy the installed agy into private/agy-bin")
    sp.add_argument("--source")
    sub.add_parser("setup", help="install the bench agents and the guard hook")
    for name in ("plan", "run", "report", "prices"):
        sp = sub.add_parser(name)
        sp.add_argument("--part", required=True)
        if name in ("plan", "run"):
            sp.add_argument("--pilot", action="store_true")
        if name in ("plan", "report"):
            sp.add_argument("--json", action="store_true")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        ctx = ev.Ctx()
        cfg, s2 = load(ctx)
        if args.cmd == "pin":
            return cmd_pin(ctx, cfg, s2, args)
        if args.cmd == "setup":
            setup(ctx, cfg)
            print(f"agy_stage2: installed under {ctx.work_dir} and {guarded_dir(ctx)}")
            return 0
        return {"plan": cmd_plan, "run": cmd_run, "report": cmd_report, "prices": cmd_prices}[args.cmd](ctx, cfg, s2, args)
    except (ev.EvalError, OSError) as e:
        print(f"agy_stage2: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("agy_stage2: interrupted; the running agy was killed. The same command goes on from here.",
              file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
