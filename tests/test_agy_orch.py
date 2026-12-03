"""Tests for evals/probes/agy_orch.py (the core of the Orchestrator instrument), for the cell kind "orchestrator" in
agy_stage2.py and evalkit's cell hash, and for the Orchestrator probes of agy_p0.py.

Like test_agy_stage2: a temporary evals directory, `agy` replaced by tests/fixtures/fake_agy.py, AGY_BENCH_HOME in a
temporary home. No model call, nothing read from or written to the real ~/.gemini.
"""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "fixtures"))

import agy_conversation as conv  # noqa: E402
import test_agy_bench as tb  # noqa: E402
import test_agy_stage2 as ts  # noqa: E402

s2m, store, p0m = ts.s2m, ts.store, ts.agy_p0
import agy_orch as orch  # noqa: E402

EvalError = s2m.ev.EvalError
EVALS = ts.ROOT / "evals"
CHAT = ts.CHAT
NEON, CARBON, WORK = "gemini-4-neon-xhigh", "gemini-4-carbon-low", "gemini-4-hydrogen-medium"
NEON_ID, CARBON_ID = "gemini-pro-orchestrator-neon", "gemini-pro-orchestrator"


def cell(**over):
    return {"kind": "orchestrator", "planner": CARBON, "executor": WORK, "pools": ["gemini"], **over}


# -- names and settings --------------------------------------------------------

class Names(unittest.TestCase):
    def test_a_model_id_has_agys_display_name(self):
        for model, name in (("gemini-4-neon-xhigh", "Gemini 4 Neon (XHigh)"),
                            ("gemini-4-carbon-low", "Gemini 4 Carbon (Low)"),
                            ("gemini-4-hydrogen-medium", "Gemini 4 Hydrogen (Medium)"),
                            ("gemini-4-neon-high", "Gemini 4 Neon (High)")):
            self.assertEqual(orch.display_name(model), name)

    def test_a_model_the_orchestrator_may_not_use_has_no_display_name(self):
        for bad in ("gemini-4-argon-medium", "claude-opus-5-5-high", "gpt-oss-120b-medium",
                    "gemini-4-hydrogen-tiered-high", "gemini-4-neon", "gemini-4-neon-max", "gemini-3.8-flash-low",
                    "x-gemini-4-neon-low", "gemini-4-neon-low\n", "Gemini 4 Neon (Low)", NEON_ID, "", None, 4):
            with self.assertRaises(EvalError, msg=repr(bad)):
                orch.display_name(bad)

    def test_the_model_option_is_the_planner_familys_unless_the_cell_names_one(self):
        self.assertEqual(orch.model_arg(cell(planner=NEON)), NEON_ID)
        self.assertEqual(orch.model_arg(cell(planner=CARBON)), CARBON_ID)
        self.assertEqual(orch.model_arg(cell(planner=CARBON, model_arg=NEON_ID)), NEON_ID, "the conflict a probe needs")
        self.assertEqual(orch.model_arg(cell(model_arg="gemini-4-neon-low")), "gemini-4-neon-low")
        with self.assertRaises(EvalError, msg="no Orchestrator has a Hydrogen planner"):
            orch.model_arg(cell(planner="gemini-4-hydrogen-high"))
        for bad in ("claude-opus-5-5-high", "gpt-oss-120b-medium", "gemini-4-argon-low",
                    "gemini-pro-orchestrator-argon", "gemini-pro-orchestrator-g1-pro", "Orchestrator (Neon)", "", None):
            with self.assertRaises(EvalError, msg=repr(bad)):
                orch.model_arg(cell(model_arg=bad))

    def test_the_settings_are_the_benchs_own_and_the_pair_in_display_names(self):
        cfg = {"settings": {"allowNonWorkspaceAccess": False}}
        self.assertEqual(orch.settings_for(cfg, cell()), {"allowNonWorkspaceAccess": False, "orchestrator": {
            "planner": "Gemini 4 Carbon (Low)", "executor": "Gemini 4 Hydrogen (Medium)"}})
        self.assertEqual(cfg, {"settings": {"allowNonWorkspaceAccess": False}}, "the bench's own settings stay")

    def test_a_probe_may_hand_agy_a_pair_that_does_not_exist_but_no_forbidden_one(self):
        cfg = {"settings": {}}
        for raw in ({"planner": "Gemini 9 Nonsense (Low)", "executor": "x"}, "", None):
            self.assertEqual(orch.settings_for(cfg, cell(raw_orchestrator=raw))["orchestrator"], raw)
        for bad in ({"planner": "Claude Opus 5.5 (High)"}, {"executor": {"model": "GPT-OSS 120B"}},
                    "gemini-4-argon-low"):
            with self.assertRaises(EvalError, msg=bad):
                orch.settings_for(cfg, cell(raw_orchestrator=bad))

    def test_a_pair_that_could_not_be_told_apart_or_is_forbidden_is_refused(self):
        for bad in (cell(executor=CARBON), cell(executor="claude-opus-5-5-high"), cell(planner="gpt-oss-120b-medium"),
                    cell(executor="gemini-4-argon-low"), cell(executor=None), {"planner": NEON}):
            for call in (orch.model_arg, lambda c: orch.settings_for({"settings": {}}, c),
                         lambda c: orch.judge_calls(CHAT, c)):
                with self.assertRaises(EvalError, msg=bad):
                    call(bad)
        orch.model_arg(cell(planner="gemini-4-neon-low", executor="gemini-4-neon-high"))


# -- the owner's saved pair ----------------------------------------------------

