"""Tests for evals/probes/split_bench.py, the tool of the split-tests eval (pre-registration of 2026-12-15):
the version check, steps S, U and R of a split set, coding against a named suite, the spend stop and the
round projection, the version rule, the Antigravity overlap note, fit and cross.

The model steps run against tests/fixtures/code_fake_claude.py, a stub claude that writes and edits files in
its working folder as each test scripts it. The test runs are REAL sandboxed pytest runs on a tiny project
in a temp folder. No test calls a model, reaches the network, reads evals/private or writes inside the
repository.
"""

import contextlib
import io
import json
import os
import shlex
import shutil
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "darwin" or not Path("/usr/bin/sandbox-exec").exists() or not shutil.which("node"),
    reason="split_bench needs macOS sandbox-exec and node")

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
sys.path.insert(0, str(EVALS))
sys.path.insert(0, str(EVALS / "probes"))

import evalkit as ev  # noqa: E402
import split_bench as sb  # noqa: E402

cb = sb.cb
sa = sb.sa
FAKE = Path(__file__).resolve().parent / "fixtures" / "code_fake_claude.py"
MARKER = "ZQXSPLIT4417"
# The cells of the rules ("The two arms"), typed here from the rules file.
OPUS, SONNET, HAIKU = "opus-5-5@high", "sonnet-5-5@high", "haiku-5-5@medium"
MODEL_IDS = {c: "claude-test-" + c.replace("@", "-at-") for c in (OPUS, SONNET, HAIKU)}
VERSION = "2.1.325"

MOD = "def add(a, b):\n    return a + b\n"
CODE_GOOD = {"mod.py": MOD + "\n\ndef mul(a, b):\n    return a * b\n"}
CODE_WRONG = {"mod.py": MOD + "\n\ndef mul(a, b):\n    return a + b\n"}
HIDDEN = "from mod import mul\n\ndef test_hidden():\n    assert mul(2, 3) == 6\n"
SCEN = f"mul multiplies two numbers {MARKER}"
FEATURE = f"Feature: mul\n\n  Scenario: {SCEN}\n    Given two numbers\n    Then mul gives their product\n"
ACCEPT_FILE = f"from mod import mul\n\n\n# Scenario: {SCEN}\ndef test_acc_mul():\n    assert mul(2, 3) == 6\n"
ACCEPT = {"features/mul.feature": FEATURE, "tests/test_acceptance_mul.py": ACCEPT_FILE}
UNIT = {"tests/test_mul_unit.py": "from mod import mul\n\ndef test_unit_mul():\n    assert mul(3, 3) == 9\n"}
SUITE_1 = {"tests/test_mul_w.py": "from mod import mul\n\ndef test_mul_w():\n    assert mul(2, 3) == 6\n"}
SUITE_2 = {"tests/test_mul_k.py": "from mod import mul\n\ndef test_mul_k():\n    assert mul(2, 2) == 4\n"}
TS = "2026-12-15T10:00:00Z"


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def harness(cap=6):
    return {"harness_version": 1, "repeats_default": 3, "max_retries_invalid": 2,
            "runner": {"claude_bin": f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE))}",
                       "flags": ["--restricted", "--strict-mcp-config", "--no-session-persistence",
                                 "--disable-slash-commands", "--output-format", "json"],
                       "tools_files": "Read,Grep,Glob", "tools_inline": "", "timeout_s": 20,
                       "max_budget_usd_per_run": cap, "jobs": 4, "system_prompt": "Runner."},
            "answer_markers": ["===ANSWER===", "===END==="],
            "judge": {"cell": "fable-5-1@high", "repeats": 2, "system_prompt": "Judge."},
            "decision": {"noticed_extra_misses": 1, "confirmation_tasks_min": 2}}


def record(code):
    return {"code": code, "project_dir": "/abs/project", "before": "a" * 40, "after": "b" * 40,
            "language": "python", "rating": "easy", "runner": "pytest", "test_cwd": ".",
            "hidden_tests": ["tests/test_mul.py"], "run_files": ["tests/test_mul.py"],
            "test_patterns": ["tests/**"], "runner_config": ["pytest.ini"], "source_files": ["mod.py"],
            "names": ["mul"], "node_modules": None, "strip": [], "brief": f"briefs/{code}.md"}


def stored_t_lines(code, cost, cell=OPUS):
    """The record of 2026-11-14: two stored step-T runs of a cell on a task, each red at try 1."""
    out = []
    for run in (1, 2):
        out.append({"kind": "model", "step": "T", "task": code, "cell": cell, "arm": None, "run": run, "try": 1,
                    "attempt": 1, "valid": True, "infra": False, "cost_usd": cost, "cost_unknown": False,
                    "duration_ms": 1000, "ts": TS})
        out.append({"kind": "check", "step": "T", "task": code, "cell": cell, "arm": None, "run": run, "try": 1,
                    "what": "red_first", "suite": f"{cell}#{run}", "result": "fail", "tests": 1, "failed": 1,
                    "seconds": 0.5, "ts": TS})
    return out


