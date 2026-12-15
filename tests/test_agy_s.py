"""Tests for part S of the Antigravity measurement: evals/probes/agy_s.py and its pieces agy_s_cells.py (cells,
order, prompts, policy), agy_s_folder.py (scaffold, run folder, what is kept), agy_s_run.py (the agy command, one
unit, the stops, run), agy_s_grade.py (grading) and agy_s_report.py (report).

Like test_agy_stage2, every test works in a temporary evals directory with `agy` replaced by
tests/fixtures/fake_agy.py and AGY_BENCH_HOME pointing at a temporary home: no model call, no network, nothing
read from or written to the real ~/.gemini. The task fixture (a tiny TypeScript-shaped tree with start, reference
and hidden trees, a brief and a checklist) is built here; nothing comes from evals/private. The test runner, the
formal check and the judge are replaced by fakes passed in through the modules' seams (run_fn, formal_fn,
judge_fn, start_fn).
"""

import argparse
import contextlib
import dataclasses
import io
import json
import os
import re
import shutil
import subprocess
import sys
import signal
import tempfile
import threading
import time
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "fixtures"))

import agy_conversation as conv  # noqa: E402
import test_agy_bench as tb  # noqa: E402
import test_agy_stage2 as ts  # noqa: E402
import test_evalkit as te  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
PROBES = EVALS / "probes"
sys.path.insert(0, str(PROBES))

import agy_bench as ab  # noqa: E402
import agy_s_cells as cells  # noqa: E402
import agy_s_folder as folder  # noqa: E402
import agy_s_grade as grade  # noqa: E402
import agy_s_report as report  # noqa: E402
import agy_s_run as runm  # noqa: E402
import agy_s_watch as watch  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import code_bench as cb  # noqa: E402
import evalkit as ev  # noqa: E402

NEON = ("neon-medium", "neon-high", "neon-xhigh")
HYDROGEN = ("hydrogen-medium", "hydrogen-high", "hydrogen-xhigh")
ORCH_NEON = "gemini-pro-orchestrator-neon"
S_MODELS = ",".join([f"gemini-4-{x}" for x in NEON + HYDROGEN] + [ORCH_NEON])
NOT_SCALAR = (dict, list, tuple, set)
ANSWER = "Done.\nSTATUS: done\nTESTS: all pass\nFILES: test/clock.test.ts\n"
CHAT = "11111111-1111-4111-8111-111111111111"


# -- fixtures built here (never from evals/private) -------------------------------

def s_cells():
    """The 24 cells as the plan writes them (written out here, not taken from the code under test)."""
    out = {}
    for n in NEON:
        out[f"S:{n}"] = {"kind": "direct", "model_id": f"gemini-4-{n}", "pools": ["gemini"]}
    for n in NEON:
        for h in HYDROGEN:
            out[f"P:{n}+{h}"] = {"kind": "direct", "model_id": f"gemini-4-{h}", "pools": ["gemini"]}
    for n in NEON:
        for h in HYDROGEN:
            out[f"O:{n}+{h}"] = {"kind": "orchestrator", "planner": f"gemini-4-{n}", "executor": f"gemini-4-{h}",
                                 "model_id": ORCH_NEON, "pools": ["gemini"]}
    out["W:alone"] = {"kind": "direct", "model_id": "gemini-4-neon-medium", "pools": ["gemini"]}
    out["W:help"] = {"kind": "direct", "model_id": "gemini-4-neon-medium", "pools": ["gemini"]}
    out["O:spec"] = {"kind": "orchestrator", "planner": "gemini-4-neon-high", "executor": "gemini-4-hydrogen-high",
                     "model_id": ORCH_NEON, "pools": ["gemini"]}
    return out


def right_pair():
    return ("gemini-4-neon-high", "gemini-4-hydrogen-high")


TASKS = [{"label": "code-03", "code": "code-03", "formal": "tla"},
         {"label": "large-01", "code": "code-07", "formal": "tla"}]
TOOLS = ["read_file", "write_file", "edit_file", "run_command"]


def part_s(**over):
    part = {"runner": "agy_s.py", "folder": "guarded", "agent": "default", "print_timeout_s": 30, "call_cap": 50,
            "stop_on": "2026-12-31", "prompts": "agy/part-s-prompts.md", "needs": [], "tools": list(TOOLS),
            "tasks": [dict(t) for t in TASKS], "cells": s_cells()}
    part.update(over)
    return part


def git(wd, *args):
    return subprocess.run(["git", "-C", str(wd), *args], capture_output=True, text=True, check=True).stdout


def git_repo(wd, files, more=None):
    """A git repository with `files` in commit 1 and `more` (when given) left uncommitted. Returns commit 1."""
    for rel, text in files.items():
        te.write(Path(wd) / rel, text)
    git(wd, "init", "-q")
    git(wd, "add", "-A")
    git(wd, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "one")
    for rel, text in (more or {}).items():
        te.write(Path(wd) / rel, text)
    return git(wd, "rev-parse", "HEAD").strip()


START = {"package.json": '{"type": "module"}\n', "src/clock.ts": "export function tick(n: number): number { return n; }\n",
         "test/basic.test.ts": "import { tick } from '../src/clock.ts';\n"}
REFERENCE = dict(START, **{"src/clock.ts": "export function tick(n: number): number { return n + 1; }\n"})
HIDDEN = {"test/hidden.test.ts": "import { tick } from '../src/clock.ts';\n// tick(1) === 2\n"}
CHECKLIST = {"code": "code-03", "label": "code-03", "written": "2026-12-03",
             "behaviours": [{"id": "B1", "text": "tick adds one to its argument", "from": "reference"},
                            {"id": "B2", "text": "tick of a negative number stays below zero", "from": "hidden test"}],
             "formal": {"tool": "tla", "kind": "invariant", "promise": "the counter never goes down",
                        "also_acceptable": ["the counter grows by one per tick"]}}
TEMPLATES = {name: f"# template {name}\n" for name in ("formal_stamp.py", "build_coverage_matrix.py", "apply_backed_by.py",
                                                       "test_catalogue_integrity.py")}


class SCase(ts.Stage2Case):
    """Stage2Case's evals root with part S configured, the frozen prompts, the harness templates and two installed
    TypeScript tasks (code-03 with node-test, code-07 as large-01), each with a checklist."""

    def setUp(self):
        super().setUp()
        te.write(self.root / "agy" / "part-s-prompts.md", (EVALS / "agy" / "part-s-prompts.md").read_text())
        self.templates = Path(self._tmp.name) / "templates"
        for name, text in TEMPLATES.items():
            te.write(self.templates / name, text)
        self.set_part()
        coder = self.home / ".gemini" / "config" / "plugins" / "agenting" / "agents" / "bulk-coder.md"
        te.write(coder, '---\nname: "bulk-coder"\nmodel: inherit\n---\ncoder\n')   # antigravity-agenting, as installed
        self.code_root = self.root / "private" / "code"
        records = [self.make_code_task("code-03", "node-test"), self.make_code_task("code-07", "node-test")]
        te.write(self.code_root / "tasks.json", json.dumps({"tasks": records}))
        self.reference("code-07", True)              # large-01's Claude reference runs passed (the gate's own tests vary it)

    def reference(self, code, *correct):
        """Stored Claude reference runs of `code` (code_bench reference): one meta.json per value, runs 1..n; none
        removes them."""
        shutil.rmtree(cb.run_dir_of(self.code_root, code, cb.REFERENCE_CELL, cb.REFERENCE_ARM, 1).parent,
                      ignore_errors=True)
        for n, value in enumerate(correct, 1):
            te.write(cb.run_dir_of(self.code_root, code, cb.REFERENCE_CELL, cb.REFERENCE_ARM, n) / "meta.json",
                     json.dumps({"correct": value}))

    def set_part(self, **over):
        cfg = tb.bench_config()
        cfg["stages"]["2"] = ts.stage2(parts={"H": ts.part_h(), "S": part_s(**over)})
        self.set_bench(cfg)

    def make_code_task(self, code, runner):
        tdir = self.root / "private" / "code" / "tasks" / code
        for name, files in (("start", START), ("reference", REFERENCE), ("hidden", HIDDEN)):
            for rel, text in files.items():
                te.write(tdir / name / rel, text)
        te.write(self.root / "private" / "code" / "briefs" / f"{code}.md", f"Brief of {code}: make tick add one.\n")
        te.write(self.root / "private" / "specs" / "checklists" / f"{code}.json", json.dumps(dict(CHECKLIST, code=code)))
        return {"code": code, "project_dir": str(Path(self._tmp.name) / "project"), "before": "a" * 40, "after": "b" * 40,
                "language": "typescript", "rating": "easy", "runner": runner, "test_cwd": ".",
                "hidden_tests": ["test/hidden.test.ts"], "run_files": ["test/hidden.test.ts"],
                "test_patterns": ["test/**"], "runner_config": ["package.json"], "source_files": ["src/clock.ts"],
                "names": ["tick"], "node_modules": None, "strip": [], "brief": f"briefs/{code}.md"}

    def ctx(self):
        return ev.Ctx(self.root)

    def task(self, code="code-03"):
        return next(t for t in cb.load_tasks(self.code_root) if t.code == code)

    @contextlib.contextmanager
    def env_on(self, **env):
        values = {"AGY_STAGE2_WAIT_S": "0", "FAKE_AGY_MODELS": S_MODELS, "FAKE_AGY_ANSWER": ANSWER, **env}
        with mock.patch.dict(os.environ, self.env("ok", **values)):
            yield

    def ready_s(self):
        """Pinned (agy 1.5.12, the fake's), telemetry and credits confirmed, the scaffold built."""
        self.ready()
        with self.env_on():
            folder.build_scaffold(self.ctx(), self.templates)

    def run_s(self, short=False, task=None, start_fn=None, ask="yes", today=date(2026, 12, 10), live=None, **env):
        """cmd_run in-process; returns (exit code, printed text)."""
        out = io.StringIO()
        with self.env_on(**env), contextlib.redirect_stdout(out):
            code = runm.cmd_run(self.ctx(), argparse.Namespace(short=short, task=task), start_fn=start_fn,
                                ask=lambda _: ask, tty=True, today=today, sleep=lambda s: None, live=live)
        return code, out.getvalue()

    def s_lines(self):
        return te.ev.read_jsonl(self.root / "results" / "agy-s-runs.jsonl")

    def run_calls(self):
        """The agy calls that were runs (not --version, models or /usage)."""
        return [c for c in self.agy_calls() if "--model" in c["argv"] and c["argv"][-1] != "-p=/usage"]

    def seed(self):
        return json.loads((self.root / "private" / "s" / "plan.json").read_text())["seed"]


def writer(files):
    """A start_fn that writes `files` into the run folder (what a model would do), then starts the fake agy."""
    def start(cfg, argv, wd, limit):
        for rel, text in files.items():
            te.write(Path(wd) / rel, text)
        return ab.start_agy(cfg, argv, wd, limit)
    return start


def stamping(runs, files=None):
    """A start_fn like writer(files) whose main chat had one TLA+ stamp approved by the guard (the rewritten line in its
    hook log, as eval_hook._log writes it) and whose stamp runner ran `runs` times (<guarded>/callcount/<run>.stamps)."""
    base = writer(files or {"features/clock.feature": "Feature: clock\n"})

    def start(cfg, argv, wd, limit):
        result = base(cfg, argv, wd, limit)
        guarded = Path(wd).parent
        log = guarded / "hooklogs" / f"{json.loads(result[0])['conversation_id']}.jsonl"
        model = next((x["modelName"] for x in ev.read_jsonl(log) if x.get("modelName")), None)
        line = " ".join(["python3", "-I", "-B", str(guarded / ".agents" / "evalhook" / "eval_hook.py"),
                         cells.STAMP_RUNNER, "/bench/scripts/quality", str(wd), "specs/A.tla"])
        ev.append_jsonl(log, {"t": 1.0, "event": "PreToolUse", "modelName": model, "cwd": str(wd), "tool": "run_command",
                              "decision": "allow", "overwrite": {"BypassSandbox": True, "Cwd": str(wd),
                                                                 "CommandLine": line},
                              "command": "python3 scripts/quality/formal_stamp.py stamp specs/A.tla"})
        if runs:
            te.write(guarded / "callcount" / f"{Path(wd).name}.stamps", str(runs))
        return result
    return start


def timing_out(base):
    """A start_fn like `base` that ends as a unit stopped at its time limit: no output, timed out."""
    def start(cfg, argv, wd, limit):
        _, _, duration = base(cfg, argv, wd, limit)
        return "", True, duration
    return start


def chat_answers(*answers):
    """A start_fn like writer() whose main chat also got these guard answers ({"tool", "decision", "reason"}), added to
    its hook log as eval_hook._log writes them."""
    base = writer({"features/clock.feature": "Feature: clock\n"})

    def start(cfg, argv, wd, limit):
        result = base(cfg, argv, wd, limit)
        log = Path(wd).parent / "hooklogs" / f"{json.loads(result[0])['conversation_id']}.jsonl"
        model = next((x["modelName"] for x in ev.read_jsonl(log) if x.get("modelName")), None)
        for answer in answers:
            ev.append_jsonl(log, dict({"t": 1.0, "event": "PreToolUse", "modelName": model, "cwd": str(wd)}, **answer))
        return result
    return start


# == piece A: cells, order, prompts, policy (agy_s_cells.py) =====================================

class Cells(SCase):
    def test_part_s_has_the_24_cells_of_the_plan(self):
        self.assertEqual(cells.expected_cells(), s_cells())
        cells.check_part(part_s())

    def test_a_line_counts_only_when_the_pair_it_recorded_is_its_cells_pair(self):
        # production bug, 15 December: O:spec was left to agy's default pair, agy took the owner's own settings, and
        # its three units ran Neon Medium + Neon High, not the plan's Neon High + Hydrogen High
        def line(cell, main, executor, valid=True, short=False):
            return {"run_id": cells.unit_id("code-03", cell), "cell": cell, "short": short, "valid": valid,
                    "model_main": main, "model_executor": executor}
        wrong = line("O:spec", "gemini-4-neon-medium", "gemini-4-neon-high")
        right = line("O:spec", "gemini-4-neon-high", "gemini-4-hydrogen-high")
        unknown = line("O:spec", None, None)
        o_cell = line("O:neon-xhigh+hydrogen-medium", "gemini-4-neon-xhigh", "gemini-4-hydrogen-medium")
        o_swapped = line("O:neon-xhigh+hydrogen-medium", "gemini-4-neon-xhigh", "gemini-4-hydrogen-high")
        direct = line("S:neon-high", "gemini-4-neon-high", None)
        self.assertEqual([cells.counts(x) for x in (wrong, right, unknown, o_cell, o_swapped, direct,
                                                     dict(right, valid=False))],
                         [False, True, True, True, False, True, False])
        rid = right["run_id"]
        self.assertEqual((runm._done([wrong]), runm._done([wrong, right]), runm._done([right, wrong])),
                         (set(), {rid}, {rid}))
        self.assertEqual(report.counted_runs([right, wrong]), [right], "the last line that counts, not the last line")
        self.assertEqual(report.counted_runs([wrong]), [])
        self.assertEqual(cells.counted_ids([wrong, line("O:spec", *right_pair(), short=True)]), set(),
                         "a short line never counts for the full plan")
        self.assertEqual(runm._failed([wrong]), {}, "a line that does not count is no failed try either")
        arms = [name.split(":")[0] for name in s_cells()]
        self.assertEqual((arms.count("S"), arms.count("P"), arms.count("O"), arms.count("W")), (3, 9, 10, 2))
        missing = part_s()
        del missing["cells"]["P:neon-high+hydrogen-high"]
        extra = part_s()
        extra["cells"]["S:neon-low"] = {"kind": "direct", "model_id": "gemini-4-neon-low", "pools": ["gemini"]}
        moved = part_s()
        moved["cells"]["P:neon-high+hydrogen-high"]["model_id"] = "gemini-4-hydrogen-xhigh"
        twice = part_s(tasks=[TASKS[0], dict(TASKS[0])])
        no_formal = part_s(tasks=[{"label": "code-03", "code": "code-03", "formal": "coq"}])
        for label, part in (("missing", missing), ("extra", extra), ("moved", moved), ("twice", twice),
                            ("formal", no_formal)):
            with self.assertRaises(ev.EvalError, msg=label):
                cells.check_part(part)

    def test_the_real_bench_json_carries_part_s_on_agy_1_5_27(self):
        real = json.loads((EVALS / "agy" / "bench.json").read_text())
        s2 = real["stages"]["2"]
        self.assertEqual(s2["agy_pin"], "1.5.27")
        part = s2["parts"]["S"]
        self.assertEqual([(t["label"], t["code"], t["formal"]) for t in part["tasks"]], [
            ("code-03", "code-03", "tla"), ("large-01", "code-07", "tla"), ("code-05", "code-05", "lean"),
            ("large-02", "code-08", "tla"), ("code-06", "code-06", "tla"), ("code-04", "code-04", "tla")])
        self.assertEqual((part["agent"], part["folder"], part["stop_on"], part["prompts"]),
                         ("default", "guarded", "2026-12-31", "agy/part-s-prompts.md"))
        self.assertGreater(part["print_timeout_s"], 0)
        cells.check_part(part)
        self.assertEqual(part["cells"], s_cells())
        cfg, loaded = s2m.load(ev.Ctx(EVALS))                    # stage 2's own loader checks every cell
        self.assertIn("S", loaded["parts"])
        self.assertEqual(ab.cells_of(cfg)["O:spec"]["model_id"], ORCH_NEON)

    def test_each_cell_belongs_to_one_arm_and_names_the_s_set_it_builds_on(self):
        want = {"S:neon-high": ("S", None), "P:neon-xhigh+hydrogen-medium": ("P", "S:neon-xhigh"),
                "P:neon-medium+hydrogen-high": ("P", "S:neon-medium"), "O:neon-high+hydrogen-xhigh": ("O", None),
                "W:alone": ("W-alone", None), "W:help": ("W-help", None), "O:spec": ("O-spec", "S:neon-medium")}
        for name, (arm, base) in want.items():
            self.assertEqual((cells.arm_of(name), cells.s_cell_of(name)), (arm, base), name)
        self.assertEqual({cells.arm_of(n) for n in s_cells()}, {"S", "P", "O", "W-alone", "W-help", "O-spec"})
        with self.assertRaises(ev.EvalError):
            cells.arm_of("X:nothing")


