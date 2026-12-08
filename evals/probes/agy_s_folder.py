#!/usr/bin/env python3
"""agy_s_folder  --  part S's run folder: the frozen harness scaffold, one git folder per unit, and what is kept
after the run (no model call).

A run folder (one per unit, under the guarded folder private/work-guarded/<run id>) is:
- the task's start/ tree (code_bench's installed private/code/tasks/<code>/start);
- the scaffold: TDD.md, BDD.md, an empty features/ (features/.gitkeep), scripts/quality/ with the harness
  templates (SCAFFOLD_TEMPLATES), and specs/.gitkeep (TLA+ task) or proofs/ with lean-toolchain, lakefile.lean
  and Proofs.lean (Lean task). The scaffold is built once by `setup` from the tdd-bdd-harness templates into
  private/s/scaffold/{common,tla,lean}/ with private/s/scaffold/scaffold.json {"sha256": ...}; never by a model;
- .tdd-bdd-harness/agy.json: {"test_file_command": ..., "locked_tests": [...]} (locked_tests only for P, O:spec);
- git: commit 1 = start + scaffold + agy.json, by BENCH_IDENTITY; for P and O:spec, commit 2 = the S set.

After the run: the whole tree (without .agents and node_modules) to private/s/runs/<run id>/final/, and an S
unit's S set (its new or changed files under SPEC_DIRS) to private/s/specs/<task label>/<slug(S cell)>/
(private/s/specs-short/... for a short unit).
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import evalkit as ev  # noqa: E402

SCAFFOLD_TEMPLATES = ("formal_stamp.py", "build_coverage_matrix.py", "apply_backed_by.py",
                      "test_catalogue_integrity.py")
SPEC_DIRS = ("features", "specs", "proofs")
LEAN_TOOLCHAIN = "leanprover/lean4:v4.36.0"
BENCH_IDENTITY = ("agy-s bench", "bench@agy-s.invalid")
ONE_FILE_COMMANDS = {"node-test": "node --test {files}",
                     "vitest": "npx vitest run --maxWorkers=2 {files}"}
HARNESS_CONFIG = Path(".tdd-bdd-harness") / "agy.json"
NOT_KEPT = (".agents", "node_modules")
DEFAULT_TEMPLATES = (Path.home() / "Desktop" / "impark" / "furkansal" / "projects-and-plugins" /
                     "tdd-bdd-harness-plugin" / "skills" / "tdd-bdd-harness" / "templates")

TDD_TEXT = """# TDD

How tests are written in this repository. BDD.md holds the scenarios the tests back.

## The loop

1. Take a scenario in `features/` tagged `@gap @wip`.
2. Write one test for it, in a test file beside the task's existing tests and named like them. Run that one file
   and see the new test fail because the behaviour is missing (not because of a typo or a missing import).
3. Write the least source code that makes it pass, and run the file again.
4. Tidy the code while the tests stay green.
5. In the scenario, replace `@gap @wip` and the line `# Backed by: @gap` with `# Backed by: <test file>::<test name>`.

## Rules

- A test that already passes on the old code proves nothing: see it fail first.
- Never change a test to make the code pass; change the code.
- The files under `locked_tests` in `.tdd-bdd-harness/agy.json` are locked: do not change them.
- Tests stay off the network and away from real services: replace a service at its seam with a stub.
- `scripts/quality/` belongs to the harness: run its scripts, do not edit them.

## Commands

| What | Command |
|---|---|
| One test file | the `test_file_command` in `.tdd-bdd-harness/agy.json`, with `{files}` replaced by the file |
| Check every formal rule | `python3 scripts/quality/formal_stamp.py check` |
| Stamp a formal rule, once every mutation fails | `python3 scripts/quality/formal_stamp.py stamp specs/<Name>.tla` (Lean: `proofs/<File>.lean`) |
| The scenario matrix | `python3 scripts/quality/build_coverage_matrix.py` |

## Formal tools