class SB:
    """A temp code_bench root with installed python tasks, a temp evals folder wired to the stub claude, a
    synthetic record of 2026-11-14, and helpers to script the stub and read the records."""

    def __init__(self, tmp_path, monkeypatch, codes=("code-01",), stored_mean=0.25, cells=None):
        self.tmp = tmp_path
        self.root, self.evals, self.work = tmp_path / "root", tmp_path / "evals", tmp_path / "work"
        self.results = tmp_path / "results" / "split-runs.jsonl"
        self.code_results = tmp_path / "results" / "code-runs.jsonl"
        self.log, self.state, self.script_path = tmp_path / "calls.jsonl", tmp_path / "state.json", tmp_path / "s.json"
        write(self.evals / "harness.json", json.dumps(harness()))
        write(self.evals / "cells.json", json.dumps({"cells": cells or {
            c: {"model_id": m, "effort": c.split("@")[1]} for c, m in MODEL_IDS.items()}}))
        write(self.evals / "rows.json", json.dumps({"rows": []}))
        for code in codes:
            write(self.root / "briefs" / f"{code}.md", f"Brief {MARKER}: add mul(a, b) to mod.py; it returns a * b.\n")
            td = self.root / "tasks" / code
            write(td / "start/mod.py", MOD)
            write(td / "start/tests/test_add.py", "from mod import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")
            write(td / "reference/mod.py", CODE_GOOD["mod.py"])
            write(td / "reference/tests/test_add.py", (td / "start/tests/test_add.py").read_text())
            write(td / "hidden/tests/test_mul.py", HIDDEN)
            write(td / "installed.json", json.dumps({"code": code, "ok": True, "reason": None,
                                                     "reference_seconds": 0.5, "task_hash": "h" * 64}))
        write(self.root / "tasks.json", json.dumps({"tasks": [record(c) for c in codes]}))
        lines = stored_t_lines("code-01", stored_mean) + stored_t_lines("code-05", stored_mean)
        write(self.code_results, "".join(json.dumps(x) + "\n" for x in lines))
        for k, v in {"CODE_FAKE_LOG": self.log, "CODE_FAKE_STATE": self.state,
                     "CODE_FAKE_SCRIPT": self.script_path}.items():
            monkeypatch.setenv(k, str(v))
        monkeypatch.delenv("CODE_FAKE_VERSION", raising=False)
        monkeypatch.delenv("DISABLE_AUTOUPDATER", raising=False)
        monkeypatch.setattr(cb, "selftest", lambda *a, **k: {"pytest": "pass", "node-test": "pass",
                                                             "vitest": "skipped", "ok": True})
        monkeypatch.setattr(cb, "INFRA_WAITS_S", (0.0, 0.0))
        monkeypatch.setattr(sb, "process_commands", lambda: "")
        self.script()

    def script(self, **kinds):
        write(self.script_path, json.dumps(kinds))
        self.state.unlink(missing_ok=True)

    def cli(self, cmd, *extra):
        args = [cmd, "--root", str(self.root), "--results", str(self.results), "--code-results",
                str(self.code_results), "--evals-dir", str(self.evals), "--work", str(self.work), *extra]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sb.main(args)
        return code, out.getvalue(), err.getvalue()

    def calls(self, kind=None):
        rows = ev.read_jsonl(self.log) if self.log.exists() else []
        return [r for r in rows if kind is None or r["kind"] == kind]

    def public(self, **match):
        rows = ev.read_jsonl(self.results) if self.results.exists() else []
        return [x for x in rows if all(x.get(k) == v for k, v in match.items())]

    def seed_one_writer(self, code="code-01", suites=(SUITE_1, SUITE_2)):
        for run, files in enumerate(suites, 1):
            d = cb.suite_dir(self.root, code, OPUS, run)
            for rel, text in files.items():
                write(d / "files" / rel, text)
            write(d / "meta.json", json.dumps({"task": code, "cell": OPUS, "run": run, "ended": "done",
                                               "files": sorted(files)}))

    def seed_version_ok(self, cost=0.25):
        rec = sb.Records(self.results, self.tmp / "private.jsonl")
        for code in ("code-01", "code-05"):
            rec.model({"step": "V", "task": code, "cell": OPUS, "run": 1, "try": 1, "attempt": 1, "valid": True,
                       "infra": False, "cost_usd": cost, "cost_unknown": False, "cli_version": VERSION})
            rec.check(step="V", task=code, what="red_first", result="load_error_missing_name", cell=OPUS, run=1,
                      try_=1)

    def seed_one_writer_done(self, code="code-01"):
        for k in (1, 2, 3, 4):
            write(sb.run_dir(self.root, code, "one_writer", k) / "meta.json", json.dumps({"seeded": True}))

    def seed_set(self, n=1, files=None, code="code-01"):
        files = files or {**ACCEPT, **UNIT}
        d = sb.set_dir(self.root, code, n)
        for rel, text in files.items():
            write(d / "files" / rel, text)
        write(d / "meta.json", json.dumps({"task": code, "round": n, "files": sorted(files)}))

    def set_meta(self, n=1, code="code-01"):
        return json.loads((sb.set_dir(self.root, code, n) / "meta.json").read_text())

    def run_meta(self, arm, run, code="code-01"):
        return json.loads((sb.run_dir(self.root, code, arm, run) / "meta.json").read_text())

    def private(self):
        path = sb.split_dir(self.root) / "attempts.jsonl"
        return ev.read_jsonl(path) if path.exists() else []

    def has_set(self, n=1, code="code-01"):
        return (sb.set_dir(self.root, code, n) / "meta.json").exists()


