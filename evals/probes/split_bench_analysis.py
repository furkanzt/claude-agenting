#!/usr/bin/env python3
"""Apply the rules of evals/results/PREREGISTERED-2026-12-15-split-tests.md (FINAL) to the public records:
one test writer against split test writing.

    python3 -B evals/probes/split_bench_analysis.py
    python3 -B evals/probes/split_bench_analysis.py --json
    python3 -B evals/probes/split_bench_analysis.py --results <split-runs.jsonl> --code-results <code-runs.jsonl>

It reads TWO public files: this eval's record (default <evals>/results/split-runs.jsonl, written by
evals/probes/split_bench.py) and, read only, the record of 2026-11-14 (default
<evals>/results/code-runs.jsonl), which holds the one writer's stored suites (cost, fit, cross results), the
stored copies and whether each is correct. It never reads evals/private/, never calls a model, and prints
task codes, arms, counts, shares, dollars and rule words only. A missing record is an empty record.

Exit code: 0 when the verdict is decided; 3 when something is PENDING (the output says what); 2 when a record
cannot be read (a line that is not a JSON object of kind model or check) or an option is wrong.

READINGS of the records:
  * The version check (rules, "The version check"): per task, the fresh step-T run's cost is the cost of its
    final incarnation (lines from its last model line with try 1 and attempt 1, as code_bench_analysis reads
    a run); the stored mean is the mean of the two stored opus-5-5@high step-T runs of that task in
    code-runs.jsonl. Inside = 0.75 x mean <= cost <= 1.25 x mean. VALID when both tasks are inside, NOT VALID
    once one is outside, PENDING while a run has not ended.
  * A one-writer coding run (arm one_writer, run k) codes stored suite #1 (k = 1, 2) or #2 (k = 3, 4);
    code_bench_analysis.c_outcome reads it as an arm-B run (final incarnation, up to three tries). It is
    charged its own cost plus the stored cost of its suite (the step-T run's final incarnation in
    code-runs.jsonl).
  * A split set (task, round n) is read from its last model line of step S with try 1 and attempt 1 on
    (the set's final incarnation: a set cut in S, U or R is made again from S); earlier lines are cut
    incarnations, counted in the spend only. The set is BUILT (stored by split_bench) when its final
    incarnation has a step-R model line that is not an API error and whose resume is not "failed" (a resume
    that never ran: split_bench stops and makes the set again from S). An invalid R that did run (a timeout,
    a refusal) is the one review, so the set is built; the report counts those. Its coding run is read by
    c_outcome from the set's step-C lines. It is charged S + U + R (final incarnation) plus its coding run's
    cost.
  * A coding run has ENDED when c_outcome says "done". A run whose final incarnation ended on API errors is
    not ended (split_bench makes it again). Correct = the hidden tests pass after the last try; finished =
    a try's check passed; escaped = finished and not correct.
  * Wrong rejections inside a run: tries of ended runs whose given-suite check failed (any result but pass
    or locked_changed) while the hidden tests passed.
  * Fit of a split suite: code_bench_analysis.fit_of over its fit lines (red on start, then two passes on
    the reference). The one writer's fit is the stored one.
  * The copies: code-runs.jsonl's `copy` lines with result `changed` (final copies of arms A and C whose
    run ended normally); a copy is correct by code_bench_analysis's reading of its run. WR-fit = over pairs
    of a FIT suite and a correct copy, the share where the suite fails (any result but pass). WR-all adds,
    for every suite that is not fit, one failing pair per correct copy of its task (rules: "An unfit suite
    fails every correct copy"). The one writer's pairs are its stored cross lines (12 of 161 and 27 of 176
    on the record of 2026-11-15). A rate over fewer than 10 pairs is "too few to tell".
  * Catches a wrong copy: pairs of a fit suite and a copy that is not correct; reported, never in a rule.
  * K (cost per correct task) = the sum over an arm's ended coding runs of (run cost + suite cost), divided
    by its correct runs; no correct run = no K (worse than any number). A process of unknown cost is charged
    $6 (UNKNOWN_COST_USD).
  * Rounds made = rounds n in which the split set n has an ended coding run on every one of the six tasks.
  * Wall minutes of a path: the durations of its model processes (final incarnations) plus the seconds of its
    test runs, the hidden tests left out (they are the judge, not part of the path): for a split set S, U,
    R and its coding run with their checks; for the one writer the stored step-T run (and its red-first
    checks) and its coding run. Reported only.
  * Rule thresholds compare with EPS = 1e-9, so a value exactly on a line counts as on it.
  * "One task carries the verdict" = leaving that task out changes the verdict (rule 0 then counts the
    rounds made on the five tasks left).
  * --stop-usd (default 53.50): once this record's spend reaches it, an unfinished unit is "stopped", not
    pending.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVALS = HERE.parent
sys.path.insert(0, str(HERE))
import code_bench_analysis as cba  # noqa: E402

DEFAULT_RESULTS = EVALS / "results" / "split-runs.jsonl"
DEFAULT_CODE_RESULTS = EVALS / "results" / "code-runs.jsonl"

# -- the plan (rules, "The two arms", "Runs", "The cap and the stop") ----------------------------------------------

TASKS = tuple(f"code-0{i}" for i in range(1, 7))
ONE_WRITER_CELL = "opus-5-5@high"
ONE_WRITER_RUNS = ((1, 1), (2, 1), (3, 2), (4, 2))      # (coding run, stored suite run)
VERSION_TASKS = ("code-01", "code-05")
VERSION_BAND = (0.75, 1.25)
MAX_ROUNDS = 4
MIN_ROUNDS = 3
CACHE_LIFE_S = 300.0
CAP_USD = 100.0   # raised from 60 by the owner on 15 Dec 2026 (rounds 2 and 3 after the pilot)
PROCESS_CAP_USD = 6.0
OVERSHOOT_USD = 0.50
STOP_USD = CAP_USD - PROCESS_CAP_USD - OVERSHOOT_USD   # 93.50
UNKNOWN_COST_USD = PROCESS_CAP_USD
MIN_PAIRS = 10
EPS = 1e-9
REFERENCE_WRITER = "sonnet-5-5@high"
REFERENCE_CODER = "haiku-5-5@medium"

# The rules' table "Expected cost": a stored mean at list price per step and task (S: Opus step T, U: Sonnet
# step T, R: Opus arm B, C: Haiku medium arm B). V, the version check, is an Opus step-T run, as S.
PREREG_ESTIMATES = {
    "code-01": {"S": 0.844, "U": 0.328, "R": 0.443, "C": 0.015},
    "code-02": {"S": 0.848, "U": 0.359, "R": 0.617, "C": 0.034},
    "code-03": {"S": 2.735, "U": 0.793, "R": 0.512, "C": 0.011},
    "code-04": {"S": 1.111, "U": 0.590, "R": 0.977, "C": 0.031},
    "code-05": {"S": 0.653, "U": 0.219, "R": 0.939, "C": 0.030},
    "code-06": {"S": 1.051, "U": 0.583, "R": 0.792, "C": 0.046},
}

# -- rule words ----------------------------------------------------------------------------------------------------

DROP, REPLACE, TRIAL = "DROP", "REPLACE", "TRIAL"
PENDING = "PENDING"
VALID, NOT_VALID = "valid", "not valid"
TOO_FEW = "too few to tell"
EDGE_LOW, EDGE_HIGH = 1.9, 2.1
EDGE_TEXT = "at the edge, inside the noise"
DECIDED_STATUS, PENDING_STATUS = "DECIDED", "PENDING"
INFRA_RESULT = "check_infra"
FAILED_RESUME = "failed"        # step R's resume word when the resume never ran (split_bench: resume_failed)


class AnalysisError(Exception):
    """A record or an option cannot be read."""


# -- reading -------------------------------------------------------------------------------------------------------

def read_record(path) -> list[dict]:
    """Strict: the public record's lines in file order; a missing file is an empty record."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise AnalysisError("a record cannot be read") from None
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            raise AnalysisError(f"line {n} of a record is not JSON") from None
        if not isinstance(obj, dict) or obj.get("kind") not in ("model", "check"):
            raise AnalysisError(f"line {n} of a record is not a model or check line")
        out.append(obj)
    return out


