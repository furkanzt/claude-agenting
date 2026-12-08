#!/usr/bin/env python3
"""The guard and the log of an Antigravity eval run (probes/agy_bench.py).

agy has no --tools or --system-prompt flag, so an eval run is shaped by a custom agent
(eval-runner.md) and by this hook, both installed one level ABOVE the per-run working
directories (private/work/.agents/), where agy finds them by walking up from the run's cwd.
Nothing is ever written inside a working directory: a scan task counts every file there.

Per event, stdin is agy's camelCase JSON payload. The hook:
- appends one line to <work>/hooklogs/<conversationId>.jsonl (model, cwd, workspace, tool,
  decision), which agy_bench reads to check the run's validity;
- on PreToolUse, decides. The policy of a run is <work>/policy/<cwd basename>.json, written by
  agy_bench before the run: {"tools": [...]}. No policy file means every tool is denied (fail
  closed). An allowed tool is still denied when any path argument resolves outside the run's cwd,
  read_file needs an absolute path inside the cwd, and run_command is allowed only for a read-only
  command allowlist (no redirection, no substitution, no comment, no parent paths, no brace or
  dot-glob the shell could turn into "..", no absolute path outside the cwd, no option that writes
  a file or runs a program).

A policy with "v": 2 (stage 2) is richer. See decide_v2: rules per role (the chat, or a helper told
apart by the model it runs), writes by kind of file, the one-file test command, a git allowlist,
named helper types, a cap on tool calls. For what it allows it answers as the role says: "allow"
(quiet folder, as stage 1) or no opinion (guarded folder), so that agy's own permission check and
the owner's guards still have their say.

Stdout: one JSON object, {"decision": ...} on PreToolUse and {} otherwise; nothing at all for "no
opinion" on PreToolUse, because agy reads {} there as a deny.
"""
import fcntl
import hashlib
import json
import os
import re
import shlex
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))     # .agents may be reached through a link
WORK = os.path.dirname(os.path.dirname(HERE))          # <work>/.agents/evalhook -> <work>

READ_ONLY_COMMANDS = {
    "find", "ls", "grep", "egrep", "fgrep", "wc", "cat", "head", "tail", "sort", "uniq", "cut",
    "tr", "file", "stat", "du", "basename", "dirname", "nl", "comm", "diff", "printf", "echo",
    "true", "pwd", "tree", "md5", "shasum",
}
FIND_ACTIONS_DENIED = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0",
                       "-fprintf", "-fls"}
SEPARATORS = {"|", "||", "&&", ";"}
# "$" covers variables ($HOME) and substitution; a newline is a command separator to sh.
FORBIDDEN_CHARS = (">", "<", "`", "$", "\n", "\r", "(", ")")
# "(" and ")": agy runs run_command through zsh (5.9, measured 2026-11-19), where a glob qualifier
# such as *(e:'cmd':) and the process substitution =(cmd) run programs. Regex alternation in a grep
# pattern is refused too; the model can rephrase, and the refusal is counted.
# Options that make an allowlisted command write a file or run a program. Short: any of these
# letters in a single-dash cluster (sort -ro x). Long: any unambiguous prefix (GNU --out=x).
SHORT_OPTIONS_DENIED = {"sort": "oT", "tree": "oR", "file": "C"}
LONG_OPTIONS_DENIED = {"sort": ("output", "compress-program", "temporary-directory"),
                       "file": ("compile",)}
# uniq's second operand is an output file; these options take a separate argument.
UNIQ_OPTIONS_WITH_ARG = {"-f", "-s", "-w"}
GLOB_CHARS = ("*", "?", "[")


def inside(path, cwd):
    p = os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd, path))
    return p == cwd or p.startswith(cwd + os.sep)


def check_path_arg(value, cwd):
    """None when the string is not a path outside the cwd, else a reason. ".." anywhere, a brace
    and a dot-glob are refused because the shell can build ".." from them after this check."""
    if not isinstance(value, str) or not value:
        return None
    if value.startswith("~") or ".." in value:
        return "parent or home path"
    if "{" in value or "}" in value:
        return "brace expansion"
    if any(part.startswith(".") and any(c in part for c in GLOB_CHARS)
           for part in value.replace("=", "/").split("/")):
        return "dot-glob"
    if value.startswith("/") and not inside(value, cwd):
        return "path outside the working directory"
    if value.startswith("--") and "=" in value:
        return check_path_arg(value.split("=", 1)[1], cwd)
    return None


def check_option(command, tok):
    """None when the option is not one that writes a file or runs a program, else a reason."""
    if tok.startswith("--"):
        name = tok[2:].split("=", 1)[0]
        if name and any(full.startswith(name) for full in LONG_OPTIONS_DENIED.get(command, ())):
            return f"{command} option not allowed: {tok}"
    elif tok.startswith("-") and any(c in tok[1:] for c in SHORT_OPTIONS_DENIED.get(command, "")):
        return f"{command} option not allowed: {tok}"
    return None


