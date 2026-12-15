#!/usr/bin/env python3
"""agy_s  --  part S of the Antigravity measurement (results/PREREGISTERED-2026-11-21-antigravity-stage2.md, "Part S").

    python3 evals/probes/agy_s.py setup [--templates DIR]   # build the scaffold once; check trees and checklists
    python3 evals/probes/agy_s.py plan                      # the seeded order per task, done, next, waiting (no model)
    python3 evals/probes/agy_s.py run [--short] [--task L] [--slots N]   # the owner runs it in Terminal (models)
    python3 evals/probes/agy_s.py watch [--once] [--every S] [--task L] [--short]   # what runs now (no model)
    python3 evals/probes/agy_s.py grade --task L [--max-usd N]   # after a task's last unit (claude -p judge)
    python3 evals/probes/agy_s.py report [--json]           # per task and cell, pooled per arm

Exit codes: 0 done; 2 an error (one line on stderr); 3 a stop (31 December 2026, a model id gone, a version change,
the meters, a quota error, units left); 4 a fault stop (a model that is not the one set, two invalid units in a
row); 130 interrupted.

The pieces: agy_s_cells (cells, order, prompts, policy), agy_s_folder (scaffold, run folder, kept trees), agy_s_run
(the agy command, one unit, the stops, run), agy_s_watch (the watch screen and run's live line), agy_s_grade
(grading), agy_s_report (report).
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_s_cells as cells  # noqa: E402
import agy_s_folder as folder  # noqa: E402
import agy_s_grade as grade  # noqa: E402
import agy_s_report as report  # noqa: E402
import agy_s_run as run  # noqa: E402
import agy_s_watch as watch  # noqa: E402
import code_bench as cb  # noqa: E402
import evalkit as ev  # noqa: E402

CHECKLISTS = Path("specs") / "checklists"      # under ctx.private: <code>.json
CODE_ROOT = Path("code")                       # under ctx.private: code_bench's root (tasks.json, tasks/<code>/)
TREES = ("start", "reference", "hidden")


def cmd_setup(ctx, args):
    """Build the scaffold once (agy_s_folder.build_scaffold from args.templates or agy_s_folder.DEFAULT_TEMPLATES) and
    check, for each task of part S, that code_bench's installed start/, reference/ and hidden/ trees and the checklist
    private/specs/checklists/<code>.json exist; an ev.EvalError names the first task and what is missing. No model."""
    _cfg, _s2, part = cells.load_part(ctx)
    code_root = ctx.private / CODE_ROOT
    for task in part["tasks"]:
        label, code = task["label"], task["code"]
        tdir = cb.task_dir(code_root, code)
        for name in TREES:
            if not (tdir / name).is_dir():
                raise ev.EvalError(f"task {label} ({code}): the installed {name} tree is missing at {tdir / name}")
        checklist = ctx.private / CHECKLISTS / f"{code}.json"
        if not checklist.is_file():
            raise ev.EvalError(f"task {label} ({code}): checklist missing at {checklist}")
    templates = Path(args.templates) if args.templates else folder.DEFAULT_TEMPLATES
    digest = folder.build_scaffold(ctx, templates)
    print(f"agy_s: scaffold ready at {folder.scaffold_root(ctx)} (sha256 {digest[:12]})")
    return 0


def cmd_plan(ctx, args):
    """Print, per task in the part's order, "<label> (<code>): <done> of 24 done" and one line per unit in its seeded
    order: "  <index> <cell> <state>" with " (waits for <S cell>)" when it waits. The seed comes from
    agy_s_cells.plan_seed (drawn and written on first use). Starts no agy. Returns 0."""
    _cfg, _s2, part = cells.load_part(ctx)
    seed = cells.plan_seed(ctx)
    done = cells.counted_ids(run.read_runs(ctx))
    for task in part["tasks"]:
        plan = cells.plan_task(part, task["label"], seed, done, cells.kept_s_sets(ctx, task["label"], False, done))
        n_done = sum(1 for entry in plan if entry["state"] == "done")
        print(f"{task['label']} ({task['code']}): {n_done} of {len(plan)} done")
        for entry in plan:
            line = f"  {entry['index']} {entry['cell']} {entry['state']}"
            if entry["waits_for"]:
                line += f" (waits for {entry['waits_for']})"
            print(line)
    return 0


def build_parser():
    """The argparse parser: setup [--templates], plan, run [--short] [--task], watch [--once] [--every] [--task]
    [--short], grade --task [--max-usd], report [--json]."""
    p = argparse.ArgumentParser(prog="agy_s", description="part S of the Antigravity measurement")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("setup", help="build the scaffold once; check trees and checklists")
    sp.add_argument("--templates")
    sub.add_parser("plan", help="the seeded order per task (no model)")
    sp = sub.add_parser("run", help="run the units (models)")
    sp.add_argument("--short", action="store_true")
    sp.add_argument("--task")
    sp.add_argument("--slots", type=int, default=1, help="units at once, 1 to 4 (default 1: one at a time)")
    sp = sub.add_parser("watch", help="what runs now, redrawn every few seconds (no model, safe beside run)")
    sp.add_argument("--once", action="store_true")
    sp.add_argument("--every", type=float, default=watch.EVERY_S)
    sp.add_argument("--task")
    sp.add_argument("--short", action="store_true")
    sp = sub.add_parser("grade", help="grade a task after its last unit")
    sp.add_argument("--task", required=True)
    sp.add_argument("--max-usd", type=float, dest="max_usd")
    sp = sub.add_parser("report", help="per task and cell, pooled per arm")
    sp.add_argument("--json", action="store_true")
    return p


def main(argv=None):
    """Parse, make the evals context (evalkit.Ctx), dispatch; ev.EvalError -> "agy_s: <message>" on stderr and 2;
    KeyboardInterrupt -> 130."""
    args = build_parser().parse_args(argv)
    try:
        ctx = ev.Ctx()
        dispatch = {"setup": cmd_setup, "plan": cmd_plan, "run": run.cmd_run, "watch": watch.cmd_watch, "grade": grade.cmd_grade,
                    "report": report.cmd_report}
        return dispatch[args.cmd](ctx, args)
    except ev.EvalError as e:
        print(f"agy_s: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("agy_s: interrupted; the running agy was killed. The same command goes on from here.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
