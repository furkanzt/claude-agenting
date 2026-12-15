#!/usr/bin/env python3
"""agy_s_run  --  part S's runs: the agy command per arm, one unit end to end, the stops, and `run`.

`run [--short] [--task LABEL] [--slots N]` (the owner starts it in Terminal, through agy_s.py):
- under results/.agy-bench.lock: part S loaded (agy_s_cells.load_part), the pinned agy (agy_stage2.pinned), P0 needs
  (agy_stage2.check_needs), telemetry and credits confirmed (agy_stage2.check_telemetry, check_credits), the bench
  agents and guard installed (agy_stage2.setup), the scaffold checked;
- stops (exit 3, nothing more starts): today on or after the part's "stop_on" day (31 December 2026; the date is
  read again before every unit); an id of agy_s_cells.models_needed missing from `agy models`; a task with units made
  on another agy version; agy's version changing after a task (read again before the next task); the meter gate
  (agy_stage2.meter_gate) before each unit; a quota error. Faults stop with exit 4: a unit that ended on one of
  agy_stage2.STOP_FAULTS (model_mismatch: a model is not the one set), and two invalid units in a row. A unit with
  more than harness max_retries_invalid invalid lines (quota not counted) is exhausted: it is not tried again, and
  its task stops with exit 3 naming it;
- task by task in the part's order (or only --task), each task's units in agy_s_cells.plan_task order, skipping done
  units (a unit is done when it has a valid line; a timeout is valid, result "timeout"), never starting a unit
  whose S set is missing; before a task's first unit the owner approves its material (check_material_s);
- --short: SHORT_CELLS on SHORT_TASK only, lines with "short": true, short run ids, S sets kept apart;
- --slots N (1 to 4, default 1; the owner chose 3 on 9 December so the Mac is on for less time per five-hour
  window): up to N units of a task at once (_run_slots), with room in the meters for every running unit; a stop lets
  the running units end; Ctrl-C kills every running agy and their units write no line. A plain `run` is the
  one-at-a-time loop.

One unit (run_unit): its run folder in the guarded folder (agy_s_folder.make_run_dir), the guard installed in it
(agy_stage2.install_guard) and its policy written to <guarded>/policy/<run id>.json (agy_s_cells.policy_for), agy
started with agy_command through `start_fn` (agy_bench.start_agy by default; it kills the process group), then
the record, the final tree and (S units) the S set kept, the run folder and the policy removed.

Public line (results/agy-s-runs.jsonl), scalars only (RUN_FIELDS). Private: private/s/answers/<run id>.json
{"run_id", "conversation_id", "response", "block"} and private/agy-runs-private.jsonl {run_id, conversation_id}.
"""

import json
import os
import queue
import re
import shutil
import signal
import sys
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_orch as orch  # noqa: E402
import agy_s_cells as cells  # noqa: E402
import agy_s_folder as folder  # noqa: E402
import agy_s_watch as watch  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import agy_store as store  # noqa: E402
import code_bench as cb  # noqa: E402
import evalkit as ev  # noqa: E402

RUNS_FILE = "agy-s-runs.jsonl"
# The guard's own files of one run under <guarded>/callcount (evals/agy/eval_hook.py): its call count, its helper
# count, for an Orchestrator run the conversation it took for the chat, and how often its stamp runner ran
# (STAMPS_END). They are keyed by the run id, which a unit made again reuses, so run_unit removes them before and
# after each unit.
COUNTER_ENDS = ("", ".helpers", ".chat", ".stamps")
ANSWERS_DIR = Path("s") / "answers"            # under ctx.private
CODE_ROOT = Path("code")                       # under ctx.private: code_bench's root (tasks.json, tasks/<code>/)
RUN_FIELDS = ("ts", "run_id", "task", "code", "cell", "arm", "short", "order_index", "seed", "agent", "agy_version",
              "model_main", "model_executor", "model_helper", "helpers", "skill_read",
              "input_tokens", "cache_read_tokens", "output_tokens", "thinking_tokens",
              "duration_s", "tool_calls", "denied_tool_calls",
              "weekly_before", "five_hour_before", "weekly_after", "five_hour_after",
              "valid", "invalid_reason", "result", "spec_files", "locked_changed", "part", "slots", "concurrent")
# A parallel run (run --slots N, N > 1): its lines carry "slots" (N) and "concurrent" (the most units running at once
# while this one ran, itself included); a run one unit at a time leaves both None. The quota meters are read for the
# whole account, so a parallel line's readings overlap other units: _for_estimate keeps them out of the per-unit
# estimate of the meter gates.
MAX_SLOTS = 4
SLOT_STAGGER_S = 5.0          # seconds between two starts of a parallel run (agy 1.5.27 fixed races at concurrent starts)
KILL_WAIT_S = 60.0
OPEN_SLOTS = 2                # slots open before a unit of this start ends valid: a fault that hits every unit wastes 2            # how long Ctrl-C waits for the units it stopped to clean up
MIN_WEEKLY_DROP = 2           # a unit's weekly and five-hour points when the history has no one-at-a-time drop: the
MIN_FIVE_HOUR_DROP = 9        # smallest unit of code-03 took 1 and 3, its largest 3 and 11 (9 December)
MORE_QUOTA_WORDS = ("too many requests",)    # Google's throttling: with ab.QUOTA_WORDS and a whole "429", a quota error


class Stop(s2m.Stop):
    """A stop of part S: exit code and reason."""


