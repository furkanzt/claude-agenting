#!/usr/bin/env python3
"""recheck  --  the runner of the balanced re-check (rule set: evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md).

Today's `balanced` cell of each row is re-run beside Opus Low and Opus Medium, in the same round, so stored runs are
never compared with new ones. This tool drives evalkit's own plan, run and judge for the rows the pre-registration
names (PLAN below), and nothing else: a bare `plan` never lists a cell the pre-registration does not name.

    python3 evals/probes/recheck.py plan    [--rows R,..] [--phase screening|confirmation] [--repeats N] [--json]
    python3 evals/probes/recheck.py run     [--rows R,..] [--phase ...] [--repeats N] --max-usd N [--jobs N] [--dry-run]
    python3 evals/probes/recheck.py judge   [--rows R,..] --max-usd N [--jobs N]
    python3 evals/probes/recheck.py status  [--rows R,..] [--json]
    python3 evals/probes/recheck.py analyze [--rows R,..] [--json]       # the rule and the drift report, no model call

THE ROUND. Every run id of evalkit starts from `harness_version`; this tool sets it to ROUND ("recheck-2026-12-16") in
its own in-memory copy of harness.json (the file is never edited). So no stored run is ever reused, and the runs go to
the same results/runs.jsonl and results/scores.jsonl as every other run: each line carries harness_version, so the
rounds stay apart, and evalkit's own plan, report and decide (version 1) do not see them.

WHICH RUNS. Phase `screening` (the default) plans the row's baseline and its candidates on the screening tasks
(repeats_default, 3). Phase `confirmation` plans only the candidate the rule currently picks and only when the
screening runs show it meets rule 2 (README rule 5: confirmation money is spent only on such a candidate); it
needs a finished screening round, so it plans nothing before that. Rows with no tasks yet (`review`, until its
tasks are built) plan nothing and say so.

THE SPEND LEDGER (`ledger()`), read from the files, never from memory. The round's spend over all instruments is the sum of
  * runs.jsonl lines with harness_version == ROUND: cost_usd (a line whose cost is unknown is charged the per-run cap,
    harness runner.max_budget_usd_per_run, as evalkit's Budget does);
  * scores.jsonl lines of those runs: details.judge_cost_usd (a line with judge_cost_unknown is charged the cap on top);
  * results/recheck-ledger.jsonl: one line per `judge` invocation for the money evalkit spent on judge calls that left
    a pass missing (a format fault writes no score line, so its cost is in no other file);
  * results/code-runs.jsonl (probes/code_bench.py run with `--round recheck-2026-12-16`): kind "model" lines whose
    "round_tag" (code_bench.ROUND_KEY) is ROUND, cost_usd, unknown = cap;
  * private/ux/rounds/recheck-2026-12-16/attempts.jsonl (probes/ux_blind.py run with `--round recheck-2026-12-16`): every
    line, cost_usd, unknown = cap.
Both benches write the round name (the key code_bench.ROUND_KEY, "round_tag", on every code bench line, a folder of its own for ux_blind), so their
spend is exactly the round's; run them with the round name of ROUND or the ledger does not see them (status prints a
warning for a code bench model line written after ROUND_STARTED under another name or none). Paths: --code-results and --ux-attempts override the defaults.

THE STOP LINE. `run` and `judge` refuse to start (exit 2, nothing spent) when spent + bound > STOP_LINE ($243.50: the
$250 cap less the $6 single-run budget and $0.50 margin). The bound is a pessimistic estimate of the planned work from
stored mean costs: per planned run the stored mean cost of the (task, cell); else the dearest stored mean of any cell of
the same row on that task; else the cell's mean over all stored tasks; else the per-run cap; plus the judge passes the
new runs will need (stored mean judge cost per pass); all times BOUND_MARGIN. Both commands also take --max-usd
(required), which stops launching runs once this invocation has spent that much, as in evalkit.

Exit codes: 0 done; 2 an error or a refusal; 3 a run ended on an API error and the command stopped; 130 interrupted.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import evalkit as ev  # noqa: E402
import code_bench as cb  # noqa: E402

ROUND = "recheck-2026-12-16"
ROUND_STARTED = "2026-12-16T12:58:00Z"          # the pre-registration, 15:58 +03 (only used to spot strays, see ledger)
CAP_USD = 250.0
STOP_LINE = 243.50
BOUND_MARGIN = 1.25
LEDGER_NAME = "recheck-ledger.jsonl"
ROUND_MODELS = "-5-5@"

# row -> (today's `balanced` baseline, candidates), in the pre-registered order of work (cheap rows first).
PLAN = {
    "cleanup": ("sonnet-5-5@low", ("opus-5-5@low", "opus-5-5@medium")),
    "classify": ("sonnet-5-5@medium", ("opus-5-5@low", "opus-5-5@medium")),
    "adversarial-verify": ("sonnet-5-5@high", ("opus-5-5@low", "opus-5-5@medium")),
    "review": ("sonnet-5-5@high", ("opus-5-5@low", "opus-5-5@medium")),
    "design-decision": ("sonnet-5-5@xhigh", ("opus-5-5@low", "opus-5-5@medium")),
    "synthesize": ("opus-5-5@xhigh", ("opus-5-5@low", "opus-5-5@medium")),
}


# -- context and plan --------------------------------------------------------

def make_ctx(root=None):
    """evalkit's context with harness_version replaced by ROUND (in memory only)."""
    ctx = ev.Ctx(root)
    ctx.harness = {**ctx.harness, "harness_version": ROUND}
    return ctx


