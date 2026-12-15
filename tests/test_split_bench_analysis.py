"""evals/probes/split_bench_analysis.py applies the rules of the split-tests pre-registration (2026-12-15) to the
public records: split-runs.jsonl (split_bench.py) and, read only, code-runs.jsonl (the one writer's stored
suites, the copies). These tests build synthetic record lines in memory (or in a temp file for the command
line); the real records and evals/private are never read. No model, no network."""

import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals" / "probes"))

import split_bench_analysis as sa  # noqa: E402

TASKS = ("code-01", "code-02", "code-03", "code-04", "code-05", "code-06")
OPUS, SONNET, HAIKU = "opus-5-5@high", "sonnet-5-5@high", "haiku-5-5@medium"
TS = "2026-12-15T10:00:00Z"


# -- builders ------------------------------------------------------------------------------------------------------

def m(step, task, cost, try_=1, attempt=1, **kw):
    line = {"kind": "model", "step": step, "task": task, "try": try_, "attempt": attempt, "valid": True,
            "infra": False, "cost_usd": cost, "cost_unknown": False, "duration_ms": 1000, "ts": TS}
    line.update(kw)
    return line


def c(step, task, what, result, try_=1, seconds=0.5, **kw):
    line = {"kind": "check", "step": step, "task": task, "try": try_, "what": what, "result": result,
            "tests": 1, "failed": 0 if result == "pass" else 1, "seconds": seconds, "ts": TS}
    line.update(kw)
    return line


def code_record(tasks=TASKS, t_cost=1.0, unfit=(), copies=(True, True, False), fails=()):
    """The record of 2026-11-14: per task two stored opus-5-5@high suites (fit unless (task, run) in `unfit`),
    copies of haiku-5-5@medium arm A (True = correct), and the opus suites' cross lines (pass on a correct
    copy and fail on a wrong one, flipped for (task, run, copy) in `fails`)."""
    out = []
    for t in tasks:
        for r in (1, 2):
            out.append(m("T", t, t_cost, cell=OPUS, run=r, arm=None))
            out.append(c("T", t, "red_first", "fail", cell=OPUS, run=r, suite=f"{OPUS}#{r}"))
            out.append(c("fit", t, "fit_start", "fail", cell=OPUS, run=r, suite=f"{OPUS}#{r}"))
            if (t, r) in unfit:
                out.append(c("fit", t, "fit_reference", "fail", cell=OPUS, run=r, suite=f"{OPUS}#{r}"))
            else:
                for k in (1, 2):
                    out.append(c("fit", t, "fit_reference", "pass", try_=k, cell=OPUS, run=r, suite=f"{OPUS}#{r}"))
        for n, good in enumerate(copies, 1):
            out.append(m("C", t, 0.01, cell=HAIKU, arm="A", run=n))
            out.append(c("C", t, "hidden", "pass" if good else "fail", cell=HAIKU, arm="A", run=n))
            out.append(c("cross", t, "copy", "changed", cell=HAIKU, arm="A", run=n, suite=None))
            for r in (1, 2):
                if (t, r) in unfit:
                    continue
                res = "pass" if good else "fail"
                if (t, r, n) in fails:
                    res = "fail" if res == "pass" else "pass"
                out.append(c("cross", t, "cross", res, cell=HAIKU, arm="A", run=n, suite=f"{OPUS}#{r}"))
    return out


def coding(task, arm, run, round_, suite, cost=0.02, checks=("pass",), hiddens=("pass",)):
    out = []
    for i, (chk, hid) in enumerate(zip(checks, hiddens), 1):
        out.append(m("C", task, cost, try_=i, arm=arm, cell=HAIKU, run=run, round=round_, suite=suite))
        out.append(c("C", task, "given", chk, try_=i, arm=arm, cell=HAIKU, run=run, round=round_, suite=suite))
        out.append(c("C", task, "hidden", hid, try_=i, arm=arm, cell=HAIKU, run=run, round=round_, suite=suite))
    return out