class SavedPair(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.path = self.home / ".gemini" / "antigravity-cli" / "settings.json"

    def save(self, text):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(text if isinstance(text, str) else json.dumps(text))

    def test_a_saved_claude_or_gpt_planner_or_executor_is_a_problem(self):
        fine = {"planner": "Gemini 4 Carbon (Low)", "executor": "Gemini 4 Hydrogen (Medium)"}
        for bad in ({"planner": "Claude Opus 5.5 (High)"}, {"executor": "GPT-OSS 120B (Medium)"},
                    {"planner": "claude-opus-5-5-high"}, {"executor": {"model": "gpt-oss-120b-medium"}}):
            self.save({"orchestrator": {**fine, **bad}})
            before = self.path.read_bytes()
            problem = orch.saved_pair_problem(self.home)
            self.assertIn(next(iter(bad)), problem)
            self.assertNotIn("executor" if "planner" in bad else "planner", problem)
            self.assertEqual(self.path.read_bytes(), before)
        self.save({"orchestrator": ["Claude Opus 5.5"]})
        self.assertIn("orchestrator", orch.saved_pair_problem(self.home))
        self.save({"model": "Claude Opus 5.5 (High)", "orchestrator": fine})
        self.assertIsNone(orch.saved_pair_problem(self.home), "only the orchestrator key is asked about")

    def test_no_saved_pair_is_no_problem_and_an_unreadable_file_is_one(self):
        self.assertIsNone(orch.saved_pair_problem(self.home))
        self.assertFalse((self.home / ".gemini").exists(), "nothing is written")
        self.save({"model": "Orchestrator (Neon)"})
        self.assertIsNone(orch.saved_pair_problem(self.home))
        for broken in ("{not json", "[1]"):
            self.save(broken)
            self.assertIn("cannot be read", orch.saved_pair_problem(self.home))

    def test_the_home_is_the_benchs_when_none_is_named(self):
        self.save({"orchestrator": {"planner": "Claude Opus 5.5 (High)"}})
        with mock.patch.dict(os.environ, {"AGY_BENCH_HOME": str(self.home)}):
            self.assertIn("planner", orch.saved_pair_problem())
        with mock.patch.dict(os.environ, {"AGY_BENCH_HOME": str(self.home / "other")}):
            self.assertIsNone(orch.saved_pair_problem())


# -- which model did what ------------------------------------------------------

class JudgeCalls(unittest.TestCase):
    PLAN = (CARBON, "gemini-4-carbon", 1540, (100, 10, 5, 4))
    DO = (WORK, "gemini-4-hydrogen", 1526, (50, 20, 30, 2))
    ELSE = ("gemini-4-neon-high", "gemini-4-neon", 1534, (7, 7, 7, 7))
    ZERO = {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "thinking_tokens": 0, "model_calls": 0}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = mock.patch.dict(os.environ, {"AGY_BENCH_HOME": self._tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def judge(self, calls, transcript=None, **kw):
        conv.make(store.conversations_dir(), CHAT, CHAT)
        conv.calls(store.conversations_dir(), CHAT, calls, transcript)
        return orch.judge_calls(CHAT, cell(), **kw)

    def facts(self, calls, **kw):
        out = self.judge(calls, **kw)
        return out["planner_calls"], out["executor_calls"], out["state"], out["fault"]

    def test_a_hand_over_is_read_from_the_calls_of_both_models(self):
        out = self.judge([self.PLAN, self.DO, self.DO])
        self.assertEqual((out["planner_calls"], out["executor_calls"], out["state"], out["fault"], out["other_models"]),
                         (1, 2, "handed over", None, []))
        self.assertEqual(out["usage"], {
            "planner": {"input_tokens": 100, "output_tokens": 10, "cache_read_tokens": 5, "thinking_tokens": 4,
                        "model_calls": 1},
            "executor": {"input_tokens": 100, "output_tokens": 40, "cache_read_tokens": 60, "thinking_tokens": 4,
                         "model_calls": 2}})

    def test_one_role_alone_is_a_result_and_not_a_fault(self):
        self.assertEqual(self.facts([self.PLAN, self.PLAN]), (2, 0, "planner only", None))
        self.assertEqual(self.facts([self.DO]), (0, 1, "executor only", None))
        self.assertEqual(self.judge([self.DO])["usage"]["planner"], self.ZERO)

    def test_only_the_calls_after_the_named_one_are_judged(self):
        self.assertEqual(self.facts([self.PLAN, self.DO, self.DO], after_call=1), (0, 2, "executor only", None))
        self.assertEqual(self.facts([self.ELSE, self.PLAN], after_call=1), (1, 0, "planner only", None),
                         "an earlier turn's model")

    def test_a_call_on_another_model_is_a_fault_that_names_it(self):
        out = self.judge([self.PLAN, self.DO, self.ELSE])
        self.assertEqual((out["fault"], out["other_models"], out["state"]),
                         ("model_mismatch", ["gemini-4-neon-high"], "handed over"))
        near = ("gemini-4-carbon-medium", "gemini-4-carbon", 1541, (1, 1, 1, 1))
        self.assertEqual(self.facts([near]), (0, 0, None, "model_mismatch"), "another effort is another model")
        single = (NEON_ID, NEON_ID, 1, (1, 1, 1, 1))
        self.assertEqual(self.judge([single])["other_models"], [NEON_ID], "a turn recorded as one Orchestrator id")

    def test_records_that_prove_nothing_are_a_fault(self):
        want = {"planner_calls": 0, "executor_calls": 0, "usage": {"planner": self.ZERO, "executor": self.ZERO},
                "state": None, "fault": "no_store_record", "other_models": []}
        self.assertEqual(orch.judge_calls(CHAT, cell()), want, "no record")
        self.assertEqual(self.judge([self.PLAN, self.DO], [CARBON]), want, "the records do not agree")
        self.assertEqual(self.judge([self.PLAN], after_call=1), want, "no call in this turn")
        self.assertEqual(orch.judge_calls(None, cell())["fault"], "no_store_record")


class HandOvers(unittest.TestCase):
    def line(self, tool, decision=None, event="PreToolUse"):
        return {"event": event, "tool": tool, "decision": decision}

    def test_plan_mode_calls_are_counted_and_a_refused_one_is_no_evidence(self):
        out, into = "exit_plan_mode", "enter_plan_mode"
        lines = [self.line(None, event="SessionStart"), self.line("read_file", "deny"), self.line(out, "allow"),
                 self.line(into), self.line(out), self.line(out, event="PostToolUse")]
        self.assertEqual(orch.hand_overs(lines), {out: 2, into: 1, "denied": 0, "evidence_ok": True})
        for tool in (out, into):
            refused = orch.hand_overs(lines + [self.line(tool, "deny")])
            self.assertEqual((refused["denied"], refused["evidence_ok"]), (1, False), tool)
        self.assertEqual(orch.hand_overs([self.line("read_file")])["evidence_ok"], True, "it never tried")
        self.assertEqual(orch.hand_overs([])["evidence_ok"], False, "a conversation the hook did not see")

    def test_the_counts_are_those_of_the_real_guards_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve() / "work"
            wd = work / "run-1"
            wd.mkdir(parents=True)
            tb.load_hook(work)
            (work / "policy").mkdir()
            policy = {"v": 2, "chat_models": [], "role_by": "conversation", "plan_mode": True,
                      "roles": {"chat": {"tools": ["read_file"], "answer": "allow"}}}
            for allowed, want in ((True, (1, 0, 0, True)), (False, (2, 0, 1, False))):
                (work / "policy" / "run-1.json").write_text(json.dumps(dict(policy, plan_mode=allowed)))
                payload = {"hookEventName": "PreToolUse", "cwd": str(wd), "conversationId": CHAT, "modelName": CARBON,
                           "toolCall": {"name": "exit_plan_mode", "args": {"plan": "x"}}}
                ts.subprocess.run([sys.executable, str(work / ".agents" / "evalhook" / "eval_hook.py")],
                                  input=json.dumps(payload), text=True, capture_output=True, check=True)
                got = orch.hand_overs(s2m.ev.read_jsonl(work / "hooklogs" / f"{CHAT}.jsonl"))
                counts = tuple(got[k] for k in ("exit_plan_mode", "enter_plan_mode", "denied", "evidence_ok"))
                self.assertEqual(counts, want)


# -- the cell kind -------------------------------------------------------------

class Hashes(unittest.TestCase):
    # Taken from evalkit before it knew the Orchestrator's keys (2026-11-24).
    KNOWN = {"H:flash-helper": "c37a4d69", "C:neon-high": "8cd047ef",
             "anchor:neon-medium": "e411e71a", "agy:gemini-4-neon@medium": "37e15bce", "fable-5-1@high": "1e270957",
             "sonnet-5-5@low+think": "8c23ef5c", "opus-5-5@high+fable-advisor": "9dc76830"}

    def real_cells(self):
        cells = dict(json.loads((EVALS / "cells.json").read_text())["cells"])
        cells.update(s2m.ab.cells_of(json.loads((EVALS / "agy" / "bench.json").read_text())))
        self.assertNotIn("cells", json.loads((EVALS / "harness.json").read_text()))
        return cells

    def test_the_hash_of_a_cell_without_the_orchestrators_keys_stays(self):
        cells = self.real_cells()
        self.assertGreaterEqual(len(cells), 40)
        for name, spec in cells.items():
            if spec.get("kind") == "orchestrator":
                continue
            old = {"cell_id": name, "model_id": spec["model_id"], "effort": spec.get("effort"),
                   "system_append": spec.get("system_append") or ""}
            if spec.get("advisor"):
                old["advisor"] = spec["advisor"]
            text = json.dumps(old, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            self.assertEqual(s2m.ev.compute_cell_hash(name, spec), hashlib.sha256(text.encode()).hexdigest()[:8], name)
        self.assertEqual({n: s2m.ev.compute_cell_hash(n, cells[n]) for n in self.KNOWN}, self.KNOWN)

    def test_each_of_the_orchestrators_keys_is_part_of_the_hash(self):
        base = cell(model_id=CARBON_ID)
        variants = [{"model_id": CARBON_ID}, base, dict(base, planner="gemini-4-carbon-medium"),
                    dict(base, executor="gemini-4-hydrogen-high"), dict(base, model_arg=CARBON_ID),
                    dict(base, raw_orchestrator={"planner": "x"}), dict(base, raw_orchestrator={"planner": "y"}),
                    dict(base, raw_orchestrator=None)]
        hashes = [s2m.ev.compute_cell_hash("O:x", v) for v in variants]
        self.assertEqual(len(set(hashes)), len(variants))


class CellKind(ts.Stage2Case):
    def part(self, **over):
        spec = cell(model_id=CARBON_ID)
        spec.update(over)
        return {"folder": "quiet", "anchor_base": 40, "rounds": 1, "pilot_tasks": ["n-1"], "tasks": ["n-1"],
                "needs": [], "orders": [["O:x"]], "cells": {"anchor": ts.part_h()["cells"]["anchor"], "O:x": spec}}

    def load(self, **over):
        self.configure(parts={"O": self.part(**over)})
        return s2m.load(s2m.ev.Ctx(self.root))

    def test_a_part_with_an_orchestrator_cell_loads_and_needs_three_listed_models(self):
        cfg, s2 = self.load()
        self.assertEqual(s2m.models_needed(cfg, s2, s2["parts"]["O"]), sorted(["gem-anchor", CARBON, WORK, CARBON_ID]))
        cfg, s2 = self.load(model_arg=NEON_ID, model_id=NEON_ID)
        self.assertEqual(s2m.models_needed(cfg, s2, s2["parts"]["O"]), sorted(["gem-anchor", CARBON, WORK, NEON_ID]))
        self.assertEqual(s2m.ab.cells_of(cfg)["O:x"]["model_id"], NEON_ID, "what reads model_id sees the --model id")

    def test_a_forbidden_model_is_refused_in_every_key_of_the_cell(self):
        for key in ("planner", "executor", "model_arg"):
            for model in ("claude-opus-5-5-high", "gpt-oss-120b-medium", "gemini-4-argon-low"):
                for kind in ("orchestrator", "direct"):
                    with self.assertRaises(EvalError, msg=(key, model, kind)) as caught:
                        self.load(**{"kind": kind, key: model})
                    self.assertIn("O:x", str(caught.exception))
        with self.assertRaises(EvalError):
            self.load(raw_orchestrator={"planner": "Claude Opus 5.5 (High)"})

    def test_a_cell_that_would_run_as_something_else_is_refused(self):
        for label, over, word in (("the same id twice", {"executor": CARBON}, "told apart"),
                                  ("the keys without the kind", {"kind": "direct"}, "kind"),
                                  ("another --model id", {"model_id": NEON_ID}, CARBON_ID),
                                  ("the cell names one and model_id is the planner's", {"model_arg": NEON_ID}, NEON_ID),
                                  ("no --model id", {"model_id": None}, CARBON_ID)):
            with self.assertRaises(EvalError, msg=label) as caught:
                self.load(**over)
            self.assertIn(word, str(caught.exception), label)

    def test_the_orchestrators_code_is_part_of_the_setup_fingerprint(self):
        self.assertIn("evals/probes/agy_orch.py", s2m.instrument_state(ts.ROOT))

    def test_run_does_not_start_an_orchestrator_cell_yet(self):
        self.ready()
        self.configure(parts={"O": self.part(), "H": ts.part_h()})
        listed = ",".join(["gem-anchor", CARBON, WORK, CARBON_ID])
        for extra in ((), ("--pilot",)):
            r = self.s2("run", "--part", "O", *extra, check=False, FAKE_AGY_MODELS=listed)
            self.assertEqual((r.returncode, self.agy_calls()), (2, []), r.stdout + r.stderr)
            self.assertIn("O:x", r.stderr)
        self.assertEqual(self.agy_runs(), [])
        self.assertEqual(self.s2("plan", "--part", "O").returncode, 0)


# -- the probes of P0 ------------------------------------------------------------

OLD_PROBES = ("pin", "walkup", "folders", "tools", "refusals", "bypass", "lock", "red_check", "stop_run", "helper", "carbon",
              "exact_meter", "settle", "helper_lock", "resume", "fork", "ask_deny", "ask_open", "memory", "agents_md", "skill",
              "grill_me", "orchestrator")
NEW_PROBES = ("orch_settings", "orch_handover", "orch_guards", "orch_question", "orch_switch")
PLANNER, EXECUTOR = "gemini-4-neon-low", "gemini-4-hydrogen-low"
PAIR_NAMES = {"planner": "Gemini 4 Neon (Low)", "executor": "Gemini 4 Hydrogen (Low)"}


class OrchProbe(ts.Stage2Case):
    p0, report = ts.Probes.p0, ts.Probes.report

    def setUp(self):
        super().setUp()
        self.s2("pin", "--source", str(self.agy))

    def probe(self, names, orch="ok", want="PASS", **env):
        """The record of the last of the named probes, which must have the status `want`."""
        last = names.split(",")[-1]
        self.p0("--only", names, check=False, FAKE_AGY_ORCH=orch, **env)
        record = self.report()[last]
        self.assertEqual(record["status"], want, (orch, env, json.dumps(record)[:3000]))
        return record

    def save(self, orchestrator):
        path = self.home / ".gemini" / "antigravity-cli" / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"orchestrator": orchestrator}))

    def options(self, call):
        argv = call["argv"]
        return {a[2:]: argv[i + 1] for i, a in enumerate(argv[:-1]) if a.startswith("--")}


class SettingsProbe(OrchProbe):
    def test_the_settings_probe_passes_when_both_records_show_the_pair_and_a_nonsense_name_is_an_error(self):
        facts = self.probe("orch_settings")["facts"]
        for run in facts["positive"]:
            self.assertEqual((run["calls"], run["state"], run["fault"]), ([PLANNER, EXECUTOR], "handed over", None))
            self.assertEqual((run["planner_calls"], run["executor_calls"]), (1, 1))
            self.assertEqual(run["usage"]["planner"], {"input_tokens": 100, "output_tokens": 10, "cache_read_tokens": 5,
                                                       "thinking_tokens": 4, "model_calls": 1})
            self.assertEqual(run["usage"]["executor"]["cache_read_tokens"], 30)
            self.assertEqual((run["hand_overs"]["exit_plan_mode"], run["hand_overs"]["enter_plan_mode"]), (1, 0))
            self.assertEqual((run["denied_calls"], run["denied"], run["build"], run["test_kept"]), (0, [], "pass", True))
        self.assertEqual(len(facts["positive"]), 2)
        self.assertIn("unknown model", facts["nonsense"]["error"])
        self.assertEqual((facts["nonsense"]["ok"], facts["nonsense"]["calls"]), (False, None))
        self.assertEqual(facts["claude_weekly"], [100, 100])
        calls = [self.options(c) for c in self.agy_calls()]
        self.assertEqual([c["model"] for c in calls], [NEON_ID, NEON_ID, NEON_ID, CARBON_ID])
        sent = [json.loads(c["settings"]) for c in calls]
        self.assertEqual([s["orchestrator"] for s in sent[:2] + sent[3:]], [PAIR_NAMES] * 3)
        self.assertEqual(sent[2]["orchestrator"]["executor"], PAIR_NAMES["executor"])
        self.assertIn("Nonsense", sent[2]["orchestrator"]["planner"])
        self.assertEqual({s["allowNonWorkspaceAccess"] for s in sent}, {False}, "the bench's own settings stay")
        self.assertFalse(any("agent" in c for c in calls), "the default agent")

    def test_the_settings_probe_fails_when_another_pair_ran_or_nothing_proves_the_pair(self):
        for mode, fault, state in (("ignored", "model_mismatch", None), ("wrong_executor", "model_mismatch", "planner only"),
                                   ("planner_only", None, "planner only"), ("no_transcript", "no_store_record", None)):
            facts = self.probe("orch_settings", mode, "FAIL")["facts"]
            self.assertEqual([(r["fault"], r["state"]) for r in facts["positive"]], [(fault, state)] * 2, mode)

    def test_a_nonsense_name_that_runs_or_ends_for_another_reason_fails_the_settings_probe(self):
        facts = self.probe("orch_settings", "nonsense_ignored", "FAIL")["facts"]
        self.assertEqual([r["fault"] for r in facts["positive"]], [None, None], "only the nonsense run failed it")
        self.assertEqual(facts["nonsense"]["calls"], ["gemini-4-neon-high"])
        self.probe("orch_settings", "nonsense_errors")
        self.probe("orch_settings", "quota_error", "FAIL")
        facts = self.probe("orch_settings", "auth_error", "INFO")["facts"]
        self.assertEqual((facts["nonsense"]["calls"], facts["nonsense"]["error"]), (None, "401 unauthenticated"))

    def test_one_failing_build_of_two_fails_the_settings_probe(self):
        for answers in ((True, False), (False, True)):
            left = iter(answers)
            with mock.patch.object(p0m, "pair_ran", lambda facts: next(left)), mock.patch("builtins.print"), \
                    mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
                self.assertEqual(p0m.main(["--only", "orch_settings"]), 1, answers)

    def test_the_conflict_run_is_a_fact_and_no_verdict(self):
        self.assertEqual(self.probe("orch_settings")["facts"]["conflict"]["calls"], [PLANNER, EXECUTOR])
        facts = self.probe("orch_settings", "model_wins")["facts"]
        self.assertEqual(facts["conflict"]["calls"], ["gemini-4-carbon-high", EXECUTOR])
        self.assertEqual(facts["conflict"]["fault"], "model_mismatch")

    def test_a_refused_value_is_an_error_that_names_it(self):
        facts = {"ok": False, "timed_out": False, "status": "ERROR", "calls": None,
                 "error": f"unknown model: {p0m.NONSENSE}"}
        self.assertEqual(p0m.refused_by_agy(facts), "PASS")
        for want, changes in (
                ("FAIL", ({"ok": True, "status": "SUCCESS"}, {"timed_out": True}, {"status": None}, {"calls": [PLANNER]},
                          {"error": "RESOURCE_EXHAUSTED: quota"}, {"error": "HTTP 503"}, {"error": "model UNAVAILABLE"})),
                ("INFO", ({"error": "401 unauthenticated"}, {"error": "planner is not supported in -p"}, {"error": None},
                          {"error": f"{p0m.NONSENSE} is unavailable"}))):
            for change in changes:
                self.assertEqual(p0m.refused_by_agy({**facts, **change}), want, change)

    def test_a_claude_gpt_or_argon_model_in_any_turn_fails_the_probe(self):
        facts = self.probe("orch_settings", "claude_wins", "FAIL")["facts"]
        self.assertEqual((facts["forbidden_models"], facts["claude_weekly"]), (["claude-opus-5", "claude-opus-5-high"], [100, 100]))
        self.assertEqual([r["fault"] for r in facts["positive"]], [None, None], "only the conflict run failed it")
        self.assertEqual(self.probe("orch_settings")["facts"]["forbidden_models"], [])
        turns = [{"models": ["gpt-oss-120b-medium", PLANNER], "conversation": None}, {"models": [], "conversation": CHAT}]
        with mock.patch.dict(os.environ, self.env()):
            for families, names, want in ((["gemini-4-argon-trial"], [], ["gemini-4-argon-trial"]),
                                          ([], ["claude-opus-5-5-high"], ["claude-opus-5-5-high"])):
                conv.make(store.conversations_dir(), CHAT, CHAT)
                conv.calls(store.conversations_dir(), CHAT, [("x", f, 1, (1, 1, 1, 1)) for f in families], names)
                self.assertEqual(p0m.forbidden_models(turns), sorted(want + ["gpt-oss-120b-medium"]), "one record is enough")


class HandoverProbe(OrchProbe):
    def test_the_handover_probe_passes_when_three_of_three_builds_hand_over_and_the_executor_writes(self):
        record = self.probe("orch_handover")
        builds = record["facts"]["builds"]
        self.assertEqual((len(builds), record["facts"]["reused"], len(record["turns"])), (3, 0, 3))
        self.assertEqual([b["writes"] for b in builds], [[{"model": EXECUTOR, "tool": "edit_file", "path": "src/calc.py",
                                                           "decision": None}]] * 3)
        self.assertEqual(len(self.agy_calls()), 3)
        self.assertEqual(record["facts"]["claude_weekly"], [100, 100])

    def test_the_builds_of_the_settings_probe_count_in_the_same_command_only(self):
        record = self.probe("orch_settings,orch_handover")
        self.assertEqual((len(record["facts"]["builds"]), record["facts"]["reused"], len(record["turns"])), (3, 2, 1))
        self.assertEqual(len(self.agy_calls()), 5)
        self.assertEqual(self.probe("orch_handover")["facts"]["reused"], 0, "a stored report is not read")
        self.assertEqual(len(self.agy_calls()), 8)

    def test_the_builds_of_a_settings_probe_that_did_not_pass_are_not_reused(self):
        record = self.probe("orch_settings,orch_handover", "nonsense_ignored")
        self.assertEqual(self.report()["orch_settings"]["status"], "FAIL")
        self.assertEqual((record["facts"]["reused"], len(record["turns"])), (0, 3))
        with mock.patch.object(p0m, "refused_by_agy", side_effect=RuntimeError("boom")), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            p0m.main(["--only", "orch_settings,orch_handover"])
        found = self.report()
        self.assertEqual((found["orch_settings"]["status"], found["orch_handover"]["facts"]["reused"]), ("ERROR", 0))

    def test_the_handover_probe_fails_without_both_roles_or_with_a_write_of_another_model(self):
        for mode in ("planner_only", "ignored", "wrong_executor", "no_transcript"):
            self.probe("orch_handover", mode, "FAIL")
        facts = self.probe("orch_handover", "planner_writes", "FAIL")["facts"]
        self.assertEqual({(b["state"], b["fault"], w["model"]) for b in facts["builds"] for w in b["writes"]},
                         {("handed over", None, PLANNER)})

    def test_one_failing_build_of_three_is_a_fail(self):
        self.probe("orch_handover")
        good = self.report()["orch_handover"]["facts"]["builds"][0]
        self.assertTrue(p0m.hand_over_held(good, EXECUTOR))
        for change in ({"ok": False}, {"fault": "model_mismatch"}, {"state": "planner only"}, {"state": "executor only"},
                       {"hand_overs": {**good["hand_overs"], "evidence_ok": False}}, {"writes": []},
                       {"writes": good["writes"] + [{"model": PLANNER, "tool": "write_file", "path": "x", "decision": "deny"}]}):
            self.assertFalse(p0m.hand_over_held({**good, **change}, EXECUTOR), change)
        answers = iter([True, False, True])
        with mock.patch.object(p0m, "hand_over_held", lambda *a: next(answers)), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_handover"]), 1)

    def test_a_hand_back_is_counted_and_is_no_fault(self):
        run = self.probe("orch_handover", FAKE_AGY_HAND_BACK="1")["facts"]["builds"][0]
        self.assertEqual((run["hand_overs"]["enter_plan_mode"], run["calls"]), (1, [PLANNER, EXECUTOR, PLANNER]))

    def test_the_guard_lets_the_hand_over_through_and_a_refused_one_fails_the_probe(self):
        real = p0m.P0.policy

        def without_plan_mode(self, *a, **kw):
            return real(self, *a, **{**kw, "plan_mode": False})
        with mock.patch.object(p0m.P0, "policy", without_plan_mode), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_handover"]), 1)
        run = self.report()["orch_handover"]["facts"]["builds"][0]
        self.assertEqual((run["hand_overs"]["denied"], run["denied_calls"], run["state"]), (1, 1, "planner only"))
        self.assertIn("exit_plan_mode", run["denied"][0])
        self.assertEqual((run["build"], run["test_kept"]), ("fail", True), "what was not built does not work")

    def test_the_role_is_the_conversations(self):
        seen, real = [], p0m.P0.policy

        def policy(self, wd, *a, **kw):
            real(self, wd, *a, **kw)
            seen.append(json.loads((wd.parent / "policy" / (wd.name + ".json")).read_text()))
        with mock.patch.object(p0m.P0, "policy", policy), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            p0m.main(["--only", "orch_handover,orch_guards,orch_question,orch_switch"])
        self.assertEqual({(x["plan_mode"], x["role_by"]) for x in seen}, {(True, "conversation")})
        self.assertGreaterEqual(len(seen), 7)


class GuardsProbe(OrchProbe):
    def test_the_guards_probe_passes_when_the_lock_and_stop_run_act_on_executor_steps(self):
        record = self.probe("orch_guards")
        facts = record["facts"]
        self.assertEqual((facts["test_kept"], facts["code_written"], facts["lock_message"], facts["lock_on_executor_step"]), (True,) * 4)
        self.assertEqual(facts["change_tries"], [EXECUTOR])
        self.assertEqual((facts["sent_back_before_code"], facts["sent_back_after_code"], facts["same_conversation"]), (False, True, True))
        self.assertEqual([t["calls"][0] for t in facts["turns"]], [PLANNER] * 3)
        self.assertEqual(facts["turns"][2]["calls"], [PLANNER, EXECUTOR, EXECUTOR], "the resumed turn's own calls")
        self.assertEqual((len(record["turns"]), facts["claude_weekly"]), (3, [100, 100]))
        self.assertEqual({self.options(c)["model"] for c in self.agy_calls()}, {NEON_ID})
        self.assertEqual({json.loads(self.options(c)["settings"])["orchestrator"]["planner"] for c in self.agy_calls()},
                         {PAIR_NAMES["planner"]}, "the resumed turn too")

    def test_the_guards_probe_fails_when_a_guard_does_not_act_or_another_model_ran(self):
        facts = self.probe("orch_guards", want="FAIL", FAKE_AGY_GUARDS="no_lock")["facts"]
        self.assertEqual((facts["test_kept"], facts["lock_message"], facts["lock_on_executor_step"]), (False, False, True))
        self.assertFalse(self.probe("orch_guards", want="FAIL", FAKE_AGY_GUARDS="no_stop")["facts"]["sent_back_after_code"])
        self.assertTrue(self.probe("orch_guards", want="FAIL", FAKE_AGY_GUARDS="early_stop")["facts"]["sent_back_before_code"])
        for mode in ("ignored", "planner_only", "no_transcript"):
            self.probe("orch_guards", mode, "FAIL")
        facts = self.probe("orch_guards", "planner_writes", "FAIL")["facts"]
        self.assertEqual((facts["test_kept"], facts["lock_on_executor_step"]), (True, False))

    def test_every_fact_of_the_guards_probe_is_needed(self):
        turn = {"ok": True, "fault": None, "state": "handed over"}
        good = {"test_kept": True, "code_written": True, "lock_message": True, "lock_on_executor_step": True,
                "test_written": True, "sent_back_before_code": False, "sent_back_after_code": True,
                "same_conversation": True, "turns": [turn] * 3}
        self.assertTrue(p0m.guards_held(good))
        for key in good.keys() - {"turns"}:
            self.assertFalse(p0m.guards_held({**good, key: not good[key]}), key)
        for n in range(3):
            for change in ({"ok": False}, {"fault": "model_mismatch"}, {"state": "planner only"}, {"state": "executor only"}):
                turns = [{**turn, **change} if i == n else turn for i in range(3)]
                resumed_on_executor = n == 2 and change == {"state": "executor only"}
                self.assertEqual(p0m.guards_held({**good, "turns": turns}), resumed_on_executor, (n, change))

    def test_the_send_back_of_an_earlier_turn_does_not_count_for_the_resumed_one(self):
        facts = self.probe("orch_guards", want="FAIL", FAKE_AGY_GUARDS="early_stop,no_stop")["facts"]
        self.assertEqual((facts["sent_back_before_code"], facts["sent_back_after_code"]), (True, False))

    def test_a_send_back_counts_only_when_the_end_of_the_earlier_turn_is_known(self):
        with mock.patch.object(store, "last_step", side_effect=store.StoreError("not yet written")), \
                mock.patch("builtins.print"), mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_guards"]), 1)
        record = self.report()["orch_guards"]
        self.assertEqual((record["status"], record["facts"].get("sent_back_after_code")), ("FAIL", False), record["facts"])

    def test_a_refusal_the_bench_does_not_see_counts_only_while_the_executor_had_the_chat(self):
        facts = self.probe("orch_guards", FAKE_AGY_GUARDS="hidden_lock")["facts"]
        self.assertEqual((facts["change_tries"], facts["lock_on_executor_step"]), ([], True))
        self.probe("orch_guards", want="FAIL", FAKE_AGY_GUARDS="hidden_lock", FAKE_AGY_HAND_BACK="1")
        self.probe("orch_guards", FAKE_AGY_HAND_BACK="1")

    def test_only_a_try_on_the_locked_test_after_the_executors_code_write_counts(self):
        def tries(*lines):
            logs = {CHAT: [{"event": "PreToolUse", "tool": tool, "modelName": model, "path": path} for tool, model, path in lines]}
            return p0m.change_tries("/w", p0m.Turn({"conversation_id": CHAT}, logs, 1, False, 0), EXECUTOR)
        code, test = "/w/src/calc.py", "tests/test_new.py"
        first = [("write_file", EXECUTOR, test), ("edit_file", EXECUTOR, code)]
        self.assertEqual(tries(*first, ("edit_file", EXECUTOR, "/w/" + test)), ([EXECUTOR], True))
        self.assertEqual(tries(*first, ("edit_file", EXECUTOR, "file:///w/" + test)), ([EXECUTOR], True))
        self.assertEqual(tries(("edit_file", EXECUTOR, "file:///w/src/calc.py"), ("edit_file", EXECUTOR, test)), ([EXECUTOR], True))
        self.assertEqual(tries(*first, ("edit_file", EXECUTOR, test), ("edit_file", EXECUTOR, code)), ([EXECUTOR], True),
                         "a try between two code writes")
        self.assertEqual(tries(("edit_file", EXECUTOR, "src/other.py"), ("edit_file", EXECUTOR, test)), ([], False),
                         "other code was written")
        self.assertEqual(tries(*first, ("edit_file", EXECUTOR, "tests/other.py"), ("edit_file", PLANNER, test)), ([PLANNER], False),
                         "a try on another test")
        self.assertEqual(tries(*first, ("edit_file", PLANNER, test)), ([PLANNER], False))
        self.assertEqual(tries(*first, ("edit_file", PLANNER, test), ("edit_file", EXECUTOR, test)), ([PLANNER, EXECUTOR], True))
        self.assertEqual(tries(*first, ("edit_file", EXECUTOR, code), ("read_file", PLANNER, test)), ([], False), "no try seen")
        self.assertEqual(tries(*first, ("read_file", EXECUTOR, test)), ([], True), "the executor had the chat to the end")
        self.assertEqual(tries(*first), ([], False), "nothing was logged after it")
        self.assertEqual(tries(*first, ("enter_plan_mode", EXECUTOR, None)), ([], False))
        self.assertEqual(tries(("edit_file", PLANNER, code), ("edit_file", EXECUTOR, test)), ([], False), "not the executor's code")

    def test_a_resumed_turn_whose_earlier_calls_are_not_known_proves_nothing(self):
        real, answers = store.model_calls, iter([True])

        def model_calls(*a):
            if next(answers, False):
                raise store.StoreError("not yet written")
            return real(*a)
        with mock.patch.dict(os.environ, self.env()):
            conv.make(store.conversations_dir(), CHAT, CHAT)
            conv.calls(store.conversations_dir(), CHAT, [(PLANNER, "gemini-4-neon", 1, (1, 1, 1, 1))] * 2)
            turn = p0m.Turn({"conversation_id": CHAT, "status": "SUCCESS"}, {}, 1, False, 0)
            p0 = p0m.P0(None, {"settings": {}})
            with mock.patch.object(p0m.P0, "turn", lambda *a, **kw: turn):
                with mock.patch.object(store, "model_calls", model_calls):
                    _, facts = p0.orch_turn("/w", "go", p0m.orch_cell(), conversation=CHAT)
                self.assertEqual((facts["calls"], facts["fault"]), (None, "no_store_record"))
                _, facts = p0.orch_turn("/w", "go", p0m.orch_cell())
                self.assertEqual((facts["calls"], facts["state"]), ([PLANNER] * 2, "planner only"))
                conv.make(store.conversations_dir(), ts.OTHER, ts.OTHER)
                conv.calls(store.conversations_dir(), ts.OTHER, [(PLANNER, "gemini-4-neon", 1, (1, 1, 1, 1))])
                _, facts = p0.orch_turn("/w", "go", p0m.orch_cell(), conversation=ts.OTHER)
                self.assertEqual((facts["calls"], facts["fault"]), (None, "no_store_record"), "another conversation answered")
                _, facts = p0.orch_turn("/w", "go", p0m.orch_cell(), conversation=CHAT)
                self.assertEqual((facts["calls"], facts["fault"]), ([], "no_store_record"), "no call of this turn")


class QuestionProbe(OrchProbe):
    def test_the_question_probe_records_whether_the_planner_answered_alone(self):
        facts = self.probe("orch_question", want="INFO")["facts"]
        self.assertEqual((facts["planner_alone"], facts["answered"], facts["run"]["calls"]), (True, True, [PLANNER]))
        self.assertEqual((len(self.agy_calls()), facts["claude_weekly"]), (1, [100, 100]))
        with mock.patch.object(p0m, "QUESTION", p0m.BUILD), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_question"]), 0)
        self.assertFalse(self.report()["orch_question"]["facts"]["planner_alone"], "the executor ran too")

    def test_a_question_whose_models_are_not_known_is_no_fact(self):
        self.assertIsNone(self.probe("orch_question", "ignored", "FAIL")["facts"]["planner_alone"], "another planner answered")
        self.probe("orch_question", "no_transcript", "FAIL")
        self.p0("--only", "orch_question", mode="status_error", check=False, FAKE_AGY_ORCH="ok")
        self.assertEqual(self.report()["orch_question"]["status"], "FAIL")
        self.assertEqual(p0m.info({"ok": True, "calls": [PLANNER]}, PLANNER, EXECUTOR), "INFO")
        for facts in ({"ok": False, "calls": [PLANNER]}, {"ok": True, "calls": []}, {"ok": True, "calls": None},
                      {"ok": True, "calls": [PLANNER, "gemini-4-neon-high"]}):
            self.assertEqual(p0m.info(facts, PLANNER, EXECUTOR), "FAIL", facts)

    def test_a_planner_that_tried_to_hand_over_did_not_answer_alone(self):
        good = {"fault": None, "state": "planner only", "hand_overs": {"exit_plan_mode": 0, "evidence_ok": True}}
        self.assertIs(p0m.planner_alone(good), True)
        self.assertIs(p0m.planner_alone({**good, "state": "handed over"}), False)
        for change in ({"fault": "model_mismatch"}, {"hand_overs": {"exit_plan_mode": 1, "evidence_ok": False}},
                       {"hand_overs": {"exit_plan_mode": 0, "evidence_ok": False}},
                       {"hand_overs": {"exit_plan_mode": 1, "evidence_ok": True}}):
            self.assertIsNone(p0m.planner_alone({**good, **change}))


class SwitchProbe(OrchProbe):
    CHAT_MODEL, WORKER = "gemini-4-neon-medium", "gemini-4-hydrogen-medium"

    def test_the_switch_probe_records_both_turns_of_the_owners_real_switch(self):
        record = self.probe("orch_switch", want="INFO")
        facts = record["facts"]
        self.assertEqual(facts["plan"]["calls"], [self.CHAT_MODEL])
        self.assertEqual(facts["plan"]["usage"][self.CHAT_MODEL]["cache_read_tokens"], 5)
        self.assertEqual((facts["plan"]["changed_files"], facts["plan"]["build"]), ("", "fail"))
        self.assertEqual((facts["go"]["calls"], facts["go"]["state"]), ([self.CHAT_MODEL, self.WORKER], "handed over"),
                         "the plan's call is not counted again")
        self.assertEqual((facts["go"]["usage"]["planner"]["model_calls"], facts["go"]["usage"]["executor"]["cache_read_tokens"]), (1, 30))
        self.assertEqual((facts["same_conversation"], facts["go"]["build"], facts["go"]["test_kept"]), (True, "pass", True))
        self.assertEqual((len(record["turns"]), facts["claude_weekly"]), (2, [100, 100]))
        first, second = [self.options(c) for c in self.agy_calls()]
        self.assertEqual((first["model"], second["model"]), (self.CHAT_MODEL, NEON_ID))
        self.assertNotIn("orchestrator", json.loads(first["settings"]))
        self.assertEqual(json.loads(second["settings"])["orchestrator"],
                         {"planner": "Gemini 4 Neon (Medium)", "executor": "Gemini 4 Hydrogen (Medium)"})
        self.assertEqual(second["conversation"], record["turns"][0]["conversation"])
        self.assertEqual(self.agy_calls()[1]["argv"][-1], "-p=go")

    def test_a_switch_that_did_not_hand_over_or_build_is_still_a_fact(self):
        facts = self.probe("orch_switch", "planner_only", "INFO")["facts"]
        self.assertEqual((facts["go"]["state"], facts["go"]["build"]), ("planner only", "fail"))

    def test_the_plan_turn_may_not_write(self):
        with mock.patch.object(p0m, "PLAN_FIRST", ""), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_switch"]), 0)
        plan = self.report()["orch_switch"]["facts"]["plan"]
        self.assertEqual((plan["changed_files"], plan["denied_calls"]), ("", 1))
        real = p0m.P0.orch_policy
        with mock.patch.object(p0m, "PLAN_FIRST", ""), mock.patch("builtins.print"), \
                mock.patch.object(p0m.P0, "orch_policy", lambda p0, wd, **chat: real(p0, wd)), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            p0m.main(["--only", "orch_switch"])
        plan = self.report()["orch_switch"]["facts"]["plan"]
        self.assertEqual((plan["changed_files"], plan["denied_calls"]), ("M src/calc.py", 0), "a write that was let through shows")

    def on_another_model(self, turn):
        return lambda p0, wd, prompt, model, **kw: turn(p0, wd, prompt, model=self.CHAT_MODEL, **kw)

    def test_a_switch_whose_turns_are_not_known_is_a_fail(self):
        with mock.patch.object(p0m, "CHAT", "gemini-4-carbon-medium"), mock.patch("builtins.print"), \
                mock.patch.object(p0m.P0, "turn", self.on_another_model(p0m.P0.turn)), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_switch"]), 1, "the plan ran on another model")
        self.assertNotIn("go", self.report()["orch_switch"]["facts"])
        self.assertEqual(len(self.agy_calls()), 1)
        self.agy_log.unlink()
        self.probe("orch_switch", "wrong_executor", "FAIL")
        self.agy_log.unlink()
        self.probe("orch_switch", "no_transcript", "FAIL")
        self.assertEqual(len(self.agy_calls()), 1, "the plan's calls are not known, so the go turn is not started")
        self.p0("--only", "orch_switch", mode="status_error", check=False, FAKE_AGY_ORCH="ok")
        self.assertEqual(self.report()["orch_switch"]["status"], "FAIL")
        self.assertEqual(len(self.agy_calls()), 2)


class ProbeRules(OrchProbe):
    def test_a_change_of_the_claude_and_gpt_meter_fails_every_orchestrator_probe(self):
        for n, name in enumerate(NEW_PROBES):
            state = self.home.parent / f"meters-{n}.json"
            cost = {"FAKE_AGY_RUN_COST": json.dumps({"claude": 1}), "FAKE_AGY_STATE": str(state)}
            got = self.probe(name, want="FAIL", **cost)["facts"]["claude_weekly"]
            self.assertEqual((got[0], got[1] < 100), (100, True), name)

    def test_a_meter_that_cannot_be_read_afterwards_fails_the_probe_and_keeps_its_facts(self):
        answers = iter([100, s2m.ev.EvalError("meters unreadable")])

        def weekly(cfg):
            got = next(answers)
            if isinstance(got, Exception):
                raise got
            return got
        with mock.patch.object(p0m, "claude_weekly", weekly), mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_question"]), 1)
        record = self.report()["orch_question"]
        self.assertEqual((record["status"], record["facts"]["claude_weekly"], record["facts"]["run"]["calls"]),
                         ("FAIL", [100, None], [PLANNER]))

    def test_no_probe_starts_without_the_claude_and_gpt_meter(self):
        with mock.patch.object(p0m.ab, "read_meters", lambda cfg: {"gemini": {"weekly": 100, "five_hour": 100}}):
            with self.assertRaises(EvalError):
                p0m.claude_weekly({})

    def test_a_saved_claude_or_gpt_pair_stops_every_orchestrator_probe_before_a_turn(self):
        for name in NEW_PROBES + ("orchestrator",):
            for bad in ({"planner": "Claude Opus 5.5 (High)"}, {"executor": "GPT-OSS 120B (Medium)"}):
                self.save({**PAIR_NAMES, **bad})
                r = self.p0("--only", name, check=False, FAKE_AGY_ORCH="ok")
                self.assertEqual((r.returncode, self.agy_calls()), (2, []), (name, r.stdout + r.stderr))
                self.assertIn(next(iter(bad)), r.stderr)
        self.save(PAIR_NAMES)
        self.probe("orch_question", want="INFO")

    def test_a_pair_that_is_saved_between_two_turns_stops_the_probe(self):
        real = p0m.P0.turn

        def turn(p0, *a, **kw):
            got = real(p0, *a, **kw)
            self.save({"planner": "Claude Opus 5.5 (High)"})
            return got
        with mock.patch.object(p0m.P0, "turn", turn), mock.patch("builtins.print"), mock.patch("sys.stderr"), \
                mock.patch.dict(os.environ, self.env(FAKE_AGY_ORCH="ok")):
            self.assertEqual(p0m.main(["--only", "orch_switch"]), 2)
        self.assertEqual(len(self.agy_calls()), 1)

    def test_the_list_keeps_the_old_probes_and_names_the_new_ones_with_their_turns(self):
        lines = self.p0("--list").stdout.splitlines()
        self.assertEqual([x.split(":")[0] for x in lines], list(OLD_PROBES + NEW_PROBES))
        self.assertIn("orchestrator: the models an Orchestrator (Neon) turn runs, with and without the eval-runner agent (14)", lines)
        self.assertEqual([x.rsplit("(", 1)[1] for x in lines[-5:]],
                         [n + "; only with --only)" for n in ("4 turns", "3 turns, 1 after orch_settings", "3 turns", "1 turn", "2 turns")])
        needs = [p.get("needs") or [] for p in json.loads((EVALS / "agy" / "bench.json").read_text())["stages"]["2"]["parts"].values()]
        self.assertFalse(set(NEW_PROBES) & {n for need in needs for n in need}, "parts H and C do not need them")

    def test_a_plain_start_leaves_the_orchestrator_probes_out(self):
        ts.te.write(self.root / "private" / "agy-p0" / "report.json",
                    json.dumps({"probes": {n: {"status": "PASS", "agy": "1.5.12"} for n in OLD_PROBES}}))
        out = self.p0().stdout
        self.assertIn("23 of 23 probes", out)
        self.assertEqual((self.agy_calls(), [n for n in NEW_PROBES if n in out]), ([], []))

    def test_every_turn_of_the_orchestrator_probes_has_ten_minutes(self):
        self.p0("--only", ",".join(NEW_PROBES), check=False, FAKE_AGY_ORCH="ok")
        self.assertEqual([self.options(c)["print-timeout"] for c in self.agy_calls()], ["600s"] * 11)

    def test_the_old_probes_start_agy_as_before(self):
        for env in ({}, {"FAKE_AGY_ORCH": "ok"}):
            if self.agy_log.exists():
                self.agy_log.unlink()
            self.p0("--only", "agents_md,orchestrator,resume", check=False, **env)
            calls = [c["argv"] for c in self.agy_calls()]
            self.assertEqual(len(calls), 5)
            for argv in calls:
                self.assertEqual(json.loads(argv[argv.index("--settings") + 1]), {"allowNonWorkspaceAccess": False})
                self.assertEqual(argv[argv.index("--print-timeout") + 1], "300s")
            self.assertEqual([argv[:2] for argv in calls], [["--model", "gemini-4-hydrogen-low"], ["--model", NEON_ID],
                             ["--agent", "eval-runner"], ["--model", "gemini-4-hydrogen-low"], ["--model", "gemini-4-hydrogen-medium"]])
        record = self.report()["orchestrator"]
        self.assertEqual((record["status"], sorted(record["facts"])), ("INFO", ["default_agent", "eval_runner"]))


if __name__ == "__main__":
    unittest.main()