def row_cells(row_id):
    base, cands = PLAN[row_id]
    return [base, *cands]


def selected_rows(ctx, wanted):
    """The PLAN rows to work on, in PLAN order; every one must exist in rows.json with the pre-registered
    cells in its grid, and with the pre-registered baseline, one of its candidates (the round moved the row) or a cell of
    a newer model (a later round did)."""
    wanted = ev.parse_csv(wanted)
    ev.check_known("row", wanted, PLAN)
    known = {r["id"]: r for r in ctx.rows}
    out = []
    for rid in PLAN:
        if wanted and rid not in wanted:
            continue
        row = known.get(rid)
        if row is None:
            raise ev.EvalError(f"row {rid} is in the pre-registration but not in rows.json")
        if row["baseline"] not in row_cells(rid) and ROUND_MODELS in row["baseline"]:
            raise ev.EvalError(f"row {rid}: rows.json baseline {row['baseline']} differs from the "
                               f"pre-registered {PLAN[rid][0]} and is none of its candidates")
        grid = {g["cell"] for g in row["grid"]}
        missing = [c for c in row_cells(rid) if c not in grid]
        if missing:
            raise ev.EvalError(f"row {rid}: cells {', '.join(missing)} are not in its rows.json grid")
        out.append(rid)
    return out


# The owner's exceptions to rule 2 (the prereg's deviation of 2026-12-17): the cell takes the row once it passes every
# confirmation run, whatever it costs against the baseline and also when the fresh baseline failed its row.
OWNER_EXCEPTIONS = {"design-decision": "opus-5-5@medium", "review": "opus-5-5@medium"}


def ev_args(row_id, cells, phase="screening", repeats=None, **extra):
    """An evalkit argument namespace scoped to one row and an explicit cell list."""
    base = dict(rows=row_id, cells=",".join(cells), tasks=None, phase=phase, repeats=repeats, json=False,
                jobs=None, max_usd=None, dry_run=False, judge_cell=None)
    base.update(extra)
    return argparse.Namespace(**base)


def planned_cells(ctx, row_id, phase):
    """The cells to plan for a row in a phase: all of them (screening), or the one candidate the rule
    picks, once its screening runs allow it (confirmation)."""
    if phase == "screening":
        return row_cells(row_id)
    import recheck_analysis as ra
    target = ra.confirmation_target(ctx, row_id)
    return [target] if target else []


def row_plan(ctx, tasks, row_id, phase, repeats):
    """{"row", "items", "exhausted", "note"} for one row."""
    row = ctx.row(row_id)
    if phase == "confirmation" and row["tier"] != "silent_damage":
        return {"row": row_id, "items": [], "exhausted": 0, "note": "a noticed row needs no confirmation runs"}
    if not ev.row_tasks(tasks, row_id, (phase,)):
        return {"row": row_id, "items": [], "exhausted": 0,
                "note": f"no {phase} tasks yet" + (" (build and register them first)" if phase == "screening" else "")}
    cells = planned_cells(ctx, row_id, phase)
    if not cells:
        return {"row": row_id, "items": [], "exhausted": 0,
                "note": "no candidate meets rule 2 on the screening runs yet (or the screening runs are incomplete)"}
    items, exhausted = ev.make_plan(ctx, tasks, ev_args(row["id"], cells, phase, repeats))
    return {"row": row_id, "items": items, "exhausted": exhausted, "note": None}


