#!/usr/bin/env python3
"""suite_mutants  --  do a round's test suites catch planted bugs? (check 1 of the deviation "two owner
exceptions and a check of the cheaper test writer" in
evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md)

    python3 evals/probes/suite_mutants.py plan --round recheck-2026-12-16 [--json]     # counts only, no test run
    python3 evals/probes/suite_mutants.py run --round recheck-2026-12-16 [--task CODE] [--jobs N]
    python3 evals/probes/suite_mutants.py report --round recheck-2026-12-16 [--json]

No model is called and no money is spent. `run` can be stopped and started again: every finished test run is kept.

MUTANTS. For each of the round's tasks (code_bench.ROUND_TASKS) the source lines that tasks/<code>/reference adds to
or alters in tasks/<code>/start, test files left out (.py, .ts, .mts, .cts, .js, .mjs, .cjs; not .tsx, .jsx or
.d.ts). One mutant = one small change that lies on those lines only and never inside a comment or a string
literal (template literals, f-strings and regular expressions count as strings, with what is inside their braces):

  compare   == and !=, === and !==, is and is not, in and not in; < <= > >= to the opposite and to the neighbour (< to <=)
  logic     and / or, && / ||
  integer   a decimal integer literal plus one, and minus one (0: plus one only)
  plus      binary + and -, += and -= (not beside a string literal)
  boolean   True / False, true / false
  negate    the condition of an if (an elif too)
  return    a return that gives a value gives none
  delete    a statement of at most DELETE_MAX_LINES lines: a call, an assignment to an existing name or field
            (Python: an attribute, an item or an augmented assignment), raise / throw, continue

MAX_MUTANTS a task at most, picked with the fixed SEED: the operators take turns, and within an operator the files
take turns. A Python mutant that does not compile is skipped in the pick. The mutants of a task are the same on
every run, as long as its trees and this file's operators are the same.

WHAT COUNTS. First the unmutated reference must pass the task's hidden tests, and every fit suite must still pass on
it (else the run stops: reference_fails, suite_not_fit). A mutant counts as a bug only when the hidden tests give
`fail` or `timeout` on it. A mutant that they pass, one that does not load and one with no tests do not count.
A fit suite (fit.json of the round's suites, code_bench.ROUND_SUITES) catches a counted mutant when its result there
is anything but `pass`. check_infra (the runner could not start) is never a result: the run stops (exit 2).
Suites with the same files share their runs.

THE RUNNER is code_bench's: its self-test first (fail closed), then every test run in its own copy, sandboxed, with the
task's time limit. The runs do not share a folder or a process group, and code_bench itself runs them from several
threads, so --jobs (default DEFAULT_JOBS, at most MAX_JOBS) runs that many at a time.

REPORT. A suite's catch share = caught / counted mutants of its task; a cell's score on a task = the mean over its fit
suites; a candidate against the baseline = the mean of those scores over the tasks where both have a fit suite and a
mutant counts. PASS when the candidate's mean is at most POINTS_BELOW points below the baseline's. PENDING while a
run is missing. Tasks left out are listed with the reason.

FILES. Private, never printed: <root>/rounds/<NAME>/mutants.json (the mutants with file and line, the result words).
Nothing is written to evals/results/ and evalkit's lock is not taken: the tool has its own lock (.mutants.lock beside
that file) and its own folder for copies. The terminal shows task codes, cells, fixed words and numbers only.

Exit codes: 0 done (report: complete); 2 an error (one code word); 3 the report is pending; 130 interrupted.
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures as cf
import difflib
import hashlib
import io
import json
import os
import random
import re
import sys
import tempfile
import tokenize
import traceback
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Iterable, Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import code_bench as cb  # noqa: E402

ev = cb.ev

SEED = "recheck-2026-12-16/planted-bugs"
MAX_MUTANTS = 30
DELETE_MAX_LINES = 5
POINTS_BELOW = 10.0
DEFAULT_JOBS, MAX_JOBS = 2, 4
BASELINE = "opus-5-5@high"
CANDIDATES = tuple(c for c in cb.ROUND_T_CELLS if c != BASELINE)
OPERATORS = ("compare", "logic", "integer", "plus", "boolean", "negate", "return", "delete")
BUG_WORDS = frozenset({"fail", "timeout"})          # the hidden tests' words that make a mutant count
PY_ENDINGS = (".py",)
JS_ENDINGS = (".ts", ".mts", ".cts", ".js", ".mjs", ".cjs")
PASS, FAIL, PENDING, NOT_MEASURED = "PASS", "FAIL", "PENDING", "not measured"
EPS = 1e-9

FLIP = {"==": ("!=",), "!=": ("==",), "===": ("!==",), "!==": ("===",),
        "<": (">=", "<="), "<=": (">", "<"), ">": ("<=", ">="), ">=": ("<", ">")}
PLUS = {"+": "-", "-": "+", "+=": "-=", "-=": "+="}
INT_RE = re.compile(r"^(?:0|[1-9][0-9]*)$")


@dataclass(frozen=True)
class Mutant:
    """One change: `edits` are (start, end, text) character offsets into the reference's file."""
    file: str
    op: str
    line: int
    edits: tuple

    def apply(self, text: str) -> str:
        for start, end, new in sorted(self.edits, reverse=True):
            text = text[:start] + new + text[end:]
        return text

    def ident(self, text: str) -> str:
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return hashlib.sha256(json.dumps([self.file, self.edits, sha]).encode("utf-8")).hexdigest()[:16]