def read_lines(path) -> list[dict]:
    """Lenient (the tool's own reading before a process): an unreadable line is skipped."""
    out = []
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return out
    for raw in text.splitlines():
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def number(x):
    return cba.number(x)


def line_cost(line: dict, cap: float = UNKNOWN_COST_USD) -> float:
    if line.get("cost_unknown"):
        return cap
    return number(line.get("cost_usd")) or 0.0


def spend_total(lines, cap: float = UNKNOWN_COST_USD) -> float:
    return sum(line_cost(x, cap) for x in lines if x.get("kind") == "model")


def share(k, n):
    return k / n if n else None


def rate(k, n):
    return {"k": k, "n": n, "rate": share(k, n), "too_few": n < MIN_PAIRS}


def split_at(lines: list[dict], step: str) -> list[list[dict]]:
    """Split a unit's lines at every model line of `step` with try 1 and attempt 1; the last part is final."""
    starts = [i for i, x in enumerate(lines) if x.get("kind") == "model" and x.get("step") == step
              and x.get("try") == 1 and x.get("attempt") == 1]
    if not starts:
        return [lines] if lines else []
    parts = [lines[:starts[0]]] if starts[0] else []
    for a, b in zip(starts, starts[1:] + [len(lines)]):
        parts.append(lines[a:b])
    return parts


