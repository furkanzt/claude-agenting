#!/usr/bin/env python3
"""agy_s_report  --  part S's report: per task and cell, then pooled per arm; descriptive; the prereg's verdict rule.

Short lines are never counted. A unit is one row: its last valid line (a retried unit has several lines under one
run id; the invalid ones are counted apart, never as rows, and a unit with no valid line is a missing row). A row's tokens are weighted under both of stage 2's weightings (agy_stage2.WEIGHTS,
agy_stage2.weighted). The cost of a setup that builds on an S set (P cells and O:spec) includes its S unit's tokens
on the same task ("setup_w1", "setup_w2"); other cells' setup cost is their own.
"""

import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_s_cells as cells  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import evalkit as ev  # noqa: E402

CHEAPER = 0.75          # "at least 25% cheaper"
MORE_CORRECT = 2        # "correct on at least two more of the tasks run"
EPS = 1e-9
RUNS_FILE = "agy-s-runs.jsonl"
SCORES_FILE = "agy-s-scores.jsonl"


def _sum(values):
    """The sum of the numbers in `values`, None left out; None when there is none."""
    kept = [x for x in values if isinstance(x, (int, float))]
    return sum(kept) if kept else None


def counted_runs(runs):
    """The counted lines, one per unit: for each run id of a non-short line, its last line that counts
    (agy_s_cells.counts: valid, and an Orchestrator's recorded pair not another than its cell's). A run id with none
    has none. Order: the first appearance of the run id."""
    last, order = {}, []
    for r in runs:
        if r.get("short"):
            continue
        if r["run_id"] not in order:
            order.append(r["run_id"])
        if cells.counts(r):
            last[r["run_id"]] = r
    return [last[rid] for rid in order if rid in last]


def invalid_lines(runs):
    """{run id: number of invalid lines} of the non-short lines, ids with none left out."""
    out = {}
    for r in runs:
        if not r.get("short") and not r.get("valid"):
            out[r["run_id"]] = out.get(r["run_id"], 0) + 1
    return out


def report_rows(runs, scores):
    """One row per (task, cell) of the counted runs (counted_runs): {"task", "cell", "arm", "run_id", "valid",
    "result", "correct", "escaped", "fit", "formal", "coverage", "promise", "w1", "w2", "setup_w1", "setup_w2",
    "minutes", "invalid_lines" (invalid lines of its run id before it)}; ungraded fields are None. Sorted by task
    order of appearance, then cell."""
    counted = counted_runs(runs)
    invalid = invalid_lines(runs)
    by_run = {s["run_id"]: s for s in scores}
    by_key = {(r["task"], r["cell"]): r for r in counted}
    task_order = list(dict.fromkeys(r["task"] for r in counted))
    rows = []
    for run in counted:
        task, cell = run["task"], run["cell"]
        score = by_run.get(run["run_id"], {})
        w1, w2 = (s2m.weighted(run, w) for w in s2m.WEIGHTS)
        setup_w1, setup_w2 = w1, w2
        base = cells.s_cell_of(cell)
        if base is not None:
            s_run = by_key.get((task, base))
            s_w1, s_w2 = (s2m.weighted(s_run, w) for w in s2m.WEIGHTS) if s_run else (None, None)
            setup_w1 = w1 + s_w1 if w1 is not None and s_w1 is not None else None
            setup_w2 = w2 + s_w2 if w2 is not None and s_w2 is not None else None
        seconds = run.get("duration_s")
        rows.append({"task": task, "cell": cell, "arm": cells.arm_of(cell), "run_id": run["run_id"],
                     "valid": run.get("valid"), "result": run.get("result"), "correct": score.get("correct"),
                     "escaped": score.get("escaped"), "fit": score.get("fit"), "formal": score.get("formal"),
                     "coverage": score.get("coverage"), "promise": score.get("promise"), "w1": w1, "w2": w2,
                     "setup_w1": setup_w1, "setup_w2": setup_w2,
                     "minutes": seconds / 60 if isinstance(seconds, (int, float)) else None,
                     "invalid_lines": invalid.get(run["run_id"], 0)})
    rows.sort(key=lambda row: (task_order.index(row["task"]), row["cell"]))
    return rows


def pooled(rows):
    """{arm: {"units", "graded", "correct", "escaped", "fit", "formal_pass", "coverage" (mean or None),
    "w1", "w2" (sums of setup cost), "minutes", "invalid_lines"}} over the rows of each arm."""
    out = {}
    for arm in dict.fromkeys(row["arm"] for row in rows):
        mine = [row for row in rows if row["arm"] == arm]
        coverage = [row["coverage"] for row in mine if isinstance(row["coverage"], (int, float))]
        out[arm] = {"units": len(mine),
                    "graded": sum(1 for row in mine if row["correct"] is not None),
                    "correct": sum(1 for row in mine if row["correct"] is True),
                    "escaped": sum(1 for row in mine if row["escaped"] is True),
                    "fit": sum(1 for row in mine if row["fit"] is True),
                    "formal_pass": sum(1 for row in mine if row["formal"] == "pass"),
                    "coverage": statistics.mean(coverage) if coverage else None,
                    "w1": _sum(row["setup_w1"] for row in mine),
                    "w2": _sum(row["setup_w2"] for row in mine),
                    "minutes": _sum(row["minutes"] for row in mine),
                    "invalid_lines": sum(row["invalid_lines"] for row in mine)}
    return out


