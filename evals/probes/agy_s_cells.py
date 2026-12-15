#!/usr/bin/env python3
"""agy_s_cells  --  part S's cells, arms, seeded order, frozen prompts and guard policy (no model call).

Part S (results/PREREGISTERED-2026-11-21-antigravity-stage2.md, section "Part S") lives in bench.json under
stages.2.parts.S. Its 24 cells per task:

    S:<n>          direct, model gemini-4-<n>, n in NEON: writes the spec files only
    P:<n>+<h>      direct, model gemini-4-<h>, h in HYDROGEN: builds on S:<n>'s spec files (locked)
    O:<n>+<h>      orchestrator, planner gemini-4-<n>, executor gemini-4-<h>: the full flow from the brief
    W:alone        direct gemini-4-neon-medium: the full flow
    W:help         direct gemini-4-neon-medium: the full flow, coding handed to bench-bulk-coder helpers
    O:spec         orchestrator, planner and executor DEFAULT_PAIR (Neon High, Hydrogen High), set in its --settings
                   like every O cell since 15 December: builds on S:neon-medium's spec files

The part's other keys (all read here):
    "tasks": [{"label": "code-03", "code": "code-03", "formal": "tla"}, ...]   the plan's order
    "agent": "default"     every run uses agy's default agent
    "folder": "guarded"
    "print_timeout_s"      the time limit of one run
    "call_cap"             the guard's cap on tool calls in one run
    "tools"                the tools a run's guard policy allows (agy's default agent's tool names)
    "stop_on"              "2026-12-31": nothing starts on or after that day
    "prompts"              "agy/part-s-prompts.md" (relative to the evals root)

Records of the part: results/agy-s-runs.jsonl and results/agy-s-scores.jsonl; private/s/ holds the plan file,
the answers, the final trees and the S sets.
"""

import json
import random
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_orch as orch  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import evalkit as ev  # noqa: E402

PART = "S"
NEON = ("neon-medium", "neon-high", "neon-xhigh")
HYDROGEN = ("hydrogen-medium", "hydrogen-high", "hydrogen-xhigh")
ARMS = ("S", "P", "O", "W-alone", "W-help", "O-spec")
SHORT_CELLS = ("S:neon-medium", "P:neon-medium+hydrogen-medium", "O:neon-medium+hydrogen-medium",
               "W:alone", "W:help", "O:spec")
SHORT_TASK = "code-03"
# O:spec's pair, the plan's expected default. Set in --settings since 15 December: left to agy, it took the owner's own
# agy settings, and O:spec's first units ran Neon Medium with Neon High
DEFAULT_PAIR = ("gemini-4-neon-high", "gemini-4-hydrogen-high")
FORMALS = ("tla", "lean")
PLAN_FILE = Path("s") / "plan.json"                 # under ctx.private
PROMPT_SECTIONS = ("SPEC", "BUILD", "HELP", "ANSWER")
HELPER_TYPE = "bench-bulk-coder"


def expected_cells():
    """{cell name: spec} of the 24 cells part S must have, exactly as bench.json writes them:
    direct cells {"kind": "direct", "model_id", "pools": ["gemini"]}; orchestrator cells {"kind": "orchestrator",
    "planner", "executor", "model_id": the Neon Orchestrator's --model id, "pools": ["gemini"]}, O:spec among them with
    the DEFAULT_PAIR as planner and executor."""
    neon_orch = orch.ORCHESTRATOR_IDS["neon"]
    out = {}
    for n in NEON:
        out[f"S:{n}"] = {"kind": "direct", "model_id": f"gemini-4-{n}", "pools": ["gemini"]}
    for n in NEON:
        for h in HYDROGEN:
            out[f"P:{n}+{h}"] = {"kind": "direct", "model_id": f"gemini-4-{h}", "pools": ["gemini"]}
    for n in NEON:
        for h in HYDROGEN:
            out[f"O:{n}+{h}"] = {"kind": orch.KIND, "planner": f"gemini-4-{n}", "executor": f"gemini-4-{h}",
                                 "model_id": neon_orch, "pools": ["gemini"]}
    out["W:alone"] = {"kind": "direct", "model_id": "gemini-4-neon-medium", "pools": ["gemini"]}
    out["W:help"] = {"kind": "direct", "model_id": "gemini-4-neon-medium", "pools": ["gemini"]}
    out["O:spec"] = {"kind": orch.KIND, "planner": DEFAULT_PAIR[0], "executor": DEFAULT_PAIR[1],
                     "model_id": neon_orch, "pools": ["gemini"]}
    return out


