#!/usr/bin/env python3
"""split_bench  --  one test writer against split test writing (rule set:
evals/results/PREREGISTERED-2026-12-15-split-tests.md, FINAL).

    python3 -B evals/probes/split_bench.py selftest [--json]       # canaries in the sandbox; no model
    python3 -B evals/probes/split_bench.py plan [--json] [--max-usd N]   # every step's projected cost, the rounds; no model
    python3 -B evals/probes/split_bench.py version-check --max-usd N     # two fresh step-T runs (code-01, code-05)
    python3 -B evals/probes/split_bench.py run --round N --max-usd N [--task CODE]   # one round (round 1: the
                                                                         # one-writer coding runs first, then set 1)
    python3 -B evals/probes/split_bench.py fit [--task CODE]           # every stored split suite: fit or not; no model
    python3 -B evals/probes/split_bench.py cross [--task CODE]         # every fit split suite on the stored copies; no model
    python3 -B evals/probes/split_bench.py status [--json]            # stored units, spend, spend on cut units
    python3 -B evals/probes/split_bench.py analyze [--json]            # = split_bench_analysis.py on the two records

Exit codes: 0 done; 1 the self-test failed, or the version check says the stored costs are not valid; 2 an
error (one code word, see ERROR_WORDS; resume_failed: step R could not resume step S's session, see below);
3 the spend stop was reached, or a round's projection does not fit under it (nothing started); 4 a run ended
on API errors and the command stopped; 130 interrupted.
`analyze` exits as split_bench_analysis.py does (0 decided, 3 pending, 2 unreadable).

Options shared by the commands: --root (code_bench's private folder, default <evals>/private/code: the
tasks, the stored suites and the stored copies are read there, and this tool's own material goes to
<root>/split/), --results (default <evals>/results/split-runs.jsonl; with a custom --root the default is
<root>/split-runs.jsonl, so a trial root never writes into the repository), --code-results (the record of
2026-11-14, read only; default <evals>/results/code-runs.jsonl, or <root>/code-runs.jsonl with a custom
--root), --evals-dir (where evalkit's lock and the harness live), --work (scratch copies, default a folder
in the system temp directory), --vitest-modules (as code_bench).

WHAT IS REUSED from evals/probes/code_bench.py, imported and unchanged: the sandboxed test runner, the
self-test, trees, copies and overlays, the task records and installed trees, settle_suite, restore_locked,
the step-T and arm-B prompts (build_prompt "T" and "B"), runnable_files, the spend reading (spend_of), the
launcher's stand-in harness (PERMISSION_FLAGS, MODEL_TOOLS, SYSTEM_PROMPT), read_process, the API-error
waits (INFRA_WAITS_S), the check_infra stop, the worker pool, autoupdater_off and evalkit's exclusive lock.
code_bench's record (code-runs.jsonl) and its private store are only READ (the stored suites
suites/<code>/opus-5-5@high/{1,2}/ and the copies runs/<code>/<cell>/{A,C}/<n>/).

PRIVATE layout under <root>/split/ (never committed, never printed):

    version/<code>/                 a fresh step-T run of the version check: files/, meta.json
    sets/<code>/<round>/            a split suite: files/ (scenarios, acceptance tests, reviewed unit tests),
                                    meta.json (the files by role, the words of every try, the session id of
                                    step S, the gap and resume word of step R, costs), fit.json once scored
    runs/<code>/<arm>/<run>/        a coding run: overlay/, deleted.json, meta.json (arm one_writer or split)
    cross.json                      the cross pairs already run
    attempts.jsonl                  every public line again plus `detail` (output tails, tracebacks)

THE PUBLIC RECORD, evals/results/split-runs.jsonl: one line per model process and per test run, keys
MODEL_KEYS / CHECK_KEYS, values from fixed vocabularies or numbers (public_line refuses anything else: no
path, no test or scenario name, no output text). The terminal prints task codes, fixed words and numbers.

THE ARMS (rules, "The two arms").
  * one-writer: each stored step-T suite of opus-5-5@high (#1 and #2 of the task, the unfit one included) is
    coded twice by haiku-5-5@medium in arm B: coding runs 1 and 2 use suite #1, runs 3 and 4 suite #2
    (ONE_WRITER_RUNS). All 24 run in round 1, before any split set.
  * split, one set a task and round (set n = round n):
    Step S (opus-5-5@high, up to three tries, a fresh copy of start). The instruction asks for Gherkin
    .feature files in features/ at the task's test folder (test_cwd) and acceptance tests in the project's
    own style; an acceptance test file has "acceptance" in its base name (any letter case) and each
    acceptance test carries a comment line "Scenario: <name>". After a try, the kept files are the copy's
    new or changed files under test_patterns plus .feature files in that features folder; every other
    change is reverted and counted (files_dropped). The check: the scenarios check (every scenario of the
    .feature files is named by a comment line in a RUNNABLE acceptance file; names compared with letter
    case and runs of white space ignored; "Scenario:", "Scenario Outline:", "Scenario Template:" and
    "Example:" lines count as scenarios), then, only when that passes, the runnable acceptance files on a
    fresh copy of START with every kept file written: red = is_red. Not passed and not the third try: the
    next try gets a note (or the test output). Session persistence is ON for step S (the harness flag
    --no-session-persistence is left out), so step R can resume it.
    Step U (sonnet-5-5@high, up to three tries, the same copy). Locked: every file step S kept, plus the
    task's runner_config paths. Before every check the locked files are put back; a try that changed one
    is `locked_changed` (as in arm B; the check still runs so the next try sees its output). The unit files
    are the copy's new or changed files under test_patterns that are not locked, not .feature files and
    have no "acceptance" in their base name; every other change (a source file, a new .feature or
    acceptance file, a deletion) is reverted and counted. The check: the unit files the runner would run,
    on a fresh copy of START with S's and U's files written; red = is_red; none = no_tests.
    Step R (opus-5-5@high, one process, no retry): `claude -p --resume <session id of S's last try>` in the
    SAME working folder (the session belongs to that folder). Its gap is the seconds from the end of S's last
    process to the start of R; above CACHE_LIFE_S (300 s) the resume is `cold` (a deviation: R still runs
    and the set stays whole), else `warm`. When S's last process gave no session id, R runs as a fresh
    process with the brief (`fresh`, also a deviation). A resume that never ran (`resume_failed`: invalid as
    is_error or json_parse with no output tokens and no API error status, as `claude -p --resume` answers when
    it finds no session) is not a review and not an API error: its line says resume `failed`, the set is
    neither stored nor coded, no new process starts and the command ends with error resume_failed (exit 2),
    so the pilot shows it on the first set. The next invocation makes the set again from step S. Any other
    invalid R (a timeout, a refusal, the budget cap, an invalid process with output) is the one review that
    ran: the set is stored and coded (no retry). R may change, add or delete unit test files only:
    afterwards locked files are put back and every other change reverted, both counted (files_dropped), and
    `unit_changed` counts the unit files R added, changed or deleted.
    The split suite = S's kept files + the unit files after R. It is stored and coded whether fit or not.
  * Coding, both arms: haiku-5-5@medium, code_bench's arm-B prompt and loop: the suite's files (with the
    .feature files) written into a fresh copy of start and locked with runner_config; up to three tries;
    after each try the locked files are put back (a change = locked_changed), then the check (the suite's
    runnable files on start + overlay, the suite written last), then the hidden tests (never shown).

API ERRORS, CHECK_INFRA, CUTS: as code_bench. An attempt that is an API or infrastructure error is not a
try (the copy is put back, then waits of 30 s and 120 s); three in a row end the command (exit 4) and the
unit in flight is not stored. A set is stored only after its step R, so a set cut in S, U or R (an API-error
cut, the spend stop, a version change, check_infra, a failed resume, Ctrl-C) is made again from step S by
the next invocation; a coding run cut half way is made again from its try 1. Every such stop ends the whole
command, so at most one unit a stop is cut. The public lines of cut processes stay and count in the spend;
`plan` and `status` print that spend (processes made again, and units cut and not yet made again).
No checkpoint after S or U: the session belongs to the copy's folder, a fresh random folder that the next
invocation's sweep removes, and a resume from another invocation would always be cold (a counted deviation
whose R the rules expect to cost close to S), so it would save about step U only.

THE SPEND STOP (rules, "The cap and the stop"). The total is read from THIS eval's record only
(split-runs.jsonl): the sum of cost_usd over its model lines, the harness's per-process cap ($6) for a
line of unknown cost. No model process starts once the total reaches --max-usd, whose default and maximum
is STOP_USD = 93.50 (CAP_USD 100 - 6 - 0.50; 60 until the owner raised it on 15 Dec 2026); a higher value is refused (max_usd_above_stop). One process
runs at a time (no --jobs). Before a round starts, its projection must fit: spend so far + the projected
cost of the round's units not yet stored <= --max-usd, else nothing of that round starts (exit 3).
Projection of a unit: the mean measured cost of that step on that task in this record (all its lines, cut
processes included), else the registered estimate (PREREG_ESTIMATES) times the step's measured/estimated
ratio over the tasks already measured (1 when none is). `plan` prints every step's figure and the
cumulative projection of rounds 1 to 4 against the stop.

THE ROUNDS. `run --round N` makes the units of round N on the tasks in scope (SPLIT_TASKS, or --task):
round 1 = the four one-writer coding runs of every task in scope, then split set 1 of every task; round n
> 1 = split set n of every task. A round starts only when every unit of the earlier rounds on the tasks in
scope is stored (round_order), and only after the version check said "valid" (version_check_missing,
version_check_failed). The pilot is `run --round 1 --task code-01`.

THE VERSION RULE. Every model command reads the installed `claude --version`; it is recorded on every model
line (cli_version). When the record already holds a version and the installed one differs, the command
stops before any process (version_changed); it is read again before every model process, and a change in
the middle of an invocation stops it the same way (no new process; exit 2). The automatic updater is off
for every process (DISABLE_AUTOUPDATER=1) and the advisor is off (evalkit's child_env; a cell that names an
advisor is refused, advisor_cell).

THE VERSION CHECK. `version-check`: one fresh step-T run of opus-5-5@high on code-01 and on code-05
(code_bench's step-T prompt, red-first check, up to three tries), on the installed version. Its cost (the
run's final incarnation) must lie within 0.75 to 1.25 times the task's stored mean (the two stored
opus-5-5@high step-T runs, read from code-runs.jsonl). Both inside = valid; else not valid and `run`
refuses (the owner decides). The fresh suites are kept privately and are never coded or pooled.

THE ANTIGRAVITY OVERLAP NOTE. Every model line carries agy_overlap: true when, at the start, every
OVERLAP_POLL_S seconds during, or at the end of the process, the read-only process listing (`ps -axww -o
command=`) shows a command that contains "agy_s.py run" or the pinned agy binary folder
(<evals>/private/agy-bin/); false when none was seen; null when the listing could not be read.

FIT and CROSS (no model). `fit`: per stored split set, fit = red on START and `pass` on the reference in two
runs of two (all the suite's runnable files). `cross`: every FIT split suite on every stored final copy of
code_bench's arms A and C on the task whose run ended normally and whose source changed (code_bench's own
rule: start + the copy's non-test files and deletions, the suite written last). One public line per pair
(cell, arm, run = the copy; suite split#<round>); a (task, suite, non-test overlay) seen before reuses its
result. The one-writer suites' fit and cross results are the stored ones in code-runs.jsonl.

READINGS the rules leave open, fixed here:
  * "the task's test folder" = test_cwd; the scenarios go to <test_cwd>/features/ ("features/" at the root).
    code_bench's install removed every features/ folder there, so it starts empty.
  * Step S may also write helper test files (a conftest.py, fixtures); they are kept, locked and part of
    the suite. A runnable file of S without "acceptance" in its name is kept too (the prompt asks for none).
  * Step U's and R's unit tests may change a start-state test file (as step T may); deleting one is
    reverted. R may delete a unit file that U added.
  * The version check's fresh run that ends on API errors is not stored and is made again.
  * The session transcripts of steps S and R stay where Claude Code keeps them (~/.claude/projects/, under
    the copy's folder name); this tool neither reads nor removes them.
"""
from __future__ import annotations