# -- the changed lines ------------------------------------------------------------------------------

def changed_lines(before: str, after: str) -> set[int]:
    """The 1-based lines of `after` that are new or altered against `before`."""
    sm = difflib.SequenceMatcher(None, before.split("\n"), after.split("\n"), autojunk=False)
    return {n + 1 for tag, _, _, b1, b2 in sm.get_opcodes() if tag in ("insert", "replace") for n in range(b1, b2)}


class _Source:
    """A file's text with line offsets, and the collector of its mutants (changed lines only)."""

    def __init__(self, rel: str, text: str, lines: set[int]):
        self.rel, self.text, self.lines = rel, text, lines
        self.starts = [0]
        for line in text.split("\n"):
            self.starts.append(self.starts[-1] + len(line) + 1)
        self.out: dict = {}

    def at(self, line: int, col: int) -> int:
        return self.starts[line - 1] + col

    def at_byte(self, line: int, col: int) -> int:             # ast counts columns in UTF-8 bytes
        row = self.text[self.starts[line - 1]:self.starts[line] - 1]
        return self.starts[line - 1] + len(row.encode("utf-8")[:col].decode("utf-8"))

    def add(self, op: str, first: int, last: int, *edits) -> None:
        """Keep the mutant when every line from `first` to `last` is a changed one."""
        if all(n in self.lines for n in range(first, last + 1)):
            m = Mutant(self.rel, op, first, tuple(edits))
            self.out.setdefault(m.edits, m)

    def integer(self, literal: str, line: int, start: int, end: int) -> None:
        if INT_RE.match(literal):
            n = int(literal)
            self.add("integer", line, line, (start, end, str(n + 1)))
            if n > 0:
                self.add("integer", line, line, (start, end, str(n - 1)))


# -- Python -----------------------------------------------------------------------------------------

_PY_SKIP = (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)
_PY_KEYWORDS_BEFORE_VALUE = frozenset({"return", "and", "or", "not", "in", "is", "if", "elif", "else", "while", "yield",
                                       "lambda", "print", "assert", "await", "raise", "del", "for", "from"})


def _py_tokens(text: str) -> list:
    """The code tokens; an f-string becomes one STRING token with everything inside it."""
    out, depth, first = [], 0, None
    f_start, f_end = getattr(tokenize, "FSTRING_START", None), getattr(tokenize, "FSTRING_END", None)
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if f_start is not None and t.type == f_start:
            depth += 1
            first = first or t
        elif f_end is not None and t.type == f_end:
            depth -= 1
            if not depth:
                out.append(tokenize.TokenInfo(tokenize.STRING, "", first.start, t.end, t.line))
                first = None
        elif not depth and t.type not in _PY_SKIP:
            out.append(t)
    return out