# -- costs, bound, ledger ----------------------------------------------------

def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def per_run_cap(ctx):
    return float(ctx.harness["runner"]["max_budget_usd_per_run"])


def stored_costs(ctx):
    """({(task, cell): mean}, {cell: mean}) over every stored valid run line with a known cost."""
    by_tc, by_cell = {}, {}
    for r in ev.read_jsonl(ctx.runs_path):
        cost = _num(r.get("cost_usd"))
        if r.get("valid") and cost is not None:
            by_tc.setdefault((r.get("task_id"), r.get("cell_id")), []).append(cost)
            by_cell.setdefault(r.get("cell_id"), []).append(cost)
    return ({k: ev.mean(v) for k, v in by_tc.items()}, {k: ev.mean(v) for k, v in by_cell.items()})


def estimate_run(ctx, history, row_id, task_id, cell_id):
    """(usd, known): see the module docstring for the order of fallbacks."""
    by_tc, by_cell = history
    if (task_id, cell_id) in by_tc:
        return by_tc[(task_id, cell_id)], True
    sibling = [by_tc[(task_id, c)] for c in row_cells(row_id) if (task_id, c) in by_tc]
    if sibling:
        return max(sibling), True
    if cell_id in by_cell:
        return by_cell[cell_id], True
    return per_run_cap(ctx), False


def judge_pass_costs(ctx):
    """({task_id: mean judge cost per pass}, overall mean or None) over the stored judge score lines."""
    task_of = {r["run_id"]: r.get("task_id") for r in ev.read_jsonl(ctx.runs_path) if r.get("run_id")}
    by_task, everything = {}, []
    for s in ev.read_jsonl(ctx.scores_path):
        cost = _num((s.get("details") or {}).get("judge_cost_usd"))
        if cost is None:
            continue
        everything.append(cost)
        by_task.setdefault(task_of.get(s.get("run_id")), []).append(cost)
    return {k: ev.mean(v) for k, v in by_task.items() if k}, ev.mean(everything)


def judge_estimate(ctx, jc, task_id):
    by_task, overall = jc
    if task_id in by_task:
        return by_task[task_id]
    return overall if overall is not None else per_run_cap(ctx)


def bound_of(ctx, tasks, plans):
    """{"runs": usd, "judge": usd, "total": usd, "unknown": n} for planned items (both times BOUND_MARGIN)."""
    history, jc = stored_costs(ctx), judge_pass_costs(ctx)
    reps = ctx.harness["judge"]["repeats"]
    runs = judge = 0.0
    unknown = 0
    per_row = {}
    for plan in plans:
        r_usd = j_usd = 0.0
        for item in plan["items"]:
            usd, known = estimate_run(ctx, history, item["row"], item["task"], item["cell"])
            unknown += 0 if known else 1
            r_usd += usd
            if tasks[item["task"]]["grading_type"] == "judge":
                j_usd += reps * judge_estimate(ctx, jc, item["task"])
        per_row[plan["row"]] = (r_usd * BOUND_MARGIN, j_usd * BOUND_MARGIN)
        runs += r_usd * BOUND_MARGIN
        judge += j_usd * BOUND_MARGIN
    return {"runs": runs, "judge": judge, "total": runs + judge, "unknown": unknown, "per_row": per_row}


def ledger_path(ctx):
    return ctx.root / "results" / LEDGER_NAME