- TLA+: TLC from tla2tools.jar 1.7.4 (`~/.cache/tla/tla2tools.jar`), run by `formal_stamp.py`. A model is
  `specs/<Name>.tla` with `specs/<Name>.cfg` and `specs/<Name>.mutations`, and a `\\* covers:` line naming every
  function and constant the rule depends on (`src/file.ts#name`).
- Lean 4: toolchain `leanprover/lean4:v4.36.0` (`proofs/lean-toolchain`), no Mathlib, built with `lake`
  (`~/.elan/bin/lake`). Theorems live in `proofs/`, with a `-- covers:` line.

## Done when

- every scenario of the change cites a test that passes;
- each `@formal` scenario also cites its model or proof, and `formal_stamp.py check` passes;
- the one-file test command passes for every test file of the change.
"""
BDD_TEXT = """# BDD

Every observable behaviour of this repository is a Gherkin scenario in `features/`, one file per domain.

## Words

Use the brief's own words for the things of the task, and the same words in the scenarios, the tests and the code.

## Scenario format

- English Gherkin keywords, one behaviour per scenario, and a Then that a test can check exactly.
- A new scenario is tagged `@gap @wip`, with the line `# Backed by: @gap` directly above its tags, until a test
  backs it.

## Citations (comment lines directly above the tags)

- `# Backed by: <test file>::<test name>`: the unit test that proves the scenario on the real code.
- `# Model-checked by: specs/<Name>.tla::<Rule>`: a TLA+ rule that TLC checks; the scenario is also tagged `@formal`.
- `# Proved by: proofs/<File>.lean::<theorem>`: a Lean theorem; the scenario is also tagged `@formal`.

A `@formal` scenario keeps its `# Backed by:` line too: the model or proof is about a model of the code, the test is
about the code itself.

## Honesty note

- Unit tests run only through the one-file test command (TDD.md).
- TLA+ models and Lean proofs run only through `scripts/quality/formal_stamp.py`, which also checks that each
  mutation in a `.mutations` file fails, and stamps the rule.
- `scripts/quality/test_catalogue_integrity.py` checks that every citation points at something that exists. It
  does not show that the test proves the scenario.
"""
LAKEFILE_TEXT = """import Lake
open Lake DSL

package proofs

