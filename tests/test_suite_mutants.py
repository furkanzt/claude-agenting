"""Tests for evals/probes/suite_mutants.py: planted bugs against a round's test suites (check 1 of the deviation of
17 December 2026 in evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md).

Small synthetic projects in a temp folder. The end-to-end tests make REAL sandboxed runs of pytest and node --test
through code_bench's runner. No test calls a model, reaches the network or reads evals/private.
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "darwin" or not Path("/usr/bin/sandbox-exec").exists() or not shutil.which("node"),
    reason="code_bench's runner needs macOS sandbox-exec and node")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals" / "probes"))

# Red-proof runs point this at a mutated copy, so the real file is never edited.
SRC = Path(os.environ.get("SUITE_MUTANTS_UNDER_TEST") or ROOT / "evals" / "probes" / "suite_mutants.py")
_spec = importlib.util.spec_from_file_location("suite_mutants_under_test", SRC)
sm = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sm          # dataclasses look the module up by name
_spec.loader.exec_module(sm)
cb = sm.cb

RC = "recheck-2026-12-16"
HIGH, LOW, MEDIUM = "opus-5-5@high", "opus-5-5@low", "opus-5-5@medium"
MARKER = "ZQXMARK7731"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def every_line(text):
    return set(range(1, text.count("\n") + 2))


def results(make, rel, text, lines=None):
    """{op: [the changed lines of each mutant, stripped]}"""
    out = {}
    for m in make(rel, text, every_line(text) if lines is None else lines):
        was, now = text.split("\n"), m.apply(text).split("\n")
        out.setdefault(m.op, []).append(" / ".join(n.strip() for o, n in zip(was, now) if o != n))
    return out


# -- the operators ------------------------------------------------------------------------------------

PY = '''def f(a, b, seen):
    """a == 1 and b + 2"""
    if a == 1 and b is not None:  # a == 1 and 2
        seen.add("a == 1 + 2")
    for x in seen:
        b += 1
    label = "n" + f"{a + 1}"
    if a not in seen:
        raise ValueError(a)
    return a - b
'''


def test_python_mutants_are_the_listed_single_changes_and_never_in_a_string_or_a_comment():
    got = results(sm.python_mutants, "m.py", PY)
    assert got == {
        "compare": ["if a != 1 and b is not None:  # a == 1 and 2", "if a == 1 and b is None:  # a == 1 and 2",
                    "if a in seen:"],
        "logic": ["if a == 1 or b is not None:  # a == 1 and 2"],
        "integer": ["if a == 2 and b is not None:  # a == 1 and 2", "if a == 0 and b is not None:  # a == 1 and 2",
                    "b += 2", "b += 0"],
        "plus": ["b -= 1", "return a + b"],
        "negate": ["if not (a == 1 and b is not None):  # a == 1 and 2", "if not (a not in seen):"],
        "return": ["return"],
        "delete": ["pass", "pass", "pass"]}
    assert all(sm.python_compiles(m.apply(PY)) for m in sm.python_mutants("m.py", PY, every_line(PY)))
    assert results(sm.python_mutants, "m.py", 'x = a + f"{b - 1}"\n') == {}
    assert results(sm.python_mutants, "m.py", "x = a + b\n") == {"plus": ["x = a - b"]}
    edges = results(sm.python_mutants, "m.py", "x = [a < 0, True]\nñ = 'ö'; y.z = g(-1)\nif (a or\n        b):\n    del y\n")
    assert edges["compare"] == ["x = [a >= 0, True]", "x = [a <= 0, True]"] and edges["boolean"] == ["x = [a < 0, False]"]
    assert edges["integer"] == ["x = [a < 1, True]", "ñ = 'ö'; y.z = g(-2)", "ñ = 'ö'; y.z = g(-0)"]
    assert edges["delete"] == ["ñ = 'ö'; pass"] and "plus" not in edges
    assert edges["negate"] == ["if (not (a or / b)):"]


TS = '''interface Row { id: string; list(): void; }
type One = Map<string, Array<number>>;
export function f(a: number, b: number, seen: Set<number>): string | number {
  // a === 1 && b + 2
  const re = /a === 1 && "/g, t = `${a + 1} && ${b === 2 ? "}" : "`"}`;
  if (a === 1 && (b < 3 || !seen)) {
    seen.add(b);
    this.on = { ok: true, n: 10 };
  }
  const label = "n" + a;
  seen
    .delete(a)
  if (b > 0) throw new Error("a === 1");
  for (let i = 0; i < b; i++) { a += 1.5; }
  return a - b;
}
'''


def test_typescript_mutants_are_the_listed_single_changes_and_never_in_a_string_a_template_or_a_type():
    assert results(sm.js_mutants, "m.ts", "const s = a + b;\n")["plus"] == ["const s = a - b;"]
    got = results(sm.js_mutants, "m.ts", TS)
    assert got == {
        "compare": ["if (a !== 1 && (b < 3 || !seen)) {", "if (a === 1 && (b >= 3 || !seen)) {",
                    "if (a === 1 && (b <= 3 || !seen)) {", 'if (b <= 0) throw new Error("a === 1");',
                    'if (b >= 0) throw new Error("a === 1");', "for (let i = 0; i >= b; i++) { a += 1.5; }",
                    "for (let i = 0; i <= b; i++) { a += 1.5; }"],
        "logic": ["if (a === 1 || (b < 3 || !seen)) {", "if (a === 1 && (b < 3 && !seen)) {"],
        "integer": ["if (a === 2 && (b < 3 || !seen)) {", "if (a === 0 && (b < 3 || !seen)) {",
                    "if (a === 1 && (b < 4 || !seen)) {", "if (a === 1 && (b < 2 || !seen)) {",
                    "this.on = { ok: true, n: 11 };", "this.on = { ok: true, n: 9 };",
                    'if (b > 1) throw new Error("a === 1");', "for (let i = 1; i < b; i++) { a += 1.5; }"],
        "negate": ["if (!(a === 1 && (b < 3 || !seen))) {", 'if (!(b > 0)) throw new Error("a === 1");'],
        "delete": [";", ";", "; / if (b > 0) throw new Error(\"a === 1\"); / for (let i = 0; i < b; i++) { a += 1.5; } "
                   "/ return a - b; / } / ", "for (let i = 0; i < b; i++) { ; }"],
        "boolean": ["this.on = { ok: false, n: 10 };"],
        "plus": ["for (let i = 0; i < b; i++) { a -= 1.5; }", "return a + b;"],
        "return": ["return;"]}


def test_only_the_lines_the_change_added_or_altered_get_mutants(tmp_path):
    before = "def f(a):\n    return a + 1\n\ndef g(a):\n    return a\n"
    after = "def f(a):\n    return a + 1\n\ndef g(a):\n    return a + 7\n"
    assert sm.changed_lines(before, after) == {5}
    start, ref = tmp_path / "start", tmp_path / "reference"
    for tree, text in ((start, before), (ref, after)):
        write(tree / "m.py", text)
        write(tree / "same.py", "x = 1\n")
    write(ref / "new.ts", "export const n = 4;\n")
    write(ref / "types.d.ts", "declare const n: 4;\n")
    write(ref / "data.json", "[1]\n")
    write(ref / "tests/test_m.py", "x = 1\n")
    task = cb.validate_task(record())
    changes = sm.source_changes(task, start, ref)
    assert sorted(changes) == ["m.py", "new.ts"]
    assert {(m.file, m.line, m.op) for m in sm.candidates(changes)} == {
        ("m.py", 5, "plus"), ("m.py", 5, "integer"), ("m.py", 5, "return"), ("new.ts", 1, "integer")}
    # a multi-line statement counts only when all of its lines are changed ones
    text = "def f(a):\n    return (a +\n            1)\n"
    assert {m.op for m in sm.python_mutants("m.py", text, {3})} == {"integer"}


def test_the_pick_is_the_same_every_time_and_takes_turns_over_operators_and_files():
    a = "def f(a):\n" + "".join(f"    x.n{i} = {i}\n" for i in range(2, 60)) + "    return a == x\n"
    b = "def g(a):\n    x.n = 5\n    return not a\n"
    changes = {"a.py": (a, every_line(a)), "b.py": (b, every_line(b))}
    found = sm.candidates(changes)
    picked = sm.pick(found, changes, "code-01")
    assert picked == sm.pick(list(reversed(found)), changes, "code-01") and len(picked) == 30 == len(set(picked))
    assert picked != sm.pick(found, changes, "code-02")                                     # the seed has the task in it
    ops = [m.op for m in picked]
    assert {o: ops.count(o) for o in set(ops)} == {"compare": 1, "integer": 13, "return": 2, "delete": 14} or \
        {o: ops.count(o) for o in set(ops)} == {"compare": 1, "integer": 14, "return": 2, "delete": 13}
    assert sum(m.file == "b.py" for m in picked) == 4                         # all of the small file: 2 integers, 1 delete, 1 return
    bad = sm.Mutant("b.py", "logic", 1, ((0, 3, "def def"),))
    assert bad not in sm.pick([*found, bad], changes, "code-01", limit=1000)                # it does not compile


# -- a whole run ----------------------------------------------------------------------------------------

START = "def add(a, b):\n    return a + b\n"
REFERENCE = START + ("\n\ndef clamp(n, top):\n    if n > top:\n        return top\n    return n\n"
                     "\n\ndef spare(n):\n    return n + 5\n")
HIDDEN = (f"from mod import clamp\n\ndef test_hidden_{MARKER}():\n    print('out-{MARKER}')\n"
          "    assert clamp(9, 4) == 4\n    assert clamp(2, 4) == 2\n")
STRONG = {"tests/test_w.py": "from mod import clamp\n\ndef test_w():\n    assert clamp(9, 4) == 4\n    assert clamp(2, 4) == 2\n"}
WEAK = {"tests/test_w.py": "from mod import clamp\n\ndef test_w():\n    assert clamp(2, 4) in (2, 4, None)\n"}
HALF = {"tests/test_w.py": "from mod import clamp\n\ndef test_w():\n    assert clamp(9, 4) == 4\n"}


def record(code="code-01", **over):
    rec = {"code": code, "project_dir": "/nonexistent", "before": "a" * 40, "after": "b" * 40, "language": "python",
           "rating": "easy", "runner": "pytest", "test_cwd": ".", "hidden_tests": ["tests/test_clamp.py"],
           "run_files": ["tests/test_clamp.py"], "test_patterns": ["tests/**"], "runner_config": [],
           "source_files": ["mod.py"], "names": ["clamp"], "node_modules": None, "strip": [],
           "brief": f"briefs/{code}.md"}
    rec.update(over)
    return rec


class Lab:
    """A private root with installed tasks and a round's scored suites, and the command line."""

    def __init__(self, tmp_path, monkeypatch, codes=("code-01",), over=None, start=START, reference=REFERENCE,
                 hidden=HIDDEN, source="mod.py"):
        self.root, self.work = tmp_path / "root", tmp_path / "work"
        recs = [record(c, **(over or {})) for c in codes]
        write(self.root / "tasks.json", json.dumps({"tasks": recs}))
        for rec in recs:
            td = self.root / "tasks" / rec["code"]
            write(td / "start" / source, start)
            write(td / "reference" / source, reference)
            write(td / "hidden" / rec["run_files"][0], hidden)
            write(td / "installed.json", json.dumps({"ok": True, "reference_seconds": 0.5}))
        monkeypatch.setattr(cb, "selftest", lambda *a, **k: {"pytest": "pass", "node-test": "pass", "vitest": "skipped",
                                                              "ok": True})
        self.runs = []                                            # (suite or "hidden", result) of every test run
        real = cb.run_on_copy

        def spy(work, task, base, overlay, run_files, *a, **k):
            res = real(work, task, base, overlay, run_files, *a, **k)
            self.runs.append((task.code, tuple(run_files), bool(overlay), res.result))
            return res
        monkeypatch.setattr(cb, "run_on_copy", spy)

    def suite(self, cell, run, files, fit=True, code="code-01"):
        d = cb.suite_dir(self.root, code, cell, run, RC)
        for rel, text in (files or {}).items():
            write(d / "files" / rel, text)
        write(d / "meta.json", json.dumps({"ended": "done", "files": sorted(files or {})}))
        write(d / "fit.json", json.dumps({"fit": fit}))

    def suites(self, high=(STRONG, STRONG), low=(WEAK, WEAK), medium=(STRONG, HALF), code="code-01"):
        for cell, pair in ((HIGH, high), (LOW, low), (MEDIUM, medium)):
            for run, files in enumerate(pair, 1):
                self.suite(cell, run, files, fit=files is not None, code=code)

    def cli(self, cmd, *extra):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sm.main([cmd, "--round", RC, "--root", str(self.root), "--work", str(self.work), *extra])
        return code, out.getvalue(), err.getvalue()

    def state(self):
        return json.loads(sm.state_path(self.root, RC).read_text())