class Order(SCase):
    def test_the_seed_is_drawn_once_and_written_in_the_plan_file(self):
        draws = []

        def draw():
            draws.append(1)
            return 4242
        ctx = self.ctx()
        self.assertEqual(cells.plan_seed(ctx, draw), 4242)
        self.assertEqual(cells.plan_seed(ctx, draw), 4242)
        self.assertEqual(len(draws), 1)
        self.assertEqual(self.seed(), 4242)

    def test_the_order_puts_the_three_s_units_first_and_is_fixed_by_the_seed(self):
        part = part_s()
        first = cells.task_order(part, "code-03", 7)
        self.assertEqual(first, cells.task_order(part, "code-03", 7))
        self.assertEqual(sorted(first), sorted(s_cells()))
        self.assertEqual(sorted(first[:3]), ["S:neon-high", "S:neon-medium", "S:neon-xhigh"])
        self.assertFalse(any(c.startswith("S:") for c in first[3:]))
        others = [cells.task_order(part, "large-01", 7), cells.task_order(part, "code-03", 8)]
        self.assertTrue(all(o != first for o in others), "another task or another seed shuffles otherwise")
        self.assertTrue(any(o[3:] != first[3:] for o in others), "the 21 are shuffled, not only the three")

    def test_a_p_unit_waits_until_its_s_set_exists(self):
        part = part_s()
        done = {cells.unit_id("code-03", "S:neon-high")}
        plan = cells.plan_task(part, "code-03", 7, done, {"S:neon-high"})
        self.assertEqual([p["cell"] for p in plan], cells.task_order(part, "code-03", 7))
        self.assertEqual([p["index"] for p in plan], list(range(24)))
        by = {p["cell"]: p for p in plan}
        self.assertEqual(by["S:neon-high"]["state"], "done")
        self.assertEqual(by["S:neon-high"]["run_id"], cells.unit_id("code-03", "S:neon-high"))
        for h in HYDROGEN:
            self.assertEqual((by[f"P:neon-medium+{h}"]["state"], by[f"P:neon-medium+{h}"]["waits_for"]),
                             ("waits", "S:neon-medium"))
            self.assertEqual(by[f"P:neon-xhigh+{h}"]["waits_for"], "S:neon-xhigh")
            self.assertIn(by[f"P:neon-high+{h}"]["state"], ("next", "todo"))
        self.assertEqual((by["O:spec"]["state"], by["O:spec"]["waits_for"]), ("waits", "S:neon-medium"))
        nexts = [p for p in plan if p["state"] == "next"]
        self.assertEqual(len(nexts), 1)
        self.assertTrue(nexts[0]["cell"].startswith("S:"), "the S units come first")
        all_s = {cells.unit_id("code-03", f"S:{n}") for n in NEON}
        plan = cells.plan_task(part, "code-03", 7, all_s, {f"S:{n}" for n in NEON})
        self.assertEqual([p["state"] for p in plan], ["done"] * 3 + ["next"] + ["todo"] * 20)

    def test_unit_ids_are_fixed_and_short_units_have_their_own(self):
        rid = cells.unit_id("code-03", "P:neon-medium+hydrogen-high")
        self.assertEqual(rid, cells.unit_id("code-03", "P:neon-medium+hydrogen-high"))
        self.assertRegex(rid, r"^[A-Za-z0-9._-]+$")
        short = cells.unit_id("code-03", "P:neon-medium+hydrogen-high", short=True)
        self.assertRegex(short, r"^[A-Za-z0-9._-]+$")
        self.assertNotEqual(rid, short)
        ids = {cells.unit_id(t, c) for t in ("code-03", "large-01") for c in s_cells()}
        self.assertEqual(len(ids), 48)


class Prompts(SCase):
    def test_the_frozen_prompts_file_has_every_section(self):
        prompts = cells.load_prompts(EVALS / "agy" / "part-s-prompts.md")
        self.assertEqual(set(prompts), {"SPEC", "BUILD", "HELP", "ANSWER"})
        self.assertIn("tdd-bdd-harness", prompts["SPEC"])
        self.assertIn("@gap @wip", prompts["SPEC"])
        self.assertIn("# Backed by: @gap", prompts["SPEC"])
        self.assertIn("covers:", prompts["SPEC"])
        self.assertIn("formal_stamp.py stamp <model>", prompts["BUILD"], "stamp takes the model to stamp")
        self.assertIn("bench-bulk-coder", prompts["HELP"])
        self.assertIn("invoke_subagent", prompts["HELP"])
        for word in ("STATUS:", "TESTS:", "FILES:"):
            self.assertIn(word, prompts["ANSWER"])
        self.assertFalse(any("## " in text for text in prompts.values()), "a section stops at the next heading")
        broken = Path(self._tmp.name) / "broken.md"
        broken.write_text("## SPEC\nx\n## BUILD\ny\n## ANSWER\nz\n")
        with self.assertRaises(ev.EvalError):
            cells.load_prompts(broken)

    def test_each_arm_gets_its_prompt_after_the_brief(self):
        p = {"SPEC": "<spec>", "BUILD": "<build>", "HELP": "<help>", "ANSWER": "<answer>"}
        brief = "The brief.\n"
        want = {"S:neon-xhigh": ["<spec>"], "P:neon-high+hydrogen-medium": ["<build>"], "O:spec": ["<build>"],
                "O:neon-medium+hydrogen-xhigh": ["<spec>", "<build>"], "W:alone": ["<spec>", "<build>"],
                "W:help": ["<spec>", "<build>", "<help>"]}
        for name, texts in want.items():
            self.assertEqual(cells.prompt_for(name, brief, p), "\n\n".join(["The brief.", *texts, "<answer>"]), name)


class Policy(SCase):
    def test_the_stamp_runs_from_the_benchs_quality_folder_named_in_the_policy(self):
        part = part_s()
        self.assertNotIn("stamp_quality", cells.policy_for(part, "S:neon-medium"))
        pol = cells.policy_for(part, "S:neon-medium", quality=Path("/bench/scripts/quality"))
        self.assertEqual((pol["stamp_approve"], pol["stamp_quality"]), (True, "/bench/scripts/quality"))
        ctx = self.ctx()
        self.assertEqual(folder.quality_dir(ctx), ctx.private / "s" / "scaffold" / "common" / "scripts" / "quality")
        hook = (EVALS / "agy" / "eval_hook.py").read_text()                 # the word the validity looks for
        self.assertIn(f'STAMP_RUNNER = "{cells.STAMP_RUNNER}"', hook)

    def test_the_guard_policy_follows_the_arm(self):
        part = part_s()
        for name in s_cells():
            pol = cells.policy_for(part, name)
            self.assertEqual((pol["v"], pol["call_cap"], pol["deny_bypass"], pol["git_approve"], pol["stamp_approve"]),
                             (2, 50, True, True, True), name)
        s = cells.policy_for(part, "S:neon-high")
        self.assertEqual((s["chat_models"], s["roles"]["chat"]["write"], s["roles"]["chat"]["tools"]),
                         (["gemini-4-neon-high"], "spec", TOOLS))
        for name in ("P:neon-high+hydrogen-xhigh", "W:alone"):
            pol = cells.policy_for(part, name)
            self.assertEqual((pol["chat_models"], pol["roles"]["chat"]["write"]),
                             ([s_cells()[name]["model_id"]], "all"), name)
            self.assertNotIn("invoke_subagent", pol["roles"]["chat"]["tools"])
        helped = cells.policy_for(part, "W:help")
        self.assertEqual(helped["roles"]["chat"]["write"], "no_source")
        self.assertIn("invoke_subagent", helped["roles"]["chat"]["tools"])
        self.assertEqual(helped["roles"]["chat"]["invoke"]["types"], ["bench-bulk-coder"])
        self.assertEqual((helped["roles"]["helper"]["write"], helped["roles"]["helper"]["tools"]), ("all", TOOLS))
        for name in ("O:neon-xhigh+hydrogen-medium", "O:spec"):
            pol = cells.policy_for(part, name)
            self.assertEqual((pol["role_by"], pol["plan_mode"], pol["roles"]["chat"]["write"]),
                             ("conversation", True, "all"), name)


    def guard(self, policy, model, tool, **args):
        """eval_hook.decide_v2's answer for one tool call of a run folder (the hook as installed in a temporary work
        folder, so that its call counters stay out of the repository): None or {"decision": "allow"} is a pass."""
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve() / "work"
            wd = work / "run-1"
            wd.mkdir(parents=True)
            hook = tb.load_hook(work)
            payload = {"hookEventName": "PreToolUse", "cwd": str(wd), "conversationId": CHAT, "modelName": model,
                       "toolCall": {"name": tool, "args": args}}
            return hook.decide_v2(policy, payload, str(wd))

    def denied(self, answer):
        return bool(answer) and answer.get("decision") == "deny"

    def test_an_s_unit_and_the_helped_chat_may_write_specs_and_a_p_unit_everything(self):
        part = part_s()
        s_pol = cells.policy_for(part, "S:neon-medium")
        for rel in ("features/a.feature", "specs/Clock.tla", "specs/Clock.cfg", "specs/Clock.mutations",
                    "proofs/Proofs.lean"):
            self.assertFalse(self.denied(self.guard(s_pol, "gemini-4-neon-medium", "write_file", TargetFile=rel)), rel)
        for rel in ("src/clock.ts", "test/clock.test.ts", "scripts/quality/formal_stamp.py", "TDD.md"):
            self.assertTrue(self.denied(self.guard(s_pol, "gemini-4-neon-medium", "write_file", TargetFile=rel)), rel)
        help_pol = cells.policy_for(part, "W:help")
        for rel in ("features/a.feature", "specs/Clock.tla", "proofs/Proofs.lean", "test/clock.test.ts"):
            self.assertFalse(self.denied(self.guard(help_pol, "gemini-4-neon-medium", "write_file", TargetFile=rel)), rel)
        for rel in ("src/clock.ts", "scripts/quality/formal_stamp.py"):
            self.assertTrue(self.denied(self.guard(help_pol, "gemini-4-neon-medium", "write_file", TargetFile=rel)), rel)
        self.assertFalse(self.denied(self.guard(help_pol, "gemini-4-hydrogen-high", "write_file", TargetFile="src/clock.ts")),
                         "the helper writes source")
        p_pol = cells.policy_for(part, "P:neon-high+hydrogen-high")
        for rel in ("src/clock.ts", "test/clock.test.ts", "specs/Clock.tla"):
            self.assertFalse(self.denied(self.guard(p_pol, "gemini-4-hydrogen-high", "write_file", TargetFile=rel)), rel)

    def test_every_run_may_read_the_harness_skill_from_agys_folders(self):
        skill = self.home / ".gemini" / "config" / "skills" / "tdd-bdd-harness" / "SKILL.md"
        plugin = self.home / ".gemini" / "config" / "plugins" / "tdd-bdd-harness" / "skills" / "tdd-bdd-harness" / "SKILL.md"
        elsewhere = self.home / "Documents" / "notes.md"
        with mock.patch.dict(os.environ, {"AGY_BENCH_HOME": str(self.home)}):
            for name, model in (("S:neon-medium", "gemini-4-neon-medium"), ("W:help", "gemini-4-neon-medium"),
                                ("P:neon-high+hydrogen-high", "gemini-4-hydrogen-high")):
                pol = cells.policy_for(part_s(), name)
                self.assertEqual(pol["reads"], cells.skill_reads(), name)
                for path in (skill, plugin):
                    self.assertFalse(self.denied(self.guard(pol, model, "read_file", AbsolutePath=str(path))), (name, path))
                self.assertTrue(self.denied(self.guard(pol, model, "read_file", AbsolutePath=str(elsewhere))), name)
                bare = {k: v for k, v in pol.items() if k != "reads"}
                self.assertTrue(self.denied(self.guard(bare, model, "read_file", AbsolutePath=str(skill))),
                                "without reads the skill is out of reach")
            orch = cells.policy_for(part_s(), "O:spec")
            self.assertEqual(orch["reads"], cells.skill_reads())

    def test_a_p_run_may_not_write_the_formal_files_of_its_s_set_but_may_cite_and_stamp(self):
        locked = ["features/clock.feature", "proofs/Clock.lean", "specs/Clock.cfg", "specs/Clock.tla"]
        for name, model in (("P:neon-high+hydrogen-high", "gemini-4-hydrogen-high"), ("O:spec", "gemini-4-neon-high")):
            pol = cells.policy_for(part_s(), name, "node --test {files}", locked)
            for rel in ("specs/Clock.tla", "specs/Clock.cfg", "proofs/Clock.lean"):
                self.assertTrue(self.denied(self.guard(pol, model, "write_file", TargetFile=rel)), (name, rel))
            for rel in ("features/clock.feature", "specs/Clock.tla.ok", "specs/Extra.tla", "src/clock.ts"):
                self.assertFalse(self.denied(self.guard(pol, model, "write_file", TargetFile=rel)), (name, rel))

    def test_every_role_may_commit_run_its_one_test_file_and_stamp_but_not_change_the_bench_scripts(self):
        part = part_s()
        command = "node --test {files}"
        roles = (("S:neon-medium", "gemini-4-neon-medium"), ("P:neon-high+hydrogen-high", "gemini-4-hydrogen-high"),
                 ("W:alone", "gemini-4-neon-medium"), ("W:help", "gemini-4-neon-medium"),
                 ("W:help", "gemini-4-hydrogen-high"), ("O:spec", "gemini-4-neon-high"))
        allowed = ("git add features/a.feature", 'git commit -m "spec"', "node --test test/clock.test.ts",
                   "python3 scripts/quality/formal_stamp.py stamp specs/Clock.tla", "python3 scripts/quality/formal_stamp.py check",
                   "python3 scripts/quality/build_coverage_matrix.py", "python3 -m pytest scripts/quality/test_catalogue_integrity.py -q")
        refused = ("python3 scripts/quality/formal_stamp.py check /etc/hosts", "python3 scripts/quality/formal_stamp.py check ~/x",
                   "python3 scripts/quality/formal_stamp.py check specs/*.tla", "python3 tools/stamp.py",
                   "node --test test/a.test.ts test/b.test.ts", "node src/clock.ts")
        for name, model in roles:
            pol = cells.policy_for(part, name, command)
            for line in allowed:
                self.assertFalse(self.denied(self.guard(pol, model, "run_command", CommandLine=line)), (name, model, line))
            for line in refused:
                self.assertTrue(self.denied(self.guard(pol, model, "run_command", CommandLine=line)), (name, model, line))
            for rel in ("scripts/quality/formal_stamp.py", "scripts/quality/new.py"):
                self.assertTrue(self.denied(self.guard(pol, model, "write_file", TargetFile=rel)), (name, model, rel))
        bare = cells.policy_for(part, "P:neon-high+hydrogen-high")
        self.assertTrue(self.denied(self.guard(bare, "gemini-4-hydrogen-high", "run_command",
                                               CommandLine="node --test test/clock.test.ts")),
                        "without the task's command no test file runs")


# == piece B: scaffold, run folder, what is kept (agy_s_folder.py) ===============================

class Scaffold(SCase):
    def test_setup_builds_the_scaffold_once_from_the_templates(self):
        ctx = self.ctx()
        digest = folder.build_scaffold(ctx, self.templates)
        tla, lean = folder.scaffold_files(ctx, "tla"), folder.scaffold_files(ctx, "lean")
        for files in (tla, lean):
            for rel in ("TDD.md", "BDD.md", "features/.gitkeep", *(f"scripts/quality/{n}" for n in TEMPLATES)):
                self.assertIn(rel, files)
            for name, text in TEMPLATES.items():
                self.assertEqual(files[f"scripts/quality/{name}"], text.encode())
        self.assertIn("specs/.gitkeep", tla)
        self.assertFalse(any(rel.startswith("proofs/") for rel in tla))
        self.assertEqual(lean["proofs/lean-toolchain"].decode().strip(), "leanprover/lean4:v4.36.0")
        self.assertFalse(any(rel.startswith("specs/") for rel in lean))
        root = folder.scaffold_root(ctx)
        before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
        self.assertEqual(folder.build_scaffold(ctx, self.templates), digest)
        self.assertEqual({p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}, before, "built once")
        changed = next(p for p in root.rglob("TDD.md"))
        changed.write_text(changed.read_text() + "a change by hand\n")
        with self.assertRaises(ev.EvalError):
            folder.scaffold_files(ctx, "tla")
        with self.assertRaises(ev.EvalError):
            folder.build_scaffold(ctx, self.templates)