import argparse
import contextlib
import copy as _copy
import dataclasses
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import evalkit as ev  # noqa: E402
import code_bench as cb  # noqa: E402
import split_bench_analysis as sa  # noqa: E402

# -- the plan (rules, "The two arms", "Runs") ---------------------------------------------------------------

SPLIT_TASKS = sa.TASKS                         # code-01 .. code-06
S_CELL, U_CELL, R_CELL = "opus-5-5@high", "sonnet-5-5@high", "opus-5-5@high"
CODER_CELL = "haiku-5-5@medium"
V_CELL = ONE_WRITER_CELL = "opus-5-5@high"
CELLS = (S_CELL, U_CELL, CODER_CELL)
ONE_WRITER_RUNS = sa.ONE_WRITER_RUNS          # ((coding run, stored suite run), ...)
VERSION_TASKS = sa.VERSION_TASKS              # ("code-01", "code-05")
MAX_ROUNDS = sa.MAX_ROUNDS                    # 4
MAX_TRIES = {"V": 3, "S": 3, "U": 3, "R": 1, "C": 3}
CACHE_LIFE_S = sa.CACHE_LIFE_S                # 300: a resume after a longer gap is cold
CAP_USD = sa.CAP_USD                          # 100
STOP_USD = sa.STOP_USD                        # 93.50
OVERLAP_POLL_S = 15.0
AGY_MARKERS = ("agy_s.py run",)
PREREG_ESTIMATES = sa.PREREG_ESTIMATES        # {task: {"S","U","R","C"}} from the rules' table

ARMS = ("one_writer", "split", "A", "C")     # A and C: the copy's arm on a cross line
MODEL_STEPS = ("V", "S", "U", "R", "C")
CHECK_STEPS = ("V", "S", "U", "C", "fit", "cross")
CHECK_WHATS = ("red_first", "scenarios", "acceptance_red", "unit_red", "given", "hidden", "fit_start",
               "fit_reference", "cross")
CHECK_RESULT_WORDS = cb.RESULT_WORDS + ("locked_changed",)
RESUME_WORDS = ("warm", "cold", "fresh", "failed")
SPLIT_SUITE_RE = re.compile(r"^split#[1-9]$")
ERROR_WORDS = ("no_tasks", "no_task", "task_invalid", "selftest_failed", "locked", "internal", "harness",
               "version_changed", "version_unreadable", "version_check_missing", "version_check_failed",
               "cell_unknown", "advisor_cell", "check_infra", "round_invalid", "round_order", "suite_missing",
               "max_usd_above_stop", "record_unreadable", "resume_failed")

MODEL_KEYS = ("kind", "step", "task", "arm", "cell", "round", "run", "suite", "try", "attempt", "valid",
              "reason", "infra", "cost_usd", "cost_unknown", "duration_ms", "input_tokens", "output_tokens",
              "cache_read_tokens", "cache_write_tokens", "num_turns", "denials", "files_changed",
              "files_dropped", "unit_changed", "resume", "gap_s", "agy_overlap", "cli_version", "ts")
CHECK_KEYS = ("kind", "step", "task", "arm", "cell", "round", "run", "suite", "try", "what", "result",
              "tests", "failed", "seconds", "ts")

# -- the fixed prompts (public: they name no task detail; the brief and paths are inserted at run time) ------

S_INSTRUCTION = (
    "Write the scenarios and the acceptance tests for this change, and no other tests. First write one or "
    "more Gherkin .feature files in the folder {features}/, one scenario for each behaviour. Then write "
    "acceptance tests in the project's own test style and test folders. An acceptance test file has "
    "\"acceptance\" in its file name (for example {example}), and every acceptance test carries a comment "
    "line \"Scenario: <name>\" with the name of the scenario it backs. Every scenario needs at least one "
    "acceptance test. The acceptance tests must fail on the code as it is now and pass once the change is "
    "made. Do not change any source file.")
U_INSTRUCTION = (
    "The scenarios and acceptance tests listed below were written for this change and are locked: read them "
    "first and do not change them. Write the unit tests for this change, in the project's own test style "
    "and test folders, in test files whose names do not contain \"acceptance\". The unit tests must fail on "
    "the code as it is now and pass once the change is made. Do not change any source file.")
R_INSTRUCTION = (
    "Another engineer has written the unit tests listed below for the scenarios and acceptance tests of this "
    "change. Review them once: change, add or delete unit test files where a test is wrong, missing or "
    "checks the wrong thing, and leave them as they are when they are right. Change only unit test files: "
    "not the scenarios, not the acceptance tests and no source file.")
R_FRESH_LOCKED = "The scenarios and acceptance tests of this change (locked):"
UNIT_LIST = "The unit tests:"
EXAMPLES = {"python": "tests/test_acceptance_<topic>.py", "typescript": "tests/<topic>.acceptance.test.ts"}
NOTE_NO_SCENARIOS = "No .feature file with a scenario was found in the folder {features}/."
NOTE_NO_ACCEPTANCE = ("No acceptance test file was found: an acceptance test file has \"acceptance\" in its "
                      "name and is a test file that the test runner would run.")
NOTE_UNCOVERED = ("These scenarios are not named by any acceptance test (a comment line \"Scenario: "
                  "<name>\" above the test): ")
NOTE_NOT_RED = "The tests did not fail on the code as it is now. Output of the tests:"

SCENARIO_LINE = re.compile(r"^\s*(?:Scenario(?: Outline| Template)?|Example):\s*(.+?)\s*$")
COMMENT_SCENARIO = re.compile(r"^\s*(?:#+|//+|/\*+|\*+)\s*(?:Scenario(?: Outline| Template)?|Example):"
                              r"\s*(.+?)\s*(?:\*+/)?\s*$")


class VersionStop(cb.SpendStop):
    """The installed Claude Code changed during the invocation: no new model process starts. A subclass of
    code_bench's SpendStop so that its worker pool stops quietly; the command then ends with version_changed."""


class ResumeStop(cb.SpendStop):
    """Step R could not resume step S's session (resume_failed): the set is not stored and no new model process
    starts; the command then ends with resume_failed."""


# -- records ----------------------------------------------------------------------------------------------

def _is_scalar(v) -> bool:
    return v is None or isinstance(v, (bool, int, float, str))