def models(lines, step=None):
    return [x for x in lines if x.get("kind") == "model" and (step is None or x.get("step") == step)]


def unit_lines(lines: list[dict]) -> tuple[dict, dict]:
    """The lines of each unit in file order (check_infra lines left out): ({(task, run): one-writer coding
    lines}, {(task, round): a split set's S, U, R and C lines})."""
    one: dict = defaultdict(list)
    sets: dict = defaultdict(list)
    for x in lines:
        if x.get("kind") == "check" and x.get("result") == INFRA_RESULT:
            continue
        step, arm = x.get("step"), x.get("arm")
        if step == "C" and arm == "one_writer":
            one[(x.get("task"), x.get("run"))].append(x)
        elif step in ("S", "U", "R", "C") and arm == "split":
            sets[(x.get("task"), x.get("round"))].append(x)
    return one, sets


def cut_spend(lines: list[dict], cap: float = UNKNOWN_COST_USD) -> float:
    """The spend on incarnations that were made again: a split set's incarnations before its last step-S start
    (cut in S, U or R and made again from S) and a coding run's incarnations before its last try-1 start."""
    one, sets = unit_lines(lines)
    total = 0.0
    for ls in one.values():
        total += sum(line_cost(x, cap) for p in cba.incarnations(ls)[:-1] for x in models(p))
    for ls in sets.values():
        parts = split_at(ls, "S")
        total += sum(line_cost(x, cap) for p in parts[:-1] for x in models(p))
        final = parts[-1] if parts else []
        c_parts = cba.incarnations([x for x in final if x.get("step") == "C"])
        total += sum(line_cost(x, cap) for p in c_parts[:-1] for x in models(p))
    return total


# -- the projection (used by split_bench before a round, and by `plan`) ------------------------------------------

def step_projection(lines: list[dict], cap: float = UNKNOWN_COST_USD) -> dict:
    """{task: {"V", "S", "U", "R", "C"}}: the mean measured cost of a step's process group on that task (every
    line, cut processes included), else the registered estimate times that step's measured/estimated ratio
    over the tasks already measured (1 when none is). C pools both arms' coding runs (one coder)."""
    groups: dict = defaultdict(float)
    for x in models(lines):
        step, task = x.get("step"), x.get("task")
        if step == "V":
            key = ("V", task, None)
        elif step in ("S", "U", "R"):
            key = (step, task, x.get("round"))
        elif step == "C":
            key = ("C", task, (x.get("arm"), x.get("run")))
        else:
            continue
        groups[key] += line_cost(x, cap)
    measured: dict = defaultdict(dict)
    for step in ("V", "S", "U", "R", "C"):
        for task in TASKS:
            vals = [v for (s, t, _), v in groups.items() if s == step and t == task]
            if vals:
                measured[step][task] = sum(vals) / len(vals)

    def estimate(step, task):
        return PREREG_ESTIMATES[task]["S" if step == "V" else step]
    out = {t: {} for t in TASKS}
    for step in ("V", "S", "U", "R", "C"):
        m = measured.get(step, {})
        est_sum = sum(estimate(step, t) for t in m)
        ratio = (sum(m.values()) / est_sum) if m and est_sum > 0 else 1.0
        for t in TASKS:
            out[t][step] = round(m[t] if t in m else estimate(step, t) * ratio, 6)
    return out


# -- the version check ---------------------------------------------------------------------------------------------

def stored_t(code_lines: list[dict]) -> dict:
    """The stored step-T runs of code-runs.jsonl: {(task, cell, run): t_outcome}."""
    g = cba.group(code_lines)
    return {k: cba.t_outcome(v) for k, v in g["T"].items()}