def agy_command(cfg, part, cell_name, prompt):
    """The argv of one run: agy (cfg["agy_bin"], the pinned copy) with no --agent; --model the cell's model_id
    (an Orchestrator's agy_orch.model_arg); --settings the bench's settings, plus agy_orch.settings_for's
    orchestrator pair for an Orchestrator cell (O:spec too, since 15 December); --output-format json;
    --print-timeout "<part print_timeout_s>s"; "-p=" + prompt last."""
    cell = part["cells"][cell_name]
    if cell.get("kind") == orch.KIND:
        model = orch.model_arg(cell)
        settings = orch.settings_for(cfg, cell)
    else:
        model = cell["model_id"]
        settings = dict(cfg["settings"])
    return ab.agy_argv(cfg) + ["--model", model, "--settings", json.dumps(settings), "--output-format", "json",
                               "--print-timeout", f"{part['print_timeout_s']}s", "-p=" + prompt]


def date_stop(part, today):
    """Why nothing may start on `today` (a date), or None: on or after the part's "stop_on" day."""
    stop = date.fromisoformat(part["stop_on"])
    if today >= stop:
        return f"part S stops on {stop.isoformat()}: nothing starts on or after that day"
    return None


def models_stop(part, listed):
    """Why part S may not go on with agy listing `listed`, or None: the ids of models_needed that are missing."""
    missing = [m for m in cells.models_needed(part) if m not in listed]
    if missing:
        return f"agy no longer lists {', '.join(missing)}, which part S needs"
    return None


def version_stop(runs, task_label, version):
    """Why a task may not go on at agy `version`, or None: a line of the task (short ones aside) made on another
    agy version."""
    off = sorted({str(r.get("agy_version")) for r in runs if r.get("task") == task_label and not r.get("short")
                  and r.get("agy_version") != version})
    if off:
        return f"{task_label} has units made on agy {', '.join(off)}, not on {version}"
    return None


def check_material_s(ctx, task_label, runs, ask=input, tty=None):
    """The owner's yes before a task's material goes to Google for the first time. Nothing is asked when a valid
    line of the task (short ones included) exists. Otherwise, in a terminal (tty, default sys.stdin.isatty()),
    asks for "yes"; anything else, or no terminal, is an ev.EvalError naming the task."""
    if any(r.get("task") == task_label and r.get("valid") for r in runs):
        return None
    if tty is None:
        tty = sys.stdin.isatty()
    answer = ""
    if tty:
        print(f"The material of {task_label} was never sent to Google before.")
        answer = ask(f"Type yes to send {task_label}, anything else to stop: ").strip().lower()
    if answer != "yes":
        raise ev.EvalError(f"the material of {task_label} is not approved, so nothing was sent")
    return None


def models_seen(conversation_id, cell):
    """{"model_main", "model_executor", "model_helper", "helpers"} from agy's own records (agy_store):
    a direct cell's main model is the model of its chat's calls; an Orchestrator's main model is its planner's
    and executor its executor's as agy_orch.judge_calls finds them, or, when a role of the cell's pair never ran, the
    first model called and the first other one (what did run); W:help's helper model and helper count from its helpers' records. Unknown values are None, helpers 0."""
    out = {"model_main": None, "model_executor": None, "model_helper": None, "helpers": 0}
    if not conversation_id:
        return out
    try:
        if cell.get("kind") == orch.KIND:
            usage = orch.judge_calls(conversation_id, cell)["usage"]
            out["model_main"] = cell["planner"] if usage["planner"]["model_calls"] else None
            out["model_executor"] = cell["executor"] if usage["executor"]["model_calls"] else None
            if out["model_main"] is None or out["model_executor"] is None:
                # a role of the set pair never ran: record what did (the first model called, then the first other
                # one), so that a run on another pair is seen as one and does not count (15 December)
                names = [name for name, _ in store.model_calls(conversation_id)]
                out["model_main"] = names[0] if names else None
                others = [n for n in names if n != out["model_main"]]
                out["model_executor"] = others[0] if others else None
        else:
            names = [name for name, _ in store.model_calls(conversation_id)]
            out["model_main"] = names[0] if names else None
            helpers = store.helpers(conversation_id)
            out["helpers"] = len(helpers)
            if helpers:
                helper_names = [name for h in helpers for name, _ in store.model_calls(h)]
                out["model_helper"] = helper_names[0] if helper_names else None
    except store.StoreError:
        return {"model_main": None, "model_executor": None, "model_helper": None, "helpers": 0}
    return out


def scalar_line(rec):
    """`rec` restricted to RUN_FIELDS; an ev.EvalError when a value is not a str, int, float, bool or None."""
    out = {key: rec.get(key) for key in RUN_FIELDS}
    for key, value in out.items():
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise ev.EvalError(f"the public line of part S holds {key} as {type(value).__name__}, not a scalar")
    return out


def _quota_error(err):
    """True when agy's error text (lower case) says quota or throttling: ab.QUOTA_WORDS, MORE_QUOTA_WORDS or a whole
    "429". A quota line is never a failed try and stops the run (exit 3), so three throttled parallel units do not use
    up a unit's tries."""
    return any(w in err for w in ab.QUOTA_WORDS + MORE_QUOTA_WORDS) or re.search(r"\b429\b", err) is not None


def _for_estimate(runs):
    """`runs` for agy_stage2.largest_drop: a parallel line (slots above 1) gets a block of its own, so no drop is
    taken across it (its readings overlap other units, and one such pair could raise every later gate for good)."""
    return [dict(r, block=f"parallel:{r.get('run_id')}") if (r.get("slots") or 1) > 1 else r for r in runs]


def _hook_logs(guarded):
    """The names of the hook logs in the guarded folder (written by the guard installed there)."""
    d = guarded / "hooklogs"
    return set(os.listdir(d)) if d.is_dir() else set()


def _allowed_models(cell):
    """The model ids a hook line of the run's main chat may name."""
    if cell.get("kind") != orch.KIND:
        return {cell["model_id"]}
    return {orch.model_arg(cell), cell["planner"], cell["executor"]}