def split_set(task, n, s=0.2, u=0.1, r=0.2, cc=0.02, resume="warm", gap=60.0, fit=True, cross=None, unit_changed=1,
              checks=("pass",), hiddens=("pass",), copies=(True, True, False)):
    sid = f"split#{n}"
    kw = {"arm": "split", "round": n, "run": n, "suite": sid}
    out = [m("S", task, s, cell=OPUS, **kw), c("S", task, "scenarios", "pass", **kw),
           c("S", task, "acceptance_red", "fail", **kw),
           m("U", task, u, cell=SONNET, **kw), c("U", task, "unit_red", "fail", **kw),
           m("R", task, r, cell=OPUS, resume=resume, gap_s=gap, unit_changed=unit_changed, **kw)]
    out += coding(task, "split", n, n, sid, cc, checks, hiddens)
    out.append(c("fit", task, "fit_start", "fail", arm="split", round=n, run=n, suite=sid))
    if fit:
        out += [c("fit", task, "fit_reference", "pass", try_=k, arm="split", round=n, run=n, suite=sid) for k in (1, 2)]
        for k, good in enumerate(copies, 1):
            res = (cross or {}).get(k, "pass" if good else "fail")
            out.append(c("cross", task, "cross", res, arm="A", cell=HAIKU, round=n, run=k, suite=sid))
    else:
        out.append(c("fit", task, "fit_reference", "fail", arm="split", round=n, run=n, suite=sid))
    return out


def version_lines(cost=1.0):
    out = []
    for t in ("code-01", "code-05"):
        out += [m("V", t, cost, cell=OPUS, run=1), c("V", t, "red_first", "load_error_missing_name", cell=OPUS, run=1)]
    return out


def split_record(rounds=3, tasks=TASKS, one_cost=0.02, per_set=None, version_cost=1.0):
    out = version_lines(version_cost)
    for t in tasks:
        for k, r in ((1, 1), (2, 1), (3, 2), (4, 2)):
            out += coding(t, "one_writer", k, 1, f"{OPUS}#{r}", one_cost)
    for n in range(1, rounds + 1):
        for t in tasks:
            out += split_set(t, n, **((per_set or {}).get((t, n)) or {}))
    return out


# -- the version check ---------------------------------------------------------------------------------------------

def test_version_check_is_valid_inside_the_band_not_valid_outside_and_pending_without_a_run():
    code = code_record(t_cost=1.0)
    vc = sa.version_check(version_lines(1.25), code)
    assert vc["word"] == sa.VALID and vc["tasks"]["code-01"]["low"] == pytest.approx(0.75)
    assert sa.version_check(version_lines(1.26), code)["word"] == sa.NOT_VALID
    assert sa.version_check(version_lines(0.74), code)["word"] == sa.NOT_VALID
    assert sa.version_check(version_lines(1.0)[:2], code)["word"] == sa.PENDING
    assert sa.version_check([], code)["tasks"]["code-05"]["word"] == sa.PENDING
    # the band of the rules, typed from the rules file: 0.75 to 1.25 times the stored mean
    assert sa.VERSION_BAND == (0.75, 1.25) and sa.VERSION_TASKS == ("code-01", "code-05")


# -- wrong rejections ----------------------------------------------------------------------------------------------

def test_wr_fit_counts_fit_suites_and_wr_all_adds_an_unfit_suite_against_every_correct_copy():
    code = code_record(unfit={("code-01", 2)}, fails={("code-01", 1, 1)})
    an = sa.analyse(split_record(), code)
    w = an["verdict"]["wr_one"]
    # fit suites: 11 suites x 2 correct copies = 22 pairs, 1 wrongly rejected; the unfit suite adds its 2 copies
    assert (w["fit"]["k"], w["fit"]["n"]) == (1, 22)
    assert (w["all"]["k"], w["all"]["n"]) == (3, 24)
    assert (w["catch"]["k"], w["catch"]["n"]) == (11, 11) and w["catch"]["too_few"] is False
    spl = sa.analyse(split_record(per_set={("code-02", 1): {"fit": False},
                                           ("code-03", 2): {"cross": {1: "fail"}}}), code)["verdict"]["wr_split"]
    assert (spl["fit"]["k"], spl["fit"]["n"]) == (1, 34) and (spl["all"]["k"], spl["all"]["n"]) == (3, 36)