def python_mutants(rel: str, text: str, lines: set[int]) -> list[Mutant]:
    src = _Source(rel, text, lines)
    toks = _py_tokens(text)
    for_targets = set()                                         # the `in` of `for x in ...` is no comparison
    depth, open_for = 0, []
    for i, t in enumerate(toks):
        if t.string in ("(", "[", "{") and t.type == tokenize.OP:
            depth += 1
        elif t.string in (")", "]", "}") and t.type == tokenize.OP:
            depth -= 1
        elif t.type == tokenize.NAME and t.string == "for":
            open_for.append(depth)
        elif t.type == tokenize.NAME and t.string == "in" and open_for and open_for[-1] == depth:
            open_for.pop()
            for_targets.add(i)
    for i, t in enumerate(toks):
        prev, nxt = (toks[i - 1] if i else None), (toks[i + 1] if i + 1 < len(toks) else None)
        line, start, end = t.start[0], src.at(*t.start), src.at(*t.end)
        if t.type == tokenize.OP and t.string in FLIP:
            for new in FLIP[t.string]:
                src.add("compare", line, line, (start, end, new))
        elif t.type == tokenize.OP and t.string in PLUS and prev and nxt:
            value = (prev.type in (tokenize.NUMBER, tokenize.NAME) and prev.string not in _PY_KEYWORDS_BEFORE_VALUE) \
                or prev.string in (")", "]", "}")
            if value and tokenize.STRING not in (prev.type, nxt.type):
                src.add("plus", line, line, (start, end, PLUS[t.string]))
        elif t.type == tokenize.NUMBER:
            src.integer(t.string, line, start, end)
        elif t.type == tokenize.NAME:
            if t.string in ("and", "or"):
                src.add("logic", line, line, (start, end, "or" if t.string == "and" else "and"))
            elif t.string in ("True", "False"):
                src.add("boolean", line, line, (start, end, "False" if t.string == "True" else "True"))
            elif t.string == "is":
                if nxt and nxt.string == "not":
                    src.add("compare", line, nxt.end[0], (start, src.at(*nxt.end), "is"))
                else:
                    src.add("compare", line, line, (start, end, "is not"))
            elif t.string == "in" and i not in for_targets:
                if prev and prev.string == "not":
                    src.add("compare", prev.start[0], line, (src.at(*prev.start), end, "in"))
                else:
                    src.add("compare", line, line, (start, end, "not in"))
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.stmt):
            continue
        a, b = src.at_byte(node.lineno, node.col_offset), src.at_byte(node.end_lineno, node.end_col_offset)
        if isinstance(node, ast.If):
            t = node.test
            src.add("negate", node.lineno, t.end_lineno,
                    (src.at_byte(t.lineno, t.col_offset), src.at_byte(t.lineno, t.col_offset), "not ("),
                    (src.at_byte(t.end_lineno, t.end_col_offset), src.at_byte(t.end_lineno, t.end_col_offset), ")"))
        elif isinstance(node, ast.Return) and node.value is not None:
            if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                src.add("return", node.lineno, node.end_lineno, (a, b, "return"))
        elif _py_deletable(node) and node.end_lineno - node.lineno < DELETE_MAX_LINES:
            src.add("delete", node.lineno, node.end_lineno, (a, b, "pass"))
    return list(src.out.values())


def _py_deletable(node: ast.stmt) -> bool:
    if isinstance(node, ast.Expr):
        v = node.value.value if isinstance(node.value, ast.Await) else node.value
        return isinstance(v, ast.Call)
    if isinstance(node, ast.Assign):
        return all(isinstance(t, (ast.Attribute, ast.Subscript)) for t in node.targets)
    return isinstance(node, (ast.AugAssign, ast.Raise, ast.Continue))


def python_compiles(text: str) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(text, "<mutant>", "exec", dont_inherit=True)
        return True
    except (SyntaxError, ValueError):
        return False


# -- TypeScript and JavaScript ----------------------------------------------------------------------

@dataclass(frozen=True)
class Tok:
    kind: str              # id, num, str (also a template literal or a regular expression), punct
    text: str
    start: int
    end: int
    line: int              # of its first character
    last: int              # of its last character
    newline: bool          # a line break stands before it


_JS_PUNCT = sorted((">>>=", "...", "===", "!==", "**=", "<<=", ">>=", ">>>", "&&=", "||=", "??=", "=>", "==", "!=", "<=",
                    ">=", "&&", "||", "??", "?.", "++", "--", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<",
                    ">>", "**"), key=len, reverse=True)
_JS_ID = re.compile(r"[#A-Za-z_$\u0080-\uffff][\w$\u0080-\uffff]*")
_JS_NUM = re.compile(r"0[xXoObB][\da-fA-F_]+n?|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?n?")
_JS_REGEX = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[A-Za-z]*")
_JS_OPERATOR_WORDS = frozenset({"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do",
                                "else", "yield", "await", "extends", "as", "satisfies"})
_JS_NO_STATEMENT = frozenset({
    "const", "let", "var", "if", "for", "while", "do", "switch", "return", "function", "class", "import", "export", "type",
    "interface", "enum", "declare", "namespace", "module", "case", "default", "else", "try", "catch", "finally", "async",
    "abstract", "public", "private", "protected", "readonly", "static", "get", "set", "new", "super", "break", "typeof",
    "delete", "void", "yield", "debugger"})
_JS_ASSIGN = frozenset({"=", "+=", "-=", "*=", "/=", "%=", "&&=", "||=", "??=", "|=", "&=", "^=", "<<=", ">>="})
_JS_OPEN, _JS_CLOSE = frozenset("([{"), frozenset(")]}")


def _js_template_end(text: str, i: int) -> int:
    """The offset after a template literal that starts at i, with the code inside its ${ }."""
    i += 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == "`":
            return i + 1
        elif text.startswith("${", i):
            depth, i = 1, i + 2
            while i < len(text) and depth:
                if text[i] == "`":
                    i = _js_template_end(text, i)
                    continue
                if text[i] in "'\"":
                    i = _js_string_end(text, i)
                    continue
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
        else:
            i += 1
    return len(text)