def check_command(line, cwd):
    """None when the command line is read-only and stays inside the cwd, else a reason."""
    if any(c in line for c in FORBIDDEN_CHARS):
        return "redirection or substitution"
    if "#" in line:
        return "comment character"
    try:
        lexer = shlex.shlex(line, posix=True, punctuation_chars="|&;")
        lexer.commenters = ""            # sh treats a mid-word "#" as a plain character
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return "unparseable command"
    if not tokens:
        return "empty command"
    expect_command = True
    current = None
    operands, skip_arg, options_ended = 0, False, False
    for tok in tokens:
        if tok in SEPARATORS:
            expect_command = True
            continue
        if all(c in "|&;" for c in tok):
            return f"operator not allowed: {tok}"
        if expect_command:
            if "=" in tok and not tok.startswith("-"):
                return "environment assignment"
            current = os.path.basename(tok)
            if current not in READ_ONLY_COMMANDS:
                return f"command not allowed: {current}"
            expect_command = False
            operands, skip_arg, options_ended = 0, False, False
            continue
        if current == "find" and tok in FIND_ACTIONS_DENIED:
            return f"find action not allowed: {tok}"
        reason = check_path_arg(tok, cwd) or check_option(current, tok)
        if reason:
            return reason
        if current == "uniq":
            if skip_arg:
                skip_arg = False
            elif tok == "--":
                options_ended = True
            elif tok in UNIQ_OPTIONS_WITH_ARG and not options_ended:
                skip_arg = True
            elif options_ended or tok == "-" or not tok.startswith("-"):
                operands += 1
                if operands > 1:
                    return "uniq output file not allowed"
    return None


def decide_v1(tool, args, cwd, allowed):
    """Stage 1's rules: read-only tools inside the working directory."""
    if tool not in allowed:
        return {"decision": "deny", "reason": f"tool {tool} is not available in this task"}
    if tool == "read_file":
        paths = [v for k, v in args.items() if "path" in k.lower()]
        if not paths or not all(isinstance(v, str) and os.path.isabs(v) and inside(v, cwd)
                                for v in paths):
            return {"decision": "deny",
                    "reason": "read_file: needs an absolute path inside the working directory"}
    for key, value in args.items():
        if key == "CommandLine":
            continue
        reason = check_path_arg(value, cwd)
        if reason:
            return {"decision": "deny", "reason": f"{key}: {reason}"}
    if tool == "run_command":
        reason = check_command(str(args.get("CommandLine") or ""), cwd)
        if reason:
            return {"decision": "deny", "reason": f"run_command: {reason}"}
    return {"decision": "allow"}


# -- stage 2: the version 2 policy --------------------------------------------

READ_TOOLS = {"read_file", "view_file", "list_dir", "list_directory", "grep_search", "find_by_name",
              "search_files", "glob"}
WRITE_TOOLS = {"write_file", "edit_file"}
PLAN_TOOLS = {"exit_plan_mode", "enter_plan_mode"}      # a plan or a reason as text, no path (agy 1.5.14)
GIT_COMMANDS = {"status", "diff", "log", "show", "add", "commit"}
# git options, as git parses them: a long option counts under any prefix git would accept ("--fil=x" is --file), and a
# short one anywhere in a cluster ("-aF/x" is -a -F /x) until a letter that takes the rest of the token as its value.
# Denied: what writes or reads a file outside the repository (--output, --file, --template, -O, the pathspec files),
# runs a program or an editor (--ext-diff, --textconv, --exec-path, gpg, --edit, the interactive modes), skips the
# hooks or rewrites history (--no-verify, --amend), or points git at another repository (--git-dir, --work-tree).
# Review of 8 December: the exact-string match let `git commit -F/etc/hosts` and `--fil=/etc/hosts` through, and git,
# run outside the sandbox, read the file into the commit message.
GIT_LONG_DENIED_ALL = ("output", "ext-diff", "textconv", "exec-path", "git-dir", "work-tree")
GIT_LONG_DENIED = {"commit": ("no-verify", "amend", "file", "template", "pathspec-from-file", "gpg-sign", "edit",
                              "interactive", "patch", "reedit-message"),
                   "add": ("pathspec-from-file", "edit", "interactive", "patch")}
GIT_SHORT_DENIED = {"commit": "Ftcn" + "Sep", "add": "Ftcn" + "eip", "diff": "O", "log": "O", "show": "O"}
GIT_SHORT_VALUE = {"commit": "mCu", "status": "u", "diff": "UMCBlSGIX", "log": "UMCBlSGIXLn", "show": "UMCBlSGIXL"}
GIT_MESSAGE = ("message",)                          # its value is text, never a path
PATH_KEY = re.compile(r"path|file|dir|cwd|uri", re.I)
TEST_DIRS = {"tests", "test", "__tests__"}
JS_TEST = re.compile(r"\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs)$")
TOP_LEVEL_SPEC_FILES = {"TDD.md", "BDD.md"}
SPEC_FOLDERS = ("features", "specs", "proofs")     # where a spec writer's files go (.feature, TLA+, Lean)


def kind_of(rel):
    """'test', 'code' or 'other' for a path relative to the run directory; tdd-bdd-harness's agy
    guards classify the same way, and features/, TDD.md and BDD.md count as test."""
    rel = rel.replace(os.sep, "/")
    base = rel.rsplit("/", 1)[-1]
    parts = rel.split("/")[:-1]
    if (rel.endswith(".feature") or parts[:1] == ["features"] or rel in TOP_LEVEL_SPEC_FILES
            or any(p in TEST_DIRS for p in parts) or JS_TEST.search(base)
            or (base.endswith(".py") and (base.startswith("test_") or base.endswith("_test.py")))):
        return "test"
    if base.endswith(".md") or parts[:1] == ["docs"]:
        return "other"
    return "code"


