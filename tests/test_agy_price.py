#!/usr/bin/env python3
"""The price probe of Antigravity (evals/probes/agy_price.py): three agy versions and two kinds of agent, the same task,
the meter around each run."""
import contextlib
import io
import json
import os
import sys
import unittest
from unittest import mock

import test_agy_stage2 as t2
import test_evalkit as te

sys.path.insert(0, str(t2.PROBES))
import agy_price as ap  # noqa: E402

ARMS = list(ap.ARMS)


def run_of(**over):
    return {"valid": True, "input_tokens": 20000, "cache_read_tokens": 10000, "output_tokens": 10000, "duration_s": 90,
            "agy_version": "x", **over}


def rows(*points):
    """Two runs of each arm, in the order of ARMS; points are five-hour points per run, 100,000 weighted tokens each."""
    by_arm = dict(zip(ARMS, points))
    return [{"arm": a, "five_hour": by_arm[a], "weighted": 100000} for a in ap.ORDER]


def reader(*five_hour):
    left = iter(five_hour)
    return lambda: (lambda v: {"weekly": v / 4, "five_hour": v})(next(left))


def quiet(*a, **k):
    return None


class Numbers(unittest.TestCase):
    def test_the_meter_is_read_before_the_first_run_and_after_each_and_the_order_is_mirrored(self):
        order = []
        out = ap.series(lambda arm: order.append(arm) or run_of(), reader(100, 99, 95, 91, 90, 89, 85, 81, 80), say=quiet)
        self.assertEqual(order, ARMS + ARMS[::-1])
        self.assertEqual([r["five_hour"] for r in out], [1, 4, 4, 1, 1, 4, 4, 1])
        self.assertEqual(out[0]["weighted"], 20000 + 1000 + 50000, "cached input weighs a tenth, output five times")
        self.assertEqual((ap.price(out, ARMS[0]), ap.price(out, ARMS[1])), (0.01408, 0.05634))
        self.assertEqual((out[0]["before"]["five_hour"], out[-1]["left"]["five_hour"]), (100, 80))

    def test_a_reading_is_the_lowest_of_five_because_some_servers_are_behind(self):
        values, waits = iter([99.5, 98, 99.5, None, 99.5]), []

        def read():
            v = next(values)
            return v and {"weekly": v, "five_hour": v}
        self.assertEqual(ap.lowest(read, waits.append), {"weekly": 98, "five_hour": 98})
        self.assertEqual(waits, [ap.READ_EVERY_S] * 4)
        with self.assertRaisesRegex(ap.Fault, "could not be read"):
            ap.lowest(lambda: None, quiet)

    def test_the_answers(self):
        for points, wanted in (((1, 4, 4, 1), ("the version is the cause", "not fixed", "normal use is not hit")),
                               ((1, 4, 1, 1), ("the version is the cause", "fixed", "not hit")),
                               ((1, 4, 4, 4), ("the version is the cause", "not fixed", "pays the same")),
                               ((1, 1, 1, 1), ("is cheap now too", "fixed", "not hit")),
                               ((1, 2, 4, 1), ("unclear for 1.5.17", "not fixed", "not hit")),
                               ((1.6, 4, 4, 1), ("is dear",)), ((1.7, 4, 4, 1), ("unclear: 1.5.15 was not cheap",)),
                               ((1, 2.5, 4, 1), ("is dear",)), ((1, 2.4, 4, 1), ("unclear for 1.5.17",))):
            answers = ap.verdict(rows(*points))["answers"]
            self.assertEqual(len(answers), len(wanted) if len(wanted) > 1 else len(answers), points)
            for got, want in zip(answers, wanted):
                self.assertIn(want, got, points)
        self.assertEqual(ap.verdict(rows(1, 4, 4, 1))["levels"][ARMS[1]], "dear")

    def test_a_run_that_is_not_valid_or_a_refill_is_a_fault_and_no_verdict(self):
        with self.assertRaisesRegex(ap.Fault, "not valid .quota"):
            ap.series(lambda arm: {"valid": False, "invalid_reason": "quota"}, reader(100, 99), say=quiet)
        with self.assertRaisesRegex(ap.Fault, "refilled"):
            ap.series(lambda arm: run_of(), reader(40, 39, 100), say=quiet)
        ap.series(lambda arm: run_of(), reader(40, 39, 39.5, 38, 37, 36, 35, 34, 33), say=quiet)


