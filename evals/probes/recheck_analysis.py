#!/usr/bin/env python3
"""recheck_analysis  --  apply the `balanced` rule of evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md
(section "The rule (balanced)", points 1 to 5) to the runs of the round, and report the drift. No model call, no
private material: the output holds cell ids, counts, means, percentages and status words.

    python3 evals/probes/recheck_analysis.py [--rows R,..] [--json] [--evals-dir DIR]
    python3 evals/probes/recheck.py analyze  [--rows R,..] [--json]        # the same

It reads only the lines of results/runs.jsonl and results/scores.jsonl that belong to the round (harness_version
recheck-2026-12-16); the stored lines of earlier rounds are read only by the drift report.

Per row it prints one of
  MOVE_TO <cell>        a candidate met 1 and 2 (and, on a silent-damage row, every confirmation run)
  KEEP                  nobody qualifies: the row keeps its cell
  NEEDS_CONFIRMATION    the picked candidate met 1 and 2 on screening; its confirmation runs are missing
  BASELINE_FAILS        the fresh baseline fails its row: the row keeps its cell, the cheapest passing cell is named
  INSUFFICIENT_DATA     no screening tasks, or the baseline or every candidate lacks runs, a grade, a cost or a time

Readings fixed here, where the pre-registration leaves room (each is stated again beside the code):
  * Cost and time are means per run over every screening run of a cell (3 repeats of each screening task); a run
    without a known cost or a known duration makes that cell INCOMPLETE for the comparison, never a zero.
  * Rule 2 (a): cost <= 90% of the baseline's and time < 125% of it. Rule 2 (b): cost <= 110%, time <= 75%, and for
    every screening task the median time of the candidate is strictly below the baseline's. Where both hold, (a) is named.
  * Rule 3: the lowest mean time wins; every candidate within 5% of that time competes on cost; the cheapest wins.
  * Rule 4, literally: a failing fresh baseline ends the row as BASELINE_FAILS whatever the candidates did; the report
    names the cheapest candidate that passes quality 1 on the screening runs (not confirmed) and says whether it
    would have met rule 2.
  * Rule 1: silent damage = no failed screening run, then no failed run of at least decision.confirmation_tasks_min
    (2) confirmation tasks. Noticed (cleanup) = at most decision.noticed_extra_misses (1) more failed runs than the
    baseline and a pass rate of at least a half; it needs no confirmation.
  * Rule 5 and the order of confirmation: only the candidate picked by rule 3 is confirmed; if it fails a
    confirmation run it is dropped and rule 3 picks again among the rest.
  * Owner exceptions (rc.OWNER_EXCEPTIONS): printed as "owner exception", never as rule 2; see owner_exception.
  * The code bench (step T) and UI/UX rows have their own instruments and are not read here.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import evalkit as ev  # noqa: E402
import recheck as rc  # noqa: E402

EPS = 1e-9
SAVING = 0.10          # rule 2 (a): at least this much cheaper
PREMIUM = 0.10         # rule 2 (b): at most this much dearer
SLOWER_LIMIT = 0.25    # rule 2 (a): not this much slower or more
FASTER = 0.25          # rule 2 (b): at least this much faster
TIE = 0.05             # rule 3: within this much of the fastest time


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


# -- the runs of one cell ----------------------------------------------------

def cell_stats(ctx, idx, scores, tasks_subset, cell_id):
    """Everything the rule needs about one cell over a set of tasks (repeats_default runs of each)."""
    model, reps = ctx.model_id(cell_id), ctx.harness["repeats_default"]
    runs, missing = [], []
    for t in tasks_subset:
        for rep in range(1, reps + 1):
            rid = ev.run_id_for(ctx, t, cell_id, rep)
            line = idx.valid.get(rid)
            slot = {"task": t["id"], "cell": cell_id, "repeat": rep}
            if line is None or line.get("model_id_expected") != model:
                missing.append(slot)
                continue
            eff = ev.effective(ctx, t, rid, scores)
            if eff is None:
                missing.append({**slot, "ungraded": True})
                continue
            cost = None if line.get("cost_unknown") else _num(line.get("cost_usd"))
            runs.append({"task": t["id"], "repeat": rep, "cost": cost, "ms": _num(line.get("duration_ms")),
                         "score": eff[0], "passed": bool(eff[1])})
    costs = [r["cost"] for r in runs if r["cost"] is not None]
    times = [r["ms"] for r in runs if r["ms"] is not None]
    medians = {}
    for t in tasks_subset:
        ms = [r["ms"] for r in runs if r["task"] == t["id"]]
        medians[t["id"]] = statistics.median(ms) if ms and all(m is not None for m in ms) else None
    fails = sum(1 for r in runs if not r["passed"])
    return {"cell": cell_id, "expected": len(tasks_subset) * reps, "runs": len(runs), "missing": missing,
            "fails": fails, "rate": (len(runs) - fails) / len(runs) if runs else None,
            "cost": ev.mean(costs), "cost_unknown": len(runs) - len(costs),
            "time": ev.mean(times), "time_unknown": len(runs) - len(times), "medians": medians}


def complete(cs):
    return not cs["missing"] and cs["runs"] > 0


def comparable(cs):
    return cs["cost"] is not None and cs["time"] is not None and not cs["cost_unknown"] and not cs["time_unknown"]


# -- the rule ----------------------------------------------------------------

def quality_ok(ctx, tier, base, cs):
    """Rule 1 on the screening runs."""
    if tier == "silent_damage":
        return cs["fails"] == 0
    extra = ctx.harness["decision"]["noticed_extra_misses"]
    return cs["fails"] <= base["fails"] + extra and cs["rate"] >= ev.NOTICED_FAIL_BELOW


def rule_two(base, cs):
    """Rule 2. Returns {"rule": "a"|"b"|None, "cost_ratio", "time_ratio", "a", "b", "every_task_faster"}."""
    cost_ratio, time_ratio = cs["cost"] / base["cost"], cs["time"] / base["time"]
    faster_each = []
    for task, bm in base["medians"].items():
        cm = cs["medians"].get(task)
        faster_each.append(bm is not None and cm is not None and cm < bm - EPS)
    every = bool(faster_each) and all(faster_each)
    a = cost_ratio <= 1 - SAVING + EPS and time_ratio < 1 + SLOWER_LIMIT - EPS
    b = cost_ratio <= 1 + PREMIUM + EPS and time_ratio <= 1 - FASTER + EPS and every
    return {"rule": "a" if a else ("b" if b else None), "a": a, "b": b, "every_task_faster": every,
            "cost_ratio": cost_ratio, "time_ratio": time_ratio}


def pick(qualified):
    """Rule 3: the fastest; every candidate within 5% of its time competes on cost, the cheapest wins."""
    fastest = min(c["time_ms"] for c in qualified)
    near = [c for c in qualified if c["time_ms"] <= fastest * (1 + TIE) + EPS]
    return min(near, key=lambda c: (c["cost"], c["time_ms"], c["cell"]))


def confirmation_status(ctx, idx, scores, conf, cell):
    """Rule 1 on a silent-damage candidate's confirmation runs: passed, failed, pending or needs_tasks."""
    need = ctx.harness["decision"]["confirmation_tasks_min"]
    cs = cell_stats(ctx, idx, scores, conf, cell)
    if cs["fails"]:
        status = "failed"
    elif len(conf) < need:
        status = "needs_tasks"
    elif cs["missing"]:
        status = "pending"
    else:
        status = "passed"
    return {"status": status, "tasks": len(conf), "runs": cs["runs"], "expected": cs["expected"], "fails": cs["fails"],
            "missing": cs["missing"], "tasks_needed": max(0, need - len(conf))}