def _js_string_end(text: str, i: int) -> int:
    quote, i = text[i], i + 1
    while i < len(text) and text[i] not in (quote, "\n"):
        i += 2 if text[i] == "\\" else 1
    return min(i + 1, len(text))


def js_tokens(text: str) -> list[Tok]:
    out: list[Tok] = []
    i, line, newline = 0, 1, False
    while i < len(text):
        c = text[i]
        if c.isspace():
            newline, line = newline or c == "\n", line + (c == "\n")
            i += 1
            continue
        if text.startswith("//", i) or (i == 0 and text.startswith("#!")):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = len(text) if end < 0 else end + 2
            breaks = text.count("\n", i, end)
            newline, line, i = newline or breaks > 0, line + breaks, end
            continue
        prev = out[-1] if out else None
        value_before = prev is not None and (prev.text in (")", "]", "}") or prev.kind in ("num", "str")
                                             or (prev.kind == "id" and prev.text not in _JS_OPERATOR_WORDS))
        m = None
        if c in "'\"":
            kind, end = "str", _js_string_end(text, i)
        elif c == "`":
            kind, end = "str", _js_template_end(text, i)
        elif c == "/" and not value_before and (m := _JS_REGEX.match(text, i)):
            kind, end = "str", m.end()
        elif (c.isdigit() or (c == "." and text[i + 1:i + 2].isdigit())) and (m := _JS_NUM.match(text, i)):
            kind, end = "num", m.end()
        elif m := _JS_ID.match(text, i):
            kind, end = "id", m.end()
        else:
            kind, end = "punct", i + len(next((p for p in _JS_PUNCT if text.startswith(p, i)), c))
        breaks = text.count("\n", i, end)
        out.append(Tok(kind, text[i:end], i, end, line, line + breaks, newline))
        line, i, newline = line + breaks, end, False
    return out


def _js_ends(t: Tok) -> bool:
    """A statement may end after this token."""
    return t.kind in ("num", "str") or t.text in (")", "]", "}", "++", "--") \
        or (t.kind == "id" and t.text not in _JS_OPERATOR_WORDS)


def _js_end(toks: Sequence[Tok], i: int) -> tuple[int, bool]:
    """(index of the last token of the statement or expression that starts at i, a `;` follows it)."""
    depth = 0
    for j in range(i, len(toks)):
        t = toks[j]
        if not depth and j > i:
            goes_on = (t.kind == "punct" and t.text not in ("{", "}", "++", "--", ";", "@")) \
                or t.text in ("instanceof", "in", "as", "satisfies")
            if t.newline and _js_ends(toks[j - 1]) and not goes_on:
                return j - 1, False
        if not depth and (t.text == ";" or t.text in _JS_CLOSE and t.kind == "punct"):
            return j - 1, t.text == ";"
        if t.kind == "punct":
            depth += (t.text in _JS_OPEN) - (t.text in _JS_CLOSE)
    return len(toks) - 1, False


def _js_deletable(toks: Sequence[Tok], i: int, end: int) -> bool:
    """The tokens i..end are one simple statement: a call, an assignment, throw or continue."""
    if toks[i].text in ("throw", "continue"):
        return True
    depth, assigned, top = 0, False, []
    for t in toks[i:end + 1]:
        if t.kind == "punct" and t.text in _JS_CLOSE:
            depth -= 1
        if not depth:
            top.append(t)
            if t.kind == "punct" and (t.text in (",", ":", "?") or t.text == "{" and not assigned):
                return False
            assigned = assigned or (t.kind == "punct" and t.text in _JS_ASSIGN)
        if t.kind == "punct" and t.text in _JS_OPEN:
            depth += 1
    return assigned or (len(top) > 1 and top[-1].text == ")")