def ledger(ctx, code_results=None, ux_attempts=None):
    """The round's spend, see the module docstring. A dict with one number per source and the total."""
    cap = per_run_cap(ctx)
    runs = [r for r in ev.read_jsonl(ctx.runs_path) if r.get("harness_version") == ROUND]
    ids = {r.get("run_id") for r in runs}
    runs_usd = unknown = 0.0
    for r in runs:
        cost = _num(r.get("cost_usd"))
        if cost is None or r.get("cost_unknown"):
            runs_usd += cap
            unknown += 1
        else:
            runs_usd += cost
    judge_usd = 0.0
    for s in ev.read_jsonl(ctx.scores_path):
        details = s.get("details") or {}
        if s.get("run_id") in ids and _num(details.get("judge_cost_usd")) is not None:
            judge_usd += _num(details["judge_cost_usd"]) + (cap if details.get("judge_cost_unknown") else 0.0)
    unrecorded = sum(_num(x.get("usd")) or 0.0 for x in ev.read_jsonl(ledger_path(ctx)) if x.get("round") == ROUND)
    code_lines = ev.read_jsonl(code_results or ctx.root / "results" / "code-runs.jsonl")
    model_lines = [x for x in code_lines if x.get("kind") == "model"]
    code = _spend(model_lines, cap, lambda line: line.get(cb.ROUND_KEY) == ROUND)
    stray = sum(1 for x in model_lines if x.get(cb.ROUND_KEY) != ROUND and str(x.get("ts") or "") >= ROUND_STARTED)
    ux = _spend(ev.read_jsonl(ux_attempts or ctx.private / "ux" / "rounds" / ROUND / "attempts.jsonl"), cap,
                lambda line: True)
    out = {"runs": runs_usd, "judge": judge_usd, "judge_unrecorded": unrecorded, "code_bench": code, "ux_blind": ux,
           "unknown_runs": int(unknown), "stray_code_lines": stray}
    out["total"] = runs_usd + judge_usd + unrecorded + code + ux
    return out


def _spend(lines, cap, wanted):
    total = 0.0
    for line in lines:
        if not wanted(line):
            continue
        cost = _num(line.get("cost_usd"))
        total += cap if (cost is None or line.get("cost_unknown")) else cost
    return total


def money(x):
    return f"${x:,.2f}"


def check_cap(ctx, led, bound, what):
    """Raise EvalError (exit 2, nothing started) when spent + bound passes the stop line."""
    if led["total"] + bound["total"] > STOP_LINE + 1e-9:
        rows = ", ".join(f"{r} {money(sum(v))}" for r, v in bound["per_row"].items())
        raise ev.EvalError(
            f"{what} refused: spent {money(led['total'])} + bound {money(bound['total'])} > stop line "
            f"{money(STOP_LINE)} (cap {money(CAP_USD)}). Nothing was started. Bound by row: {rows or 'none'}. "
            "Pick fewer rows or tell the owner; the report names what was not run.")


# -- commands ----------------------------------------------------------------

def common_setup(args):
    ctx = make_ctx(args.evals_dir)
    return ctx, ev.load_tasks(ctx), selected_rows(ctx, args.rows)


def build_plans(ctx, tasks, rows, phase, repeats):
    return [row_plan(ctx, tasks, rid, phase, repeats) for rid in rows]


def cmd_plan(args):
    ctx, tasks, rows = common_setup(args)
    plans = build_plans(ctx, tasks, rows, args.phase, args.repeats)
    bound = bound_of(ctx, tasks, plans)
    led = ledger(ctx, args.code_results, args.ux_attempts)
    verdict = "would run" if led["total"] + bound["total"] <= STOP_LINE + 1e-9 else "would be REFUSED"
    if args.json:
        print(json.dumps({"round": ROUND, "phase": args.phase, "rows": [
            {"row": p["row"], "runs": len(p["items"]), "exhausted": p["exhausted"], "note": p["note"],
             "cells": _counts(p["items"]), "bound_usd": sum(bound["per_row"].get(p["row"], (0, 0)))}
            for p in plans], "bound_usd": bound["total"], "unknown_estimates": bound["unknown"],
            "spent_usd": led["total"], "stop_line_usd": STOP_LINE, "verdict": verdict}, indent=2))
        return 0
    print(f"round {ROUND}, phase {args.phase}: spent {money(led['total'])}, stop line {money(STOP_LINE)} "
          f"(cap {money(CAP_USD)})")
    for p in plans:
        b = bound["per_row"].get(p["row"], (0.0, 0.0))
        line = f"{p['row']:<20} {len(p['items']):>3} run(s)  bound {money(sum(b))}"
        if p["note"]:
            line += f"  [{p['note']}]"
        if p["exhausted"]:
            line += f"  [{p['exhausted']} slot(s) exhausted their retries]"
        print(line)
        for cell, n in _counts(p["items"]).items():
            print(f"    {cell:<20} {n}")
    print(f"total {sum(len(p['items']) for p in plans)} run(s), bound {money(bound['total'])} "
          f"(runs {money(bound['runs'])}, judge {money(bound['judge'])}"
          + (f"; {bound['unknown']} run(s) with no stored cost are charged the per-run cap" if bound["unknown"] else "")
          + f"); {verdict}")
    return 0