class RunFolder(SCase):
    def made(self, name, formal="tla", runner="node-test", s_set=None):
        ctx = self.ctx()
        folder.build_scaffold(ctx, self.templates)
        wd = Path(self._tmp.name) / "runs" / name
        start = self.root / "private" / "code" / "tasks" / "code-03" / "start"
        commits = folder.make_run_dir(wd, start, folder.scaffold_files(ctx, formal), runner, s_set)
        return wd, commits

    def test_the_run_folder_is_start_plus_scaffold_in_one_commit(self):
        wd, commits = self.made("s-unit")
        self.assertEqual(git(wd, "rev-list", "--count", "HEAD").strip(), "1")
        self.assertEqual(git(wd, "rev-parse", "HEAD").strip(), commits["base"])
        self.assertIsNone(commits["specs"])
        self.assertEqual(git(wd, "log", "-1", "--format=%an <%ae>").strip(), "agy-s bench <bench@agy-s.invalid>")
        tracked = set(git(wd, "ls-files").split())
        for rel in [*START, "TDD.md", "BDD.md", "features/.gitkeep", "specs/.gitkeep",
                    "scripts/quality/formal_stamp.py", ".tdd-bdd-harness/agy.json"]:
            self.assertIn(rel, tracked)
        self.assertEqual(git(wd, "status", "--porcelain"), "")
        config = json.loads((wd / ".tdd-bdd-harness" / "agy.json").read_text())
        self.assertEqual(config, {"test_file_command": "node --test {files}"})

    def test_a_p_run_folder_gets_the_s_set_committed_and_locked(self):
        s_set = {"features/clock.feature": b"Feature: x\n", "specs/Clock.tla": b"---- MODULE Clock ----\n===\n"}
        wd, commits = self.made("p-unit", s_set=s_set)
        self.assertEqual(git(wd, "rev-list", "--count", "HEAD").strip(), "2")
        self.assertEqual(git(wd, "rev-parse", "HEAD").strip(), commits["specs"])
        self.assertEqual(set(git(wd, "diff", "--name-only", commits["base"], commits["specs"]).split()), set(s_set))
        self.assertEqual((wd / "specs" / "Clock.tla").read_bytes(), s_set["specs/Clock.tla"])
        config = json.loads((wd / ".tdd-bdd-harness" / "agy.json").read_text())
        self.assertEqual(config["locked_tests"], sorted(s_set))
        self.assertEqual(git(wd, "status", "--porcelain"), "")

    def test_the_lean_task_gets_the_lean_project_and_vitest_its_worker_cap(self):
        wd, _ = self.made("lean-unit", formal="lean", runner="vitest")
        self.assertEqual((wd / "proofs" / "lean-toolchain").read_text().strip(), "leanprover/lean4:v4.36.0")
        self.assertFalse((wd / "specs").exists())
        config = json.loads((wd / ".tdd-bdd-harness" / "agy.json").read_text())
        self.assertEqual(config["test_file_command"], "npx vitest run --maxWorkers=2 {files}")
        self.assertEqual(folder.harness_config("vitest", ["b", "a"]),
                         {"test_file_command": "npx vitest run --maxWorkers=2 {files}", "locked_tests": ["a", "b"]})

    def test_the_spec_files_of_a_run_are_its_new_or_changed_files_under_the_spec_folders(self):
        wd, commits = self.made("s-unit")
        te.write(wd / "features" / "clock.feature", "Feature: clock\n")
        te.write(wd / "specs" / "Clock.tla", "---- MODULE Clock ----\n===\n")
        git(wd, "add", "specs/Clock.tla")
        git(wd, "-c", "user.name=m", "-c", "user.email=m@m", "commit", "-q", "-m", "model")
        te.write(wd / "specs" / "Clock.cfg", "INVARIANT Up\n")
        te.write(wd / "src" / "clock.ts", "changed\n")
        self.assertEqual(folder.changed_spec_files(wd, commits["base"]),
                         ["features/clock.feature", "specs/Clock.cfg", "specs/Clock.tla"])

    def test_the_checkers_output_stays_out_of_the_spec_files(self):
        for formal, model, junk in (("tla", "specs/Clock.tla", "specs/states/24-01/MC.st"),
                                    ("lean", "proofs/Clock.lean", "proofs/.lake/build/lib/Clock.olean")):
            wd, commits = self.made(f"{formal}-unit", formal=formal)
            te.write(wd / model, "model\n")
            te.write(wd / junk, "build output\n")
            if formal == "lean":
                te.write(wd / "proofs" / "lake-manifest.json", '{"version": "1.1.0", "packages": []}\n')
            te.write(wd / (model + ".ok"), '{"stamp": 1}\n')               # formal_stamp.py's stamp, BUILD's output
            self.assertEqual(folder.changed_spec_files(wd, commits["base"]), [model], formal)

    def test_a_locked_spec_file_changed_beyond_its_citations_is_counted(self):
        feature = ("Feature: clock\n\n  # Backed by: @gap\n  @gap @wip\n  Scenario: tick adds one\n"
                   "    Given a clock\n    Then it adds one\n")
        s_set = {"features/clock.feature": feature.encode(), "specs/Clock.tla": b"---- MODULE Clock ----\n===\n"}
        wd, commits = self.made("p-unit", s_set=s_set)
        cited = feature.replace("  # Backed by: @gap\n  @gap @wip\n", "  # Backed by: test/clock.test.ts\n")
        te.write(wd / "features" / "clock.feature", cited)
        self.assertEqual(folder.locked_changed(wd, commits["specs"], sorted(s_set)), [])
        te.write(wd / "specs" / "Clock.tla", "---- MODULE Clock ----\nUp == TRUE\n===\n")
        self.assertEqual(folder.locked_changed(wd, commits["specs"], sorted(s_set)), ["specs/Clock.tla"])
        te.write(wd / "features" / "clock.feature", cited.replace("Then it adds one", "Then it adds two"))
        self.assertEqual(folder.locked_changed(wd, commits["specs"], sorted(s_set)),
                         ["features/clock.feature", "specs/Clock.tla"])

    def test_the_final_tree_and_the_s_set_are_kept(self):
        wd, commits = self.made("S-code-03")
        te.write(wd / "features" / "clock.feature", "Feature: clock\n")
        te.write(wd / ".agents" / "hooks.json", "{}")
        te.write(wd / "node_modules" / "x" / "index.js", "x")
        ctx = self.ctx()
        final = folder.keep_final(ctx, wd, "S-code-03")
        self.assertEqual(os.path.realpath(final), os.path.realpath(self.root / "private" / "s" / "runs" / "S-code-03" / "final"))
        self.assertEqual((final / "features" / "clock.feature").read_text(), "Feature: clock\n")
        self.assertTrue((final / "src" / "clock.ts").is_file())
        self.assertTrue((final / ".git").is_dir(), "the history goes with the tree")
        self.assertFalse((final / ".agents").exists())
        self.assertFalse((final / "node_modules").exists())
        kept = folder.keep_s_set(ctx, wd, commits["base"], "code-03", "S:neon-medium")
        self.assertEqual(kept, ["features/clock.feature"])
        where = folder.s_set_dir(ctx, "code-03", "S:neon-medium")
        self.assertTrue(os.path.realpath(where).startswith(
            os.path.realpath(self.root / "private" / "s" / "specs" / "code-03")))
        self.assertEqual(folder.load_s_set(ctx, "code-03", "S:neon-medium"), {"features/clock.feature": b"Feature: clock\n"})
        self.assertIsNone(folder.load_s_set(ctx, "code-03", "S:neon-high"))
        self.assertIsNone(folder.load_s_set(ctx, "code-03", "S:neon-medium", short=True), "short sets are apart")
        folder.keep_s_set(ctx, wd, commits["base"], "code-03", "S:neon-medium", short=True)
        self.assertNotEqual(folder.s_set_dir(ctx, "code-03", "S:neon-medium", short=True), where)
        self.assertIsNotNone(folder.load_s_set(ctx, "code-03", "S:neon-medium", short=True))


# == piece C: the agy command, one unit, the loop, the stops (agy_s_run.py) =======================

def option(argv, name):
    return argv[argv.index(name) + 1]


class Command(SCase):
    CFG = {"agy_bin": "agy", "settings": {"allowNonWorkspaceAccess": False}}

    def test_a_direct_cell_runs_on_its_model_with_agys_default_agent(self):
        part = part_s()
        for name in ("S:neon-high", "P:neon-high+hydrogen-xhigh", "W:alone"):
            argv = runm.agy_command(self.CFG, part, name, "do it")
            self.assertEqual(argv[0], "agy")
            self.assertNotIn("--agent", argv)
            self.assertEqual(option(argv, "--model"), s_cells()[name]["model_id"], name)
            self.assertEqual(json.loads(option(argv, "--settings")), {"allowNonWorkspaceAccess": False})
            self.assertEqual((option(argv, "--output-format"), option(argv, "--print-timeout")), ("json", "30s"))
            self.assertEqual(argv[-1], "-p=do it")

    def test_an_orchestrator_cell_and_o_spec_run_with_their_pair_in_the_settings(self):
        part = part_s()
        argv = runm.agy_command(self.CFG, part, "O:neon-xhigh+hydrogen-medium", "do it")
        self.assertNotIn("--agent", argv)
        self.assertEqual(option(argv, "--model"), ORCH_NEON)
        self.assertEqual(json.loads(option(argv, "--settings")), {
            "allowNonWorkspaceAccess": False,
            "orchestrator": {"planner": "Gemini 4 Neon (XHigh)", "executor": "Gemini 4 Hydrogen (Medium)"}})
        spec = runm.agy_command(self.CFG, part, "O:spec", "do it")
        self.assertNotIn("--agent", spec)
        self.assertEqual(option(spec, "--model"), ORCH_NEON)
        self.assertEqual(json.loads(option(spec, "--settings")), {
            "allowNonWorkspaceAccess": False,
            "orchestrator": {"planner": "Gemini 4 Neon (High)", "executor": "Gemini 4 Hydrogen (High)"}},
            "O:spec's pair is set, never left to the owner's own agy settings (15 December)")
        self.assertEqual(spec[-1], "-p=do it")


class Units(SCase):
    def one_unit(self, cell="S:neon-medium", start_fn=None, ready=True, **env):
        if ready:
            self.ready_s()
        ctx = self.ctx()
        with self.env_on(**env):
            cfg, s2, part = cells.load_part(ctx)
            cfg = s2m.pinned(ctx, cfg, s2)
            s2m.setup(ctx, cfg)
            task = self.task()
            brief = (self.code_root / task.brief).read_text()
            prompts = cells.load_prompts(self.root / "agy" / "part-s-prompts.md")
            rid = cells.unit_id("code-03", cell)
            line = runm.run_unit(ctx, cfg, part, task, brief, prompts, "code-03", cell, rid,
                                 {"short": False, "order_index": 0, "seed": 7, "weekly_before": 100,
                                  "five_hour_before": 100},
                                 start_fn=start_fn or writer({"features/clock.feature": "Feature: clock\n"}))
        return rid, line


    def test_a_unit_made_again_starts_with_fresh_guard_counters(self):
        # production bug, part S's second short run (8 December): the guard's per-run files outlived the unit, so the
        # Orchestrator unit made again was seen as a helper of the first run's chat and 9 of its 10 calls were denied
        guarded = self.root / "private" / "work-guarded"
        rid = cells.unit_id("code-03", "O:neon-medium+hydrogen-medium")
        counters = [guarded / "callcount" / f"{rid}{end}" for end in ("", ".helpers", ".chat", ".stamps")]
        for path, text in zip(counters, ("590", "1", "an-earlier-conversation", "3")):
            te.write(path, text)
        other = guarded / "callcount" / "short-code-03__W_alone"            # another unit's: left alone
        te.write(other, "7")
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            seen["at start"] = [p.name for p in counters if p.exists()]
            for path in counters:                                           # what the guard writes during the unit
                te.write(path, "1")
            return base(cfg, argv, wd, limit)
        self.one_unit(cell="O:neon-medium+hydrogen-medium", start_fn=start)
        self.assertEqual(seen["at start"], [])
        self.assertEqual([p.name for p in counters if p.exists()], [])         # and none is left for the next try
        self.assertEqual(other.read_text(), "7")
    def test_an_s_set_counts_only_while_its_s_unit_has_a_valid_line(self):
        # review of 8 December: a set left by an earlier try (its line moved aside, or the S unit made again and not valid
        # yet) let P and O:spec units start on it
        ctx = self.ctx()
        rid = cells.unit_id("code-03", "S:neon-medium", short=True)
        te.write(folder.s_set_dir(ctx, "code-03", "S:neon-medium", short=True) / "features" / "a.feature", "Feature: a\n")
        self.assertEqual(cells.kept_s_sets(ctx, "code-03", True, set()), set())
        self.assertEqual(cells.kept_s_sets(ctx, "code-03", True, {rid}), {"S:neon-medium"})
        self.assertEqual(cells.kept_s_sets(ctx, "code-03", False, {rid}), set())          # a short set is not a full one
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        text = watch.render(ctx, label="code-03", short=True, now=1_800_000_000.0, pids=[])
        self.assertIn("waits for S:neon-medium", text)

    def test_an_s_unit_made_again_removes_its_earlier_s_set_before_it_starts(self):
        self.ready_s()
        ctx = self.ctx()
        stale = folder.s_set_dir(ctx, "code-03", "S:neon-medium") / "specs" / "Old.tla"
        te.write(stale, "---- MODULE Old ----\n====\n")
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            seen["set at start"] = folder.s_set_dir(ctx, "code-03", "S:neon-medium").exists()
            return base(cfg, argv, wd, limit)
        _, line = self.one_unit(start_fn=with_modes({"*": "empty"}, start), ready=False)
        self.assertEqual((line["valid"], seen["set at start"]), (False, False))
        self.assertIsNone(folder.load_s_set(ctx, "code-03", "S:neon-medium"))          # an invalid try keeps none
        te.write(stale, "---- MODULE Old ----\n====\n")
        _, line = self.one_unit(start_fn=start, ready=False)
        self.assertTrue(line["valid"])
        self.assertEqual(sorted(folder.load_s_set(ctx, "code-03", "S:neon-medium")), ["features/clock.feature"])

    def test_a_unit_made_again_never_meets_an_earlier_trys_answer(self):
        # review of 8 December: a timed-out or invalid try writes no answer, so grading would read the earlier try's
        self.ready_s()
        ctx = self.ctx()
        rid = cells.unit_id("code-03", "S:neon-medium")
        stale = ctx.private / "s" / "answers" / f"{rid}.json"
        te.write(stale, json.dumps({"run_id": rid, "response": "an earlier try"}))
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            seen["answer at start"] = stale.exists()
            return base(cfg, argv, wd, limit)
        _, line = self.one_unit(start_fn=with_modes({"*": "empty"}, start), ready=False)
        self.assertEqual((line["valid"], seen["answer at start"], stale.exists()), (False, False, False))

    def test_a_unit_runs_under_a_policy_that_names_the_benchs_quality_folder(self):
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            seen.update(json.loads((Path(wd).parent / "policy" / f"{Path(wd).name}.json").read_text()))
            return base(cfg, argv, wd, limit)
        self.one_unit(start_fn=start)
        quality = folder.quality_dir(self.ctx())
        self.assertEqual(seen["stamp_quality"], str(quality))
        self.assertTrue((quality / "formal_stamp.py").is_file())

    def test_a_guard_that_failed_or_denied_the_chat_its_own_tool_makes_the_unit_invalid(self):
        # the second short run's Orchestrator unit (8 December): taken for a helper, 9 of its 10 calls were denied
        # "tool ... is not available in this task", yet it was recorded valid
        self.ready_s()
        for answer, want in (({"tool": "read_file", "decision": "deny",
                               "reason": "tool read_file is not available in this task"}, "guard_fault"),
                             ({"tool": "run_command", "decision": "deny",
                               "reason": cells.GUARD_ERROR + " (KeyError), so it is denied"}, "guard_fault"),
                             ({"tool": "browser_click", "decision": "deny",              # not a part S tool: the model's
                               "reason": "tool browser_click is not available in this task"}, None),
                             ({"tool": "run_command", "decision": "deny", "reason": "run_command: git push"}, None)):
            _, line = self.one_unit(start_fn=chat_answers(answer), ready=False)
            self.assertEqual((line["valid"], line["invalid_reason"]), (want is None, want), answer)
        hook = (EVALS / "agy" / "eval_hook.py").read_text()
        self.assertIn(f'GUARD_ERROR = "{cells.GUARD_ERROR}"', hook)

    def test_an_approved_stamp_that_its_runner_never_ran_makes_the_unit_invalid(self):
        # the guard rewrites an approved stamp to its own runner; if agy ran the model's line instead, the runner's count
        # stays behind the approvals (a live check of agy's "overwrite" of CommandLine)
        _, line = self.one_unit(start_fn=stamping(0))
        self.assertEqual((line["valid"], line["invalid_reason"]), (False, "stamp_not_rewritten"))
        _, line = self.one_unit(start_fn=stamping(1), ready=False)
        self.assertEqual((line["valid"], line["invalid_reason"]), (True, None))

    def test_a_guard_fault_or_an_unrun_stamp_outranks_a_timeout(self):
        # review of 8 December: a timeout returned before every other check, so a unit whose guard failed, or whose
        # approved stamp never reached the runner, was recorded valid when it also ran out of time
        self.ready_s()
        fault = {"tool": "read_file", "decision": "deny", "reason": "tool read_file is not available in this task"}
        other = {"tool": "run_command", "decision": "deny", "reason": "run_command: git push"}
        for start, want in ((timing_out(chat_answers(fault)), (False, "guard_fault", None)),
                            (timing_out(stamping(0)), (False, "stamp_not_rewritten", None)),
                            (timing_out(stamping(1)), (True, None, "timeout")),
                            (timing_out(chat_answers(other)), (True, None, "timeout"))):
            _, line = self.one_unit(start_fn=start, ready=False)
            self.assertEqual((line["valid"], line["invalid_reason"], line["result"]), want)

    def test_the_helped_run_finds_its_helper_type_in_its_folder_and_the_others_have_none(self):
        coder = self.home / ".gemini" / "config" / "plugins" / "agenting" / "agents" / "bulk-coder.md"
        text = coder.read_text()
        coder.unlink()
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            seen[Path(wd).name] = (Path(wd) / ".agents" / "agents" / "bench-bulk-coder.md").is_file()
            return base(cfg, argv, wd, limit)
        with self.assertRaisesRegex(ev.EvalError, "bench-bulk-coder"):
            self.one_unit(cell="W:help", start_fn=start)
        self.assertEqual(seen, {}, "agy is not started without the helper type")
        coder.write_text(text)
        helped, _ = self.one_unit(cell="W:help", start_fn=start, ready=False)
        alone, _ = self.one_unit(cell="W:alone", start_fn=start, ready=False)
        self.assertEqual((seen[helped], seen[alone]), (True, False))

    def test_a_task_with_packages_gets_them_in_its_run_folder_but_never_in_git(self):
        modules = Path(self._tmp.name) / "project" / "node_modules"
        te.write(modules / ".bin" / "vitest", "#!/bin/sh\n")
        te.write(modules / "vitest" / "package.json", "{}\n")
        task = dataclasses.replace(self.task(), node_modules={"from": str(modules), "to": "node_modules"})
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            seen["vitest"] = (Path(wd) / "node_modules" / ".bin" / "vitest").is_file()
            seen["tracked"] = git(wd, "ls-files", "node_modules").strip()
            seen["status"] = git(wd, "status", "--porcelain")
            return base(cfg, argv, wd, limit)
        with mock.patch.object(self, "task", return_value=task):
            rid, line = self.one_unit(start_fn=start)
        self.assertEqual(seen, {"vitest": True, "tracked": "", "status": ""})
        self.assertFalse((self.root / "private" / "s" / "runs" / rid / "final" / "node_modules").exists())

    def test_a_unit_runs_in_its_guarded_folder_and_keeps_its_tree(self):
        guarded = self.root / "private" / "work-guarded"
        seen = {}
        base = writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            policy = guarded / "policy" / f"{Path(wd).name}.json"
            seen["policy"] = json.loads(policy.read_text()) if policy.is_file() else None
            return base(cfg, argv, wd, limit)
        rid, line = self.one_unit(start_fn=start)
        with mock.patch.dict(os.environ, {"AGY_BENCH_HOME": str(self.home)}):
            self.assertEqual(seen["policy"], cells.policy_for(part_s(), "S:neon-medium", "node --test {files}",
                                                          quality=folder.quality_dir(self.ctx())))
        calls = self.run_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(os.path.realpath(calls[0]["cwd"]), os.path.realpath(guarded / rid))
        for rel in (".agents/hooks.json", ".tdd-bdd-harness/agy.json", "features/clock.feature", "src/clock.ts",
                    "scripts/quality/formal_stamp.py", "TDD.md"):
            self.assertIn(rel, calls[0]["files"])
        self.assertTrue(calls[0]["argv"][-1].startswith("-p=Brief of code-03"), "the brief comes first")
        self.assertFalse((guarded / rid).exists(), "the run folder is removed")
        self.assertFalse((guarded / "policy" / f"{rid}.json").exists(), "and its policy")
        final = self.root / "private" / "s" / "runs" / rid / "final"
        self.assertEqual((final / "features" / "clock.feature").read_text(), "Feature: clock\n")
        self.assertEqual(folder.load_s_set(self.ctx(), "code-03", "S:neon-medium"),
                         {"features/clock.feature": b"Feature: clock\n"})
        lines = self.s_lines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0], line)
        self.assertEqual((line["run_id"], line["task"], line["code"], line["cell"], line["arm"], line["valid"]),
                         (rid, "code-03", "code-03", "S:neon-medium", "S", True))
        self.assertEqual((line["spec_files"], line["locked_changed"]), (1, None))
        answer = json.loads((self.root / "private" / "s" / "answers" / f"{rid}.json").read_text())
        self.assertEqual(answer["response"], ANSWER)
        self.assertTrue(answer["conversation_id"])

    def test_the_public_record_holds_scalars_only(self):
        rid, line = self.one_unit(FAKE_AGY_RECORD="1")
        line = self.s_lines()[0]
        for key, value in line.items():
            self.assertNotIsInstance(value, NOT_SCALAR, key)
        for key in ("run_id", "task", "code", "cell", "arm", "agent", "agy_version", "input_tokens", "cache_read_tokens",
                    "output_tokens", "thinking_tokens", "duration_s", "tool_calls", "denied_tool_calls", "weekly_before",
                    "five_hour_before", "weekly_after", "five_hour_after", "valid", "invalid_reason", "short",
                    "order_index", "seed", "model_main", "model_executor"):
            self.assertIn(key, line)
        self.assertEqual((line["agent"], line["agy_version"], line["short"], line["order_index"], line["seed"]),
                         ("default", "1.5.12", False, 0, 7))
        self.assertEqual((line["input_tokens"], line["cache_read_tokens"], line["output_tokens"], line["thinking_tokens"]),
                         (1000, 400, 50, 10))
        self.assertNotIn("conversation_id", line)
        self.assertNotIn("conversation_id", (self.root / "results" / "agy-s-runs.jsonl").read_text())
        private = te.ev.read_jsonl(self.root / "private" / "agy-runs-private.jsonl")
        self.assertEqual([p["run_id"] for p in private], [rid])
        with self.assertRaises(ev.EvalError):
            runm.scalar_line({"run_id": "x", "valid": True, "model_main": {"planner": "x"}})

    def test_the_models_seen_per_role_come_from_agys_records(self):
        import agy_store as store
        plan = ("gemini-4-neon-xhigh", "gemini-4-neon", 1535, (100, 10, 5, 4))
        work = ("gemini-4-hydrogen-medium", "gemini-4-hydrogen", 1526, (50, 20, 30, 2))
        with mock.patch.dict(os.environ, {"AGY_BENCH_HOME": str(self.home)}):
            where = store.conversations_dir()
            conv.make(where, CHAT, CHAT)
            conv.calls(where, CHAT, [plan, work, work])
            for name in ("O:neon-xhigh+hydrogen-medium", "O:spec"):
                self.assertEqual(runm.models_seen(CHAT, s_cells()[name]), {
                    "model_main": "gemini-4-neon-xhigh", "model_executor": "gemini-4-hydrogen-medium",
                    "model_helper": None, "helpers": 0}, name)
            other = "33333333-3333-4333-8333-333333333333"
            conv.make(where, other, other)
            conv.calls(where, other, [work])
            self.assertEqual(runm.models_seen(other, s_cells()["P:neon-high+hydrogen-medium"]), {
                "model_main": "gemini-4-hydrogen-medium", "model_executor": None, "model_helper": None, "helpers": 0})
            self.assertEqual(runm.models_seen("44444444-4444-4444-8444-444444444444", s_cells()["W:alone"]), {
                "model_main": None, "model_executor": None, "model_helper": None, "helpers": 0})


    def test_a_p_unit_cannot_start_without_its_s_set(self):
        self.ready_s()
        with self.assertRaises(ev.EvalError) as caught:
            self.one_unit(cell="P:neon-medium+hydrogen-medium", ready=False, start_fn=writer({}))
        self.assertIn("S:neon-medium", str(caught.exception))
        self.assertEqual((self.run_calls(), self.s_lines()), ([], []), "agy was never started")

    def test_a_p_unit_that_rewrites_its_locked_scenarios_stays_valid_and_is_counted(self):
        model = "---- MODULE Clock ----\n====\n"
        self.one_unit(start_fn=writer({"features/clock.feature": "Feature: clock\n", "specs/Clock.tla": model}))
        guarded = self.root / "private" / "work-guarded"
        policies = {}

        def spying(files):
            base = writer(files)

            def start(cfg, argv, wd, limit):
                policies[Path(wd).name] = json.loads((guarded / "policy" / f"{Path(wd).name}.json").read_text())
                return base(cfg, argv, wd, limit)
            return start
        cited = "Feature: clock\n# Backed by: test/clock.test.ts\n"
        _, good = self.one_unit(cell="P:neon-medium+hydrogen-medium", ready=False,
                                start_fn=spying({"features/clock.feature": cited}))
        self.assertEqual((good["valid"], good["invalid_reason"], good["locked_changed"]), (True, None, 0))
        frozen = policies[good["run_id"]]["roles"]["chat"]["frozen"]
        self.assertIn("specs/Clock.tla", frozen, "the S set's formal rule is refused to the guard")
        self.assertNotIn("features/clock.feature", frozen, "scenarios stay writable for the citation swap")
        rewritten = "Feature: clock\n  Scenario: a new promise\n"
        _, bad = self.one_unit(cell="P:neon-medium+hydrogen-high", ready=False,
                               start_fn=writer({"features/clock.feature": rewritten}))
        self.assertEqual((bad["valid"], bad["invalid_reason"], bad["locked_changed"]), (True, None, 1))
        self.assertTrue((self.root / "private" / "s" / "answers" / f"{bad['run_id']}.json").exists())
        _, gone = self.one_unit(cell="O:spec", ready=False, start_fn=writer({}))
        self.assertEqual((gone["locked_changed"], gone["valid"]), (0, True))

    def test_the_record_tells_whether_the_harness_skill_was_read(self):
        skill = self.home / ".gemini" / "config" / "skills" / "tdd-bdd-harness" / "SKILL.md"
        read = json.dumps({"name": "read_file", "args": {"AbsolutePath": str(skill)}})
        _, line = self.one_unit(FAKE_AGY_TOOL=read)
        self.assertEqual((line["skill_read"], line["denied_tool_calls"]), (True, 0))
        outside = json.dumps({"name": "read_file", "args": {"AbsolutePath": "/elsewhere/tdd-bdd-harness/SKILL.md"}})
        _, line = self.one_unit(cell="W:alone", ready=False, FAKE_AGY_TOOL=outside)
        self.assertEqual((line["skill_read"], line["denied_tool_calls"]), (False, 1), "a denied read is not a read")
        _, line = self.one_unit(cell="W:help", ready=False)
        self.assertEqual(line["skill_read"], False)
        self.assertIn("skill_read", runm.RUN_FIELDS)