def pilot_script(b, **over):
    kinds = {"S": [{"write": ACCEPT}], "U": [{"write": UNIT}], "R": [{}], "B": [{"write": CODE_GOOD}]}
    kinds.update(over)
    b.script(**kinds)


# -- records ---------------------------------------------------------------------------------------------------

def model_line(**over):
    line = {k: None for k in sb.MODEL_KEYS}
    line.update(kind="model", step="R", task="code-01", arm="split", cell=OPUS, round=1, run=1, suite="split#1",
                ts=TS, resume="warm", gap_s=12.5, agy_overlap=False, cli_version="2.1.347")
    line.update(over)
    return line


@pytest.mark.parametrize("over", [{"suite": "tests/test_x.py"}, {"resume": "lukewarm"}, {"arm": "B"},
                                  {"cli_version": "2.1.347 (Claude Code)"}, {"agy_overlap": "yes"},
                                  {"gap_s": "12 s"}, {"extra": 1}])
def test_public_line_refuses_text_unknown_keys_and_unknown_words(over):
    with pytest.raises(ValueError):
        sb.public_line(model_line(**over))
    assert sb.public_line(model_line()) and sb.public_line(model_line(step="C", arm="one_writer",
                                                                      suite="opus-5-5@high#2", resume=None))


# -- plan, selftest ----------------------------------------------------------------------------------------------