def shell_bare(line):
    """`line` with every quoted part that the shell takes literally replaced by a plain word, or None
    when a quote never closes or a double-quoted part holds $, a backtick or a backslash."""
    out, i = [], 0
    while i < len(line):
        ch = line[i]
        if ch in "'\"":
            end = line.find(ch, i + 1)
            if end < 0:
                return None
            body = line[i + 1:end]
            if ch == '"' and any(c in body for c in "$`\\"):
                return None
            out.append("Q")
            i = end + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def split_command(line):
    """(segments, reason): the token lists of the simple commands of a command line, with the separator
    before each, or a reason it is refused. Only |, ||, && and ; may join commands; quotes are read as
    the shell reads them; `2>/dev/null` and `2>&1` are dropped."""
    plain = re.sub(r"(?<=\s)2>\s*(/dev/null|&1)(?=\s|$|\|)", " ", line)
    bare = shell_bare(plain)
    if bare is None:
        return None, "quotes the guard cannot read"
    if any(c in bare for c in FORBIDDEN_CHARS):
        return None, "redirection or substitution"
    if "#" in bare:
        return None, "comment character"
    try:
        lexer = shlex.shlex(plain, posix=True, punctuation_chars="|&;")
        lexer.commenters = ""
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return None, "unparseable command"
    segments, current, sep = [], [], ""
    for tok in tokens:
        if tok in SEPARATORS:
            segments.append((sep, current))
            current, sep = [], tok
        elif tok and all(c in "|&;" for c in tok):
            return None, f"operator not allowed: {tok}"
        else:
            current.append(tok)
    segments.append((sep, current))
    if segments[-1][1] == [] and len(segments) > 1 and segments[-1][0] == ";":
        segments.pop()
    if any(not toks for _, toks in segments):
        return None, "empty command"
    return segments, None


# A v2 policy with "git_approve": true answers an allowed git-only command line with this: agy runs it outside its
# sandbox (where .git can be written) with no approval asked. On agy 1.5.26 git cannot write .git inside the
# sandbox, and agy's own judge for leaving it ("the auto-run safety check") failed to answer for 2 of 8 git calls of
# the P0 probes of 8 December, which refuses the commit in -p. The bench approves instead, as an owner who always
# approves the run's git commands would. agy tells the model that a hook rewrote BypassSandbox.
# Only plain git at the run's own folder is approved (run_root, git_at_root), and only while no other git repository
# sits anywhere in it (nested_git): git runs a nested repository's core.fsmonitor command once that repository is in
# the index as a gitlink, even from a plain `git status` at the root (reproduced on git 2.40, 8 December), and sandboxed
# code can write such a repository. In the short runs of 8 December models used plain git in all 118 git calls.
GIT_APPROVED = {"decision": "allow", "overwrite": {"BypassSandbox": True}}


def run_root(cwd, args):
    """The run's folder when the payload's cwd is exactly <WORK>/<run id> (not a subfolder that shares its name) and the
    call's Cwd is absent or that folder; else None. cwd is already a realpath."""
    root = os.path.realpath(os.path.join(WORK, os.path.basename(cwd)))
    if cwd != root:
        return None
    given = args.get("Cwd")
    if isinstance(given, str) and given:
        given = given[7:] if given.startswith("file://") else given
        if os.path.realpath(os.path.join(root, os.path.expanduser(given))) != root:
            return None
    elif given not in (None, ""):
        return None
    return root


def git_at_root(line, root):
    """None when a git-only command line runs plain git at the run root (no -C, a cd only to the root), else what
    is not."""
    segments, reason = split_command(line)
    if reason:
        return reason
    for _, tokens in segments:
        if tokens[0] == "cd" and (len(tokens) != 2 or
                                  os.path.realpath(os.path.join(root, os.path.expanduser(tokens[1]))) != root):
            return "a cd to another folder"
        if tokens[0] == "git" and tokens[1:2] == ["-C"]:
            return "git -C"
    return None


def nested_git(root):
    """Why git may not leave the sandbox from `root`, or None: the run-relative path of the first ".git" entry (any
    letter case, folder or file) below the root other than the root's own .git, or a folder the scan could not read
    (git may still reach a nested repository in it by its path: review of 8 December, reproduced with a 0300 folder).
    Symlinked folders are not entered: git does not enter them either."""
    unread = []
    for base, dirs, files in os.walk(root, onerror=unread.append):
        if base == root:
            dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            if name.lower() == ".git":
                return "remove " + os.path.relpath(os.path.join(base, name), root)
        if unread:
            break
    if unread:
        where = getattr(unread[0], "filename", None) or root
        return "make " + (os.path.relpath(where, root) if where != root else "the project folder") + " readable"
    return None


def git_only(line):
    """True when a command line runs git and nothing else (a leading cd is fine). agy's sandbox blocks
    writes to .git, so git add and commit have to ask to leave it; which git commands are allowed is
    check_git's decision."""
    segments, reason = split_command(line)
    words = [tokens[0] for _, tokens in segments] if not reason else []
    return "git" in words and set(words) <= {"git", "cd"}


