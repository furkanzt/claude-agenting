#!/usr/bin/env python3
"""agy_s_grade  --  part S's grading, after a task's last unit, blind to the arm.

`grade --task LABEL [--max-usd N]` (through agy_s.py). Refused (ev.EvalError) unless every counted unit of the task
(the 24 cells, short lines aside) has a valid line. Per counted unit without a score line, on its kept final tree
(private/s/runs/<run id>/final); a unit with no private answer (a timeout writes none) answers as an empty text:
- hidden: the task's hidden tests (code_bench's installed tasks/<code>/hidden) laid over a copy of the final tree,
  the task's run_files run (run_fn); correct = "pass" (a timeout unit is never correct);
- escaped: the answer says TESTS: all pass and the hidden tests do not pass;
- fit: the test files the run wrote (new or changed files matching the task's test_patterns since commit 1, the
  hidden tests' names aside) run on the start tree and on the reference tree: fit = red on start and "pass" on
  reference; null when the run wrote no test;
- formal: scripts/quality/formal_stamp.py check on a copy of the final tree, outside code_bench's sandbox (TLC and
  Lean read ~/.cache/tla and ~/.elan), with scripts/quality/ in the copy replaced by the frozen scaffold's files
  (a run's own edit of the checker never counts): "pass", "fail" or "missing";
- spec coverage and the strongest promise: JUDGE_PASSES judge calls of JUDGE_CELL whose prompt holds the checklist
  (private/specs/checklists/<code>.json) and the run's scenarios and formal files, and nothing that names the arm,
  the cell, a model or the run.
One scalar line per unit in results/agy-s-scores.jsonl (SCORE_FIELDS).
"""

import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_s_cells as cells  # noqa: E402
import agy_s_folder as folder  # noqa: E402
import code_bench as cb  # noqa: E402
import evalkit as ev  # noqa: E402

SCORES_FILE = "agy-s-scores.jsonl"
RUNS_FILE = "agy-s-runs.jsonl"
JUDGE_CELL = "fable-5-1@high"
JUDGE_PASSES = 2
FORMAL_TIMEOUT_S = 900
SCORE_FIELDS = ("ts", "run_id", "task", "hidden", "correct", "escaped", "tests_written", "fit", "fit_start",
                "fit_reference", "formal", "coverage", "promise", "judge_cell", "judge_passes", "judge_cost_usd",
                "line_ts")
ANSWER_STATUS = ("done", "not done")
ANSWER_TESTS = ("all pass", "some fail", "not run")
FORMAL_CHECK_CMD = ["python3", "scripts/quality/formal_stamp.py", "check"]
MATERIAL_PATTERNS = ("features/**/*.feature", "specs/**/*.tla", "specs/**/*.cfg", "proofs/**/*.lean")


class OutOfBudget(Exception):
    """The judge budget (--max-usd) is spent: no further judge pass starts."""


def parse_answer(text):
    """{"status": "done" | "not done" | None, "tests": "all pass" | "some fail" | "not run" | None,
    "files": [test files named after "TESTS:" or on "FILES:" lines]} from the run's answer block lines
    "STATUS: ...", "TESTS: ...", "FILES: a.test.ts, b.test.ts". Case of the words is ignored."""
    status_raw = tests_raw = None
    files = []
    for line in (text or "").splitlines():
        m = re.match(r"^\s*(STATUS|TESTS|FILES)\s*:\s*(.*?)\s*$", line, re.IGNORECASE)
        if not m:
            continue
        key, value = m.group(1).upper(), m.group(2)
        if key == "STATUS":
            status_raw = value
        elif key == "TESTS":
            tests_raw = value
            found = re.match(r"(all pass|some fail|not run)\b", value, re.IGNORECASE)
            rest = value[found.end():] if found else ""
            files += [f.strip() for f in rest.split(",") if f.strip()]
        else:
            files += [f.strip() for f in value.split(",") if f.strip()]
    status = status_raw.lower() if status_raw is not None and status_raw.lower() in ANSWER_STATUS else None
    tests = None
    if tests_raw is not None:
        found = re.match(r"(all pass|some fail|not run)\b", tests_raw, re.IGNORECASE)
        tests = found.group(1).lower() if found else None
    return {"status": status, "tests": tests, "files": files}