def skill_was_read(lines):
    """Whether the main chat's hook lines hold an allowed read of the tdd-bdd-harness skill's SKILL.md (the path of a
    PreToolUse line ends in .../tdd-bdd-harness/SKILL.md and was not denied). A diagnostic of the instrument: every run
    is told to use the skill, and a run that never opened it did not get its central ingredient."""
    for x in lines:
        path = str(x.get("path") or "").replace("\\", "/")
        if (x.get("event") == "PreToolUse" and x.get("decision") != "deny"
                and path.endswith("tdd-bdd-harness/SKILL.md")):
            return True
    return False


def _validity(guarded, cell, arm, wd, out, timed_out, before, tools=()):
    """(invalid reason or None, agy's result or None, the main chat's hook lines). First match wins, as in
    agy_bench.judge_run; a timeout is a reason here, and run_unit makes it valid. A fault of the instrument that stops
    the run (agy_s_cells.S_FAULTS) outranks a timeout: it is looked for in every new hook log of the unit's folder, since
    a unit stopped at its time limit leaves no conversation id (review of 8 December)."""
    hook_dir = guarded / "hooklogs"
    reason, data, lines, main_name = None, None, [], None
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
        reason = "timeout"
    if reason is None and data.get("status") != "SUCCESS":
        err = str(data.get("error") or "").lower()
        reason = "quota" if _quota_error(err) else "status_error"
    if reason is None and not str(data.get("response") or "").strip():
        reason = "no_output"
    if reason is None:
        conv = data.get("conversation_id")
        main_name = os.path.basename(str(conv or "unknown")) + ".jsonl"
        if not conv or not (hook_dir / main_name).is_file():
            reason = "no_hook_log"
        else:
            lines = ev.read_jsonl(hook_dir / main_name)
    allowed = _allowed_models(cell)
    if reason is None and allowed is not None and any(x.get("modelName") not in allowed for x in lines):
        reason = "model_mismatch"
    wd_real = os.path.realpath(wd)
    if reason == "timeout":
        own = [x for name in sorted(_hook_logs(guarded) - before) for x in ev.read_jsonl(hook_dir / name)
               if x.get("cwd") and os.path.realpath(x["cwd"]) == wd_real]
        if any(_guard_fault(x, tools) for x in own):
            reason = "guard_fault"
        elif _stamps_approved(guarded, wd_real, before) > _stamps_run(guarded, os.path.basename(wd_real)):
            reason = "stamp_not_rewritten"
    if reason is None:
        starts = [x for x in lines if x.get("event") == "SessionStart"]
        if not starts:
            reason = "no_session_start"
        for x in starts:
            paths = [os.path.realpath(p) for p in (x.get("workspacePaths") or [])]
            if paths != [wd_real]:
                reason = "workspace_mismatch"
    if reason is None and any(_guard_fault(x, tools) for x in lines):
        reason = "guard_fault"
    if reason is None and _stamps_approved(guarded, wd_real, before) > _stamps_run(guarded, os.path.basename(wd_real)):
        reason = "stamp_not_rewritten"
    if reason is None and arm != "W-help":
        new = _hook_logs(guarded) - before - {main_name}
        for name in sorted(new):
            if any(os.path.realpath(x["cwd"]) == wd_real for x in ev.read_jsonl(hook_dir / name) if x.get("cwd")):
                reason = "helper_spawned"
                break
    return reason, data, lines


def _guard_fault(x, tools):
    """True for a hook line of the main chat that the guard denied because it failed (agy_s_cells.GUARD_ERROR), or
    because the tool "is not available in this task" although it is one of the part's tools, which every role has."""
    if x.get("event") != "PreToolUse" or x.get("decision") != "deny":
        return False
    why = str(x.get("reason") or "")
    return why.startswith(cells.GUARD_ERROR) or (x.get("tool") in tools
                                                 and why == f"tool {x.get('tool')} is not available in this task")


def _stamps_approved(guarded, wd_real, before):
    """How many TLA+ stamps the guard approved in this unit (any conversation in its folder): answers that rewrote the
    line to the guard's stamp runner (eval_hook.stamp_answer)."""
    hook_dir = guarded / "hooklogs"
    return sum(1 for name in sorted(_hook_logs(guarded) - before) for x in ev.read_jsonl(hook_dir / name)
               if x.get("cwd") and os.path.realpath(x["cwd"]) == wd_real and x.get("decision") == "allow"
               and cells.STAMP_RUNNER in str((x.get("overwrite") or {}).get("CommandLine") or "").split())


def _stamps_run(guarded, run_id):
    """How often the guard's stamp runner ran for the run id (<guarded>/callcount/<run id>.stamps)."""
    try:
        return int((guarded / "callcount" / f"{run_id}.stamps").read_text().strip() or 0)
    except (OSError, ValueError):
        return 0