# -- the rules -----------------------------------------------------------------------------------------------------

def arm(share=1.0, escaped=0, finished=10, k=1.0):
    return {"share": share, "escaped_share": escaped / finished if finished else None, "K": k}


def wrs(fit_k=0, fit_n=20, all_k=None, all_n=None):
    all_k = fit_k if all_k is None else all_k
    all_n = fit_n if all_n is None else all_n
    return {"fit": sa.rate(fit_k, fit_n), "all": sa.rate(all_k, all_n), "catch": sa.rate(0, 0)}


ONE_W = wrs(12, 161, 27, 176)        # the one writer's stored figures (rules: 12 of 161, 27 of 176)


def test_rule_1_drops_the_split_when_it_is_worse_on_quality():
    rule = sa.apply_rules
    assert rule(arm(1.0), arm(0.89, k=0.5), ONE_W, wrs(), 3)["verdict"] == sa.DROP
    assert rule(arm(1.0), arm(0.90, k=0.5), ONE_W, wrs(), 3)["verdict"] == sa.REPLACE      # exactly 10 points: not more
    assert rule(arm(), arm(escaped=2, finished=19, k=0.5), ONE_W, wrs(), 3)["rule"] == 1    # 2 of 19 > 1 in 10
    assert rule(arm(), arm(escaped=1, finished=10, k=0.5), ONE_W, wrs(), 3)["rule"] == 2
    assert rule(arm(), arm(k=0.5), ONE_W, wrs(0, 20, 37, 180), 3)["rule"] == 1               # 20.6% > 15.3% + 5
    assert rule(arm(), arm(k=0.5), ONE_W, wrs(3, 20), 3)["rule"] == 1                        # 15% on 20 pairs
    assert rule(arm(), arm(k=1.0), ONE_W, wrs(2, 9, 0, 20), 3)["rule"] == 3                  # 22% on 9: too few


def test_rule_2_replaces_at_a_25_percent_saving_with_wr_fit_at_most_10_percent_on_10_pairs():
    rule = sa.apply_rules
    assert rule(arm(k=1.0), arm(k=0.75), ONE_W, wrs(1, 10), 3)["verdict"] == sa.REPLACE
    assert rule(arm(k=1.0), arm(k=0.76), ONE_W, wrs(1, 10), 3)["verdict"] == sa.TRIAL
    assert rule(arm(k=1.0), arm(k=0.5), ONE_W, wrs(0, 9), 3)["verdict"] == sa.TRIAL


def test_rule_3_keeps_the_split_as_a_trial_by_cost_or_by_quality_at_most_twice_the_cost():
    rule = sa.apply_rules
    assert rule(arm(k=1.0), arm(k=1.25), ONE_W, wrs(), 3)["verdict"] == sa.TRIAL
    better = wrs(0, 20, 10, 100)                                                              # 10.0%: 5.3 points below
    assert rule(arm(k=1.0), arm(k=2.0), ONE_W, better, 3)["verdict"] == sa.TRIAL
    assert rule(arm(k=1.0), arm(k=2.01), ONE_W, better, 3)["verdict"] == sa.DROP
    assert rule(arm(k=1.0), arm(k=2.0), ONE_W, wrs(0, 20, 11, 100), 3)["verdict"] == sa.DROP   # 11%: not 5 below


