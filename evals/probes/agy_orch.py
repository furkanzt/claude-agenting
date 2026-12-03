#!/usr/bin/env python3
"""agy_orch  --  the core of the Orchestrator instrument of stage 2 (no model call, nothing is written).

An Orchestrator (agy 1.5.15) is one conversation of two models: a planner that plans read-only and hands over with the
tool call exit_plan_mode {plan}, and an executor that edits files and runs tests and hands back with enter_plan_mode
{reason}. A cell of the kind "orchestrator" in bench.json:

    {"kind": "orchestrator", "planner": "gemini-4-carbon-low", "executor": "gemini-4-hydrogen-medium",
     "model_id": "gemini-pro-orchestrator", "pools": ["gemini"]}

    planner, executor   model ids with the effort; two different ones, or the roles could not be told apart
    model_id            the --model id (model_arg() says which), because the bench's records, hashes and reports read
                        it; which models ran is never read from it, only from judge_calls()
    model_arg           optional: another --model id than the planner family's, for a probe that needs the conflict
    raw_orchestrator    optional: the settings' pair exactly as given, for a probe that needs a nonsense value

Which one agy obeys when --model, --settings and the saved settings differ is not known here: the probes of P0 say it.
No Claude, GPT or Argon model may be named in any of these keys, and judge_calls() reads from agy's own records what
ran. A hand-over in a run is proven by the calls of both models (judge_calls), not by the hook log: the hook sees
that plan mode was asked for (hand_overs), not that the other model answered. It also sees only its own refusals,
not those of agy or of the owner's guards.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_store as store  # noqa: E402
import evalkit as ev  # noqa: E402

KIND = "orchestrator"
ROLES = ("planner", "executor")
CELL_KEYS = ev.ORCHESTRATOR_KEYS
MODEL_RE = re.compile(r"gemini-4-(neon|carbon|hydrogen)-(low|medium|high|xhigh)")
EFFORT_NAMES = {"low": "Low", "medium": "Medium", "high": "High", "xhigh": "XHigh"}
ORCHESTRATOR_IDS = {"neon": "gemini-pro-orchestrator-neon", "carbon": "gemini-pro-orchestrator"}
NEVER_SAVED = re.compile(r"claude|gpt", re.I)
NEVER_NAMED = re.compile(r"claude|gpt|argon", re.I)
PLAN_TOOLS = ("exit_plan_mode", "enter_plan_mode")


# -- the cell ----------------------------------------------------------------

def parts_of_id(model_id):
    """(family, effort) of a model the Orchestrator may run on."""
    found = MODEL_RE.fullmatch(model_id) if isinstance(model_id, str) else None
    if not found:
        raise ev.EvalError("an Orchestrator of stage 2 runs on gemini-4-neon, -carbon or -hydrogen with an effort, "
                           f"not on {model_id!r}")
    return found.groups()


def display_name(model_id):
    """agy's display name, which its settings use: gemini-4-neon-xhigh is "Gemini 4 Neon (XHigh)"."""
    family, effort = parts_of_id(model_id)
    return f"Gemini 4 {family.capitalize()} ({EFFORT_NAMES[effort]})"


def check_cell(cell):
    """Refuses a pair that may not run or could not be told apart."""
    for role in ROLES:
        parts_of_id(cell.get(role))
    if cell["planner"] == cell["executor"]:
        raise ev.EvalError(f"planner and executor are both {cell['planner']}, so the roles could not be told apart")
    raw = json.dumps(cell.get("raw_orchestrator"))
    if NEVER_NAMED.search(raw):
        raise ev.EvalError(f"no Claude, GPT or Argon model may be planner or executor: {raw}")


def model_arg(cell):
    """The --model id of a cell: its "model_arg", or the Orchestrator of the planner's family."""
    check_cell(cell)
    if "model_arg" in cell:
        if cell["model_arg"] not in ORCHESTRATOR_IDS.values():
            parts_of_id(cell["model_arg"])
        return cell["model_arg"]
    family, _ = parts_of_id(cell["planner"])
    if family not in ORCHESTRATOR_IDS:
        raise ev.EvalError(f"agy has no Orchestrator with a {family} planner: {cell['planner']}")
    return ORCHESTRATOR_IDS[family]