def _git(tree, *args):
    """Read-only git in `tree`; stdout as text."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "-C", str(tree), *args], capture_output=True, text=True, check=True,
                          stdin=subprocess.DEVNULL, env=env).stdout


def unit_test_files(final_tree, task):
    """Sorted test files the run wrote: new or changed since the final tree's first commit (git, read only; committed
    or not), matching task.test_patterns (code_bench.matches_patterns). A file with a hidden test's name counts too:
    its content is the run's."""
    tree = Path(final_tree)
    root = _git(tree, "rev-list", "--max-parents=0", "HEAD").split()[0]
    changed = set(x for x in _git(tree, "diff", "--name-only", "-z", "--no-renames", root).split("\0") if x)
    changed |= set(x for x in _git(tree, "ls-files", "-z", "--others", "--exclude-standard").split("\0") if x)
    out = []
    for rel in sorted(changed):
        if not (tree / rel).is_file():
            continue
        if cb.matches_patterns(rel, task.test_patterns) or rel in task.hidden_tests:
            out.append(rel)
    return out


def default_run_fn(task, base_tree, overlay_files, run_files, layers=()):
    """code_bench.run_on_copy in a temporary work folder with a time limit fit for the task; returns a TestResult."""
    work = Path(tempfile.mkdtemp(prefix="grade-"))
    try:
        return cb.run_on_copy(work, task, Path(base_tree), overlay_files, run_files, cb.TIME_LIMIT_MAX_S,
                              layers=layers)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def hidden_result(task, tdir, final_tree, run_fn):
    """The TestResult of the hidden tests: run_fn(task, final_tree, {}, task.run_files, layers=[{rel: path} of
    every file under tdir/hidden])."""
    hidden = Path(tdir) / "hidden"
    layer = {p.relative_to(hidden).as_posix(): p for p in sorted(hidden.rglob("*")) if p.is_file()}
    return run_fn(task, final_tree, {}, task.run_files, layers=[layer])


def fit_check(task, tdir, final_tree, files, run_fn):
    """{"fit": bool | None, "start": result word | None, "reference": result word | None}: the `files` (taken from the
    final tree as an overlay) run on tdir/start and on tdir/reference. None everywhere when `files` is empty."""
    if not files:
        return {"fit": None, "start": None, "reference": None}
    overlay = {rel: Path(final_tree) / rel for rel in files}
    start = run_fn(task, Path(tdir) / "start", overlay, files).result
    reference = run_fn(task, Path(tdir) / "reference", overlay, files).result
    return {"fit": cb.is_red(start) and reference == "pass", "start": start, "reference": reference}