def test_rule_4_drops_otherwise_and_no_correct_split_run_has_no_cost():
    rule = sa.apply_rules
    same = wrs(0, 20, 27, 176)                                   # WR-all as the one writer's: no quality branch
    out = rule(arm(k=1.0), arm(k=1.3), ONE_W, same, 3)
    assert (out["verdict"], out["rule"]) == (sa.DROP, 4)
    assert rule(arm(k=1.0), arm(k=1.3), ONE_W, wrs(), 3)["verdict"] == sa.TRIAL      # 0%: the quality branch
    assert rule(arm(share=0.0, k=None), arm(share=0.0, k=None), ONE_W, same, 3)["verdict"] == sa.DROP


def test_rule_0_caps_the_result_at_trial_with_fewer_than_three_rounds():
    out = sa.apply_rules(arm(k=1.0), arm(k=0.5), ONE_W, wrs(0, 20), 2)
    assert (out["verdict"], out["capped_by_rule0"], out["rule0_applies"]) == (sa.TRIAL, True, True)
    assert sa.apply_rules(arm(k=1.0), arm(k=1.3), ONE_W, wrs(0, 20, 27, 176), 2)["verdict"] == sa.DROP


def test_a_k_ratio_between_1_9_and_2_1_is_reported_at_the_edge():
    assert sa.apply_rules(arm(k=1.0), arm(k=1.9), ONE_W, wrs(), 3)["edge"] is True
    assert sa.apply_rules(arm(k=1.0), arm(k=2.1), ONE_W, wrs(), 3)["edge"] is True
    assert sa.apply_rules(arm(k=1.0), arm(k=1.89), ONE_W, wrs(), 3)["edge"] is False
    text = sa.render(sa.analyse(split_record(per_set={(t, n): {"s": 1.72} for t in TASKS for n in (1, 2, 3)}),
                                code_record()))
    assert sa.EDGE_TEXT in text


# -- measures from the records ---------------------------------------------------------------------------------------

def test_k_charges_every_coding_run_the_cost_of_the_suite_it_used():
    an = sa.analyse(split_record(), code_record(t_cost=1.0))
    v = an["verdict"]
    assert v["one"]["runs"] == 24 and v["one"]["K"] == pytest.approx(1.0 + 0.02)
    assert v["split"]["runs"] == 18 and v["split"]["K"] == pytest.approx(0.2 + 0.1 + 0.2 + 0.02)
    assert (an["status"], v["verdict"], v["rule"], v["rounds_made"]) == ("DECIDED", sa.REPLACE, 2, 3)


def test_a_set_is_read_from_its_last_step_s_start_and_a_cut_set_costs_only_the_spend():
    lines = split_record()
    cut = split_set("code-01", 1, s=5.0, u=5.0)[:5]                 # S and U of a cut incarnation, no R
    i = lines.index(next(x for x in lines if x.get("step") == "S" and x.get("task") == "code-01"))
    lines = lines[:i] + cut + lines[i:]
    an = sa.analyse(lines, code_record())
    s = an["state"]["sets"][("code-01", 1)]
    assert (s["S"], s["U"], s["cut_cost_set"]) == (pytest.approx(0.2), pytest.approx(0.1), pytest.approx(10.0))
    assert an["spend"]["cut"] == pytest.approx(10.0)
    assert an["spend"]["total"] == pytest.approx(sa.spend_total(split_record()) + 10.0)


def test_correct_escaped_and_wrong_rejections_inside_a_run_are_counted_per_arm():
    per = {("code-01", 1): {"checks": ("fail", "pass"), "hiddens": ("pass", "pass")},
           ("code-02", 1): {"checks": ("pass",), "hiddens": ("fail",)},
           ("code-03", 1): {"checks": ("locked_changed", "pass"), "hiddens": ("pass", "pass")}}
    v = sa.analyse(split_record(per_set=per), code_record())["verdict"]["split"]
    assert (v["correct"], v["runs"], v["correct_first"]) == (17, 18, 17)
    assert (v["finished"], v["escaped"], v["inside_wrong"]) == (18, 1, 1)


