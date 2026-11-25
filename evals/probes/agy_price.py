#!/usr/bin/env python3
"""agy_price  --  does agy 1.5.17 use more of the meter than agy 1.5.15 for the same work? Four runs of one short task
that was sent before (verify-01, Gemini 4 Neon at medium). Plan and rules:
results/PREREGISTERED-2026-11-25-agy-price.md. The owner starts it, in Terminal:

    python3 evals/probes/agy_price.py run       # about 15 minutes, 2 to 3 weekly points
    python3 evals/probes/agy_price.py report    # the numbers and the verdict again (no model)

The order is old, new, new, old. The meter is read with decimals, by the new agy, before the first run and after each
one. One reading comes from one of several servers, some of them behind (seen 24 Nov), so a reading is the LOWEST of
five, 20 seconds apart: what is used only grows inside a window. The price of a version is its five-hour points per
1,000 output tokens over its two runs. Nothing is written to the bench's results; the report is
private/price-probe/report.json.

Exit codes: 0 the report was written; 2 an error, or a fault of the probe (no verdict); 130 interrupted.
"""

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import evalkit as ev  # noqa: E402

FOLDER, TASK, CELL = "price-probe", "verify-01", "anchor:neon-medium"
OLD, OLD_SHA = "1.5.15", "8097b24de18aba93324ee24d0d3f060906c58ba58562f4f1bd66f380906056a2"
ORDER = ("old", "new", "new", "old")
READINGS, READ_EVERY_S = 5, 20
CHEAP, DEAR = 0.13, 0.18            # five-hour points per 1,000 output tokens: before 12:49 about 0.085, after 14:06 0.22 and more
MIN_FIVE_HOUR, MIN_WEEKLY = 25, 5   # points left before the first run; weekly: above the floor
REFILL = 0.7                        # a reading this much above the one before: the window was refilled


class Fault(ev.EvalError):
    """Something other than the price went wrong: no verdict."""


def lowest(read, sleep=time.sleep):
    """{"weekly", "five_hour"} left: the lowest of the readings that came."""
    seen = []
    for n in range(READINGS):
        if n:
            sleep(READ_EVERY_S)
        seen.append(read())
    seen = [x for x in seen if x]
    if len(seen) < 3:
        raise Fault("the decimal meter could not be read")
    return {k: min(x[k] for x in seen) for k in ("weekly", "five_hour")}


def series(run, read, say=print):
    """The four runs with the meter around each: [{"version", "five_hour", "weekly": points used, "output_tokens", ...}]."""
    before, out = read(), []
    for which in ORDER:
        rec = run(which)
        if not rec.get("valid") or not rec.get("output_tokens"):
            raise Fault(f"the {which} version's run is not valid ({rec.get('invalid_reason')})")
        after = read()
        if any(after[k] - before[k] > REFILL for k in after):
            raise Fault("the meter was refilled between two runs")
        row = {"version": which, **{k: round(before[k] - after[k], 5) for k in after}, "before": before, "left": after,
               **{k: rec.get(k) for k in ("agy_version", "output_tokens", "input_tokens", "cache_read_tokens", "duration_s")}}
        out.append(row)
        say(f"  {which} ({rec.get('agy_version')}): {row['five_hour']:.2f} five-hour points, {row['weekly']:.2f} weekly, "
            f"{rec['output_tokens']} output tokens, {rec['duration_s']:.0f} s", flush=True)
        before = after
    return out


def price(rows, which):
    mine = [r for r in rows if r["version"] == which]
    return round(1000 * sum(r["five_hour"] for r in mine) / sum(r["output_tokens"] for r in mine), 4)


def verdict(rows):
    """The rules of the plan: {"old", "new": price, "ratio", "answer"}."""
    old, new = price(rows, "old"), price(rows, "new")

    def level(p):
        return "cheap" if p <= CHEAP else "dear" if p >= DEAR else "between"
    answers = {("cheap", "dear"): "only the new version is dear: it is the version",
               ("dear", "dear"): "both versions are dear: it is Google's side, not the version",
               ("cheap", "cheap"): "both versions are cheap: what made the afternoon dear is over"}
    return {"old": old, "new": new, "ratio": round(new / old, 2) if old > 0 else None,
            "answer": answers.get((level(old), level(new)), "unclear")}


def old_agy(ctx, cfg):
    """cfg with the kept copy of the old version, after checking that it is that file and that version."""
    path = ctx.private / "agy-bin" / f"agy-{OLD}"
    if not path.is_file() or s2m.sha256_file(path) != OLD_SHA:
        raise ev.EvalError(f"{path} is not the copy of {OLD} that was measured")
    out = dict(cfg, agy_bin=ab.shlex.quote(str(path)))
    version = ab.agy_version(out)
    if version != OLD:
        raise ev.EvalError(f"the kept copy reports {version}, not {OLD}")
    return out