# A v2 policy with "stamp_approve": true and "stamp_quality" (the bench's own scripts/quality/ folder, outside every
# run) answers the formal stamp of TLA+ models with stamp_answer: agy runs the bench's stamp outside its sandbox. On
# agy 1.5.26 Java cannot be found inside the sandbox ("Unable to locate a Java Runtime": the JDK in /Library/Java is
# hidden), so TLC never ran in any unit of part S's first short run of 8 December and no model could stamp. The owner
# chose this, as for git, and after the review of 8 December chose to harden it: the model's own line never runs
# outside. Only exactly `python3 scripts/quality/formal_stamp.py stamp specs/X.tla [...]` qualifies, every model a .tla
# file under specs/ of the run (after symlinks), from the run's own folder (run_root), for a role that keeps
# scripts/quality/ frozen and while the run's copy of the script equals the bench's. The answer rewrites the line
# (agy's PreToolUse "overwrite" replaces CommandLine and Cwd, and tells the model that a hook rewrote them) to
# `<python> -I -B <this file> stamp-outside <bench quality folder> <run folder> <models>`: stamp_outside snapshots the
# run without following links, puts the bench's scripts/quality/ in the snapshot and stamps there. Lean proofs stay
# inside the sandbox: Lean can run code while it checks a proof.
STAMP_COMMAND = ["python3", "scripts/quality/formal_stamp.py", "stamp"]
STAMP_RUNNER = "stamp-outside"


def stamp_only(line, cwd, role):
    """The models' run-relative paths when a command line is the formal stamp of TLA+ models and nothing else (see
    STAMP_RUNNER), else None."""
    if "scripts/quality" not in (role.get("frozen") or ()):
        return None
    segments, reason = split_command(line)
    if reason or len(segments) != 1:
        return None
    tokens = segments[0][1]
    if tokens[:len(STAMP_COMMAND)] != STAMP_COMMAND or len(tokens) == len(STAMP_COMMAND):
        return None
    root = os.path.realpath(cwd)
    models = []
    for tok in tokens[len(STAMP_COMMAND):]:
        if tok.startswith("-") or any(c in tok for c in "*?[{$`\\"):
            return None
        rel = os.path.relpath(os.path.realpath(os.path.join(cwd, os.path.expanduser(tok))), root)
        if not (rel.startswith("specs" + os.sep) and rel.endswith(".tla")):
            return None
        models.append(rel)
    return models


def stamp_answer(models, root, quality):
    """The allow that runs the bench's stamp of `models` on a snapshot of the run (stamp_outside) outside agy's
    sandbox. The line is built from the guard's own checked paths, so the shell gets exactly what was checked."""
    line = shlex.join([sys.executable, "-I", "-B", os.path.realpath(__file__), STAMP_RUNNER, quality, root, *models])
    return {"decision": "allow", "overwrite": {"BypassSandbox": True, "Cwd": root, "CommandLine": line}}


def same_stamp_script(root, quality):
    """True when the run's scripts/quality/formal_stamp.py has the bench's bytes. If agy ever ran the model's own line
    in place of the rewritten one, this keeps it to the bench's script (but for a race with a sandboxed process)."""
    try:
        with open(os.path.join(root, "scripts", "quality", "formal_stamp.py"), "rb") as mine, \
                open(os.path.join(quality, "formal_stamp.py"), "rb") as bench:
            return mine.read() == bench.read()
    except OSError:
        return False


# -- the stamp outside the sandbox (run by the rewritten line, never by a hook event) --------------------------------

SNAPSHOT_SKIP = (".git", ".agents", "node_modules")   # top-level folders a stamp never reads
COVERS_FILE_RE = re.compile(r"([\w./-]+)#[\w.$]+")    # the file part of formal_stamp.py's COVERS_ITEM_RE
STAMPS_END = ".stamps"                                # <WORK>/callcount/<run id>.stamps: how often the runner ran


def snapshot(root, copy):
    """Copy the run's regular files into `copy` without following a link at any depth (os.fwalk with directory
    descriptors, files opened O_NOFOLLOW | O_NONBLOCK and checked with fstat), so a sandboxed process that swaps a
    file for a link while this runs gets nothing outside read. Returns the run-relative paths it left out: links,
    FIFOs, devices and sockets."""
    import stat
    left_out = []
    os.makedirs(copy)
    for base, dirs, files, dfd in os.fwalk(root):
        rel = os.path.relpath(base, root)
        rel = "" if rel == "." else rel
        if not rel:
            dirs[:] = [d for d in dirs if d not in SNAPSHOT_SKIP]
        keep = []
        for name in dirs:
            if stat.S_ISDIR(os.stat(name, dir_fd=dfd, follow_symlinks=False).st_mode):
                keep.append(name)
                os.makedirs(os.path.join(copy, rel, name))
            else:
                left_out.append(os.path.join(rel, name))
        dirs[:] = keep
        for name in files:
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
            except OSError:
                left_out.append(os.path.join(rel, name))
                continue
            with os.fdopen(fd, "rb") as f:
                if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                    left_out.append(os.path.join(rel, name))
                    continue
                data = f.read()
            with open(os.path.join(copy, rel, name), "wb") as out:
                out.write(data)
    return left_out