def candidate_line(ctx, base, cs, row_tier):
    """The report line of one candidate before confirmation."""
    line = {"cell": cs["cell"], "runs": cs["runs"], "expected": cs["expected"], "fails": cs["fails"],
            "cost": cs["cost"], "time_ms": cs["time"], "meets_1": None, "rule": None, "qualifies": False,
            "cost_ratio": None, "time_ratio": None, "every_task_faster": None, "reason": ""}
    if not complete(cs):
        line["reason"] = f"incomplete: {len(cs['missing'])} of {cs['expected']} runs missing"
        return line
    if not comparable(cs):
        line["reason"] = (f"cost unknown for {cs['cost_unknown']} run(s) and time unknown for {cs['time_unknown']}: "
                          "cannot compare")
        return line
    line["meets_1"] = quality_ok(ctx, row_tier, base, cs)
    two = rule_two(base, cs)
    line.update(rule=two["rule"], cost_ratio=two["cost_ratio"], time_ratio=two["time_ratio"],
                every_task_faster=two["every_task_faster"])
    if not line["meets_1"]:
        line["reason"] = (f"failed {cs['fails']} screening run(s): silent damage needs every run" if row_tier == "silent_damage"
                          else f"{cs['fails']} failed run(s) against the baseline's {base['fails']}, or a pass rate under a half")
    elif two["rule"] is None:
        line["reason"] = ("neither (a) nor (b): " + _why_not(two))
    else:
        line["qualifies"] = True
        line["reason"] = f"meets 1 and rule 2 ({two['rule']})" + (" (b also holds)" if two["a"] and two["b"] else "")
    return line