def setups(rows):
    """{cell: {"tasks": tasks run, "correct": tasks correct, "w1", "w2": summed setup cost}} for verdict()."""
    out = {}
    for cell in dict.fromkeys(row["cell"] for row in rows):
        mine = [row for row in rows if row["cell"] == cell]
        out[cell] = {"tasks": len(mine), "correct": sum(1 for row in mine if row["correct"] is True),
                     "w1": _sum(row["setup_w1"] for row in mine), "w2": _sum(row["setup_w2"] for row in mine)}
    return out


def _cheaper(a, b):
    """Whether cost a is at most CHEAPER times cost b under both weightings."""
    return all(x is not None and y is not None and x <= CHEAPER * y + EPS for x, y in ((a["w1"], b["w1"]),
                                                                                       (a["w2"], b["w2"])))


def verdict(a, b):
    """"better" when setup a is correct on at least MORE_CORRECT more tasks than b, or equally correct and its cost
    is at most CHEAPER times b's under both weightings; "worse" for the mirror case; else "none"."""
    if a["correct"] - b["correct"] >= MORE_CORRECT or (a["correct"] == b["correct"] and _cheaper(a, b)):
        return "better"
    if b["correct"] - a["correct"] >= MORE_CORRECT or (a["correct"] == b["correct"] and _cheaper(b, a)):
        return "worse"
    return "none"


def setups_on(rows, cells_, tasks):
    """setups() of the rows of `cells_` on `tasks` only."""
    return setups([row for row in rows if row["cell"] in cells_ and row["task"] in tasks])


def comparisons(rows):
    """[(a, b, why)] of the setups the plan compares: question 1's three whole setups (W:alone, W:help and the
    Orchestrator at agy's default pair, the O cell of cells.DEFAULT_PAIR) and, for question 2, every two P setups, and
    every two O setups, that differ in the Neon effort only or the Hydrogen effort only."""
    default_o = "O:" + "+".join(m.removeprefix("gemini-4-") for m in cells.DEFAULT_PAIR)
    pairs = [("W:alone", "W:help", "question 1"), ("W:alone", default_o, "question 1"),
             ("W:help", default_o, "question 1")]
    efforts = [(n, h) for n in cells.NEON for h in cells.HYDROGEN]       # lower efforts first, so a is the lower one
    for arm in ("P", "O"):
        for i, (n1, h1) in enumerate(efforts):
            for n2, h2 in efforts[i + 1:]:
                if (n1 == n2) != (h1 == h2):
                    pairs.append((f"{arm}:{n1}+{h1}", f"{arm}:{n2}+{h2}", "Neon effort" if h1 == h2 else "Hydrogen effort"))
    present = {row["cell"] for row in rows}
    return [p for p in pairs if p[0] in present and p[1] in present]


def verdicts(rows):
    """One dict per comparisons() pair: {"a", "b", "why", "tasks" (graded tasks both have), "verdict" ("better": a
    is better than b; "worse"; "none"), "correct_a", "correct_b"}. Only the tasks where both cells have a graded row
    count; a pair with no such task has verdict "none"."""
    out = []
    for a, b, why in comparisons(rows):
        graded = {c: {row["task"] for row in rows if row["cell"] == c and row["correct"] is not None} for c in (a, b)}
        common = graded[a] & graded[b]
        sa, sb = (setups_on(rows, {c}, common).get(c) for c in (a, b))
        call = verdict(sa, sb) if common and sa and sb else "none"
        out.append({"a": a, "b": b, "why": why, "tasks": len(common), "verdict": call,
                    "correct_a": sa["correct"] if sa else None, "correct_b": sb["correct"] if sb else None})
    return out


def cmd_report(ctx, args):
    """`report [--json]`: the rows per task and cell, the pooled arms, the verdict of every comparison of the plan
    (verdicts()) and, for --json, {"rows", "arms", "setups", "verdicts", "invalid"} on stdout (invalid: run ids with
    invalid lines and their counts). Returns 0."""
    runs = ev.read_jsonl(ctx.root / "results" / RUNS_FILE)
    scores = ev.read_jsonl(ctx.root / "results" / SCORES_FILE)
    rows = report_rows(runs, scores)
    arms = pooled(rows)
    calls = verdicts(rows)
    if args.json:
        print(json.dumps({"rows": rows, "arms": arms, "setups": setups(rows), "verdicts": calls,
                          "invalid": invalid_lines(runs)}, sort_keys=True))
        return 0
    print(f"agy_s report: {len(rows)} units in {len(arms)} arms")
    for row in rows:
        print(f"{row['task']} {row['cell']} ({row['arm']}): correct={row['correct']} escaped={row['escaped']} "
              f"fit={row['fit']} formal={row['formal']} coverage={row['coverage']} "
              f"setup_w1={row['setup_w1']} setup_w2={row['setup_w2']} minutes={row['minutes']}")
    for arm, a in arms.items():
        print(f"arm {arm}: {a['correct']} of {a['graded']} graded correct, units {a['units']}, "
              f"setup_w1 {a['w1']}, setup_w2 {a['w2']}, invalid lines {a['invalid_lines']}")
    print("verdicts (a against b, on the tasks both have graded):")
    for v in calls:
        print(f"  {v['a']} vs {v['b']} ({v['why']}): {v['verdict']} on {v['tasks']} tasks "
              f"(correct {v['correct_a']} against {v['correct_b']})")
    return 0