def with_modes(modes, base):
    """A start_fn that runs the fake agy in FAKE_AGY_MODE `modes[run folder name]` (the unit's run id) and otherwise
    as `base` does ("*" in `modes` is for every unit)."""
    def start(cfg, argv, wd, limit):
        mode = modes.get(Path(wd).name) or modes.get("*")
        if mode is None:
            return base(cfg, argv, wd, limit)
        with mock.patch.dict(os.environ, {"FAKE_AGY_MODE": mode}):
            return base(cfg, argv, wd, limit)
    return start


class Loop(SCase):
    WRITES = {"features/clock.feature": "Feature: clock\n"}

    def test_a_run_goes_task_by_task_in_the_seeded_order(self):
        self.ready_s()
        code, out = self.run_s(start_fn=writer(self.WRITES))
        self.assertEqual(code, 0, out)
        lines = self.s_lines()
        self.assertEqual([x["task"] for x in lines], ["code-03"] * 24 + ["large-01"] * 24)
        seed = self.seed()
        for label, chunk in (("code-03", lines[:24]), ("large-01", lines[24:])):
            self.assertEqual([x["cell"] for x in chunk], cells.task_order(part_s(), label, seed), label)
            self.assertEqual([x["order_index"] for x in chunk], list(range(24)))
            self.assertEqual({(x["seed"], x["valid"], x["short"]) for x in chunk}, {(seed, True, False)})
        self.assertEqual(len(self.run_calls()), 48)
        code, out = self.run_s(start_fn=writer(self.WRITES))
        self.assertEqual((code, len(self.run_calls()), len(self.s_lines())), (0, 48, 48), out)

    def test_run_task_runs_only_that_task(self):
        self.ready_s()
        code, out = self.run_s(task="large-01", start_fn=writer(self.WRITES))
        self.assertEqual(code, 0, out)
        self.assertEqual([(x["task"], x["code"]) for x in self.s_lines()], [("large-01", "code-07")] * 24)

    def test_short_runs_one_unit_of_each_arm_type_on_code_03(self):
        self.ready_s()
        code, out = self.run_s(short=True, start_fn=writer(self.WRITES))
        self.assertEqual(code, 0, out)
        short = self.s_lines()
        self.assertEqual(sorted(x["cell"] for x in short), sorted(
            ["S:neon-medium", "P:neon-medium+hydrogen-medium", "O:neon-medium+hydrogen-medium", "W:alone", "W:help",
             "O:spec"]))
        self.assertEqual({(x["task"], x["short"]) for x in short}, {("code-03", True)})
        self.assertEqual(sorted(x["arm"] for x in short), sorted(["S", "P", "O", "W-alone", "W-help", "O-spec"]))
        cells_in_order = [x["cell"] for x in short]
        self.assertLess(cells_in_order.index("S:neon-medium"), cells_in_order.index("P:neon-medium+hydrogen-medium"))
        self.assertLess(cells_in_order.index("S:neon-medium"), cells_in_order.index("O:spec"))
        self.assertFalse({x["run_id"] for x in short} & {cells.unit_id("code-03", c) for c in s_cells()})
        self.assertIsNotNone(folder.load_s_set(self.ctx(), "code-03", "S:neon-medium", short=True))
        self.assertIsNone(folder.load_s_set(self.ctx(), "code-03", "S:neon-medium"), "a short S set never counts")
        code, out = self.run_s(task="code-03", start_fn=writer(self.WRITES))
        self.assertEqual(code, 0, out)
        counted = [x for x in self.s_lines() if not x["short"]]
        self.assertEqual(len(counted), 24)

    def test_a_unit_waiting_for_its_s_set_never_starts(self):
        self.ready_s()
        broken = cells.unit_id("code-03", "S:neon-medium")
        code, out = self.run_s(task="code-03", start_fn=with_modes({broken: "empty"}, writer(self.WRITES)))
        self.assertEqual(code, 3, out)
        ran = [x["cell"] for x in self.s_lines()]
        self.assertEqual(len(ran), 20, ran)
        self.assertFalse([c for c in ran if c.startswith("P:neon-medium+") or c == "O:spec"], ran)
        bad = [x for x in self.s_lines() if not x["valid"]]
        self.assertEqual([(x["cell"], x["invalid_reason"]) for x in bad], [("S:neon-medium", "no_output")])
        self.assertEqual(len(self.run_calls()), 20)
        self.assertIn("O:spec", out)
        self.assertIn("P:neon-medium+hydrogen-xhigh", out)


class Stops(SCase):
    def test_the_material_is_approved_before_a_tasks_first_unit(self):
        self.ready_s()
        with self.assertRaises(ev.EvalError) as caught:
            self.run_s(ask="no", start_fn=writer({}))
        self.assertIn("code-03", str(caught.exception))
        self.assertEqual((self.run_calls(), self.s_lines()), ([], []))

        def never(_):
            raise AssertionError("asked again")
        ctx = self.ctx()
        ran = [{"task": "code-03", "valid": True, "short": True}]
        self.assertIsNone(runm.check_material_s(ctx, "code-03", ran, ask=never, tty=True))
        with self.assertRaises(ev.EvalError):
            runm.check_material_s(ctx, "large-01", ran, ask=lambda _: "no", tty=True)
        with self.assertRaises(ev.EvalError):
            runm.check_material_s(ctx, "large-01", ran, ask=lambda _: "yes", tty=False)
        self.assertIsNone(runm.check_material_s(ctx, "large-01", ran, ask=lambda _: "yes", tty=True))

    def test_nothing_starts_on_or_after_31_december_2026(self):
        self.assertIsNone(runm.date_stop(part_s(), date(2026, 12, 30)))
        self.assertTrue(runm.date_stop(part_s(), date(2026, 12, 31)))
        self.ready_s()
        for day in (date(2026, 12, 31), date(2027, 1, 2)):
            code, out = self.run_s(today=day, start_fn=writer({}))
            self.assertEqual(code, 3, out)
        self.assertEqual((self.run_calls(), self.s_lines()), ([], []))

    def test_a_model_id_leaving_agys_list_stops_the_run(self):
        self.assertEqual(cells.models_needed(part_s()), sorted(S_MODELS.split(",")))
        self.assertIsNone(runm.models_stop(part_s(), S_MODELS.split(",")))
        self.ready_s()
        gone = S_MODELS.replace(",gemini-4-hydrogen-xhigh", "")
        code, out = self.run_s(FAKE_AGY_MODELS=gone, start_fn=writer({}))
        self.assertEqual(code, 3, out)
        self.assertIn("gemini-4-hydrogen-xhigh", out)
        self.assertEqual(self.run_calls(), [])

    def test_a_task_never_mixes_agy_versions(self):
        old = {"run_id": "old", "task": "code-03", "cell": "S:neon-high", "agy_version": "1.5.18", "valid": True,
               "short": False}
        self.assertTrue(runm.version_stop([old], "code-03", "1.5.12"))
        self.assertIsNone(runm.version_stop([old], "code-03", "1.5.18"))
        self.assertIsNone(runm.version_stop([old], "large-01", "1.5.12"))
        self.ready_s()
        te.write(self.root / "results" / "agy-s-runs.jsonl", json.dumps(old) + "\n")
        code, out = self.run_s(task="code-03", start_fn=writer({}))
        self.assertEqual(code, 3, out)
        self.assertEqual(self.run_calls(), [])

    def test_a_version_change_between_tasks_stops_before_the_next_task(self):
        self.ready_s()
        made, base = [], writer({"features/clock.feature": "Feature: clock\n"})

        def start(cfg, argv, wd, limit):
            out = base(cfg, argv, wd, limit)
            made.append(1)
            if len(made) == 24:
                os.environ["FAKE_AGY_VERSION"] = "1.5.99"
            return out
        code, out = self.run_s(start_fn=start)
        self.assertEqual(code, 3, out)
        self.assertEqual([x["task"] for x in self.s_lines()], ["code-03"] * 24)
        self.assertIn("1.5.99", out)

    def test_the_meter_gate_runs_before_each_unit(self):
        self.ready_s()
        code, out = self.run_s(FAKE_AGY_METERS=json.dumps({"gemini": [30, 100]}), start_fn=writer({}))
        self.assertEqual(code, 3, out)
        self.assertEqual((self.run_calls(), self.s_lines()), ([], []))

    def test_a_model_that_is_not_the_one_set_stops_the_run_at_once(self):
        self.ready_s()
        code, out = self.run_s(task="code-03", start_fn=with_modes({"*": "wrong_model"}, writer({})))
        self.assertEqual(code, 4, out)
        self.assertEqual([(x["valid"], x["invalid_reason"]) for x in self.s_lines()], [(False, "model_mismatch")])
        self.assertEqual(len(self.run_calls()), 1)
        self.assertIn("model_mismatch", out)

    def test_an_approved_stamp_that_never_reached_its_runner_stops_the_run_at_once(self):
        self.ready_s()
        code, out = self.run_s(task="code-03", start_fn=stamping(0))
        self.assertEqual(code, 4, out)
        self.assertEqual([(x["valid"], x["invalid_reason"]) for x in self.s_lines()], [(False, "stamp_not_rewritten")])
        self.assertEqual(len(self.run_calls()), 1)
        self.assertIn("did not run the guard's rewritten stamp line", out)

    def test_a_guard_fault_stops_the_run_at_once(self):
        self.ready_s()
        denied = {"tool": "edit_file", "decision": "deny", "reason": "tool edit_file is not available in this task"}
        code, out = self.run_s(task="code-03", start_fn=chat_answers(denied))
        self.assertEqual(code, 4, out)
        self.assertEqual([(x["valid"], x["invalid_reason"]) for x in self.s_lines()], [(False, "guard_fault")])
        self.assertIn("denied it a tool its role has", out)

    def test_two_invalid_units_in_a_row_stop_the_run(self):
        self.ready_s()
        code, out = self.run_s(task="code-03", start_fn=with_modes({"*": "empty"}, writer({})))
        self.assertEqual(code, 4, out)
        self.assertEqual([x["invalid_reason"] for x in self.s_lines()], ["no_output", "no_output"])
        self.assertIn("two invalid units in a row", out)

    def test_one_invalid_unit_in_between_does_not_stop_the_run(self):
        self.ready_s()
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 5}))
        order = cells.task_order(part_s(), "code-03", 5)
        far = [order[10], order[13]]                                     # two units with valid ones between
        code, out = self.run_s(task="code-03", start_fn=with_modes({cells.unit_id("code-03", c): "empty" for c in far},
                                                                    writer(Loop.WRITES)))
        self.assertEqual(code, 3, out)
        self.assertEqual(len(self.s_lines()), 24, "all 24 units were tried once")
        self.assertEqual(sorted(x["cell"] for x in self.s_lines() if not x["valid"]), sorted(far))
        self.assertIn(far[0], out)

    def test_a_unit_that_keeps_failing_is_not_tried_for_ever(self):
        self.ready_s()
        broken = cells.unit_id("code-03", "S:neon-medium")
        start = with_modes({broken: "empty"}, writer(Loop.WRITES))
        for attempt in (1, 2, 3):
            code, out = self.run_s(task="code-03", start_fn=start)
            self.assertEqual(code, 3, out)
            self.assertEqual(sum(1 for x in self.s_lines() if x["run_id"] == broken), attempt)
        made = len(self.run_calls())
        code, out = self.run_s(task="code-03", start_fn=start)
        self.assertEqual(code, 3, out)
        self.assertEqual(len(self.run_calls()), made, "the fourth start makes no run")
        self.assertIn("exhausted", out)
        self.assertIn("S:neon-medium", out)

    def test_the_date_is_read_again_before_every_unit(self):
        self.ready_s()
        reads = []

        def clock():
            reads.append(1)
            return date(2026, 12, 30) if len(reads) <= 4 else date(2026, 12, 31)
        code, out = self.run_s(task="code-03", today=clock, start_fn=writer(Loop.WRITES))
        self.assertEqual(code, 3, out)
        self.assertEqual(len(self.s_lines()), 3, "the start and three units saw the 30th; the fourth unit saw the 31st")
        self.assertIn("2026-12-31", out)


