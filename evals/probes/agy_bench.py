#!/usr/bin/env python3
"""agy_bench  --  the Antigravity (agy) eval bench: one agy run per (task, cell, repeat).

Config and templates live under <evals>/agy/ (bench.json, eval-runner.md, eval_hook.py). Records
go to results/agy-runs.jsonl and results/agy-scores.jsonl; answers to private/agy-answers/. The
Claude instrument (results/runs.jsonl, results/scores.jsonl, private/answers/) is never written.

    python3 evals/probes/agy_bench.py setup                       # install the agent and the guard hook
    python3 evals/probes/agy_bench.py meters [--json]             # weekly and five-hour meters (agy -p /usage)
    python3 evals/probes/agy_bench.py models [--record [--date D]]   # NEW, GONE and UNMEASURED model ids (agy models)
    python3 evals/probes/agy_bench.py plan --stage N [--json]     # runs of stage N still missing; no model
    python3 evals/probes/agy_bench.py run --stage N [--cells a,b] [--max-runs K]   # the agy runs
    python3 evals/probes/agy_bench.py status [--json]             # valid and invalid counts per cell
    python3 evals/probes/agy_bench.py judge [--max-usd N] [--jobs N]   # judge-graded tasks, pinned judge (claude -p)
    python3 evals/probes/agy_bench.py report --stage N [--json|--md]   # passes, tokens, meters per task and cell
    python3 evals/probes/agy_bench.py sanitize                    # move conversation ids out of the public run lines

Exit codes: 0 done (nothing skipped or stopped); 2 an error (one line on stderr), also when the
global agy state (~/.gemini; AGY_BENCH_HOME overrides the home directory) changes during a `run`;
3 a stop line or a quota error left runs of the plan unstarted; 130 interrupted (Ctrl-C): the
running agy is killed and its run directory and policy removed.

A run id with 1 + harness max_retries_invalid invalid attempts (quota errors not counted) is
exhausted: plan never issues it again, and plan and status list it. Status, judge and report read
only the run lines whose run_id still matches the current harness version, task hash and cell.

Files under <evals>/private/work/ (never committed):

    .agents/agents/eval-runner.md   the agent (template with the harness runner system prompt)
    .agents/evalhook/eval_hook.py   the guard and the hook log writer, copied byte for byte
    .agents/hooks.json              the hooks agy runs for every run dir below this folder
    .agy-quiet                      the shared quiet marker: plugins inject no context below here
    hooklogs/<conversation>.jsonl   one line per hook event, written by the guard
    policy/<run dir name>.json      {"tools": [...]} for the run, removed after the run
    <run dir>/                      the material of one run, removed after the run

<evals>/private/agy-runs-private.jsonl holds {run_id, conversation_id} per run; the public run lines
carry no conversation id.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import statistics
import subprocess
import threading
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evalkit as ev  # noqa: E402

RUNS_FILE = "agy-runs.jsonl"
SCORES_FILE = "agy-scores.jsonl"
PRIVATE_RUNS_FILE = "agy-runs-private.jsonl"
QUIET_MARKER = ".agy-quiet"
GLOBAL_STATE_FILES = ("GEMINI.md", "config/hooks.json")
LOCK_FILE = ".agy-bench.lock"
GRACE_DEFAULT_S = 60
METER_TIMEOUT_S = 120
VERSION_TIMEOUT_S = 60
QUOTA_WORDS = ("quota", "resource_exhausted", "rate limit")
POOL_KEYS = (("Weekly", "weekly"), ("Five Hour", "five_hour"))


def bench_path(ctx):
    return ctx.root / "agy" / "bench.json"


def load_bench(ctx):
    path = bench_path(ctx)
    if not path.is_file():
        raise ev.EvalError(f"missing {path}")
    return ev.read_json(path)


def agy_argv(cfg):
    return shlex.split(cfg["agy_bin"])


def cells_of(cfg):
    """Every cell the bench knows: the stage 1 cells and those of the stage 2 parts (agy_stage2.py)."""
    cells = dict(cfg["cells"])
    parts = (cfg["stages"].get("2") or {}).get("parts") or {}
    for part in parts.values():
        cells.update(part.get("cells") or {})
    return cells


def agy_env(cfg):
    """The environment of an agy run: bench.json's "env" on top of the caller's."""
    return dict(os.environ, **(cfg.get("env") or {}))


def stage_of(cfg, stage):
    found = cfg["stages"].get(str(stage))
    if found is None:
        raise ev.EvalError(f"unknown stage {stage!r}; the bench has {sorted(cfg['stages'])}")
    if "cells" not in found:
        raise ev.EvalError(f"stage {stage} runs in parts: use probes/agy_stage2.py")
    for cell in found["cells"]:
        if cell not in cfg["cells"]:
            raise ev.EvalError(f"stage {stage} names cell {cell!r}, which bench.json does not define")
    return found


# -- setup -------------------------------------------------------------------

def setup(ctx, cfg, folder=None, quiet=True):
    """Install the agent, the hook and hooks.json under <folder>/.agents (idempotent). The default
    folder is private/work, which carries the quiet marker."""
    folder = folder or ctx.work_dir
    agents = folder / ".agents"
    (agents / "agents").mkdir(parents=True, exist_ok=True)
    (agents / "evalhook").mkdir(parents=True, exist_ok=True)
    template = ev.read_text(ctx.root / "agy" / "eval-runner.md")
    agent = template.replace("{SYSTEM_PROMPT}", ctx.harness["runner"]["system_prompt"])
    (agents / "agents" / "eval-runner.md").write_text(agent, encoding="utf-8")
    shutil.copyfile(ctx.root / "agy" / "eval_hook.py", agents / "evalhook" / "eval_hook.py")
    handler = {"type": "command", "command": "python3 ./evalhook/eval_hook.py", "timeout": 10}
    hooks = {"agy-bench": {"SessionStart": [handler], "Stop": [handler],
                           "PreToolUse": [{"matcher": "*", "hooks": [handler]}]}}
    (agents / "hooks.json").write_text(json.dumps(hooks, indent=2) + "\n", encoding="utf-8")
    if quiet:
        (folder / QUIET_MARKER).write_text(
            "agy eval runs below this folder: hooks inject no plugin context here.\n", encoding="utf-8")


# -- global agy state ----------------------------------------------------------

def agy_home():
    return Path(os.environ.get("AGY_BENCH_HOME") or Path.home())


def global_state(home):
    """sha256-12 of the global agy state the round freezes: the content (or "absent") of
    ~/.gemini/GEMINI.md and ~/.gemini/config/hooks.json, and the sorted plugin directory names."""
    gemini = Path(home) / ".gemini"
    state = {}
    for rel in GLOBAL_STATE_FILES:
        try:
            state[rel] = (gemini / rel).read_bytes().decode("utf-8", "replace")
        except FileNotFoundError:
            state[rel] = "absent"
    plugins = gemini / "config" / "plugins"
    state["plugins"] = (sorted(d.name for d in plugins.iterdir() if d.is_dir())
                        if plugins.is_dir() else [])
    return ev.sha256_bytes(ev.canon(state).encode("utf-8"))[:12]


def check_global_state(home, want, rid=None):
    now = global_state(home)
    if now != want:
        where = f"; run {rid} is recorded with the new state" if rid else ""
        raise ev.EvalError(f"global agy state changed ({want} -> {now}): {Path(home) / '.gemini'} "
                           f"GEMINI.md, config/hooks.json or config/plugins differ from the start of "
                           f"this invocation, so the bench stops{where}")


# -- meters ------------------------------------------------------------------

def read_meters(cfg):
    """{pool: {"weekly": int, "five_hour": int}} from `agy -p /usage`. Raises EvalError."""
    try:
        r = subprocess.run(agy_argv(cfg) + ["-p", "/usage"], capture_output=True, text=True,
                           timeout=METER_TIMEOUT_S, env=agy_env(cfg))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ev.EvalError(f"meters unreadable: {e}")
    if r.returncode != 0:
        raise ev.EvalError(f"meters unreadable: agy /usage exited {r.returncode}")
    meters = {}
    for line in r.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        pool = cfg["usage_pools"].get(parts[0].strip())
        pct = re.match(r"\s*(\d+)\s*%", parts[2])
        if pool is None or pct is None:
            continue
        for word, key in POOL_KEYS:
            if word in parts[1]:
                meters.setdefault(pool, {})[key] = int(pct.group(1))
    if not meters:
        raise ev.EvalError("meters unreadable: no pool line in agy /usage output")
    return meters


def cmd_meters(ctx, cfg, args):
    meters = read_meters(cfg)
    if args.json:
        print(json.dumps(meters, sort_keys=True))
    else:
        for pool in sorted(meters):
            print(f"{pool}: " + ", ".join(f"{k} {v}%" for k, v in sorted(meters[pool].items())))
    return 0


# -- models ------------------------------------------------------------------

MODELS_SEEN_FILE = "models-seen.json"
MODEL_ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]*")


def list_models(cfg):
    """The model ids `agy models` lists (no model call, no quota), in its order. agy 1.5.14 prints
    "<id>\\t<name>" lines after a "Fetching available models..." line; both streams are read and a
    line counts when its first field looks like a model id. Raises EvalError."""
    try:
        r = subprocess.run(agy_argv(cfg) + ["models"], capture_output=True, text=True,
                           timeout=VERSION_TIMEOUT_S, env=agy_env(cfg))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ev.EvalError(f"agy models failed: {e}")
    if r.returncode != 0:
        raise ev.EvalError(f"agy models failed (exit {r.returncode})")
    ids = []
    for line in (r.stdout + "\n" + r.stderr).splitlines():
        first = line.split("\t")[0].strip()
        if MODEL_ID_RE.fullmatch(first) and first not in ids:
            ids.append(first)
    if not ids:
        raise ev.EvalError("agy models listed no model id")
    return ids


def cmd_models(ctx, cfg, args):
    """NEW: listed now, never recorded. GONE: recorded, no longer listed. UNMEASURED: listed, used by
    no cell in bench.json. --record writes the current list to agy/models-seen.json."""
    listed = list_models(cfg)
    seen_path = ctx.root / "agy" / MODELS_SEEN_FILE
    seen = ev.read_json(seen_path) if seen_path.is_file() else {}
    recorded = set(seen.get("models") or [])
    measured = {c.get("model_id") for c in cfg["cells"].values()}
    groups = (("NEW", "listed by agy now, never recorded", sorted(set(listed) - recorded)),
              ("GONE", "recorded, no longer listed by agy", sorted(recorded - set(listed))),
              ("UNMEASURED", "listed by agy, used by no cell in bench.json",
               sorted(set(listed) - measured)))
    print(f"agy lists {len(listed)} models; recorded list: "
          + (f"{len(recorded)} models from {seen.get('recorded')}" if seen else "none yet"))
    for name, meaning, ids in groups:
        print(f"{name} ({len(ids)}): {meaning}")
        for mid in ids:
            print(mid)
    if args.record:
        date = args.date or time.strftime("%Y-%m-%d")
        ev.write_json_atomic(seen_path, {"recorded": date, "models": sorted(listed)})
        print(f"agy_bench: recorded {len(listed)} models in {seen_path}")
    return 0


# -- plan --------------------------------------------------------------------

def run_id_of(ctx, cfg, task, cell, repeat):
    return ev.compute_run_id(ctx.harness["harness_version"], task["id"], task["task_hash"],
                             ev.compute_cell_hash(cell, cells_of(cfg)[cell]), repeat)


def is_current(ctx, cfg, tasks, r):
    """True when the line's run_id is still the id of its task, cell and repeat under the current
    harness version, task hash and cell (evalkit's collect() drops the others the same way)."""
    task = tasks.get(r.get("task"))
    if not task or r.get("cell") not in cells_of(cfg) or not isinstance(r.get("repeat"), int):
        return False
    return run_id_of(ctx, cfg, task, r["cell"], r["repeat"]) == r.get("run_id")


def plan_items(ctx, cfg, stage_key, cells=None):
    """(items, exhausted): the runs of the stage that have no valid line yet, in task, cell,
    repeat order, and the runs left out because they used up their retries: 1 + harness
    max_retries_invalid invalid attempts, quota errors not counted."""
    stage = stage_of(cfg, stage_key)
    wanted = list(stage["cells"])
    if cells:
        unknown = [c for c in cells if c not in stage["cells"]]
        if unknown:
            raise ev.EvalError(f"cells not in stage {stage_key}: {', '.join(unknown)}")
        wanted = cells
    done, failed = set(), {}
    for r in ev.read_jsonl(ctx.root / "results" / RUNS_FILE):
        if r.get("valid"):
            done.add(r.get("run_id"))
        elif r.get("invalid_reason") != "quota":
            failed[r.get("run_id")] = failed.get(r.get("run_id"), 0) + 1
    max_retry = ctx.harness["max_retries_invalid"]
    tasks = ev.load_tasks(ctx)
    items, exhausted = [], []
    for tid in sorted(tasks):
        task = tasks[tid]
        if task["phase"] != stage["phase"]:
            continue
        for cell in wanted:
            pools = list(cfg["cells"][cell]["pools"])
            reps = stage["repeats"]
            count = reps.get(pools[0], reps.get("default", 1))
            for repeat in range(1, count + 1):
                rid = run_id_of(ctx, cfg, task, cell, repeat)
                if rid in done:
                    continue
                if failed.get(rid, 0) > max_retry:
                    exhausted.append({"run_id": rid, "task": task["id"], "cell": cell,
                                      "repeat": repeat, "attempts": failed[rid]})
                    continue
                items.append({"run_id": rid, "task": task["id"], "cell": cell,
                              "repeat": repeat, "pools": pools,
                              "task_hash": task["task_hash"]})
    return items, exhausted


def exhausted_line(e):
    return (f"exhausted: {e['run_id']} {e['task']} {e['cell']} #{e['repeat']} "
            f"({e['attempts']} invalid attempts)")


def cmd_plan(ctx, cfg, args):
    items, exhausted = plan_items(ctx, cfg, args.stage, parse_cells(args.cells))
    if args.json:
        keys = ("run_id", "task", "cell", "repeat", "pools")
        print(json.dumps([{k: i[k] for k in keys} for i in items]))
    else:
        print(f"stage {args.stage}: {len(items)} runs missing"
              + (f"; {len(exhausted)} exhausted their retries" if exhausted else ""))
        for e in exhausted:
            print(exhausted_line(e))
    return 0


def parse_cells(value):
    return ev.parse_csv(value)


# -- run ---------------------------------------------------------------------

def agy_version(cfg):
    try:
        r = subprocess.run(agy_argv(cfg) + ["--version"], capture_output=True, text=True,
                           timeout=VERSION_TIMEOUT_S, env=agy_env(cfg))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ev.EvalError(f"agy --version failed: {e}")
    lines = r.stdout.strip().splitlines()
    if r.returncode != 0 or not lines:
        raise ev.EvalError(f"agy --version failed (exit {r.returncode})")
    return lines[0].strip()


def hook_log_names(ctx):
    d = ctx.work_dir / "hooklogs"
    return set(os.listdir(d)) if d.is_dir() else set()


def judge_run(ctx, cfg, item, task, wd, out, timed_out, before, version, meters_before,
              duration):
    """The validity of one run (README order: first match wins) and its record."""
    hook_dir = ctx.work_dir / "hooklogs"
    model_id = cells_of(cfg)[item["cell"]]["model_id"]
    reason, data, lines = None, None, []
    if timed_out:
        reason = "timeout"
    else:
        try:
            data = json.loads(out)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data, reason = None, "json_parse"
    if reason is None and data.get("finished_reason") == "print_timeout":
        reason = "timeout"                       # agy ends by itself at --print-timeout, before the bench's kill
    if reason is None and data.get("status") != "SUCCESS":
        err = str(data.get("error") or "").lower()
        reason = "quota" if any(w in err for w in QUOTA_WORDS) else "status_error"
    if reason is None and not str(data.get("response") or "").strip():
        reason = "no_output"
    if reason is None:
        conv = data.get("conversation_id")
        main_name = os.path.basename(str(conv or "unknown")) + ".jsonl"
        main_log = hook_dir / main_name
        if not conv or not main_log.is_file():
            reason = "no_hook_log"
        else:
            lines = ev.read_jsonl(main_log)
    if reason is None and any(x.get("modelName") != model_id for x in lines):
        reason = "model_mismatch"
    wd_real = os.path.realpath(wd)
    if reason is None:
        starts = [x for x in lines if x.get("event") == "SessionStart"]
        if not starts:
            reason = "no_session_start"
        for x in starts:
            paths = [os.path.realpath(p) for p in (x.get("workspacePaths") or [])]
            if paths != [wd_real]:
                reason = "workspace_mismatch"
    if reason is None:
        new = hook_log_names(ctx) - before - {main_name}
        for name in sorted(new):
            if any(os.path.realpath(x["cwd"]) == wd_real for x in ev.read_jsonl(hook_dir / name)
                   if x.get("cwd")):
                reason = "helper_spawned"
                break
    usage = (data or {}).get("usage") or {}
    rec = {"ts": ev.now(), "run_id": item["run_id"], "task": item["task"],
           "task_hash": item["task_hash"], "cell": item["cell"], "repeat": item["repeat"],
           "model_id": model_id, "pools": item["pools"], "agy_version": version,
           "valid": reason is None, "invalid_reason": reason,
           "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
           "thinking_tokens": usage.get("thinking_tokens"),
           "cache_read_tokens": usage.get("cache_read_tokens"),
           "duration_s": round(duration, 2),
           "tool_calls": sum(1 for x in lines if x.get("event") == "PreToolUse"),
           "denied_tool_calls": sum(1 for x in lines if x.get("event") == "PreToolUse"
                                    and x.get("decision") == "deny"),
           "meters_before": meters_before}
    return rec, data


_RUNNING = set()                    # the agy processes start_agy has running now (any thread)
_RUNNING_LOCK = threading.Lock()


def kill_running():
    """Kill the process group of every agy that start_agy has running now; returns how many there were. A run in
    its own session gets no Ctrl-C from the terminal, so a runner with units in other threads must call this."""
    with _RUNNING_LOCK:
        procs = list(_RUNNING)
    for proc in procs:
        ev.kill_group(proc)
    return len(procs)


def start_agy(cfg, argv, wd, limit):
    """Run one agy command in its own session: (stdout, timed out, seconds). Always kills its group. While it
    runs, the process is in _RUNNING (kill_running)."""
    t0 = time.monotonic()
    proc = subprocess.Popen(argv, cwd=str(wd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", start_new_session=True, env=agy_env(cfg))
    with _RUNNING_LOCK:
        _RUNNING.add(proc)
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        timed_out = True
        ev.kill_group(proc)
        try:
            out, _ = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            out = ""
    finally:
        ev.kill_group(proc)        # on Ctrl-C too: agy runs in its own session
        with _RUNNING_LOCK:
            _RUNNING.discard(proc)
    return out or "", timed_out, time.monotonic() - t0


def run_one(ctx, cfg, task, item, version, meters_before, extra=None):
    """One agy run end to end. Returns the record (its invalid_reason may be "quota"); `extra` adds
    fields to it before it is written."""
    rid = item["run_id"]
    wd = ev.prepare_workdir(ctx, task, rid)
    policy_dir = ctx.work_dir / "policy"
    policy = policy_dir / (wd.name + ".json")
    try:
        tools = cfg["tools_files"] if task["delivery"] == "files" else cfg["tools_inline"]
        policy_dir.mkdir(parents=True, exist_ok=True)
        policy.write_text(json.dumps({"tools": tools}), encoding="utf-8")
        prompt = ev.read_text(task["dir"] / "prompt.md")
        cell = cells_of(cfg)[item["cell"]]
        agent = cfg.get("agent")                     # None: agy's default agent (stage 2, a part with "agent": "default")
        prefix = default_agent_prefix(tools) if agent is None else ""
        argv = agy_argv(cfg) + [*(["--agent", agent] if agent else []), "--model", cell["model_id"],
                                "--settings", json.dumps(cfg["settings"]),
                                "--output-format", "json",
                                "--print-timeout", f"{cfg['print_timeout_s']}s",
                                "-p=" + prefix + prompt]
        before = hook_log_names(ctx)
        limit = cfg["print_timeout_s"] + cfg.get("kill_grace_s", GRACE_DEFAULT_S)
        out, timed_out, duration = start_agy(cfg, argv, wd, limit)
        rec, data = judge_run(ctx, cfg, item, task, wd, out, timed_out, before, version,
                              meters_before, duration)
    finally:
        shutil.rmtree(wd, ignore_errors=True)
        policy.unlink(missing_ok=True)
    rec["global_state"] = global_state(agy_home())
    rec["meters_after"] = weekly_after(cfg, item["pools"])
    if extra is not None:                               # stage 2: the size of the start text, to see that it holds still
        rec["first_call_tokens"] = first_call_tokens(data.get("conversation_id") if isinstance(data, dict) else None)
    rec.update(extra or {})
    if extra and rec["invalid_reason"] == "timeout":        # stage 2: a timeout is a result, a fail, never made again
        rec.update(valid=True, invalid_reason=None, result="timeout")
    ev.append_jsonl(ctx.root / "results" / RUNS_FILE, rec)
    conv = data.get("conversation_id") if isinstance(data, dict) else None
    if conv:
        ev.append_jsonl(ctx.private / PRIVATE_RUNS_FILE, {"run_id": rid, "conversation_id": conv})
    if rec["valid"] and rec.get("result") != "timeout":
        text = data["response"]
        block = ev.extract_block(text, ctx.harness["answer_markers"])
        ev.write_json_atomic(ctx.private / "agy-answers" / f"{rid}.json",
                             {"run_id": rid, "result": text, "block": block,
                              "usage": data.get("usage")})
        if task["grading_type"] == "code":
            score_code(ctx, task, rid, block)
    return rec


DEFAULT_AGENT_PREFIX = ("You are a careful assistant completing one task. The task message says what to do and which files, "
                        "if any, are in your working directory; work only from those files and your own reasoning. {tools} "
                        "End with the final answer in exactly the format the task requires.\n\n")


def default_agent_prefix(tools):
    """What a run of agy's default agent reads first: the runner's instructions, true for that agent. eval-runner carries
    them as its system prompt and offers only the tools the guard allows; the default agent offers all of agy's tools."""
    said = (f"Only these tools work in this task: {', '.join(tools)}; any other tool call is refused." if tools
            else "No tool works in this task; any tool call is refused.")
    return DEFAULT_AGENT_PREFIX.format(tools=said)


def first_call_tokens(conversation_id):
    """The input of a run's first model call, cached or not (agy's own record), or None."""
    try:
        import agy_store
        used = agy_store.first_call(conversation_id)
        return used["input_tokens"] + used["cache_read_tokens"]
    except Exception:          # no record, no call, an unreadable record: the field says unknown
        return None


def score_code(ctx, task, rid, block):
    if block is None:
        res = {"score": 0.0, "passed": False, "details": {"no_block": True}}
    else:
        try:
            res = ev.call_grader(task, "grade", block)
        except (ev.GraderFault, ev.EvalError) as e:
            print(f"agy_bench: warning: {task['id']} run {rid} left ungraded: {e}",
                  file=sys.stderr)
            return
    ev.append_jsonl(ctx.root / "results" / SCORES_FILE,
                    ev.score_line(rid, ev.grader_prefix(ctx, task), res))



STOP_MARGIN_DEFAULT = 1.5


def weekly_after(cfg, pools):
    """{pool: weekly %} read right after a run, or None when the meters cannot be read."""
    try:
        meters = read_meters(cfg)
        return {p: meters[p]["weekly"] for p in pools}
    except (ev.EvalError, KeyError):
        return None


def cost_history(runs):
    """[(task, pool, points)]: how many weekly points each past run took. A run with meters_after
    gives before - after. An older run without it is read against the next run's meters_before in
    the same pool (the owner's own use in between makes that an over-estimate, never an under one)."""
    ordered = sorted(runs, key=lambda r: r.get("ts") or "")
    out = []
    for i, r in enumerate(ordered):
        before = r.get("meters_before") or {}
        after = r.get("meters_after") or {}
        for pool, pct in before.items():
            if not isinstance(pct, (int, float)):
                continue
            end = after.get(pool)
            if not isinstance(end, (int, float)):
                end = next((n["meters_before"][pool] for n in ordered[i + 1:]
                            if isinstance((n.get("meters_before") or {}).get(pool), (int, float))), None)
            if isinstance(end, (int, float)) and pct >= end:
                out.append((r.get("task"), pool, pct - end))
    return out


def expected_cost(history, task, pool, margin):
    """The largest drop seen for this task in this pool, else in this pool at all, times the margin."""
    same = [c for t, p, c in history if t == task and p == pool]
    pool_all = [c for t, p, c in history if p == pool]
    seen = same or pool_all
    return (max(seen) * margin) if seen else 0


def cmd_run(ctx, cfg, args):
    with ev.exclusive_lock(ctx.root / "results" / LOCK_FILE):
        setup(ctx, cfg)
        items, _ = plan_items(ctx, cfg, args.stage, parse_cells(args.cells))
        version = agy_version(cfg)
        home = agy_home()
        state = global_state(home)
        tasks = ev.load_tasks(ctx)
        # The meter now closes the last run of each pool, which has no later reading of its own.
        now = {p: v["weekly"] for p, v in read_meters(cfg).items() if "weekly" in v}
        history = cost_history(ev.read_jsonl(ctx.root / "results" / RUNS_FILE)
                               + [{"ts": "~now", "task": None, "meters_before": now}])
        margin = cfg.get("stop_margin", STOP_MARGIN_DEFAULT)
        blocked, skipped, started, valid, invalid = set(), 0, 0, 0, 0
        for item in items:
            pools = item["pools"]
            if set(pools) & blocked:
                skipped += 1
                continue
            if args.max_runs is not None and started >= args.max_runs:
                break
            meters = read_meters(cfg)
            try:
                meters_before = {p: meters[p]["weekly"] for p in pools}
            except KeyError as e:
                raise ev.EvalError(f"meters unreadable: no weekly meter for pool {e}")
            expected = {p: expected_cost(history, item["task"], p, margin) for p in pools}
            low = [p for p in pools if p in cfg["stop_lines"]
                   and meters_before[p] - expected[p] < cfg["stop_lines"][p]]
            if low:
                blocked |= set(low)
                skipped += 1
                print("stop line: " + "; ".join(
                    f"{p} weekly {meters_before[p]}% minus an expected {expected[p]:g} points for "
                    f"{item['task']} is below {cfg['stop_lines'][p]}%" for p in low)
                    + f"; skipping {item['cell']} and the rest of that pool")
                continue
            check_global_state(home, state)
            started += 1
            rec = run_one(ctx, cfg, tasks[item["task"]], item, version, meters_before)
            if rec["valid"]:
                valid += 1
            else:
                invalid += 1
            check_global_state(home, state, item["run_id"])
            history += cost_history([rec]) if rec.get("meters_after") else []
            if rec["invalid_reason"] == "quota":
                spent = spent_pools(cfg, pools)
                blocked |= set(spent)
                print(f"quota error on {item['cell']}: the pool(s) {', '.join(spent)} stop")
    print(f"agy_bench: stage {args.stage}: {started} runs started, {valid} valid, "
          f"{invalid} invalid, {skipped} skipped")
    return 3 if skipped else 0


def spent_pools(cfg, pools):
    """The pools a quota error ran out: those whose weekly meter now reads 0 or below its stop
    line. All of the cell's pools when the meters cannot tell (unreadable, or none is low)."""
    try:
        meters = read_meters(cfg)
    except ev.EvalError:
        return list(pools)
    weekly = {p: (meters.get(p) or {}).get("weekly") for p in pools}
    if any(v is None for v in weekly.values()):
        return list(pools)
    spent = [p for p in pools if weekly[p] == 0
             or (p in cfg["stop_lines"] and weekly[p] < cfg["stop_lines"][p])]
    return spent or list(pools)


# -- status ------------------------------------------------------------------

def cmd_status(ctx, cfg, args):
    tasks = ev.load_tasks(ctx)
    runs = [r for r in ev.read_jsonl(ctx.root / "results" / RUNS_FILE)
            if is_current(ctx, cfg, tasks, r)]
    stage = stage_of(cfg, "1")
    items, exhausted = plan_items(ctx, cfg, "1")
    left = len(items)
    rows = {}
    for cell in stage["cells"]:
        mine = [r for r in runs if r.get("cell") == cell]
        rows[cell] = {"valid": sum(1 for r in mine if r.get("valid")),
                      "invalid": sum(1 for r in mine if not r.get("valid"))}
    if args.json:
        print(json.dumps({"cells": rows, "stage_1_left": left, "exhausted": exhausted},
                         sort_keys=True))
    else:
        for cell, c in rows.items():
            print(f"{cell}: {c['valid']} valid, {c['invalid']} invalid")
        print(f"stage 1 runs left: {left}")
        for e in exhausted:
            print(exhausted_line(e))
    return 0


# -- judge and report ----------------------------------------------------------

class AgyCtx(ev.Ctx):
    """evalkit's context with the bench's own records, so evalkit's judge and its effective-score
    reading work on agy runs without ever touching the Claude instrument's files."""

    def __init__(self, root=None):
        super().__init__(root)
        self.runs_path = self.root / "results" / RUNS_FILE
        self.scores_path = self.root / "results" / SCORES_FILE
        self.answers_dir = self.private / "agy-answers"


def cmd_judge(ctx, cfg, args):
    """Judge-grade the valid agy runs of judge-graded tasks with the harness's pinned judge
    (a `claude -p` call: it runs on the Claude plan, not on an Antigravity meter)."""
    actx = AgyCtx(ctx.root)
    tasks = ev.load_tasks(actx)
    judge_cell = actx.harness["judge"]["cell"]
    have = {(s.get("run_id"), s.get("grader_id")) for s in ev.read_jsonl(actx.scores_path)}
    units, left_out = [], 0
    for r in ev.read_jsonl(actx.runs_path):
        task = tasks.get(r.get("task"))
        if not r.get("valid") or not task or task["grading_type"] != "judge":
            continue
        if r.get("pilot") or r.get("result") == "timeout":        # stage 2: never graded, or already a fail
            continue
        if not is_current(actx, cfg, tasks, r):
            continue
        if (args.part and r.get("part") not in args.part) or (args.model and r.get("model_id") not in args.model):
            left_out += 1                                         # the owner narrowed the grading
            continue
        prefix = ev.grader_prefix(actx, task, judge_cell)
        for k in range(actx.harness["judge"]["repeats"]):
            if (r["run_id"], f"{prefix}{k}") not in have:
                units.append((task, {"run_id": r["run_id"]}, k))
    print(f"{len(units)} judge pass(es) to do"
          + (f"; {left_out} run(s) left out by --part/--model" if args.part or args.model else ""))
    if not units:
        return 0
    actx.cli_version = ev.claude_version(actx)
    budget = ev.Budget(args.max_usd, actx.harness["runner"]["max_budget_usd_per_run"])
    faults = []
    code = ev.run_pool(actx, units,
                       lambda u, stop: ev.judge_one(actx, u, budget, stop, faults, judge_cell),
                       args.jobs or actx.harness["runner"]["jobs"], "judge")
    print(f"judge cost ${budget.spent:.4f}")
    if faults:
        print(f"{len(faults)} judge pass(es) left missing; run `judge` again to retry them")
    return code


def median_of(values):
    vals = [v for v in values if isinstance(v, (int, float))]
    return statistics.median(vals) if vals else None


def report_data(ctx, cfg, stage_key):
    """Per (task, cell) of the stage: attempts, valid, scored, passed, mean score, median tokens;
    per pool: the first and last weekly meter read before a run."""
    actx = AgyCtx(ctx.root)
    stage = stage_of(cfg, stage_key)
    tasks = ev.load_tasks(actx)
    scores = ev.scores_by_run(actx)
    runs = [r for r in ev.read_jsonl(actx.runs_path) if is_current(actx, cfg, tasks, r)]
    rows = []
    for tid in sorted(tasks):
        task = tasks[tid]
        if task["phase"] != stage["phase"]:
            continue
        for cell in stage["cells"]:
            mine = [r for r in runs if r.get("task") == tid and r.get("cell") == cell]
            valid = [r for r in mine if r.get("valid")]
            eff = [e for e in (ev.effective(actx, task, r["run_id"], scores) for r in valid) if e]
            rows.append({
                "task": tid, "row": task["row"], "cell": cell, "attempts": len(mine),
                "valid": len(valid), "scored": len(eff), "passed": sum(1 for e in eff if e[1]),
                "mean_score": ev.mean([e[0] for e in eff]) if eff else None,
                "median_input_tokens": median_of(r.get("input_tokens") for r in valid),
                "median_output_tokens": median_of(r.get("output_tokens") for r in valid),
                "median_thinking_tokens": median_of(r.get("thinking_tokens") for r in valid),
                "median_duration_s": median_of(r.get("duration_s") for r in valid),
                "denied_tool_calls": sum(r.get("denied_tool_calls") or 0 for r in valid)})
    meters = {}
    for r in sorted(runs, key=lambda x: x.get("ts") or ""):
        for pool, pct in (r.get("meters_before") or {}).items():
            m = meters.setdefault(pool, {"first": pct, "last": pct, "runs": 0})
            m["last"] = pct
            m["runs"] += 1
    return {"rows": rows, "meters": meters}


def cmd_report(ctx, cfg, args):
    data = report_data(ctx, cfg, args.stage)
    if args.json:
        print(json.dumps(data, sort_keys=True))
        return 0
    header = ["row", "cell", "valid", "passed", "mean", "in tok", "out tok", "think", "sec", "denied"]
    body = [[r["row"], r["cell"], f"{r['valid']}/{r['attempts']}", f"{r['passed']}/{r['scored']}",
             ev.fmt(r["mean_score"], ".2f"), ev.fmt(r["median_input_tokens"], ".0f"),
             ev.fmt(r["median_output_tokens"], ".0f"), ev.fmt(r["median_thinking_tokens"], ".0f"),
             ev.fmt(r["median_duration_s"], ".0f"), str(r["denied_tool_calls"])]
            for r in data["rows"]]
    print(ev.render(header, body, args.md))
    for pool, m in sorted(data["meters"].items()):
        print(f"{pool} weekly meter: {m['first']}% before the first run, {m['last']}% before the "
              f"last ({m['runs']} runs)")
    return 0


# -- sanitize ------------------------------------------------------------------

def cmd_sanitize(ctx, cfg, args):
    """Move conversation_id out of the public run lines into private/agy-runs-private.jsonl.
    Idempotent: a line without the field, or one that does not parse, is kept byte for byte."""
    public = ctx.root / "results" / RUNS_FILE
    private = ctx.private / PRIVATE_RUNS_FILE
    with ev.exclusive_lock(ctx.root / "results" / LOCK_FILE):
        raw = ev.read_text(public).splitlines(keepends=True) if public.is_file() else []
        have = {(p.get("run_id"), p.get("conversation_id")) for p in ev.read_jsonl(private)}
        out, moved = [], 0
        for line in raw:
            try:
                r = json.loads(line)
            except ValueError:
                r = None
            if not isinstance(r, dict) or "conversation_id" not in r:
                out.append(line)
                continue
            conv = r.pop("conversation_id")
            if conv and (r.get("run_id"), conv) not in have:
                ev.append_jsonl(private, {"run_id": r.get("run_id"), "conversation_id": conv})
                have.add((r.get("run_id"), conv))
            out.append(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")
            moved += 1
        if moved:
            tmp = Path(str(public) + f".tmp{os.getpid()}")
            tmp.write_text("".join(out), encoding="utf-8")
            os.replace(tmp, public)
    print(f"agy_bench: sanitize: {moved} run line(s) had a conversation id; moved to {private}")
    return 0


# -- CLI ---------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(prog="agy_bench", description="the Antigravity eval bench")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup", help="install the agent and the guard hook")
    sp = sub.add_parser("meters", help="read the usage meters")
    sp.add_argument("--json", action="store_true")
    sp = sub.add_parser("models", help="compare agy's model list with the cells and the recorded list")
    sp.add_argument("--record", action="store_true", help="write the current list to agy/models-seen.json")
    sp.add_argument("--date", help="the recorded date (default today)")
    sp = sub.add_parser("plan", help="list the runs of a stage that are missing")
    sp.add_argument("--stage", required=True)
    sp.add_argument("--cells")
    sp.add_argument("--json", action="store_true")
    sp = sub.add_parser("run", help="execute the runs of a stage")
    sp.add_argument("--stage", required=True)
    sp.add_argument("--cells")
    sp.add_argument("--max-runs", type=int)
    sp = sub.add_parser("status", help="valid and invalid counts per cell")
    sp.add_argument("--json", action="store_true")
    sp = sub.add_parser("judge", help="judge-grade agy runs of judge-graded tasks (claude -p)")
    sp.add_argument("--max-usd", type=float)
    sp.add_argument("--jobs", type=int)
    sp.add_argument("--part", action="append", help="grade only runs of this stage-2 part (repeatable)")
    sp.add_argument("--model", action="append", help="grade only runs on this agy model id (repeatable)")
    sp = sub.add_parser("report", help="pass counts, tokens and meters per task and cell")
    sp.add_argument("--stage", required=True)
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--md", action="store_true")
    sub.add_parser("sanitize", help="move conversation ids from the public run lines to private/")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        ctx = ev.Ctx()
        cfg = load_bench(ctx)
        if args.cmd == "setup":
            setup(ctx, cfg)
            print(f"agy_bench: installed under {ctx.work_dir / '.agents'}")
            return 0
        if args.cmd == "meters":
            return cmd_meters(ctx, cfg, args)
        if args.cmd == "models":
            return cmd_models(ctx, cfg, args)
        if args.cmd == "plan":
            return cmd_plan(ctx, cfg, args)
        if args.cmd == "run":
            return cmd_run(ctx, cfg, args)
        if args.cmd == "judge":
            return cmd_judge(ctx, cfg, args)
        if args.cmd == "report":
            return cmd_report(ctx, cfg, args)
        if args.cmd == "sanitize":
            return cmd_sanitize(ctx, cfg, args)
        return cmd_status(ctx, cfg, args)
    except (ev.EvalError, OSError) as e:
        print(f"agy_bench: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("agy_bench: interrupted; the running agy was killed and its run directory removed",
              file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