def test_a_run_counts_only_bugs_the_hidden_tests_reject_and_the_report_compares_the_cells(tmp_path, monkeypatch):
    lab = Lab(tmp_path, monkeypatch)
    lab.suites()
    code, out, err = lab.cli("run")
    assert (code, err) == (0, "") and "run: done" in out
    entry = lab.state()["tasks"]["code-01"]
    words = {(m["op"], m["line"], m["edits"][0][2]): entry["hidden"][m["id"]] for m in entry["mutants"]}
    assert words == {("compare", 6, "<="): "fail", ("compare", 6, ">="): "pass", ("negate", 6, "not ("): "fail",
                     ("return", 7, "return"): "fail", ("return", 8, "return"): "fail",          # clamp's lines
                     ("integer", 12, "6"): "pass", ("integer", 12, "4"): "pass", ("plus", 12, "-"): "pass",
                     ("return", 12, "return"): "pass"}                                          # spare: never tested
    assert "code-01: 9 mutants of 9 possible, 4 count; 3 different fit suites, 12 suite runs made, 0 stored" in out
    assert len(entry["pairs"]) == 12 and len(lab.runs) == 1 + 3 + 9 + 12      # reference, controls, hidden, suites
    code, out, _ = lab.cli("report", "--json")
    rep = json.loads(out)
    assert code == 0 and rep["tasks"]["code-01"] == {"mutants": 9, "counted": 4, "hidden": {"fail": 4, "pass": 5},
                                                     "pending": False}
    assert {c: rep["cells"][c]["code-01"] for c in (HIGH, LOW, MEDIUM)} == {
        HIGH: {"fit": 2, "catch": 1.0}, LOW: {"fit": 2, "catch": 0.0}, MEDIUM: {"fit": 2, "catch": 0.875}}
    assert (rep["verdicts"][LOW]["verdict"], rep["verdicts"][LOW]["points"]) == ("FAIL", -100.0)
    assert (rep["verdicts"][MEDIUM]["verdict"], rep["verdicts"][MEDIUM]["points"]) == ("FAIL", -12.5)
    text = lab.cli("report")[1]
    assert "code-01: 9 made, 4 count (hidden tests: fail 4, pass 5)" in text and "87.5% (2)" in text
    assert f"{LOW} against {HIGH}: FAIL (0.0% against 100.0%, -100.0 points over 1 tasks; bound -10)" in text
    for shown in (out, text):
        assert MARKER not in shown and "mod.py" not in shown and "clamp" not in shown and str(tmp_path) not in shown