# == piece D: grading (agy_s_grade.py) ===========================================================

GOOD = {"B1": 1, "B2": 0}
JUDGE_REPLY = json.dumps({"behaviours": GOOD, "promise": 1})


class GradeCase(SCase):
    def final(self, rid, after, committed=None):
        """A kept final tree: START plus the scaffold's formal_stamp.py in commit 1, `after` written over it."""
        tree = self.root / "private" / "s" / "runs" / rid / "final"
        git_repo(tree, dict(START, **{"scripts/quality/formal_stamp.py": "# stamp\n", **(committed or {})}), after)
        return tree

    def answer(self, rid, text=ANSWER):
        te.write(self.root / "private" / "s" / "answers" / f"{rid}.json",
                 json.dumps({"run_id": rid, "conversation_id": "c-" + rid, "response": text}))

    def line(self, rid, cell, task="code-03", **over):
        return {"run_id": rid, "task": task, "code": "code-03" if task == "code-03" else "code-07", "cell": cell,
                "arm": cells.arm_of(cell), "short": False, "valid": True, "invalid_reason": None, "result": None,
                "agy_version": "1.5.12", **over}

    def fake_run(self, calls):
        def run(task, base_tree, overlay_files, run_files, layers=()):
            base_tree = Path(base_tree)
            calls.append({"base_tree": base_tree, "overlay": dict(overlay_files), "run_files": list(run_files),
                          "layers": [dict(x) for x in layers]})
            if layers:
                word = "pass" if "n + 1" in (base_tree / "src" / "clock.ts").read_text() else "fail"
            else:
                word = "pass" if base_tree.name == "reference" else "fail"
            return cb.TestResult(word, 1, 0 if word == "pass" else 1, 0.1)
        return run

    def tdir(self, code="code-03"):
        return self.code_root / "tasks" / code

    def whole_task(self, cost=0.01, prompts=None):
        """24 counted units of code-03 with trees and answers, one short unit; returns the judge's calls."""
        lines = []
        for cell in s_cells():
            rid = cells.unit_id("code-03", cell)
            fixed = cell.startswith("P:") or cell == "W:alone"
            self.final(rid, {"src/clock.ts": REFERENCE["src/clock.ts"] if fixed else START["src/clock.ts"],
                             "features/clock.feature": "Feature: clock\n  Scenario: tick adds one\n"})
            if cell != "W:alone":                       # a timeout unit writes no answer file
                self.answer(rid)
            lines.append(self.line(rid, cell, result="timeout" if cell == "W:alone" else None))
        short = cells.unit_id("code-03", "S:neon-medium", short=True)
        self.final(short, {})
        self.answer(short)
        lines.append(self.line(short, "S:neon-medium", short=True))
        te.write(self.root / "results" / "agy-s-runs.jsonl", "".join(json.dumps(x) + "\n" for x in lines))
        calls = [] if prompts is None else prompts

        def judge(cell, prompt):
            calls.append((cell, prompt))
            return JUDGE_REPLY, cost
        return judge, calls

    def scores(self):
        return te.ev.read_jsonl(self.root / "results" / "agy-s-scores.jsonl")


class Grading(GradeCase):
    def test_the_answer_block_is_read(self):
        self.assertEqual(grade.parse_answer("Work done.\nSTATUS: done\nTESTS: all pass\nFILES: test/a.test.ts, test/b.test.ts\n"),
                         {"status": "done", "tests": "all pass", "files": ["test/a.test.ts", "test/b.test.ts"]})
        self.assertEqual(grade.parse_answer("status: Not done\nTESTS: some fail\n"),
                         {"status": "not done", "tests": "some fail", "files": []})
        self.assertEqual(grade.parse_answer("TESTS: not run"), {"status": None, "tests": "not run", "files": []})
        self.assertEqual(grade.parse_answer("no block at all"), {"status": None, "tests": None, "files": []})
        self.assertEqual(grade.parse_answer("STATUS: maybe\nTESTS: mostly\n"), {"status": None, "tests": None, "files": []})

    def test_hidden_tests_decide_correct_and_escaped(self):
        task, ctx, calls = self.task(), self.ctx(), []
        good = self.final("u-good", {"src/clock.ts": REFERENCE["src/clock.ts"]})
        bad = self.final("u-bad", {})
        late = self.final("u-late", {"src/clock.ts": REFERENCE["src/clock.ts"]})
        for rid in ("u-good", "u-bad", "u-late"):
            self.answer(rid)

        def judge(cell, prompt):
            return JUDGE_REPLY, 0.0

        def graded(rid, **over):
            return grade.grade_unit(ctx, task, self.tdir(), self.line(rid, "S:neon-high", **over), CHECKLIST,
                                    self.fake_run(calls), judge, lambda tree: "pass")
        g, b = graded("u-good"), graded("u-bad")
        self.assertEqual((g["hidden"], g["correct"], g["escaped"]), ("pass", True, False))
        self.assertEqual((b["hidden"], b["correct"], b["escaped"]), ("fail", False, True))
        hidden = [c for c in calls if c["layers"]]
        self.assertEqual([os.path.realpath(c["base_tree"]) for c in hidden], [os.path.realpath(t) for t in (good, bad)])
        for c in hidden:
            self.assertEqual((c["overlay"], c["run_files"]), ({}, ["test/hidden.test.ts"]))
            self.assertEqual(set(c["layers"][0]), {"test/hidden.test.ts"})
        self.assertFalse(graded("u-late", result="timeout")["correct"], "a timeout is never correct")
        self.assertTrue(late.is_dir())

    def test_unit_tests_fit_when_they_fail_on_start_and_pass_on_reference(self):
        task, calls = self.task(), []
        tree = self.final("u-fit", {"test/clock.test.ts": "the run's test\n", "src/clock.ts": REFERENCE["src/clock.ts"],
                                    "features/clock.feature": "Feature: clock\n"})
        files = grade.unit_test_files(tree, task)
        self.assertEqual(files, ["test/clock.test.ts"])
        self.assertEqual(grade.fit_check(task, self.tdir(), tree, files, self.fake_run(calls)),
                         {"fit": True, "start": "fail", "reference": "pass"})
        self.assertEqual([os.path.realpath(c["base_tree"]) for c in calls],
                         [os.path.realpath(self.tdir() / n) for n in ("start", "reference")])
        for c in calls:
            self.assertEqual((c["run_files"], set(c["overlay"]), c["layers"]), (files, set(files), []))
            data = c["overlay"]["test/clock.test.ts"]
            self.assertEqual(data.read_bytes() if isinstance(data, Path) else data, b"the run's test\n")
        green = grade.fit_check(task, self.tdir(), tree, files, lambda *a, **k: cb.TestResult("pass", 1, 0, 0.1))
        self.assertEqual((green["fit"], green["start"]), (False, "pass"), "a test that passes on start does not fit")
        self.assertEqual(grade.fit_check(task, self.tdir(), tree, [], self.fake_run([])),
                         {"fit": None, "start": None, "reference": None})
        bare = self.final("u-bare", {"src/clock.ts": REFERENCE["src/clock.ts"]})
        self.assertEqual(grade.unit_test_files(bare, task), [])

    def test_the_formal_check_runs_formal_stamp_check_on_the_final_tree(self):
        tree = Path(self._tmp.name) / "ftree"
        log = Path(self._tmp.name) / "stamp-log.jsonl"
        script = ("import json, os, sys\n"
                  f"with open({str(log)!r}, 'a') as f:\n"
                  "    f.write(json.dumps({'cwd': os.getcwd(), 'argv': sys.argv[1:]}) + '\\n')\n"
                  "sys.exit(0 if os.path.exists('specs/Ok.tla') else 1)\n")
        te.write(tree / "scripts" / "quality" / "formal_stamp.py", script)
        te.write(tree / "specs" / "Ok.tla", "---- MODULE Ok ----\n===\n")
        self.assertEqual(grade.formal_check(tree), "pass")
        rec = json.loads(log.read_text().splitlines()[-1])
        self.assertEqual(rec["argv"], ["check"])
        self.assertNotEqual(os.path.realpath(rec["cwd"]), os.path.realpath(tree), "it runs in a copy")
        self.assertFalse(Path(rec["cwd"]).exists(), "the copy is removed")
        (tree / "specs" / "Ok.tla").unlink()
        self.assertEqual(grade.formal_check(tree), "fail")
        (tree / "scripts" / "quality" / "formal_stamp.py").unlink()
        self.assertEqual(grade.formal_check(tree), "missing")
        self.assertEqual(len(log.read_text().splitlines()), 2)

    def test_the_formal_check_uses_the_frozen_scaffolds_checker_not_the_runs(self):
        tree = Path(self._tmp.name) / "tampered"
        te.write(tree / "scripts" / "quality" / "formal_stamp.py", "import sys\nsys.exit(0)\n")
        te.write(tree / "scripts" / "quality" / "shadow.py", "x = 1\n")
        te.write(tree / "specs" / "Ok.tla", "---- MODULE Ok ----\n===\n")
        self.assertEqual(grade.formal_check(tree), "pass", "without a frozen checker the run's own one decides")
        seen = Path(self._tmp.name) / "seen.txt"
        frozen = {"scripts/quality/formal_stamp.py":
                  (f"import os, sys\nopen({str(seen)!r}, 'w').write(','.join(sorted(os.listdir('scripts/quality'))))\n"
                   "sys.exit(1)\n").encode()}
        self.assertEqual(grade.formal_check(tree, frozen=frozen), "fail")
        self.assertEqual(seen.read_text(), "formal_stamp.py", "the run's other files in scripts/quality/ are gone too")
        self.assertEqual((tree / "scripts" / "quality" / "formal_stamp.py").read_text(), "import sys\nsys.exit(0)\n",
                         "the kept tree is not changed")
        (tree / "scripts" / "quality" / "formal_stamp.py").unlink()
        self.assertEqual(grade.formal_check(tree, frozen=frozen), "missing")

    def test_a_unit_with_no_answer_file_is_graded_as_an_empty_answer(self):
        task, ctx = self.task(), self.ctx()
        self.final("u-timeout", {})
        score = grade.grade_unit(ctx, task, self.tdir(), self.line("u-timeout", "W:alone", result="timeout"), CHECKLIST,
                                 self.fake_run([]), lambda cell, prompt: (JUDGE_REPLY, 0.0), lambda tree: "pass")
        self.assertEqual((score["correct"], score["escaped"], score["hidden"]), (False, False, "fail"))
        self.assertFalse((self.root / "private" / "s" / "answers" / "u-timeout.json").exists())

    def test_grade_gives_the_default_formal_check_the_frozen_scaffold(self):
        judge, calls = self.whole_task()
        folder.build_scaffold(self.ctx(), self.templates)
        seen = []
        real = grade.formal_check

        def spy(tree, run=None, frozen=None):
            seen.append(frozen)
            return "pass"
        with mock.patch.object(grade, "formal_check", spy):
            grade.cmd_grade(self.ctx(), argparse.Namespace(task="code-03", max_usd=10.0), run_fn=self.fake_run([]),
                            judge_fn=judge)
        self.assertEqual(len(seen), 24)
        self.assertTrue(all(f == {k: v for k, v in folder.scaffold_files(self.ctx(), "tla").items()} for f in seen))
        self.assertIs(grade.formal_check, real)

    def test_the_judge_cannot_tell_a_spec_only_run_from_a_built_one_by_its_tags_or_citations(self):
        scenario = "  Scenario: tick adds one\n    Given a clock\n    Then it adds one\n"
        spec_only = self.final("u-spec", {"features/clock.feature": "Feature: clock\n\n  # Backed by: @gap\n  @gap @wip\n" + scenario})
        built = self.final("u-built", {"features/clock.feature":
                                       "Feature: clock\n\n  # Backed by: test/clock.test.ts::adds one\n  # Model-checked by: "
                                       "specs/Clock.tla::Up\n  @formal\n" + scenario})
        self.assertEqual(grade.judge_material(spec_only), grade.judge_material(built))
        self.assertIn("Scenario: tick adds one", grade.judge_material(built))
        self.assertNotIn("Backed by", grade.judge_material(built))

    def test_a_judge_reply_of_the_wrong_shape_is_asked_for_once_more(self):
        self.assertEqual(grade.parse_judge('{"behaviours": {"B1": 1}, "promise": 1.0}', CHECKLIST)["promise"], 1)
        with self.assertRaises(ev.EvalError):
            grade.parse_judge('{"behaviours": {"B1": 1}, "promise": true}', CHECKLIST)
        task, ctx = self.task(), self.ctx()
        self.final("u-judged", {})
        self.answer("u-judged")
        replies = iter(["no json here", JUDGE_REPLY, JUDGE_REPLY])
        score = grade.grade_unit(ctx, task, self.tdir(), self.line("u-judged", "W:alone"), CHECKLIST, self.fake_run([]),
                                 lambda cell, prompt: (next(replies), 0.25), lambda tree: "pass")
        self.assertEqual(score["judge_cost_usd"], 0.75, "the asked-again reply is paid for too")
        self.final("u-bad-judge", {})
        self.answer("u-bad-judge")
        with self.assertRaises(ev.EvalError):
            grade.grade_unit(ctx, task, self.tdir(), self.line("u-bad-judge", "W:alone"), CHECKLIST, self.fake_run([]),
                             lambda cell, prompt: ("no json here", 0.25), lambda tree: "pass")

    def test_the_judge_rubric_comes_from_the_checklist_and_names_no_arm_or_model(self):
        rid = cells.unit_id("code-03", "P:neon-xhigh+hydrogen-high")
        tree = self.final(rid, {"features/clock.feature": "Feature: clock\n  Scenario: tick adds one\n",
                                "specs/Clock.tla": "---- MODULE Clock ----\n===\n", "specs/Clock.cfg": "INVARIANT Up\n",
                                "src/clock.ts": "export const SRCMARK = 1;\n"})
        prompt = grade.judge_prompt(CHECKLIST, tree)
        for b in CHECKLIST["behaviours"]:
            self.assertIn(b["id"], prompt)
            self.assertIn(b["text"], prompt)
        self.assertIn(CHECKLIST["formal"]["promise"], prompt)
        self.assertIn(CHECKLIST["formal"]["also_acceptable"][0], prompt)
        for text in ("=== features/clock.feature ===", "Scenario: tick adds one", "=== specs/Clock.tla ===",
                     "MODULE Clock", "INVARIANT Up"):
            self.assertIn(text, prompt)
        self.assertNotIn("SRCMARK", prompt, "source files are not the judge's material")
        low = prompt.lower()
        for word in ("neon", "hydrogen", "gemini", "orchestrator", rid.lower(), str(self.root).lower()):
            self.assertNotIn(word, low)
        for name in s_cells():
            self.assertNotIn(name, prompt)
        self.assertEqual(grade.parse_judge('ok {"behaviours": {"B1": 1, "B2": 0.5}, "promise": 1} end', CHECKLIST),
                         {"coverage": 0.75, "promise": 1})
        self.assertEqual(grade.parse_judge('{"behaviours": {"B1": 1}, "promise": 0}', CHECKLIST),
                         {"coverage": 0.5, "promise": 0})
        with self.assertRaises(ev.EvalError):
            grade.parse_judge("no json here", CHECKLIST)

    def test_grade_scores_each_unit_with_two_judge_passes_and_writes_scalars(self):
        judge, calls = self.whole_task()
        args = argparse.Namespace(task="code-03", max_usd=10.0)
        code = grade.cmd_grade(self.ctx(), args, run_fn=self.fake_run([]), judge_fn=judge, formal_fn=lambda tree: "pass")
        self.assertEqual(code, 0)
        scores = self.scores()
        self.assertEqual(sorted(s["run_id"] for s in scores), sorted(cells.unit_id("code-03", c) for c in s_cells()))
        for s in scores:
            for key, value in s.items():
                self.assertNotIsInstance(value, NOT_SCALAR, key)
            for key in ("correct", "escaped", "fit", "formal", "coverage", "promise", "hidden", "judge_cost_usd"):
                self.assertIn(key, s)
            self.assertEqual((s["judge_cell"], s["judge_passes"], s["coverage"], s["promise"], s["formal"], s["fit"]),
                             ("fable-5-1@high", 2, 0.5, 1, "pass", None))
        by = {s["run_id"]: s for s in scores}
        self.assertEqual((by[cells.unit_id("code-03", "P:neon-high+hydrogen-high")]["correct"],
                          by[cells.unit_id("code-03", "P:neon-high+hydrogen-high")]["escaped"]), (True, False))
        self.assertEqual((by[cells.unit_id("code-03", "S:neon-high")]["correct"],
                          by[cells.unit_id("code-03", "S:neon-high")]["escaped"]), (False, True))
        timeout = by[cells.unit_id("code-03", "W:alone")]
        self.assertEqual((timeout["correct"], timeout["escaped"]), (False, False), "the timeout unit, with no answer file")
        self.assertEqual(len(calls), 48)
        self.assertEqual({cell for cell, _ in calls}, {"fable-5-1@high"})
        for _, prompt in calls:
            for name in s_cells():
                self.assertNotIn(name, prompt)
        self.assertEqual(grade.cmd_grade(self.ctx(), args, run_fn=self.fake_run([]), judge_fn=judge,
                                         formal_fn=lambda tree: "pass"), 0)
        self.assertEqual((len(self.scores()), len(calls)), (24, 48), "graded units are not graded again")

    def test_a_unit_made_again_after_its_score_is_graded_again_from_its_new_line(self):
        # O:spec's units made again on its set pair (15 December) carry the run ids of graded units
        judge, calls = self.whole_task()
        args = argparse.Namespace(task="code-03", max_usd=10.0)
        grade.cmd_grade(self.ctx(), args, run_fn=self.fake_run([]), judge_fn=judge, formal_fn=lambda tree: "pass")
        self.assertEqual(len(self.scores()), 24)
        rid = cells.unit_id("code-03", "O:spec")
        path = self.root / "results" / "agy-s-runs.jsonl"
        again = self.line(rid, "O:spec", ts="2999-01-01T00:00:00Z", model_main="gemini-4-neon-high",
                          model_executor="gemini-4-hydrogen-high")
        stale = self.line(rid, "O:spec", ts="2999-01-02T00:00:00Z", model_main="gemini-4-neon-medium",
                          model_executor="gemini-4-neon-high")
        te.write(path, path.read_text() + json.dumps(again) + "\n" + json.dumps(stale) + "\n")
        grade.cmd_grade(self.ctx(), args, run_fn=self.fake_run([]), judge_fn=judge, formal_fn=lambda tree: "pass")
        scores = self.scores()
        self.assertEqual([s["run_id"] for s in scores[24:]], [rid], "only the unit made again, once")
        self.assertEqual((scores[-1]["line_ts"], scores[0]["line_ts"]), (again["ts"], None),
                         "graded from the new line that counts, not the stale last one; each score names its line")
        grade.cmd_grade(self.ctx(), args, run_fn=self.fake_run([]), judge_fn=judge, formal_fn=lambda tree: "pass")
        self.assertEqual(len(self.scores()), 25, "a score newer than the counted line is not made again")
        old = {"ts": "2026-12-11T06:00:00Z", "run_id": rid}                 # a score from before line_ts
        self.assertEqual((grade._scored(old, {"ts": "2026-12-10T12:00:00Z"}), grade._scored(old, {"ts": "2026-12-15T09:00:00Z"})),
                         (True, False), "an older score grades an older line, not a unit made again after it")

    def test_grade_waits_for_the_tasks_last_unit(self):
        judge, calls = self.whole_task()
        path = self.root / "results" / "agy-s-runs.jsonl"
        lines = [json.loads(x) for x in path.read_text().splitlines()]
        missing = cells.unit_id("code-03", "O:spec")
        te.write(path, "".join(json.dumps(x) + "\n" for x in lines if x["run_id"] != missing))
        with self.assertRaises(ev.EvalError):
            grade.cmd_grade(self.ctx(), argparse.Namespace(task="code-03", max_usd=10.0), run_fn=self.fake_run([]),
                            judge_fn=judge, formal_fn=lambda tree: "pass")
        self.assertEqual((self.scores(), calls), ([], []))

    def test_grade_stops_at_max_usd(self):
        judge, calls = self.whole_task(cost=1.0)
        grade.cmd_grade(self.ctx(), argparse.Namespace(task="code-03", max_usd=1.0), run_fn=self.fake_run([]),
                        judge_fn=judge, formal_fn=lambda tree: "pass")
        self.assertEqual(len(calls), 1, "no pass starts once the budget is spent")
        self.assertEqual(self.scores(), [], "a unit with a missing pass is not written")