def js_mutants(rel: str, text: str, lines: set[int]) -> list[Mutant]:
    src = _Source(rel, text, lines)
    toks = js_tokens(text)
    for i, t in enumerate(toks):
        prev, nxt = (toks[i - 1] if i else None), (toks[i + 1] if i + 1 < len(toks) else None)
        dotted = prev is not None and prev.text in (".", "?.")
        if t.kind == "punct" and t.text in FLIP:
            spaced = text[t.start - 1:t.start].isspace() and text[t.end:t.end + 1].isspace()
            if t.text in ("==", "!=", "===", "!==") or spaced:        # List<T> is no comparison
                for new in FLIP[t.text]:
                    src.add("compare", t.line, t.line, (t.start, t.end, new))
        elif t.kind == "punct" and t.text in ("&&", "||"):
            src.add("logic", t.line, t.line, (t.start, t.end, "||" if t.text == "&&" else "&&"))
        elif t.kind == "punct" and t.text in PLUS and prev and nxt:
            value = prev.text in (")", "]") or prev.kind == "num" \
                or (prev.kind == "id" and prev.text not in _JS_OPERATOR_WORDS)
            if value and nxt.kind != "str":
                src.add("plus", t.line, t.line, (t.start, t.end, PLUS[t.text]))
        elif t.kind == "num":
            src.integer(t.text, t.line, t.start, t.end)
        elif t.kind == "id" and not dotted:
            key = prev is not None and prev.text in ("{", ",") and nxt is not None and nxt.text == ":"
            if t.text in ("true", "false") and not key:
                src.add("boolean", t.line, t.line, (t.start, t.end, "false" if t.text == "true" else "true"))
            elif t.text == "if" and nxt and nxt.text == "(":
                close, _ = _js_end(toks, i + 2)
                if close + 1 < len(toks) and close > i + 1:
                    src.add("negate", t.line, toks[close].last, (toks[i + 2].start, toks[i + 2].start, "!("),
                            (toks[close].end, toks[close].end, ")"))
            elif t.text == "return" and nxt and not nxt.newline and nxt.text not in (";", "}", ":"):
                end, _ = _js_end(toks, i + 1)
                if end > i and not (end == i + 1 and nxt.text == "undefined"):
                    src.add("return", t.line, toks[end].last, (t.end, toks[end].end, ""))
            elif t.text not in _JS_NO_STATEMENT and (
                    prev is None or prev.kind == "punct" and prev.text in (";", "{", "}") or t.newline and _js_ends(prev)):
                end, semicolon = _js_end(toks, i)
                if _js_deletable(toks, i, end) and toks[end].last - t.line < DELETE_MAX_LINES:
                    src.add("delete", t.line, toks[end].last, (t.start, toks[end].end, "" if semicolon else ";"))
    return list(src.out.values())


# -- a task's mutants -------------------------------------------------------------------------------

def source_changes(task: "cb.Task", start: Path, reference: Path) -> dict:
    """{rel: (text of the reference's file, changed lines)} of the code files the change added or altered, test
    files left out."""
    out = {}
    for rel in sorted(cb.overlay_of(reference, start).files):
        if not rel.endswith(PY_ENDINGS + JS_ENDINGS) or re.search(r"\.d\.[cm]?ts$", rel) \
                or cb.matches_patterns(rel, task.test_patterns):
            continue
        text = (reference / rel).read_bytes().decode("utf-8")
        before = (start / rel).read_bytes().decode("utf-8", "replace") if (start / rel).is_file() else ""
        lines = changed_lines(before, text) if before else set(range(1, text.count("\n") + 2))
        out[rel] = (text, lines)
    return out


def candidates(changes: dict) -> list[Mutant]:
    out = []
    for rel, (text, lines) in changes.items():
        out += (python_mutants if rel.endswith(PY_ENDINGS) else js_mutants)(rel, text, lines)
    return out


def pick(found: Iterable[Mutant], changes: dict, code: str, limit: int = MAX_MUTANTS) -> list[Mutant]:
    """At most `limit` mutants, the same ones every time: the operators take turns, within an operator the files
    take turns, and the order inside a file is shuffled with SEED and the task's code. A Python mutant that does not
    compile is passed over."""
    rng = random.Random(f"{SEED}/{code}")
    queues: dict = {}
    for m in sorted(found, key=lambda m: (m.file, m.edits)):
        queues.setdefault(m.op, {}).setdefault(m.file, []).append(m)
    for files in queues.values():
        for q in files.values():
            rng.shuffle(q)
    turns = {op: rng.sample(sorted(files), len(files)) for op, files in sorted(queues.items())}
    out: list[Mutant] = []
    while turns and len(out) < limit:
        for op in [o for o in OPERATORS if o in turns]:
            while turns[op]:
                rel = turns[op].pop(0)
                m = queues[op][rel].pop()
                if queues[op][rel]:
                    turns[op].append(rel)                 # this file waits until the others had their turn
                if not rel.endswith(PY_ENDINGS) or python_compiles(m.apply(changes[rel][0])):
                    out.append(m)
                    break
            if not turns[op]:
                del turns[op]
            if len(out) >= limit:
                break
    return out


# -- the private store ------------------------------------------------------------------------------

def state_path(root: Path, round_name: str) -> Path:
    return Path(root) / "rounds" / round_name / "mutants.json"


def read_state(root: Path, round_name: str) -> dict:
    s = cb.read_json_or(state_path(root, round_name))
    return s if isinstance(s, dict) and isinstance(s.get("tasks"), dict) else {"version": 1, "seed": SEED, "tasks": {}}