def test_a_stopped_run_keeps_what_is_finished_and_a_finished_one_makes_no_test_run(tmp_path, monkeypatch):
    lab = Lab(tmp_path, monkeypatch)
    lab.suites()
    real, n = cb.run_on_copy, []

    def stops(*a, **k):
        n.append(1)
        if len(n) == 16:
            raise KeyboardInterrupt
        return real(*a, **k)
    monkeypatch.setattr(cb, "run_on_copy", stops)
    code, _, err = lab.cli("run", "--jobs", "1")
    assert code == 130 and "finished test runs are kept" in err
    entry = lab.state()["tasks"]["code-01"]
    kept = len(entry["pairs"])                        # 1 + 3 + 9 + 2 finished before the stop; one more may have been under way
    assert len(entry["hidden"]) == 9 and kept in (2, 3)
    assert "PENDING code-01" in lab.cli("report")[1] and lab.cli("report")[0] == 3
    made = []
    monkeypatch.setattr(cb, "run_on_copy", lambda *a, **k: made.append(1) or real(*a, **k))
    assert lab.cli("run")[0] == 0 and len(made) == 12 - kept                   # only what was missing
    assert lab.cli("run")[0] == 0 and len(made) == 12 - kept                   # nothing is missing any more
    assert lab.cli("report")[0] == 0
    write(lab.root / "tasks/code-01/hidden/tests/test_clamp.py", HIDDEN + "\n")    # the task changed: start again
    assert lab.cli("run")[0] == 0 and len(made) == 12 - kept + 25