def version_check(split_lines: list[dict], code_lines: list[dict]) -> dict:
    stored = stored_t(code_lines)
    v_lines: dict = defaultdict(list)
    for x in split_lines:
        if x.get("step") == "V" and not (x.get("kind") == "check" and x.get("result") == INFRA_RESULT):
            v_lines[x.get("task")].append(x)
    out = {"tasks": {}}
    for task in VERSION_TASKS:
        runs = [stored.get((task, ONE_WRITER_CELL, r)) for r in (1, 2)]
        row = {"cost": None, "mean": None, "low": None, "high": None, "word": PENDING}
        if all(o and o["ended"] == "done" for o in runs):
            row["mean"] = sum(o["cost"] for o in runs) / 2
            row["low"], row["high"] = VERSION_BAND[0] * row["mean"], VERSION_BAND[1] * row["mean"]
        o = cba.t_outcome(v_lines.get(task, []))
        if o["ended"] == "done":
            row["cost"] = o["cost"]
            if row["mean"] is not None:
                inside = row["low"] - EPS <= o["cost"] <= row["high"] + EPS
                row["word"] = "inside" if inside else "outside"
        out["tasks"][task] = row
    words = [r["word"] for r in out["tasks"].values()]
    out["word"] = NOT_VALID if "outside" in words else VALID if all(w == "inside" for w in words) else PENDING
    return out


# -- the state of every unit ---------------------------------------------------------------------------------------

def tries_of(c: dict) -> list[tuple]:
    return list(zip(c.get("checks") or [], c.get("hidden") or []))


def path_seconds(lines: list[dict]) -> float:
    ms = sum(number(x.get("duration_ms")) or 0.0 for x in models(lines))
    secs = sum(number(x.get("seconds")) or 0.0 for x in lines
               if x.get("kind") == "check" and x.get("what") != "hidden")
    return ms / 1000.0 + secs


def build(split_lines: list[dict], code_lines: list[dict], stop_usd: float = STOP_USD) -> dict:
    lines = [x for x in split_lines if not (x.get("kind") == "check" and x.get("result") == INFRA_RESULT)]
    spend = spend_total(split_lines)
    stopped = spend >= stop_usd - EPS
    code_state = cba.build(code_lines, {"cells": set(), "arm_c": False, "runs": {}}, cba.STOP_USD)
    code_groups = cba.group(code_lines)
    st = {"spend": spend, "stopped": stopped, "stop_usd": stop_usd, "one": {}, "sets": {}, "fit": {},
          "cross": {}, "code_state": code_state, "code_groups": code_groups}
    one_lines, set_lines = unit_lines(lines)
    fit_lines: dict = defaultdict(list)
    for x in lines:
        step = x.get("step")
        if step == "fit":
            fit_lines[(x.get("task"), x.get("suite"))].append(x)
        elif step == "cross" and x.get("what") == "cross":
            st["cross"][(x.get("task"), x.get("suite"), x.get("cell"), x.get("arm"), x.get("run"))] = x.get("result")
    # the one writer's stored suites
    st["one_suites"] = {}
    for task in TASKS:
        for r in (1, 2):
            o = code_state["T"].get((task, ONE_WRITER_CELL, r)) or {"ended": None, "cost": 0.0, "fit": False, "ms": 0.0}
            t_lines = cba.incarnations(code_groups["T"].get((task, ONE_WRITER_CELL, r), []))
            secs = path_seconds(t_lines[-1]) if t_lines else 0.0
            st["one_suites"][(task, r)] = {"ended": o["ended"], "cost": o["cost"], "fit": bool(o.get("fit")),
                                           "seconds": secs}
    for task in TASKS:
        for k, r in ONE_WRITER_RUNS:
            ls = one_lines.get((task, k), [])
            c = cba.c_outcome(ls, "B")
            suite = st["one_suites"][(task, r)]
            parts = cba.incarnations(ls)
            c.update(task=task, run=k, suite_run=r, suite_cost=suite["cost"],
                     path_cost=c["cost"] + suite["cost"], ended=c["ended"] == "done",
                     state="ended" if c["ended"] == "done" else ("stopped" if stopped else "pending"),
                     started=bool(ls), seconds=suite["seconds"] + (path_seconds(parts[-1]) if parts else 0.0))
            st["one"][(task, k)] = c
        for n in range(1, MAX_ROUNDS + 1):
            ls = set_lines.get((task, n), [])
            parts = split_at(ls, "S")
            final = parts[-1] if parts else []
            r_lines = [x for x in models(final, "R") if not x.get("infra") and x.get("resume") != FAILED_RESUME]
            c_lines = [x for x in final if x.get("step") == "C"]
            c = cba.c_outcome(c_lines, "B")
            s_cost = sum(line_cost(x) for x in models(final, "S"))
            u_cost = sum(line_cost(x) for x in models(final, "U"))
            r_cost = sum(line_cost(x) for x in models(final, "R"))
            c_parts = cba.incarnations(c_lines)
            srul = [x for x in final if x.get("step") in ("S", "U", "R")]
            r_last = r_lines[-1] if r_lines else {}
            fit = cba.fit_of(fit_lines.get((task, f"split#{n}"), []))
            c.update(task=task, round=n, built=bool(r_lines), ended=c["ended"] == "done",
                     started=bool(ls), S=s_cost, U=u_cost, R=r_cost, suite_cost=s_cost + u_cost + r_cost,
                     path_cost=s_cost + u_cost + r_cost + c["cost"], resume=r_last.get("resume"),
                     gap_s=number(r_last.get("gap_s")), unit_changed=r_last.get("unit_changed"),
                     r_valid=r_last.get("valid") is not False,
                     cut_cost_set=sum(sum(line_cost(x) for x in models(p)) for p in parts[:-1]),
                     seconds=path_seconds(srul) + (path_seconds(c_parts[-1]) if c_parts else 0.0),
                     scored=fit["scored"], fit=fit["fit"])
            if c["ended"]:
                c["state"] = "ended"
            elif not ls:
                c["state"] = "not_started"
            else:
                c["state"] = "stopped" if stopped else "pending"
            st["sets"][(task, n)] = c
    st["copies"] = copies_of(code_state, code_groups)
    return st


