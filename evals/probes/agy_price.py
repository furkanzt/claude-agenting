#!/usr/bin/env python3
"""agy_price  --  does a newer agy use more of the meter for the same work? Eight runs of one short task that was sent
before (verify-01, Gemini 4 Neon at medium). Plan and rules: results/PREREGISTERED-2026-11-25-agy-price.md (and its note
of 26 November). The owner starts it, in Terminal:

    python3 evals/probes/agy_price.py run       # about 30 minutes, 4 to 5 weekly points
    python3 evals/probes/agy_price.py report    # the numbers and the answers again (no model)

Four arms, two runs each: 1.5.15 with the bench's own agent (the price before), 1.5.17 with it (C17's price), 1.5.18 with
it (is it fixed?) and 1.5.18 with agy's default agent (the owner's normal use). A public report (#1890) says 1.5.17
charges four times per token for a custom agent only. The order is mirrored, so that a slow drift falls on every arm
alike. The meter is read with decimals, by 1.5.17, before the first run and after each one. One reading comes from one of
several servers, some of them behind (seen 24 November), so a reading is the LOWEST of five, 20 seconds apart: what is
used only grows inside a window. An arm's price is its five-hour points per 1,000 weighted tokens over its two runs
(input, plus cached input at a tenth, plus output five times: Neon's list prices). Nothing is written to the bench's
results; the report is private/price-probe/report.json.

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
FILES = {"1.5.15": ("agy-bin", "8097b24de18aba93324ee24d0d3f060906c58ba58562f4f1bd66f380906056a2"),
         "1.5.18": ("agy-bin-next", "89d0b97a9ebcefcaebbdfe4ffeb2de877ef92ee4504de188e35a38489136be13")}
ARMS = {"1.5.15 own agent": ("1.5.15", True), "1.5.17 own agent": ("1.5.17", True),
        "1.5.18 own agent": ("1.5.18", True), "1.5.18 default agent": ("1.5.18", False)}
ORDER = ("1.5.15 own agent", "1.5.17 own agent", "1.5.18 own agent", "1.5.18 default agent",
         "1.5.18 default agent", "1.5.18 own agent", "1.5.17 own agent", "1.5.15 own agent")
READINGS, READ_EVERY_S = 5, 20
CACHED, OUTPUT = 0.1, 5             # weights of a cached input token and of an output token against an input token
CHEAP, DEAR = 0.016, 0.025          # five-hour points per 1,000 weighted tokens: 1.5.15 about 0.010, C17 about 0.040
MIN_FIVE_HOUR, MIN_WEEKLY = 35, 8   # points left before the first run; weekly: above the floor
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


def weighted(rec):
    return (rec.get("input_tokens") or 0) + CACHED * (rec.get("cache_read_tokens") or 0) + OUTPUT * (rec.get("output_tokens") or 0)


def series(run, read, say=print):
    """The runs in ORDER with the meter around each: [{"arm", "five_hour", "weekly": points used, "weighted", ...}]."""
    before, out = read(), []
    for arm in ORDER:
        rec = run(arm)
        if not rec.get("valid") or not rec.get("output_tokens"):
            raise Fault(f"the run of {arm} is not valid ({rec.get('invalid_reason')})")
        after = read()
        if any(after[k] - before[k] > REFILL for k in after):
            raise Fault("the meter was refilled between two runs")
        row = {"arm": arm, **{k: round(before[k] - after[k], 5) for k in after}, "before": before, "left": after,
               "weighted": round(weighted(rec)),
               **{k: rec.get(k) for k in ("agy_version", "output_tokens", "input_tokens", "cache_read_tokens", "duration_s")}}
        out.append(row)
        say(f"  {arm} ({rec.get('agy_version')}): {row['five_hour']:.2f} five-hour points, {row['weekly']:.2f} weekly, "
            f"{row['weighted']} weighted tokens, {rec['duration_s']:.0f} s", flush=True)
        before = after
    return out


def price(rows, arm):
    mine = [r for r in rows if r["arm"] == arm]
    return round(1000 * sum(r["five_hour"] for r in mine) / sum(r["weighted"] for r in mine), 5)


def level(p):
    return "cheap" if p <= CHEAP else "dear" if p >= DEAR else "between"


def verdict(rows):
    """The rules of the plan: {"prices": {arm: price}, "levels": {arm: level}, "answers": [sentence]}."""
    prices = {arm: price(rows, arm) for arm in ARMS}
    lv = {arm: level(p) for arm, p in prices.items()}
    old, c17, own18, default18 = (lv[a] for a in ARMS)
    if old != "cheap":
        answers = ["unclear: 1.5.15 was not cheap this time, so nothing is measured against it"]
    else:
        answers = [{"dear": "1.5.17 is dear with the bench's own agent: the version is the cause of C17's price",
                    "cheap": "1.5.17 is cheap now too: the version is not the cause, or it was fixed on Google's side"}
                   .get(c17, "unclear for 1.5.17"),
                   {"dear": "1.5.18 is still dear with an own agent: not fixed",
                    "cheap": "1.5.18 is cheap with an own agent: fixed"}.get(own18, "unclear for 1.5.18 with an own agent"),
                   {"dear": "1.5.18's default agent is dear too: the owner's normal use pays the same",
                    "cheap": "1.5.18's default agent is cheap: the owner's normal use is not hit"}.get(default18, "unclear for the default agent")]
    return {"prices": prices, "levels": lv, "answers": answers}


def agy_file(ctx, cfg, version):
    """cfg with a kept copy of an agy version, after checking that it is that file and that version."""
    folder, sha = FILES[version]
    path = ctx.private / folder / f"agy-{version}"
    if not path.is_file() or s2m.sha256_file(path) != sha:
        raise ev.EvalError(f"{path} is not the kept copy of {version}")
    out = dict(cfg, agy_bin=ab.shlex.quote(str(path)))
    found = ab.agy_version(out)
    if found != version:
        raise ev.EvalError(f"the kept copy reports {found}, not {version}")
    return out


def one_run(ctx, cfg, version, task, n, own_agent):
    """One run the way the bench makes it (settings, hooks, limits; its own agent or agy's default), recorded nowhere but
    here."""
    cell, rid = ab.cells_of(cfg)[CELL], f"price-{n}"
    item = {"run_id": rid, "task": TASK, "cell": CELL, "repeat": n, "pools": cell["pools"], "task_hash": task["task_hash"]}
    wd = ev.prepare_workdir(ctx, task, rid)
    policy = ctx.work_dir / "policy" / (wd.name + ".json")
    try:
        policy.parent.mkdir(parents=True, exist_ok=True)
        policy.write_text(json.dumps({"tools": cfg["tools_files"] if task["delivery"] == "files" else cfg["tools_inline"]}),
                          encoding="utf-8")
        argv = ab.agy_argv(cfg) + [*(["--agent", cfg["agent"]] if own_agent else []), "--model", cell["model_id"],
                                   "--settings", json.dumps(cfg["settings"]), "--output-format", "json",
                                   "--print-timeout", f"{cfg['print_timeout_s']}s", "-p=" + ev.read_text(task["dir"] / "prompt.md")]
        before = ab.hook_log_names(ctx)
        out, timed_out, seconds = ab.start_agy(cfg, argv, wd, cfg["print_timeout_s"] + cfg.get("kill_grace_s", ab.GRACE_DEFAULT_S))
        return ab.judge_run(ctx, cfg, item, task, wd, out, timed_out, before, version, None, seconds)[0]
    finally:
        shutil.rmtree(wd, ignore_errors=True)
        policy.unlink(missing_ok=True)


def show(report):
    v = report["verdict"]
    print("five-hour points per 1,000 weighted tokens:")
    for arm in ARMS:
        print(f"  {arm}: {v['prices'][arm]} ({v['levels'][arm]})")
    for line in v["answers"]:
        print(f"answer: {line}")
    print(f"Gemini weekly left: {report['rows'][0]['before']['weekly']:.2f}% -> {report['rows'][-1]['left']['weekly']:.2f}%")


def cmd_run(ctx, cfg, s2):
    with ev.exclusive_lock(ctx.root / "results" / ab.LOCK_FILE):       # never beside a measurement
        pinned = s2m.pinned(ctx, cfg, s2)
        files = {s2["agy_pin"]: pinned, **{v: agy_file(ctx, cfg, v) for v in FILES}}
        missing = sorted({v for v, _ in ARMS.values()} - set(files))
        if missing:
            raise ev.EvalError(f"no file for agy {', '.join(missing)}: the pin is {s2['agy_pin']}")
        s2m.check_telemetry(ctx)
        s2m.check_credits(ctx)
        s2m.setup(ctx, pinned)
        task = ev.load_tasks(ctx)[TASK]
        meters, floor = s2m.read_gemini(pinned), s2m.floor_now(s2)
        if meters["five_hour"] < MIN_FIVE_HOUR or meters["weekly"] < floor + MIN_WEEKLY:
            raise ev.EvalError(f"too little meter: five-hour {meters['five_hour']}% left (needs {MIN_FIVE_HOUR}%), weekly "
                               f"{meters['weekly']}% left (needs {floor + MIN_WEEKLY}%); start the same command later")
        print(f"{len(ORDER)} runs of {TASK}; the meter needs about 100 s before and after each", flush=True)
        frozen, made = s2m.Frozen(ctx), []

        def run(arm):
            version, own = ARMS[arm]
            made.append(arm)
            return one_run(ctx, files[version], version, task, len(made), own)
        rows = series(run, lambda: lowest(lambda: s2m.exact_meters(ctx, pinned)))
        changed = s2m.what_changed(frozen.state, frozen.read())
        report = {"ts": ev.now(), "rows": rows, "verdict": verdict(rows), "setup_changed": changed}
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