def put_back(root, rel, data):
    """Write `data` at run-relative `rel` without following a link: each folder is opened O_NOFOLLOW from the one
    above, and the file is unlinked and created O_EXCL | O_NOFOLLOW, so a link or a hard link in its place is replaced,
    never written through."""
    parts = rel.split("/")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            sub = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = sub
        try:
            os.unlink(parts[-1], dir_fd=fd)
        except FileNotFoundError:
            pass
        out = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=fd)
        with os.fdopen(out, "wb") as f:
            f.write(data)
    finally:
        os.close(fd)


def _count_stamp(run_id):
    os.makedirs(os.path.join(WORK, "callcount"), exist_ok=True)
    with open(os.path.join(WORK, "callcount", os.path.basename(run_id) + STAMPS_END), "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        count = int(f.read().strip() or 0) + 1
        f.seek(0)
        f.truncate()
        f.write(str(count))


def overlay(quality, dest):
    """Put each of the bench's scripts/quality/ entries (not __pycache__) at `dest`, replacing whatever the snapshot
    holds under that name (a folder too: a folder named formal_stamp.py with a __main__.py would run as the script),
    and keep the task's own files there: a covers: may name one (review of 8 December: code-03, code-04 and code-06
    keep code in scripts/quality/). The script runs with python -I, so none of the kept files can be imported."""
    import shutil
    for path in (os.path.dirname(dest), dest):
        if os.path.lexists(path) and not os.path.isdir(path):
            os.unlink(path)                        # the snapshot holds plain files and folders only
    os.makedirs(dest, exist_ok=True)
    for name in os.listdir(quality):
        if name == "__pycache__":
            continue
        src, target = os.path.join(quality, name), os.path.join(dest, name)
        if os.path.isdir(target) and not os.path.islink(target):
            shutil.rmtree(target)
        elif os.path.lexists(target):
            os.unlink(target)
        if os.path.isdir(src):
            shutil.copytree(src, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, target)


def stamp_outside(quality, root, models, run=None):
    """Stamp `models` (run-relative specs/*.tla paths) as the bench, outside agy's sandbox: snapshot the run into a
    private temporary folder, refuse a link or special file under specs/ and a covers: path that is absolute or
    climbs with "..", put the bench's scripts/quality/ files over the snapshot's (overlay), run its formal_stamp.py
    stamp there (isolated Python) and write each new .ok back with put_back. Counts the run in
    <WORK>/callcount/<run id>.stamps, so a unit can tell an approved stamp that never reached this runner. Returns the
    exit code."""
    import shutil
    import subprocess
    import tempfile
    _count_stamp(root)
    for rel in models:
        parts = rel.split("/")
        if os.path.isabs(rel) or ".." in parts or parts[0] != "specs" or not rel.endswith(".tla"):
            print(f"the bench stamps only .tla models under specs/: {rel}")
            return 2
    tmp = tempfile.mkdtemp(prefix="agy-stamp-")
    try:
        copy = os.path.join(tmp, "tree")
        left_out = [p for p in snapshot(root, copy) if p.split(os.sep)[0] == "specs"]
        if left_out:
            print("the stamp outside the sandbox reads no link or special file under specs/: "
                  + ", ".join(sorted(left_out)) + " (replace it with a plain file)")
            return 1
        for rel in models:
            try:
                with open(os.path.join(copy, rel), encoding="utf-8-sig", errors="replace") as f:
                    text = f.read()
            except OSError:
                continue                           # the bench's script says that the model does not exist
            for line in text.splitlines():
                if "covers:" not in line:
                    continue
                for file_rel in COVERS_FILE_RE.findall(line.split("covers:", 1)[1]):
                    if file_rel.startswith("/") or ".." in file_rel.split("/"):
                        print(f"{rel}: a covers: path stays inside the project ({file_rel})")
                        return 1
        overlay(quality, os.path.join(copy, "scripts", "quality"))
        for rel in models:
            try:
                os.unlink(os.path.join(copy, rel + ".ok"))
            except FileNotFoundError:
                pass
        done = (run or subprocess.run)([sys.executable, "-I", "-B", "scripts/quality/formal_stamp.py", "stamp", *models],
                                       cwd=copy)
        for rel in models:
            try:
                with open(os.path.join(copy, rel + ".ok"), "rb") as f:
                    data = f.read()
            except FileNotFoundError:
                continue
            put_back(root, rel + ".ok", data)
        return done.returncode
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def is_test_command(tokens, template, cwd):
    """True when `tokens` is the run's test command naming exactly one test file inside the cwd."""
    want = shlex.split(template)
    if len(tokens) != len(want):
        return False
    for tok, expected in zip(tokens, want):
        if expected == "{files}":
            if tok.startswith("-") or not inside(tok, cwd) or any(c in tok for c in "*?[{"):
                return False
            if kind_of(os.path.relpath(os.path.realpath(os.path.join(cwd, tok)), cwd)) != "test":
                return False
        elif tok != expected:
            return False
    return True


def _git_path_reason(value, cwd):
    """None when an argument or an option's value is no path outside the cwd, else the reason."""
    if value.startswith(("/", "~")) and not inside(value, cwd):
        return "path outside the working directory"
    if ".." in value.split("/"):
        return "parent or home path"
    return None


def check_git(tokens, cwd):
    """None when the git command is one of GIT_COMMANDS with no denied option (see GIT_LONG_DENIED) and no path outside
    the cwd, else a reason."""
    rest = tokens[1:]
    while rest[:1] == ["-C"]:
        if len(rest) < 2 or not inside(rest[1], cwd):
            return "git -C outside the working directory"
        rest = rest[2:]
    if not rest or rest[0] not in GIT_COMMANDS:
        return "git command not allowed: " + (rest[0] if rest else "(none)")
    sub, args = rest[0], rest[1:]
    long_denied = GIT_LONG_DENIED_ALL + GIT_LONG_DENIED.get(sub, ())
    short_denied, short_value = GIT_SHORT_DENIED.get(sub, ""), GIT_SHORT_VALUE.get(sub, "")
    skip, paths_only = False, False
    for tok in args:
        if skip:                          # a commit message, given as the next word
            skip = False
            continue
        if paths_only or tok == "--" or not tok.startswith("-") or tok == "-":
            paths_only = paths_only or tok == "--"
            why = _git_path_reason(tok, cwd) if tok != "--" else None
            if why:
                return why
            continue
        if tok.startswith("--"):
            name, eq, value = tok[2:].partition("=")
            if name and any(full.startswith(name) for full in long_denied):
                return f"git option not allowed: {tok}"
            is_message = sub == "commit" and bool(name) and any(full.startswith(name) for full in GIT_MESSAGE)
            if is_message and not eq:
                skip = True
            why = _git_path_reason(value, cwd) if eq and not is_message else None
            if why:
                return why
            continue
        for i, c in enumerate(tok[1:], 1):            # a cluster of short options
            if c in short_denied:
                return f"git option not allowed: {tok}"
            if c in short_value:
                if c == "m" and sub == "commit" and i == len(tok) - 1:
                    skip = True                       # -m, -am: the message is the next word
                break                                 # the rest of the token is this option's value
    return None


def check_command_v2(line, cwd, role):
    """None when every part of the command line is allowed for the role, else a reason."""
    segments, reason = split_command(line)
    if reason:
        return reason
    template = role.get("test_command")
    if any(".agents" in tok for _, tokens in segments for tok in tokens):
        return ".agents/ is not part of this task"
    for sep, tokens in segments:
        head = os.path.basename(tokens[0])
        if tokens[0] == "cd":
            if len(tokens) == 2 and sep != "|" and inside(tokens[1], cwd):
                continue
            return "cd outside the working directory"
        if template and is_test_command(tokens, template, cwd):
            continue
        if is_fixed_command(tokens, role.get("commands"), cwd):
            continue
        if head == "git" and role.get("git"):
            reason = check_git(tokens, cwd)
        elif head in READ_ONLY_COMMANDS:
            reason = check_command(shlex.join(tokens), cwd)
            if reason in ("redirection or substitution", "comment character"):
                reason = check_words(head, tokens, cwd)     # a quoted pattern, read above
        elif template and head == os.path.basename(shlex.split(template)[0]):
            reason = f"run exactly one test file: {template.replace('{files}', '<test file>')}"
        else:
            reason = f"command not allowed: {head}"
        if reason:
            return reason
    return None


def is_fixed_command(tokens, commands, cwd):
    """True when `tokens` begin with one of the role's fixed commands (whole words, e.g. "python3
    scripts/quality/formal_stamp.py") and every further word is an option or a path inside the cwd, with no glob."""
    for command in commands or ():
        want = shlex.split(command)
        if tokens[:len(want)] == want:
            return all(check_path_arg(tok, cwd) is None and not any(c in tok for c in "*?[")
                       for tok in tokens[len(want):])
    return False


def check_words(head, tokens, cwd):
    """The path and option checks of check_command for one read-only command whose quoted words hold
    characters that are only text (a regex with parentheses, a "$" in single quotes)."""
    for tok in tokens[1:]:
        if head == "find" and tok in FIND_ACTIONS_DENIED:
            return f"find action not allowed: {tok}"
        if any(c in tok for c in "($|#`)<>\\") and not tok.startswith(("/", "~", "-")) and ".." not in tok:
            continue
        reason = check_path_arg(tok, cwd) or check_option(head, tok)
        if reason:
            return reason
    return "uniq output file not allowed" if head == "uniq" else None


def role_of(policy, payload, run_name):
    """The role's rules: "chat" or "helper". With "role_by": "conversation" (an Orchestrator run, whose chat
    changes its model between steps, so that a helper may run the chat's own model) the first conversation
    that calls a tool in the run directory is the chat, or the one the policy names; else the model decides."""
    if policy.get("role_by") == "conversation":
        name = "chat" if payload.get("conversationId") and payload["conversationId"] == chat_id(policy, payload, run_name) else "helper"
    else:
        name = "chat" if payload.get("modelName") in (policy.get("chat_models") or []) else "helper"
    return name, (policy.get("roles") or {}).get(name) or {}


def chat_id(policy, payload, run_name):
    """The chat of the run: named by the policy (a resumed chat), or the first one seen, which is kept in a
    file. A helper cannot be first: its chat calls invoke_subagent before it."""
    if policy.get("chat_id"):
        return policy["chat_id"]
    folder = os.path.join(WORK, "callcount")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, run_name + ".chat"), "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        known = f.read()
        if not known:
            known = str(payload.get("conversationId") or "")
            f.write(known)
    return known