def _why_not(two):
    cr, tr = two["cost_ratio"] - 1, two["time_ratio"] - 1
    cost = f"cost {cr:+.0%}"
    time = f"time {tr:+.0%}"
    if cr > PREMIUM + EPS:
        return f"{cost} is dearer than 10% more"
    if cr > -SAVING + EPS and tr > -FASTER + EPS:
        return f"{cost} saves under 10% and {time} is not 25% faster"
    if tr >= SLOWER_LIMIT - EPS:
        return f"{time} is 25% slower or more"
    if not two["every_task_faster"]:
        return f"{cost}, {time}: faster on average but not on every screening task"
    return f"{cost}, {time}"


def analyze_row(ctx, tasks, row_id, idx=None, scores=None):
    """The result dict of one row (see the module docstring for the words)."""
    idx = idx or ev.RunIndex(ctx)
    scores = scores if scores is not None else ev.scores_by_run(ctx)
    row = ctx.row(row_id)
    tier, base_id = row["tier"], rc.PLAN[row_id][0]
    scr = ev.row_tasks(tasks, row_id, ("screening",))
    conf = ev.row_tasks(tasks, row_id, ("confirmation",))
    res = {"row": row_id, "tier": tier, "baseline": base_id, "recommendation": "INSUFFICIENT_DATA", "cell": None,
           "provisional": False, "rule": None, "baseline_stats": None, "candidates": [], "missing_runs": [],
           "notes": [], "observed_models": observed_models(ctx, row_id)}
    if not scr:
        res["notes"].append("no screening tasks")
        return res
    base = cell_stats(ctx, idx, scores, scr, base_id)
    res["baseline_stats"] = {k: base[k] for k in ("runs", "expected", "fails", "cost", "time", "cost_unknown", "time_unknown")}
    if not complete(base):
        res["missing_runs"] = base["missing"]
        res["notes"].append(f"baseline has {len(base['missing'])} of {base['expected']} screening runs missing")
        return res
    if not comparable(base) or not base["cost"] > 0 or not base["time"] > 0:
        res["notes"].append("baseline cost or time is unknown or zero: nothing can be compared with it")
        return res
    lines, stats = [], {}
    for cand in rc.PLAN[row_id][1]:
        stats[cand] = cell_stats(ctx, idx, scores, scr, cand)
        lines.append(candidate_line(ctx, base, stats[cand], tier))
    res["candidates"] = lines
    usable = [c for c in lines if c["meets_1"] is not None]
    pending = [c for c in lines if c["meets_1"] is None]
    res["provisional"] = bool(pending)
    for c in pending:
        res["notes"].append(f"provisional: {c['cell']} {c['reason']}")
        res["missing_runs"] += stats[c["cell"]]["missing"]
    if not usable:
        res["notes"].append("no candidate has a complete set of comparable screening runs")
        return res
    if ev.baseline_fails(tier, base):
        return owner_exception(ctx, idx, scores, conf, baseline_fails(res, base, usable))
    qualified = [c for c in usable if c["qualifies"]]
    res["recommendation"] = "KEEP"
    while qualified:
        chosen = pick(qualified)
        if tier != "silent_damage":
            res.update(recommendation="MOVE_TO", cell=chosen["cell"], rule=chosen["rule"])
            break
        chosen["confirmation"] = confirmation_status(ctx, idx, scores, conf, chosen["cell"])
        status = chosen["confirmation"]["status"]
        if status == "failed":
            chosen["qualifies"] = False
            chosen["reason"] = f"failed {chosen['confirmation']['fails']} confirmation run(s)"
            qualified.remove(chosen)
            continue
        if status == "passed":
            chosen["reason"] += "; passed every confirmation run"
            res.update(recommendation="MOVE_TO", cell=chosen["cell"], rule=chosen["rule"])
        else:
            chosen["reason"] += "; confirmation pending"
            res.update(recommendation="NEEDS_CONFIRMATION", cell=chosen["cell"], rule=chosen["rule"],
                       missing_runs=chosen["confirmation"]["missing"])
            if status == "needs_tasks":
                res["notes"].append(f"{chosen['confirmation']['tasks_needed']} more confirmation task(s) must be built "
                                    f"(have {chosen['confirmation']['tasks']})")
        break
    if res["recommendation"] == "KEEP" and res["provisional"]:
        res["notes"].append("no complete candidate qualifies; an incomplete one may still")
    return owner_exception(ctx, idx, scores, conf, res)


