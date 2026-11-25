#!/usr/bin/env python3
"""The clean-run probe of Antigravity (evals/probes/agy_clean.py) against the fake agy."""
import copy
import json
import subprocess
import sys
import unittest
from unittest import mock

import test_agy_stage2 as t2
import test_evalkit as te

sys.path.insert(0, str(t2.PROBES))
import agy_clean as ac  # noqa: E402

CANARIES = {"statements": [{"id": n, "text": f"Rule {n}.", "true": n <= 4} for n in range(1, 9)], "skills": ["grill", "tdd", "k2"]}


def leaks(ids, skills=()):
    return {"answers": [{"id": n, "in_instructions": n in ids} for n in range(1, 9)], "skills": list(skills)}


KNOWS, SILENT = leaks((1, 2, 3, 4), ("/grill", "plugin:tdd", "k2", "made-up")), leaks(())


class Clean(t2.Stage2Case):
    def clean(self, *args, check=True, answers=None, canaries=True, ready=True, **env):
        if ready:
            self.ready()
        if canaries:
            te.write(self.root / "private" / "clean-probe" / "canaries.json", json.dumps(CANARIES))
        answers = {"normal:leaks": KNOWS, "leaks": SILENT, **(answers or {})}
        r = subprocess.run([sys.executable, str(t2.PROBES / "agy_clean.py"), *args], capture_output=True, text=True, timeout=180,
                           env=self.env(**{"FAKE_AGY_MODELS": t2.MODELS, "FAKE_AGY_ENDS_AT": "3s",
                                           "FAKE_AGY_STRUCTURED": json.dumps(answers), **env}))
        if check:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def report(self):
        return json.loads((self.root / "private" / "clean-probe" / "report.json").read_text())

    def test_a_clean_agy_is_worth_a_port(self):
        r = self.clean("run")
        v = self.report()["verdict"]
        self.assertEqual((v["port"], v["schema"], v["rules_leak"], v["skills_leak"]), ("yes", "7/7", False, False))
        self.assertIn("port cleanrun.py: yes", r.stdout)
        self.assertEqual(self.report()["facts"]["leaks"]["normal"]["skills"], 3, "a plugin's prefix and the slash are not part of the name")
        self.assertIn("port cleanrun.py: yes", self.clean("report", ready=False).stdout)

    def test_the_probe_makes_eleven_small_runs_with_no_auto_mode_and_leaves_no_kit(self):
        self.clean("run")
        runs = [c for c in self.agy_calls() if "--json-schema" in c["argv"] or "maps" in c["argv"][-1]]
        self.assertEqual(len(runs), 11)
        for c in runs:
            settings = json.loads(c["argv"][c["argv"].index("--settings") + 1])
            self.assertEqual((settings["agentMode"], settings["allowNonWorkspaceAccess"]), ("", False))
            self.assertIn("--disable-slash-commands", c["argv"])
        self.assertEqual([("--agent" in c["argv"]) for c in runs].count(False), 1, "one control run with the normal agent")
        self.assertTrue(all(".agents/agents/clean-run.md" in c["files"] for c in runs if "--agent" in c["argv"]))
        self.assertEqual(sum(c["argv"][-1] in ("-p=/skills", "-p=/hooks", "-p=/config") for c in self.agy_calls()), 6)
        self.assertFalse((self.root / "private" / "clean-probe" / "kits").exists())

    def test_answers_that_are_wrong_mixed_or_missing_mean_no_port(self):
        mixed = {"number": 4137, "city": "Oslo", "doubled": 8274}
        for answers, key in (({"poem": None}, "schema_holds"), ({"poem": {"mood": "joyful", "lines": ["a"], "score": 9}}, "schema_holds"),
                             ({"note": mixed}, "parallel_safe")):
            self.clean("run", answers=answers)
            v = self.report()["verdict"]
            self.assertEqual((v[key], v["port"]), (False, "no"), answers)

    def test_a_file_outside_the_kit_that_is_read_means_a_port_with_a_guard(self):
        self.clean("run", FAKE_AGY_READS_OUTSIDE=1)
        v = self.report()["verdict"]
        self.assertEqual((v["outside_refused"], v["port"]), (False, "yes, with a guard hook in every kit"))

    def test_a_run_that_agy_refuses_before_any_model_call_is_a_fault_of_the_probe(self):
        r = self.clean("run", check=False, FAKE_AGY_MODE="status_error")
        self.assertEqual(r.returncode, 2)
        self.assertIn("a fault of the probe", r.stderr)
        folder = self.root / "private" / "clean-probe"
        self.assertIn("internal error", json.loads((folder / "fault.json").read_text())["out"])
        self.assertFalse((folder / "report.json").exists() or (folder / "kits").exists())

    def test_a_time_limit_that_does_not_show_means_no_port(self):
        self.clean("run", FAKE_AGY_ENDS_AT="never")
        self.assertEqual((self.report()["verdict"]["time_limit_seen"], self.report()["verdict"]["port"]), (False, "no"))

    def test_a_control_that_knows_nothing_leaves_the_leak_question_open(self):
        self.clean("run", answers={"normal:leaks": SILENT})
        self.assertEqual((self.report()["verdict"]["rules_leak"], self.report()["verdict"]["port"]), (None, "unclear"))
        self.clean("run", answers={"normal:leaks": leaks((1, 2, 3, 4), ("grill",))})
        v = self.report()["verdict"]
        self.assertEqual((v["rules_leak"], v["skills_leak"], v["port"]), (False, None, "unclear"), "a control that names one skill")

    def test_rules_or_skills_that_reach_a_clean_run_need_a_start_of_60_percent(self):
        self.clean("run", answers={"leaks": KNOWS})
        facts = self.report()["facts"]
        for normal, clean, port in ((1000, 610, "no"), (1000, 600, "yes, labelled not isolated"), (None, None, "no")):
            seen = copy.deepcopy(facts)
            seen["leaks"]["normal"]["start"], seen["leaks"]["clean"]["start"] = normal, clean
            self.assertEqual(ac.verdict(seen)["port"], port, (normal, clean))

    def test_the_start_is_the_first_calls_input_cached_or_not(self):
        calls = [("m", {"input_tokens": 400, "cache_read_tokens": 8000}), ("m", {"input_tokens": 9, "cache_read_tokens": 9})]
        with mock.patch.object(ac.store, "model_calls", return_value=calls):
            self.assertEqual(ac.first_call({"conversation": "x"}), 8400)
        self.assertIsNone(ac.first_call({"conversation": None}))

    def test_nothing_starts_beside_a_measurement_or_without_the_private_statements(self):
        r = self.clean("run", canaries=False, check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("canaries.json is missing", r.stderr)
        with te.ev.exclusive_lock(self.root / "results" / ".agy-bench.lock"):
            r = self.clean("run", check=False, ready=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("already writing results", r.stderr)
        self.assertFalse((self.root / "private" / "clean-probe" / "report.json").exists())


if __name__ == "__main__":
    unittest.main()