def public_line(line: dict) -> dict:
    """Refuse anything that is not a fixed word, a number, a bool or null in the fixed keys (code_bench's
    rule, with this record's own vocabularies)."""
    kind = line.get("kind")
    keys = CHECK_KEYS if kind == "check" else MODEL_KEYS if kind == "model" else None
    if keys is None or set(line) != set(keys):
        raise ValueError("public line: wrong keys")
    for k, v in line.items():
        if not _is_scalar(v):
            raise ValueError(f"public line: {k} is not a scalar")
    checks = {
        "kind": lambda v: True,
        "step": lambda v: v in (CHECK_STEPS if kind == "check" else MODEL_STEPS),
        "task": lambda v: isinstance(v, str) and bool(cb.CODE_RE.match(v)),
        "arm": lambda v: v is None or v in ARMS,
        "cell": lambda v: v is None or (isinstance(v, str) and bool(cb.CELL_RE.match(v))),
        "suite": lambda v: v is None or (isinstance(v, str) and bool(cb.SUITE_RE.match(v) or SPLIT_SUITE_RE.match(v))),
        "what": lambda v: v in CHECK_WHATS,
        "result": lambda v: v in CHECK_RESULT_WORDS,
        "reason": lambda v: v is None or v in cb.MODEL_REASONS,
        "resume": lambda v: v is None or v in RESUME_WORDS,
        "agy_overlap": lambda v: v is None or isinstance(v, bool),
        "cli_version": lambda v: v is None or (isinstance(v, str) and bool(cb.VERSION_RE.match(v))),
        "ts": lambda v: isinstance(v, str) and bool(cb.TS_RE.match(v)),
    }
    for k, v in line.items():
        if k in checks:
            if not checks[k](v):
                raise ValueError(f"public line: {k} is not from its vocabulary")
        elif isinstance(v, str):
            raise ValueError(f"public line: {k} may not be text")
    return line


class Records:
    """The public record and the private attempts.jsonl (the same line plus detail)."""

    def __init__(self, public_path: Path, private_path: Path):
        self.public_path, self.private_path = Path(public_path), Path(private_path)

    def _write(self, line: dict, detail, extra: Mapping | None = None) -> dict:
        public_line(line)
        ev.append_jsonl(self.public_path, line)
        private = dict(line, detail=detail)
        if extra:
            private.update(extra)
        ev.append_jsonl(self.private_path, private)
        return line

    def check(self, *, step, task, what, res=None, result=None, arm=None, cell=None, round_=None, run=None,
              try_=None, suite=None, extra=None) -> dict:
        line = {"kind": "check", "step": step, "task": task, "arm": arm, "cell": cell, "round": round_,
                "run": run, "suite": suite, "try": try_, "what": what,
                "result": result if result is not None else res.result,
                "tests": res.tests if res else None, "failed": res.failed if res else None,
                "seconds": res.seconds if res else None, "ts": ev.now()}
        return self._write(line, res.detail if res else None, extra)

    def model(self, fields: Mapping, detail=None) -> dict:
        unknown = set(fields) - set(MODEL_KEYS)
        if unknown:
            raise ValueError("model line: unknown keys")
        line = {k: fields.get(k) for k in MODEL_KEYS}
        line["kind"] = "model"
        line["ts"] = fields.get("ts") or ev.now()
        return self._write(line, detail)

    def note(self, task, event: str, detail: str) -> None:
        ev.append_jsonl(self.private_path, {"kind": "note", "task": task, "event": event, "detail": detail,
                                            "ts": ev.now()})


# -- the Antigravity overlap note --------------------------------------------------------------------------