def owner_exception(ctx, idx, scores, conf, res):
    """The owner's exception of 2026-12-17: where the rule itself moves nothing (KEEP or BASELINE_FAILS), the named cell
    takes the row when it passed every screening run and then every confirmation run. A failed confirmation run
    leaves the rule's own answer standing."""
    cell = rc.OWNER_EXCEPTIONS.get(res["row"])
    cand = next((c for c in res["candidates"] if c["cell"] == cell), None)
    if cand is None or not cand["meets_1"] or res["recommendation"] not in ("KEEP", "BASELINE_FAILS"):
        return res
    cand["confirmation"] = confirmation_status(ctx, idx, scores, conf, cell)
    status = cand["confirmation"]["status"]
    if status == "failed":
        res["notes"].append(f"owner exception for {cell}: failed {cand['confirmation']['fails']} confirmation run(s), not taken")
        return res
    res["notes"].append(f"owner exception for {cell} (2026-12-17): the rule alone says {res['recommendation']}")
    res.update(recommendation="MOVE_TO" if status == "passed" else "NEEDS_CONFIRMATION", cell=cell, rule="owner")
    if status != "passed":
        res["missing_runs"] = cand["confirmation"]["missing"]
    return res


def baseline_fails(res, base, usable):
    """Rule 4: the fresh baseline fails its row. The row keeps its cell; name the cheapest passing candidate."""
    res["recommendation"] = "BASELINE_FAILS"
    passing = [c for c in usable if c["meets_1"]]
    best = min(passing, key=lambda c: (c["cost"], c["cell"]), default=None)
    res["cell"] = best["cell"] if best else None
    res["notes"].append(f"the fresh baseline fails its row ({base['fails']} of {base['runs']} screening runs failed)")
    if best:
        res["notes"].append(f"cheapest candidate that passes the screening runs: {best['cell']} (not confirmed; "
                            f"rule 2 {'met (' + best['rule'] + ')' if best['rule'] else 'not met'})")
    else:
        res["notes"].append("no candidate passes the screening runs")
    return res