def counts(line):
    """Whether a runs line counts as its unit done: it is valid and, for an Orchestrator cell of the plan, the planner
    (model_main) and executor (model_executor) it recorded are not other than the cell's pair; an unknown one (None)
    counts. A valid line that does not count is no failed try either, so the unit is made again (production bug of
    15 December: O:spec's first units ran a pair taken from the owner's own agy settings)."""
    if not line.get("valid"):
        return False
    cell = expected_cells().get(line.get("cell"))
    if not cell or cell.get("kind") != orch.KIND:
        return True
    for key, want in (("model_main", cell["planner"]), ("model_executor", cell["executor"])):
        got = line.get(key)
        if got is not None and got != want:
            return False
    return True


def counted_ids(runs, short=False):
    """The run ids of the lines that count (counts), of short lines when `short`, else of full ones."""
    return {r["run_id"] for r in runs if bool(r.get("short")) == short and counts(r)}


def check_part(part):
    """Raises ev.EvalError when part S's cells are not exactly expected_cells(), or when a task entry lacks a
    label, a code or a formal rule in FORMALS, or a label appears twice."""
    if part.get("cells") != expected_cells():
        raise ev.EvalError("part S's cells are not the 24 cells of the plan (see expected_cells)")
    labels = []
    for task in part.get("tasks") or []:
        if not isinstance(task, dict) or not task.get("label") or not task.get("code"):
            raise ev.EvalError(f"part S task needs a label and a code: {task!r}")
        if task.get("formal") not in FORMALS:
            raise ev.EvalError(f"part S task {task['label']} has no formal rule in {FORMALS}: {task.get('formal')!r}")
        labels.append(task["label"])
    if len(set(labels)) != len(labels):
        raise ev.EvalError(f"part S names a task label twice: {labels}")


def load_part(ctx):
    """(cfg, s2, part): stage 2 loaded by agy_stage2.load (which checks every cell), part S checked."""
    cfg, s2 = s2m.load(ctx)
    part = s2m.part_of(s2, PART)
    check_part(part)
    return cfg, s2, part


def arm_of(cell_name):
    """The arm of a cell: "S", "P", "O", "W-alone", "W-help" or "O-spec". An unknown name is an ev.EvalError."""
    if cell_name not in expected_cells():
        raise ev.EvalError(f"part S has no cell {cell_name!r}")
    if cell_name == "O:spec":
        return "O-spec"
    head, _, rest = cell_name.partition(":")
    if head == "W":
        return f"W-{rest}"
    return head


def s_cell_of(cell_name):
    """The S cell whose spec files a cell builds on: S:<n> for P:<n>+<h>, S:neon-medium for O:spec, else None."""
    arm = arm_of(cell_name)
    if arm == "P":
        return "S:" + cell_name.split(":", 1)[1].split("+", 1)[0]
    if arm == "O-spec":
        return f"S:{NEON[0]}"
    return None


def slug(name):
    """A folder-safe form of a cell name or label: every character outside [A-Za-z0-9._-] becomes "_"."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def kept_s_sets(ctx, task_label, short, done):
    """The S cells of a task whose S set P and O:spec units may build on: the S unit has a valid line (its run id is in
    `done`) and its S set is kept (agy_s_folder.s_set_dir). A set left by an earlier try whose line was moved aside, or
    by an S unit that is being made again, does not count (review of 8 December)."""
    import agy_s_folder as folder                      # agy_s_folder does not import this module
    return {c for c in expected_cells() if arm_of(c) == "S" and unit_id(task_label, c, short) in done
            and folder.s_set_dir(ctx, task_label, c, short).is_dir()}


def unit_id(task_label, cell_name, short=False):
    """The fixed run id of a unit, safe as a folder name; a short unit's id differs ("short-" prefix)."""
    prefix = "short-" if short else ""
    return f"{prefix}{slug(task_label)}__{slug(cell_name)}"