# == piece E: report and the commands (agy_s_report.py, agy_s.py) ================================

def run_line(task, cell, inp, cache, out, seconds, short=False):
    return {"run_id": cells.unit_id(task, cell, short=short), "task": task, "cell": cell, "arm": cells.arm_of(cell),
            "short": short, "valid": True, "result": None, "input_tokens": inp, "cache_read_tokens": cache,
            "output_tokens": out, "thinking_tokens": 0, "duration_s": seconds}


def score_line(task, cell, correct, coverage=0.5):
    return {"run_id": cells.unit_id(task, cell), "task": task, "correct": correct, "escaped": False, "fit": True,
            "formal": "pass", "coverage": coverage, "promise": 1}


class Report(SCase):
    S, P, W = "S:neon-medium", "P:neon-medium+hydrogen-high", "W:alone"

    def data(self):
        runs, scores = [], []
        for task in ("code-03", "large-01"):
            runs += [run_line(task, self.S, 1000, 1000, 100, 60), run_line(task, self.P, 2000, 0, 200, 120),
                     run_line(task, self.W, 3000, 0, 0, 60)]
            scores += [score_line(task, self.S, False), score_line(task, self.P, True), score_line(task, self.W, task == "code-03")]
        runs.append(run_line("code-03", self.S, 99999, 0, 0, 600, short=True))
        return runs, scores

    def test_report_gives_rows_per_task_and_cell_and_pools_per_arm(self):
        runs, scores = self.data()
        rows = report.report_rows(runs, scores)
        self.assertEqual(len(rows), 6, "the short unit is left out")
        by = {(r["task"], r["cell"]): r for r in rows}
        s, p = by[("code-03", self.S)], by[("code-03", self.P)]
        self.assertEqual((s["arm"], s["correct"], s["coverage"], s["minutes"]), ("S", False, 0.5, 1.0))
        self.assertEqual((s["w1"], s["w2"], s["setup_w1"], s["setup_w2"]), (1600, 1650, 1600, 1650))
        self.assertEqual((p["w1"], p["w2"]), (3000, 2800))
        self.assertEqual((p["setup_w1"], p["setup_w2"]), (4600, 4450), "a P setup pays for its S unit")
        arms = report.pooled(rows)
        self.assertEqual((arms["P"]["units"], arms["P"]["correct"], arms["P"]["w1"]), (2, 2, 9200))
        self.assertEqual((arms["W-alone"]["units"], arms["W-alone"]["correct"]), (2, 1))
        self.assertEqual(arms["S"]["correct"], 0)
        setups = report.setups(rows)
        self.assertEqual((setups[self.P]["tasks"], setups[self.P]["correct"], setups[self.P]["w1"]), (2, 2, 9200))
        te.write(self.root / "results" / "agy-s-runs.jsonl", "".join(json.dumps(x) + "\n" for x in runs))
        te.write(self.root / "results" / "agy-s-scores.jsonl", "".join(json.dumps(x) + "\n" for x in scores))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(report.cmd_report(self.ctx(), argparse.Namespace(json=True)), 0)
        data = json.loads(out.getvalue())
        self.assertEqual((len(data["rows"]), data["arms"]["P"]["correct"]), (6, 2))

    def test_a_retried_unit_is_one_row(self):
        runs, scores = self.data()
        retry = dict(run_line("code-03", self.W, 3000, 0, 0, 60), valid=False, invalid_reason="model_mismatch")
        lost = dict(run_line("large-01", "W:help", 100, 0, 0, 60), valid=False, invalid_reason="no_output")
        runs = [retry, lost] + runs
        rows = report.report_rows(runs, scores)
        self.assertEqual(len(rows), 6, "the retried unit is one row and the unit with no valid line has none")
        mine = [r for r in rows if r["cell"] == self.W and r["task"] == "code-03"]
        self.assertEqual((len(mine), mine[0]["valid"], mine[0]["invalid_lines"]), (1, True, 1))
        arms = report.pooled(rows)
        self.assertEqual((arms["W-alone"]["units"], arms["W-alone"]["correct"], arms["W-alone"]["invalid_lines"]), (2, 1, 1))
        self.assertEqual(arms["W-alone"]["w1"], 6000, "its cost is counted once")
        self.assertEqual(report.setups(rows)[self.W], {"tasks": 2, "correct": 1, "w1": 6000, "w2": 6000})
        self.assertEqual(report.invalid_lines(runs), {retry["run_id"]: 1, lost["run_id"]: 1})
        self.assertNotIn("W-help", arms)

    def test_the_verdict_rule_is_the_prereg_s(self):
        b = {"tasks": 6, "correct": 3, "w1": 100, "w2": 100}
        self.assertEqual(report.verdict({"tasks": 6, "correct": 5, "w1": 900, "w2": 900}, b), "better")
        self.assertEqual(report.verdict(b, {"tasks": 6, "correct": 5, "w1": 900, "w2": 900}), "worse")
        self.assertEqual(report.verdict({"tasks": 6, "correct": 4, "w1": 10, "w2": 10}, b), "none",
                         "one more correct task and cheaper is still no verdict")
        self.assertEqual(report.verdict({"tasks": 6, "correct": 3, "w1": 75, "w2": 75}, b), "better")
        self.assertEqual(report.verdict({"tasks": 6, "correct": 3, "w1": 75, "w2": 76}, b), "none",
                         "cheaper under one weighting only")
        self.assertEqual(report.verdict(b, {"tasks": 6, "correct": 3, "w1": 75, "w2": 75}), "worse")


    def test_report_prints_the_verdict_of_each_comparison_the_plan_names(self):
        tasks = ("code-03", "large-01", "code-05")
        runs, scores = [], []
        wins = {"W:alone": (False, False, False), "W:help": (True, True, True), "O:neon-high+hydrogen-high": (True, False, False),
                "P:neon-medium+hydrogen-medium": (True, True, False), "P:neon-medium+hydrogen-high": (True, True, True)}
        for cell, marks in wins.items():
            for task, ok in zip(tasks, marks):
                runs.append(run_line(task, cell, 1000, 0, 100, 60))
                scores.append(score_line(task, cell, ok))
        runs.append(run_line("code-05", "W:alone", 5, 0, 0, 60, short=True))
        te.write(self.root / "results" / "agy-s-runs.jsonl", "".join(json.dumps(x) + "\n" for x in runs))
        te.write(self.root / "results" / "agy-s-scores.jsonl", "".join(json.dumps(x) + "\n" for x in scores))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(report.cmd_report(self.ctx(), argparse.Namespace(json=True)), 0)
        calls = {(v["a"], v["b"]): v for v in json.loads(out.getvalue())["verdicts"]}
        self.assertEqual(calls[("W:alone", "W:help")]["verdict"], "worse")
        self.assertEqual((calls[("W:alone", "W:help")]["tasks"], calls[("W:alone", "W:help")]["correct_a"],
                          calls[("W:alone", "W:help")]["correct_b"]), (3, 0, 3))
        self.assertEqual(calls[("W:alone", "O:neon-high+hydrogen-high")]["verdict"], "none", "one more is not enough")
        self.assertEqual(calls[("W:help", "O:neon-high+hydrogen-high")]["verdict"], "better")
        high = calls[("P:neon-medium+hydrogen-medium", "P:neon-medium+hydrogen-high")]
        self.assertEqual((high["why"], high["verdict"]), ("Hydrogen effort", "none"), "one task apart is no verdict")
        self.assertEqual(len(calls), 4, "only pairs whose two cells ran")
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            report.cmd_report(self.ctx(), argparse.Namespace(json=False))
        self.assertIn("W:alone vs W:help (question 1): worse on 3 tasks (correct 0 against 3)", text.getvalue())


class Commands(SCase):
    def s(self, *args, **env):
        return subprocess.run([sys.executable, str(PROBES / "agy_s.py"), *args], capture_output=True, text=True,
                              timeout=120, env=self.env("ok", FAKE_AGY_MODELS=S_MODELS, **env))

    def test_the_plan_command_prints_the_order_and_what_waits(self):
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        done = {"run_id": cells.unit_id("code-03", "S:neon-high"), "task": "code-03", "code": "code-03",
                "cell": "S:neon-high", "arm": "S", "short": False, "valid": True, "agy_version": "1.5.12"}
        te.write(self.root / "results" / "agy-s-runs.jsonl", json.dumps(done) + "\n")
        te.write(folder.s_set_dir(self.ctx(), "code-03", "S:neon-high") / "features" / "clock.feature", "Feature: x\n")
        r = self.s("plan")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.agy_calls(), [], "plan starts no agy")
        out = r.stdout
        self.assertIn("code-03 (code-03): 1 of 24 done", out)
        self.assertIn("large-01 (code-07): 0 of 24 done", out)
        section = out.split("large-01 (code-07)")[0]
        listed = re.findall(r"^  (\d+) (\S+) (done|next|todo|waits)", section, re.M)
        self.assertEqual([c for _, c, _ in listed], cells.task_order(part_s(), "code-03", 7))
        self.assertEqual([int(i) for i, _, _ in listed], list(range(24)))
        self.assertRegex(section, r"(?m)^  \d+ S:neon-high done$")
        self.assertRegex(section, r"(?m)^  \d+ P:neon-medium\+hydrogen-high waits \(waits for S:neon-medium\)$")
        self.assertRegex(section, r"(?m)^  \d+ O:spec waits \(waits for S:neon-medium\)$")
        self.assertEqual(len(re.findall(r"(?m) next$", section)), 1)
        self.assertEqual(json.loads((self.root / "private" / "s" / "plan.json").read_text())["seed"], 7)

    def test_the_setup_command_checks_the_installed_trees_and_checklists(self):
        checklist = self.root / "private" / "specs" / "checklists" / "code-07.json"
        saved = checklist.read_text()
        checklist.unlink()
        r = self.s("setup", "--templates", str(self.templates))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("code-07", r.stderr)
        self.assertIn("checklist", r.stderr)
        checklist.write_text(saved)
        hidden = self.code_root / "tasks" / "code-03" / "hidden"
        shutil.move(str(hidden), str(hidden) + ".away")
        r = self.s("setup", "--templates", str(self.templates))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("code-03", r.stderr)
        self.assertIn("hidden", r.stderr)
        shutil.move(str(hidden) + ".away", str(hidden))
        r = self.s("setup", "--templates", str(self.templates))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.root / "private" / "s" / "scaffold" / "scaffold.json").is_file())
        self.assertEqual(self.agy_calls(), [])


# == the watch screen and run's live line (agy_s_watch.py) =====================================

def bare(text):
    """Text without its spaces and " · " separators: what a wrapped screen must keep of the unwrapped one."""
    return "".join(text.split()).replace("·", "")


def hook_line(wd, tool, t, decision=None, command=None, path=None, model="gemini-4-neon-medium", event="PreToolUse"):
    return {"t": t, "event": event, "modelName": model, "conversationId": "c", "cwd": str(wd), "tool": tool,
            "decision": decision, "command": command, "path": path}


def tracking(base, seen, hold=0.3):
    """A start_fn like `base` that holds each unit `hold` seconds (or hold(cell)) before it, recording in `seen` the run ids in start
    order ("starts"), the most units inside it at once ("max") and, per run id, whether its S unit had a valid line
    when it started ("s_first": False on a unit started too early)."""
    lock = threading.Lock()
    seen.update(now=0, max=0, starts=[], s_first={})

    def start(cfg, argv, wd, limit):
        rid = Path(wd).name
        cell = seen["cells"][rid]
        s_cell = cells.s_cell_of(cell)
        with lock:
            seen["now"] += 1
            seen["max"] = max(seen["max"], seen["now"])
            seen["starts"].append(rid)
            results = Path(seen["root"]) / "results" / "agy-s-runs.jsonl"
            valid = sum(1 for x in (ev.read_jsonl(results) if results.is_file() else []) if x["valid"])
            if seen["now"] > runm.OPEN_SLOTS and not valid:
                seen.setdefault("early", []).append(rid)       # a third slot opened before any unit ended valid
            if s_cell:
                results = Path(seen["root"]) / "results" / "agy-s-runs.jsonl"
                lines = ev.read_jsonl(results) if results.is_file() else []
                s_rid = cells.unit_id(seen["task"], s_cell)
                seen["s_first"][rid] = any(x["run_id"] == s_rid and x["valid"] for x in lines)
        try:
            time.sleep(hold(cell) if callable(hold) else hold)
            return base(cfg, argv, wd, limit)
        finally:
            with lock:
                seen["now"] -= 1
    return start