def test_rounds_made_count_rounds_ended_on_all_six_tasks():
    lines = [x for x in split_record(rounds=3) if not (x.get("task") == "code-06" and x.get("round") == 3
                                                       and x.get("arm") == "split")]
    an = sa.analyse(lines, code_record())
    assert an["verdict"]["rounds_made"] == 2 and an["status"] == "DECIDED"
    v = sa.verdict_of(an["state"], TASKS)
    assert v["rule0_applies"] is True and v["verdict"] == sa.TRIAL and v["capped_by_rule0"] is True


def test_one_task_that_carries_the_verdict_is_named():
    per = {("code-05", n): {"s": 3.0} for n in (1, 2, 3)}
    an = sa.analyse(split_record(per_set=per), code_record())
    assert an["verdict"]["verdict"] == sa.TRIAL and an["carries"] == ["code-05"]
    assert "one task carries the verdict: code-05" in sa.render(an)


def test_cold_and_fresh_resumes_overlaps_and_reviews_are_reported():
    per = {("code-02", 1): {"resume": "cold", "gap": 412.0}, ("code-04", 2): {"resume": "fresh", "gap": None},
           ("code-01", 1): {"unit_changed": 0}}
    lines = split_record(per_set=per)
    lines[0]["agy_overlap"] = True
    an = sa.analyse(lines, code_record())
    assert an["deviations"] == [("code-02", 1, "cold", 412.0), ("code-04", 2, "fresh", None)]
    assert an["overlap"]["processes"] == 1
    assert an["review"] == {"sets": 18, "changed": 17, "invalid": 0, "resume_failed": 0}
    text = sa.render(an)
    assert "code-02 round 1 cold gap 412 s" in text and "overlapped an Antigravity unit: 1 of" in text


def test_a_failed_resume_is_no_built_set_and_an_invalid_review_that_ran_is_counted():
    lines = split_record()
    i = lines.index(next(x for x in lines if x.get("step") == "S" and x.get("task") == "code-01"))
    failed = split_set("code-01", 1)[:6]                            # S, U and an R whose resume never ran
    failed[5].update(valid=False, reason="json_parse", resume="failed", cost_usd=0.0, unit_changed=None)
    lines = lines[:i] + failed + lines[i:]
    j = next(k for k, x in enumerate(lines) if x.get("step") == "R" and x.get("task") == "code-02")
    lines[j].update(valid=False, reason="refusal")                  # a review that ran and was refused
    an = sa.analyse(lines, code_record())
    assert an["review"] == {"sets": 18, "changed": 18, "invalid": 1, "resume_failed": 1}
    assert an["state"]["sets"][("code-01", 1)]["built"] is True and an["spend"]["cut"] == pytest.approx(0.3)
    assert "invalid (stored as the one review, no retry) in 1; failed resumes (set made again from S): 1" in \
        sa.render(an)
    # the failed resume as the final incarnation: no built set, so no fit is pending for it, and no deviation
    last = split_record(rounds=1, tasks=("code-01",))
    k = next(k for k, x in enumerate(last) if x.get("step") == "R")
    last[k].update(valid=False, reason="json_parse", resume="failed")
    last = [x for x in last[:k + 1]]
    s = sa.build(last, code_record())["sets"][("code-01", 1)]
    assert (s["built"], s["state"]) == (False, "pending")
    an = sa.analyse(last, code_record())
    assert an["pending"]["fit"] == [] and an["deviations"] == []