def plan_seed(ctx, draw=None):
    """The part's seed: read from private/s/plan.json, or drawn once (draw() or secrets.randbits(32)) and written
    there with the time it was drawn. Never drawn again once the file holds one."""
    path = ctx.private / PLAN_FILE
    if path.exists():
        seed = ev.read_json(path).get("seed")
        if not isinstance(seed, int):
            raise ev.EvalError(f"{path} holds no integer seed")
        return seed
    seed = draw() if draw else secrets.randbits(32)
    drawn = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ev.write_json_atomic(path, {"seed": seed, "drawn": drawn})
    return seed


def task_order(part, task_label, seed):
    """The fixed order of a task's 24 cells: the three S cells shuffled, then the other 21 shuffled, both with
    random.Random seeded by (seed, task_label), so the same seed and task always give the same order."""
    names = sorted(part["cells"])
    s_units = [n for n in names if arm_of(n) == "S"]
    others = [n for n in names if arm_of(n) != "S"]
    rng = random.Random(f"{seed}:{task_label}")
    rng.shuffle(s_units)
    rng.shuffle(others)
    return s_units + others


def plan_task(part, task_label, seed, done, s_sets, short=False):
    """The plan of one task: one dict per cell in task_order (or SHORT_CELLS for a short plan):
    {"cell", "run_id", "index" (0-based place in the order), "state", "waits_for"}.
    state: "done" when the run id is in `done`; "waits" when its S cell (s_cell_of) is not in `s_sets`
    (waits_for names it); else "next" for the first such unit and "todo" for the rest."""
    order = list(SHORT_CELLS) if short else task_order(part, task_label, seed)
    plan, next_taken = [], False
    for index, cell in enumerate(order):
        run_id = unit_id(task_label, cell, short)
        base = s_cell_of(cell)
        entry = {"cell": cell, "run_id": run_id, "index": index, "state": None, "waits_for": None}
        if run_id in done:
            entry["state"] = "done"
        elif base and base not in s_sets:
            entry["state"], entry["waits_for"] = "waits", base
        elif not next_taken:
            entry["state"], next_taken = "next", True
        else:
            entry["state"] = "todo"
        plan.append(entry)
    return plan


def load_prompts(path):
    """The frozen texts of evals/agy/part-s-prompts.md: {"SPEC", "BUILD", "HELP", "ANSWER"}. A section is the text
    under its "## <NAME>" heading up to the next "## " heading, stripped. A missing section is an ev.EvalError."""
    sections, current = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    out = {}
    for name in PROMPT_SECTIONS:
        if name not in sections:
            raise ev.EvalError(f"{path} has no section ## {name}")
        out[name] = "\n".join(sections[name]).strip()
    return out


def prompt_for(cell_name, brief, prompts):
    """The whole message of a run: the brief, a blank line, the arm's texts joined by blank lines, then ANSWER.
    S: SPEC. P and O:spec: BUILD. O and W:alone: SPEC, BUILD. W:help: SPEC, BUILD, HELP."""
    arm = arm_of(cell_name)
    if arm == "S":
        sections = ["SPEC"]
    elif arm in ("P", "O-spec"):
        sections = ["BUILD"]
    elif arm in ("O", "W-alone"):
        sections = ["SPEC", "BUILD"]
    else:
        sections = ["SPEC", "BUILD", "HELP"]
    texts = [brief.strip(), *(prompts[name] for name in sections), prompts["ANSWER"]]
    return "\n\n".join(texts)


def skill_reads():
    """The folders outside a run's working directory that its guard lets a read tool open: agy's plugins, config
    skills and skills folders under the agy home (ab.agy_home()). Every run is told to use the tdd-bdd-harness skill,
    which is a SKILL.md in one of them."""
    gemini = ab.agy_home() / ".gemini"
    return [str(gemini / "config" / "plugins"), str(gemini / "config" / "skills"), str(gemini / "skills")]


HARNESS_COMMANDS = ("python3 scripts/quality/formal_stamp.py", "python3 scripts/quality/build_coverage_matrix.py",
                    "python3 scripts/quality/apply_backed_by.py",
                    "python3 -m pytest scripts/quality/test_catalogue_integrity.py")
FROZEN = ("scripts/quality",)