def test_plan_prints_every_steps_projection_and_the_rounds_with_no_model(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    code, out, err = b.cli("plan")
    assert code == 0, err
    # the rules' table "Expected cost", typed here: one split set per task and the sums
    assert "code-01  $0.844  $0.844  $0.328  $0.443  $0.015  $1.630" in out
    assert "code-03    -     $2.735  $0.793  $0.512  $0.011  $4.051" in out
    assert "version check left: $1.50" in out
    assert "round 3: left $14.56, cumulative $45.85: fits" in out
    assert "round 4: left $14.56, cumulative $60.41: fits" in out
    assert b.calls() == []
    code, out, _ = b.cli("selftest")
    assert code == 0 and "ok" in out and b.calls() == []


def test_max_usd_above_the_stop_is_refused(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    for cmd in (("plan",), ("version-check",), ("run", "--round", "1")):
        code, _, err = b.cli(*cmd, "--max-usd", "93.51")
        assert (code, err.strip()) == (2, "split_bench: error: max_usd_above_stop")
    assert b.calls() == []
    assert sb.STOP_USD == 100 - 6 - 0.5


# -- the version check -------------------------------------------------------------------------------------------

def test_version_check_runs_two_fresh_opus_step_t_runs_and_is_valid_inside_the_band(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch, codes=("code-01", "code-05"), stored_mean=0.25)
    b.script(T=[{"write": SUITE_1, "cost": 0.3}])
    code, out, err = b.cli("version-check")
    assert code == 0, err
    calls = b.calls()
    assert [c["model"] for c in calls] == [MODEL_IDS[OPUS]] * 2 and all(c["kind"] == "T" for c in calls)
    assert cb.INSTRUCTIONS["T"] in calls[0]["prompt"]
    assert [x["task"] for x in b.public(kind="model", step="V")] == ["code-01", "code-05"]
    assert "code-01 version check: fresh $0.300, band $0.188 to $0.312: inside" in out
    assert "version check: valid" in out
    assert (sb.version_dir(b.root, "code-05") / "files/tests/test_mul_w.py").exists()


def test_version_check_outside_the_band_is_not_valid_and_no_round_starts(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch, codes=("code-01", "code-05"), stored_mean=0.25)
    b.seed_one_writer()
    b.script(T=[{"write": SUITE_1, "cost": 0.32}])
    code, out, _ = b.cli("version-check")
    assert code == 1 and "version check: not valid" in out and "outside" in out
    n = len(b.calls())
    code, _, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: version_check_failed") and len(b.calls()) == n


def test_no_round_starts_before_the_version_check(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    code, _, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: version_check_missing") and b.calls() == []


# -- a split set ---------------------------------------------------------------------------------------------------

def test_a_split_set_runs_s_u_and_r_in_one_folder_and_r_resumes_the_session_of_s(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    b.seed_version_ok()
    pilot_script(b)
    code, out, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert code == 0, err
    s, u, r = b.calls("S")[0], b.calls("U")[0], b.calls("R")[0]
    assert (s["model"], u["model"], r["model"]) == (MODEL_IDS[OPUS], MODEL_IDS[SONNET], MODEL_IDS[OPUS])
    assert s["cwd"] == u["cwd"] == r["cwd"]
    assert r["resume"] == s["session_id"] and s["resume"] is None and u["resume"] is None
    assert "--no-session-persistence" not in s["argv"] and "--no-session-persistence" not in r["argv"]
    assert "--no-session-persistence" in u["argv"]
    assert "features/" in s["prompt"] and "tests/test_acceptance_<topic>.py" in s["prompt"]
    assert "- features/mul.feature" in u["prompt"] and "- tests/test_acceptance_mul.py" in u["prompt"]
    assert "- tests/test_mul_unit.py" in r["prompt"] and MARKER not in r["prompt"]    # resumed: no brief again
    rline = b.public(kind="model", step="R")[0]
    assert rline["resume"] == "warm" and 0 <= rline["gap_s"] < 300 and rline["unit_changed"] == 0
    assert [(x["what"], x["result"]) for x in b.public(kind="check", arm="split")] == [
        ("scenarios", "pass"), ("acceptance_red", "load_error_missing_name"), ("unit_red", "load_error_missing_name"),
        ("given", "pass"), ("hidden", "pass")]
    m = b.set_meta()
    assert m["features"] == ["features/mul.feature"] and m["acceptance"] == ["tests/test_acceptance_mul.py"]
    assert m["unit"] == ["tests/test_mul_unit.py"] and m["resume"] == "warm"
    coder = b.calls("B")[-1]
    assert coder["model"] == MODEL_IDS[HAIKU] and coder["cwd"] != s["cwd"]
    for p in ("features/mul.feature", "tests/test_acceptance_mul.py", "tests/test_mul_unit.py"):
        assert f"- {p}" in coder["prompt"] and p in coder["files"]
    assert b.run_meta("split", 1)["correct"] is True


def test_round_1_codes_each_stored_one_writer_suite_twice_before_the_split_set(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()                       # suite #2 is not fit (it passes on start): it is coded all the same
    b.seed_version_ok()
    pilot_script(b)
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    assert [c["kind"] for c in b.calls()] == ["B", "B", "B", "B", "S", "U", "R", "B"]
    one = b.public(kind="model", arm="one_writer")
    assert [(x["run"], x["suite"], x["cell"]) for x in one] == [
        (1, "opus-5-5@high#1", HAIKU), (2, "opus-5-5@high#1", HAIKU), (3, "opus-5-5@high#2", HAIKU),
        (4, "opus-5-5@high#2", HAIKU)]
    first, third = b.calls("B")[0], b.calls("B")[2]
    assert "- tests/test_mul_w.py" in first["prompt"] and "- tests/test_mul_k.py" in third["prompt"]
    assert cb.INSTRUCTIONS["B"] in first["prompt"]
    assert all(b.run_meta("one_writer", k)["correct"] for k in (1, 2, 3, 4))
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0 and len(b.calls()) == 8   # stored: not again


def test_step_s_scenarios_must_be_named_by_an_acceptance_test_and_the_acceptance_tests_red(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    second = "mul of zero is zero"
    feature2 = FEATURE + f"\n  Scenario: {second}\n    Then mul(0, 5) is 0\n"
    green = {"tests/test_acceptance_mul.py": f"# Scenario: {SCEN}\n# Scenario:   MUL OF ZERO is zero\n"
                                             "def test_acc():\n    assert True\n"}
    full = {"tests/test_acceptance_mul.py": ACCEPT_FILE + f"\n\n# Scenario: {second}\n"
            "def test_acc_zero():\n    assert mul(0, 5) == 0\n"}
    pilot_script(b, S=[{"write": {**ACCEPT, "features/mul.feature": feature2}}, {"write": green}, {"write": full}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    s = b.calls("S")
    assert len(s) == 3
    assert sb.NOTE_UNCOVERED in s[1]["prompt"] and second in s[1]["prompt"]
    assert sb.NOTE_NOT_RED in s[2]["prompt"]
    got = [(x["what"], x["try"], x["result"], x["tests"], x["failed"]) for x in b.public(kind="check", step="S")]
    assert got[0] == ("scenarios", 1, "fail", 2, 1)
    assert [g[:3] for g in got[1:]] == [("scenarios", 2, "pass"), ("acceptance_red", 2, "pass"),
                                        ("scenarios", 3, "pass"), ("acceptance_red", 3, "load_error_missing_name")]


def test_the_scenarios_check_reads_scenario_lines_and_comment_lines(tmp_path):
    task = cb.validate_task(record("code-01"))
    copy = tmp_path / "c"
    write(copy / "features/a.feature", "Feature: f\n  # Scenario: commented out\n  Scenario Outline: One <x>\n"
                                       "  Example: Two\n")
    write(copy / "tests/test_acceptance_a.py", "# Scenario: one   <X>\n# scenario: Two\n")   # keyword as written
    write(copy / "tests/helper_acceptance.py", "# Scenario: Two\n")      # not a file the runner would run
    write(copy / "tests/test_b.py", "# Scenario: Two\n")                 # runnable, but no "acceptance" in the name
    kept = ["features/a.feature", "tests/test_acceptance_a.py", "tests/helper_acceptance.py", "tests/test_b.py"]
    c = sb.coverage(copy, kept, task)
    assert (c["word"], c["scenarios"], c["uncovered"]) == ("fail", 2, 1) and "Two" in c["note"]
    write(copy / "tests/test_acceptance_a.py", "# Scenario: One <x>\n/* Scenario: two */\n")
    assert sb.coverage(copy, kept, task)["word"] == "pass"
    assert sb.coverage(copy, kept[1:], task)["word"] == "no_tests"
    assert sb.coverage(copy, kept[:1], task)["note"] == sb.NOTE_NO_ACCEPTANCE
    assert sb.coverage(copy, ["features/../a.feature"], task)["word"] == "no_tests"


def test_step_s_keeps_test_and_feature_files_and_reverts_every_other_change(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    pilot_script(b, S=[{"write": {**ACCEPT, **CODE_GOOD, "notes.txt": "n\n", "features/readme.txt": "r\n",
                                  "docs/x.feature": FEATURE}}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    assert b.public(kind="model", step="S")[0]["files_dropped"] == 4
    u = b.calls("U")[0]
    assert "notes.txt" not in u["files"] and "docs/x.feature" not in u["files"]
    assert b.set_meta()["s_files"] == ["features/mul.feature", "tests/test_acceptance_mul.py"]
    assert b.public(what="acceptance_red")[0]["result"] == "load_error_missing_name"     # mod.py was put back


def test_step_u_works_with_the_scenarios_locked_and_must_leave_red_unit_tests(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    tamper = {"tests/test_acceptance_mul.py": "def test_x():\n    assert True\n", "features/extra.feature": FEATURE,
              "tests/test_acceptance_more.py": "def test_y():\n    assert True\n", "pytest.ini": "[pytest]\n", **UNIT}
    green = {"tests/test_mul_unit.py": "def test_unit():\n    assert True\n"}
    pilot_script(b, U=[{"write": tamper}, {"write": green}, {"write": UNIT}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    u = b.calls("U")
    assert len(u) == 3
    assert cb.NOTE_LOCKED in u[1]["prompt"] and "Put back: pytest.ini, tests/test_acceptance_mul.py." in u[1]["prompt"]
    assert "features/extra.feature" not in u[1]["files"] and "tests/test_acceptance_more.py" not in u[1]["files"]
    assert sb.NOTE_NOT_RED in u[2]["prompt"]
    assert [x["result"] for x in b.public(what="unit_red")] == ["locked_changed", "pass", "load_error_missing_name"]
    assert [x["files_dropped"] for x in b.public(kind="model", step="U")] == [4, 0, 0]
    stored = sb.set_dir(b.root, "code-01", 1) / "files/tests/test_acceptance_mul.py"
    assert stored.read_text() == ACCEPT_FILE and b.set_meta()["unit"] == ["tests/test_mul_unit.py"]


def test_step_r_may_change_add_or_delete_unit_tests_only(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    two_units = {**UNIT, "tests/test_mul_gone.py": "from mod import mul\n\ndef test_g():\n    assert mul(1, 1) == 1\n"}
    better = "from mod import mul\n\ndef test_unit_mul():\n    assert mul(3, 4) == 12\n"
    pilot_script(b, U=[{"write": two_units}],
                 R=[{"write": {"tests/test_mul_unit.py": better, "tests/test_mul_new.py": UNIT["tests/test_mul_unit.py"],
                               "tests/test_acceptance_mul.py": "x = 1\n", **CODE_WRONG},
                     "delete": ["tests/test_mul_gone.py"]}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    rline = b.public(kind="model", step="R")[0]
    assert (rline["unit_changed"], rline["files_dropped"]) == (3, 2)
    m = b.set_meta()
    assert m["unit"] == ["tests/test_mul_new.py", "tests/test_mul_unit.py"] and m["unit_changed"] == 3
    d = sb.set_dir(b.root, "code-01", 1) / "files"
    assert (d / "tests/test_mul_unit.py").read_text() == better and not (d / "tests/test_mul_gone.py").exists()
    assert (d / "tests/test_acceptance_mul.py").read_text() == ACCEPT_FILE and not (d / "mod.py").exists()


def test_a_resume_after_the_cache_life_is_cold_and_the_set_stays_whole(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    pilot_script(b)
    t = {"now": 1000.0}

    def clock():
        t["now"] += 200.0                     # every reading is 200 s later: S ends, then R starts 200 s on
        return t["now"]
    monkeypatch.setattr(sb, "clock", clock)
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    r = b.calls("R")[0]
    assert r["resume"] == b.calls("S")[0]["session_id"]
    rline = b.public(kind="model", step="R")[0]
    assert rline["resume"] == "cold" and rline["gap_s"] > 300
    assert b.set_meta()["resume"] == "cold" and b.run_meta("split", 1)["correct"] is True
    assert sb.CACHE_LIFE_S == 300


def test_with_no_session_id_step_r_runs_fresh_with_the_brief(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    pilot_script(b, S=[{"write": ACCEPT, "no_session": True}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    r = b.calls("R")[0]
    assert r["resume"] is None and "--resume" not in r["argv"]
    assert r["prompt"].startswith(f"Brief {MARKER}") and sb.R_FRESH_LOCKED in r["prompt"]
    assert b.public(kind="model", step="R")[0]["resume"] == "fresh"


def test_the_coder_of_a_split_set_sees_the_feature_files_locked(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    b.seed_set()
    b.script(B=[{"write": {"features/mul.feature": "Feature: other\n", **CODE_GOOD}}, {"write": CODE_GOOD}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    c = b.calls("B")
    assert len(c) == 2 and "- features/mul.feature" in c[0]["prompt"]
    assert "Put back: features/mul.feature." in c[1]["prompt"]
    assert [x["result"] for x in b.public(what="given")] == ["locked_changed", "pass"]
    m = b.run_meta("split", 1)
    assert (m["tries"], m["finished"], m["correct"], m["correct_first"]) == (2, True, True, True)


# -- stops ---------------------------------------------------------------------------------------------------------

def test_no_model_process_starts_once_the_spend_reaches_the_stop(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()                        # spend $0.50
    b.seed_set()
    b.script(B=[{"write": CODE_WRONG, "cost": 0.25}])
    code, out, _ = b.cli("run", "--round", "1", "--task", "code-01", "--max-usd", "0.6")
    assert code == 3 and len(b.calls()) == 1
    assert "spend stop reached ($0.75 of $0.60)" in out
    code, out, _ = b.cli("run", "--round", "1", "--task", "code-01", "--max-usd", "0.7")
    assert code == 3 and len(b.calls()) == 1 and "does not fit" in out      # read from the record


def test_a_round_whose_projection_does_not_fit_under_the_stop_does_not_start(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    b.seed_version_ok()                        # spend $0.50; round 1 on code-01 projects 4 x 0.015 + 1.630
    code, out, _ = b.cli("run", "--round", "1", "--task", "code-01", "--max-usd", "2.18")
    assert code == 3 and b.calls() == []
    assert "this round's projection $1.69, together $2.19; stop at $2.18" in out and "nothing started" in out


def test_rounds_run_in_order(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    b.seed_version_ok()
    code, _, err = b.cli("run", "--round", "2", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: round_order") and b.calls() == []
    assert b.cli("run", "--round", "5")[2].strip() == "split_bench: error: round_invalid"


def test_round_2_makes_split_set_2_once_round_1_is_stored(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    b.seed_set(1)
    write(sb.run_dir(b.root, "code-01", "split", 1) / "meta.json", json.dumps({"seeded": True}))
    pilot_script(b)
    code, out, err = b.cli("run", "--round", "2", "--task", "code-01")
    assert code == 0, err
    assert "run: round 2, 1 units" in out
    assert [c["kind"] for c in b.calls()] == ["S", "U", "R", "B"]
    lines = b.public(arm="split")
    assert {(x["round"], x["run"], x["suite"]) for x in lines} == {(2, 2, "split#2")}
    assert b.public(kind="model", step="R")[0]["resume"] == "warm"
    assert b.set_meta(2)["suite"] == "split#2" and b.run_meta("split", 2)["correct"] is True
    assert b.set_meta(1) == {"task": "code-01", "round": 1, "files": sorted({**ACCEPT, **UNIT})}   # untouched
    assert b.cli("run", "--round", "2", "--task", "code-01")[0] == 0 and len(b.calls()) == 4


@pytest.mark.parametrize("step", ["S", "U", "R"])
def test_an_api_error_cuts_the_set_and_the_next_invocation_makes_it_again_from_step_s(tmp_path, monkeypatch, step):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    pilot_script(b, **{step: [{"mode": "api_error"}]})
    code, out, _ = b.cli("run", "--round", "1", "--task", "code-01")
    assert code == 4 and "API errors" in out
    before = {"S": [], "U": ["S"], "R": ["S", "U"]}[step]
    assert [c["kind"] for c in b.calls()] == before + [step] * 3                  # no later step, no coder
    assert [x["attempt"] for x in b.public(kind="model", step=step)] == [1, 2, 3]
    if step == "R":                                   # an API status is an API error, not a failed resume
        assert {x["resume"] for x in b.public(kind="model", step="R")} == {"warm"}
    assert not b.has_set()
    cut = sum(x["cost_usd"] for x in b.public(kind="model", arm="split"))
    assert f"${cut:.2f} on 1 unit(s) cut and not yet made again" in b.cli("status")[1]
    pilot_script(b)
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    assert len(b.public(kind="model", step="S", attempt=1)) == 2 and b.set_meta()["unit"] == ["tests/test_mul_unit.py"]
    assert f"cut so far: ${cut:.2f} on processes of units made again, $0.00 on 0 unit(s)" in b.cli("plan")[1]


@pytest.mark.parametrize("after", ["S", "U"])
def test_the_spend_stop_between_steps_stores_no_set_and_the_next_invocation_makes_it_again(tmp_path, monkeypatch,
                                                                                           after):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()                                       # spend $0.50
    monkeypatch.setitem(sa.PREREG_ESTIMATES, "code-01", {"S": 0.01, "U": 0.01, "R": 0.01, "C": 0.01})
    costs = {"S": (0.25, 0.25), "U": (0.05, 0.25)}[after]     # the step named crosses $0.60
    pilot_script(b, S=[{"write": ACCEPT, "cost": costs[0]}], U=[{"write": UNIT, "cost": costs[1]}])
    code, out, _ = b.cli("run", "--round", "1", "--task", "code-01", "--max-usd", "0.6")
    assert code == 3 and "spend stop reached" in out
    assert [c["kind"] for c in b.calls()] == {"S": ["S"], "U": ["S", "U"]}[after]
    assert not b.has_set() and not (sb.run_dir(b.root, "code-01", "split", 1) / "meta.json").exists()
    open_cost = costs[0] + (costs[1] if after == "U" else 0.0)
    assert f"${open_cost:.2f} on 1 unit(s) cut and not yet made again" in b.cli("status")[1]
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    assert len(b.public(kind="model", step="S")) == 2 and b.has_set() and b.run_meta("split", 1)["correct"]


@pytest.mark.parametrize("mode", ["resume_missing", "bad_json", "empty_error"])
def test_a_resume_that_never_ran_stops_the_command_and_stores_no_set(tmp_path, monkeypatch, mode):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    pilot_script(b, R=[{"mode": mode}])
    code, out, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: resume_failed code-01"), out
    assert [c["kind"] for c in b.calls()] == ["S", "U", "R"]                        # no retry, no wait, no coder
    r = b.public(kind="model", step="R")
    assert [(x["resume"], x["valid"], x["infra"]) for x in r] == [("failed", False, False)]
    assert not b.has_set() and not (sb.run_dir(b.root, "code-01", "split", 1) / "meta.json").exists()
    assert any(x.get("event") == "resume_failed" for x in b.private())
    pilot_script(b)
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0                # made again from step S
    assert len(b.public(kind="model", step="S")) == 2 and b.set_meta()["resume"] == "warm"


def test_an_invalid_review_that_ran_is_stored_as_the_one_review(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    pilot_script(b, R=[{"mode": "refusal"}])
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    r = b.public(kind="model", step="R")
    assert [(x["resume"], x["valid"], x["reason"]) for x in r] == [("warm", False, "refusal")]
    assert b.has_set() and b.run_meta("split", 1)["correct"] is True


def _infra_on_call(monkeypatch, n):
    """run_on_copy whose n-th call comes back check_infra (a marker in its private detail) while state["on"]."""
    real = cb.run_on_copy
    state = {"on": True, "calls": 0}

    def fake(*a, **k):
        if state["on"]:
            state["calls"] += 1
            if state["calls"] == n:
                return cb.TestResult("check_infra", None, None, 0.0, f"sandbox refused {MARKER}")
        return real(*a, **k)
    monkeypatch.setattr(cb, "run_on_copy", fake)
    return state


@pytest.mark.parametrize("case", ["S", "U", "C"])
def test_a_check_infra_test_run_stops_the_command_and_stores_nothing(tmp_path, monkeypatch, case):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer_done()
    b.seed_version_ok()
    if case == "C":
        b.seed_set()
    pilot_script(b)
    state = _infra_on_call(monkeypatch, {"S": 1, "U": 2, "C": 1}[case])
    code, out, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert code == 2 and err.strip().startswith("split_bench: error: check_infra"), (out, err)
    assert MARKER not in out + err
    assert [c["kind"] for c in b.calls()] == {"S": ["S"], "U": ["S", "U"], "C": ["B"]}[case]
    assert any(x.get("event") == "check_infra" and MARKER in (x.get("detail") or "") for x in b.private())
    assert b.has_set() is (case == "C") and not (sb.run_dir(b.root, "code-01", "split", 1) / "meta.json").exists()
    state["on"] = False                                       # the runner works again
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    assert b.run_meta("split", 1)["correct"] is True


@pytest.mark.parametrize("cmd", [("run", "--round", "1"), ("version-check",), ("fit",), ("cross",)])
def test_a_command_that_writes_records_takes_evalkits_lock(tmp_path, monkeypatch, cmd):
    b = SB(tmp_path, monkeypatch)
    with ev.exclusive_lock(b.evals / "results" / ".evalkit.lock"):
        code, _, err = b.cli(*cmd)
    assert (code, err.strip()) == (2, "split_bench: error: locked") and b.calls() == []


# -- the version rule, the advisor, the updater, the overlap note -------------------------------------------------------

def test_the_installed_version_is_recorded_and_a_change_stops_the_next_invocation(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch, codes=("code-01", "code-05"))
    b.seed_one_writer()
    monkeypatch.setenv("CODE_FAKE_VERSION", "2.1.347 (Claude Code)")
    b.script(T=[{"write": SUITE_1}])
    assert b.cli("version-check")[0] == 0
    assert {x["cli_version"] for x in b.public(kind="model")} == {"2.1.347"}
    monkeypatch.setenv("CODE_FAKE_VERSION", "2.1.348 (Claude Code)")
    n = len(b.calls())
    code, _, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: version_changed") and len(b.calls()) == n


def test_a_version_change_during_an_invocation_stops_before_the_next_process(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    b.seed_version_ok()
    pilot_script(b)
    seen = {"n": 0}

    def version_line(self):
        seen["n"] += 1                                    # 1: the start of the command, 2: before process 1
        return f"{VERSION} (Claude Code)" if seen["n"] <= 2 else "2.1.326 (Claude Code)"
    monkeypatch.setattr(sb.Launcher, "version_line", version_line)
    code, _, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: version_changed") and len(b.calls()) == 1


def test_every_process_runs_with_the_advisor_and_the_automatic_updater_off(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    b.seed_version_ok()
    pilot_script(b)
    monkeypatch.setenv("CLAUDE_CODE_DISABLE_ADVISOR_TOOL", "0")
    assert b.cli("run", "--round", "1", "--task", "code-01")[0] == 0
    calls = b.calls()
    assert len(calls) == 8 and {c["autoupdater"] for c in calls} == {"1"} and {c["advisor_switch"] for c in calls} == {"1"}
    assert "DISABLE_AUTOUPDATER" not in os.environ
    cells = {c: {"model_id": m, "effort": c.split("@")[1]} for c, m in MODEL_IDS.items()}
    cells[OPUS]["advisor"] = {"setting": "opus", "model_id": "claude-test-advisor"}
    b2 = SB(tmp_path / "two", monkeypatch, cells=cells)
    b2.seed_one_writer()
    b2.seed_version_ok()
    code, _, err = b2.cli("run", "--round", "1", "--task", "code-01")
    assert (code, err.strip()) == (2, "split_bench: error: advisor_cell") and b2.calls() == []


def test_every_model_line_notes_whether_an_antigravity_unit_was_running(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch, codes=("code-01", "code-05"))
    listing = {"text": "/usr/bin/python3 /x/evals/probes/agy_s.py run --unit 4\n"}
    monkeypatch.setattr(sb, "process_commands", lambda: listing["text"])
    b.script(T=[{"write": SUITE_1}])
    assert b.cli("version-check")[0] == 0
    assert [x["agy_overlap"] for x in b.public(kind="model")] == [True, True]
    listing["text"] = f"{b.evals}/private/agy-bin/agy --serve\n"
    assert sb.agy_running(b.evals) is True
    listing["text"] = "/usr/bin/python3 evals/probes/agy_s.py status\nzsh\n"
    assert sb.agy_running(b.evals) is False
    listing["text"] = None
    assert sb.agy_running(b.evals) is None


def test_the_overlap_watch_reads_the_process_listing_during_the_process(tmp_path, monkeypatch):
    listing = {"text": ""}
    monkeypatch.setattr(sb, "process_commands", lambda: listing["text"])
    with sb.OverlapWatch(tmp_path, poll_s=0.01) as w:
        listing["text"] = "/usr/bin/python3 /x/evals/probes/agy_s.py run --unit 2\n"   # starts after the first reading
        deadline = time.monotonic() + 5.0
        while True not in w.seen and time.monotonic() < deadline:
            time.sleep(0.005)
        listing["text"] = ""                                                          # and ends before the last
    assert w.seen[0] is False and w.seen[-1] is False and w.result is True
    with sb.OverlapWatch(tmp_path, poll_s=0.01) as w:
        time.sleep(0.05)
    assert w.result is False and len(w.seen) > 2
    assert sb.OVERLAP_POLL_S == 15.0


def test_analyze_applies_the_rules_to_this_tools_two_records(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch, stored_mean=0.25)
    b.seed_version_ok(cost=0.25)
    code, out, err = b.cli("analyze")
    assert code == 3, err                                     # no split set yet: pending
    assert "Version check: valid" in out and "code-01: fresh $0.25, stored mean $0.25" in out
    assert "Status: PENDING" in out and b.calls() == []
    code, out, _ = b.cli("analyze", "--json")
    assert code == 3 and json.loads(out)["version_check"]["word"] == "valid"


# -- fit and cross ---------------------------------------------------------------------------------------------------

def seed_copy(b, cell, arm, run, files, code="code-01", unchanged=False):
    d = cb.run_dir_of(b.root, code, cell, arm, run)
    for rel, text in files.items():
        write(d / "overlay" / rel, text)
    write(d / "meta.json", json.dumps({"ended": "done", "source_unchanged": unchanged, "files": sorted(files),
                                       "deleted": [], "nontest_hash": f"h-{cell}-{arm}-{run}"}))


def test_fit_scores_every_split_suite_and_cross_runs_the_fit_ones_on_the_stored_copies(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_set(1)
    b.seed_set(2, {**ACCEPT, "tests/test_mul_x.py": "from mod import mul\n\ndef test_x():\n    assert mul(2, 3) == 7\n"})
    seed_copy(b, HAIKU, "A", 1, CODE_GOOD)
    seed_copy(b, HAIKU, "A", 2, CODE_WRONG)
    seed_copy(b, "haiku-5-5@high", "C", 1, {**CODE_GOOD, "tests/test_own.py": "def test_o():\n    assert False\n"})
    seed_copy(b, "sonnet-5-5@low", "A", 1, {}, unchanged=True)
    code, out, err = b.cli("fit")
    assert code == 0, err
    assert "code-01 fit: 1 of 2 split suites fit" in out
    fits = {x["suite"]: x["result"] for x in b.public(step="fit", what="fit_start")}
    assert fits == {"split#1": "load_error_missing_name", "split#2": "load_error_missing_name"}
    assert [x["result"] for x in b.public(step="fit", what="fit_reference", suite="split#2")] == ["fail"]
    assert [x["result"] for x in b.public(step="fit", what="fit_reference", suite="split#1")] == ["pass", "pass"]
    code, out, _ = b.cli("cross")
    assert code == 0 and "code-01 cross: 3 pairs run, 0 reused" in out
    got = {(x["suite"], x["cell"], x["arm"], x["run"]): x["result"] for x in b.public(step="cross")}
    assert got == {("split#1", HAIKU, "A", 1): "pass", ("split#1", HAIKU, "A", 2): "fail",
                   ("split#1", "haiku-5-5@high", "C", 1): "pass"}
    assert "fit 1 of 2 scored" in b.cli("status")[1]
    assert b.cli("cross")[1].count("0 pairs run") == 1 and len(b.public(step="cross")) == 3


# -- privacy ------------------------------------------------------------------------------------------------------------

def test_no_private_text_reaches_the_public_record_or_the_terminal(tmp_path, monkeypatch):
    b = SB(tmp_path, monkeypatch)
    b.seed_one_writer()
    b.seed_version_ok()
    pilot_script(b, S=[{"write": {"features/mul.feature": FEATURE,
                                  "tests/test_acceptance_mul.py": "def test_a():\n    assert False\n"}},
                       {"write": ACCEPT}])
    code, out, err = b.cli("run", "--round", "1", "--task", "code-01")
    assert code == 0
    assert b.public(what="scenarios")[0]["result"] == "fail"
    text = b.results.read_text()
    assert MARKER not in text and MARKER not in out + err
    assert str(b.root) not in text + out + err and "tests/" not in text + out + err
    assert all(sb.public_line(x) for x in b.public())
    priv = (sb.split_dir(b.root) / "attempts.jsonl").read_text()
    assert MARKER in priv                                    # the scenario names live in the private record
