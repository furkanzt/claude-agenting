"""Tests for evals/probes/recheck.py (the runner of the balanced re-check) and evals/probes/recheck_analysis.py
(its rule and drift report); rule set: evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md.

Every test works in a temporary evals directory that holds a copy of the real cells.json and rows.json, synthetic
tasks and a harness.json whose `claude` is tests/fixtures/fake_claude.py. No test makes a model call or reads
evals/private; the real evals/results is only read by the one test that checks the real wiring.
"""

import contextlib
import io
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
FAKE = Path(__file__).resolve().parent / "fixtures" / "fake_claude.py"
sys.path.insert(0, str(EVALS))
sys.path.insert(0, str(EVALS / "probes"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import code_bench as cb  # noqa: E402
import evalkit as ev  # noqa: E402
import recheck as rc  # noqa: E402
import recheck_analysis as ra  # noqa: E402
import test_evalkit as te  # noqa: E402

B = "sonnet-5-5@medium"          # the baseline of the `classify` row
L, M = "opus-5-5@low", "opus-5-5@medium"
NB = "sonnet-5-5@low"            # the baseline of the `cleanup` row
JB = "sonnet-5-5@high"           # the baseline of `adversarial-verify`
SCREEN = ("t-s1", "t-s2")        # two screening tasks of the `classify` row
CONF = ("t-c1", "t-c2")          # two confirmation tasks
JUDGMENT = '===ANSWER===\n{"score": 0.9, "points": 2}\n===END==='


def write(path, text):
    te.write(path, text)


class RecheckCase(unittest.TestCase):
    """An evals folder with the real cells and rows, a few synthetic tasks and the fake claude."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "evals"
        self.root.mkdir()
        self.log = self.tmp / "calls.jsonl"
        h = te.harness(f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE))}")
        h["judge"]["cell"] = "fable-5-1@high"
        write(self.root / "harness.json", json.dumps(h))
        for name in ("cells.json", "rows.json"):
            shutil.copy(EVALS / name, self.root / name)
        for tid in SCREEN:
            self.make_task(tid, "classify")
        for tid in CONF:
            self.make_task(tid, "classify", phase="confirmation")
        self.make_task("t-n1", "cleanup")
        self.make_task("t-j1", "adversarial-verify", grading="judge")
        self._ctx = None

    def tearDown(self):
        self._tmp.cleanup()

    # -- fixtures -----------------------------------------------------------

    def make_task(self, tid, row, phase="screening", grading="code"):
        d = self.root / "private" / "tasks" / tid
        write(d / "task.json", json.dumps({
            "id": tid, "row": row, "phase": phase, "title": f"Task {tid}", "delivery": "files",
            "pass_threshold": 0.7, "pass_rule": "score >= 0.7",
            "grading": {"type": grading, "rubric": "rubric.md" if grading == "judge" else None}}))
        write(d / "prompt.md", f"Do task {tid} using data.txt.\n===ANSWER===\n===END===\n")
        write(d / "material" / "data.txt", "forty two\n")
        write(d / "truth.json", json.dumps({"answer": 42}))
        write(d / "grader.py", te.GRADER_JUDGE if grading == "judge" else te.GRADER_CODE)
        if grading == "judge":
            write(d / "rubric.md", "Key points: A, B.\n")
            write(d / "fixtures" / "judgment_perfect.json", '{"score": 1.0}')
            write(d / "fixtures" / "judgment_flawed_a.json", '{"score": 0.2}')
        else:
            write(d / "fixtures" / "perfect.txt", "42")
            write(d / "fixtures" / "flawed_a.txt", "41")

    @property
    def ctx(self):
        if self._ctx is None:
            self._ctx = rc.make_ctx(self.root)
        return self._ctx

    def tasks(self):
        return ev.load_tasks(self.ctx)

    def stored_ctx(self):
        return ev.Ctx(self.root)

    def seed(self, task, cell, repeat, cost=1.0, ms=100_000, passed=True, stored=False, **extra):
        """One valid run line (and its score) in the round, or with stored=True under the stored harness version."""
        ctx = self.stored_ctx() if stored else self.ctx
        t = ev.load_tasks(ctx)[task]
        rid = ev.run_id_for(ctx, t, cell, repeat)
        line = {"run_id": rid, "harness_version": ctx.harness["harness_version"], "task_id": task,
                "task_hash": t["task_hash"], "cell_id": cell, "repeat": repeat, "valid": True,
                "model_id_expected": ctx.model_id(cell), "model_id_observed": ctx.model_id(cell),
                "cost_usd": cost, "duration_ms": ms, "cli_version": "9.9.9 (Fake)"}
        line.update(extra)
        ev.append_jsonl(ctx.runs_path, line)
        if t["grading_type"] == "code" and passed is not None:
            ev.append_jsonl(ctx.scores_path, ev.score_line(
                rid, ev.grader_prefix(ctx, t), {"score": 1.0 if passed else 0.0, "passed": passed, "details": {}}))
        return rid

    def seed_cell(self, tasks, cell, cost=1.0, ms=100_000, passes=(True, True, True), **kw):
        """3 repeats of every task. `cost` and `ms` are numbers, or {task: [per repeat]}; `passes` is per repeat."""
        for task in tasks:
            for rep in (1, 2, 3):
                c = cost[task][rep - 1] if isinstance(cost, dict) else cost
                m = ms[task][rep - 1] if isinstance(ms, dict) else ms
                self.seed(task, cell, rep, cost=c, ms=m, passed=passes[rep - 1], **kw)

    def baseline(self, **kw):
        self.seed_cell(SCREEN, B, **kw)

    def confirm(self, cell, passes=(True, True, True)):
        self.seed_cell(CONF, cell, passes=passes, cost=0.5, ms=50_000)

    def analyze(self, row="classify"):
        return ra.analyze_row(self.ctx, self.tasks(), row)

    def cand(self, res, cell):
        return next(c for c in res["candidates"] if c["cell"] == cell)

    def run_cli(self, *args, **env):
        out, err = io.StringIO(), io.StringIO()
        e = {"AGENTING_EVALS_DIR": str(self.root), "FAKE_CLAUDE_LOG": str(self.log)}
        e.update({k: str(v) for k, v in env.items()})
        with mock.patch.dict(os.environ, e), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rc.main([*args, "--evals-dir", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def plan_json(self, *args):
        code, out, err = self.run_cli("plan", "--json", *args)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def runs(self):
        return ev.read_jsonl(self.root / "results" / "runs.jsonl")

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []


# -- the owner's exceptions --------------------------------------------------

class OwnerException(RecheckCase):
    """M is dearer than rule 2 allows; the owner takes it anyway once it is confirmed (prereg deviation of 2026-12-17)."""

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(rc.OWNER_EXCEPTIONS, {"classify": M}, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def screened(self, base_passes=(True, True, True), m_passes=(True, True, True)):
        self.baseline(passes=base_passes)
        self.seed_cell(SCREEN, L, cost=2.0)
        self.seed_cell(SCREEN, M, cost=1.5, passes=m_passes)

    def test_an_owner_exception_needs_its_confirmation_runs_and_then_moves(self):
        self.screened()
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"], res["rule"]), ("NEEDS_CONFIRMATION", M, "owner"))
        self.assertEqual(ra.confirmation_target(self.ctx, "classify"), M)
        self.confirm(M)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"], res["rule"]), ("MOVE_TO", M, "owner"))
        self.assertIn("the rule alone says KEEP", " ".join(res["notes"]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ra.print_row(res)
        self.assertIn(f"MOVE_TO {M} (owner exception)", out.getvalue())

    def test_an_owner_exception_also_holds_when_the_fresh_baseline_fails(self):
        self.screened(base_passes=(True, True, False))
        self.confirm(M)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("MOVE_TO", M))
        self.assertIn("the rule alone says BASELINE_FAILS", " ".join(res["notes"]))

    def test_one_failed_run_ends_an_owner_exception(self):
        self.screened()
        self.confirm(M, passes=(True, False, True))
        self.assertEqual((self.analyze()["recommendation"], self.analyze()["rule"]), ("KEEP", None))

    def test_a_failed_screening_run_gives_no_owner_exception(self):
        self.screened(m_passes=(True, True, False))
        self.confirm(M)
        self.assertEqual(self.analyze()["recommendation"], "KEEP")
        self.assertIsNone(ra.confirmation_target(self.ctx, "classify"))


class OwnerExceptionRows(unittest.TestCase):
    def test_the_owners_exceptions_are_the_two_rows_of_the_deviation(self):
        self.assertEqual(rc.OWNER_EXCEPTIONS, {"design-decision": "opus-5-5@medium", "review": "opus-5-5@medium"})


# -- the plan ----------------------------------------------------------------

class PlanScope(RecheckCase):
    def test_a_bare_plan_lists_only_the_cells_the_pre_registration_names(self):
        p = self.plan_json()
        self.assertEqual([r["row"] for r in p["rows"]], list(rc.PLAN))
        for r in p["rows"]:
            self.assertLessEqual(set(r["cells"]), set(rc.row_cells(r["row"])), r["row"])
        classify = next(r for r in p["rows"] if r["row"] == "classify")
        self.assertEqual(classify["cells"], {B: 6, L: 6, M: 6})        # 2 screening tasks x 3 repeats, nothing else
        grid = {g["cell"] for g in self.ctx.row("classify")["grid"]}
        self.assertGreater(len(grid), 3)                                # the grid is bigger; the plan is not

    def test_screening_plans_no_confirmation_task(self):
        p = self.plan_json("--rows", "classify")
        self.assertEqual(p["rows"][0]["runs"], 18)               # 2 screening tasks, not the 2 confirmation tasks

    def test_a_row_without_tasks_plans_nothing_and_says_why(self):
        p = self.plan_json("--rows", "review")
        self.assertEqual((p["rows"][0]["runs"], p["rows"][0]["note"]),
                         (0, "no screening tasks yet (build and register them first)"))

    def test_an_unknown_row_or_one_outside_the_pre_registration_is_refused(self):
        code, _, err = self.run_cli("plan", "--rows", "scan")
        self.assertEqual(code, 2)
        self.assertIn("unknown row: scan", err)

    def test_a_baseline_that_differs_from_the_pre_registration_is_refused(self):
        rows = json.loads((self.root / "rows.json").read_text())
        next(r for r in rows["rows"] if r["id"] == "classify")["baseline"] = "sonnet-5-5@high"
        write(self.root / "rows.json", json.dumps(rows))
        code, _, err = self.run_cli("plan", "--rows", "classify")
        self.assertEqual(code, 2)
        self.assertIn("differs from the pre-registered sonnet-5-5@medium and is none of its candidates", err)

    def test_a_row_the_round_already_moved_still_measures_against_the_pre_registered_baseline(self):
        rows = json.loads((self.root / "rows.json").read_text())
        next(r for r in rows["rows"] if r["id"] == "classify")["baseline"] = M
        write(self.root / "rows.json", json.dumps(rows))
        self.assertEqual(self.plan_json("--rows", "classify")["rows"][0]["cells"][B], 6)
        self.assertEqual(self.analyze("classify")["baseline"], B)

    def test_a_row_a_later_round_moved_to_a_newer_model_still_measures_against_the_pre_registered_baseline(self):
        rows = json.loads((self.root / "rows.json").read_text())
        next(r for r in rows["rows"] if r["id"] == "classify")["baseline"] = "sonnet-5-6@medium"
        write(self.root / "rows.json", json.dumps(rows))
        self.assertEqual(self.plan_json("--rows", "classify")["rows"][0]["cells"][B], 6)
        self.assertEqual(self.analyze("classify")["baseline"], B)

    def test_a_pre_registered_cell_missing_from_the_grid_is_refused(self):
        rows = json.loads((self.root / "rows.json").read_text())
        row = next(r for r in rows["rows"] if r["id"] == "cleanup")
        row["grid"] = [g for g in row["grid"] if g["cell"] != M]
        write(self.root / "rows.json", json.dumps(rows))
        code, _, err = self.run_cli("plan", "--rows", "cleanup")
        self.assertEqual(code, 2)
        self.assertIn(f"{M} are not in its rows.json grid", err)

    def test_the_real_rows_json_carries_every_pre_registered_cell_and_baseline(self):
        ctx = rc.make_ctx(EVALS)
        self.assertEqual(rc.selected_rows(ctx, None), list(rc.PLAN))
        review = ctx.row("review")
        self.assertEqual((review["tier"], rc.PLAN["review"][0]), ("silent_damage", JB))
        self.assertEqual([g["cell"] for g in review["grid"]][:3], [JB, L, M])

    def test_the_real_rows_json_baselines_equal_the_balanced_column_of_modes_md(self):
        text = (ROOT / "skills" / "agenting" / "reference" / "modes.md").read_text(encoding="utf-8")
        label = {"scan": "List / count", "cleanup": "Mechanical cleanup", "read-report": "Read code/prose, report",
                 "classify": "Prose→rules, classify, judge", "synthesize": "Synthesize across many files",
                 "dont-guess": "Decide under BELİRSİZ", "adversarial-verify": "Adversarial verify/refute",
                 "design-decision": "Architecture or approach decision", "review": "Review a build"}
        runs = {"haiku": "haiku-5-5", "sonnet": "sonnet-5-6", "opus": "opus-5-6"}      # the aliases, Claude Code 2.1.354
        table = {}
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 5 and cells[0] in label.values():
                table[cells[0]] = cells[3]
        rows = {r["id"]: r for r in json.loads((EVALS / "rows.json").read_text(encoding="utf-8"))["rows"]}
        for rid, name in label.items():
            m = re.fullmatch(r"`(\w+)`/`(\w+)`(?:–`(\w+)`)?", table[name])
            self.assertEqual(rows[rid]["baseline"], f"{runs[m.group(1)]}@{m.group(2)}", rid)
            if m.group(3):
                self.assertEqual(rows[f"hard-{rid}"]["baseline"], f"{runs[m.group(1)]}@{m.group(3)}", rid)


class RoundIsolation(RecheckCase):
    def test_the_round_has_its_own_harness_version_and_run_ids(self):
        self.assertEqual(self.ctx.harness["harness_version"], rc.ROUND)
        self.assertEqual(self.stored_ctx().harness["harness_version"], 1)
        t = self.tasks()["t-s1"]
        self.assertNotEqual(ev.run_id_for(self.ctx, t, B, 1), ev.run_id_for(self.stored_ctx(), t, B, 1))

    def test_stored_runs_are_never_reused_the_plan_still_lists_every_run(self):
        self.seed_cell(SCREEN, B, stored=True)
        p = self.plan_json("--rows", "classify")
        self.assertEqual(p["rows"][0]["cells"][B], 6)

    def test_a_run_writes_round_lines_that_evalkits_own_plan_does_not_see(self):
        code, out, err = self.run_cli("run", "--rows", "cleanup", "--repeats", "1", "--max-usd", "5", "--jobs", "1")
        self.assertEqual(code, 0, out + err)
        lines = self.runs()
        self.assertEqual(len(lines), 3)                                  # baseline + 2 candidates, 1 task, 1 repeat
        self.assertEqual({r["harness_version"] for r in lines}, {rc.ROUND})
        self.assertEqual({r["cell_id"] for r in lines}, set(rc.row_cells("cleanup")))
        self.assertEqual({c["model"] for c in self.calls()}, {self.ctx.model_id(c) for c in rc.row_cells("cleanup")})
        stored = ev.make_plan(self.stored_ctx(), self.tasks(), rc.ev_args("cleanup", rc.row_cells("cleanup"), "screening", 1))[0]
        self.assertEqual(len(stored), 3)                                 # version 1 sees none of them
        again = self.plan_json("--rows", "cleanup", "--repeats", "1")
        self.assertEqual(again["rows"][0]["runs"], 0)                    # the round does

    def test_the_analysis_reads_round_runs_only(self):
        self.seed_cell(SCREEN, B, cost=1.0, stored=True)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "INSUFFICIENT_DATA")
        self.assertEqual(res["baseline_stats"]["runs"], 0)


# -- the spend ledger and the stop line --------------------------------------

class Ledger(RecheckCase):
    def test_the_ledger_sums_every_instrument_of_the_round_and_nothing_older(self):
        self.seed("t-s1", B, 1, cost=2.0)
        self.seed("t-s1", B, 2, cost=1.0, stored=True)                                  # an old round: not counted
        rid = self.seed("t-j1", JB, 1, cost=3.0)
        ev.append_jsonl(self.ctx.scores_path, ev.score_line(rid, "judge:x:y:0", {"score": 1.0, "passed": True, "details": {}},
                                                            {"judge_cost_usd": 0.5}))
        ev.append_jsonl(self.ctx.scores_path, ev.score_line("someone-elses-run", "judge:x:y:0",
                                                            {"score": 1.0, "passed": True, "details": {}},
                                                            {"judge_cost_usd": 40.0}))
        ev.append_jsonl(rc.ledger_path(self.ctx), {"round": rc.ROUND, "kind": "judge_unrecorded", "usd": 0.25})
        ev.append_jsonl(rc.ledger_path(self.ctx), {"round": "older", "kind": "judge_unrecorded", "usd": 9.0})
        code = self.root / "results" / "code-runs.jsonl"
        ev.append_jsonl(code, {"kind": "model", "cost_usd": 4.0, cb.ROUND_KEY: rc.ROUND, "ts": "2026-12-17T10:00:00Z"})
        ev.append_jsonl(code, {"kind": "model", "cost_usd": 8.0, "ts": "2026-11-14T10:00:00Z"})          # the plain plan
        ev.append_jsonl(code, {"kind": "model", "cost_usd": 8.0, cb.ROUND_KEY: "other", "ts": "2026-12-17T10:00:00Z"})
        ev.append_jsonl(code, {"kind": "check", "cost_usd": 8.0, cb.ROUND_KEY: rc.ROUND, "ts": "2026-12-17T10:00:00Z"})
        ux = self.root / "private" / "ux" / "rounds" / rc.ROUND / "attempts.jsonl"
        ev.append_jsonl(ux, {"cost_usd": 1.5, "ts": "2026-12-18T10:00:00Z"})
        ev.append_jsonl(self.root / "private" / "ux" / "attempts.jsonl", {"cost_usd": 7.0, "ts": "2026-11-13T10:00:00Z"})
        led = rc.ledger(self.ctx)
        self.assertAlmostEqual(led["runs"], 5.0)
        self.assertAlmostEqual(led["judge"], 0.5)
        self.assertAlmostEqual(led["judge_unrecorded"], 0.25)
        self.assertAlmostEqual(led["code_bench"], 4.0)
        self.assertAlmostEqual(led["ux_blind"], 1.5)
        self.assertAlmostEqual(led["total"], 11.25)
        self.assertEqual(led["stray_code_lines"], 1)              # the model line of another round after the start

    def test_the_ledger_reads_the_round_key_code_bench_writes(self):
        # The key the ledger counts by is code_bench's own, so a rename there cannot silently zero the spend.
        self.assertEqual(cb.ROUND_KEY, "round_tag")
        code = self.root / "results" / "code-runs.jsonl"
        ev.append_jsonl(code, {"kind": "model", "cost_usd": 4.0, cb.ROUND_KEY: rc.ROUND, "ts": "2026-12-17T10:00:00Z"})
        ev.append_jsonl(code, {"kind": "model", "cost_usd": 9.0, "round": rc.ROUND, "ts": "2026-12-17T10:00:00Z"})
        led = rc.ledger(self.ctx)
        self.assertAlmostEqual(led["code_bench"], 4.0)            # a line keyed "round" is not the bench's own
        self.assertEqual(led["stray_code_lines"], 1)

    def test_a_run_of_unknown_cost_is_charged_the_per_run_cap(self):
        self.seed("t-s1", B, 1, cost=None, cost_unknown=True)
        led = rc.ledger(self.ctx)
        self.assertEqual((led["runs"], led["unknown_runs"]), (1.0, 1))      # the test harness caps a run at $1

    def test_status_warns_about_a_code_bench_line_under_another_round_name(self):
        ev.append_jsonl(self.root / "results" / "code-runs.jsonl",
                        {"kind": "model", "cost_usd": 3.0, cb.ROUND_KEY: "typo", "ts": "2026-12-17T10:00:00Z"})
        code, out, _ = self.run_cli("status", "--rows", "classify")
        self.assertIn("WARNING: 1 code bench model line(s)", out)
        self.assertIn("spent $0.00", out)

    def test_status_prints_the_ledger_by_instrument(self):
        self.seed("t-s1", B, 1, cost=2.0)
        code, out, _ = self.run_cli("status", "--rows", "classify")
        self.assertEqual(code, 0)
        self.assertIn("spent $2.00 of stop line $243.50", out)
        self.assertIn("evalkit runs $2.00", out)


class StopLine(RecheckCase):
    def test_run_refuses_when_spent_plus_bound_passes_the_stop_line_and_starts_nothing(self):
        with mock.patch.object(rc, "STOP_LINE", 0.5):
            code, out, err = self.run_cli("run", "--rows", "cleanup", "--max-usd", "100")
        self.assertEqual(code, 2)
        self.assertIn("refused", err)
        self.assertIn("> stop line $0.50", err)
        self.assertEqual((self.runs(), self.calls()), ([], []))

    def test_the_refusal_counts_what_is_already_spent(self):
        for task in SCREEN:                       # stored costs of 0.01 give a small bound for the three cells
            for cell in (B, L, M):
                self.seed(task, cell, 1, cost=0.01, stored=True)
        small = self.plan_json("--rows", "classify")["bound_usd"]
        self.assertLess(small, 1.0)
        with mock.patch.object(rc, "STOP_LINE", 1.0):
            self.assertEqual(self.run_cli("run", "--rows", "classify", "--max-usd", "9", "--dry-run")[0], 0)
            self.seed("t-s1", B, 1, cost=0.97)    # the round has spent $0.97: now spent + bound > $1.00
            code, _, err = self.run_cli("run", "--rows", "classify", "--max-usd", "9")
        self.assertEqual(code, 2)
        self.assertIn("spent $0.97", err)

    def test_a_run_inside_the_stop_line_goes_ahead_and_prints_the_round_spend(self):
        code, out, err = self.run_cli("run", "--rows", "cleanup", "--repeats", "1", "--max-usd", "5", "--jobs", "1")
        self.assertEqual(code, 0, err)
        self.assertIn("round spend $0.03 of stop line $243.50", out)

    def test_judge_is_refused_the_same_way(self):
        self.seed_cell(("t-j1",), JB, passes=(None, None, None))
        with mock.patch.object(rc, "STOP_LINE", 0.5):
            code, _, err = self.run_cli("judge", "--rows", "adversarial-verify", "--max-usd", "100")
        self.assertEqual(code, 2)
        self.assertIn("judge refused", err)
        self.assertEqual(self.calls(), [])

    def test_money_commands_require_max_usd(self):
        for cmd in ("run", "judge"):
            code, _, err = self.run_cli(cmd, "--rows", "cleanup")
            self.assertEqual(code, 2)
            self.assertIn("--max-usd is required", err)
        self.assertEqual(self.calls(), [])

    def test_max_usd_stops_launching_runs(self):
        code, out, _ = self.run_cli("run", "--rows", "cleanup", "--max-usd", "0.5", "--jobs", "1",
                                    FAKE_CLAUDE_COST="0.3")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.runs()), 2)       # 0.3 then 0.6 >= 0.5: the third run never starts
        self.assertIn("skipped (budget)", out)

    def test_the_stop_line_also_stops_launching_when_max_usd_is_higher(self):
        for cell in rc.row_cells("cleanup"):          # stored costs make the bound small, so the run is allowed
            self.seed("t-n1", cell, 1, cost=0.01, stored=True)
        with mock.patch.object(rc, "STOP_LINE", 0.3):
            code, out, err = self.run_cli("run", "--rows", "cleanup", "--max-usd", "50", "--jobs", "1",
                                          FAKE_CLAUDE_COST="0.2")
        self.assertEqual(code, 0, err)
        fresh = [r for r in self.runs() if r["harness_version"] == rc.ROUND]
        self.assertEqual(len(fresh), 2)               # 0.2, then 0.4 >= 0.3: the stop line, not --max-usd, ends it

    def test_dry_run_is_a_plan_and_spends_nothing(self):
        code, out, _ = self.run_cli("run", "--rows", "cleanup", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("would run", out)
        self.assertEqual((self.runs(), self.calls()), ([], []))

    def test_the_bound_falls_back_to_the_dearest_sibling_then_the_cell_then_the_cap(self):
        history = ({("t-s1", B): 2.0, ("t-s1", M): 1.0, ("other", L): 0.4}, {L: 0.4})
        est = lambda task, cell: rc.estimate_run(self.ctx, history, "classify", task, cell)     # noqa: E731
        self.assertEqual(est("t-s1", B), (2.0, True))           # its own mean
        self.assertEqual(est("t-s1", L), (2.0, True))           # no (task, cell): the dearest sibling on that task
        self.assertEqual(est("t-s2", L), (0.4, True))           # no sibling: the cell's mean over all tasks
        self.assertEqual(est("t-s2", M), (1.0, False))          # nothing stored: the per-run cap, flagged unknown


class JudgeLedger(RecheckCase):
    def runs_for_judging(self):
        code, out, err = self.run_cli("run", "--rows", "adversarial-verify", "--repeats", "1", "--max-usd", "5",
                                      "--jobs", "1", FAKE_CLAUDE_COST="0.01")
        self.assertEqual(code, 0, out + err)

    def test_judge_passes_are_counted_from_their_score_lines(self):
        self.runs_for_judging()
        code, out, err = self.run_cli("judge", "--rows", "adversarial-verify", "--max-usd", "5", "--jobs", "1",
                                      FAKE_CLAUDE_ANSWER=JUDGMENT, FAKE_CLAUDE_COST="0.02")
        self.assertEqual(code, 0, out + err)
        led = rc.ledger(self.ctx)
        self.assertAlmostEqual(led["judge"], 6 * 0.02)          # 3 runs x 2 judge passes
        self.assertAlmostEqual(led["judge_unrecorded"], 0.0)
        self.assertEqual(ev.read_jsonl(rc.ledger_path(self.ctx)), [])

    def test_money_spent_on_a_judge_pass_that_stays_missing_goes_into_the_ledger_file(self):
        self.runs_for_judging()
        code, out, err = self.run_cli("judge", "--rows", "adversarial-verify", "--max-usd", "5", "--jobs", "1",
                                      FAKE_CLAUDE_COST="0.02")          # the default fake answer is no judgment
        self.assertEqual(code, 0, out + err)
        self.assertEqual([s for s in ev.read_jsonl(self.ctx.scores_path) if s["run_id"]
                          in {r["run_id"] for r in self.runs()} and "judge" in s["grader_id"]], [])
        lines = ev.read_jsonl(rc.ledger_path(self.ctx))
        self.assertEqual(len(lines), 1)
        self.assertEqual((lines[0]["round"], lines[0]["row"]), (rc.ROUND, "adversarial-verify"))
        self.assertAlmostEqual(lines[0]["usd"], 18 * 0.02)              # 6 passes x 3 attempts
        self.assertAlmostEqual(rc.ledger(self.ctx)["judge_unrecorded"], 18 * 0.02)


# -- the rule ----------------------------------------------------------------

class RuleBranches(RecheckCase):
    """Baseline: 1.00 per run and 100 s on both screening tasks, 3 repeats each."""

    def test_rule_a_ten_percent_cheaper_and_not_25_percent_slower(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.85, ms=110_000)
        self.confirm(L)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"], res["rule"]), ("MOVE_TO", L, "a"))
        c = self.cand(res, L)
        self.assertAlmostEqual(c["cost_ratio"], 0.85)
        self.assertAlmostEqual(c["time_ratio"], 1.10)

    def test_rule_a_boundaries_exactly_10_percent_cheaper_just_under_25_percent_slower(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.9, ms=124_900)
        self.seed_cell(SCREEN, M, cost=0.9, ms=125_000)           # exactly 25% slower: not "not 25% slower"
        self.confirm(L)
        res = self.analyze()
        self.assertEqual((self.cand(res, L)["rule"], self.cand(res, M)["rule"]), ("a", None))

    def test_rule_a_does_not_hold_when_the_saving_is_under_10_percent(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.91, ms=100_000)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "KEEP")
        self.assertIn("saves under 10%", self.cand(res, L)["reason"])

    def test_rule_a_does_not_hold_for_a_cheaper_cell_25_percent_slower(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.50, ms=130_000)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "KEEP")
        self.assertIn("25% slower or more", self.cand(res, L)["reason"])

    def test_rule_b_ten_percent_dearer_is_fine_when_25_percent_faster_on_every_task(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.1, ms=75_000)             # exactly +10% and exactly -25%
        self.confirm(L)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"], res["rule"]), ("MOVE_TO", L, "b"))
        self.assertTrue(self.cand(res, L)["every_task_faster"])

    def test_rule_b_does_not_hold_when_dearer_than_10_percent(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.11, ms=40_000)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "KEEP")
        self.assertIn("dearer than 10% more", self.cand(res, L)["reason"])

    def test_rule_b_needs_the_speed_gap_task_by_task_not_only_on_average(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.05, ms={"t-s1": [40_000] * 3, "t-s2": [105_000] * 3})   # mean -27.5%
        res = self.analyze()
        c = self.cand(res, L)
        self.assertAlmostEqual(c["time_ratio"], 0.725)
        self.assertFalse(c["every_task_faster"])
        self.assertEqual((res["recommendation"], c["rule"]), ("KEEP", None))
        self.assertIn("not on every screening task", c["reason"])

    def test_the_task_check_uses_each_tasks_median_not_one_slow_run(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.0, ms={"t-s1": [10_000, 10_000, 300_000], "t-s2": [10_000] * 3})
        self.confirm(L)
        res = self.analyze()
        c = self.cand(res, L)
        self.assertAlmostEqual(c["time_ratio"], 350 / 600, places=5)     # mean 58 s against 100 s
        self.assertEqual((res["recommendation"], c["rule"]), ("MOVE_TO", "b"))   # t-s1's mean is 107 s, its median 10 s

    def test_rule_b_does_not_hold_for_a_gap_of_just_under_25_percent(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.05, ms=75_100)
        res = self.analyze()
        self.assertEqual((res["recommendation"], self.cand(res, L)["rule"]), ("KEEP", None))

    def test_a_task_whose_median_only_equals_the_baselines_is_not_faster(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.0, ms={"t-s1": [100_000] * 3, "t-s2": [10_000] * 3})   # mean -45%
        res = self.analyze()
        c = self.cand(res, L)
        self.assertEqual((res["recommendation"], c["every_task_faster"], c["rule"]), ("KEEP", False, None))

    def test_both_rules_holding_is_named_a(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.8, ms=60_000)
        self.confirm(L)
        res = self.analyze()
        self.assertEqual(res["rule"], "a")
        self.assertIn("(b also holds)", self.cand(res, L)["reason"])

    def test_several_qualify_the_fastest_moves_in(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.85, ms=80_000)
        self.seed_cell(SCREEN, M, cost=0.60, ms=90_000)           # cheaper but slower than L
        for cell in (L, M):
            self.confirm(cell)
        self.assertEqual(self.analyze()["cell"], L)

    def test_a_tie_within_5_percent_of_time_goes_to_the_cheaper(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.85, ms=70_000)
        self.seed_cell(SCREEN, M, cost=0.60, ms=73_500)           # exactly 5% slower than L
        for cell in (L, M):
            self.confirm(cell)
        self.assertEqual(self.analyze()["cell"], M)
        self.seed_cell(SCREEN, "opus-5-5@high", cost=0.1, ms=1)   # a cell outside the pre-registration is ignored
        self.assertEqual(self.analyze()["cell"], M)

    def test_just_over_5_percent_slower_is_not_a_tie(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.85, ms=70_000)
        self.seed_cell(SCREEN, M, cost=0.60, ms=73_600)
        for cell in (L, M):
            self.confirm(cell)
        self.assertEqual(self.analyze()["cell"], L)

    def test_a_silent_damage_candidate_that_failed_one_screening_run_cannot_qualify(self):
        self.baseline()
        self.seed_cell(("t-s1",), L, cost=0.5, ms=50_000, passes=(True, False, True))
        self.seed_cell(("t-s2",), L, cost=0.5, ms=50_000)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "KEEP")
        self.assertEqual((self.cand(res, L)["meets_1"], self.cand(res, L)["fails"]), (False, 1))

    def test_nobody_qualifies_keeps_the_row(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.0, ms=100_000)
        self.seed_cell(SCREEN, M, cost=1.5, ms=60_000)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("KEEP", None))

    def test_a_failing_baseline_ends_the_row_and_names_the_cheapest_passing_cell(self):
        self.baseline(passes=(True, False, True))
        self.seed_cell(SCREEN, L, cost=0.85, ms=80_000)           # it would qualify on rule 2
        self.seed_cell(SCREEN, M, cost=0.95, ms=80_000)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("BASELINE_FAILS", L))
        self.assertTrue(any("not confirmed" in n and "rule 2 met (a)" in n for n in res["notes"]))

    def test_a_failing_baseline_with_no_passing_candidate_names_none(self):
        self.baseline(passes=(False, False, True))
        self.seed_cell(SCREEN, L, passes=(False, True, True))
        self.seed_cell(SCREEN, M, passes=(True, True, False))
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("BASELINE_FAILS", None))

    def test_a_silent_damage_candidate_needs_its_confirmation_runs(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.8, ms=90_000)
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("NEEDS_CONFIRMATION", L))
        self.assertEqual(len(res["missing_runs"]), 6)              # 2 confirmation tasks x 3 repeats
        self.assertEqual(self.cand(res, L)["confirmation"]["status"], "pending")
        self.assertEqual(ra.confirmation_target(self.ctx, "classify"), L)

    def test_a_failed_confirmation_run_drops_the_candidate_and_the_next_one_is_picked(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.8, ms=70_000)
        self.seed_cell(SCREEN, M, cost=0.7, ms=90_000)
        self.confirm(L, passes=(True, True, False))
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("NEEDS_CONFIRMATION", M))
        self.assertFalse(self.cand(res, L)["qualifies"])
        self.assertIn("failed 2 confirmation run(s)", self.cand(res, L)["reason"])
        self.confirm(M, passes=(True, False, True))
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["cell"]), ("KEEP", None))

    def test_fewer_than_two_confirmation_tasks_is_asked_for_not_decided(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.8, ms=90_000)
        shutil.rmtree(self.root / "private" / "tasks" / "t-c2")
        self._ctx = None
        self.seed_cell(("t-c1",), L, cost=0.5)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "NEEDS_CONFIRMATION")
        self.assertTrue(any("1 more confirmation task(s) must be built" in n for n in res["notes"]))

    def test_the_plan_for_confirmation_covers_only_the_picked_candidate(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.8, ms=90_000)
        self.seed_cell(SCREEN, M, cost=3.0, ms=90_000)
        p = self.plan_json("--rows", "classify", "--phase", "confirmation")
        self.assertEqual(p["rows"][0]["cells"], {L: 6})

    def test_the_plan_for_confirmation_is_empty_before_the_screening_runs_exist(self):
        p = self.plan_json("--rows", "classify", "--phase", "confirmation")
        self.assertEqual((p["rows"][0]["runs"], bool(p["rows"][0]["note"])), (0, True))

    def test_a_noticed_row_has_no_confirmation_runs_to_plan(self):
        self.seed_cell(("t-n1",), NB)
        self.seed_cell(("t-n1",), L, cost=0.5, ms=50_000)
        p = self.plan_json("--rows", "cleanup", "--phase", "confirmation")
        self.assertEqual((p["rows"][0]["runs"], p["rows"][0]["note"]), (0, "a noticed row needs no confirmation runs"))

    def test_a_noticed_row_moves_on_screening_alone_and_tolerates_one_more_failed_run(self):
        self.seed_cell(("t-n1",), NB, cost=1.0, ms=100_000)
        self.seed_cell(("t-n1",), L, cost=0.8, ms=90_000, passes=(True, True, False))
        self.seed_cell(("t-n1",), M, cost=0.8, ms=90_000, passes=(True, False, False))
        res = self.analyze("cleanup")
        self.assertEqual((res["recommendation"], res["cell"], res["rule"]), ("MOVE_TO", L, "a"))
        self.assertFalse(self.cand(res, M)["meets_1"])             # 2 failures: one too many and a rate under a half
        self.assertNotIn("confirmation", self.cand(res, L))

    def test_a_noticed_baseline_that_fails_half_its_runs_fails_its_row(self):
        self.seed_cell(("t-n1",), NB, passes=(True, False, False))
        self.seed_cell(("t-n1",), L, passes=(True, True, True))
        self.seed_cell(("t-n1",), M, passes=(True, False, True))
        res = self.analyze("cleanup")
        self.assertEqual((res["recommendation"], res["cell"]), ("BASELINE_FAILS", L))

    def test_a_missing_baseline_is_insufficient_data_and_names_the_runs(self):
        self.seed_cell(SCREEN, L)
        res = self.analyze()
        self.assertEqual(res["recommendation"], "INSUFFICIENT_DATA")
        self.assertEqual(len(res["missing_runs"]), 6)

    def test_an_incomplete_candidate_makes_the_answer_provisional(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=1.5, ms=100_000)
        self.seed_cell(("t-s1",), M, cost=0.5, ms=50_000)           # half of its runs
        res = self.analyze()
        self.assertEqual((res["recommendation"], res["provisional"]), ("KEEP", True))
        self.assertIn("incomplete", self.cand(res, M)["reason"])

    def test_no_complete_candidate_is_insufficient_data(self):
        self.baseline()
        res = self.analyze()
        self.assertEqual(res["recommendation"], "INSUFFICIENT_DATA")

    def test_a_cost_or_time_that_is_unknown_is_never_read_as_zero(self):
        self.baseline()
        self.seed_cell(SCREEN, L, cost=0.1, ms=10_000)
        self.seed("t-s1", M, 1, cost=0.1, ms=None)
        for rep in (2, 3):
            self.seed("t-s1", M, rep, cost=0.1, ms=10_000)
        self.seed_cell(("t-s2",), M, cost=0.1, ms=10_000)
        self.confirm(L)
        res = self.analyze()
        self.assertIn("cannot compare", self.cand(res, M)["reason"])
        self.assertEqual(res["cell"], L)

    def test_a_row_with_no_screening_tasks_is_insufficient_data(self):
        res = self.analyze("review")
        self.assertEqual((res["recommendation"], res["notes"]), ("INSUFFICIENT_DATA", ["no screening tasks"]))


class Drift(RecheckCase):
    def test_the_fresh_baseline_is_compared_with_its_stored_runs(self):
        self.seed_cell(SCREEN, B, cost=1.0, ms=100_000, stored=True, cli_version="2.1.295 (Claude Code)")
        self.seed_cell(SCREEN, B, cost=1.5, ms=60_000, cli_version="2.1.348 (Claude Code)")
        d = ra.drift_row(self.ctx, self.tasks(), "classify")
        self.assertEqual((d["fresh"]["runs"], d["stored"]["runs"]), (6, 6))
        self.assertAlmostEqual(d["cost_ratio"], 1.5)
        self.assertAlmostEqual(d["time_ratio"], 0.6)
        self.assertEqual((d["fresh"]["cli_versions"], d["stored"]["cli_versions"]),
                         (["2.1.348 (Claude Code)"], ["2.1.295 (Claude Code)"]))

    def test_stored_runs_of_a_changed_task_are_not_compared(self):
        self.seed_cell(SCREEN, B, cost=9.0, stored=True, task_hash="old")
        self.seed_cell(SCREEN, B, cost=1.0)
        d = ra.drift_row(self.ctx, self.tasks(), "classify")
        self.assertEqual(d["stored"]["runs"], 0)
        self.assertIsNone(d["cost_ratio"])

    def test_a_cell_observed_under_another_model_id_is_flagged(self):
        self.baseline()
        self.seed("t-s1", L, 1, model_id_observed="claude-opus-5-5-next", valid=False)
        seen = ra.observed_models(self.ctx, "classify")
        self.assertEqual(seen[B]["drift"], False)
        self.assertEqual((seen[L]["drift"], seen[L]["ids"]), (True, ["claude-opus-5-5-next"]))

    def test_the_report_prints_the_rows_the_drift_and_exits_0(self):
        self.baseline()
        code, out, _ = self.run_cli("analyze", "--rows", "classify")
        self.assertEqual(code, 0)
        self.assertIn("INSUFFICIENT_DATA", out)
        self.assertIn("Drift: the fresh baseline against its stored runs", out)
        code, out, _ = self.run_cli("analyze", "--rows", "classify", "--json")
        data = json.loads(out)
        self.assertEqual(data["round"], rc.ROUND)
        self.assertEqual([r["row"] for r in data["results"]], ["classify"])


if __name__ == "__main__":
    unittest.main()