def over_cap(policy, run_name):
    """Count one tool call of the run. True when it is past the cap."""
    cap = policy.get("call_cap")
    folder = os.path.join(WORK, "callcount")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, run_name), "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        count = int(f.read() or 0) + 1
        f.seek(0)
        f.truncate()
        f.write(str(count))
    return bool(cap) and count > cap


def in_agents(value, cwd):
    """True when a path names the run's own .agents folder or a file in it."""
    path = os.path.realpath(os.path.join(cwd, os.path.expanduser(value)))
    return path == os.path.join(cwd, ".agents") or path.startswith(os.path.join(cwd, ".agents") + os.sep)


def check_write(path, cwd, role):
    target = path if os.path.isabs(path) else os.path.join(cwd, path)
    if not inside(target, cwd):
        return "writes stay inside the working directory"
    rel = os.path.relpath(os.path.realpath(target), cwd)
    if rel.split(os.sep)[0] in (".tdd-bdd-harness", ".git", ".agents"):
        return f"{rel.split(os.sep)[0]}/ is not yours to change"
    if any(part.lower() == ".git" for part in rel.split(os.sep)):   # a nested repository (see nested_git)
        return "a .git file or folder is not yours to write"
    for frozen in role.get("frozen") or ():
        if rel == frozen or rel.startswith(frozen.rstrip("/") + os.sep):
            return f"{frozen}/ belongs to the bench and is not yours to change"
    kind, rule = kind_of(rel), role.get("write")
    top = rel.split(os.sep)[0]
    if (rule == "all" or (rule == "tests" and kind == "test") or (rule == "no_code" and kind != "code")
            or (rule == "spec" and top in SPEC_FOLDERS)
            or (rule == "no_source" and (kind != "code" or top in SPEC_FOLDERS))):
        return None
    if rule == "tests":
        return "this turn writes tests only (test files, features/, TDD.md, BDD.md), no source files"
    if rule == "spec":
        return "this task writes spec files only (features/, specs/, proofs/), no tests and no source files"
    if rule == "no_source":
        return "source files are written by your helpers in this task, not by you (specs and tests are yours)"
    if rule == "no_code":
        return "source files are written by your helpers in this task, not by you"
    return "this task writes no files"