def copies_of(code_state: dict, code_groups: dict) -> dict:
    """{task: [(cell, arm, run, correct)]}: the changed final copies of arms A and C of 2026-11-14."""
    out = defaultdict(list)
    for (task, cell, arm, n), word in code_groups["copy"].items():
        if word != "changed":
            continue
        o = code_state["C"].get((task, cell, arm, n))
        if o is None or o["ended"] != "done":
            continue
        out[task].append((cell, arm, n, bool(o["correct"])))
    for task in out:
        out[task].sort()
    return out


# -- measures ------------------------------------------------------------------------------------------------------

def one_writer_pairs(st: dict, tasks) -> dict:
    pairs = [p for p in st["code_state"]["cross"]["pairs"] if p["writer"] == ONE_WRITER_CELL and p["task"] in tasks]
    unfit = []
    for task in tasks:
        for r in (1, 2):
            s = st["one_suites"][(task, r)]
            if s["ended"] in ("done", "infra") and not s["fit"]:
                unfit.append(task)
    return {"pairs": pairs, "unfit": unfit}


def split_pairs(st: dict, tasks) -> dict:
    pairs, missing, unfit = [], [], []
    for task in tasks:
        for n in range(1, MAX_ROUNDS + 1):
            s = st["sets"][(task, n)]
            if not s["built"]:
                continue
            if not s["scored"]:
                continue
            if not s["fit"]:
                unfit.append(task)
                continue
            sid = f"split#{n}"
            for cell, arm, k, correct in st["copies"].get(task, []):
                res = st["cross"].get((task, sid, cell, arm, k))
                if res is None:
                    missing.append((task, sid, cell, arm, k))
                    continue
                pairs.append({"task": task, "suite": sid, "correct": correct, "fails": res != "pass"})
    return {"pairs": pairs, "unfit": unfit, "missing": missing}


def wr(st: dict, pr: dict, tasks) -> dict:
    good = [p for p in pr["pairs"] if p["correct"]]
    bad = [p for p in pr["pairs"] if not p["correct"]]
    fit = rate(sum(1 for p in good if p["fails"]), len(good))
    extra = sum(sum(1 for c in st["copies"].get(t, []) if c[3]) for t in pr["unfit"])
    all_ = rate(fit["k"] + extra, fit["n"] + extra)
    catch = rate(sum(1 for p in bad if p["fails"]), len(bad))
    return {"fit": fit, "all": all_, "catch": catch}


def arm_measures(runs: list[dict]) -> dict:
    ended = [r for r in runs if r["ended"]]
    correct = sum(1 for r in ended if r["correct"])
    first = sum(1 for r in ended if r["correct_first"])
    finished = [r for r in ended if r["finished"]]
    escaped = sum(1 for r in finished if r["escaped"])
    inside = sum(1 for r in ended for chk, hid in tries_of(r)
                 if chk not in ("pass", "locked_changed") and hid == "pass")
    cost = sum(r["path_cost"] for r in ended)
    return {"runs": len(ended), "correct": correct, "share": share(correct, len(ended)),
            "correct_first": first, "share_first": share(first, len(ended)), "finished": len(finished),
            "escaped": escaped, "escaped_share": share(escaped, len(finished)), "inside_wrong": inside,
            "cost": cost, "K": cost / correct if correct else None,
            "minutes": share(sum(r["seconds"] for r in ended) / 60.0, len(ended))}


def rounds_made(st: dict, tasks) -> int:
    return sum(1 for n in range(1, MAX_ROUNDS + 1) if all(st["sets"][(t, n)]["ended"] for t in tasks))