def trees_hash(*trees: Path) -> str:
    h = hashlib.sha256()
    for tree in trees:
        files, links = cb.tree_index(tree)
        h.update(json.dumps([sorted(files.items()), sorted(links.items())]).encode("utf-8"))
    return h.hexdigest()


def fit_suites(root: Path, code: str, round_name: str) -> tuple[dict, int]:
    """({(cell, run): hash of the suite's files} of the round's fit suites, the number not scored yet)."""
    out, unscored = {}, 0
    for c, r in cb.ROUND_SUITES:
        f = cb.read_json_or(cb.suite_dir(root, code, c, r, round_name) / "fit.json")
        if f is None:
            unscored += 1
        elif f.get("fit"):
            files = cb.suite_files_of(root, code, c, r, round_name)
            out[(c, r)] = cb.overlay_hash({rel: cb.file_sha(p) for rel, p in files.items()}, ())
    return out, unscored


def counted(entry: dict) -> list[str]:
    return [m["id"] for m in entry.get("mutants") or [] if (entry.get("hidden") or {}).get(m["id"]) in BUG_WORDS]


# -- run --------------------------------------------------------------------------------------------

class MutantError(cb.BenchError):
    """reference_fails, suite_not_fit, jobs_invalid."""


def in_parallel(jobs: int, work: Callable, items: Sequence, done: Callable) -> None:
    """work(item) in `jobs` threads; done(item, result) in this thread as each one ends, so a finished result is
    kept whatever happens next. The first error cancels what has not started and is raised."""
    ex = cf.ThreadPoolExecutor(max_workers=jobs)
    try:
        futures = {ex.submit(work, x): x for x in items}
        error = None
        for f in cf.as_completed(futures):
            if f.cancelled():
                continue
            if f.exception() is not None:
                if error is None:
                    error = f.exception()
                    for g in futures:
                        g.cancel()
                continue
            done(futures[f], f.result())
        if error is not None:
            raise error
    finally:
        ex.shutdown(wait=True, cancel_futures=True)


def run_task(st: "cb.Steps", task: "cb.Task", state: dict, jobs: int) -> str:
    app, code = st.app, task.code
    start, reference, hidden_dir = (st.tdir(task) / p for p in ("start", "reference", "hidden"))
    hidden = cb._hidden_overlay(hidden_dir)
    basis = trees_hash(start, reference, hidden_dir)
    changes = source_changes(task, start, reference)
    found = candidates(changes)
    mutants = {m.ident(changes[m.file][0]): m for m in pick(found, changes, code)}
    entry = state["tasks"].get(code)
    if not entry or entry.get("basis") != basis:                # the task's trees changed: nothing stored holds
        entry = state["tasks"][code] = {"basis": basis, "reference": None, "control": {}, "hidden": {}, "pairs": {}}
    entry["candidates"] = len(found)
    entry["mutants"] = [{"id": k, "file": m.file, "line": m.line, "op": m.op, "edits": m.edits}
                        for k, m in mutants.items()]

    def save():
        ev.write_json_atomic(state_path(app.root, app.round), state)

    def overlay(mid):
        m = mutants[mid]
        return {m.file: m.apply(changes[m.file][0]).encode("utf-8")}

    def hidden_run(files):
        return cb.no_infra(cb.run_on_copy(app.work, task, reference, files, task.run_files, st.limit(task),
                                          tools=app.tools, layers=[hidden]), code)

    save()
    if entry["reference"] != "pass":
        entry["reference"] = hidden_run({}).result
        save()
        if entry["reference"] != "pass":
            raise MutantError("reference_fails", code)
    fits, unscored = fit_suites(app.root, code, app.round)
    if unscored:
        cb.say(f"{code}: {unscored} suites wait for code_bench fix-suites --round {app.round}")
    suites = {h: cb.suite_files_of(app.root, code, c, r, app.round) for (c, r), h in fits.items()}

    def suite_run(h, files):
        return cb.no_infra(st.suite_check(task, reference, suites[h], overlay=files), code)

    def keep(table, key):
        def done(item, res):
            entry[table][key(item)] = res.result
            save()
        return done

    in_parallel(jobs, lambda h: suite_run(h, {}), [h for h in suites if entry["control"].get(h) != "pass"],
                keep("control", lambda h: h))
    if any(entry["control"][h] != "pass" for h in suites):
        raise MutantError("suite_not_fit", code)
    in_parallel(jobs, lambda mid: hidden_run(overlay(mid)), [m for m in mutants if m not in entry["hidden"]],
                keep("hidden", lambda mid: mid))
    bugs = counted(entry)
    todo = [(mid, h) for mid in bugs for h in suites if f"{mid}|{h}" not in entry["pairs"]]
    in_parallel(jobs, lambda x: suite_run(x[1], overlay(x[0])), todo, keep("pairs", "|".join))
    return (f"{code}: {len(mutants)} mutants of {len(found)} possible, {len(bugs)} count; "
            f"{len(suites)} different fit suites, {len(todo)} suite runs made, {len(bugs) * len(suites) - len(todo)} "
            "stored before")