def _counts(items):
    out = {}
    for i in items:
        out[i["cell"]] = out.get(i["cell"], 0) + 1
    return dict(sorted(out.items()))


def need_max_usd(args):
    if args.max_usd is None or args.max_usd <= 0:
        raise ev.EvalError("--max-usd is required (a positive number): this command spends money")


def cmd_run(args):
    if args.dry_run:
        return cmd_plan(args)
    need_max_usd(args)
    ctx, tasks, rows = common_setup(args)
    plans = build_plans(ctx, tasks, rows, args.phase, args.repeats)
    bound = bound_of(ctx, tasks, plans)
    start = ledger(ctx, args.code_results, args.ux_attempts)
    check_cap(ctx, start, bound, "run")
    if bound["total"] > args.max_usd:
        print(f"recheck: note: the bound {money(bound['total'])} is above --max-usd {money(args.max_usd)}; "
              "the run may stop early")
    code = 0
    with ev.exclusive_lock(ctx.lock_path):
        for plan in plans:
            now = ledger(ctx, args.code_results, args.ux_attempts)
            remaining = min(args.max_usd - (now["total"] - start["total"]), STOP_LINE - now["total"])
            if not plan["items"]:
                print(f"{plan['row']}: nothing to run" + (f" ({plan['note']})" if plan["note"] else ""))
                continue
            if remaining <= 0:
                print(f"{plan['row']}: not started (the spend stop was reached); {len(plan['items'])} run(s) left")
                continue
            print(f"== {plan['row']} ({args.phase}): {len(plan['items'])} run(s), up to {money(remaining)}")
            cells = sorted({i["cell"] for i in plan["items"]})
            code = ev.cmd_run(ctx, ev_args(plan["row"], cells, args.phase, args.repeats,
                                           jobs=args.jobs, max_usd=remaining))
            if code:
                print(f"recheck: stopped after {plan['row']} (exit {code})")
                break
    end = ledger(ctx, args.code_results, args.ux_attempts)
    print(f"round spend {money(end['total'])} of stop line {money(STOP_LINE)} "
          f"(this invocation {money(end['total'] - start['total'])})")
    return code


def judge_units_for(ctx, tasks, rid):
    return ev.judge_units(ctx, tasks, ev_args(rid, row_cells(rid)), None)


def cmd_judge(args):
    need_max_usd(args)
    ctx, tasks, rows = common_setup(args)
    history = judge_pass_costs(ctx)
    todo = {rid: judge_units_for(ctx, tasks, rid) for rid in rows}
    per_row = {rid: sum(judge_estimate(ctx, history, t["id"]) for t, _, _ in units) * BOUND_MARGIN
               for rid, units in todo.items()}
    bound = {"total": sum(per_row.values()), "per_row": {r: (0.0, v) for r, v in per_row.items()}}
    start = ledger(ctx, args.code_results, args.ux_attempts)
    check_cap(ctx, start, bound, "judge")
    code = 0
    with ev.exclusive_lock(ctx.lock_path):
        for rid in rows:
            now = ledger(ctx, args.code_results, args.ux_attempts)
            remaining = min(args.max_usd - (now["total"] - start["total"]), STOP_LINE - now["total"])
            if not todo[rid]:
                continue
            if remaining <= 0:
                print(f"{rid}: not started (the spend stop was reached); {len(todo[rid])} pass(es) left")
                continue
            print(f"== {rid}: {len(todo[rid])} judge pass(es), up to {money(remaining)}")
            code = _judge_row(ctx, rid, args, remaining)
            if code:
                break
    end = ledger(ctx, args.code_results, args.ux_attempts)
    print(f"round spend {money(end['total'])} of stop line {money(STOP_LINE)} "
          f"(this invocation {money(end['total'] - start['total'])})")
    return code