def test_the_projection_uses_measured_means_and_scales_the_registered_estimates():
    p = sa.step_projection([])
    assert p["code-03"] == {"V": 2.735, "S": 2.735, "U": 0.793, "R": 0.512, "C": 0.011}
    lines = [m("S", "code-01", 1.688, arm="split", round=1), m("R", "code-01", 0.4, arm="split", round=1),
             m("R", "code-01", 0.2, attempt=2, arm="split", round=1)]
    p = sa.step_projection(lines)
    assert p["code-01"]["S"] == pytest.approx(1.688) and p["code-02"]["S"] == pytest.approx(0.848 * 2)
    assert p["code-01"]["R"] == pytest.approx(0.6) and p["code-05"]["U"] == pytest.approx(0.219)
    # the rules' sums, typed here: one split set over the six tasks $14.561, S $7.242
    assert sum(sum(sa.PREREG_ESTIMATES[t].values()) for t in TASKS) == pytest.approx(14.561)
    assert sum(sa.PREREG_ESTIMATES[t]["S"] for t in TASKS) == pytest.approx(7.242)
    assert sa.STOP_USD == pytest.approx(93.50)


# -- the command line -------------------------------------------------------------------------------------------------

def run_cli(tmp_path, split_lines, code_lines, *extra):
    sp, cp = tmp_path / "split.jsonl", tmp_path / "code.jsonl"
    sp.write_text("".join(json.dumps(x) + "\n" for x in split_lines))
    cp.write_text("".join(json.dumps(x) + "\n" for x in code_lines))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sa.main(["--results", str(sp), "--code-results", str(cp), *extra])
    return code, out.getvalue(), err.getvalue()


def test_the_command_line_exits_0_when_decided_3_while_pending_and_2_on_a_bad_record(tmp_path):
    code, out, _ = run_cli(tmp_path, split_record(), code_record())
    assert code == 0 and "Verdict: REPLACE (rule 2)" in out and "Status: DECIDED" in out
    code, out, _ = run_cli(tmp_path, split_record()[:-3], code_record())
    assert code == 3 and "Verdict: PENDING" in out and "Pending:" in out
    code, out, _ = run_cli(tmp_path, version_lines(2.0), code_record())
    assert code == 3 and "Version check: not valid" in out
    code, _, err = run_cli(tmp_path, [{"kind": "other"}], code_record())
    assert code == 2 and "error" in err
    code, out, _ = run_cli(tmp_path, split_record(), code_record(), "--json")
    assert code == 0 and json.loads(out)["verdict"]["verdict"] == sa.REPLACE


def test_the_one_writer_figures_and_the_sonnet_reference_come_from_the_record_of_2026_11_14():
    code = code_record(unfit={("code-03", 1)})
    for t in TASKS:
        code += [m("T", t, 0.5, cell=SONNET, run=r) for r in (1, 2)]
        for r in (1, 2):
            code += [c("T", t, "red_first", "fail", cell=SONNET, run=r, suite=f"{SONNET}#{r}"),
                     c("fit", t, "fit_start", "fail", cell=SONNET, run=r, suite=f"{SONNET}#{r}")]
            code += [c("fit", t, "fit_reference", "pass", try_=k, cell=SONNET, run=r, suite=f"{SONNET}#{r}")
                     for k in (1, 2)]
            code += [c("cross", t, "cross", "pass" if n < 3 else "fail", cell=HAIKU, arm="A", run=n,
                       suite=f"{SONNET}#{r}") for n in (1, 2, 3)]
        code.append(c("fit", t, "given", "pass", cell=SONNET, run=1, suite=f"{SONNET}#1"))
        for n in (1, 2, 3, 4):
            code += [m("C", t, 0.03, cell=HAIKU, arm="B", run=n), c("C", t, "given", "pass", cell=HAIKU, arm="B", run=n),
                     c("C", t, "hidden", "pass", cell=HAIKU, arm="B", run=n)]
    an = sa.analyse(split_record(), code)
    ref = an["reference"]
    assert (ref["suites"], ref["fit"], ref["coding_runs"], ref["coding_correct"]) == (12, 12, 24, 24)
    assert (ref["wr_all"]["k"], ref["wr_all"]["n"]) == (0, 24)
    w = an["verdict"]["wr_one"]
    assert (w["fit"]["n"], w["all"]["k"], w["all"]["n"]) == (22, 2, 24)
    assert an["state"]["one_suites"][("code-03", 1)]["cost"] == pytest.approx(1.0)