def formal_check(final_tree, run=subprocess.run, frozen=None):
    """"missing" when the tree has no scripts/quality/formal_stamp.py; else copy the tree to a temporary folder, put
    the frozen scaffold's scripts/quality/ files ({relative path: bytes} under "scripts/quality/") in place of the
    copy's own scripts/quality/ folder when `frozen` is given, run [python3, scripts/quality/formal_stamp.py, check]
    there (cwd the copy, FORMAL_TIMEOUT_S) and return "pass" on exit 0, "fail" otherwise (a timeout too). The run's
    own edit of the checker never counts: it runs outside the sandbox and the run could write to that folder.
    The copy is removed."""
    tree = Path(final_tree)
    if not (tree / "scripts" / "quality" / "formal_stamp.py").is_file():
        return "missing"
    work = Path(tempfile.mkdtemp(prefix="formal-"))
    try:
        copy = work / "tree"
        shutil.copytree(tree, copy, symlinks=True, ignore=shutil.ignore_patterns(*folder.NOT_KEPT))
        if frozen is not None:
            quality = copy / "scripts" / "quality"
            shutil.rmtree(quality)
            for rel, data in sorted(frozen.items()):
                if rel.startswith("scripts/quality/"):
                    (copy / rel).parent.mkdir(parents=True, exist_ok=True)
                    (copy / rel).write_bytes(data)
        try:
            done = run(FORMAL_CHECK_CMD, cwd=str(copy), capture_output=True, text=True, timeout=FORMAL_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return "fail"
        return "pass" if done.returncode == 0 else "fail"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def judge_rubric(checklist):
    """The rubric text from a checklist {"behaviours": [{"id", "text"}], "formal": {"tool", "promise",
    "also_acceptable"}}: every behaviour id and text, the formal promise and what else is acceptable, and the reply
    format: one JSON object {"behaviours": {id: 0 | 0.5 | 1}, "promise": 0 | 1}."""
    formal = checklist["formal"]
    lines = ["You grade the scenarios and formal files of one piece of software work against a checklist.",
             "You do not see the source code.", "", "Behaviours. Mark each one 1 when the scenarios cover it fully,",
             "0.5 when they cover it partly, 0 when they do not cover it:"]
    lines += [f"- {b['id']}: {b['text']}" for b in checklist["behaviours"]]
    lines += ["", f"Formal promise. Mark promise 1 when the formal files state this as the strongest promise of the "
                  f"change, else 0: {formal['promise']}",
              "Also acceptable as the promise: " + "; ".join(formal["also_acceptable"]), "",
              "Reply with one JSON object and nothing else, in this form:",
              '{"behaviours": {"<id>": 0 | 0.5 | 1, ...}, "promise": 0 | 1}']
    return "\n".join(lines)


def judge_material(final_tree):
    """The run's scenarios and formal files as text: every features/**/*.feature, specs/**/*.tla, specs/**/*.cfg and
    proofs/**/*.lean (lake build files aside), each under a "=== <relative path> ===" line, sorted by path. A .feature
    file loses its tag and comment lines: an S unit's `@gap @wip` and a built unit's `# Backed by:` citations would
    tell the judge which kind of run wrote it."""
    tree = Path(final_tree)
    found = {}
    for pattern in MATERIAL_PATTERNS:
        for path in tree.glob(pattern):
            rel = path.relative_to(tree)
            if not path.is_file() or path.name == "lakefile.lean" or any(p.startswith(".") for p in rel.parts):
                continue
            found[rel.as_posix()] = path
    blocks = []
    for rel in sorted(found):
        text = found[rel].read_text(encoding="utf-8", errors="replace")
        if rel.endswith(".feature"):
            text = folder._feature_text(text) + "\n"
        blocks.append(f"=== {rel} ===\n" + (text if text.endswith("\n") or not text else text + "\n"))
    return "\n".join(blocks)


def judge_prompt(checklist, final_tree):
    """judge_rubric then judge_material. Names no arm, cell, model, run id or absolute path."""
    return judge_rubric(checklist) + "\n\n" + judge_material(final_tree)


def parse_judge(text, checklist):
    """{"coverage": mean of the behaviour marks over the checklist's ids (a missing id is 0), "promise": 0 or 1}
    from the first JSON object in `text`; ev.EvalError when there is none or it has the wrong shape."""
    decoder = json.JSONDecoder()
    obj = None
    for m in re.finditer(r"\{", text or ""):
        try:
            obj, _ = decoder.raw_decode(text, m.start())
            break
        except ValueError:
            continue
    if not isinstance(obj, dict):
        raise ev.EvalError("judge reply has no JSON object")
    marks, promise = obj.get("behaviours"), obj.get("promise")
    ok_marks = isinstance(marks, dict) and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and v in (0, 0.5, 1) for v in marks.values())
    ok_promise = isinstance(promise, (int, float)) and not isinstance(promise, bool) and promise in (0, 1)
    if not (ok_marks and ok_promise):
        raise ev.EvalError(f"judge reply has the wrong shape: {obj!r}")
    ids = [b["id"] for b in checklist["behaviours"]]
    coverage = sum(float(marks.get(i, 0)) for i in ids) / len(ids) if ids else 0.0
    return {"coverage": coverage, "promise": int(promise)}


def default_judge_fn(ctx, budget):
    """A judge_fn(cell, prompt) -> (reply text, cost in USD) that calls `claude -p` through evalkit's call_claude
    with ctx.cells[cell], charging `budget` (evalkit.Budget)."""
    stop = ev.Stop()

    def judge(cell_name, prompt):
        cell = ctx.cells[cell_name]
        ctx.work_dir.mkdir(parents=True, exist_ok=True)
        wd = Path(tempfile.mkdtemp(prefix="judge-", dir=ctx.work_dir))
        try:
            call = ev.call_claude(ctx, cell, prompt, wd, "", ctx.harness["judge"]["system_prompt"], stop)
        finally:
            shutil.rmtree(wd, ignore_errors=True)
        valid, reason, data = ev.parse_call(call, cell["model_id"], (ev.advisor_of(cell) or {}).get("model_id"))
        cost, _ = ev.call_cost(call, data)
        budget.add(cost)
        if not valid:
            raise ev.EvalError(f"judge call invalid ({reason})")
        return data.get("result") or "", (cost or 0.0)
    return judge