def lt(a, b):
    return a is not None and b is not None and a < b - EPS


def gt(a, b):
    return a is not None and b is not None and a > b + EPS


def le(a, b):
    return a is not None and b is not None and a <= b + EPS


def apply_rules(one: dict, spl: dict, w_one: dict, w_spl: dict, made: int) -> dict:
    """The rules, first match wins (rules, "Rules"). `one` and `spl` are arm_measures, `w_one` and `w_spl` the
    wr() rates, `made` the split rounds made on every task in scope."""
    drop = []
    if one["share"] is not None and spl["share"] is not None and lt(spl["share"], one["share"] - 0.10):
        drop.append("correct share more than 10 points below the one writer's")
    if gt(spl["escaped_share"], 0.10):
        drop.append("more than 1 in 10 finished runs escaped")
    if w_one["all"]["rate"] is not None and gt(w_spl["all"]["rate"], w_one["all"]["rate"] + 0.05):
        drop.append("WR-all more than 5 points above the one writer's")
    if not w_spl["fit"]["too_few"] and gt(w_spl["fit"]["rate"], 0.10) and gt(w_spl["fit"]["rate"], w_one["fit"]["rate"]):
        drop.append("WR-fit above 10% on at least 10 pairs and above the one writer's")
    k_one, k_spl = one["K"], spl["K"]
    ratio = k_spl / k_one if (k_one and k_spl is not None) else None
    if drop:
        verdict, rule = DROP, 1
    elif ratio is not None and le(ratio, 0.75) and not w_spl["fit"]["too_few"] and le(w_spl["fit"]["rate"], 0.10):
        verdict, rule = REPLACE, 2
    elif ratio is not None and (le(ratio, 1.25) or (w_one["all"]["rate"] is not None
                                                    and le(w_spl["all"]["rate"], w_one["all"]["rate"] - 0.05)
                                                    and le(ratio, 2.0))):
        verdict, rule = TRIAL, 3
    else:
        verdict, rule = DROP, 4
    capped = False
    if made < MIN_ROUNDS and verdict == REPLACE:
        verdict, capped = TRIAL, True
    edge = ratio is not None and EDGE_LOW - EPS <= ratio <= EDGE_HIGH + EPS
    return {"verdict": verdict, "rule": rule, "drop_reasons": drop, "capped_by_rule0": capped,
            "rule0_applies": made < MIN_ROUNDS, "edge": edge, "ratio": ratio}


def verdict_of(st: dict, tasks) -> dict:
    one = arm_measures([o for (t, _), o in st["one"].items() if t in tasks])
    spl = arm_measures([o for (t, _), o in st["sets"].items() if t in tasks])
    w_one = wr(st, one_writer_pairs(st, tasks), tasks)
    w_spl = wr(st, split_pairs(st, tasks), tasks)
    made = rounds_made(st, tasks)
    out = {"one": one, "split": spl, "wr_one": w_one, "wr_split": w_spl, "rounds_made": made}
    out.update(apply_rules(one, spl, w_one, w_spl, made))
    return out


def reference(st: dict) -> dict:
    """The stored Sonnet high figures, printed beside the result with no weight."""
    cs = st["code_state"]
    suites = [cs["T"][(t, REFERENCE_WRITER, r)] for t in TASKS for r in (1, 2) if (t, REFERENCE_WRITER, r) in cs["T"]]
    ended = [s for s in suites if s["state"] == "ended"]
    fit = sum(1 for s in ended if s["fit"])
    pairs = [p for p in cs["cross"]["pairs"] if p["writer"] == REFERENCE_WRITER and p["correct"]]
    unfit_tasks = [t for t in TASKS for r in (1, 2)
                   if (t, REFERENCE_WRITER, r) in cs["T"] and cs["T"][(t, REFERENCE_WRITER, r)]["state"] == "ended"
                   and not cs["T"][(t, REFERENCE_WRITER, r)]["fit"]]
    extra = sum(sum(1 for c in st["copies"].get(t, []) if c[3]) for t in unfit_tasks)
    k = sum(1 for p in pairs if p["fails"]) + extra
    runs = [o for (t, cell, arm, n), o in cs["C"].items() if cell == REFERENCE_CODER and arm == "B"
            and str(cs["given"].get(t) or "").startswith(REFERENCE_WRITER + "#") and o["state"] == "ended"]
    return {"suites": len(ended), "fit": fit, "wr_all": rate(k, len(pairs) + extra),
            "coding_runs": len(runs), "coding_correct": sum(1 for o in runs if o["correct"])}