@[default_target]
lean_lib Proofs
"""
PROOFS_TEXT = """-- Proofs for this change. Add the theorems of the formal rule here.
"""
COMMON_TEXTS = {"TDD.md": TDD_TEXT, "BDD.md": BDD_TEXT}
# The checkers' own output (TLC's states/, Lean's .lake/ and lake-manifest.json) stays out of git, and so out
# of every S set.
PART_TEXTS = {"tla": {"specs/.gitkeep": "", "specs/.gitignore": "states/\n"},
              "lean": {"proofs/lean-toolchain": LEAN_TOOLCHAIN + "\n", "proofs/lakefile.lean": LAKEFILE_TEXT,
                       "proofs/Proofs.lean": PROOFS_TEXT, "proofs/.gitignore": ".lake/\nlake-manifest.json\n"}}
FORMALS = tuple(PART_TEXTS)


def scaffold_root(ctx):
    """private/s/scaffold."""
    return ctx.private / "s" / "scaffold"


def quality_dir(ctx):
    """The scaffold's own scripts/quality/ folder: the bench's copy that the guard's stamp runner uses
    (evals/agy/eval_hook.py stamp_outside), outside every run folder."""
    return scaffold_root(ctx) / "common" / "scripts" / "quality"


def _digest(root):
    """sha256 over every scaffold file under `root` (scaffold.json excluded), paths in sorted order."""
    h = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "scaffold.json"):
        h.update(path.relative_to(root).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def _check(ctx):
    """ev.EvalError unless the scaffold on disk is the one scaffold.json names. Returns that sha256."""
    root = scaffold_root(ctx)
    meta = root / "scaffold.json"
    if not meta.is_file():
        raise ev.EvalError(f"no scaffold at {meta}: run setup first")
    expected = json.loads(meta.read_text())["sha256"]
    if _digest(root) != expected:
        raise ev.EvalError(f"the scaffold at {root} changed since setup (sha256 differs)")
    return expected


def build_scaffold(ctx, templates_dir):
    """Build the scaffold once from `templates_dir` (the harness templates folder; TDD.md and BDD.md are written
    from the bench's own fixed TypeScript texts) and return its sha256. When scaffold.json exists, nothing is
    written: the files on disk are checked against it and a difference is an ev.EvalError."""
    root = scaffold_root(ctx)
    if (root / "scaffold.json").is_file():
        return _check(ctx)
    templates_dir = Path(templates_dir)
    for name in SCAFFOLD_TEMPLATES:
        if not (templates_dir / name).is_file():
            raise ev.EvalError(f"harness template missing: {templates_dir / name}")
    files = {("common", "scripts/quality/" + name): (templates_dir / name).read_bytes() for name in SCAFFOLD_TEMPLATES}
    files.update({("common", rel): text.encode() for rel, text in COMMON_TEXTS.items()})
    files[("common", "features/.gitkeep")] = b""
    for formal, texts in PART_TEXTS.items():
        files.update({(formal, rel): text.encode() for rel, text in texts.items()})
    for (part, rel), data in files.items():
        path = root / part / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    digest = _digest(root)
    ev.write_json_atomic(root / "scaffold.json", {"sha256": digest})
    return digest


def scaffold_files(ctx, formal):
    """{relative path: bytes} of the scaffold for a task whose formal rule is "tla" or "lean": common + that
    formal's part. Checks the scaffold against scaffold.json first (ev.EvalError when it changed or is missing)."""
    if formal not in FORMALS:
        raise ev.EvalError(f"unknown formal rule {formal!r}")
    _check(ctx)
    root = scaffold_root(ctx)
    out = {}
    for part in ("common", formal):
        for path in sorted((root / part).rglob("*")):
            if path.is_file():
                out[path.relative_to(root / part).as_posix()] = path.read_bytes()
    return out


def harness_config(runner, locked=()):
    """The .tdd-bdd-harness/agy.json object: test_file_command from ONE_FILE_COMMANDS[runner], and locked_tests
    (sorted) only when `locked` is not empty."""
    config = {"test_file_command": ONE_FILE_COMMANDS[runner]}
    if locked:
        config["locked_tests"] = sorted(locked)
    return config


def _git(wd, *args):
    return subprocess.run(["git", "-C", str(wd), *args], capture_output=True, text=True, check=True).stdout


def _commit(wd, message):
    name, email = BENCH_IDENTITY
    _git(wd, "add", "-A")
    _git(wd, "-c", f"user.name={name}", "-c", f"user.email={email}", "-c", "commit.gpgsign=false",
         "commit", "-q", "--allow-empty", "-m", message)
    return _git(wd, "rev-parse", "HEAD").strip()


def make_run_dir(wd, start_tree, scaffold, runner, s_set=None):
    """Make the run folder `wd` (must not exist): start tree, scaffold ({rel: bytes}), agy.json, `git init`,
    commit 1 by BENCH_IDENTITY; with `s_set` ({rel: bytes}) commit 2 holding it and agy.json's locked_tests naming
    its files. Returns {"base": commit 1's sha, "specs": commit 2's sha or None}."""
    wd = Path(wd)
    if wd.exists():
        raise ev.EvalError(f"run folder {wd} already exists")
    shutil.copytree(start_tree, wd)
    for rel, data in scaffold.items():
        (wd / rel).parent.mkdir(parents=True, exist_ok=True)
        (wd / rel).write_bytes(data)
    config = harness_config(runner, sorted(s_set or ()))
    (wd / HARNESS_CONFIG).parent.mkdir(parents=True, exist_ok=True)
    (wd / HARNESS_CONFIG).write_text(json.dumps(config, indent=2) + "\n")
    _git(wd, "init", "-q")
    base = _commit(wd, "start and scaffold")
    specs = None
    if s_set is not None:
        for rel, data in s_set.items():
            (wd / rel).parent.mkdir(parents=True, exist_ok=True)
            (wd / rel).write_bytes(data)
        specs = _commit(wd, "the S set (locked)")
    return {"base": base, "specs": specs}


STAMP_SUFFIX = ".ok"        # formal_stamp.py's stamp (specs/X.tla.ok): BUILD's output, never part of an S set


def changed_spec_files(wd, base):
    """Sorted relative paths under SPEC_DIRS that are new or changed since commit `base`, committed or not
    (untracked files included); the scaffold's own files count only when changed, and a stamp (*.ok) never does:
    an S unit that stamped would otherwise lock the stamp its P units must rewrite."""
    changed = set(_git(wd, "diff", "--name-only", "--diff-filter=ACMR", base).split())
    changed |= set(_git(wd, "ls-files", "--others", "--exclude-standard").split())
    return sorted(rel for rel in changed if rel.split("/")[0] in SPEC_DIRS and not rel.endswith(STAMP_SUFFIX))


def _feature_text(text):
    """A .feature text without its tag lines (@...) and comment lines (#...)."""
    kept = [line for line in text.splitlines() if not line.strip().startswith(("@", "#"))]
    return "\n".join(kept)


def locked_changed(wd, specs_commit, locked):
    """The locked files whose content differs from commit `specs_commit`. A .feature file is compared without its
    tag lines and comment lines (the citation swap of @gap @wip to # Backed by: is allowed); a deleted file
    counts as changed."""
    wd = Path(wd)
    out = []
    for rel in locked:
        now = wd / rel
        if not now.is_file():
            out.append(rel)
            continue
        old = subprocess.run(["git", "-C", str(wd), "show", f"{specs_commit}:{rel}"], capture_output=True)
        if old.returncode != 0:
            out.append(rel)
            continue
        if rel.endswith(".feature"):
            same = _feature_text(old.stdout.decode()) == _feature_text(now.read_text())
        else:
            same = old.stdout == now.read_bytes()
        if not same:
            out.append(rel)
    return out


def keep_final(ctx, wd, run_id):
    """Copy the whole final tree (.git included; NOT_KEPT left out) to private/s/runs/<run_id>/final/ and return
    that path. An existing copy is replaced."""
    dest = ctx.private / "s" / "runs" / run_id / "final"
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(wd, dest, ignore=shutil.ignore_patterns(*NOT_KEPT), symlinks=True)
    return dest


def _slug(name):
    """A folder-safe form of a cell name: every character outside [A-Za-z0-9._-] becomes "_"."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def s_set_dir(ctx, task_label, s_cell, short=False):
    """private/s/specs/<task_label>/<slug(s_cell)>/, or private/s/specs-short/... for a short unit."""
    top = "specs-short" if short else "specs"
    return ctx.private / "s" / top / task_label / _slug(s_cell)


def keep_s_set(ctx, wd, base, task_label, s_cell, short=False):
    """Copy the run's spec files (changed_spec_files) to s_set_dir and return their sorted relative paths. The folder
    is made even when the run wrote no spec file, so that its P units run on an empty set instead of waiting forever;
    an older copy in that folder is replaced."""
    files = changed_spec_files(wd, base)
    dest = s_set_dir(ctx, task_label, s_cell, short)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for rel in files:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(wd) / rel, dest / rel)
    return files


def load_s_set(ctx, task_label, s_cell, short=False):
    """{relative path: bytes} of a kept S set ({} for a kept empty one), or None when none was kept."""
    dest = s_set_dir(ctx, task_label, s_cell, short)
    if not dest.is_dir():
        return None
    return {p.relative_to(dest).as_posix(): p.read_bytes() for p in sorted(dest.rglob("*")) if p.is_file()}