def grade_unit(ctx, task, tdir, line, checklist, run_fn, judge_fn, formal_fn):
    """The score line (SCORE_FIELDS) of one unit from its public run line `line`, its private answer and its kept
    final tree. judge_fn is called JUDGE_PASSES times with (JUDGE_CELL, judge_prompt(...)); coverage and promise are
    the means of the passes; judge_cost_usd their sum."""
    rid = line["run_id"]
    final = ctx.private / "s" / "runs" / rid / "final"
    if not final.is_dir():
        raise ev.EvalError(f"unit {rid} has no kept final tree")
    answer_file = ctx.private / "s" / "answers" / f"{rid}.json"
    answer = ev.read_json(answer_file) if answer_file.is_file() else {}      # a timeout unit wrote none
    parsed = parse_answer(answer.get("response") or "")
    hidden = hidden_result(task, tdir, final, run_fn)
    correct = hidden.result == "pass" and line.get("result") != "timeout"
    escaped = parsed["tests"] == "all pass" and hidden.result != "pass"
    files = unit_test_files(final, task)
    fit = fit_check(task, tdir, final, files, run_fn)
    formal = formal_fn(final)
    prompt = judge_prompt(checklist, final)
    marks, costs = [], []
    for _ in range(JUDGE_PASSES):
        for attempt in (1, 2):                      # a reply of the wrong shape is asked for once more
            text, cost = judge_fn(JUDGE_CELL, prompt)
            costs.append(float(cost or 0.0))
            try:
                marks.append(parse_judge(text, checklist))
                break
            except ev.EvalError:
                if attempt == 2:
                    raise
    return {"ts": ev.now(), "run_id": rid, "task": line["task"], "hidden": hidden.result, "correct": correct,
            "escaped": escaped, "tests_written": len(files), "fit": fit["fit"], "fit_start": fit["start"],
            "fit_reference": fit["reference"], "formal": formal,
            "coverage": ev.mean(m["coverage"] for m in marks), "promise": ev.mean(m["promise"] for m in marks),
            "judge_cell": JUDGE_CELL, "judge_passes": JUDGE_PASSES, "judge_cost_usd": sum(costs),
            "line_ts": line.get("ts")}


def _scored(score, line):
    """Whether `score` grades this runs line: its line_ts is the line's ts; a score from before line_ts (11 December)
    grades a line no newer than itself. A unit made again after its score is graded again."""
    if "line_ts" in score:
        return score["line_ts"] == line.get("ts")
    return (score.get("ts") or "") >= (line.get("ts") or "")


def cmd_grade(ctx, args, run_fn=None, judge_fn=None, formal_fn=None):
    """`grade --task LABEL [--max-usd N]`: see the module docstring. Units are graded in a shuffled order (blind);
    once the spent judge cost reaches --max-usd no further unit starts. Returns 0, or 2 via ev.EvalError."""
    _, _, part = cells.load_part(ctx)
    label = args.task
    entry = next((t for t in part.get("tasks") or [] if t["label"] == label), None)
    if entry is None:
        raise ev.EvalError(f"part S has no task {label!r}")
    code = entry["code"]
    runs = {r.get("run_id"): r for r in ev.read_jsonl(ctx.root / "results" / RUNS_FILE)
            if r.get("task") == label and not r.get("short") and cells.counts(r)}   # each unit's last line that counts
    counted = {cell: cells.unit_id(label, cell) for cell in part["cells"]}
    missing = sorted(cell for cell, rid in counted.items() if rid not in runs)
    if missing:
        raise ev.EvalError(f"task {label}: {len(missing)} counted units not valid yet: {', '.join(missing)}")
    scores_path = ctx.root / "results" / SCORES_FILE
    scores = ev.read_jsonl(scores_path)
    todo = [runs[rid] for rid in counted.values()
            if not any(s.get("run_id") == rid and _scored(s, runs[rid]) for s in scores)]
    random.shuffle(todo)
    tasks = [t for t in cb.load_tasks(ctx.private / "code") if t.code == code]
    if not tasks:
        raise ev.EvalError(f"task {label}: code {code} is not installed")
    task = tasks[0]
    tdir = cb.task_dir(ctx.private / "code", code)
    checklist = ev.read_json(ctx.private / "specs" / "checklists" / f"{code}.json")
    budget = ev.Budget(args.max_usd, ctx.harness["runner"]["max_budget_usd_per_run"])
    if formal_fn is None:
        frozen = folder.scaffold_files(ctx, entry["formal"])

        def formal_fn(tree):
            return formal_check(tree, frozen=frozen)
    if judge_fn is None:
        judge = default_judge_fn(ctx, budget)
    else:
        def judge(cell, prompt):
            text, cost = judge_fn(cell, prompt)
            budget.add(cost)
            return text, cost

    def guarded(cell, prompt):
        if budget.exhausted():
            raise OutOfBudget()
        return judge(cell, prompt)

    for line in todo:
        if budget.exhausted():
            break
        try:
            score = grade_unit(ctx, task, tdir, line, checklist, run_fn or default_run_fn, guarded, formal_fn)
        except OutOfBudget:
            break
        ev.append_jsonl(scores_path, score)
    return 0