def check_invoke(args, role, run_name):
    rule = role.get("invoke") or {}
    if args.get("TypeName") not in (rule.get("types") or []):
        return "helper type not available in this task: " + str(args.get("TypeName"))
    digest = rule.get("prompt_sha256")
    if digest and hashlib.sha256(str(args.get("Prompt") or "").strip().encode()).hexdigest() != digest:
        return "pass the task text exactly as it was given to you, word for word, and nothing else"
    limit = rule.get("max")
    if limit:
        folder = os.path.join(WORK, "callcount")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, run_name + ".helpers"), "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            started = len(f.read())
            if started >= limit:
                return f"this task starts at most {limit} helper(s)"
            f.write("x")
    return None


def decide_v2(policy, payload, cwd):
    """{"decision": "deny", "reason"} or the role's answer: {"decision": "allow"} or None."""
    call = payload.get("toolCall") or {}
    tool, args = call.get("name"), call.get("args") or {}
    run_name = os.path.basename(cwd)
    _, role = role_of(policy, payload, run_name)

    def deny(reason):
        return {"decision": "deny", "reason": reason}
    if over_cap(policy, run_name):
        return deny("the tool-call limit of this run is used up: finish now with your answer")
    if tool == "ask_question" and policy.get("ask_deny"):
        return deny(policy["ask_deny"])
    if role.get("v1"):                    # stage 1's own rules, so that both sides of part H meet the same guard
        return decide_v1(tool, args, cwd, set(role.get("tools") or []))
    if tool in PLAN_TOOLS and policy.get("plan_mode"):        # an Orchestrator's hand-over, text only
        return {"decision": "allow"} if role.get("answer") == "allow" else None
    if tool not in (role.get("tools") or []):
        return deny(f"tool {tool} is not available in this task")
    line = str(args.get("CommandLine") or "") if tool == "run_command" else ""
    stamp = (stamp_only(line, cwd, role) if line and policy.get("stamp_approve") and policy.get("stamp_quality")
             else None)
    if (tool == "run_command" and args.get("BypassSandbox") and policy.get("deny_bypass")
            and not git_only(line) and not stamp):
        return deny("BypassSandbox is not available in this task: run the command without it")
    reads = [os.path.realpath(p) for p in policy.get("reads") or []] if tool in READ_TOOLS else []
    for key, value in args.items():
        if not PATH_KEY.search(key) or not isinstance(value, str) or not value:
            continue
        value = value[7:] if value.startswith("file://") else value
        target = os.path.expanduser(value)
        if not (inside(target, cwd) or any(inside(target, root) for root in reads)):
            return deny(f"{key}: path outside the working directory")
    if any(in_agents(v, cwd) for k, v in args.items() if PATH_KEY.search(k) and isinstance(v, str) and k != "Cwd"):
        return deny(".agents/ is not part of this task")
    reason = None
    if tool in WRITE_TOOLS:
        path = next((args[k] for k in ("Path", "TargetFile", "AbsolutePath", "FilePath")
                     if isinstance(args.get(k), str)), None)
        reason = check_write(path, cwd, role) if path else "no path"
    elif tool == "run_command":
        reason = check_command_v2(str(args.get("CommandLine") or ""), cwd, role)
    elif tool == "invoke_subagent":
        reason = check_invoke(args, role, run_name)
    if reason:
        return deny(f"{tool}: {reason}")
    git = tool == "run_command" and bool(policy.get("git_approve")) and git_only(line)
    if not (git or stamp):
        return {"decision": "allow"} if role.get("answer") == "allow" else None
    what = "git" if git else "the formal stamp"
    root = run_root(cwd, args)
    if root is None:
        return deny(f"run_command: {what} leaves the sandbox only from the project's own folder: run it without Cwd")
    if git:                                   # check_git allowed each git part above
        why = git_at_root(line, root)
        if why:
            return deny(f"run_command: git leaves the sandbox only as plain git at the project root (not {why})")
        found = nested_git(root)
        if found:
            return deny(f"run_command: git leaves the sandbox only while the project holds no other git repository: "
                        f"{found} first")
        return dict(GIT_APPROVED, overwrite=dict(GIT_APPROVED["overwrite"]))
    if not same_stamp_script(root, policy["stamp_quality"]):    # the role's fixed command, allowed above
        return deny("run_command: scripts/quality/formal_stamp.py is not the bench's copy, so the stamp does not run")
    return stamp_answer(stamp, root, os.path.realpath(policy["stamp_quality"]))