def run_unit(ctx, cfg, part, task, brief, prompts, label, cell_name, run_id, extra, start_fn=None):
    """One unit end to end; returns its public line (also appended to results/agy-s-runs.jsonl).
    `task` is a code_bench.Task, `brief` its text, `extra` the fields the loop adds (short, order_index, seed,
    weekly_before, five_hour_before, ...). The validity follows agy_bench.judge_run (first match wins: timeout,
    json_parse, status_error or quota, no_output, no_hook_log, model_mismatch, no_session_start, workspace_mismatch,
    guard_fault: the guard failed on the main chat's call or denied it one of the part's tools, stamp_not_rewritten:
    more stamps approved than its runner ran; both in agy_s_cells.S_FAULTS),
    read from the guarded folder's hook logs (<guarded>/hooklogs, written by the guard installed there); for an
    Orchestrator cell a hook line's modelName may be its --model id, its planner or its executor (any model for
    O:spec), for W:help the helpers' conversations are expected and not "helper_spawned". A timeout (the bench's kill
    or agy's own print_timeout) is valid with result "timeout"; a quota error is invalid "quota" (the loop stops).
    For P and O:spec the S set's formal files (specs/, proofs/) are frozen in the guard's policy, so a write to them is
    refused; its .feature files cannot be (the citation swap edits them), so a change beyond tags and comments is
    counted in locked_changed and shown by the report, and the unit stays valid: it is the model's act, not a bench
    fault, and making it again would only re-roll it.
    The final tree is kept for every unit that started agy; an S unit's S set only when the unit is valid (an
    invalid S unit is made again, and its P units wait for it); the run folder, its
    policy and the guard's counters of the run id (COUNTER_ENDS) are removed before the unit and in all cases after it,
    and an earlier try's answer before it. spec_files: how many files an S unit kept (others: how many spec files
    changed); locked_changed: for P and O:spec, how many locked files changed (agy_s_folder.locked_changed), else
    None; weekly_after and five_hour_after from agy_stage2.read_gemini after the run (None when unreadable)."""
    start = start_fn or ab.start_agy
    guarded = s2m.guarded_dir(ctx)
    cell = part["cells"][cell_name]
    arm = cells.arm_of(cell_name)
    short = bool(extra.get("short"))
    formal = next(t["formal"] for t in part["tasks"] if t["label"] == label)
    s_cell = cells.s_cell_of(cell_name)
    s_set = folder.load_s_set(ctx, label, s_cell, short) if s_cell else None
    if s_cell and s_set is None:
        raise ev.EvalError(f"the S set of {label} ({s_cell}) is missing, so {run_id} cannot start")
    helpers = (cells.HELPER_TYPE,) if arm == "W-help" else ()
    for name in helpers:
        if not (guarded / ".agents" / "agents" / f"{name}.md").is_file():
            raise ev.EvalError(f"{run_id} needs the helper type {name}, which setup makes from antigravity-agenting's "
                               "agents/bulk-coder.md under agy's home: install the plugin in agy, then run again")
    version = ab.agy_version(cfg)
    wd = guarded / run_id
    policy = guarded / "policy" / f"{run_id}.json"
    if arm == "S":                     # made again: its earlier set must not outlive it (kept again only when valid)
        shutil.rmtree(folder.s_set_dir(ctx, label, cell_name, short), ignore_errors=True)
    shutil.rmtree(wd, ignore_errors=True)
    policy.unlink(missing_ok=True)
    _clear_counters(guarded, run_id)
    (ctx.private / ANSWERS_DIR / f"{run_id}.json").unlink(missing_ok=True)   # an earlier try's, never graded as this one's
    scaffold = folder.scaffold_files(ctx, formal)
    try:
        dirs = folder.make_run_dir(wd, cb.task_dir(ctx.private / CODE_ROOT, task.code) / "start", scaffold,
                                   task.runner, s_set)
        s2m.install_guard(guarded, wd, agents=helpers)
        if task.node_modules:                       # the task's packages (vitest and the project's own), never committed
            cb.clone_node_modules(Path(task.node_modules["from"]), wd / task.node_modules["to"])
            with open(wd / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
                f.write("\n/" + task.node_modules["to"].strip("/") + "\n")
        policy.parent.mkdir(parents=True, exist_ok=True)
        policy.write_text(json.dumps(cells.policy_for(part, cell_name, folder.ONE_FILE_COMMANDS[task.runner],
                                                     sorted(s_set or ()), folder.quality_dir(ctx))), encoding="utf-8")
        argv = agy_command(cfg, part, cell_name, cells.prompt_for(cell_name, brief, prompts))
        before = _hook_logs(guarded)
        limit = part["print_timeout_s"] + cfg.get("kill_grace_s", ab.GRACE_DEFAULT_S)
        out, timed_out, duration = start(cfg, argv, wd, limit)
        reason, data, lines = _validity(guarded, cell, arm, wd, out, timed_out, before, part["tools"])
        ref = dirs["specs"] or dirs["base"]
        spec_files = len(folder.changed_spec_files(wd, ref))
        locked = len(folder.locked_changed(wd, dirs["specs"], sorted(s_set))) if s_set is not None else None
        timed = reason == "timeout"
        valid = reason is None or timed
        invalid = None if valid else reason
        conv = (data or {}).get("conversation_id")
        if conv:
            ev.append_jsonl(ctx.private / ab.PRIVATE_RUNS_FILE, {"run_id": run_id, "conversation_id": conv})
        if valid and not timed:
            text = data["response"]
            block = ev.extract_block(text, ctx.harness["answer_markers"])
            ev.write_json_atomic(ctx.private / ANSWERS_DIR / f"{run_id}.json",
                                 {"run_id": run_id, "conversation_id": conv, "response": text, "block": block})
        folder.keep_final(ctx, wd, run_id)
        if arm == "S" and valid:
            folder.keep_s_set(ctx, wd, dirs["base"], label, cell_name, short)
        try:
            after = s2m.read_gemini(cfg)
        except ev.EvalError:
            after = {}
        usage = (data or {}).get("usage") or {}
        rec = {
            "ts": ev.now(), "run_id": run_id, "task": label, "code": task.code, "cell": cell_name, "arm": arm,
            "short": short, "order_index": extra.get("order_index"), "seed": extra.get("seed"),
            "agent": part["agent"], "agy_version": version, **models_seen(conv, cell),
            "input_tokens": usage.get("input_tokens"), "cache_read_tokens": usage.get("cache_read_tokens"),
            "output_tokens": usage.get("output_tokens"), "thinking_tokens": usage.get("thinking_tokens"),
            "duration_s": round(duration, 2),
            "tool_calls": sum(1 for x in lines if x.get("event") == "PreToolUse"),
            "denied_tool_calls": sum(1 for x in lines if x.get("event") == "PreToolUse"
                                     and x.get("decision") == "deny"),
            "weekly_before": extra.get("weekly_before"), "five_hour_before": extra.get("five_hour_before"),
            "weekly_after": after.get("weekly"), "five_hour_after": after.get("five_hour"),
            "valid": valid, "invalid_reason": invalid, "result": "timeout" if timed else None,
            "slots": extra.get("slots"), "concurrent": extra.get("concurrent"),
            "skill_read": skill_was_read(lines), "spec_files": spec_files, "locked_changed": locked, "part": cells.PART,
        }
        line = scalar_line(rec)
        ev.append_jsonl(ctx.root / "results" / RUNS_FILE, line)
        return line
    finally:
        shutil.rmtree(wd, ignore_errors=True)
        policy.unlink(missing_ok=True)
        _clear_counters(guarded, run_id)


def _clear_counters(guarded, run_id):
    for end in COUNTER_ENDS:
        (guarded / "callcount" / f"{run_id}{end}").unlink(missing_ok=True)


def read_runs(ctx):
    """The lines of results/agy-s-runs.jsonl."""
    return ev.read_jsonl(ctx.root / "results" / RUNS_FILE)


def _done(runs):
    """The run ids with a line that counts (agy_s_cells.counts), short ones included."""
    return {r["run_id"] for r in runs if cells.counts(r)}


def _failed(runs):
    """{run id: invalid lines} of the runs file, quota errors not counted (as agy_stage2.pending counts)."""
    out = {}
    for r in runs:
        if not r.get("valid") and r.get("invalid_reason") != "quota":
            out[r["run_id"]] = out.get(r["run_id"], 0) + 1
    return out


def reference_gate(ctx, part_task):
    """Whether a task may run: True; False for a large task (label "large-...") that no Claude reference run passed,
    which the plan drops; Stop(3) while its reference runs are not finished. The plan: no Gemini run starts on a large
    task that no Claude run passed (code_bench reference, the owner's choice of 10 December)."""
    if not part_task["label"].startswith("large-"):
        return True
    passed = cb.reference_passed(ctx.private / CODE_ROOT, part_task["code"])
    if passed is None:
        raise Stop(3, f"{part_task['label']} waits for its Claude reference runs: "
                      f"python3 evals/probes/code_bench.py reference --task {part_task['code']}")
    return passed


def _models_gate(ctx, cfg, part):
    """Stops when agy's list lacks an id part S needs (agy_s_cells.models_needed)."""
    reason = models_stop(part, ab.list_models(cfg))
    if reason:
        raise Stop(3, reason)


def _date_gate(part, today):
    """Stops on or after the part's "stop_on" day; `today` is a date or a function returning one, read afresh."""
    reason = date_stop(part, today() if callable(today) else today)
    if reason:
        raise Stop(3, reason)


def cmd_run(ctx, args, start_fn=None, ask=input, tty=None, today=None, sleep=time.sleep, live=None):
    """`run`: see the module docstring. args: short (bool), task (label or None). `ask` and `tty` go to
    check_material_s; `today` (a date, or a function returning one; default date.today) to date_stop, which is
    asked at the start and again before every unit; `sleep` to agy_stage2.meter_gate. Returns 0 when
    every planned unit ran, 3 on a stop and 4 on a fault stop (both printed with "agy_s: stopped: <reason>"), and
    raises ev.EvalError (exit 2) for a refusal before a unit (a material not approved, no pinned agy, a part S that
    does not check). Each task's plan is agy_s_cells.plan_task(part, label, seed, done, s_sets, short)
    with done = the run ids that have a valid line and s_sets = agy_s_cells.kept_s_sets (the S cells with a valid line
    and a kept S set); the plan is read again after every unit, so a P unit runs as soon as its S set exists, and a unit that
    waits for an S set never starts. Lines carry order_index (the unit's place in its task's order) and seed. The
    order of checks: date_stop, models_stop and version_stop before a task (date_stop and models_stop again before
    each unit), check_material_s before its first unit, the meter gate before each unit, agy's version again after the
    task's last unit. Faults: a unit that ended on agy_stage2.STOP_FAULTS stops the run (exit 4) and so do two
    invalid units in a row (also across tasks); a unit with more than harness max_retries_invalid invalid lines is
    exhausted and not tried again. Never raises Stop past the caller. In a short run (args.short) only SHORT_TASK
    runs, with short run ids and S sets. Each unit is tried once per start; when a task still has units left after that
    (an invalid or exhausted unit, or P units waiting for an invalid S unit), the next task does not start: exit 3,
    naming them, so that the same command finishes the task later. What it prints (display only, never read back):
    before each unit "  [<place>/<units> · <d> done] <label> <cell> · started HH:MM · limit <m> min" (its place in the
    seeded order, as watch numbers it); while it works, on a terminal
    (`live`: None = stdout is a terminal and AGY_S_LIVE is not "0"), one line redrawn in place by agy_s_watch.Live;
    after it "  <label> <cell>: " and agy_s_watch.done_text of its line ("ok" or "invalid (<reason>)" first)."""
    today = today or date.today
    slots = getattr(args, "slots", None)
    slots = 1 if slots is None else int(slots)
    if not 1 <= slots <= MAX_SLOTS:
        raise ev.EvalError(f"--slots is 1 to {MAX_SLOTS}, not {slots}")
    if live is None:
        live = sys.stdout.isatty() and os.environ.get("AGY_S_LIVE") != "0"
    try:
        with _hangup_as_interrupt(), ev.exclusive_lock(ctx.root / "results" / ab.LOCK_FILE):
            return _run(ctx, args, start_fn, ask, tty, today, sleep, live and slots == 1, slots=slots)
    except s2m.Stop as stop:
        print(f"agy_s: stopped: {stop}", flush=True)
        return stop.code


@contextmanager
def _hangup_as_interrupt():
    """SIGTERM and SIGHUP (a closed Terminal window, `kill`) raise KeyboardInterrupt in the main thread while `run`
    runs, so they stop agy as Ctrl-C does: Python's default ends the process at once, and an agy in its own session
    would go on spending quota with no one reading it (review of 9 December). Only in the main thread; the old
    handlers come back after."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def interrupt(signum, frame):
        raise KeyboardInterrupt
    old = {sig: signal.signal(sig, interrupt) for sig in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for sig, handler in old.items():
            signal.signal(sig, handler)


def _run(ctx, args, start_fn, ask, tty, today, sleep, live=False, slots=1):
    short = bool(args.short)
    cfg, s2, part = cells.load_part(ctx)
    _date_gate(part, today)
    cfg = s2m.pinned(ctx, cfg, s2)
    s2m.check_needs(ctx, s2, part)
    s2m.check_telemetry(ctx)
    s2m.check_credits(ctx)
    s2m.setup(ctx, cfg)
    for formal in sorted({t["formal"] for t in part["tasks"]}):
        folder.scaffold_files(ctx, formal)
    seed = cells.plan_seed(ctx)
    version = ab.agy_version(cfg)
    if short and args.task not in (None, cells.SHORT_TASK):
        raise ev.EvalError(f"a short run is only on {cells.SHORT_TASK}, not {args.task}")
    wanted = cells.SHORT_TASK if short else args.task
    tasks = [t for t in part["tasks"] if wanted is None or t["label"] == wanted]
    if not tasks:
        raise ev.EvalError(f"part S has no task {args.task!r}")
    prompts = cells.load_prompts(ctx.root / part["prompts"])
    code_root = ctx.private / CODE_ROOT
    unit_tasks = {t.code: t for t in cb.load_tasks(code_root)}
    retries = ctx.harness.get("max_retries_invalid", 2)
    if slots > 1:
        return _run_slots(ctx, cfg, s2, part, tasks, unit_tasks, code_root, prompts, seed, version, retries, short,
                          slots, start_fn, ask, tty, today, sleep)
    invalid_in_a_row = 0
    for part_task in tasks:
        label = part_task["label"]
        unit_task = unit_tasks[part_task["code"]]
        brief = (code_root / unit_task.brief).read_text(encoding="utf-8")
        if not reference_gate(ctx, part_task):
            print(f"agy_s: {label} is dropped: no Claude reference run passed {part_task['code']}", flush=True)
            continue
        _models_gate(ctx, cfg, part)
        reason = version_stop(read_runs(ctx), label, version)
        if reason:
            raise Stop(3, reason)
        approved, attempted = False, set()
        while True:
            runs = read_runs(ctx)
            done = _done(runs)
            plan = cells.plan_task(part, label, seed, done, cells.kept_s_sets(ctx, label, short, done), short)
            failed = _failed(runs)
            todo = [e for e in plan if e["state"] in ("next", "todo") and e["run_id"] not in attempted
                    and failed.get(e["run_id"], 0) <= retries]
            if not todo:
                break
            entry = todo[0]
            _date_gate(part, today)
            if not approved:
                check_material_s(ctx, label, runs, ask=ask, tty=tty)
                approved = True
            _models_gate(ctx, cfg, part)
            meters = s2m.meter_gate(cfg, s2, cells.PART, _for_estimate(runs), False, sleep)
            extra = {"short": short, "order_index": entry["index"], "seed": seed,
                     "weekly_before": meters["weekly"], "five_hour_before": meters["five_hour"]}
            n_done = sum(1 for e in plan if e["state"] == "done")
            print(f"  [{entry['index'] + 1}/{len(plan)} · {n_done} done] {label} {entry['cell']} · "
                  f"started {time.strftime('%H:%M')} · limit {part['print_timeout_s'] // 60} min", flush=True)
            guarded = s2m.guarded_dir(ctx)
            with watch.Live(guarded, guarded / entry["run_id"], part["print_timeout_s"], live):
                line = run_unit(ctx, cfg, part, unit_task, brief, prompts, label, entry["cell"], entry["run_id"],
                                extra, start_fn=start_fn)
            attempted.add(entry["run_id"])
            print(f"  {label} {entry['cell']}: " + watch.done_text(line), flush=True)
            if line["invalid_reason"] == "quota":
                raise Stop(3, "agy reported a quota error")
            if line["invalid_reason"] in s2m.STOP_FAULTS:
                raise Stop(4, f"{line['invalid_reason']}: a model or a helper is not the one this part measures. "
                              "Do not start the command again before the cause is known")
            if line["invalid_reason"] in cells.S_FAULTS:
                raise Stop(4, f"{line['invalid_reason']}: {cells.S_FAULTS[line['invalid_reason']]}. "
                              "Do not start the command again before the cause is known")
            invalid_in_a_row = 0 if line["valid"] else invalid_in_a_row + 1
            if invalid_in_a_row >= 2:
                raise Stop(4, "two invalid units in a row: the setup may have changed. "
                              "Do not start the command again before the cause is known")
        now = ab.agy_version(cfg)
        if now != version:
            raise Stop(3, f"agy is {now} now, not {version}: {label} was made on {version}; nothing more starts")
        runs = read_runs(ctx)
        failed = _failed(runs)
        done = _done(runs)
        plan = cells.plan_task(part, label, seed, done, cells.kept_s_sets(ctx, label, short, done), short)
        left = [e for e in plan if e["state"] != "done"]
        if left:
            exhausted = [e["cell"] for e in left if failed.get(e["run_id"], 0) > retries]
            note = f"; {len(exhausted)} exhausted ({', '.join(exhausted)})" if exhausted else ""
            raise Stop(3, f"{label} has {len(left)} units left ({', '.join(e['cell'] for e in left)}){note}; "
                          "the same command finishes it later")
    return 0


# -- a parallel run (run --slots N) ----------------------------------------------------------------------------------

class Cancelled(Exception):
    """A unit stopped by Ctrl-C in a parallel run: it writes no line, so the next start runs it again."""


def _cancellable(start, cancel):
    """`start` that does not start agy once `cancel` is set, and whose agy, killed after `cancel` was set, is a
    Cancelled unit (never a line: its cut output would read as json_parse, a failed try)."""
    def go(cfg, argv, wd, limit):
        if cancel.is_set():
            raise Cancelled()
        result = start(cfg, argv, wd, limit)
        if cancel.is_set():
            raise Cancelled()
        return result
    return go


def _slot_meters(cfg, s2, runs, in_flight):
    """The meters when one more unit may start beside `in_flight` running ones, else None (wait for a running unit, or
    for the five-hour window when none runs). agy_stage2.meter_gate's rule with room for every running unit: the
    weekly meter less (in_flight + 1) times 1.5 times the largest weekly drop of a unit (at least MIN_WEEKLY_DROP)
    stays at the floor or above, and the same for the five-hour meter (at least MIN_FIVE_HOUR_DROP) and its floor. With nothing running, a weekly meter without room is Stop(3),
    as in meter_gate. `runs` as _for_estimate gives them."""
    meters = s2m.read_gemini(cfg)
    room = in_flight + 1
    floor = s2m.floor_now(s2)
    need = s2m.STOP_MARGIN * max(MIN_WEEKLY_DROP, s2m.largest_drop(runs, cells.PART, "weekly"))
    if meters["weekly"] - room * need < floor:
        if in_flight:
            return None
        raise Stop(3, f"Gemini weekly {meters['weekly']}% minus an expected {need:g} points is below the {floor}% floor")
    five_need = s2m.STOP_MARGIN * max(MIN_FIVE_HOUR_DROP, s2m.largest_drop(runs, cells.PART, "five_hour"))
    if meters["five_hour"] - room * five_need >= s2["five_hour_floor"]:
        return meters
    return None


def _line_stop(line):
    """The Stop a finished unit's line asks for (quota, a model or helper fault, a part S fault), or None."""
    reason = line["invalid_reason"]
    if reason == "quota":
        return Stop(3, "agy reported a quota error")
    if reason in s2m.STOP_FAULTS:
        return Stop(4, f"{reason}: a model or a helper is not the one this part measures. "
                       "Do not start the command again before the cause is known")
    if reason in cells.S_FAULTS:
        return Stop(4, f"{reason}: {cells.S_FAULTS[reason]}. Do not start the command again before the cause is known")
    return None


def _worse(old, new):
    """The stop to end on: the higher exit code (an EvalError counts as 2), the first one on a tie."""
    if old is None:
        return new
    code = (lambda e: getattr(e, "code", 2))
    return new if code(new) > code(old) else old


def _take(events, block):
    """The finished units' events: all that are there, after waiting for the first one when `block` (in short waits,
    so that Ctrl-C reaches the main thread at once)."""
    out = []
    while block:
        try:
            out.append(events.get(timeout=1.0))
            break
        except queue.Empty:
            continue
    while True:
        try:
            out.append(events.get_nowait())
        except queue.Empty:
            return out


def _run_slots(ctx, cfg, s2, part, tasks, unit_tasks, code_root, prompts, seed, version, retries, short, slots,
               start_fn, ask, tty, today, sleep):
    """The task loop of `run --slots N`: up to N units of a task at once, each in a thread of its own, started in the
    seeded order SLOT_STAGGER_S apart, with OPEN_SLOTS slots until a unit of this start has ended valid. The checks of
    the one-at-a-time loop hold, with these differences: a unit starts only when _slot_meters leaves room for every
    running unit, and only after every unit that ended meanwhile was read; while units run, a full meter waits for one of them to
    end (no meter read in between); with none running, the five-hour wait of agy_stage2.meter_gate. A unit that waits
    for its S set starts once that set is kept. A stop (a fault, two invalid lines in a row, a quota error, a gate)
    starts nothing more, lets the running units end with their lines, then ends the run with the worst stop. Ctrl-C
    (or any other error) stops every running agy (agy_bench.kill_running): those units write no line and run again
    on the next start. Nothing is drawn in place; the start and end of each unit are printed."""
    cancel = threading.Event()
    started = _cancellable(start_fn or ab.start_agy, cancel)
    events, running = queue.Queue(), {}
    try:
        return _slot_tasks(ctx, cfg, s2, part, tasks, unit_tasks, code_root, prompts, seed, version, retries, short,
                           slots, started, events, running, ask, tty, today, sleep)
    except BaseException:
        cancel.set()
        try:
            deadline = time.monotonic() + KILL_WAIT_S
            while any(r["thread"].is_alive() for r in running.values()) and time.monotonic() < deadline:
                ab.kill_running()
                for r in list(running.values()):
                    r["thread"].join(timeout=0.5)
        finally:                                   # a second Ctrl-C here still kills every agy
            ab.kill_running()
        raise


def _unit_worker(events, run_id, call):
    try:
        events.put((run_id, call(), None))
    except BaseException as e:                     # Cancelled, an EvalError, anything: the main thread decides
        events.put((run_id, None, e))


def _slot_tasks(ctx, cfg, s2, part, tasks, unit_tasks, code_root, prompts, seed, version, retries, short, slots,
                started, events, running, ask, tty, today, sleep):
    invalid_in_a_row, proven = 0, False            # proven: a unit of this start ended valid (then all slots open)
    for part_task in tasks:
        label = part_task["label"]
        unit_task = unit_tasks[part_task["code"]]
        brief = (code_root / unit_task.brief).read_text(encoding="utf-8")
        if not reference_gate(ctx, part_task):
            print(f"agy_s: {label} is dropped: no Claude reference run passed {part_task['code']}", flush=True)
            continue
        _models_gate(ctx, cfg, part)
        reason = version_stop(read_runs(ctx), label, version)
        if reason:
            raise Stop(3, reason)
        approved, attempted, stopping, waited, last_start, block = False, set(), None, 0.0, None, False
        while True:
            for run_id, line, err in _take(events, block and bool(running)):
                running.pop(run_id, None)
                attempted.add(run_id)
                if err is not None:
                    if not isinstance(err, Cancelled):
                        stopping = _worse(stopping, err)
                    continue
                print(f"  {label} {line['cell']}: " + watch.done_text(line), flush=True)
                if line["valid"]:
                    proven = True
                line_stop = _line_stop(line)
                if line_stop:                      # as in the one-at-a-time loop: a stop is never counted as invalid
                    stopping = _worse(stopping, line_stop)
                    continue
                invalid_in_a_row = 0 if line["valid"] else invalid_in_a_row + 1
                if invalid_in_a_row >= 2:
                    stopping = _worse(stopping, Stop(4, "two invalid units in a row: the setup may have changed. "
                                                        "Do not start the command again before the cause is known"))
            block = False
            if stopping is not None:
                if not running:
                    raise stopping
                block = True
                continue
            runs = read_runs(ctx)
            done = _done(runs)
            plan = cells.plan_task(part, label, seed, done, cells.kept_s_sets(ctx, label, short, done), short)
            failed = _failed(runs)
            todo = [e for e in plan if e["state"] in ("next", "todo") and e["run_id"] not in attempted
                    and e["run_id"] not in running and failed.get(e["run_id"], 0) <= retries]
            if not todo or len(running) >= (slots if proven else min(slots, OPEN_SLOTS)):
                if not running:
                    break
                block = True
                continue
            entry = todo[0]
            try:
                _date_gate(part, today)
                if not approved:
                    check_material_s(ctx, label, runs, ask=ask, tty=tty)
                    approved = True
                _models_gate(ctx, cfg, part)
                meters = _slot_meters(cfg, s2, _for_estimate(runs), len(running))
            except (Stop, ev.EvalError) as e:
                if not running:
                    raise
                stopping = _worse(stopping, e)
                continue
            if meters is None:
                if running:
                    block = True
                    continue
                wait = float(os.environ.get("AGY_STAGE2_WAIT_S") or s2m.WAIT_S)
                if waited >= s2m.WAIT_MAX_S or wait <= 0:
                    raise Stop(3, "the five-hour meter stays too low for one more unit; start the same command later")
                print(f"five-hour meter too low for one more unit: waiting {wait / 60:g} min for the window "
                      "(Ctrl-C is safe; the same command goes on later)", flush=True)
                sleep(wait)
                waited += wait
                continue
            waited = 0.0
            if last_start is not None:
                gap = SLOT_STAGGER_S - (time.monotonic() - last_start)
                if gap > 0:
                    sleep(gap)
            if not events.empty():                 # a unit ended during the meter read or the gap: read it first
                continue
            run_id = entry["run_id"]
            now_running = len(running) + 1
            extra = {"short": short, "order_index": entry["index"], "seed": seed, "slots": slots,
                     "concurrent": now_running, "weekly_before": meters["weekly"],
                     "five_hour_before": meters["five_hour"]}
            for r in running.values():
                r["extra"]["concurrent"] = max(r["extra"]["concurrent"], now_running)
            n_done = sum(1 for e in plan if e["state"] == "done")
            print(f"  [{entry['index'] + 1}/{len(plan)} · {n_done} done] {label} {entry['cell']} · "
                  f"started {time.strftime('%H:%M')} · limit {part['print_timeout_s'] // 60} min · "
                  f"{now_running} of {slots} running", flush=True)
            call = (lambda cell=entry["cell"], rid=run_id, x=extra:
                    run_unit(ctx, cfg, part, unit_task, brief, prompts, label, cell, rid, x, start_fn=started))
            thread = threading.Thread(target=_unit_worker, args=(events, run_id, call), daemon=True,
                                      name=f"unit {run_id}")
            running[run_id] = {"thread": thread, "extra": extra}
            thread.start()
            last_start = time.monotonic()
        now = ab.agy_version(cfg)
        if now != version:
            raise Stop(3, f"agy is {now} now, not {version}: {label} was made on {version}; nothing more starts")
        runs = read_runs(ctx)
        failed = _failed(runs)
        done = _done(runs)
        plan = cells.plan_task(part, label, seed, done, cells.kept_s_sets(ctx, label, short, done), short)
        left = [e for e in plan if e["state"] != "done"]
        if left:
            exhausted = [e["cell"] for e in left if failed.get(e["run_id"], 0) > retries]
            note = f"; {len(exhausted)} exhausted ({', '.join(exhausted)})" if exhausted else ""
            raise Stop(3, f"{label} has {len(left)} units left ({', '.join(e['cell'] for e in left)}){note}; "
                          "the same command finishes it later")
    return 0