def pending_items(st: dict, vc: dict) -> dict:
    out = {"version": [] if vc["word"] in (VALID, NOT_VALID) else [t for t, r in vc["tasks"].items()
                                                                     if r["word"] == PENDING],
           "one_writer": sorted(k for k, o in st["one"].items() if o["state"] == "pending"),
           "sets": sorted(k for k, o in st["sets"].items() if o["state"] == "pending"),
           "fit": sorted(k for k, o in st["sets"].items() if o["built"] and not o["scored"]),
           "cross": sorted(split_pairs(st, TASKS)["missing"])}
    if not any(o["ended"] for o in st["sets"].values()) and vc["word"] != NOT_VALID:
        out["sets"] = out["sets"] or ["no split set has ended"]
    return out


def analyse(split_lines: list[dict], code_lines: list[dict], stop_usd: float = STOP_USD) -> dict:
    """Pure: the two records' lines in, the whole analysis out."""
    st = build(split_lines, code_lines, stop_usd)
    vc = version_check(split_lines, code_lines)
    pend = pending_items(st, vc)
    pending = any(pend.values())
    v = verdict_of(st, TASKS)
    carries = []
    if not pending:
        for t in TASKS:
            rest = tuple(x for x in TASKS if x != t)
            if verdict_of(st, rest)["verdict"] != v["verdict"]:
                carries.append(t)
    per_task = {}
    for t in TASKS:
        pv = verdict_of(st, (t,))
        per_task[t] = {"one": pv["one"], "split": pv["split"], "wr_one": pv["wr_one"], "wr_split": pv["wr_split"],
                       "ratio": pv["ratio"]}
    deviations = sorted((k[0], k[1], o["resume"], o["gap_s"]) for k, o in st["sets"].items()
                        if o["built"] and o["resume"] != "warm")
    overlap = {"processes": sum(1 for x in models(split_lines) if x.get("agy_overlap") is True),
               "of": len(models(split_lines)),
               "unknown": sum(1 for x in models(split_lines) if x.get("agy_overlap") is None)}
    reviewed = [o for o in st["sets"].values() if o["built"]]
    versions = sorted({x.get("cli_version") for x in models(split_lines) if x.get("cli_version")})
    return {"state": st, "version_check": vc, "pending": pend,
            "status": PENDING_STATUS if pending or vc["word"] == NOT_VALID else DECIDED_STATUS,
            "verdict": v if not pending and vc["word"] == VALID else dict(v, verdict=PENDING),
            "carries": carries, "per_task": per_task, "deviations": deviations, "overlap": overlap,
            "review": {"sets": len(reviewed), "changed": sum(1 for o in reviewed if (o["unit_changed"] or 0) > 0),
                       "invalid": sum(1 for o in reviewed if not o["r_valid"]),
                       "resume_failed": sum(1 for x in models(split_lines, "R") if x.get("resume") == FAILED_RESUME)},
            "reference": reference(st), "versions": versions,
            "spend": {"total": st["spend"], "stop": stop_usd, "cap": CAP_USD, "cut": cut_spend(split_lines)}}


# -- output --------------------------------------------------------------------------------------------------------

def money(x):
    return "n/a" if x is None else f"${x:.2f}"


def fixed(x, places):
    return "n/a" if x is None else f"{x:.{places}f}"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def rate_text(r: dict) -> str:
    s = f"{r['k']} of {r['n']}" + (f" ({pct(r['rate'])})" if r["n"] else "")
    return s + (f", {TOO_FEW}" if r["too_few"] else "")