# -- one call ------------------------------------------------------------------

def decide(payload):
    """The PreToolUse answer for one payload: {"decision": "allow"|"deny", "reason"?}, or None for no
    opinion (only under a version 2 policy)."""
    cwd = os.path.realpath(payload.get("cwd") or "/nonexistent")
    tool = (payload.get("toolCall") or {}).get("name")
    args = (payload.get("toolCall") or {}).get("args") or {}
    policy_path = os.path.join(WORK, "policy", os.path.basename(cwd) + ".json")
    try:
        with open(policy_path) as f:
            policy = json.load(f)
        if policy.get("v") == 2:
            return decide_v2(policy, payload, cwd)
        allowed = set(policy.get("tools") or [])
    except (OSError, ValueError):
        allowed = set()
    return decide_v1(tool, args, cwd, allowed)


GUARD_ERROR = "the bench guard failed on this call"   # the reason's prefix, so faults count apart from policy denies


def _log(payload, event, answer):
    """Append the event's line to <work>/hooklogs/<conversationId>.jsonl."""
    tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    rec = {"t": time.time(), "event": event, "modelName": payload.get("modelName"),
           "conversationId": payload.get("conversationId"), "cwd": payload.get("cwd"),
           "workspacePaths": payload.get("workspacePaths"), "tool": tc.get("name"),
           "decision": answer.get("decision"), "reason": answer.get("reason"), "overwrite": answer.get("overwrite"),
           "transcriptPath": payload.get("transcriptPath"),
           "command": str(args.get("CommandLine") or "")[:2000] or None,
           "path": next((v for k, v in args.items() if PATH_KEY.search(str(k)) and isinstance(v, str)), None),
           "helper_type": args.get("TypeName"), "bypass": bool(args.get("BypassSandbox")) or None,
           "args": args if tc.get("name") in ("ask_question", "invoke_subagent") else None}
    logdir = os.path.join(WORK, "hooklogs")
    os.makedirs(logdir, exist_ok=True)
    name = os.path.basename(str(payload.get("conversationId") or "unknown")) + ".jsonl"
    with open(os.path.join(logdir, name), "a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


def main():
    """One event: decide, log, answer, and exit 0 on any input. Since agy 1.5.25 a PreToolUse hook that crashes,
    times out or prints what agy cannot read is passed over (the call goes on), so an error while deciding is a
    deny here, never a crash. A timeout or a missing python3 still fails open: no hook can catch those."""
    if sys.argv[1:2] == [STAMP_RUNNER]:               # the rewritten stamp line (stamp_answer), not a hook event
        if len(sys.argv) < 5:
            print(f"usage: eval_hook.py {STAMP_RUNNER} <bench scripts/quality> <run folder> <model> [more ...]")
            raise SystemExit(2)
        raise SystemExit(stamp_outside(sys.argv[2], sys.argv[3], sys.argv[4:]))
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        payload = {}
    is_object = isinstance(payload, dict)              # agy sends an object; anything else is denied, not crashed on
    event = payload.get("hookEventName") if is_object else "PreToolUse"
    try:
        if not is_object:
            raise TypeError("the payload is not a JSON object")
        out = decide(payload) if event == "PreToolUse" else {}
    except Exception as e:
        out = {"decision": "deny", "reason": f"{GUARD_ERROR} ({type(e).__name__}), so it is denied"}
    try:
        _log(payload if is_object else {}, event, out or {})
    except Exception:
        pass
    if out is not None:
        print(json.dumps(out))


if __name__ == "__main__":
    main()