def confirmation_target(ctx, row_id, tasks=None):
    """The candidate whose confirmation runs the round may spend money on (rule 5), or None."""
    tasks = tasks if tasks is not None else ev.load_tasks(ctx)
    if not ev.row_tasks(tasks, row_id, ("screening",)):
        return None
    res = analyze_row(ctx, tasks, row_id)
    return res["cell"] if res["recommendation"] == "NEEDS_CONFIRMATION" else None


# -- models seen, counts, drift ----------------------------------------------

def round_lines(ctx):
    return [r for r in ev.read_jsonl(ctx.runs_path) if r.get("harness_version") == rc.ROUND]


def observed_models(ctx, row_id):
    """{cell: sorted observed model ids} over every round run line of the row's cells, valid or not, and
    "drift" for a cell that was ever observed under an id other than the one expected."""
    cells = set(rc.row_cells(row_id))
    seen = {}
    for r in round_lines(ctx):
        if r.get("cell_id") in cells and r.get("model_id_observed"):
            seen.setdefault(r["cell_id"], set()).update(r["model_id_observed"].split(","))
    return {c: {"ids": sorted(ids), "expected": ctx.model_id(c), "drift": ids != {ctx.model_id(c)}}
            for c, ids in sorted(seen.items())}


def row_counts(ctx, tasks, row_id):
    table = ev.collect(ctx, tasks)
    idx = ev.RunIndex(ctx)
    ids = {t["id"] for t in ev.row_tasks(tasks, row_id)}
    cells = []
    for cell in rc.row_cells(row_id):
        slots = [(tid, s) for (tid, c), s in table.items() if c == cell and tid in ids]
        valid = [v for _, s in slots for v in s["valid"].values()]
        costs = [v["cost"] for v in valid if v["cost"] is not None]
        ms = []
        for tid, s in slots:
            for rid in s["valid"]:
                d = _num((idx.valid.get(rid) or {}).get("duration_ms"))
                if d is not None:
                    ms.append(d)
        cells.append({"cell": cell, "valid": len(valid), "invalid": sum(s["attempts"] - len(s["valid"]) for _, s in slots),
                      "scored": sum(1 for v in valid if v["score"] is not None),
                      "mean_cost": ev.mean(costs), "mean_ms": ev.mean(ms)})
    return {"row": row_id, "tasks_screening": len(ev.row_tasks(tasks, row_id, ("screening",))),
            "tasks_confirmation": len(ev.row_tasks(tasks, row_id, ("confirmation",))), "cells": cells}


def drift_row(ctx, tasks, row_id, idx=None):
    """The fresh baseline against its stored runs (earlier harness versions, same screening tasks, same task
    hash): cost, time, CLI versions and model ids. A report, not a decision."""
    idx = idx or ev.RunIndex(ctx)
    base = rc.PLAN[row_id][0]
    scr = {t["id"]: t for t in ev.row_tasks(tasks, row_id, ("screening",))}
    fresh, stored = [], []
    for r in idx.valid.values():
        t = scr.get(r.get("task_id"))
        if t is None or r.get("cell_id") != base:
            continue
        if r.get("harness_version") == rc.ROUND:
            fresh.append(r)
        elif r.get("task_hash") in (None, t["task_hash"]):
            stored.append(r)

    def side(lines):
        costs = [c for c in (None if x.get("cost_unknown") else _num(x.get("cost_usd")) for x in lines) if c is not None]
        ms = [d for d in (_num(x.get("duration_ms")) for x in lines) if d is not None]
        return {"runs": len(lines), "cost": ev.mean(costs), "time_ms": ev.mean(ms),
                "cli_versions": sorted({str(x["cli_version"]) for x in lines if x.get("cli_version")}),
                "models": sorted({m for x in lines for m in str(x.get("model_id_observed") or "").split(",") if m})}
    f, s = side(fresh), side(stored)

    def ratio(a, b):
        return a / b if a is not None and b else None
    return {"row": row_id, "cell": base, "fresh": f, "stored": s,
            "cost_ratio": ratio(f["cost"], s["cost"]), "time_ratio": ratio(f["time_ms"], s["time_ms"])}