def render(an: dict) -> str:
    out = []
    vc = an["version_check"]
    out.append(f"Version check: {vc['word']}")
    for t, r in vc["tasks"].items():
        band = "n/a" if r["low"] is None else f"{money(r['low'])} to {money(r['high'])}"
        out.append(f"  {t}: fresh {money(r['cost'])}, stored mean {money(r['mean'])}, band {band}: {r['word']}")
    v = an["verdict"]
    one, spl = v["one"], v["split"]
    out.append("")
    out.append(f"Status: {an['status']}")
    out.append(f"Verdict: {v['verdict']}" + (f" (rule {v['rule']})" if v["verdict"] != PENDING else ""))
    if v["verdict"] != PENDING:
        if v["drop_reasons"]:
            out.append("  DROP because: " + "; ".join(v["drop_reasons"]))
        if v["capped_by_rule0"]:
            out.append("  rule 0: fewer than three split rounds made, so at most TRIAL")
        if v["edge"]:
            out.append(f"  K ratio {v['ratio']:.2f}: {EDGE_TEXT}")
        if an["carries"]:
            out.append("  one task carries the verdict: " + ", ".join(an["carries"]))
    out.append(f"Split rounds made on all six tasks: {v['rounds_made']}")
    out.append("")
    out.append("| measure | one writer | split |")
    out.append("|---|---|---|")
    out.append(f"| coding runs ended | {one['runs']} | {spl['runs']} |")
    out.append(f"| correct | {one['correct']} ({pct(one['share'])}) | {spl['correct']} ({pct(spl['share'])}) |")
    out.append(f"| correct at the first try | {one['correct_first']} | {spl['correct_first']} |")
    out.append(f"| finished / escaped | {one['finished']} / {one['escaped']} | {spl['finished']} / {spl['escaped']} |")
    out.append(f"| WR-fit | {rate_text(v['wr_one']['fit'])} | {rate_text(v['wr_split']['fit'])} |")
    out.append(f"| WR-all | {rate_text(v['wr_one']['all'])} | {rate_text(v['wr_split']['all'])} |")
    out.append(f"| catches a wrong copy | {rate_text(v['wr_one']['catch'])} | {rate_text(v['wr_split']['catch'])} |")
    out.append(f"| wrong rejections inside a run | {one['inside_wrong']} | {spl['inside_wrong']} |")
    out.append(f"| K, cost per correct task | {money(one['K'])} | {money(spl['K'])} |")
    out.append(f"| wall minutes a path (mean) | {fixed(one['minutes'], 1)} | {fixed(spl['minutes'], 1)} |")
    out.append(f"K ratio split / one writer: {fixed(v['ratio'], 2)}")
    out.append("")
    out.append("Per task: correct one writer / split, K one writer / split, WR-all one writer / split")
    for t, r in an["per_task"].items():
        out.append(f"  {t}: {r['one']['correct']}/{r['one']['runs']} vs {r['split']['correct']}/{r['split']['runs']}; "
                   f"{money(r['one']['K'])} vs {money(r['split']['K'])}; "
                   f"{pct(r['wr_one']['all']['rate'])} vs {pct(r['wr_split']['all']['rate'])}")
    out.append("")
    rv = an["review"]
    out.append(f"Step R changed the unit tests in {rv['changed']} of {rv['sets']} sets; its process was invalid "
               f"(stored as the one review, no retry) in {rv['invalid']}; failed resumes (set made again from S): "
               f"{rv['resume_failed']}")
    out.append("Resumes that were not warm (deviations): " + (", ".join(
        f"{t} round {n} {w or 'none'} gap {'n/a' if g is None else f'{g:.0f} s'}" for t, n, w, g in an["deviations"])
        or "none"))
    ov = an["overlap"]
    out.append(f"Model processes that overlapped an Antigravity unit: {ov['processes']} of {ov['of']}"
               f" ({ov['unknown']} unknown)")
    out.append("Claude Code versions in the record: " + (", ".join(an["versions"]) or "none"))
    ref = an["reference"]
    out.append(f"Reference, no weight: {REFERENCE_WRITER} suites {ref['fit']} of {ref['suites']} fit, WR-all "
               f"{rate_text(ref['wr_all'])}; its {ref['coding_runs']} stored arm-B runs of {REFERENCE_CODER}: "
               f"{ref['coding_correct']} correct")
    sp = an["spend"]
    out.append(f"Spend: {money(sp['total'])} of the {money(sp['cap'])} cap (stop {money(sp['stop'])}); "
               f"cut processes {money(sp['cut'])}")
    pend = an["pending"]
    if any(pend.values()):
        out.append("Pending: " + "; ".join(f"{k} {len(v)}" for k, v in pend.items() if v))
    return "\n".join(out)


def _keys(obj):
    if isinstance(obj, dict):
        return {(k if isinstance(k, str) else "|".join(str(x) for x in k)): _keys(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_keys(x) for x in obj]
    if isinstance(obj, set):
        return sorted(_keys(x) for x in obj)
    return obj


def to_json(an: dict) -> dict:
    out = {k: v for k, v in an.items() if k != "state"}
    return _keys(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="split_bench_analysis", description=__doc__.split("\n\n")[0])
    p.add_argument("--results", default=str(DEFAULT_RESULTS))
    p.add_argument("--code-results", default=str(DEFAULT_CODE_RESULTS))
    p.add_argument("--stop-usd", type=float, default=STOP_USD)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        an = analyse(read_record(args.results), cba.read_record(args.code_results), args.stop_usd)
    except (AnalysisError, cba.AnalysisError) as e:
        print(f"split_bench_analysis: error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(to_json(an)) if args.json else render(an))
    return 3 if an["status"] == PENDING_STATUS else 0


if __name__ == "__main__":
    sys.exit(main())