# The guard's stamp runner (evals/agy/eval_hook.py STAMP_RUNNER): the word its rewritten stamp line carries.
STAMP_RUNNER = "stamp-outside"
# The prefix of the guard's reason when it failed on a call (evals/agy/eval_hook.py GUARD_ERROR).
GUARD_ERROR = "the bench guard failed on this call"
# Invalid reasons that stop part S's run (exit 4) besides agy_stage2.STOP_FAULTS, with what the stop says:
# - "stamp_not_rewritten": the guard approved a TLA+ stamp but its runner never ran, so agy ran the model's own line
#   outside the sandbox in its place;
# - "guard_fault": the guard failed on a call of the main chat, or denied it a tool that every role of part S has
#   (the second short run's Orchestrator unit of 8 December, taken for a helper: 9 of 10 calls denied, yet valid).
S_FAULTS = {"stamp_not_rewritten": "agy did not run the guard's rewritten stamp line",
            "guard_fault": "the guard failed on the chat's call or denied it a tool its role has"}


def policy_for(part, cell_name, test_command=None, locked=(), quality=None):
    """The guard's v2 policy of one run (evals/agy/eval_hook.py decide_v2), with "v": 2, "call_cap", "deny_bypass":
    true, "git_approve": true (the guard approves the allowed git commands and runs them outside agy's sandbox),
    "stamp_approve": true and, given `quality` (the bench's scripts/quality/ folder, agy_s_folder.quality_dir),
    "stamp_quality" (the guard runs the bench's `formal_stamp.py stamp specs/X.tla` outside the sandbox on a snapshot of
    the run: inside it Java cannot be found) and "reads" (skill_reads: the skill is read from outside the folder). Every role may also use git (SPEC and
    BUILD both commit), run the task's one-file `test_command` and the scaffold's HARNESS_COMMANDS (BUILD stamps the
    formal rule), and may not write under FROZEN, so the scripts it runs stay the bench's, nor (P and O:spec) the
    `locked` S-set files outside features/ (the formal rule it builds on):
    - S: "chat_models" [its model], roles.chat {"tools": part tools, "write": "spec"} (features/, specs/, proofs/);
    - P and W:alone: the same with "write": "all";
    - W:help: roles.chat {"tools": part tools + ["invoke_subagent"], "write": "no_source" (specs and tests, no source
      file), "invoke": {"types": [HELPER_TYPE]}}, roles.helper {"tools": part tools, "write": "all"};
    - O and O:spec: "role_by": "conversation", "plan_mode": true, roles.chat {"tools": part tools, "write": "all"}."""
    arm = arm_of(cell_name)
    tools = list(part["tools"])

    def role(write, extra_tools=()):
        out = {"tools": tools + list(extra_tools), "write": write, "git": True,
               "commands": list(HARNESS_COMMANDS),
               "frozen": list(FROZEN) + sorted(f for f in locked if not f.startswith("features/"))}
        if test_command:
            out["test_command"] = test_command
        return out

    policy = {"v": 2, "call_cap": part["call_cap"], "deny_bypass": True, "git_approve": True, "stamp_approve": True,
              "reads": skill_reads()}
    if quality is not None:
        policy["stamp_quality"] = str(quality)
    if arm == "S":
        policy.update(chat_models=[part["cells"][cell_name]["model_id"]], roles={"chat": role("spec")})
    elif arm in ("P", "W-alone"):
        policy.update(chat_models=[part["cells"][cell_name]["model_id"]], roles={"chat": role("all")})
    elif arm == "W-help":
        policy.update(chat_models=[part["cells"][cell_name]["model_id"]],
                      roles={"chat": dict(role("no_source", ["invoke_subagent"]), invoke={"types": [HELPER_TYPE]}),
                             "helper": role("all")})
    else:
        policy.update(role_by="conversation", plan_mode=True, roles={"chat": role("all")})
    return policy


def models_needed(part):
    """The sorted ids agy must list for part S: every direct model_id, every planner and executor, and each
    Orchestrator's --model id (agy_orch.model_arg)."""
    ids = set()
    for cell in part["cells"].values():
        if cell.get("kind") == orch.KIND:
            ids.update([cell["planner"], cell["executor"], orch.model_arg(cell)])
        else:
            ids.add(cell["model_id"])
    return sorted(ids)