def _judge_row(ctx, rid, args, remaining):
    """evalkit's judge for one row, plus a ledger line for money its Budget spent that no score line records
    (the calls of a judge pass left missing by a format fault)."""
    made, original = [], ev.Budget

    class Tap(original):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            made.append(self)
    before = ledger(ctx, args.code_results, args.ux_attempts)["judge"]
    ev.Budget = Tap
    try:
        code = ev.cmd_judge(ctx, ev_args(rid, row_cells(rid), jobs=args.jobs, max_usd=remaining))
    finally:
        ev.Budget = original
    spent = sum(b.spent for b in made)
    recorded = ledger(ctx, args.code_results, args.ux_attempts)["judge"] - before
    lost = round(spent - recorded, 6)
    if lost > 1e-6:
        ev.append_jsonl(ledger_path(ctx), {"round": ROUND, "ts": ev.now(), "kind": "judge_unrecorded",
                                           "row": rid, "usd": lost})
    return code


def cmd_status(args):
    import recheck_analysis as ra
    ctx, tasks, rows = common_setup(args)
    led = ledger(ctx, args.code_results, args.ux_attempts)
    data = [ra.row_counts(ctx, tasks, rid) for rid in rows]
    if args.json:
        print(json.dumps({"round": ROUND, "ledger": led, "stop_line_usd": STOP_LINE, "rows": data}, indent=2))
        return 0
    print(f"round {ROUND}: spent {money(led['total'])} of stop line {money(STOP_LINE)}; "
          f"remaining {money(max(0.0, STOP_LINE - led['total']))}")
    print(f"  evalkit runs {money(led['runs'])}, judge {money(led['judge'])} (+ unrecorded {money(led['judge_unrecorded'])}), "
          f"code bench {money(led['code_bench'])}, ux blind {money(led['ux_blind'])}")
    if led["stray_code_lines"]:
        print(f"  WARNING: {led['stray_code_lines']} code bench model line(s) written after the round started carry "
              f"another round name or none ({ROUND} is the one counted); their spend is NOT in the total")
    for d in data:
        print(f"{d['row']:<20} {d['tasks_screening']} screening / {d['tasks_confirmation']} confirmation task(s)")
        for c in d["cells"]:
            print(f"    {c['cell']:<20} valid {c['valid']:<3} invalid {c['invalid']:<3} scored {c['scored']:<3} "
                  f"mean cost {_fmt_usd(c['mean_cost'])}  mean time {_fmt_s(c['mean_ms'])}")
    return 0


def _fmt_usd(x):
    return "n/a" if x is None else f"${x:.4f}"


def _fmt_s(ms):
    return "n/a" if ms is None else f"{ms / 1000:.1f} s"


def cmd_analyze(args):
    import recheck_analysis as ra
    return ra.run(args)


def build_parser():
    p = argparse.ArgumentParser(prog="recheck", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, phase=False, money_=False):
        sp = sub.add_parser(name, help=help_, description=help_)
        sp.set_defaults(fn=fn)
        sp.add_argument("--rows", help="comma-separated row ids (default: every row of the pre-registration)")
        sp.add_argument("--evals-dir", help="the evals folder (default $AGENTING_EVALS_DIR or this repository's)")
        sp.add_argument("--code-results", help="code bench public record (default <evals>/results/code-runs.jsonl)")
        sp.add_argument("--ux-attempts", help="ux blind attempts of the round "
                        "(default <evals>/private/ux/rounds/recheck-2026-12-16/attempts.jsonl)")
        if phase:
            sp.add_argument("--phase", choices=("screening", "confirmation"), default="screening")
            sp.add_argument("--repeats", type=int, help="repeats per (task, cell); default from harness.json")
        if money_:
            sp.add_argument("--max-usd", type=float, help="stop launching once this invocation has spent this much "
                            "(required)")
            sp.add_argument("--jobs", type=int)
        sp.add_argument("--json", action="store_true")
        return sp

    add("plan", cmd_plan, "the missing runs of the pre-registered cells and a cost bound; no model call", phase=True)
    sp = add("run", cmd_run, "run the planned runs under the round's harness version", phase=True, money_=True)
    sp.add_argument("--dry-run", action="store_true", help="same as `plan`")
    add("judge", cmd_judge, "judge-grade the round's valid runs", money_=True)
    add("status", cmd_status, "round counts per row and cell, and the spend ledger")
    add("analyze", cmd_analyze, "apply the rule and print the drift report; no model call")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.dry_run = getattr(args, "dry_run", False)
    args.phase = getattr(args, "phase", "screening")
    args.repeats = getattr(args, "repeats", None)
    try:
        return args.fn(args)
    except ev.EvalError as e:
        print(f"recheck: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nrecheck: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