def test_a_mutant_that_times_out_counts_and_one_that_does_not_load_does_not(tmp_path, monkeypatch):
    reference = "LIMIT = int('3')\nassert LIMIT == 3\n\n\ndef clamp(n, top):\n    while n > top:\n        n -= 1\n    return n\n"
    lab = Lab(tmp_path, monkeypatch, reference=reference)
    monkeypatch.setattr(cb, "time_limit_for", lambda s: 2.0)
    lab.suites()
    assert lab.cli("run")[0] == 0
    entry = lab.state()["tasks"]["code-01"]
    words = {(m["op"], m["line"], m["edits"][0][2]): entry["hidden"][m["id"]] for m in entry["mutants"]}
    assert words[("plus", 7, "+=")] == words[("integer", 7, "0")] == "timeout" and words[("compare", 2, "!=")] == "load_error"
    bugs = sm.counted(entry)
    assert len(bugs) == sum(w in ("fail", "timeout") for w in words.values()) < len(words)
    assert {p.split("|")[0] for p in entry["pairs"]} == set(bugs)


def test_a_typescript_task_runs_with_node_and_a_suite_that_does_not_pass_catches(tmp_path, monkeypatch):
    test = ("import test from 'node:test';\nimport assert from 'node:assert';\nimport { top } from '../mod.ts';\n"
            "test('t', () => { assert.equal(top(9), 4); assert.equal(top(1), 1); });\n")
    weak = {"tests/w.test.ts": test.replace("assert.equal(top(9), 4); ", "")}
    lab = Lab(tmp_path, monkeypatch, source="mod.ts", start="export const a = 1;\n",
              reference="export const a = 1;\nexport function top(n: number): number {\n  return n > 4 ? 4 : n;\n}\n",
              hidden=test, over={"runner": "node-test", "language": "typescript", "run_files": ["tests/h.test.ts"],
                                 "hidden_tests": ["tests/h.test.ts"], "source_files": ["mod.ts"], "names": ["top"]})
    lab.suites(high=({"tests/w.test.ts": test}, None), low=(weak, None), medium=(None, None))
    code, out, err = lab.cli("run")
    assert (code, err) == (0, "")
    rep = json.loads(lab.cli("report", "--json")[1])
    t = rep["tasks"]["code-01"]
    assert t["mutants"] == 7 and 0 < t["counted"] < 7 and rep["cells"][HIGH]["code-01"]["catch"] == 1.0
    assert 0 < rep["cells"][LOW]["code-01"]["catch"] < 1
    assert rep["verdicts"][MEDIUM]["verdict"] == "not measured"
    assert rep["verdicts"][MEDIUM]["left_out"] == {"code-01": f"no fit suite of {MEDIUM}"}