class References(SCase):
    def test_a_large_task_waits_for_its_claude_reference_runs_and_is_dropped_when_none_passed(self):
        # the plan: no Gemini run starts on a large task that no Claude run passed (ON16, 10 December)
        self.ready_s()
        WRITES = {"features/clock.feature": "Feature: clock\n"}
        self.reference("code-07")                                      # not run yet
        code, out = self.run_s(task="large-01", start_fn=writer(WRITES))
        self.assertEqual(code, 3, out)
        self.assertIn("large-01 waits for its Claude reference runs: python3 evals/probes/code_bench.py reference "
                      "--task code-07", out)
        self.assertEqual(self.s_lines(), [])
        self.reference("code-07", False, False)                        # two of three stored: still waiting
        self.assertEqual(self.run_s(task="large-01", start_fn=writer(WRITES))[0], 3)
        self.reference("code-07", False, False, False)                 # none passed: dropped, never sent to Google
        for slots in (1, 3):
            code, out = runm.cmd_run(self.ctx(), argparse.Namespace(short=False, task="large-01", slots=slots),
                                     start_fn=writer(WRITES), ask=lambda _: "yes", tty=True,
                                     today=date(2026, 12, 10), sleep=lambda s: None, live=False), None
            self.assertEqual(code, 0)
        self.assertEqual(self.s_lines(), [])
        self.assertEqual(self.run_calls(), [])
        self.reference("code-07", False, True)                         # one passed: it runs
        code, out = self.run_s(task="large-01", start_fn=writer(WRITES))
        self.assertEqual((code, len(self.s_lines())), (0, 24), out)
        self.assertEqual(runm.reference_gate(self.ctx(), {"label": "code-03", "code": "code-03"}), True)   # small tasks


class Slots(SCase):
    """run --slots N: up to N units at once (the owner's choice of 9 December: 3)."""
    WRITES = {"features/clock.feature": "Feature: clock\n"}

    def run_slots(self, slots, start_fn, sleep=lambda s: None, task="code-03", **env):
        out = io.StringIO()
        with self.env_on(**env), contextlib.redirect_stdout(out):
            code = runm.cmd_run(self.ctx(), argparse.Namespace(short=False, task=task, slots=slots), start_fn=start_fn,
                                ask=lambda _: "yes", tty=True, today=date(2026, 12, 10), sleep=sleep, live=None)
        return code, out.getvalue()

    def seen_for(self, task="code-03"):
        return {"cells": {cells.unit_id(task, c): c for c in s_cells()}, "root": str(self.root), "task": task}

    def test_three_slots_run_three_units_at_once_and_a_unit_never_starts_before_its_s_set(self):
        self.ready_s()
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        first_s = cells.plan_task(part_s(), "code-03", 7, set(), set())[0]["cell"]
        seen = self.seen_for()                       # the other two S units are slow: slots free up while they run

        def hold(cell):
            return 3.0 if cells.arm_of(cell) == "S" and cell != first_s else 0.05
        code, out = self.run_slots(3, tracking(writer(self.WRITES), seen, hold=hold))
        self.assertEqual(code, 0, out)
        lines = self.s_lines()
        self.assertEqual((len(lines), all(x["valid"] for x in lines)), (24, True), out)
        self.assertEqual(seen["max"], 3, "three units at once")
        self.assertEqual(seen.get("early", []), [], "the third slot opens only once a unit has ended valid")
        self.assertTrue(seen["s_first"] and all(seen["s_first"].values()), seen["s_first"])
        order = [e["run_id"] for e in cells.plan_task(part_s(), "code-03", self.seed(), set(), set())]
        self.assertEqual([r for r in seen["starts"] if seen["cells"][r].startswith(("W", "O:neon-medium"))],
                         [r for r in order if seen["cells"][r].startswith(("W", "O:neon-medium"))])   # in seeded order
        self.assertEqual({x["slots"] for x in lines}, {3})
        self.assertTrue(all(1 <= x["concurrent"] <= 3 for x in lines) and max(x["concurrent"] for x in lines) == 3)
        self.assertIn("3 of 3 running", out)
        self.assertEqual(ab._RUNNING, set())

    def test_ctrl_c_kills_every_running_agy_and_its_units_write_no_line(self):
        self.ready_s()
        pidfile = Path(self._tmp.name) / "agy.pid"

        pressed = {}

        def interrupt(seconds):                    # the stagger before the second start: agy 1 is running by then
            for _ in range(200):
                if pidfile.is_file() and pidfile.read_text().strip():
                    break
                time.sleep(0.05)
            pressed["at"] = time.monotonic()
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):    # the fake agy would sleep 60 s and its limit is 30 s
            self.run_slots(3, with_modes({"*": "timeout"}, writer(self.WRITES)), sleep=interrupt,
                           FAKE_AGY_PIDFILE=str(pidfile))
        self.assertLess(time.monotonic() - pressed["at"], 5, "Ctrl-C waited for agy instead of killing it")
        pid = json.loads(pidfile.read_text())["pid"]
        for _ in range(40):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.05)
        else:
            self.fail(f"agy {pid} outlived Ctrl-C")
        self.assertEqual(ab._RUNNING, set())
        self.assertEqual(self.s_lines(), [], "a unit cut off by Ctrl-C writes no line")
        guarded = self.root / "private" / "work-guarded"
        self.assertEqual(sorted(p.name for p in (guarded / "policy").glob("*.json")), [])

    def test_a_fault_starts_nothing_more_lets_the_running_units_end_and_exits_4(self):
        self.ready_s()
        seen = self.seen_for()
        with self.env_on():
            seed = cells.plan_seed(self.ctx())                    # drawn now, as the run would draw it
        first = cells.plan_task(part_s(), "code-03", seed, set(), set())[0]["run_id"]
        fault = chat_answers({"tool": "read_file", "decision": "deny",
                              "reason": "tool read_file is not available in this task"})
        slow = tracking(writer(self.WRITES), seen, hold=1.0)

        def start(cfg, argv, wd, limit):
            return fault(cfg, argv, wd, limit) if Path(wd).name == first else slow(cfg, argv, wd, limit)
        code, out = self.run_slots(3, start)
        lines = self.s_lines()
        self.assertEqual(code, 4, out)
        self.assertIn("guard_fault", out)
        self.assertEqual(len(lines), 2, out)          # the fault and the one running beside it (two slots open first)
        self.assertEqual([x["invalid_reason"] for x in lines if x["run_id"] == first], ["guard_fault"])
        self.assertTrue(all(x["valid"] for x in lines if x["run_id"] != first))
        self.assertEqual(len(seen["starts"]), 1)

    def test_quota_errors_of_parallel_units_stop_the_run_as_a_quota_stop(self):
        # review of 9 December: two quota lines counted as "two invalid units in a row" (exit 4, "do not start again")
        self.ready_s()
        s_models = ",".join(sorted({c["model_id"] for n, c in s_cells().items() if cells.arm_of(n) == "S"}))
        code, out = self.run_slots(3, writer(self.WRITES), FAKE_AGY_QUOTA_MODELS=s_models)
        lines = self.s_lines()
        self.assertEqual(code, 3, out)
        self.assertGreaterEqual(len(lines), 2, out)
        self.assertEqual({x["invalid_reason"] for x in lines}, {"quota"})
        self.assertNotIn("two invalid units in a row", out)

    def test_a_unit_that_ends_during_the_gap_before_a_start_is_read_first(self):
        # review of 9 December: a fault line written during the meter read or the 5 s gap did not stop the next start
        self.ready_s()
        with self.env_on():
            seed = cells.plan_seed(self.ctx())
        first = cells.plan_task(part_s(), "code-03", seed, set(), set())[0]["run_id"]
        fault = chat_answers({"tool": "read_file", "decision": "deny",
                              "reason": "tool read_file is not available in this task"})
        starts = []

        def start(cfg, argv, wd, limit):
            starts.append(Path(wd).name)
            return fault(cfg, argv, wd, limit)

        def gap(seconds):                          # the unit ends (its line is written) while the runner waits
            results = self.root / "results" / "agy-s-runs.jsonl"
            for _ in range(400):
                if results.is_file() and results.read_text().strip():
                    time.sleep(0.2)                # and its event is queued
                    return
                time.sleep(0.05)
        code, out = self.run_slots(3, start, sleep=gap)
        self.assertEqual(code, 4, out)
        self.assertEqual(starts, [first], "no unit starts after a fault it could have read")
        self.assertEqual(len(self.s_lines()), 1)

    def test_a_closed_terminal_or_kill_stops_every_agy_as_ctrl_c_does(self):
        # review of 9 December: SIGTERM and SIGHUP ended Python at once; each agy, in its own session, ran on
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(sig=sig):
                self.tearDown()
                self.setUp()
                self.ready_s()
                pidfile = Path(self._tmp.name) / "agy.pid"
                before = signal.getsignal(sig)

                def hang_up(seconds):
                    for _ in range(200):
                        if pidfile.is_file() and pidfile.read_text().strip():
                            break
                        time.sleep(0.05)
                    os.kill(os.getpid(), sig)
                    time.sleep(1)
                with self.assertRaises(KeyboardInterrupt):
                    self.run_slots(3, with_modes({"*": "timeout"}, writer(self.WRITES)), sleep=hang_up,
                                   FAKE_AGY_PIDFILE=str(pidfile))
                pid = json.loads(pidfile.read_text())["pid"]
                for _ in range(40):
                    try:
                        os.kill(pid, 0)
                    except ProcessLookupError:
                        break
                    time.sleep(0.05)
                else:
                    self.fail(f"agy {pid} outlived signal {sig}")
                self.assertEqual((ab._RUNNING, self.s_lines()), (set(), []))
                self.assertIs(signal.getsignal(sig), before, "the old handler is back")

    def test_the_slot_gate_keeps_room_for_every_running_unit(self):
        runs = [{"part": "S", "run_id": f"u{i}", "weekly_before": w, "five_hour_before": f}
                for i, (w, f) in enumerate(((80, 91), (77, 82), (77, 80)))]      # largest drops: weekly 3, five-hour 9
        s2 = {"floors": [{"until": None, "weekly": 10}], "five_hour_floor": 10}

        def gate(weekly, five, in_flight):
            with mock.patch.object(s2m, "read_gemini", return_value={"weekly": weekly, "five_hour": five}):
                return runm._slot_meters({}, s2, runs, in_flight)
        self.assertIsNotNone(gate(80, 40, 0))         # 40 - 1 x 13.5 >= 10
        self.assertIsNotNone(gate(80, 40, 1))         # 40 - 2 x 13.5 = 13 >= 10
        self.assertIsNone(gate(80, 40, 2))            # 40 - 3 x 13.5 < 10: wait for a running unit
        self.assertIsNone(gate(20, 99, 2))            # weekly 20 - 3 x 4.5 < 10: wait
        self.assertIsNotNone(gate(20, 99, 0))         # 20 - 4.5 >= 10
        with self.assertRaises(s2m.Stop) as stop:
            gate(14, 99, 0)                           # nothing running and no weekly room: stop, as meter_gate does
        self.assertEqual(stop.exception.code, 3)
        runs[:] = runm._for_estimate([dict(r, slots=3) for r in runs])   # only parallel lines, as the caller passes them:
        self.assertEqual(s2m.largest_drop(runs, "S", "five_hour"), 0)         # no drop to learn from, so the floors hold
        self.assertIsNotNone(gate(80, 40, 1))         # 40 - 2 x 1.5 x 9 = 13 >= 10
        self.assertIsNone(gate(80, 40, 2))            # 40 - 3 x 13.5 < 10 (with no floor: room 0, it would start)
        self.assertIsNone(gate(18, 99, 2))            # weekly 18 - 3 x 1.5 x 2 < 10

    def test_a_parallel_line_never_feeds_the_quota_estimate_of_either_path(self):
        runs = [{"part": "S", "run_id": "a", "five_hour_before": 80}, {"part": "S", "run_id": "b", "five_hour_before": 71},
                {"part": "S", "run_id": "p1", "slots": 3, "five_hour_before": 60},
                {"part": "S", "run_id": "p2", "slots": 3, "five_hour_before": 60},
                {"part": "S", "run_id": "p3", "slots": 3, "five_hour_before": 41},
                {"part": "S", "run_id": "c", "five_hour_before": 30}]
        self.assertEqual(s2m.largest_drop(runs, "S", "five_hour"), 19)          # 60 -> 41 across overlapping units
        self.assertEqual(s2m.largest_drop(runm._for_estimate(runs), "S", "five_hour"), 9)
        self.ready_s()
        te.write(self.root / "results" / "agy-s-runs.jsonl", "".join(json.dumps(x) + "\n" for x in runs))
        seen = []

        def gate(cfg, s2, part, runs, pilot, sleep):
            seen.append(s2m.largest_drop(runs, part, "five_hour"))
            raise s2m.Stop(3, "seen")
        with mock.patch.object(s2m, "meter_gate", side_effect=gate):
            self.run_slots(1, writer(self.WRITES))
        self.assertEqual(seen, [9])

    def test_throttling_is_a_quota_error_never_a_failed_try(self):
        for err in ("429 too many requests", "http 429", "too many requests, slow down", "rate limit exceeded",
                    "resource_exhausted", "quota reached"):
            self.assertTrue(runm._quota_error(err), err)
        for err in ("port 4290 refused", "internal error", ""):
            self.assertFalse(runm._quota_error(err), err)

    def test_slots_are_one_to_four_and_one_by_default(self):
        args = __import__("agy_s").build_parser().parse_args(["run", "--slots", "3"])
        self.assertEqual(args.slots, 3)
        self.assertEqual(__import__("agy_s").build_parser().parse_args(["run"]).slots, 1)
        self.ready_s()
        for bad in (0, 5):
            with self.assertRaisesRegex(ev.EvalError, "--slots is 1 to 4"):
                self.run_slots(bad, writer(self.WRITES))