def one_run(ctx, cfg, version, task, n):
    """One run the way the bench makes it (agent, settings, hooks, limits), recorded nowhere but here."""
    cell, rid = ab.cells_of(cfg)[CELL], f"price-{n}"
    item = {"run_id": rid, "task": TASK, "cell": CELL, "repeat": n, "pools": cell["pools"], "task_hash": task["task_hash"]}
    wd = ev.prepare_workdir(ctx, task, rid)
    policy = ctx.work_dir / "policy" / (wd.name + ".json")
    try:
        policy.parent.mkdir(parents=True, exist_ok=True)
        policy.write_text(json.dumps({"tools": cfg["tools_files"] if task["delivery"] == "files" else cfg["tools_inline"]}),
                          encoding="utf-8")
        argv = ab.agy_argv(cfg) + ["--agent", cfg["agent"], "--model", cell["model_id"], "--settings", json.dumps(cfg["settings"]),
                                   "--output-format", "json", "--print-timeout", f"{cfg['print_timeout_s']}s",
                                   "-p=" + ev.read_text(task["dir"] / "prompt.md")]
        before = ab.hook_log_names(ctx)
        out, timed_out, seconds = ab.start_agy(cfg, argv, wd, cfg["print_timeout_s"] + cfg.get("kill_grace_s", ab.GRACE_DEFAULT_S))
        return ab.judge_run(ctx, cfg, item, task, wd, out, timed_out, before, version, None, seconds)[0]
    finally:
        shutil.rmtree(wd, ignore_errors=True)
        policy.unlink(missing_ok=True)


def show(report):
    v = report["verdict"]
    print(f"five-hour points per 1,000 output tokens: {OLD} {v['old']}, {report['new']} {v['new']} (ratio {v['ratio']})")
    print(f"answer: {v['answer']}")
    print(f"Gemini weekly left: {report['rows'][0]['before']['weekly']:.2f}% -> {report['rows'][-1]['left']['weekly']:.2f}%")


def cmd_run(ctx, cfg, s2):
    with ev.exclusive_lock(ctx.root / "results" / ab.LOCK_FILE):       # never beside a measurement
        new = s2m.pinned(ctx, cfg, s2)
        both = {"old": old_agy(ctx, cfg), "new": new}
        versions = {"old": OLD, "new": s2["agy_pin"]}
        s2m.check_telemetry(ctx)
        s2m.check_credits(ctx)
        s2m.setup(ctx, new)
        task = ev.load_tasks(ctx)[TASK]
        meters, floor = s2m.read_gemini(new), s2m.floor_now(s2)
        if meters["five_hour"] < MIN_FIVE_HOUR or meters["weekly"] < floor + MIN_WEEKLY:
            raise ev.EvalError(f"too little meter: five-hour {meters['five_hour']}% left (needs {MIN_FIVE_HOUR}%), weekly "
                               f"{meters['weekly']}% left (needs {floor + MIN_WEEKLY}%); start the same command later")
        print(f"four runs of {TASK}: {', '.join(versions[w] for w in ORDER)}; the meter needs about 100 s before and after each",
              flush=True)
        frozen, made = s2m.Frozen(ctx), []

        def run(which):
            made.append(which)
            return one_run(ctx, both[which], versions[which], task, len(made))
        rows = series(run, lambda: lowest(lambda: s2m.exact_meters(ctx, new)))
        changed = s2m.what_changed(frozen.state, frozen.read())
        report = {"ts": ev.now(), "new": s2["agy_pin"], "rows": rows, "verdict": verdict(rows),
                  "setup_changed": changed}
        ev.write_json_atomic(ctx.private / FOLDER / "report.json", report)
    show(report)
    if changed:
        print(f"note: agy's setup changed during the probe: {', '.join(changed[:8])}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="agy_price", description="the meter use of two agy versions")
    p.add_argument("cmd", choices=("run", "report"))
    args = p.parse_args(argv)
    try:
        ctx = ev.Ctx()
        cfg, s2 = s2m.load(ctx)
        if args.cmd == "run":
            return cmd_run(ctx, cfg, s2)
        path = ctx.private / FOLDER / "report.json"
        if not path.is_file():
            raise ev.EvalError("no report yet")
        show(ev.read_json(path))
        return 0
    except (ev.EvalError, OSError) as e:
        print(f"agy_price: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("agy_price: interrupted; nothing is kept.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