@pytest.mark.parametrize("case", ["reference", "suite", "infra", "jobs", "lock", "selftest", "round"])
def test_the_run_stops_with_a_code_word_when_its_ground_is_not_sound(tmp_path, monkeypatch, case):
    over = {"hidden": HIDDEN.replace("== 2", "== 3")} if case == "reference" else {}
    lab = Lab(tmp_path, monkeypatch, **over)
    bad = {"tests/test_w.py": "def test_w():\n    assert False\n"}
    lab.suites(**({"low": (bad, bad)} if case == "suite" else {}))
    word, extra = {"reference": "reference_fails code-01", "suite": "suite_not_fit code-01", "infra": "check_infra code-01",
                   "jobs": "jobs_invalid", "lock": "locked", "selftest": "selftest_failed", "round": "round_invalid"}[case], ()
    if case == "infra":
        real = cb.run_on_copy

        def infra(work, task, base, overlay, *a, **k):
            return cb.TestResult("check_infra", None, None, 0.1, "gone") if overlay else real(work, task, base, overlay, *a, **k)
        monkeypatch.setattr(cb, "run_on_copy", infra)
    elif case == "jobs":
        extra = ("--jobs", "9")
    elif case == "selftest":
        monkeypatch.setattr(cb, "selftest", lambda *a, **k: {"pytest": "fail", "ok": False})
    elif case == "round":
        extra = ("--round", "../x")
    held = contextlib.nullcontext()
    if case == "lock":
        write(sm.state_path(lab.root, RC).parent / ".mutants.lock", "")
        held = cb.ev.exclusive_lock(sm.state_path(lab.root, RC).parent / ".mutants.lock")
    with held:
        code, out, err = lab.cli("run", *extra)
    assert (code, err.strip()) == (2, f"suite_mutants: error: {word}")
    if case in ("reference", "suite", "infra"):
        assert lab.state()["tasks"]["code-01"]["hidden"] == {}                 # no word from an unsound run is kept
    else:
        assert lab.runs == []


# -- plan and report --------------------------------------------------------------------------------------