TEST_ARMS = {"old own": ("1.5.0", True), "pin own": ("1.5.12", True), "next own": ("1.5.20", True), "next default": ("1.5.20", False)}
TEST_ORDER = tuple(TEST_ARMS) + tuple(TEST_ARMS)[::-1]


class Command(t2.Stage2Case):
    def setUp(self):
        super().setUp()
        self.ready()
        pinned = self.root / "private" / "agy-bin" / "agy-1.5.12"
        head, body = pinned.read_text().split("\n", 1)
        self.files, self.started = {}, {}
        for version, folder in (("1.5.0", "agy-bin"), ("1.5.20", "agy-bin-next")):
            self.started[version] = self.root / f"started-by-{version}"
            kept = self.root / "private" / folder / f"agy-{version}"
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(f"{head}\nbasename \"$PWD\" >> {self.started[version]}\n{body}")
            kept.chmod(0o755)
            self.files[version] = (folder, ap.s2m.sha256_file(kept))
        self.left = iter(range(100, 0, -1))

    def price(self, *args, files=None, **env):
        out, err = io.StringIO(), io.StringIO()

        def exact(ctx, cfg):
            v = next(self.left)
            return {"weekly": v / 4, "five_hour": float(v)}

        def version(cfg):
            return next((v for v in ("1.5.0", "1.5.20") if f"agy-{v}" in cfg["agy_bin"]), "1.5.12")
        with mock.patch.dict(os.environ, self.env(FAKE_AGY_MODELS=t2.MODELS, **env), clear=True), \
                mock.patch.multiple(ap, FILES=files or self.files, ARMS=TEST_ARMS, ORDER=TEST_ORDER, TASK="n-1", CELL="anchor",
                                    READ_EVERY_S=0), \
                mock.patch.object(ap.ab, "agy_version", version), mock.patch.object(ap.s2m, "exact_meters", exact), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ap.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def runs(self):
        return [c for c in self.agy_calls() if "--model" in c["argv"]]

    def made_by(self, version):
        path = self.started[version]
        return [x[:7] for x in path.read_text().split()] if path.exists() else []

    def test_eight_runs_on_the_three_files_leave_the_benchs_results_alone(self):
        before = (self.root / "results" / "agy-runs.jsonl").read_text()
        code, out, err = self.price("run")
        self.assertEqual(code, 0, out + err)
        report = json.loads((self.root / "private" / "price-probe" / "report.json").read_text())
        self.assertEqual([r["agy_version"] for r in report["rows"]], ["1.5.0", "1.5.12", "1.5.20", "1.5.20"] * 1
                         + ["1.5.20", "1.5.20", "1.5.12", "1.5.0"])
        self.assertEqual(self.made_by("1.5.0"), ["price-1", "price-8"], "the old file made the first and the last run")
        self.assertEqual(sorted(self.made_by("1.5.20")), ["price-3", "price-4", "price-5", "price-6"])
        self.assertEqual([("--agent" in c["argv"]) for c in self.runs()], [True, True, True, False, False, True, True, True])
        self.assertEqual(report["setup_changed"], [])
        self.assertEqual((self.root / "results" / "agy-runs.jsonl").read_text(), before)
        self.assertFalse((self.root / "results" / "agy-blocks.jsonl").exists())
        self.assertIn("answer:", out)
        self.assertIn("answer:", self.price("report")[1])

    def test_another_file_too_little_meter_or_a_running_measurement_starts_nothing(self):
        wrong = dict(self.files, **{"1.5.20": ("agy-bin-next", "0" * 64)})
        for kwargs, text in (({"files": wrong}, "is not the kept copy"),
                             ({"files": {"1.5.0": self.files["1.5.0"]}}, "no file for agy 1.5.20"),
                             ({"FAKE_AGY_METERS": json.dumps({"gemini": [80, 30]})}, "too little meter")):
            code, _, err = self.price("run", **kwargs)
            self.assertEqual(code, 2)
            self.assertIn(text, err)
        with te.ev.exclusive_lock(self.root / "results" / ".agy-bench.lock"):
            code, _, err = self.price("run")
        self.assertEqual(code, 2)
        self.assertIn("already writing results", err)
        self.assertEqual(self.runs(), [])

    def test_a_run_that_ends_badly_writes_no_report(self):
        code, _, err = self.price("run", FAKE_AGY_MODE="status_error")
        self.assertEqual(code, 2)
        self.assertIn("is not valid", err)
        self.assertFalse((self.root / "private" / "price-probe" / "report.json").exists())


if __name__ == "__main__":
    unittest.main()