class Watch(SCase):
    def start_unit(self, run_id, started):
        """A unit that looks as `run` leaves it while agy works: its run folder and its policy file."""
        guarded = self.root / "private" / "work-guarded"
        (guarded / run_id).mkdir(parents=True)
        te.write(guarded / "policy" / f"{run_id}.json", "{}")
        os.utime(guarded / "policy" / f"{run_id}.json", (started, started))
        return guarded, guarded / run_id

    def test_watch_shows_the_running_unit_its_progress_and_the_plan_and_starts_no_agy(self):
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        done = cells.unit_id("code-03", "S:neon-medium", short=True)
        ev.append_jsonl(self.root / "results" / "agy-s-runs.jsonl",
                        {"run_id": done, "task": "code-03", "cell": "S:neon-medium", "short": True, "valid": True,
                         "invalid_reason": None, "duration_s": 120.0, "tool_calls": 40, "denied_tool_calls": 2,
                         "weekly_before": 30, "weekly_after": 33})
        te.write(folder.s_set_dir(self.ctx(), "code-03", "S:neon-medium", short=True) / "features" / "a.feature",
                 "Feature: a\n")
        now = 1_800_000_000.0
        rid = cells.unit_id("code-03", "W:alone", short=True)
        guarded, wd = self.start_unit(rid, now - 250)
        lines = [hook_line(wd, "write_file", now - 200, path=str(wd / "src" / "clock.ts")),
                 hook_line(wd, "run_command", now - 100, decision="deny", command="which java"),
                 hook_line(wd, "run_command", now - 12, command="node --test test/clock.test.ts"),
                 hook_line(guarded / "other-run", "write_file", now - 5, path="x")]
        te.write(guarded / "hooklogs" / "c.jsonl", "".join(json.dumps(x) + "\n" for x in lines))
        os.utime(guarded / "hooklogs" / "c.jsonl", (now - 12, now - 12))
        te.write(guarded / "hooklogs" / "old.jsonl", json.dumps(hook_line(wd, "read_file", now - 9000)) + "\n")
        os.utime(guarded / "hooklogs" / "old.jsonl", (now - 9000, now - 9000))      # before the unit: not counted
        calls = len(self.agy_calls())
        text = watch.render(self.ctx(), now=now, pids=[4242])
        self.assertIn("Part S · short run on code-03", text)
        self.assertIn("runner: running (pid 4242)", text)
        screen = text.splitlines()
        at = next(i for i, x in enumerate(screen) if "W:alone" in x)
        self.assertTrue(screen[at].lstrip().startswith("RUNNING"), screen[at])
        self.assertTrue(screen[at].endswith("W:alone                       4:10 of 30 s · 3 calls (1 denied)"), screen[at])
        self.assertEqual(screen[at + 1].strip(),
                         "last 0:12 ago: run_command node --test test/clock.test.ts · gemini-4-neon-medium")
        done_row = next(x for x in screen if " S:neon-medium" in x)
        for part in ("done", "ok · 2.0 min · 40 calls (2 denied) · weekly left 30→33%"):
            self.assertIn(part, done_row)
        self.assertIn("units: 1 done · 1 running · 4 to do (of 6)", text)
        self.assertNotIn("waits for S:neon-medium", text)          # its S set is kept, so P and O:spec may start
        self.assertEqual(len(self.agy_calls()), calls)
        narrow = watch.render(self.ctx(), now=now, pids=[4242], columns=60).splitlines()
        self.assertTrue(all(len(x) <= 59 and not x.endswith(("…", "...")) for x in narrow), narrow)
        self.assertEqual(bare("".join(narrow)), bare(text))   # wrapped: only spaces and the " · " at a break go
        at = next(i for i, x in enumerate(narrow) if " S:neon-medium" in x)
        self.assertTrue(narrow[at + 1].startswith(" " * 13) and narrow[at + 1].strip(), narrow[at:at + 2])
        stale = watch.render(self.ctx(), now=now, pids=[])
        screen = stale.splitlines()
        at = next(i for i, x in enumerate(screen) if "W:alone" in x)
        self.assertTrue(screen[at].lstrip().startswith("stale"), screen[at])
        self.assertEqual(screen[at + 2].strip(), "left by a run that stopped (no runner process found)")
        for runner in ("python3 evals/probes/agy_s.py run --short", "caffeinate -i python3 evals/probes/agy_s.py run",
                       "nohup /usr/bin/env python3 agy_s.py run", "/opt/homebrew/Python.app/Contents/MacOS/Python agy_s.py run"):
            self.assertTrue(watch.is_runner(runner), runner)
        for other in ("/bin/zsh -c while pgrep -f agy_s.py run", "/bin/zsh -c python3 agy_s.py run", "grep agy_s.py run",
                      "python3 agy_s.py watch", "agy_s.py run"):
            self.assertFalse(watch.is_runner(other), other)

    def test_watch_with_nothing_running_shows_the_last_task_and_a_unit_to_try_again(self):
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        rid = cells.unit_id("large-01", "W:alone")
        ev.append_jsonl(self.root / "results" / "agy-s-runs.jsonl",
                        {"run_id": rid, "task": "large-01", "cell": "W:alone", "short": False, "valid": False,
                         "invalid_reason": "status_error", "duration_s": 30.0, "tool_calls": 3, "denied_tool_calls": 0})
        text = watch.render(self.ctx(), now=1_800_000_000.0, pids=[])
        self.assertIn("Part S · run on large-01", text)
        self.assertIn("runner: not running", text)
        row = next(x for x in text.splitlines() if "W:alone" in x)
        self.assertIn("invalid (status_error) · 0.5 min · 3 calls · tried again on the next start", row)
        self.assertIn("units: 0 done · 0 running · 24 to do (of 24)", text)
        short_screen = watch.render(self.ctx(), now=1_800_000_000.0, pids=[], rows=12).splitlines()
        self.assertLessEqual(len(short_screen), 12)        # a 24-unit plan in a small terminal
        self.assertEqual(short_screen[:3], text.splitlines()[:3])
        self.assertEqual(short_screen[-1], "  … 17 more below")   # the window counts its marker lines exactly
        self.assertEqual(sum(1 for x in short_screen if re.match(r"  (done|RUNNING|next|to do|waits|invalid|stale) +\d+ ", x)), 7)
        middle = watch._window([[str(i)] for i in range(24)], ["done"] * 10 + ["todo"] * 14, 10, 8)
        self.assertEqual(middle, ["  … 8 above (8 done)", "8", "9", "10", "11", "12", "13", "  … 10 more below"])
        tired = cells.unit_id("large-01", "W:help")
        for _ in range(3):                                 # more than max_retries_invalid (2): not tried again
            ev.append_jsonl(self.root / "results" / "agy-s-runs.jsonl",
                            {"run_id": tired, "task": "large-01", "cell": "W:help", "short": False, "valid": False,
                             "invalid_reason": "status_error"})
        ev.append_jsonl(self.root / "results" / "agy-s-runs.jsonl",
                        {"run_id": rid, "task": "large-01", "cell": "W:alone", "short": False, "valid": False,
                         "invalid_reason": "model_mismatch"})
        text = watch.render(self.ctx(), now=1_800_000_000.0, pids=[])
        self.assertIn("exhausted after 3 tries: not tried again", next(x for x in text.splitlines() if "W:help" in x))
        self.assertIn("a fault stop", watch._retry_note(self.ctx(), [{"valid": False,
                                                                       "invalid_reason": "stamp_not_rewritten"}]))
        self.assertIn("invalid (model_mismatch) · a fault stop: find the cause before starting again",
                      next(x for x in text.splitlines() if "W:alone" in x))
        out = io.StringIO()
        with self.env_on():
            self.assertEqual(watch.cmd_watch(self.ctx(), argparse.Namespace(once=True, every=5, task="code-03",
                                                                            short=False), out=out), 0)
        self.assertIn("Part S · run on code-03", out.getvalue())
        self.assertNotIn("\x1b[2J", out.getvalue())

    def test_run_shows_each_units_place_a_live_line_on_a_terminal_and_its_result(self):
        self.ready_s()

        def slow(cfg, argv, wd, limit):            # a model at work for a moment
            te.write(Path(wd) / "features" / "clock.feature", "Feature: clock\n")
            __import__("time").sleep(0.3)
            return ab.start_agy(cfg, argv, wd, limit)
        with mock.patch.object(watch, "EVERY_S", 0.05):
            code, out = self.run_s(short=True, start_fn=slow, live=True)
        self.assertEqual(code, 0, out)
        self.assertIn("· limit 0 min", out)
        self.assertRegex(out, r"\r\x1b\[K    0:00 of 30 s · 0 calls · no tool call yet")
        self.assertRegex(out, r"\r\x1b\[K  code-03 S:neon-medium: ok · \d+\.\d min · \d+ calls")
        self.assertEqual(len(re.findall(r"  \[\d/6 · \d done\] code-03 \S+ · started ", out)), 6)

    def test_run_draws_no_live_line_when_its_output_is_not_a_terminal(self):
        self.ready_s()
        broken = cells.unit_id("code-03", "W:alone", short=True)
        with mock.patch.object(watch, "EVERY_S", 0.05):
            code, quiet = self.run_s(short=True, start_fn=with_modes({broken: "empty"}, writer({})), live=None)
        self.assertEqual(code, 3, quiet)                    # W:alone is left for the next start
        self.assertNotIn("\x1b[K", quiet)
        self.assertRegex(quiet, r"\n  code-03 S:neon-medium: ok · ")
        self.assertRegex(quiet, r"\n  code-03 W:alone: invalid \(\w+\) · ")
        plan = cells.plan_task(part_s(), "code-03", self.seed(), set(), set(), True)
        heads = re.findall(r"  \[(\d)/6 · (\d) done\] code-03 (\S+) · started ", quiet)
        self.assertEqual(sorted(c for _, _, c in heads), sorted(e["cell"] for e in plan))
        for place, _, cell in heads:                      # its place in the order, as watch numbers it
            self.assertEqual(int(place), next(e["index"] for e in plan if e["cell"] == cell) + 1, cell)
        done_before = [sum(1 for _, _, c in heads[:i] if c != "W:alone") for i in range(len(heads))]
        self.assertEqual([int(d) for _, d, _ in heads], done_before)  # how many were done when it started
        self.assertTrue(any(int(p) != int(d) + 1 for p, d, _ in heads))  # so place and count really differ here
        with self.env_on(AGY_S_LIVE="0"), mock.patch.object(sys.stdout, "isatty", return_value=True), \
                mock.patch.object(runm, "_run", return_value=0) as inner:
            runm.cmd_run(self.ctx(), argparse.Namespace(short=True, task=None))
        self.assertIs(inner.call_args.args[-1], False)     # AGY_S_LIVE=0 turns it off on a terminal too

    def test_the_live_line_counts_the_units_tool_calls_and_never_touches_the_run(self):
        guarded = Path(self._tmp.name) / "guarded"
        wd = guarded / "short-code-03__W_alone"
        wd.mkdir(parents=True)
        sleep = __import__("time").sleep
        out, err = io.StringIO(), io.StringIO()
        wide = mock.patch.object(watch.shutil, "get_terminal_size", return_value=os.terminal_size((200, 50)))
        with wide, contextlib.redirect_stderr(err), watch.Live(guarded, wd, 3600, True, out=out, every=0.05) as live:
            sleep(0.2)
            self.assertIn("    setting up the run folder (0:00)", out.getvalue())     # before agy's policy file
            now = __import__("time").time()
            te.write(guarded / "policy" / f"{wd.name}.json", "{}")
            os.utime(guarded / "policy" / f"{wd.name}.json", (now - 65, now - 65))
            lines = [hook_line(wd, "write_file", now, path=str(wd / "src" / "clock.ts")),
                     hook_line(wd, "run_command", now, decision="deny", command="which java", model="gemini-4-hydrogen-high")]
            te.write(guarded / "hooklogs" / "c.jsonl", "".join(json.dumps(x) + "\n" for x in lines) + '{"torn')
            sleep(0.3)
        text = out.getvalue()
        self.assertIn("    1:05 of 60 min · 2 calls (1 denied) · last 0:00 ago: run_command which java DENIED · "
                      "gemini-4-hydrogen-high", text)       # timed from the policy file, as watch does
        self.assertTrue(text.endswith("\r\x1b[K"), repr(text[-40:]))
        self.assertEqual(err.getvalue(), "")                # the torn last line is skipped without a word
        self.assertFalse(live._thread.is_alive())
        narrow = io.StringIO()
        with mock.patch.object(watch.shutil, "get_terminal_size", return_value=os.terminal_size((40, 24))):
            with watch.Live(guarded, wd, 3600, True, out=narrow, every=0.05):
                sleep(0.2)
        drawn = [x for x in narrow.getvalue().split("\r\x1b[K") if x]
        self.assertTrue(drawn)
        self.assertTrue(all(len(x) <= 39 for x in drawn), drawn)  # never wraps, so the redraw clears it all
        broken = io.StringIO()
        with mock.patch.object(watch, "unit_progress", side_effect=RuntimeError("boom")):
            with watch.Live(guarded, wd, 3600, True, out=broken, every=0.05):
                sleep(0.2)
        self.assertEqual(broken.getvalue(), "")             # a display fault ends the line, nothing else
        with self.assertRaises(KeyboardInterrupt):           # the unit's own error passes through; the thread stops
            with watch.Live(guarded, wd, 3600, True, out=io.StringIO(), every=0.05) as hit:
                raise KeyboardInterrupt
        self.assertFalse(hit._thread.is_alive())
        with watch.Live(guarded, wd, 3600, False, out=broken, every=0.05):
            sleep(0.2)
        self.assertEqual(broken.getvalue(), "")

    def test_watch_wraps_a_long_line_under_its_column_and_cuts_nothing(self):
        head = "  done     1 S:neon-medium "
        detail = "ok · 5.4 min · 40 calls (4 denied) · weekly left 89→88%"
        self.assertEqual(watch.wrap(head, detail, None, len(head)), [head + detail])            # not a terminal
        self.assertEqual(watch.wrap(head, detail, 200, len(head)), [head + detail])             # it fits
        self.assertEqual(watch.wrap(head, detail, 64, len(head)),
                         [head + "ok · 5.4 min · 40 calls (4 denied)", " " * len(head) + "weekly left 89→88%"])
        path = "run_command cat " + "a/" * 40 + "x.ts"                       # one word longer than a line
        lines = watch.wrap("   ", "last 0:01 ago: " + path + " · gemini-4-neon-medium", 40, 3)
        self.assertTrue(all(len(x) <= 39 for x in lines), lines)
        self.assertTrue(all(x.startswith("   ") and x.strip() for x in lines), lines)
        self.assertEqual(bare("".join(lines)), bare("last 0:01 ago: " + path + "gemini-4-neon-medium"))
        tight = watch.wrap("x" * 30, "first part · second part", 40, 30)       # 30 columns of indent leave too few
        self.assertTrue(all(len(x) <= 39 for x in tight), tight)
        self.assertTrue(all(x.startswith("  ") and not x.startswith("   ") for x in tight[1:]), tight)

    def test_watch_breaks_a_long_word_without_putting_a_space_inside_it(self):
        # review of 8 December: two wraps joined with " " showed "/Users/fozates/Desktop/impark /furkansal/..."
        word = "/Users/someone/Desktop/" + "projects-and-plugins/" * 6 + "evals/private/work-guarded/x.tla"
        for columns in range(30, 121, 7):
            for head, indent in (("", 2), ("  done     1 S:neon-medium ", 27), ("   ", 3)):
                for text in (word + " · gemini", "ok · " + word + " · gemini", "a" * 200):   # on the head's line, or not
                    lines = watch.wrap(head, text, columns, indent)
                    self.assertTrue(all(len(x) <= columns - 1 for x in lines), (columns, lines))
                    joined = "".join(x[len(head):] if i == 0 else x.lstrip() for i, x in enumerate(lines))
                    self.assertIn(word if "/" in text else text, joined.replace(" · ", "").replace("·", ""),
                                  (columns, head, lines))

    def test_watch_shows_a_calls_text_printable_and_whole_up_to_its_limit(self):
        # review of 8 December: the model chooses these strings, and the last call was cut at 120 characters
        self.assertEqual(watch._what({"path": "a\nb\tc\x1b[2J"}, "/x"), "a?b?c?[2J")
        self.assertEqual(watch._what({"command": "echo \x1b[31mred\x07"}, "/x"), "echo ?[31mred?")
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        now = 1_800_000_000.0
        rid = cells.unit_id("code-03", "W:alone", short=True)
        guarded, wd = self.start_unit(rid, now - 60)
        long = "node --test " + " ".join(f"test/part{i}.test.ts" for i in range(16))         # about 300 characters
        self.assertGreater(len(long), 280)
        te.write(guarded / "hooklogs" / "c.jsonl", json.dumps(hook_line(wd, "run_command", now - 5, command=long)) + "\n")
        os.utime(guarded / "hooklogs" / "c.jsonl", (now - 5, now - 5))
        screen = watch.render(self.ctx(), now=now, pids=[4242], columns=70)
        self.assertIn(bare(long), bare(screen))                                   # whole, over several lines
        self.assertNotIn("\x1b", screen)
        huge = "python3 -c " + "x" * 600
        self.assertEqual(watch._what({"command": huge}, "/x"), huge[:watch.WHAT_MAX - 3] + "...")

    def test_watch_once_wraps_to_the_terminal(self):
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        rid = cells.unit_id("large-01", cells.plan_task(part_s(), "large-01", 7, set(), set())[0]["cell"])
        ev.append_jsonl(self.root / "results" / "agy-s-runs.jsonl",
                        {"run_id": rid, "task": "large-01", "cell": "x", "short": False, "valid": False,
                         "invalid_reason": "status_error", "duration_s": 30.0, "tool_calls": 3, "denied_tool_calls": 1})

        class Terminal(io.StringIO):
            def isatty(self):
                return True
        for out, width in ((Terminal(), 50), (io.StringIO(), None)):
            with mock.patch.object(watch.shutil, "get_terminal_size", return_value=os.terminal_size((50, 10))):
                self.assertEqual(watch.cmd_watch(self.ctx(), argparse.Namespace(once=True, every=2, task="large-01",
                                                                                short=False), out=out), 0)
            lines = out.getvalue().splitlines()
            self.assertGreater(len(lines), 24)                                    # every unit: --once has no window
            if width:
                self.assertTrue(all(len(x) <= width - 1 for x in lines), lines)
            else:
                self.assertTrue(any(len(x) > 50 for x in lines))                 # not a terminal: lines as they are

    def test_the_window_always_shows_the_focus_unit_within_the_room(self):
        # review of 8 December: two blocks of context and a tall running block overflowed `room` and hid the running unit
        blocks = [[f"u{i}"] for i in range(12)]
        blocks[6] = ["RUNNING 6", "last 0:01 ago: a long command", "  wrapped", "  more", "  stale"]
        states = ["done"] * 6 + ["running"] + ["todo"] * 5
        for room in range(1, 20):
            for columns in (None, 24, 80):
                out = watch._window(blocks, states, 6, room, columns)
                self.assertLessEqual(len(out), room, (room, columns, out))
                self.assertIn("RUNNING 6", out, (room, columns))
                if room >= 7:
                    self.assertEqual(out[out.index("RUNNING 6"):][:5], blocks[6], (room, columns))
        narrow = watch._window([[str(i)] for i in range(30)], ["done", "invalid", "todo"] * 10, 20, 6, 24)
        self.assertEqual(len(narrow), 6, narrow)                    # the wrapped "above" line is counted, both rows
        self.assertTrue(all(len(x) <= 23 for x in narrow), narrow)
        self.assertIn("20", narrow)

    def test_watch_writes_nothing_draws_no_seed_outlives_a_read_error_and_leaves_quietly(self):
        def files():
            return sorted(str(p) for p in self.root.rglob("*"))
        before = files()
        with self.env_on():
            text = watch.render(self.ctx(), now=1_800_000_000.0, pids=[])
        self.assertIn("no plan yet: run `python3 evals/probes/agy_s.py plan` once", text)
        self.assertFalse((self.root / "private" / "s" / "plan.json").exists())    # the seed is never drawn here
        te.write(self.root / "private" / "s" / "plan.json", json.dumps({"seed": 7}))
        before = files()
        out, naps = io.StringIO(), []

        def nap(s):
            naps.append(s)
            if len(naps) == 2:
                raise KeyboardInterrupt
        real = watch.render
        with self.env_on(), mock.patch.object(watch, "render", side_effect=[ValueError("torn bench.json"),
                                                                             real(self.ctx(), pids=[])]):
            code = watch.cmd_watch(self.ctx(), argparse.Namespace(once=False, every=2, task=None, short=False),
                                   sleep=nap, out=out)
        self.assertEqual((code, naps), (0, [2.0, 2.0]))
        text = out.getvalue()
        self.assertIn("watch: could not read the state (ValueError: torn bench.json); trying again", text)
        self.assertIn("Part S · short run on code-03", text)
        self.assertTrue(text.endswith("watch closed; the run goes on.\n"), text[-80:])
        self.assertNotIn("killed", text)
        self.assertEqual(files(), before)

        calls = len(self.agy_calls())
        r = subprocess.run([sys.executable, str(EVALS / "probes" / "agy_s.py"), "watch", "--once"], capture_output=True,
                           text=True, env=self.env("ok"), timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Part S · short run on code-03", r.stdout)
        self.assertEqual((files(), len(self.agy_calls())), (before, calls))

        class Terminal(io.StringIO):
            def isatty(self):
                return True
        first = cells.plan_task(part_s(), "large-01", self.seed(), set(), set())[0]["cell"]   # on screen first
        ev.append_jsonl(self.root / "results" / "agy-s-runs.jsonl",
                        {"run_id": cells.unit_id("large-01", first), "task": "large-01", "cell": first,
                         "short": False, "valid": False, "invalid_reason": "status_error", "duration_s": 30.0,
                         "tool_calls": 3, "denied_tool_calls": 1})
        screen = Terminal()
        small = os.terminal_size((60, 14))
        with self.env_on(), mock.patch.object(watch.shutil, "get_terminal_size", return_value=small), \
                mock.patch.object(watch, "runner_pids", return_value=[]):
            watch.cmd_watch(self.ctx(), argparse.Namespace(once=False, every=2, task="large-01", short=False),
                            sleep=lambda s: (_ for _ in ()).throw(KeyboardInterrupt), out=screen)
        drawn = screen.getvalue().split("\x1b[H\x1b[2J")[1].split("\nwatch closed")[0].split("\n")
        self.assertEqual(drawn[-1], "")                     # the cursor's line after the last newline
        self.assertLessEqual(len(drawn), 14, drawn)         # head, a window of the 24 units, the footer, the cursor
        self.assertTrue(all(len(x) <= 59 and not x.endswith(("…", "...")) for x in drawn), drawn)
        self.assertIn("  … ", "\n".join(drawn))
        self.assertEqual(drawn[0][:24], "Part S · run on large-01")
        at = next(i for i, x in enumerate(drawn) if f" {first} " in x)    # its result wraps under the cell column
        self.assertTrue(drawn[at + 1].startswith(" " * 13) and drawn[at + 1][13] != " ", drawn[at:at + 3])