def settings_for(cfg, cell):
    """The --settings object: the bench's own and the cell's pair."""
    check_cell(cell)
    pair = {role: display_name(cell[role]) for role in ROLES}
    return {**cfg["settings"], "orchestrator": cell.get("raw_orchestrator", pair)}


def check_part_cell(name, cell):
    """Refuses a cell of a part that names a pair it may not run, or that would be run as something else. Cells
    without the Orchestrator's kind and keys pass."""
    keys = [k for k in CELL_KEYS if k in cell]
    if cell.get("kind") != KIND:
        if keys:
            raise ev.EvalError(f"{name} names {', '.join(keys)} and is not of the kind {KIND!r}")
        return
    try:
        want = model_arg(cell)
    except ev.EvalError as e:
        raise ev.EvalError(f"{name}: {e}")
    if cell.get("model_id") != want:
        raise ev.EvalError(f"{name}: model_id is {cell.get('model_id')!r}, not its --model id {want}")


def saved_pair_problem(home=None):
    """Why the owner's saved settings could put a Claude or GPT model into an Orchestrator run, or None. A settings file
    that cannot be read is a problem too, because it proves nothing."""
    path = Path(home or ab.agy_home()) / ".gemini" / "antigravity-cli" / "settings.json"
    try:
        saved = json.loads(path.read_text(encoding="utf-8")).get("orchestrator")
    except FileNotFoundError:
        return None
    except (OSError, ValueError, AttributeError):
        return f"{path} cannot be read, so its orchestrator key is not known"
    pair = saved if isinstance(saved, dict) else {"orchestrator": saved}
    bad = [f"{role} {json.dumps(value)}" for role, value in pair.items() if NEVER_SAVED.search(json.dumps(value))]
    return f"the saved orchestrator key names a Claude or GPT model: {', '.join(bad)}" if bad else None


# -- what ran ------------------------------------------------------------------

def judge_calls(conversation_id, cell, after_call=0):
    """What the models of a conversation did after its first `after_call` calls, from agy's own records:
    planner_calls, executor_calls, usage per role, and
    state: "handed over" (both ran), "planner only" or "executor only" (results, not faults), None (neither ran);
    fault: "model_mismatch" when a call ran any other model (named in other_models), "no_store_record" when the records
    are missing, do not agree or hold no call of this turn, else None."""
    check_cell(cell)
    try:
        used = store.usage_by_model(conversation_id, after_call)
    except store.StoreError:
        used = {}
    usage = {role: used.get(cell[role]) or {**dict.fromkeys(store.USAGE_FIELDS, 0), "model_calls": 0} for role in ROLES}
    planned, executed = (usage[role]["model_calls"] for role in ROLES)
    others = sorted(set(used) - {cell[role] for role in ROLES})
    return {"planner_calls": planned, "executor_calls": executed, "usage": usage, "other_models": others,
            "state": ("handed over" if planned and executed else "planner only" if planned
                      else "executor only" if executed else None),
            "fault": "no_store_record" if not used else "model_mismatch" if others else None}


def hand_overs(lines):
    """{"exit_plan_mode", "enter_plan_mode": calls, "denied": how many of them the guard refused, "evidence_ok"} of one
    conversation's hook log lines. "planner only" counts as evidence only when the guard saw the conversation and
    refused no hand-over."""
    calls = [x for x in lines if x.get("event") == "PreToolUse" and x.get("tool") in PLAN_TOOLS]
    denied = sum(1 for x in calls if x.get("decision") == "deny")
    return {**{tool: sum(1 for x in calls if x["tool"] == tool) for tool in PLAN_TOOLS}, "denied": denied,
            "evidence_ok": bool(lines) and not denied}