# -- output ------------------------------------------------------------------

def _usd(x):
    return "n/a" if x is None else f"${x:.4f}"


def _sec(ms):
    return "n/a" if ms is None else f"{ms / 1000:.1f} s"


def _pct(r):
    return "n/a" if r is None else f"{r - 1:+.0%}"


def print_row(res):
    head = res["recommendation"] + (f" {res['cell']}" if res["cell"] else "") + \
        ("" if not res["rule"] else " (owner exception)" if res["rule"] == "owner" else f" (rule 2 {res['rule']})") + (" (provisional)" if res["provisional"] else "")
    print(f"{res['row']:<20} [{res['tier']}] baseline {res['baseline']}: {head}")
    b = res["baseline_stats"]
    if b:
        print(f"    baseline  {res['baseline']:<20} runs {b['runs']}/{b['expected']}  fails {b['fails']}  "
              f"cost {_usd(b['cost'])}  time {_sec(b['time'])}")
    for c in res["candidates"]:
        print(f"    candidate {c['cell']:<20} runs {c['runs']}/{c['expected']}  fails {c['fails']}  cost {_usd(c['cost'])} "
              f"({_pct(None if c['cost_ratio'] is None else c['cost_ratio'])})  time {_sec(c['time_ms'])} "
              f"({_pct(c['time_ratio'])})  {'yes' if c['qualifies'] else 'no '}  {c['reason']}")
        conf = c.get("confirmation")
        if conf:
            print(f"        confirmation: {conf['status']} ({conf['runs']}/{conf['expected']} runs, {conf['fails']} failed, "
                  f"{conf['tasks']} task(s))")
    for m in res["missing_runs"]:
        print(f"    missing: {m['task']} {m['cell']} #{m['repeat']}" + (" (ungraded)" if m.get("ungraded") else ""))
    for n in res["notes"]:
        print(f"    note: {n}")
    for cell, info in res["observed_models"].items():
        if info["drift"]:
            print(f"    model ids: {cell} was observed as {', '.join(info['ids'])} (expected {info['expected']})")


def print_drift(d):
    f, s = d["fresh"], d["stored"]
    print(f"{d['row']:<20} baseline {d['cell']}: fresh {f['runs']} run(s), stored {s['runs']} run(s)")
    print(f"    cost  fresh {_usd(f['cost'])}  stored {_usd(s['cost'])}  ({_pct(d['cost_ratio'])})")
    print(f"    time  fresh {_sec(f['time_ms'])}  stored {_sec(s['time_ms'])}  ({_pct(d['time_ratio'])})")
    print(f"    claude versions: fresh {', '.join(f['cli_versions']) or 'n/a'}; stored {', '.join(s['cli_versions']) or 'n/a'}")
    print(f"    model ids: fresh {', '.join(f['models']) or 'n/a'}; stored {', '.join(s['models']) or 'n/a'}")


def run(args):
    ctx = rc.make_ctx(getattr(args, "evals_dir", None))
    tasks = ev.load_tasks(ctx)
    rows = rc.selected_rows(ctx, getattr(args, "rows", None))
    idx, scores = ev.RunIndex(ctx), ev.scores_by_run(ctx)
    results = [analyze_row(ctx, tasks, rid, idx, scores) for rid in rows]
    drift = [drift_row(ctx, tasks, rid, idx) for rid in rows]
    if getattr(args, "json", False):
        print(json.dumps({"round": rc.ROUND, "results": results, "drift": drift}, indent=2))
        return 0
    print(f"round {rc.ROUND}: the balanced rule (cost -10% and not 25% slower, or cost +10% at most and 25% faster on "
          "every screening task)")
    for r in results:
        print_row(r)
    print("\nDrift: the fresh baseline against its stored runs (no decision)")
    for d in drift:
        print_drift(d)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="recheck_analysis", description=__doc__.split("\n\n")[0])
    p.add_argument("--rows")
    p.add_argument("--evals-dir")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        return run(args)
    except ev.EvalError as e:
        print(f"recheck_analysis: error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