def cmd_run(app: "cb.App", args) -> int:
    if not 1 <= args.jobs <= MAX_JOBS:
        raise MutantError("jobs_invalid")
    tasks = cb._scope(app, args)
    path = state_path(app.root, app.round)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock = ev.exclusive_lock(path.parent / ".mutants.lock")
        lock.__enter__()
    except ev.EvalError:
        raise cb.BenchError("locked") from None
    try:
        cb.sweep_work(app.work)
        cb._vitest_modules_from_tasks(app, tasks)
        rep = cb.require_selftest(app, need_vitest=any(t.runner == "vitest" for t in tasks))
        cb.say(f"selftest: {cb.selftest_words(rep)}: ok")
        st = cb.Steps(app, None, None, tasks)
        state = read_state(app.root, app.round)
        for t in tasks:
            app.current_task = t.code
            cb.say(run_task(st, t, state, args.jobs))
            app.current_task = None
    finally:
        lock.__exit__(None, None, None)
    cb.say("run: done")
    return 0


# -- plan and report ----------------------------------------------------------------------------------

def mean(values: Sequence[float]):
    return sum(values) / len(values) if values else None


def cmd_plan(app: "cb.App", args) -> int:
    """Counts per task and the test runs still to make at most (as if every mutant counted); runs nothing."""
    state, out = read_state(app.root, app.round), {}
    for t in cb._scope(app, args):
        tdir = cb.task_dir(app.root, t.code)
        changes = source_changes(t, tdir / "start", tdir / "reference")
        found = candidates(changes)
        picked = pick(found, changes, t.code)
        ids = [m.ident(changes[m.file][0]) for m in picked]
        suites = set(fit_suites(app.root, t.code, app.round)[0].values())
        entry = state["tasks"].get(t.code) or {}
        hidden, pairs = entry.get("hidden") or {}, entry.get("pairs") or {}
        left = [i for i in ids if i not in hidden]
        runs = len(left) + sum(1 for i in ids if i in left or hidden[i] in BUG_WORDS
                               for h in suites if f"{i}|{h}" not in pairs)
        out[t.code] = {"files": len(changes), "candidates": len(found), "picked": len(picked),
                       "operators": dict(Counter(m.op for m in picked)), "suites": len(suites), "runs_at_most": runs}
    if args.json:
        cb.say(json.dumps(out))
        return 0
    for code, r in out.items():
        ops = ", ".join(f"{o} {r['operators'][o]}" for o in OPERATORS if o in r["operators"])
        cb.say(f"{code}: {r['candidates']} possible mutants in {r['files']} files, {r['picked']} picked ({ops}); "
               f"{r['suites']} different fit suites, at most {r['runs_at_most']} test runs to make")
    return 0


def report_of(root: Path, round_name: str, codes: Sequence[str]) -> dict:
    """The report from the stored words alone (no test run)."""
    state, tasks, cells = read_state(root, round_name), {}, {c: {} for c in cb.ROUND_T_CELLS}
    for code in codes:
        entry = state["tasks"].get(code) or {}
        fits, unscored = fit_suites(root, code, round_name)
        mutants = [m["id"] for m in entry.get("mutants") or []]
        hidden, pairs, bugs = entry.get("hidden") or {}, entry.get("pairs") or {}, counted(entry)
        missing = not entry or unscored or any(m not in hidden for m in mutants) \
            or any(f"{m}|{h}" not in pairs for m in bugs for h in fits.values())
        words = Counter(hidden[m] for m in mutants if m in hidden)
        tasks[code] = {"mutants": len(mutants), "counted": len(bugs), "hidden": dict(sorted(words.items())),
                       "pending": bool(missing)}
        for cell in cb.ROUND_T_CELLS:
            mine = [h for (c, _), h in fits.items() if c == cell]
            shares = [sum(pairs[f"{m}|{h}"] != "pass" for m in bugs) / len(bugs) for h in mine] \
                if bugs and not missing else []
            cells[cell][code] = {"fit": len(mine), "catch": mean(shares)}
    pending, verdicts = [c for c in codes if tasks[c]["pending"]], {}
    for cand in CANDIDATES:
        left_out, shared = {}, []
        for code in codes:
            lacks = [c for c in (cand, BASELINE) if not cells[c][code]["fit"]]
            if tasks[code]["pending"]:
                continue
            if lacks:
                left_out[code] = "no fit suite of " + " and ".join(lacks)
            elif not tasks[code]["counted"]:
                left_out[code] = "no mutant counts"
            else:
                shared.append(code)
        a, b = (mean([cells[c][code]["catch"] for code in shared]) for c in (cand, BASELINE))
        points = None if a is None else 100 * (a - b)
        verdicts[cand] = {"tasks": shared, "score": a, "baseline_score": b, "points": points, "left_out": left_out,
                          "verdict": PENDING if pending else NOT_MEASURED if points is None
                          else PASS if points >= -POINTS_BELOW - EPS else FAIL}
    return {"round": round_name, "tasks": tasks, "cells": cells, "verdicts": verdicts, "pending": pending}


def pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def render(rep: dict) -> str:
    out = [f"planted bugs, round {rep['round']}: " + ("PENDING " + ", ".join(rep["pending"]) if rep["pending"] else "complete"),
           "", "Mutants (a mutant counts when the hidden tests fail or time out on it):"]
    for code, t in rep["tasks"].items():
        words = ", ".join(f"{w} {n}" for w, n in t["hidden"].items())
        out.append(f"  {code}: {t['mutants']} made, {t['counted']} count" + (f" (hidden tests: {words})" if words else ""))
    out += ["", "Caught, mean over the fit suites (number of fit suites):"]
    cells = list(rep["cells"])
    rows = [["task", *cells]] + [[code] + [f"{pct(rep['cells'][c][code]['catch'])} ({rep['cells'][c][code]['fit']})"
                                           for c in cells] for code in rep["tasks"]]
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    out += ["  " + "  ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip() for r in rows]
    out.append("")
    for c, v in rep["verdicts"].items():
        diff = "no shared task" if v["points"] is None else \
            f"{pct(v['score'])} against {pct(v['baseline_score'])}, {v['points']:+.1f} points over {len(v['tasks'])} tasks"
        out.append(f"{c} against {BASELINE}: {v['verdict']} ({diff}; bound -{POINTS_BELOW:g})")
        out += [f"  left out {code}: {why}" for code, why in v["left_out"].items()]
    return "\n".join(out)


def cmd_report(app: "cb.App", args) -> int:
    rep = report_of(app.root, app.round, [t.code for t in cb.load_tasks(app.root) if t.code in cb.ROUND_TASKS])
    cb.say(json.dumps(rep) if args.json else render(rep))
    return 3 if rep["pending"] else 0


# -- the command line ---------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="suite_mutants", description=__doc__.split("\n\n")[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--round", required=True, help="the code_bench round, e.g. recheck-2026-12-16")
    common.add_argument("--root", help="private folder (default <evals>/private/code)")
    common.add_argument("--work", help="scratch copies (default a folder in the system temp directory)")
    common.add_argument("--vitest-modules", help="a node_modules folder with vitest, for the vitest canary")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, help_ in (("plan", cmd_plan, "count the mutants and the test runs; runs nothing"),
                            ("run", cmd_run, "make the mutants and run the hidden tests and the fit suites on them"),
                            ("report", cmd_report, "catch shares per cell and task, and each candidate's verdict")):
        sp = sub.add_parser(name, parents=[common], help=help_, description=help_)
        sp.set_defaults(fn=fn)
        if name != "report":
            sp.add_argument("--task")
        if name == "run":
            sp.add_argument("--jobs", type=int, default=DEFAULT_JOBS,
                            help=f"test runs at a time, 1 to {MAX_JOBS} (default {DEFAULT_JOBS})")
        else:
            sp.add_argument("--json", action="store_true")
    return p


def make_app(args) -> "cb.App":
    """code_bench's app with this tool's own folder for copies (code_bench sweeps its own at every start)."""
    work = args.work or Path(tempfile.gettempdir()) / f"suite_mutants-work-{os.getuid()}" / args.round
    app = cb.make_app(SimpleNamespace(root=args.root, results=None, evals_dir=None, work=str(work),
                                      vitest_modules=args.vitest_modules))
    app.round = app.records.round = args.round
    return app


def main(argv=None, app: "cb.App | None" = None) -> int:
    args = build_parser().parse_args(argv)
    if not cb.ROUND_RE.match(args.round):
        print("suite_mutants: error: round_invalid", file=sys.stderr)
        return 2
    app = app or make_app(args)
    try:
        return args.fn(app, args)
    except cb.BenchError as e:
        word, task, detail = e.word, e.task or app.current_task, e.detail
    except KeyboardInterrupt:
        print("suite_mutants: interrupted; finished test runs are kept", file=sys.stderr)
        return 130
    except Exception:  # noqa: BLE001 - the terminal gets a code word only
        word, task, detail = "internal", app.current_task, traceback.format_exc()
    if detail and app.root.is_dir():
        app.records.note(task, word, detail)
    print(f"suite_mutants: error: {word}" + (f" {task}" if task else ""), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