def process_commands() -> str | None:
    """The command lines of every process (read only), or None when the listing cannot be read."""
    try:
        r = subprocess.run(["/bin/ps", "-axww", "-o", "command="], capture_output=True, text=True, timeout=10,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def agy_markers(evals_dir: Path) -> tuple:
    return AGY_MARKERS + (str(Path(evals_dir) / "private" / "agy-bin") + "/", "evals/private/agy-bin/")


def agy_running(evals_dir: Path) -> bool | None:
    text = process_commands()
    if text is None:
        return None
    marks = agy_markers(evals_dir)
    return any(m in line for line in text.splitlines() for m in marks)


class OverlapWatch:
    """Whether an Antigravity bench unit ran at any time during one model process: a reading at the start,
    one every OVERLAP_POLL_S seconds, and one at the end."""

    def __init__(self, evals_dir: Path, poll_s: float | None = None):
        self.evals_dir, self.poll_s = evals_dir, OVERLAP_POLL_S if poll_s is None else poll_s
        self.seen: list = []
        self._stop = threading.Event()
        self._thread = None

    def _loop(self):
        while not self._stop.wait(self.poll_s):
            self.seen.append(agy_running(self.evals_dir))

    def __enter__(self):
        self.seen.append(agy_running(self.evals_dir))
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join(timeout=30)
        self.seen.append(agy_running(self.evals_dir))
        return False

    @property
    def result(self) -> bool | None:
        if any(x is True for x in self.seen):
            return True
        if all(x is None for x in self.seen):
            return None
        return False


# -- the launcher -------------------------------------------------------------------------------------------

def version_of(line: str | None) -> str | None:
    m = re.match(r"\d+(?:\.\d+){1,3}(?=\s|$)", (line or "").strip())
    return m.group(0) if m else None


class Launcher(cb.Launcher):
    """code_bench's launcher (write tools, the stand-in harness) plus a resume and session persistence."""

    def run(self, cell_id: str, prompt: str, cwd: Path, stop, resume: str | None = None,
            persist: bool = False) -> cb.Proc:
        cell = self.ctx.cells[cell_id]
        harness = _copy.deepcopy(self.standin.harness)
        flags = list(harness["runner"]["flags"])
        if persist:
            flags = [f for f in flags if f != "--no-session-persistence"]
        if resume:
            flags += ["--resume", resume]
        harness["runner"]["flags"] = flags
        ctx = types.SimpleNamespace(harness=harness)
        call = ev.call_claude(ctx, cell, prompt, str(cwd), cb.MODEL_TOOLS, cb.SYSTEM_PROMPT, stop)
        if ev.was_cancelled(call, stop):
            return cb.Proc(False, None, False, None, False, None, "cancelled", cancelled=True)
        return cb.read_process(call, cell, self.cap)


# -- private store paths -------------------------------------------------------------------------------------

def split_dir(root: Path) -> Path:
    return Path(root) / "split"


def set_dir(root: Path, code: str, n: int) -> Path:
    return split_dir(root) / "sets" / code / str(n)


def run_dir(root: Path, code: str, arm: str, run: int) -> Path:
    return split_dir(root) / "runs" / code / arm / str(run)


def version_dir(root: Path, code: str) -> Path:
    return split_dir(root) / "version" / code


def set_files(root: Path, code: str, n: int) -> dict:
    d = set_dir(root, code, n)
    meta = cb.read_json_or(d / "meta.json", {}) or {}
    return {rel: d / "files" / rel for rel in meta.get("files") or []}


def split_suite(n: int) -> str:
    return f"split#{n}"


# -- file roles ------------------------------------------------------------------------------------------------

def features_dir(task: cb.Task) -> str:
    return "features" if task.test_cwd in (".", "") else f"{task.test_cwd.rstrip('/')}/features"


def is_feature(path: str, task: cb.Task) -> bool:
    return path.endswith(".feature") and path.startswith(features_dir(task) + "/")


def is_acceptance(path: str) -> bool:
    return "acceptance" in path.rsplit("/", 1)[-1].lower()


def norm_name(name: str) -> str:
    return " ".join(name.split()).casefold()


def scenario_names(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        m = SCENARIO_LINE.match(line)
        if m and m.group(1).strip():
            out.append(m.group(1).strip())
    return out


def named_scenarios(text: str) -> set[str]:
    out = set()
    for line in text.splitlines():
        m = COMMENT_SCENARIO.match(line)
        if m and m.group(1).strip():
            out.add(norm_name(m.group(1)))
    return out


def _read_text(path: Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def coverage(copy: Path, kept: Sequence[str], task: cb.Task) -> dict:
    """The scenarios check of step S: {"word", "scenarios", "uncovered", "acceptance", "note"}."""
    feats = [p for p in kept if is_feature(p, task)]
    names, seen = [], set()
    for p in sorted(feats):
        for n in scenario_names(_read_text(copy / p)):
            if norm_name(n) not in seen:
                seen.add(norm_name(n))
                names.append(n)
    tests = [p for p in kept if not is_feature(p, task)]
    acceptance = [p for p in cb.runnable_files(tests, task) if is_acceptance(p)]
    named = set()
    for p in acceptance:
        named |= named_scenarios(_read_text(copy / p))
    uncovered = [n for n in names if norm_name(n) not in named]
    if not names:
        word, note = "no_tests", NOTE_NO_SCENARIOS.format(features=features_dir(task))
    elif not acceptance:
        word, note = "fail", NOTE_NO_ACCEPTANCE
    elif uncovered:
        word, note = "fail", NOTE_UNCOVERED + "; ".join(uncovered)
    else:
        word, note = "pass", ""
    return {"word": word, "scenarios": len(names), "uncovered": len(uncovered) if acceptance else len(names),
            "acceptance": acceptance, "note": note}


def settle_tree(copy: Path, start: Path, keep: Callable[[str], bool], locked: Mapping[str, bytes | None]):
    """After a try: put the locked files back, then revert every change that `keep` refuses (a changed or
    added file, any deletion of a start file, a new symlink). Returns (kept paths, locked paths put back,
    number reverted)."""
    put_back = cb.restore_locked(copy, locked)
    ov = cb.overlay_of(copy, start)
    kept, reverted = [], 0
    for p in sorted(ov.files):
        if p in locked:
            continue
        if keep(p):
            kept.append(p)
            continue
        if (start / p).is_file():
            cb._write_file(copy / p, start / p)
        else:
            cb._remove(copy / p)
        reverted += 1
    for p in ov.deleted:
        if p in locked:
            continue
        cb._write_file(copy / p, start / p)
        reverted += 1
    for p in cb.new_symlinks(copy, start):
        cb._remove(copy / p)
        if (start / p).is_file():
            cb._write_file(copy / p, start / p)
        reverted += 1
    return kept, put_back, reverted


def file_hashes(copy: Path, paths: Iterable[str]) -> dict:
    return {p: cb.file_sha(copy / p) for p in paths if (copy / p).is_file()}


# -- the app and the steps -------------------------------------------------------------------------------------

@dataclass
class App:
    root: Path
    results: Path
    code_results: Path
    evals_dir: Path
    work: Path
    vitest_modules: Path | None = None
    tools: cb.Tools | None = None
    profile_fn: Callable | None = None
    current_task: str | None = None
    records: Records = field(init=False)

    def __post_init__(self):
        self.records = Records(self.results, split_dir(self.root) / "attempts.jsonl")

    @property
    def lock_path(self) -> Path:
        return self.evals_dir / "results" / ".evalkit.lock"


def clock() -> float:
    """Wall seconds; the gap of step R is measured with it (tests move it)."""
    return time.time()


class Steps(cb.Steps):
    """code_bench's Steps (spend, briefs, trees, suite checks) with this tool's own model process: a resume,
    session persistence, the version read before every process and the overlap note."""

    def __init__(self, app: App, launcher: Launcher | None, max_usd: float | None, tasks, version: str | None = None):
        super().__init__(app, launcher, STOP_USD if max_usd is None else max_usd, tasks)
        self.version = version
        self.version_stopped = False
        self.resume_stopped: str | None = None       # the task whose step R could not resume, once it happened
        self.last_end: float | None = None

    def check_version(self) -> None:
        if self.launcher is None:
            return
        now = version_of(self.launcher.version_line())
        if now != self.version:
            with self.lock:
                self.version_stopped = True
            raise VersionStop()

    def one_try(self, *, step: str, task: cb.Task, cell: str, arm: str | None, round_: int | None,
                run: int | None, suite: str | None, try_no: int, prompt: str, copy: Path,
                settle: Callable[[], dict], stop, spent: list, resume: str | None = None, persist: bool = False,
                resume_word: str | None = None, gap: Callable[[], float] | None = None) -> cb.Proc | None:
        """One try, up to MAX_ATTEMPTS attempts (an API or infrastructure error is not a try: the copy is put
        back and the same try starts again after a wait). Before every process: no check_infra or API stop,
        the spend total under the stop, the installed version unchanged. One model line per attempt."""
        if self.version_stopped:
            raise VersionStop()
        if self.resume_stopped:
            raise ResumeStop()
        for attempt in range(1, cb.MAX_ATTEMPTS + 1):
            if attempt > 1:
                cb.infra_wait(cb.INFRA_WAITS_S[min(attempt - 2, len(cb.INFRA_WAITS_S) - 1)], stop)
            self.check_spend()
            self.check_version()
            gap_s = gap() if gap else None
            word = resume_word
            if gap_s is not None and resume:
                word = "cold" if gap_s > CACHE_LIFE_S else "warm"
            snap = cb.snapshot(self.model_work(), copy)
            try:
                before = cb.tree_index(copy)
                with OverlapWatch(self.app.evals_dir) as watch:
                    proc = self.launcher.run(cell, prompt, copy, stop, resume=resume, persist=persist)
                self.last_end = clock()
                if proc.cancelled:
                    raise cb.Cancelled()
                if resume and resume_failed(proc):
                    proc = dataclasses.replace(proc, infra=False)   # not an API error: no wait, no retry
                    word = "failed"
                changed = cb._changes(before, cb.tree_index(copy))
                settled = {"dropped": 0}
                if proc.infra:
                    cb.restore_snapshot(copy, snap)
                else:
                    settled = settle()
            finally:
                shutil.rmtree(snap.parent, ignore_errors=True)
            data = proc.data or {}
            usage = ev.usage_of(data, self.launcher.ctx.cells[cell]["model_id"])
            denials = data.get("permission_denials")
            write_tokens = cb._num((data.get("usage") or {}).get("cache_creation_input_tokens"))
            self.app.records.model({
                "step": step, "task": task.code, "arm": arm, "cell": cell, "round": round_, "run": run,
                "suite": suite, "try": try_no, "attempt": attempt, "valid": proc.valid, "reason": proc.reason,
                "infra": proc.infra, "cost_usd": proc.cost, "cost_unknown": proc.unknown,
                "duration_ms": cb._num(data.get("duration_ms")), "input_tokens": cb._num(usage.get("input_tokens")),
                "output_tokens": cb._num(usage.get("output_tokens")),
                "cache_read_tokens": cb._num(usage.get("cache_read_tokens")), "cache_write_tokens": write_tokens,
                "num_turns": cb._num(data.get("num_turns")),
                "denials": len(denials) if isinstance(denials, list) else None, "files_changed": changed,
                "files_dropped": settled.get("dropped", 0), "unit_changed": settled.get("unit_changed"),
                "resume": word, "gap_s": round(gap_s, 1) if gap_s is not None else None,
                "agy_overlap": watch.result, "cli_version": self.version}, detail=proc.detail)
            spent.append(proc)
            if not proc.infra:
                return proc
        with self.lock:
            self.api_stopped = True
        return None

    def run_files(self, task: cb.Task, run: Sequence[str], layer: Mapping) -> cb.TestResult:
        """The given runnable files on a fresh copy of START with `layer` written."""
        if not run:
            return cb.TestResult("no_tests", 0, 0, 0.0, cb.NOTE_NO_RUNNABLE)
        return cb.run_on_copy(self.app.work, task, self.tdir(task) / "start", {}, list(run), self.limit(task),
                              tools=self.app.tools, layers=[layer])


def session_of(proc: cb.Proc | None) -> str | None:
    sid = (proc.data or {}).get("session_id") if proc else None
    return sid if isinstance(sid, str) and sid else None


def resume_failed(proc: cb.Proc | None) -> bool:
    """A resumed process that never ran: invalid as is_error or json_parse (an exit code other than 0 reads as
    is_error), no output tokens (or no JSON at all) and no API error status. That is how `claude -p --resume`
    answers when it finds no session ("No conversation found ..."). It is not an API error (no status, so no
    waits and no retries) and not a review. A process with an API status stays an API error (the usual waits);
    a timeout, a refusal, a budget cap or an invalid process that produced output is a review that ran."""
    if proc is None or proc.valid or proc.cancelled or proc.reason not in ("is_error", "json_parse"):
        return False
    data = proc.data if isinstance(proc.data, dict) else {}
    if ev.stop_fields(data).get("api_error_status") is not None:
        return False
    return not cb._num((data.get("usage") or {}).get("output_tokens"))


def _bullets(paths: Iterable[str]) -> str:
    return "\n".join(f"- {p}" for p in paths)


def s_prompt(task: cb.Task, brief: str, feedback: str | None) -> str:
    text = brief.rstrip() + "\n\n" + S_INSTRUCTION.format(features=features_dir(task),
                                                          example=EXAMPLES[task.language])
    text += "\n\n" + cb.DONE_LINE
    if feedback is not None:
        text += "\n\n" + cb.RETRY_LINE + "\n" + cb.tail(feedback, cb.DETAIL_MAX)
    return text


def u_prompt(brief: str, locked: Sequence[str], feedback: str | None) -> str:
    text = brief.rstrip() + "\n\n" + U_INSTRUCTION + "\n\n" + _bullets(locked) + "\n\n" + cb.DONE_LINE
    if feedback is not None:
        text += "\n\n" + cb.RETRY_LINE + "\n" + cb.tail(feedback, cb.DETAIL_MAX)
    return text


def r_prompt(units: Sequence[str], fresh_brief: str | None = None, locked: Sequence[str] = ()) -> str:
    text = ""
    if fresh_brief is not None:
        text = fresh_brief.rstrip() + "\n\n" + R_FRESH_LOCKED + "\n" + _bullets(locked) + "\n\n"
    text += R_INSTRUCTION + "\n\n" + UNIT_LIST + "\n" + (_bullets(units) or "- (none)") + "\n\n" + cb.DONE_LINE
    return text


# -- the version check (step T, as code_bench, on the installed version) ----------------------------------------

def v_run(st: Steps, task: cb.Task, stop) -> str:
    start = st.tdir(task) / "start"
    brief = st.brief(task)
    copy = cb.working_copy(st.model_work(), start)
    procs, suite, words, dropped_total, feedback = [], [], [], 0, None
    try:
        for try_no in range(1, MAX_TRIES["V"] + 1):
            holder = {}

            def settle():
                holder["suite"], n = cb.settle_suite(copy, start, task)
                return {"dropped": n}
            proc = st.one_try(step="V", task=task, cell=V_CELL, arm=None, round_=None, run=1, suite=None,
                              try_no=try_no, prompt=cb.build_prompt("T", brief, feedback=feedback), copy=copy,
                              settle=settle, stop=stop, spent=procs)
            if proc is None:
                return f"{task.code} version check: cut (API errors), made again next time"
            suite = holder.get("suite", [])
            res = st.suite_check(task, start, {p: copy / p for p in suite})
            st.app.records.check(step="V", task=task.code, what="red_first", res=res, cell=V_CELL, run=1,
                                 try_=try_no)
            cb.no_infra(res, task.code)
            words.append(res.result)
            if res.red:
                break
            feedback = res.detail or cb.NOTE_NO_TESTS
        d = version_dir(st.app.root, task.code)
        staging = d.parent / f".{task.code}.building"
        shutil.rmtree(staging, ignore_errors=True)
        cb.store_tree_files(staging / "files", copy, suite)
        ev.write_json_atomic(staging / "meta.json", {
            "task": task.code, "cell": V_CELL, "tries": len(words), "red_first": words, "files": suite,
            "cli_version": st.version, "stored_at": ev.now(), **cb._costs(procs, st.cap)})
        cb._replace_dir(staging, d)
    finally:
        cb.drop_copy(copy)
    return f"{task.code} version check: stored after {len(words)} tries"


# -- a split set: steps S, U and R -----------------------------------------------------------------------------

def build_set(st: Steps, task: cb.Task, n: int, stop) -> str | None:
    """Steps S, U and R of set n in one working copy; stores sets/<code>/<n>/. Returns None when stored, or a
    message when the set was cut (API errors)."""
    root = st.app.root
    start = st.tdir(task) / "start"
    brief = st.brief(task)
    sid = split_suite(n)
    copy = cb.working_copy(st.model_work(), start)
    common = dict(task=task, arm="split", round_=n, run=n, suite=sid, copy=copy, stop=stop)
    procs = {"S": [], "U": [], "R": []}
    words = {"scenarios": [], "acceptance_red": [], "unit_red": []}
    try:
        # step S
        s_kept: list[str] = []
        s_end, session, feedback = None, None, None
        for try_no in range(1, MAX_TRIES["S"] + 1):
            holder = {}

            def settle_s():
                kept, _, rev = settle_tree(copy, start, lambda p: cb.matches_patterns(p, task.test_patterns)
                                           or is_feature(p, task), {})
                holder["kept"] = kept
                return {"dropped": rev}
            proc = st.one_try(step="S", cell=S_CELL, try_no=try_no, prompt=s_prompt(task, brief, feedback),
                              settle=settle_s, spent=procs["S"], persist=True, **common)
            if proc is None:
                return f"{task.code} split set {n}: cut in step S (API errors), made again next time"
            s_end, session = st.last_end, session_of(proc)
            s_kept = holder.get("kept", [])
            cov = coverage(copy, s_kept, task)
            st.app.records.check(step="S", task=task.code, what="scenarios", result=cov["word"], arm="split",
                                 cell=S_CELL, round_=n, run=n, try_=try_no, suite=sid,
                                 res=cb.TestResult(cov["word"], cov["scenarios"], cov["uncovered"], 0.0, cov["note"]))
            words["scenarios"].append(cov["word"])
            if cov["word"] != "pass":
                feedback = cov["note"]
                continue
            res = st.run_files(task, cov["acceptance"], {p: copy / p for p in s_kept})
            st.app.records.check(step="S", task=task.code, what="acceptance_red", res=res, arm="split",
                                 cell=S_CELL, round_=n, run=n, try_=try_no, suite=sid)
            cb.no_infra(res, task.code)
            words["acceptance_red"].append(res.result)
            if res.red:
                break
            feedback = cb.with_note(NOTE_NOT_RED, res.detail)
        s_files = sorted(s_kept)
        locked = {p: (copy / p).read_bytes() for p in s_files}
        for rel in task.runner_config:
            p = start / rel
            locked.setdefault(rel, p.read_bytes() if p.is_file() else None)

        def unit_keep(p):
            return cb.matches_patterns(p, task.test_patterns) and not is_feature(p, task) and not is_acceptance(p)

        # step U
        unit: list[str] = []
        feedback = None
        for try_no in range(1, MAX_TRIES["U"] + 1):
            holder = {}

            def settle_u():
                kept, put_back, rev = settle_tree(copy, start, unit_keep, locked)
                holder.update(kept=kept, put_back=put_back)
                return {"dropped": rev + len(put_back)}
            proc = st.one_try(step="U", cell=U_CELL, try_no=try_no, prompt=u_prompt(brief, s_files, feedback),
                              settle=settle_u, spent=procs["U"], **common)
            if proc is None:
                return f"{task.code} split set {n}: cut in step U (API errors), made again next time"
            unit = holder.get("kept", [])
            put_back = holder.get("put_back", [])
            layer = {p: copy / p for p in s_files + unit if (copy / p).is_file()}
            res = st.run_files(task, cb.runnable_files(unit, task), layer) if unit else \
                cb.TestResult("no_tests", 0, 0, 0.0, cb.NOTE_NO_TESTS)
            word = "locked_changed" if put_back else res.result
            st.app.records.check(step="U", task=task.code, what="unit_red", res=res, result=word, arm="split",
                                 cell=U_CELL, round_=n, run=n, try_=try_no, suite=sid)
            cb.no_infra(res, task.code)
            words["unit_red"].append(word)
            if word != "locked_changed" and res.red:
                break
            detail = res.detail or cb.NOTE_NO_TESTS
            feedback = cb.with_note(cb.locked_note(put_back), detail) if put_back else \
                (detail if res.result in ("no_tests",) else cb.with_note(NOTE_NOT_RED, detail))

        # step R: resume S's session in the same folder, one process
        before_r = file_hashes(copy, unit)
        holder = {}

        def settle_r():
            kept, put_back, rev = settle_tree(copy, start, unit_keep, locked)
            after = file_hashes(copy, kept)
            changed = sum(1 for p in set(before_r) | set(after) if before_r.get(p) != after.get(p))
            holder.update(kept=kept)
            return {"dropped": rev + len(put_back), "unit_changed": changed}
        if session:
            prompt, word = r_prompt(unit), None
        else:
            prompt, word = r_prompt(unit, fresh_brief=brief, locked=s_files), "fresh"
        gap_fn = (lambda: clock() - s_end) if s_end is not None else None
        proc = st.one_try(step="R", cell=R_CELL, try_no=1, prompt=prompt, settle=settle_r, spent=procs["R"],
                          resume=session, persist=True, resume_word=word, gap=gap_fn, **common)
        if proc is None:
            return f"{task.code} split set {n}: cut in step R (API errors), made again next time"
        if session and resume_failed(proc):
            st.app.records.note(task.code, "resume_failed", proc.detail)
            with st.lock:
                st.resume_stopped = task.code
            raise ResumeStop()
        unit = holder.get("kept", unit)
        r_lines = [x for x in sa.read_lines(st.app.results) if x.get("kind") == "model" and x.get("step") == "R"
                   and x.get("task") == task.code and x.get("round") == n]
        last_r = r_lines[-1] if r_lines else {}
        files = sorted(set(s_files) | set(unit))
        d = set_dir(root, task.code, n)
        staging = d.parent / f".{n}.building"
        shutil.rmtree(staging, ignore_errors=True)
        cb.store_tree_files(staging / "files", copy, [p for p in files if (copy / p).is_file()])
        ev.write_json_atomic(staging / "meta.json", {
            "task": task.code, "round": n, "suite": sid, "files": [p for p in files if (copy / p).is_file()],
            "features": [p for p in s_files if is_feature(p, task)],
            "acceptance": [p for p in s_files if is_acceptance(p) and not is_feature(p, task)],
            "s_files": s_files, "unit": sorted(unit), "words": words, "session": session,
            "resume": last_r.get("resume"), "gap_s": last_r.get("gap_s"),
            "unit_changed": last_r.get("unit_changed"), "cli_version": st.version,
            "task_hash": st.installed[task.code].get("task_hash"), "stored_at": ev.now(),
            "costs": {k: cb._costs(v, st.cap) for k, v in procs.items()}})
        cb._replace_dir(staging, d)
    finally:
        cb.drop_copy(copy)
    return None


# -- coding against a named suite (arm B of 2026-11-14) ------------------------------------------------------------

def code_run(st: Steps, task: cb.Task, arm: str, run: int, round_: int, suite: str, given: Mapping[str, Path],
             stop) -> str:
    """One coding run of CODER_CELL against `given` (locked with runner_config), up to three tries, the check
    then the hidden tests after every try. Stores runs/<code>/<arm>/<run>/."""
    root = st.app.root
    start, hidden_dir = st.tdir(task) / "start", st.tdir(task) / "hidden"
    hidden = cb._hidden_overlay(hidden_dir)
    brief = st.brief(task)
    copy = cb.working_copy(st.model_work(), start)
    procs: list = []
    checks, hiddens = [], []
    finished, ended, feedback = False, "done", None
    try:
        locked: dict = {}
        for rel, src in given.items():
            cb._write_file(copy / rel, src)
            locked[rel] = Path(src).read_bytes()
        for rel in task.runner_config:
            p = start / rel
            locked.setdefault(rel, p.read_bytes() if p.is_file() else None)
        for try_no in range(1, MAX_TRIES["C"] + 1):
            hit = {"paths": []}

            def settle():
                hit["paths"] = cb.restore_locked(copy, locked)
                return {"dropped": len(hit["paths"])}
            proc = st.one_try(step="C", task=task, cell=CODER_CELL, arm=arm, round_=round_, run=run, suite=suite,
                              try_no=try_no, prompt=cb.build_prompt("B", brief, sorted(given), feedback),
                              copy=copy, settle=settle, stop=stop, spent=procs)
            if proc is None:
                ended = "infra"
                break
            ov = cb.overlay_of(copy, start)
            ov_files = {p: copy / p for p in ov.files}
            res = st.suite_check(task, start, given, overlay=ov_files, deleted=ov.deleted)
            word = "locked_changed" if hit["paths"] else res.result
            detail = cb.with_note(cb.locked_note(hit["paths"]), res.detail) if hit["paths"] else res.detail
            st.app.records.check(step="C", task=task.code, what="given", res=res, result=word, arm=arm,
                                 cell=CODER_CELL, round_=round_, run=run, try_=try_no, suite=suite)
            cb.no_infra(res, task.code)
            h = cb.run_on_copy(st.app.work, task, start, ov_files, task.run_files, st.limit(task),
                               deleted=ov.deleted, tools=st.app.tools, layers=[hidden])
            st.app.records.check(step="C", task=task.code, what="hidden", res=h, arm=arm, cell=CODER_CELL,
                                 round_=round_, run=run, try_=try_no, suite=suite)
            cb.no_infra(h, task.code)
            hiddens.append(h.result)
            checks.append(word)
            if word == "pass":
                finished = True
                break
            feedback = detail or "no output"
        if ended == "infra":
            return f"{task.code} {arm} run {run}: cut (API errors), made again next time"
        ov = cb.overlay_of(copy, start)
        d = run_dir(root, task.code, arm, run)
        staging = d.parent / f".{run}.building"
        shutil.rmtree(staging, ignore_errors=True)
        cb.store_tree_files(staging / "overlay", copy, ov.files)
        correct = bool(hiddens) and hiddens[-1] == "pass"
        ev.write_json_atomic(staging / "deleted.json", list(ov.deleted))
        ev.write_json_atomic(staging / "meta.json", {
            "task": task.code, "arm": arm, "run": run, "round": round_, "suite": suite, "cell": CODER_CELL,
            "ended": ended, "tries": len(hiddens), "checks": checks, "hidden": hiddens, "finished": finished,
            "correct": correct, "correct_first": bool(hiddens) and hiddens[0] == "pass",
            "escaped": finished and not correct, "files": sorted(ov.files), "deleted": list(ov.deleted),
            "cli_version": st.version, "task_hash": st.installed[task.code].get("task_hash"),
            "stored_at": ev.now(), **cb._costs(procs, st.cap)})
        cb._replace_dir(staging, d)
    finally:
        cb.drop_copy(copy)
    state = "correct" if hiddens and hiddens[-1] == "pass" else "not_correct"
    return f"{task.code} {arm} run {run}: {state} after {len(hiddens)} tries"


def one_writer_files(root: Path, code: str, suite_run: int) -> dict:
    return cb.suite_files_of(root, code, ONE_WRITER_CELL, suite_run)


def set_unit(st: Steps, task: cb.Task, n: int, stop) -> str:
    """A whole split set: S, U, R (unless stored), then its coding run."""
    if cb.read_json_or(set_dir(st.app.root, task.code, n) / "meta.json") is None:
        cut = build_set(st, task, n, stop)
        if cut:
            return cut
    return code_run(st, task, "split", n, n, split_suite(n), set_files(st.app.root, task.code, n), stop)


def unit_done(root: Path, unit: tuple) -> bool:
    _, task, kind, run = unit
    return cb.read_json_or(run_dir(root, task.code, kind, run) / "meta.json") is not None


def round_units(tasks: Sequence[cb.Task], n: int) -> list[tuple]:
    """Round n in order: in round 1 the four one-writer coding runs of every task first, then set n of every
    task. A unit is (round, task, arm, run)."""
    units = []
    if n == 1:
        units += [(1, t, "one_writer", k) for t in tasks for k, _ in ONE_WRITER_RUNS]
    units += [(n, t, "split", n) for t in tasks]
    return units


# -- the projection ------------------------------------------------------------------------------------------------

def projection(app: App, tasks: Sequence[cb.Task] | None = None, cap: float = 6.0) -> dict:
    """Spend so far, every step's projected cost per task, and the cost of what is left of each round."""
    lines = sa.read_lines(app.results)
    codes = [t.code for t in tasks] if tasks else list(SPLIT_TASKS)
    per_step = sa.step_projection(lines, cap)
    spend = sa.spend_total(lines, cap)
    rounds = {}
    for n in range(1, MAX_ROUNDS + 1):
        left = 0.0
        for code in codes:
            if n == 1:
                for k, _ in ONE_WRITER_RUNS:
                    if cb.read_json_or(run_dir(app.root, code, "one_writer", k) / "meta.json") is None:
                        left += per_step[code]["C"]
            if cb.read_json_or(run_dir(app.root, code, "split", n) / "meta.json") is None:
                left += per_step[code]["C"]
                if cb.read_json_or(set_dir(app.root, code, n) / "meta.json") is None:
                    left += per_step[code]["S"] + per_step[code]["U"] + per_step[code]["R"]
        rounds[n] = round(left, 4)
    v_left = sum(per_step[c]["V"] for c in VERSION_TASKS
                 if cb.read_json_or(version_dir(app.root, c) / "meta.json") is None)
    return {"spend": round(spend, 4), "steps": per_step, "rounds": rounds, "version_left": round(v_left, 4)}


# -- fit and cross ---------------------------------------------------------------------------------------------------

def fit_set(st: Steps, task: cb.Task, n: int) -> dict | None:
    d = set_dir(st.app.root, task.code, n)
    if cb.read_json_or(d / "meta.json") is None:
        return None
    done = cb.read_json_or(d / "fit.json")
    if done is not None:
        return done
    sid = split_suite(n)
    files = set_files(st.app.root, task.code, n)
    out = {"suite": sid, "fit": False, "start": None, "reference": []}
    res = st.suite_check(task, st.tdir(task) / "start", files)
    st.app.records.check(step="fit", task=task.code, what="fit_start", res=res, arm="split", round_=n, run=n,
                         try_=1, suite=sid)
    cb.no_infra(res, task.code)
    out["start"] = res.result
    if res.red:
        for k in range(1, cb.FIT_REFERENCE_RUNS + 1):
            r = st.suite_check(task, st.tdir(task) / "reference", files)
            st.app.records.check(step="fit", task=task.code, what="fit_reference", res=r, arm="split", round_=n,
                                 run=n, try_=k, suite=sid)
            cb.no_infra(r, task.code)
            out["reference"].append(r.result)
            if r.result != "pass":
                break
    out["fit"] = bool(res.red) and out["reference"] == ["pass"] * cb.FIT_REFERENCE_RUNS
    ev.write_json_atomic(d / "fit.json", out)
    return out


def stored_copies(root: Path, code: str) -> list[tuple]:
    """code_bench's final copies of arms A and C whose run ended normally and whose source changed."""
    out = []
    for cell, cell_arms, runs in cb.C_PLAN:
        for arm in cell_arms:
            if arm not in ("A", "C"):
                continue
            for k in range(1, runs + 1):
                d = cb.run_dir_of(root, code, cell, arm, k)
                meta = cb.read_json_or(d / "meta.json")
                if meta and meta.get("ended") == "done" and not meta.get("source_unchanged"):
                    out.append((cell, arm, k, d, meta))
    return out


def cross_sets(st: Steps, task: cb.Task) -> tuple[int, int]:
    root = st.app.root
    path = split_dir(root) / "cross.json"
    done = cb.read_json_or(path, {}) or {}
    cache = {(v.get("task"), v["suite"], v["nontest_hash"]): v for v in done.values() if v.get("suite")}
    start = st.tdir(task) / "start"
    new = reused = 0
    copies = stored_copies(root, task.code)
    for n in range(1, MAX_ROUNDS + 1):
        f = cb.read_json_or(set_dir(root, task.code, n) / "fit.json")
        if not (f and f.get("fit")):
            continue
        sid = split_suite(n)
        files = set_files(root, task.code, n)
        for cell, arm, k, d, meta in copies:
            key = f"{task.code}|{sid}|{cell}|{arm}|{k}"
            if key in done:
                continue
            hit = cache.get((task.code, sid, meta["nontest_hash"]))
            if hit is not None:
                res = cb.TestResult(hit["result"], hit.get("tests"), hit.get("failed"), hit.get("seconds") or 0.0,
                                    "reused")
                reused += 1
            else:
                over = {p: d / "overlay" / p for p in meta["files"] if not cb.matches_patterns(p, task.test_patterns)}
                dels = [p for p in meta["deleted"] if not cb.matches_patterns(p, task.test_patterns)]
                res = st.suite_check(task, start, files, overlay=over, deleted=dels)
                new += 1
            st.app.records.check(step="cross", task=task.code, what="cross", res=res, arm=arm, cell=cell,
                                 round_=n, run=k, suite=sid)
            cb.no_infra(res, task.code)
            entry = {"task": task.code, "suite": sid, "nontest_hash": meta["nontest_hash"], "result": res.result,
                     "tests": res.tests, "failed": res.failed, "seconds": res.seconds}
            done[key] = entry
            cache[(task.code, sid, meta["nontest_hash"])] = entry
            ev.write_json_atomic(path, done)
    return new, reused


# -- spend on cut units ------------------------------------------------------------------------------------------------

def cut_report(app: App, lines: list[dict], cap: float) -> dict:
    """The spend of cut units: `made_again`, on incarnations that were made again (split_bench_analysis's
    reading), and `open`, on the last incarnation of a unit that is not stored (a set cut in S, U or R, or a
    coding run cut half way), with the number of such units. Both are in the spend, in no unit's cost."""
    one, sets = sa.unit_lines(lines)
    open_cost, open_units = 0.0, 0

    def add(ls):
        nonlocal open_cost, open_units
        ms = sa.models(ls)
        if ms:
            open_cost += sum(sa.line_cost(x, cap) for x in ms)
            open_units += 1
    for (code, k), ls in one.items():
        if isinstance(code, str) and cb.CODE_RE.match(code) and isinstance(k, int) \
                and cb.read_json_or(run_dir(app.root, code, "one_writer", k) / "meta.json") is None:
            parts = sa.cba.incarnations(ls)
            add(parts[-1] if parts else [])
    for (code, n), ls in sets.items():
        if not (isinstance(code, str) and cb.CODE_RE.match(code) and isinstance(n, int)):
            continue
        parts = sa.split_at(ls, "S")
        final = parts[-1] if parts else []
        if cb.read_json_or(set_dir(app.root, code, n) / "meta.json") is None:
            add(final)
        elif cb.read_json_or(run_dir(app.root, code, "split", n) / "meta.json") is None:
            c_parts = sa.cba.incarnations([x for x in final if x.get("step") == "C"])
            add(c_parts[-1] if c_parts else [])
    return {"made_again": round(sa.cut_spend(lines, cap), 4), "open": round(open_cost, 4), "open_units": open_units}


def cut_text(c: dict) -> str:
    return (f"cut so far: ${c['made_again']:.2f} on processes of units made again, ${c['open']:.2f} on "
            f"{c['open_units']} unit(s) cut and not yet made again (in the spend, in no unit's cost)")


# -- commands ----------------------------------------------------------------------------------------------------------

def say(text: str) -> None:
    print(text, flush=True)


def _tasks(app: App, args, codes: Sequence[str] = SPLIT_TASKS) -> list[cb.Task]:
    """The installed tasks of this eval in scope (--task)."""
    tasks = [t for t in cb.load_tasks(app.root) if t.code in codes]
    if getattr(args, "task", None):
        if args.task not in codes:
            raise cb.BenchError("no_task")
        tasks = [t for t in tasks if t.code == args.task]
    if not tasks:
        raise cb.BenchError("no_task")
    ok = []
    for t in tasks:
        if (cb.read_installed(app.root, t.code) or {}).get("ok"):
            ok.append(t)
        else:
            say(f"{t.code}: not installed, skipped")
    return ok


def _max_usd(args) -> float:
    v = STOP_USD if getattr(args, "max_usd", None) is None else float(args.max_usd)
    if v > STOP_USD + sa.EPS:
        raise cb.BenchError("max_usd_above_stop")
    return v


def recorded_version(app: App) -> str | None:
    versions = [x.get("cli_version") for x in sa.read_lines(app.results)
                if x.get("kind") == "model" and x.get("cli_version")]
    return versions[-1] if versions else None


def _model_setup(app: App, args, tasks: Sequence[cb.Task], cells: Iterable[str]) -> Steps:
    """The harness and cells (no advisor), the installed version (recorded; a change from the record stops),
    the self-test (fail closed)."""
    max_usd = _max_usd(args)
    launcher = Launcher(app.evals_dir)
    launcher.require_cells(cells)
    if any(ev.advisor_of(launcher.ctx.cells[c]) for c in cells):
        raise cb.BenchError("advisor_cell")
    installed = version_of(launcher.version_line())
    if installed is None:
        raise cb.BenchError("version_unreadable")
    before = recorded_version(app)
    if before is not None and before != installed:
        raise cb.BenchError("version_changed", None, f"record {before}, installed {installed}")
    launcher.cli_version = installed
    cb._vitest_modules_from_tasks(app, tasks)
    rep = cb.require_selftest(app, need_vitest=any(t.runner == "vitest" for t in tasks))
    say(f"selftest: {cb.selftest_words(rep)}: ok")
    say(f"claude code: {installed}")
    return Steps(app, launcher, max_usd, tasks, version=installed)


def _pool(st: Steps, units: list, worker: Callable, label: str) -> int:
    return cb._pool(st, units, worker, 1, label)


def _ending(st: Steps, name: str, code: int) -> int:
    if st.infra_stopped:
        raise cb.BenchError("check_infra")
    if st.version_stopped:
        raise cb.BenchError("version_changed")
    if st.resume_stopped:
        raise cb.BenchError("resume_failed", st.resume_stopped)
    total, _ = st.spend()
    if st.api_stopped:
        say(f"{name}: stopped, a run ended on API errors; no new process started (spend ${total:.2f})")
        return 4
    if st.spend_stopped:
        say(f"{name}: spend stop reached (${total:.2f} of ${st.max_usd:.2f}); no new process started")
        return 3
    say(f"{name}: {'interrupted' if code == 130 else 'done'} (spend ${total:.2f})")
    return code


def cmd_selftest(app: App, args) -> int:
    rep = cb.selftest(app.work, app.vitest_modules, app.tools, app.profile_fn)
    if args.json:
        say(json.dumps({r: rep[r] for r in cb.RUNNERS} | {"ok": rep["ok"]}))
    else:
        say(f"selftest: {cb.selftest_words(rep)}: {'ok' if rep['ok'] else 'FAILED'}")
    return 0 if rep["ok"] else 1


def version_words(app: App) -> dict:
    return sa.version_check(sa.read_lines(app.results), sa.read_lines(app.code_results))


def cmd_version_check(app: App, args) -> int:
    tasks = _tasks(app, argparse.Namespace(task=None), VERSION_TASKS)
    with cb.autoupdater_off():
        st = _model_setup(app, args, tasks, [V_CELL])
        units = [(1, t) for t in tasks if cb.read_json_or(version_dir(app.root, t.code) / "meta.json") is None]
        code = _pool(st, units, lambda u, stop: v_run(st, u[1], stop), "version check") if units else 0
    end = _ending(st, "version-check", code)
    vc = version_words(app)
    for c in VERSION_TASKS:
        r = vc["tasks"][c]
        cost = "n/a" if r["cost"] is None else f"${r['cost']:.3f}"
        band = "n/a" if r["low"] is None else f"${r['low']:.3f} to ${r['high']:.3f}"
        say(f"{c} version check: fresh {cost}, band {band}: {r['word']}")
    say(f"version check: {vc['word']}")
    if end:
        return end
    return 0 if vc["word"] == sa.VALID else 1 if vc["word"] == sa.NOT_VALID else 0


def cmd_run(app: App, args) -> int:
    n = args.round
    if not isinstance(n, int) or not 1 <= n <= MAX_ROUNDS:
        raise cb.BenchError("round_invalid")
    max_usd = _max_usd(args)
    tasks = _tasks(app, args)
    vc = version_words(app)
    if vc["word"] == sa.NOT_VALID:
        raise cb.BenchError("version_check_failed")
    if vc["word"] != sa.VALID:
        raise cb.BenchError("version_check_missing")
    for m in range(1, n):
        if any(not unit_done(app.root, u) for u in round_units(tasks, m)):
            raise cb.BenchError("round_order")
    if n == 1:
        for t in tasks:
            for k, r in ONE_WRITER_RUNS:
                if not unit_done(app.root, (1, t, "one_writer", k)) and not one_writer_files(app.root, t.code, r):
                    raise cb.BenchError("suite_missing", t.code)
    cap = cb._harness_cap(app)
    proj = projection(app, tasks, cap)
    left = proj["rounds"][n]
    say(f"run: round {n}: spend ${proj['spend']:.2f}, this round's projection ${left:.2f}, "
        f"together ${proj['spend'] + left:.2f}; stop at ${max_usd:.2f}")
    if proj["spend"] + left > max_usd + sa.EPS:
        say(f"run: round {n} does not fit under the stop; nothing started")
        return 3
    units = [u for u in round_units(tasks, n) if not unit_done(app.root, u)]
    if not units:
        say(f"run: round {n} is already complete")
        return 0
    with cb.autoupdater_off():
        st = _model_setup(app, args, tasks, CELLS)

        def worker(u, stop):
            rnd, t, arm, run = u
            if arm == "one_writer":
                sr = dict(ONE_WRITER_RUNS)[run]
                return code_run(st, t, "one_writer", run, 1, cb.suite_id(ONE_WRITER_CELL, sr),
                                one_writer_files(app.root, t.code, sr), stop)
            return set_unit(st, t, rnd, stop)
        say(f"run: round {n}, {len(units)} units, one process at a time")
        code = _pool(st, units, worker, f"round {n}")
    return _ending(st, "run", code)


def cmd_fit(app: App, args) -> int:
    tasks = _tasks(app, args)
    cb._vitest_modules_from_tasks(app, tasks)
    rep = cb.require_selftest(app, need_vitest=any(t.runner == "vitest" for t in tasks))
    say(f"selftest: {cb.selftest_words(rep)}: ok")
    st = Steps(app, None, None, tasks)
    for t in tasks:
        app.current_task = t.code
        fits = [fit_set(st, t, n) for n in range(1, MAX_ROUNDS + 1)]
        stored = [f for f in fits if f is not None]
        say(f"{t.code} fit: {sum(1 for f in stored if f['fit'])} of {len(stored)} split suites fit")
        app.current_task = None
    return 0


def cmd_cross(app: App, args) -> int:
    tasks = _tasks(app, args)
    cb._vitest_modules_from_tasks(app, tasks)
    rep = cb.require_selftest(app, need_vitest=any(t.runner == "vitest" for t in tasks))
    say(f"selftest: {cb.selftest_words(rep)}: ok")
    st = Steps(app, None, None, tasks)
    for t in tasks:
        app.current_task = t.code
        new, reused = cross_sets(st, t)
        say(f"{t.code} cross: {new} pairs run, {reused} reused")
        app.current_task = None
    return 0


def status_of(app: App) -> dict:
    out = {"tasks": {}}
    for code in SPLIT_TASKS:
        row = {"version": None, "one_writer": 0, "sets": 0, "coded": 0, "fit": 0, "scored": 0}
        if code in VERSION_TASKS:
            row["version"] = cb.read_json_or(version_dir(app.root, code) / "meta.json") is not None
        row["one_writer"] = sum(1 for k, _ in ONE_WRITER_RUNS
                                if cb.read_json_or(run_dir(app.root, code, "one_writer", k) / "meta.json"))
        for n in range(1, MAX_ROUNDS + 1):
            if cb.read_json_or(set_dir(app.root, code, n) / "meta.json"):
                row["sets"] += 1
            if cb.read_json_or(run_dir(app.root, code, "split", n) / "meta.json"):
                row["coded"] += 1
            f = cb.read_json_or(set_dir(app.root, code, n) / "fit.json")
            if f:
                row["scored"] += 1
                row["fit"] += bool(f.get("fit"))
        out["tasks"][code] = row
    return out


def cmd_status(app: App, args) -> int:
    s = status_of(app)
    cap = cb._harness_cap(app)
    lines = sa.read_lines(app.results)
    s["spend"] = round(sa.spend_total(lines, cap), 4)
    s["cut"] = cut_report(app, lines, cap)
    s["version_check"] = version_words(app)["word"]
    if args.json:
        say(json.dumps(s))
        return 0
    for code, r in s["tasks"].items():
        v = "" if r["version"] is None else f"version check {'stored' if r['version'] else 'missing'}, "
        say(f"{code}: {v}one-writer runs {r['one_writer']}/{len(ONE_WRITER_RUNS)}, split sets {r['sets']}, "
            f"coded {r['coded']}, fit {r['fit']} of {r['scored']} scored")
    say(f"version check: {s['version_check']}")
    say(f"spend: ${s['spend']:.2f} (stop ${STOP_USD:.2f}, cap ${CAP_USD:.2f})")
    say(cut_text(s["cut"]))
    return 0


def cmd_plan(app: App, args) -> int:
    max_usd = _max_usd(args)
    cap = cb._harness_cap(app)
    p = projection(app, None, cap)
    cut = cut_report(app, sa.read_lines(app.results), cap)
    cum, rows = p["spend"] + p["version_left"], []
    for n in range(1, MAX_ROUNDS + 1):
        cum += p["rounds"][n]
        rows.append({"round": n, "left": p["rounds"][n], "cumulative": round(cum, 4),
                     "fits": cum <= max_usd + sa.EPS})
    if args.json:
        say(json.dumps({"spend": p["spend"], "version_left": p["version_left"], "steps": p["steps"],
                        "rounds": rows, "stop": max_usd, "cap": CAP_USD, "cut": cut}))
        return 0
    say(f"plan: spend so far ${p['spend']:.2f}; stop ${max_usd:.2f} (cap ${CAP_USD:.2f}); one process at a time")
    say(cut_text(cut))
    say("projected cost per process group (measured mean, else the registered estimate times the step's ratio):")
    say("task     V(T)    S       U       R       C       set(S+U+R+C)  one-writer run (C)")
    for code in SPLIT_TASKS:
        s = p["steps"][code]
        v = f"${s['V']:.3f}" if code in VERSION_TASKS else "  -   "
        say(f"{code}  {v}  ${s['S']:.3f}  ${s['U']:.3f}  ${s['R']:.3f}  ${s['C']:.3f}  "
            f"${s['S'] + s['U'] + s['R'] + s['C']:.3f}        ${s['C']:.3f}")
    say(f"version check left: ${p['version_left']:.2f}")
    for r in rows:
        say(f"round {r['round']}: left ${r['left']:.2f}, cumulative ${r['cumulative']:.2f}: "
            f"{'fits' if r['fits'] else 'over the stop (cut)'}")
    return 0


def cmd_analyze(app: App, args) -> int:
    argv = ["--results", str(app.results), "--code-results", str(app.code_results)]
    if args.json:
        argv.append("--json")
    return sa.main(argv)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="split_bench", description=__doc__.split("\n\n")[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="code_bench's private folder (default <evals>/private/code)")
    common.add_argument("--results", help="public record (default <evals>/results/split-runs.jsonl)")
    common.add_argument("--code-results", help="the record of 2026-11-14, read only")
    common.add_argument("--evals-dir", help="evals folder (default this repo's); its results/ holds the lock")
    common.add_argument("--work", help="scratch copies (default a folder in the system temp directory)")
    common.add_argument("--vitest-modules", help="a node_modules folder with vitest, for the vitest canary")
    money = argparse.ArgumentParser(add_help=False)
    money.add_argument("--max-usd", type=float, help=f"spend stop over all invocations (default and most {STOP_USD:g})")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, lock=False, parents=()):
        sp = sub.add_parser(name, parents=[common, *parents], help=help_, description=help_)
        sp.set_defaults(fn=fn, lock=lock)
        return sp

    sp = add("selftest", cmd_selftest, "canaries in the sandbox (fail closed)")
    sp.add_argument("--json", action="store_true")
    sp = add("plan", cmd_plan, "every step's projected cost and the rounds against the stop; no model", parents=[money])
    sp.add_argument("--json", action="store_true")
    add("version-check", cmd_version_check, "two fresh step-T runs of opus-5-5@high (code-01, code-05)", True, [money])
    sp = add("run", cmd_run, "one round: the split sets (round 1 also the one-writer coding runs)", True, [money])
    sp.add_argument("--round", type=int, required=True)
    sp.add_argument("--task")
    sp = add("fit", cmd_fit, "score every stored split suite (fit or not)", True)
    sp.add_argument("--task")
    sp = add("cross", cmd_cross, "every fit split suite on the stored copies of arms A and C", True)
    sp.add_argument("--task")
    sp = add("status", cmd_status, "what is stored per task, the version check and the spend")
    sp.add_argument("--json", action="store_true")
    sp = add("analyze", cmd_analyze, "apply the rules (split_bench_analysis.py)")
    sp.add_argument("--json", action="store_true")
    return p


def make_app(args) -> App:
    evals_dir = Path(args.evals_dir).resolve() if args.evals_dir else HERE.parent
    root = Path(args.root).resolve() if args.root else evals_dir / "private" / "code"
    if args.results:
        results = Path(args.results).resolve()
    elif args.root:
        results = root / "split-runs.jsonl"
    else:
        results = evals_dir / "results" / "split-runs.jsonl"
    if args.code_results:
        code_results = Path(args.code_results).resolve()
    elif args.root:
        code_results = root / "code-runs.jsonl"
    else:
        code_results = evals_dir / "results" / "code-runs.jsonl"
    work = Path(args.work) if args.work else Path(tempfile.gettempdir()) / f"split_bench-work-{os.getuid()}"
    vm = args.vitest_modules or os.environ.get("CODE_BENCH_VITEST_MODULES")
    return App(root=root, results=results, code_results=code_results, evals_dir=evals_dir,
               work=Path(os.path.realpath(work)), vitest_modules=Path(vm) if vm else None)


def main(argv=None, app: App | None = None) -> int:
    args = build_parser().parse_args(argv)
    app = app or make_app(args)
    try:
        if args.lock:
            try:
                lock = ev.exclusive_lock(app.lock_path)
                lock.__enter__()
            except ev.EvalError:
                raise cb.BenchError("locked") from None
            try:
                cb.sweep_work(app.work)
                return args.fn(app, args)
            finally:
                lock.__exit__(None, None, None)
        return args.fn(app, args)
    except cb.BenchError as e:
        task = e.task or app.current_task
        if e.detail and app.root.is_dir():
            app.records.note(task, e.word, e.detail)
        print(f"split_bench: error: {e.word}" + (f" {task}" if task else ""), file=sys.stderr)
        return 2
    except sa.AnalysisError:
        print("split_bench: error: record_unreadable", file=sys.stderr)
        return 2
    except ev.EvalError as e:
        if app.root.is_dir():
            app.records.note(app.current_task, "harness", str(e))
        print("split_bench: error: harness", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("split_bench: interrupted", file=sys.stderr)
        return 130
    except Exception:  # noqa: BLE001 - the terminal gets a code word only
        task = app.current_task
        try:
            if app.root.is_dir():
                app.records.note(task, "internal", traceback.format_exc())
        except Exception:  # noqa: BLE001
            pass
        print("split_bench: error: internal" + (f" {task}" if task else ""), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