def test_plan_counts_mutants_and_runs_per_task_and_starts_no_test(tmp_path, monkeypatch):
    lab = Lab(tmp_path, monkeypatch, codes=("code-01", "code-07"))
    lab.suites()
    code, out, _ = lab.cli("plan")
    assert code == 0 and out.strip() == ("code-01: 9 possible mutants in 1 files, 9 picked (compare 2, integer 2, plus 1, "
                                         "negate 1, return 3); 3 different fit suites, at most 36 test runs to make")
    assert lab.runs == [] and not sm.state_path(lab.root, RC).exists()


def seeded(lab, table):
    """Write the state directly. table: {code: {cell: [caught of 10 per suite, or None = not fit]}}."""
    state = {"version": 1, "seed": sm.SEED, "tasks": {}}
    for code, cells in table.items():
        ids = [f"m{i}" for i in range(11)]
        entry = {"mutants": [{"id": i} for i in ids], "hidden": {i: "fail" for i in ids[:10]} | {"m10": "pass"}, "pairs": {}}
        for cell, caught in cells.items():
            for run, k in enumerate(caught, 1):
                lab.suite(cell, run, {"tests/test_w.py": f"# {cell} {run}\n"}, fit=k is not None, code=code)
                h = sm.fit_suites(lab.root, code, RC)[0].get((cell, run))
                if k is not None:
                    entry["pairs"].update({f"{i}|{h}": "load_error" if n < k else "pass" for n, i in enumerate(ids[:10])})
        state["tasks"][code] = entry
    write(sm.state_path(lab.root, RC), json.dumps(state))


def test_a_candidate_passes_at_ten_points_below_over_the_tasks_where_both_have_a_fit_suite(tmp_path, monkeypatch):
    lab = Lab(tmp_path, monkeypatch, codes=("code-01", "code-02", "code-03"))
    table = {"code-01": {HIGH: [10, 8], LOW: [8, 8], MEDIUM: [10, 8]},              # 0.9, 0.8, 0.9
             "code-02": {HIGH: [6, None], LOW: [5, 5], MEDIUM: [None, None]},       # 0.6, 0.5, none
             "code-03": {HIGH: [None, None], LOW: [0, 0], MEDIUM: [9, 9]}}          # high has none: left out
    seeded(lab, table)
    code, out, _ = lab.cli("report", "--json")
    low, medium = (json.loads(out)["verdicts"][c] for c in (LOW, MEDIUM))
    assert code == 0 and low["verdict"] == "PASS" and abs(low["points"] + 10) < 1e-9                # exactly on the line
    assert low["tasks"] == ["code-01", "code-02"] and abs(low["score"] - 0.65) < 1e-9 and abs(low["baseline_score"] - 0.75) < 1e-9
    assert low["left_out"] == {"code-03": f"no fit suite of {HIGH}"}
    assert medium["tasks"] == ["code-01"] and medium["verdict"] == "PASS" and medium["points"] == 0
    assert medium["left_out"] == {"code-02": f"no fit suite of {MEDIUM}", "code-03": f"no fit suite of {HIGH}"}
    table["code-02"][LOW] = [5, 4]
    seeded(lab, table)
    assert json.loads(lab.cli("report", "--json")[1])["verdicts"][LOW]["verdict"] == "FAIL"
    state = lab.state()                                        # one suite run missing: nothing is decided
    state["tasks"]["code-02"]["pairs"].popitem()
    write(sm.state_path(lab.root, RC), json.dumps(state))
    code, out, _ = lab.cli("report", "--json")
    rep = json.loads(out)
    assert code == 3 and rep["pending"] == ["code-02"] and {v["verdict"] for v in rep["verdicts"].values()} == {"PENDING"}


def test_the_report_compares_a_rounds_own_cells_with_that_rounds_baseline(tmp_path):
    rep = sm.report_of(tmp_path, "claude-5-6-2026-12-22", ["code-01"])
    assert list(rep["cells"]) == ["opus-5-6@low", "opus-5-6@medium", "sonnet-5-6@low", "sonnet-5-6@medium", "sonnet-5-6@high"]
    assert list(rep["verdicts"]) == ["opus-5-6@medium", "sonnet-5-6@low", "sonnet-5-6@medium", "sonnet-5-6@high"]
    assert "sonnet-5-6@medium against opus-5-6@low: PENDING" in sm.render(rep)
    assert list(sm.report_of(tmp_path, RC, ["code-01"])["cells"]) == [HIGH, LOW, MEDIUM]
