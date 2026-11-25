#!/usr/bin/env python3
"""The price probe of Antigravity (evals/probes/agy_price.py): two agy versions, the same task, the meter around each run."""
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


def run_of(tokens=10000, **over):
    return {"valid": True, "output_tokens": tokens, "duration_s": 90, "agy_version": "x", **over}


def rows(old, new, tokens=10000):
    """Two runs of each version; old and new are five-hour points per run."""
    return [{"version": w, "five_hour": old if w == "old" else new, "output_tokens": tokens} for w in ap.ORDER]


def reader(*five_hour):
    left = iter(five_hour)
    return lambda: (lambda v: {"weekly": v / 4, "five_hour": v})(next(left))


class Numbers(unittest.TestCase):
    def test_the_meter_is_read_before_the_first_run_and_after_each_and_the_order_is_old_new_new_old(self):
        order = []
        out = ap.series(lambda w: order.append(w) or run_of(), reader(100, 99, 95, 91, 90), say=lambda *a, **k: None)
        self.assertEqual(order, ["old", "new", "new", "old"])
        self.assertEqual([r["five_hour"] for r in out], [1, 4, 4, 1])
        self.assertEqual((ap.price(out, "old"), ap.price(out, "new")), (0.1, 0.4))
        self.assertEqual((out[0]["before"]["five_hour"], out[-1]["left"]["five_hour"]), (100, 90))

    def test_a_reading_is_the_lowest_of_five_because_some_servers_are_behind(self):
        seen, waits = [99.5, 98, 99.5, None, 99.5], []
        values = iter(seen)

        def read():
            v = next(values)
            return v and {"weekly": v, "five_hour": v}
        self.assertEqual(ap.lowest(read, waits.append), {"weekly": 98, "five_hour": 98})
        self.assertEqual(waits, [ap.READ_EVERY_S] * 4)
        with self.assertRaisesRegex(ap.Fault, "could not be read"):
            ap.lowest(lambda: None, lambda s: None)

    def test_the_four_answers(self):
        for old, new, answer in ((0.8, 3.2, "it is the version"), (3, 3.2, "Google's side"), (0.8, 0.9, "is over"), (3, 0.8, "unclear"),
                                 (1.5, 3, "unclear"), (0.8, 1.5, "unclear"), (1.3, 1.8, "it is the version")):
            self.assertIn(answer, ap.verdict(rows(old, new))["answer"], (old, new))
        self.assertEqual(ap.verdict(rows(0.8, 3.2))["ratio"], 4)

    def test_a_run_that_is_not_valid_or_a_refill_is_a_fault_and_no_verdict(self):
        def quiet(*a, **k):
            return None
        with self.assertRaisesRegex(ap.Fault, "not valid .quota"):
            ap.series(lambda w: {"valid": False, "invalid_reason": "quota"}, reader(100, 99), say=quiet)
        with self.assertRaisesRegex(ap.Fault, "refilled"):
            ap.series(lambda w: run_of(), reader(40, 39, 100), say=quiet)
        ap.series(lambda w: run_of(), reader(40, 39, 39.5, 38, 37), say=quiet)


class Command(t2.Stage2Case):
    def setUp(self):
        super().setUp()
        self.ready()
        pinned = self.root / "private" / "agy-bin" / "agy-1.5.12"
        kept = pinned.with_name("agy-1.5.0")
        self.started = self.root / "started-by-the-old-file"
        head, body = pinned.read_text().split("\n", 1)
        kept.write_text(f"{head}\nbasename \"$PWD\" >> {self.started}\n{body}")
        kept.chmod(0o755)
        self.sha = ap.s2m.sha256_file(kept)
        self.left = iter(range(100, 0, -1))

    def price(self, *args, sha=None, meters=None, **env):
        out, err = io.StringIO(), io.StringIO()
        def exact(ctx, cfg):
            v = next(self.left)
            return {"weekly": v / 4, "five_hour": float(v)}
        with mock.patch.dict(os.environ, self.env(FAKE_AGY_MODELS=t2.MODELS, **env), clear=True), \
                mock.patch.multiple(ap, OLD="1.5.0", OLD_SHA=sha or self.sha, TASK="n-1", CELL="anchor", READ_EVERY_S=0), \
                mock.patch.object(ap.ab, "agy_version", lambda cfg: "1.5.0" if "agy-1.5.0" in cfg["agy_bin"] else "1.5.12"), \
                mock.patch.object(ap.s2m, "exact_meters", exact), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ap.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_four_runs_on_the_two_files_leave_the_benchs_results_alone(self):
        before = (self.root / "results" / "agy-runs.jsonl").read_text()
        code, out, err = self.price("run")
        self.assertEqual(code, 0, out + err)
        report = json.loads((self.root / "private" / "price-probe" / "report.json").read_text())
        self.assertEqual([r["agy_version"] for r in report["rows"]], ["1.5.0", "1.5.12", "1.5.12", "1.5.0"])
        self.assertEqual(report["setup_changed"], [])
        self.assertEqual((self.root / "results" / "agy-runs.jsonl").read_text(), before)
        self.assertFalse((self.root / "results" / "agy-blocks.jsonl").exists())
        runs = [c for c in self.agy_calls() if "--agent" in c["argv"]]
        self.assertEqual(len(runs), 4)
        self.assertEqual([x[:7] for x in self.started.read_text().split()], ["price-1", "price-4"], "the old file made the first and the last run")
        self.assertIn("answer:", out)
        self.assertIn("answer:", self.price("report")[1])

    def test_another_old_file_too_little_meter_or_a_running_measurement_starts_nothing(self):
        for kwargs, text in (({"sha": "0" * 64}, "is not the copy"),
                             ({"FAKE_AGY_METERS": json.dumps({"gemini": [80, 20]})}, "too little meter")):
            code, _, err = self.price("run", **kwargs)
            self.assertEqual(code, 2)
            self.assertIn(text, err)
        with te.ev.exclusive_lock(self.root / "results" / ".agy-bench.lock"):
            code, _, err = self.price("run")
        self.assertEqual(code, 2)
        self.assertIn("already writing results", err)
        self.assertEqual([c for c in self.agy_calls() if "--agent" in c["argv"]], [])

    def test_a_run_that_ends_badly_writes_no_report(self):
        code, _, err = self.price("run", FAKE_AGY_MODE="status_error")
        self.assertEqual(code, 2)
        self.assertIn("is not valid", err)
        self.assertFalse((self.root / "private" / "price-probe" / "report.json").exists())


if __name__ == "__main__":
    unittest.main()
