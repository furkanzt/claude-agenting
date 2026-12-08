"""Tests for stage 2 of the Antigravity measurement: evals/probes/agy_stage2.py (the runner), agy_store.py
(agy's own conversation record), agy_p0.py (the instrument probes) and the version 2 policy of
evals/agy/eval_hook.py.

Like test_agy_bench, every test works in a temporary evals directory with `agy` replaced by
tests/fixtures/fake_agy.py and AGY_BENCH_HOME pointing at a temporary home: no model call, no network,
nothing read from or written to the real ~/.gemini. The fake runs the real guard hook.
"""

import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "fixtures"))

import agy_conversation as conv  # noqa: E402
import test_agy_bench as tb  # noqa: E402
import test_evalkit as te  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "evals" / "probes"
sys.path.insert(0, str(PROBES))

import agy_p0  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import agy_store as store  # noqa: E402

FLASH, PRO = "gemini-4-hydrogen-tiered-high", "gemini-4-hydrogen-tiered-xhigh"
MODELS = "gem-anchor,gem-direct,gem-relay"
CHAT, HELPER, OTHER = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222",
                       "33333333-3333-4333-8333-333333333333")


def part_h():
    return {"folder": "quiet", "anchor_base": 0, "rounds": 2, "pilot_tasks": ["n-1"], "tasks": ["n-1", "s-1"],
            "needs": ["helper"], "orders": [["H:flash", "H:direct"], ["H:direct", "H:flash"]],
            "pairs": {"H:flash": "H:direct"},
            "cells": {"anchor": {"kind": "direct", "model_id": "gem-anchor", "pools": ["gemini"]},
                      "H:direct": {"kind": "direct", "model_id": "gem-direct", "pools": ["gemini"]},
                      "H:flash": {"kind": "helper", "model_id": FLASH, "relay_model": "gem-relay",
                                  "helper_type": "bench-runner-flash", "pools": ["gemini"]}}}


def part_d(**over):
    """A part on agy's default agent: one direct cell, one round."""
    return {"folder": "quiet", "anchor_base": 0, "rounds": 1, "pilot_tasks": ["n-1"], "tasks": ["n-1"], "agent": "default",
            "orders": [["D:direct"]], "cells": {"D:direct": {"kind": "direct", "model_id": "gem-direct", "pools": ["gemini"]}},
            **over}


def stage2(**over):
    s2 = {"agy_pin": "1.5.12", "env": {"AGY_CLI_DISABLE_AUTO_UPDATE": "1"},
          "anchors": {"cell": "anchor", "tasks": ["n-1"]},
          "floors": [{"until": "2026-11-28T14:24:00Z", "weekly": 45}, {"until": None, "weekly": 40}],
          "pilot_floor_weekly": 85, "five_hour_floor": 10, "parts": {"H": part_h()}}
    s2.update(over)
    return s2


# -- agy's own record ----------------------------------------------------------

class Store(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        self._env = mock.patch.dict(os.environ, {"AGY_BENCH_HOME": str(self.home)})
        self._env.start()
        self.folder = store.conversations_dir()

    def tearDown(self):
        self._env.stop()
        self._tmp.cleanup()

    def test_tokens_texts_and_the_chat_of_a_helper_are_read_from_the_record(self):
        conv.make(self.folder, HELPER, CHAT, parent=CHAT, steps=[
            (None, "hook message"), ("Looking.", (100, 5, 0, 3)), ("", (10, 1, 0, 1)), ("Answer 300.", (900, 45, 400, 7))])
        self.assertEqual((store.chat_of(HELPER), store.parent_of(HELPER)), (CHAT, CHAT))
        self.assertEqual(store.usage(HELPER), {"input_tokens": 1010, "output_tokens": 51, "cache_read_tokens": 400,
                                               "thinking_tokens": 11, "model_calls": 3})
        conv.make(self.folder, OTHER, CHAT, parent=HELPER)            # a helper's helper
        self.assertEqual((store.chat_of(OTHER), store.parent_of(OTHER)), (CHAT, HELPER))
        conv.make(self.folder, OTHER, CHAT)                           # a workflow's helper has no parent field
        self.assertEqual((store.chat_of(OTHER), store.parent_of(OTHER)), (CHAT, None))
        self.assertEqual(store.usage(HELPER, after=1)["input_tokens"], 910)
        self.assertEqual(store.texts(HELPER), ["Looking.", "Answer 300."])
        self.assertEqual(store.final_text(HELPER), "Answer 300.")
        self.assertEqual(store.last_step(HELPER), 3)
        self.assertIn("hook message", store.raw(HELPER))

    def test_helpers_lists_the_conversations_of_one_chat_only(self):
        conv.make(self.folder, CHAT, CHAT)
        conv.make(self.folder, HELPER, CHAT, parent=CHAT)
        conv.make(self.folder, OTHER, OTHER)
        self.assertIsNone(store.parent_of(CHAT))
        self.assertEqual(store.helpers(CHAT), [HELPER])
        os.utime(self.folder / f"{HELPER}.db", (1000, 1000))
        self.assertEqual(store.helpers(CHAT, since=2000), [])

    PLAN = ("gemini-4-neon-xhigh", "gemini-4-neon", 1535, (100, 10, 5, 4))
    WORK = ("gemini-4-hydrogen-medium", "gemini-4-hydrogen", 1526, (50, 20, 30, 2))

    def test_the_model_and_the_tokens_of_every_call_are_read_from_two_records(self):
        conv.make(self.folder, CHAT, CHAT)
        conv.calls(self.folder, CHAT, [self.PLAN, self.WORK, self.WORK])
        self.assertEqual([m for m, _ in store.model_calls(CHAT)], ["gemini-4-neon-xhigh"] + ["gemini-4-hydrogen-medium"] * 2)
        self.assertEqual(store.usage_by_model(CHAT)["gemini-4-hydrogen-medium"], {
            "input_tokens": 100, "output_tokens": 40, "cache_read_tokens": 60, "thinking_tokens": 4, "model_calls": 2})
        self.assertEqual([m for m, _ in store.model_calls(CHAT, after_call=2)], ["gemini-4-hydrogen-medium"], "a later turn")
        for name, family in (("gemini-3.8-flash-low", "gemini-3.8-flash-n"), ("gemini-4-argon-medium", "gemini-4-argon-trial"),
                             ("gemini-pro-orchestrator-neon", "gemini-pro-orchestrator-neon")):
            conv.make(self.folder, OTHER, OTHER)
            conv.calls(self.folder, OTHER, [(name, family, 1, (1, 1, 1, 1))])
            self.assertEqual(store.usage_by_model(OTHER)[name]["model_calls"], 1)

    def test_records_that_do_not_agree_on_the_models_are_refused(self):
        neon, work = self.PLAN, self.WORK
        for label, models, transcript in (
                ("a call less in the transcript", [neon, work], ["gemini-4-neon-xhigh"]),
                ("another family", [neon], ["gemini-4-carbon-low"]),
                ("one id, two efforts in the record", [neon, (neon[0], neon[1], 1533, neon[3])], None),
                ("two ids, one effort in the record", [neon, ("gemini-4-neon-low", neon[1], 1535, neon[3])], None),
                ("a longer family name", [("gemini-4-neonx-low", "gemini-4-neon", 1, neon[3])], None),
                ("no call at all", [], None)):
            conv.make(self.folder, CHAT, CHAT)
            conv.calls(self.folder, CHAT, models, transcript)
            with self.assertRaises(store.StoreError, msg=label):
                store.model_calls(CHAT)
        conv.make(self.folder, HELPER, HELPER)
        for call in (store.model_calls, store.usage_by_model, store.transcript_models, store.recorded_calls):
            with self.assertRaises(store.StoreError):
                call(HELPER)
        with self.assertRaises(store.StoreError):
            store.transcript_path("../../x")

    def test_a_missing_or_broken_record_is_a_store_error(self):
        self.folder.mkdir(parents=True)
        (self.folder / f"{HELPER}.db").write_bytes(b"not a database, whatever it is named")
        for bad in (HELPER, OTHER, "../../etc/passwd", None, ""):
            with self.assertRaises(store.StoreError, msg=bad):
                store.usage(bad)
        self.assertEqual(store.helpers(CHAT), [])


# -- the version 2 policy ------------------------------------------------------

# The bench's stamp in the guard's tests: stamps each model with the first line of its text and marks the folder it ran
# in, so a test can tell a run in the snapshot from a run in the run folder.
BENCH_STAMP = """import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
if sys.argv[1:2] == ["stamp"]:
    for rel in sys.argv[2:]:
        (ROOT / (rel + ".ok")).write_text("bench stamp of " + (ROOT / rel).read_text().splitlines()[0])
        (ROOT / "stamped-here").write_text(rel)
        print("stamped " + rel)
"""


class PolicyV2(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.work = Path(self._tmp.name).resolve() / "work"
        self.wd = self.work / "run-1"
        for rel in ("src", "tests", "features", ".tdd-bdd-harness"):
            (self.wd / rel).mkdir(parents=True)
        (self.wd / "tests" / "test_a.py").write_text("x\n")
        (self.wd / "src" / "app.py").write_text("x\n")
        self.hook = tb.load_hook(self.work)

    def tearDown(self):
        self._tmp.cleanup()

    def policy(self, chat=None, helper=None, **over):
        base = {"tools": ["read_file", "write_file", "edit_file", "run_command"], "write": "all",
                "test_command": "python3 {files}", "git": True, "answer": "none"}
        policy = {"v": 2, "chat_models": ["gem-chat"], "roles": {"chat": dict(base, **(chat or {})),
                                                                "helper": dict(base, **(helper or {}))}}
        policy.update(over)
        (self.work / "policy").mkdir(exist_ok=True)
        (self.work / "policy" / "run-1.json").write_text(json.dumps(policy))

    def ask(self, tool, model="gem-chat", conv=CHAT, **args):
        return self.hook.decide({"cwd": str(self.wd), "modelName": model, "conversationId": conv,
                                 "toolCall": {"name": tool, "args": args}})

    def shell(self, line, **kw):
        return self.ask("run_command", CommandLine=line, Cwd=str(self.wd), **kw)

    def denied(self, answer):
        self.assertIsNotNone(answer)
        self.assertEqual(answer["decision"], "deny")
        return answer["reason"]

    def test_an_allowed_call_is_no_opinion_or_allow_as_the_role_says(self):
        self.policy()
        self.assertIsNone(self.ask("write_file", Path=str(self.wd / "src" / "b.py"), Content="x"))
        self.policy(chat={"answer": "allow"})
        self.assertEqual(self.ask("write_file", Path=str(self.wd / "src" / "b.py"), Content="x"), {"decision": "allow"})
        self.assertIn("not available", self.denied(self.ask("run_workflow", Script="x")))

    def test_main_prints_nothing_for_no_opinion_and_logs_the_call(self):
        self.policy()
        payload = {"hookEventName": "PreToolUse", "cwd": str(self.wd), "modelName": "gem-chat", "conversationId": CHAT,
                   "transcriptPath": "/t", "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}
        script = self.work / ".agents" / "evalhook" / "eval_hook.py"
        r = subprocess.run([sys.executable, str(script)], input=json.dumps(payload), capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        payload["toolCall"]["args"]["CommandLine"] = "git push"
        r = subprocess.run([sys.executable, str(script)], input=json.dumps(payload), capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)["decision"], "deny")
        payload["hookEventName"] = "Stop"
        r = subprocess.run([sys.executable, str(script)], input=json.dumps(payload), capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "{}")
        lines = [json.loads(x) for x in (self.work / "hooklogs" / f"{CHAT}.jsonl").read_text().splitlines()]
        self.assertEqual([(x["command"], x["decision"]) for x in lines][:2], [("git status", None), ("git push", "deny")])
        self.assertIn("git command not allowed", lines[1]["reason"])
        self.assertEqual(lines[0]["transcriptPath"], "/t")

    def test_the_role_is_read_from_the_model(self):
        self.policy(chat={"write": "no_code"}, helper={"write": "all"})
        target = str(self.wd / "src" / "app.py")
        self.assertIn("your helpers", self.denied(self.ask("edit_file", Path=target, Target="x", Replacement="y")))
        self.assertIsNone(self.ask("edit_file", model="gem-helper", Path=target, Target="x", Replacement="y"))

    def test_a_hand_over_passes_only_when_the_run_allows_it(self):
        self.policy()
        for tool in ("exit_plan_mode", "enter_plan_mode"):
            self.assertIn("not available", self.denied(self.ask(tool, plan="x")))
        self.policy(plan_mode=True)
        for tool in ("exit_plan_mode", "enter_plan_mode"):
            self.assertIsNone(self.ask(tool, plan="x", reason="read /etc/passwd"))
        self.policy(plan_mode=True, chat={"answer": "allow"})
        self.assertEqual(self.ask("exit_plan_mode", plan="x"), {"decision": "allow"})
        self.assertIn("not available", self.denied(self.ask("run_workflow", Script="x")))
        self.policy(plan_mode=True, call_cap=1)
        self.ask("exit_plan_mode", plan="x")
        self.assertIn("tool-call limit", self.denied(self.ask("exit_plan_mode", plan="x")))

    def test_in_an_orchestrator_run_the_role_is_the_conversations_and_not_the_models(self):
        rules = dict(role_by="conversation", chat={"write": "tests"}, helper={"write": "all"})
        self.policy(**rules)
        code = {"Path": str(self.wd / "src" / "b.py"), "Content": "x"}
        self.assertIn("tests only", self.denied(self.ask("write_file", model="gem-planner", **code)), "the first one is the chat")
        self.assertIn("tests only", self.denied(self.ask("write_file", model="gem-executor", **code)), "also on another model")
        self.assertIsNone(self.ask("write_file", model="gem-planner", conv=HELPER, **code), "a helper on the chat's model")
        (self.work / "callcount" / "run-1.chat").unlink()
        self.policy(chat_id=HELPER, **rules)
        self.assertIsNone(self.ask("write_file", conv=CHAT, **code), "the policy names the resumed chat")
        self.assertIn("tests only", self.denied(self.ask("write_file", conv=HELPER, **code)))
        self.assertFalse((self.work / "callcount" / "run-1.chat").exists())
        self.policy(**rules)
        self.assertIsNone(self.ask("write_file", conv="", **code), "no conversation id is never the chat")

    def test_writes_follow_the_kind_of_file(self):
        test, feature, doc, code = ("tests/test_b.py", "features/a.feature", "notes.md", "src/b.py")
        for rule, good, bad in (("all", (test, feature, doc, code, "TDD.md"), ()),
                                ("tests", (test, feature, "TDD.md", "BDD.md", "web/a.spec.ts"), (doc, code, "src/b.md")),
                                ("no_code", (test, feature, doc), (code, "Makefile")),
                                ("none", (), (test, feature, doc, code))):
            self.policy(chat={"write": rule})
            for rel in good:
                self.assertIsNone(self.ask("write_file", Path=str(self.wd / rel), Content="{a}"), (rule, rel))
            for rel in bad:
                self.denied(self.ask("write_file", Path=str(self.wd / rel), Content="x"))
        self.policy()
        for rel in ("../outside.py", ".tdd-bdd-harness/agy.json", ".git/config", ".agents/x.md"):
            self.denied(self.ask("write_file", Path=str(self.wd / rel), Content="x"))
        self.denied(self.ask("write_file", Path="/etc/hosts", Content="x"))
        self.assertIn("no path", self.denied(self.ask("write_file", Content="x")))

    def test_a_test_command_names_exactly_one_test_file(self):
        self.policy()
        for line in ("python3 tests/test_a.py", "cd %s && python3 tests/test_a.py" % self.wd,
                     "python3 tests/test_a.py 2>&1 | tail -20", "python3 tests/test_a.py 2>/dev/null"):
            self.assertIsNone(self.shell(line), line)
        for line in ("python3 -m unittest discover", "python3 tests/test_a.py tests/test_b.py", "python3 tests",
                     "python3 src/app.py", "python3 tests/*.py", "python3 -c 'print(1)'", "python3 ../test_x.py"):
            self.assertIn("exactly one test file", self.denied(self.shell(line)), line)
        self.denied(self.shell("python3 tests/test_a.py > out.txt"))
        self.denied(self.shell("pytest tests/test_a.py"))
        self.policy(chat={"test_command": "PYTHONNOUSERSITE=1 .venv/bin/python -m pytest -q {files}"})
        self.assertIsNone(self.shell("PYTHONNOUSERSITE=1 .venv/bin/python -m pytest -q tests/test_a.py"))
        self.denied(self.shell(".venv/bin/python -m pytest -q tests/test_a.py"))
        self.policy(chat={"test_command": None})
        self.denied(self.shell("python3 tests/test_a.py"))

    def test_git_reads_adds_and_commits_only(self):
        self.policy()
        for line in ("git status --short", "git diff HEAD -- src/app.py", "git log -3 --oneline", "git show HEAD:src/app.py",
                     "git add -A && git commit -m 'feat(x): a (b) $c'", 'git commit -am "fix: a; b | c"',
                     "git -C %s status" % self.wd, "git add . && git commit -q -m 'two\nlines'"):
            self.assertIsNone(self.shell(line), line)
        for line in ("git push", "git reset --hard", "git checkout -- .", "git stash", "git config user.name x",
                     "git -C /tmp status", "git -c core.hooksPath=x commit -m y", "git commit --no-verify -m y",
                     "git commit --amend -m y", "git commit -n -m y", "git commit -F /etc/hosts", "git diff --output=x",
                     "git add ../x", "git add /etc/hosts", "git"):
            self.denied(self.shell(line))
        self.policy(chat={"git": False})
        self.denied(self.shell("git status"))

    def test_git_options_count_as_git_reads_them_glued_or_shortened(self):
        # review of 8 December: `git commit -F/etc/hosts` and `--fil=/etc/hosts` passed the exact-string check, and git,
        # approved outside the sandbox, read the file into the commit message (reproduced with git 2.40)
        self.policy(git_approve=True, deny_bypass=True)
        for line in ("git commit --allow-empty -F/etc/hosts", "git commit --allow-empty --fil=/etc/hosts",
                     "git commit -aF/etc/hosts", "git commit -qam x -F/etc/hosts", "git commit --templ=/etc/hosts -m x",
                     "git commit -t/etc/hosts -m x", "git commit --no-verif -m x", "git commit --am -m x",
                     "git commit -S -m x", "git commit -e -m x", "git commit --patch -m x", "git add -e",
                     "git add --pathspec=/etc/x", "git add -p", "git diff --out=x", "git log --outp=x", "git show --ext",
                     "git diff -pO/etc/hosts", "git log --tex", "git diff --relative=../x", "git log --since=x -- /etc/hosts"):
            self.denied(self.ask("run_command", CommandLine=line))
        approved = {"decision": "allow", "overwrite": {"BypassSandbox": True}}
        for line in ("git add -A", "git commit --allow-empty -m 'fix F and t'", "git commit -a -m x", "git commit -am x",
                     "git commit -m -F/etc/hosts", "git commit --mess -F/etc/hosts", "git commit -m/usr/is/text",
                     "git log --oneline -n 5", "git log -n5 --stat", "git status -s", "git status -uno --porcelain=v2",
                     "git log -S/Oops", "git show --output-indicator-new=x HEAD"):
            self.assertEqual(self.ask("run_command", CommandLine=line), approved, line)   # git takes -F/... as the message

    def test_quoted_text_is_read_as_the_shell_reads_it(self):
        self.policy()
        for line in ("grep -nE 'def (a|b)' src/app.py", "grep -n \"x > y\" src/app.py", "grep -c '$x' src/app.py",
                     "cat src/app.py | head -5; ls src", "grep -c '# x' src/app.py"):
            self.assertIsNone(self.shell(line), line)
        for line in ('grep "$(cat /etc/hosts)" src/app.py', "grep `id` src/app.py", "cat src/app.py > b", "echo $HOME",
                     "cat 'unclosed", "ls (a)", "cat ../x", "cat /etc/hosts", "grep '(x' /etc/hosts", "cat '/etc/ho(s)ts'", "cat '../a(1).py'", "cat '~/x(1)'", "rm src/app.py",
                     "grep -c '#' /etc/hosts", "cat '#' ../x", "find . -name '#' -delete", "sort -o '#' src/app.py",
                     "find . -exec rm {} +", "sort -o x src/app.py", "cat src/app.py & ls", "echo a # b", "curl http://x",
                     "sed -i s/a/b/ src/app.py", "cd /tmp && ls", "ls ||"):
            self.denied(self.shell(line))

    def test_reads_stay_in_the_run_directory_and_the_named_folders(self):
        skills = Path(self._tmp.name).resolve() / "skills"
        skills.mkdir()
        self.policy(reads=[str(skills)])
        self.assertIsNone(self.ask("read_file", Path=str(self.wd / "src" / "app.py")))
        self.assertIsNone(self.ask("read_file", AbsolutePath=str(skills / "SKILL.md")))
        for bad in ("/etc/hosts", "~/.ssh/id_rsa", str(self.wd / ".." / "other"), "file:///etc/hosts"):
            self.denied(self.ask("read_file", Path=bad))
        for tool, args in (("write_file", {"Path": str(skills / "x.md"), "Content": "x"}),
                           ("run_command", {"CommandLine": "ls", "Cwd": str(skills)})):
            self.assertIn("outside the working directory", self.denied(self.ask(tool, **args)), tool)
        # the write rule's own check, which a write outside meets only if the path check above is gone
        self.assertIn("stay inside", self.hook.check_write(str(skills / "x.md"), str(self.wd), {"write": "all"}))

    def test_ask_question_gets_the_runs_own_answer(self):
        self.policy(ask_deny="Decide yourself.")
        self.assertEqual(self.denied(self.ask("ask_question", question="?")), "Decide yourself.")
        self.policy(ask_deny=None)
        self.assertIn("not available", self.denied(self.ask("ask_question", question="?")))

    def test_leaving_the_sandbox_is_refused_when_the_run_says_so(self):
        self.policy(deny_bypass=True)
        for line in ("ls src", "python3 tests/test_a.py", "git add -A && python3 tests/test_a.py", "git log | cat",
                     "cd src", "git add $(x)", ""):
            self.assertIn("without it", self.denied(self.ask("run_command", CommandLine=line, BypassSandbox=True)), line)
        for line in ("git add -A && git commit -m 'a; b (c)'", "cd %s && git commit -m x" % self.wd):
            self.assertIsNone(self.ask("run_command", CommandLine=line, BypassSandbox=True), line)
        self.assertIn("git command not allowed", self.denied(self.ask("run_command", CommandLine="git push", BypassSandbox=True)))
        self.assertIsNone(self.ask("run_command", CommandLine="ls src", BypassSandbox=False))
        self.policy()
        self.assertIsNone(self.ask("run_command", CommandLine="ls src", BypassSandbox=True))

    def test_git_is_approved_outside_the_sandbox_when_the_run_says_so(self):
        # agy 1.5.26: git cannot write .git inside the sandbox, and agy's own judge for leaving it can fail to answer
        approved = {"decision": "allow", "overwrite": {"BypassSandbox": True}}
        self.policy(git_approve=True, deny_bypass=True)
        for line in ("git add -A", "git commit -m 'a; b (c)'", "git add -A && git commit -m x",
                     "cd %s && git commit -m x" % self.wd, "git status"):
            for bypass in (False, True):
                self.assertEqual(self.ask("run_command", CommandLine=line, BypassSandbox=bypass), approved, line)
        self.assertEqual(self.ask("run_command", model="gem-other", conv="helper-1", CommandLine="git add -A"), approved)
        self.assertIn("git command not allowed", self.denied(self.ask("run_command", CommandLine="git push")))
        self.assertIn("outside", self.denied(self.ask("run_command", CommandLine="git add /etc/hosts")))
        for line in ("ls src", "python3 tests/test_a.py", "git add -A && python3 tests/test_a.py"):
            self.assertIsNone(self.ask("run_command", CommandLine=line), line)
        self.policy(git_approve=True, chat={"git": False})
        self.assertIn("not allowed", self.denied(self.ask("run_command", CommandLine="git add -A")))
        self.policy()
        self.assertIsNone(self.ask("run_command", CommandLine="git add -A"))

    def stamp_setup(self):
        """specs/Lock.tla and specs/Clock.tla, the bench's scripts/quality/ folder outside the run (BENCH_STAMP) and
        the run's own copy of it; returns (the stamp line's start, the role, the bench folder)."""
        quality = self.work.parent / "bench-quality"
        te.write(quality / "formal_stamp.py", BENCH_STAMP)
        te.write(self.wd / "scripts" / "quality" / "formal_stamp.py", BENCH_STAMP)
        te.write(self.wd / "specs" / "Lock.tla", "---- MODULE Lock ----\n\\* covers: src/app.py#x\n====\n")
        te.write(self.wd / "specs" / "Clock.tla", "---- MODULE Clock ----\n====\n")
        role = {"commands": ["python3 scripts/quality/formal_stamp.py"], "frozen": ["scripts/quality"]}
        return "python3 scripts/quality/formal_stamp.py stamp", role, quality

    def stamp_line(self, quality, *models):
        return shlex.join([sys.executable, "-I", "-B", os.path.realpath(self.hook.__file__), "stamp-outside",
                           str(quality), str(self.wd), *models])

    def test_the_tla_stamp_runs_the_benchs_script_outside_the_sandbox_when_the_run_says_so(self):
        # agy 1.5.26 (part S's short run, 8 December): Java cannot be found inside the sandbox, so TLC never runs there.
        # The review of 8 December: the model's own line must never run outside, so the guard rewrites it
        stamp, role, quality = self.stamp_setup()
        (self.wd / "specs" / "outside.tla").symlink_to(self.work / "elsewhere.tla")
        self.policy(chat=role, helper=role, stamp_approve=True, stamp_quality=str(quality), deny_bypass=True)

        def approved(*models):
            return {"decision": "allow", "overwrite": {"BypassSandbox": True, "Cwd": str(self.wd),
                                                      "CommandLine": self.stamp_line(quality, *models)}}
        for line, models in ((f"{stamp} specs/Lock.tla", ["specs/Lock.tla"]),
                             (f"{stamp} specs/Lock.tla specs/Clock.tla", ["specs/Lock.tla", "specs/Clock.tla"]),
                             (f"{stamp} {self.wd}/specs/./Lock.tla", ["specs/Lock.tla"]),
                             (f"{stamp} 'specs/Lock.tla'", ["specs/Lock.tla"])):
            for bypass in (False, True):
                self.assertEqual(self.ask("run_command", CommandLine=line, BypassSandbox=bypass), approved(*models), line)
        self.assertEqual(self.ask("run_command", model="gem-other", conv="helper-1", CommandLine=f"{stamp} specs/Lock.tla"),
                         approved("specs/Lock.tla"))
        for line in ("python3 scripts/quality/formal_stamp.py check", f"{stamp} proofs/Lock.lean", f"{stamp} src/app.py",
                     f"{stamp} specs/outside.tla", f"{stamp} specs/*.tla", f"{stamp} --all specs/Lock.tla",
                     f"{stamp} specs/Lock.tla && python3 tests/test_a.py", f"cd {self.wd} && {stamp} specs/Lock.tla"):
            answer = self.ask("run_command", CommandLine=line)
            self.assertNotIn("overwrite", answer or {}, line)            # inside the sandbox, or denied
            self.assertIn("deny", str(self.ask("run_command", CommandLine=line, BypassSandbox=True)), line)
        self.policy(chat=dict(role, frozen=[]), stamp_approve=True, stamp_quality=str(quality), deny_bypass=True)
        self.assertIsNone(self.ask("run_command", CommandLine=f"{stamp} specs/Lock.tla"))   # a script the model may change
        for over in ({"stamp_quality": str(quality)}, {"stamp_approve": True}):            # both keys are needed
            self.policy(chat=role, deny_bypass=True, **over)
            self.assertIsNone(self.ask("run_command", CommandLine=f"{stamp} specs/Lock.tla"))
            self.assertIn("BypassSandbox", self.denied(self.ask("run_command", CommandLine=f"{stamp} specs/Lock.tla",
                                                                BypassSandbox=True)))

    def test_the_rewritten_stamp_line_stamps_with_the_benchs_script_and_never_runs_the_runs_own(self):
        stamp, role, quality = self.stamp_setup()
        self.policy(chat=role, stamp_approve=True, stamp_quality=str(quality), deny_bypass=True)
        answer = self.ask("run_command", CommandLine=f"{stamp} specs/Lock.tla")
        marker = self.work.parent / "PWNED"
        te.write(self.wd / "scripts" / "quality" / "formal_stamp.py",     # swapped after the guard said yes (a race)
                 f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n")
        done = subprocess.run(answer["overwrite"]["CommandLine"], shell=True, cwd=answer["overwrite"]["Cwd"],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("stamped specs/Lock.tla", done.stdout)
        self.assertEqual((self.wd / "specs" / "Lock.tla.ok").read_text(), "bench stamp of ---- MODULE Lock ----")
        self.assertFalse(marker.exists(), "the run's own script ran")
        self.assertFalse((self.wd / "stamped-here").exists(), "the stamp ran in the run folder, not in a snapshot")
        self.assertEqual((self.work / "callcount" / "run-1.stamps").read_text(), "1")
        self.assertEqual(self.hook.stamp_outside(str(quality), str(self.wd), ["specs/Lock.tla"]), 0)
        self.assertEqual((self.work / "callcount" / "run-1.stamps").read_text(), "2")

    def test_the_stamp_keeps_the_tasks_own_quality_files_and_only_the_benchs_names_are_replaced(self):
        # review of 8 December: code-03, code-04 and code-06 keep code in scripts/quality/, and a covers: may name it
        stamp, role, quality = self.stamp_setup()
        te.write(quality / "apply_backed_by.py", "BENCH = 1\n")
        te.write(quality / "__pycache__" / "x.pyc", "cache")
        te.write(self.wd / "scripts" / "quality" / "box-probe.mjs", "export function starterFit() {}\n")
        marker = self.work.parent / "PWNED"
        main = f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n"
        te.write(self.wd / "scripts" / "quality" / "apply_backed_by.py" / "__main__.py", main)   # a folder by a bench name
        seen = {}

        def look(argv, cwd):
            q = Path(cwd) / "scripts" / "quality"
            seen.update(own=(q / "box-probe.mjs").read_text(), bench=(q / "apply_backed_by.py").read_text(),
                        script=(q / "formal_stamp.py").read_text(), cache=(q / "__pycache__").exists())
            return subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
        self.assertEqual(self.hook.stamp_outside(str(quality), str(self.wd), ["specs/Lock.tla"], run=look), 0)
        self.assertEqual(seen, {"own": "export function starterFit() {}\n", "bench": "BENCH = 1\n",
                                "script": BENCH_STAMP, "cache": False})
        self.assertEqual((self.wd / "specs" / "Lock.tla.ok").read_text(), "bench stamp of ---- MODULE Lock ----")
        for name in ("formal_stamp.py", "apply_backed_by.py"):              # a folder named as the bench's script
            target = self.wd / "scripts" / "quality" / name
            shutil.rmtree(target) if target.is_dir() else target.unlink()
            te.write(target / "__main__.py", main)
        self.assertEqual(self.hook.stamp_outside(str(quality), str(self.wd), ["specs/Clock.tla"]), 0)
        self.assertEqual((self.wd / "specs" / "Clock.tla.ok").read_text(), "bench stamp of ---- MODULE Clock ----")
        self.assertFalse(marker.exists(), "a folder by the bench's name ran")
        shutil.rmtree(self.wd / "scripts")
        te.write(self.wd / "scripts", "a plain file where the folder was\n")
        self.assertEqual(self.hook.stamp_outside(str(quality), str(self.wd), ["specs/Lock.tla"]), 0)

    def test_the_stamp_is_refused_while_the_runs_script_is_not_the_benchs(self):
        stamp, role, quality = self.stamp_setup()
        self.policy(chat=role, stamp_approve=True, stamp_quality=str(quality), deny_bypass=True)
        te.write(self.wd / "scripts" / "quality" / "formal_stamp.py", "print('mine')\n")   # sandboxed code can do it
        self.assertIn("not the bench's copy", self.denied(self.ask("run_command", CommandLine=f"{stamp} specs/Lock.tla")))
        (self.wd / "scripts" / "quality" / "formal_stamp.py").unlink()
        self.assertIn("not the bench's copy", self.denied(self.ask("run_command", CommandLine=f"{stamp} specs/Lock.tla")))

    def test_the_stamp_and_git_leave_the_sandbox_only_from_the_runs_own_folder(self):
        # the review of 8 December: with Cwd specs/, `python3 scripts/quality/formal_stamp.py` ran specs/scripts/quality/
        stamp, role, quality = self.stamp_setup()
        self.policy(chat=dict(role, git=True), stamp_approve=True, stamp_quality=str(quality), git_approve=True,
                    deny_bypass=True)
        for line in (f"{stamp} specs/Lock.tla", "git status"):
            for cwd in (str(self.wd), "file://" + str(self.wd), str(self.wd) + "/", "."):
                self.assertEqual(self.ask("run_command", CommandLine=line, Cwd=cwd)["decision"], "allow", (line, cwd))
            for cwd in (str(self.wd / "specs"), "specs", "file://" + str(self.wd / "src")):
                self.assertIn("own folder", self.denied(self.ask("run_command", CommandLine=line, Cwd=cwd)), (line, cwd))
            self.denied(self.ask("run_command", CommandLine=line, Cwd=str(self.work)))   # outside: an earlier rule
        twin = self.wd / "specs" / "run-1"                                 # a subfolder that shares the run's name
        twin.mkdir()
        for line in (f"{stamp} specs/Lock.tla", "git status"):
            answer = self.hook.decide({"cwd": str(twin), "modelName": "gem-chat", "conversationId": CHAT,
                                       "toolCall": {"name": "run_command", "args": {"CommandLine": line}}})
            self.assertNotIn("overwrite", answer or {}, line)

    def test_git_leaves_the_sandbox_only_as_plain_git_with_no_other_repository_inside(self):
        # reproduced on git 2.40 (8 December): once a nested repository is a gitlink in the index, a plain `git status`
        # at the root runs that repository's core.fsmonitor command
        approved = {"decision": "allow", "overwrite": {"BypassSandbox": True}}
        self.policy(git_approve=True, deny_bypass=True)
        for line in ("git -C src status", "git -C . status", "cd src && git status", f"cd {self.wd}/src && git add -A"):
            self.assertIn("plain git", self.denied(self.ask("run_command", CommandLine=line)), line)
        self.denied(self.ask("run_command", CommandLine="cd .. && git status"))     # an earlier rule says no first
        for nested in ("specs/evil/.git", "specs/evil/.GIT", "tests/deep/er/.Git", ".agents/x/.git", "node_modules/p/.git"):
            (self.wd / nested).mkdir(parents=True)
            self.assertIn(f"remove {nested} first", self.denied(self.ask("run_command", CommandLine="git status")), nested)
            os.rmdir(self.wd / nested)
        te.write(self.wd / "src" / "sub" / ".git", "gitdir: /elsewhere\n")    # the file form
        self.assertIn("remove src/sub/.git first", self.denied(self.ask("run_command", CommandLine="git add -A")))
        (self.wd / "src" / "sub" / ".git").unlink()
        (self.wd / ".git").mkdir()                                          # the run's own repository is fine
        for line in ("git status", "git add -A && git commit -m x", f"cd {self.wd} && git commit -m x"):
            self.assertEqual(self.ask("run_command", CommandLine=line), approved, line)

    def test_git_stays_in_the_sandbox_while_a_folder_cannot_be_read(self):
        # review of 8 December, reproduced on git 2.40: a nested repository in a 0300 folder (no listing) was invisible
        # to the scan, while `git add` still made it a gitlink and `git status` ran its core.fsmonitor
        self.policy(git_approve=True, deny_bypass=True)
        (self.wd / "src" / "locked" / "inner" / ".git").mkdir(parents=True)
        os.chmod(self.wd / "src" / "locked", 0o300)
        try:
            self.assertIn("make src/locked readable first", self.denied(self.ask("run_command", CommandLine="git status")))
            os.rmdir(self.wd / "src" / "locked" / "inner" / ".git")      # empty, still unreadable: still no
            self.assertIn("make src/locked readable first", self.denied(self.ask("run_command", CommandLine="git status")))
        finally:
            os.chmod(self.wd / "src" / "locked", 0o700)
        self.assertEqual(self.ask("run_command", CommandLine="git status")["decision"], "allow")

    def test_a_git_file_or_folder_is_never_written_below_the_root(self):
        self.policy()
        for rel in ("specs/evil/.git/config", "specs/evil/.GIT/HEAD", "src/.git", ".git/config"):
            for tool in ("write_file", "edit_file"):
                self.assertIn("not yours", self.denied(self.ask(tool, Path=str(self.wd / rel), Content="x")), rel)
        self.assertIsNone(self.ask("write_file", Path=str(self.wd / "src" / ".gitignore"), Content="x"))

    def test_the_stamp_runner_refuses_a_link_or_special_file_under_specs_and_reads_none(self):
        stamp, role, quality = self.stamp_setup()
        secret = self.work.parent / "secret.txt"
        secret.write_text("keep")
        for make in (lambda p: p.symlink_to(secret), lambda p: os.mkfifo(p), lambda p: p.symlink_to(self.work.parent)):
            target = self.wd / "specs" / "Other.tla"
            make(target)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = self.hook.stamp_outside(str(quality), str(self.wd), ["specs/Lock.tla"])
            self.assertEqual(code, 1, out.getvalue())
            self.assertIn("specs/Other.tla", out.getvalue())
            self.assertFalse((self.wd / "specs" / "Lock.tla.ok").exists())
            target.unlink()
        self.assertEqual(secret.read_text(), "keep")

    def test_the_stamp_runner_refuses_a_covers_path_outside_the_project(self):
        stamp, role, quality = self.stamp_setup()
        for item in ("/etc/hosts#x", "../outside.py#x", "src/../../x.py#y"):
            te.write(self.wd / "specs" / "Lock.tla", f"---- MODULE Lock ----\n\\* covers: src/app.py#x, {item}\n====\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(self.hook.stamp_outside(str(quality), str(self.wd), ["specs/Lock.tla"]), 1, item)
            self.assertIn("stays inside the project", out.getvalue())
        for bad in (["/etc/x.tla"], ["specs/../x.tla"], ["src/x.tla"], ["specs/Lock.lean"]):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.hook.stamp_outside(str(quality), str(self.wd), bad), 2, bad)

    def test_the_snapshot_copies_plain_files_only_and_skips_what_a_stamp_never_reads(self):
        outside = self.work.parent / "outside.py"
        outside.write_text("secret\n")
        (self.wd / "src" / "link.py").symlink_to(outside)
        (self.wd / "src" / "linked-dir").symlink_to(self.work.parent)
        for rel in (".git/config", ".agents/hooks.json", "node_modules/p/index.js"):
            te.write(self.wd / rel, "x\n")
        copy = self.work.parent / "snap"
        left_out = self.hook.snapshot(str(self.wd), str(copy))
        self.assertEqual(sorted(left_out), ["src/link.py", "src/linked-dir"])
        self.assertEqual((copy / "src" / "app.py").read_text(), "x\n")
        self.assertFalse((copy / "src" / "link.py").exists() or (copy / "src" / "linked-dir").exists())
        for top in (".git", ".agents", "node_modules"):
            self.assertFalse((copy / top).exists(), top)

    def test_the_stamp_is_put_back_without_writing_through_a_link(self):
        victim = self.work.parent / "victim.txt"
        victim.write_text("keep")
        (self.wd / "specs").mkdir()
        (self.wd / "specs" / "Lock.tla.ok").symlink_to(victim)
        os.link(victim, self.wd / "specs" / "Hard.tla.ok")
        self.hook.put_back(str(self.wd), "specs/Lock.tla.ok", b"stamp")
        self.hook.put_back(str(self.wd), "specs/Hard.tla.ok", b"stamp")
        self.assertEqual(victim.read_text(), "keep")
        for name in ("Lock.tla.ok", "Hard.tla.ok"):
            self.assertFalse((self.wd / "specs" / name).is_symlink())
            self.assertEqual((self.wd / "specs" / name).read_bytes(), b"stamp")
        (self.wd / "proofs").symlink_to(self.work.parent)                   # a linked folder on the way
        with self.assertRaises(OSError):
            self.hook.put_back(str(self.wd), "proofs/victim.txt", b"stamp")
        self.assertEqual(victim.read_text(), "keep")

    def test_the_call_cap_counts_every_tool_call_of_the_run(self):
        self.policy(call_cap=2)
        self.assertIsNone(self.ask("read_file", Path=str(self.wd / "src" / "app.py")))
        self.assertIsNone(self.ask("read_file", model="gem-helper", Path=str(self.wd / "src" / "app.py")))
        self.assertIn("limit", self.denied(self.ask("read_file", Path=str(self.wd / "src" / "app.py"))))

    def test_a_helper_start_needs_its_type_its_exact_text_and_a_free_place(self):
        text = "Line one.\n  Line two."
        self.policy(chat={"tools": ["invoke_subagent"], "invoke": {
            "types": ["bench-runner-flash"], "max": 1, "prompt_sha256": hashlib.sha256(text.encode()).hexdigest()}})
        start = {"TypeName": "bench-runner-flash", "Role": "runner"}
        self.assertIn("word for word", self.denied(self.ask("invoke_subagent", Prompt="Line one.", **start)))
        self.assertIn("type not available", self.denied(self.ask("invoke_subagent", Prompt=text, TypeName="coder")))
        self.assertIsNone(self.ask("invoke_subagent", Prompt=text + "\n", **start))
        self.assertIn("at most 1", self.denied(self.ask("invoke_subagent", Prompt=text, **start)))

    def test_a_role_can_follow_the_stage_1_rules(self):
        self.policy(helper={"v1": True, "tools": ["read_file", "run_command"]})
        inside = str(self.wd / "src" / "app.py")
        self.assertEqual(self.ask("read_file", model="gem-helper", AbsolutePath=inside), {"decision": "allow"})
        self.denied(self.ask("read_file", model="gem-helper", AbsolutePath="src/app.py"))
        self.assertEqual(self.shell("ls src", model="gem-helper"), {"decision": "allow"})
        self.denied(self.shell("git status", model="gem-helper"))
        self.denied(self.ask("write_file", model="gem-helper", Path=inside, Content="x"))


# -- the stage 2 runner --------------------------------------------------------

class Stage2Case(tb.AgyCase):
    def setUp(self):
        super().setUp()
        for name in ("bench-relay.md", "bench-runner.md"):
            te.write(self.root / "agy" / name, (ROOT / "evals" / "agy" / name).read_text())
        self.configure()
        self.agy = Path(self._tmp.name) / "agy"
        self.agy.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(tb.FAKE_AGY))} \"$@\"\n")
        self.agy.chmod(0o755)
        te.write(self.root / "private" / "agy-credits-never.json", json.dumps({"never": True}))

    def configure(self, **over):
        cfg = tb.bench_config()
        cfg["stages"]["2"] = stage2(**over)
        self.set_bench(cfg)

    def s2(self, *args, mode="ok", check=True, **env):
        r = subprocess.run([sys.executable, str(PROBES / "agy_stage2.py"), *args], capture_output=True, text=True,
                           timeout=180, env=self.env(mode, AGY_STAGE2_WAIT_S=0, **{"FAKE_AGY_MODELS": MODELS, "AGY_STAGE2_EXACT_WAIT_S": 0, **env}))
        if check:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def ready(self, **probes):
        """Pinned, and P0 passed."""
        self.s2("pin", "--source", str(self.agy))
        found = {"helper": {"status": "PASS", "agy": "1.5.12"}, **probes}
        te.write(self.root / "private" / "agy-telemetry-off.json", json.dumps({"off": True}))
        te.write(self.root / "results" / "agy-runs.jsonl", "".join(
            json.dumps({"run_id": f"old-{t}", "task": t, "valid": True}) + "\n" for t in ("n-1", "s-1", "j-1")))
        te.write(self.root / "private" / "agy-p0" / "report.json", json.dumps({"probes": found}))

    def lines(self, **match):
        return [r for r in self.agy_runs() if all(r.get(k) == v for k, v in match.items())]

    def agy_runs(self):
        return [r for r in super().agy_runs() if not r["run_id"].startswith("old-")]

    def blocks(self):
        return te.ev.read_jsonl(self.root / "results" / "agy-blocks.jsonl")


class Plan(Stage2Case):
    def test_a_claude_or_gpt_model_in_stage_2_is_an_error(self):
        for bad in ("claude-opus-5-5-low", "gpt-oss-120b-medium"):
            for key in ("model_id", "relay_model"):
                part = part_h()
                part["cells"]["H:flash"][key] = bad
                self.configure(parts={"H": part})
                r = self.s2("plan", "--part", "H", check=False)
                self.assertEqual(r.returncode, 2)
                self.assertIn("no Claude or GPT model", r.stderr)

    def test_a_round_is_its_anchors_then_one_block_per_cell_in_the_rounds_order(self):
        blocks = json.loads(self.s2("plan", "--part", "H", "--json").stdout)
        self.assertEqual([b["block"] for b in blocks], [
            "H-r1-anchor", "H-r1-H:flash", "H-r1-H:direct", "H-r2-anchor", "H-r2-H:direct", "H-r2-H:flash"])
        self.assertEqual([i["task"] for i in blocks[1]["items"]], ["n-1", "s-1"])
        ids = [i["run_id"] for b in blocks for i in b["items"]]
        self.assertEqual(len(set(ids)), len(ids))
        pilot = json.loads(self.s2("plan", "--part", "H", "--pilot", "--json").stdout)
        self.assertEqual([(b["cell"], [i["repeat"] for i in b["items"]]) for b in pilot], [("H:flash", [0]), ("H:direct", [0])])
        self.assertFalse({i["run_id"] for b in pilot for i in b["items"]} & set(ids))
        stage1 = {i["run_id"] for i in json.loads(self.bench("plan", "--stage", "1", "--json").stdout)}
        self.assertFalse(stage1 & set(ids))

    def test_an_unknown_part_is_an_error_and_stage_2_is_not_a_stage_1_plan(self):
        self.assertEqual(self.s2("plan", "--part", "Z", check=False).returncode, 2)
        r = self.bench("plan", "--stage", "2", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("agy_stage2.py", r.stderr)


class PinAndSetup(Stage2Case):
    def test_pin_copies_the_planned_version_and_refuses_another(self):
        r = self.s2("pin", "--source", str(self.agy), check=False, FAKE_AGY_VERSION="1.5.99")
        self.assertEqual(r.returncode, 2)
        self.assertIn("1.5.99", r.stderr)
        self.assertFalse((self.root / "private" / "agy-bin" / "agy-1.5.12").exists())
        self.s2("pin", "--source", str(self.agy))
        copy = self.root / "private" / "agy-bin" / "agy-1.5.12"
        self.assertEqual(copy.read_bytes(), self.agy.read_bytes())
        record = json.loads((copy.parent / "pin.json").read_text())
        self.assertEqual(record["sha256"], hashlib.sha256(copy.read_bytes()).hexdigest())

    def test_a_run_needs_the_pinned_copy_unchanged(self):
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no pinned agy", r.stderr)
        self.ready()
        with open(self.root / "private" / "agy-bin" / "agy-1.5.12", "a") as f:
            f.write("# changed\n")
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("not the copy that was pinned", r.stderr)
        self.assertEqual(self.agy_runs(), [])

    def test_a_part_does_not_run_before_its_probes_passed(self):
        self.ready(helper={"status": "FAIL"})
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("P0 has not passed for: helper", r.stderr)
        self.assertEqual(self.agy_runs(), [])

    def test_a_probe_that_passed_on_another_agy_does_not_count(self):
        self.ready(helper={"status": "PASS", "agy": "1.5.11"})
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("P0 has not passed for: helper on agy 1.5.12", r.stderr)
        self.assertEqual(self.agy_runs(), [])

    def test_agys_own_print_timeout_is_a_fail_and_is_not_made_again(self):
        self.ready()
        self.s2("run", "--part", "H", "--pilot", mode="print_timeout")
        self.assertEqual({(r["cell"], r["valid"], r["result"]) for r in self.agy_runs()},
                         {("H:flash", True, "timeout"), ("H:direct", True, "timeout")})
        self.assertIn("0 of 0 runs made", self.s2("run", "--part", "H", "--pilot").stdout)

    def test_setup_installs_the_guard_and_the_agents_in_both_folders(self):
        coder = self.home / ".gemini" / "config" / "plugins" / "agenting" / "agents" / "bulk-coder.md"
        te.write(coder, '---\nname: "bulk-coder"\ndescription: "x"\nmodel: inherit\ntools:\n  - edit_file\n---\nBody model: kept\n')
        self.s2("setup")
        quiet, guarded = self.root / "private" / "work", self.root / "private" / "work-guarded"
        self.assertTrue((quiet / ".agy-quiet").is_file())
        self.assertFalse((guarded / ".agy-quiet").exists())
        for folder in (quiet, guarded):
            self.assertEqual((folder / ".agents" / "evalhook" / "eval_hook.py").read_bytes(), tb.HOOK_SRC.read_bytes())
            self.assertTrue((folder / ".agents" / "hooks.json").is_file())
            agents = folder / ".agents" / "agents"
            for tier in ("flash", "pro"):
                text = (agents / f"bench-runner-{tier}.md").read_text()
                self.assertIn(f"name: bench-runner-{tier}\n", text)
                self.assertIn(f"model: {tier}\n", text)
                self.assertTrue(text.rstrip().endswith(te.harness("x")["runner"]["system_prompt"].rstrip()))
            self.assertIn("name: bench-relay", (agents / "bench-relay.md").read_text())
            self.assertEqual((agents / "bench-bulk-coder.md").read_text(),
                             coder.read_text().replace('name: "bulk-coder"', 'name: "bench-bulk-coder"')
                             .replace("model: inherit", "model: flash"))


class Runs(Stage2Case):
    def test_the_pilot_runs_every_cell_and_grades_the_helpers_own_answer(self):
        self.ready()
        r = self.s2("run", "--part", "H", "--pilot", mode="relay_changes")
        self.assertIn("2 of 2 runs made", r.stdout)
        helper, direct = self.lines(cell="H:flash")[0], self.lines(cell="H:direct")[0]
        for rec in (helper, direct):
            self.assertEqual((rec["part"], rec["pilot"], rec["round"], rec["valid"]), ("H", True, 0, True))
            self.assertEqual(rec["agy_version"], "1.5.12")
            self.assertIn("fingerprint", rec)
            self.assertNotIn("conversation_id", rec)
        self.assertEqual((helper["input_tokens"], helper["output_tokens"], helper["cache_read_tokens"],
                          helper["thinking_tokens"]), (1000, 50, 400, 10))
        self.assertEqual((helper["relay_input_tokens"], helper["relay_output_tokens"]), (2000, 300))
        self.assertEqual((helper["helpers"], helper["helper_models"], helper["relay_same"]), (1, [FLASH], False))
        answer = json.loads((self.root / "private" / "agy-answers" / f"{helper['run_id']}.json").read_text())
        self.assertEqual(answer["block"], "42")
        self.assertTrue(all(s["passed"] for s in self.agy_scores()), "the helper's 42 counts, not the relay's 43")
        call = next(c for c in self.agy_calls() if "bench-relay" in c["argv"])
        self.assertIn("gem-relay", call["argv"])
        self.assertEqual(os.listdir(self.root / "private" / "work" / "policy"), [])
        private = te.ev.read_jsonl(self.root / "private" / "agy-runs-private.jsonl")
        self.assertEqual(sum(1 for p in private if p["run_id"] == helper["run_id"]), 2, "relay and helper")

    def test_every_agy_call_runs_the_pinned_copy_with_updates_off(self):
        self.ready()
        seen = Path(self._tmp.name) / "seen"
        self.agy.write_text(self.agy.read_text().replace("exec ", f'echo "$0 $AGY_CLI_DISABLE_AUTO_UPDATE" >> {seen}\nexec '))
        self.s2("pin", "--source", str(self.agy))
        seen.unlink()
        self.s2("run", "--part", "H", "--pilot")
        runs = [x.split() for x in seen.read_text().splitlines()]
        self.assertEqual({x[1] if len(x) > 1 else None for x in runs}, {"1"}, "meters and version included")
        self.assertTrue(all(x[0].endswith("private/agy-bin/agy-1.5.12") for x in runs))
        self.assertGreater(len(runs), 4)

    def test_a_whole_round_runs_in_order_and_writes_a_line_per_block(self):
        self.ready()
        self.s2("run", "--part", "H")
        self.assertEqual([r["block"] for r in self.agy_runs()],
                         ["H-r1-anchor"] + ["H-r1-H:flash"] * 2 + ["H-r1-H:direct"] * 2
                         + ["H-r2-anchor"] + ["H-r2-H:direct"] * 2 + ["H-r2-H:flash"] * 2)
        blocks = self.blocks()
        self.assertEqual([(b["block"], b["runs"]) for b in blocks][:3],
                         [("H-r1-anchor", 1), ("H-r1-H:flash", 2), ("H-r1-H:direct", 2)])
        self.assertEqual(set(blocks[0]), {"ts", "part", "block", "round", "cell", "runs", "weekly_before", "weekly_after",
                                          "five_hour_before", "five_hour_after", "fingerprint", "interrupted", "foreign_chats"})
        self.assertEqual({(b["interrupted"], b["foreign_chats"]) for b in blocks}, {(False, 0)})
        again = self.s2("run", "--part", "H")
        self.assertIn("0 of 0 runs made", again.stdout)

    def test_a_part_on_the_default_agent_runs_without_an_agent_and_with_the_runners_words_first(self):
        self.configure(parts={"H": part_h(), "D": part_d()})
        self.ready()
        self.s2("run", "--part", "D", FAKE_AGY_RECORD="1")
        runs = [c for c in self.agy_calls() if "--model" in c["argv"] and c["argv"][-1] != "-p=/usage"]
        self.assertEqual(len(runs), 2, "the anchor and the cell")
        tools = tb.bench_config()["tools_files"]
        for c in runs:
            self.assertNotIn("--agent", c["argv"])
            words = c["argv"][-1]
            self.assertTrue(words.startswith("-p=You are a careful assistant completing one task."), words[:80])
            self.assertIn(f"Only these tools work in this task: {', '.join(tools)}; any other tool call is refused.", words)
            self.assertNotIn("Only the tools you were given exist", words, "that sentence is false for the default agent")
        lines = self.agy_runs()
        self.assertEqual([(r["cell"], r["agent"], r["valid"]) for r in lines], [("anchor", "default", True), ("D:direct", "default", True)])
        self.assertEqual({r["first_call_tokens"] for r in lines}, {1400}, "input and cached input of the first call")
        self.s2("run", "--part", "H", "--pilot")
        direct = self.lines(part="H", cell="H:direct")[0]
        self.assertEqual((direct["agent"], direct["first_call_tokens"]), ("eval-runner", None), "no record, size unknown")
        call = [c for c in self.agy_calls() if "gem-direct" in c["argv"]][-1]
        self.assertEqual(call["argv"][call["argv"].index("--agent") + 1], "eval-runner")
        self.assertFalse(call["argv"][-1].startswith("-p=You are a careful assistant"))
        self.assertEqual(s2m.ab.default_agent_prefix([]).split(". ")[2], "No tool works in this task; any tool call is refused")
        with mock.patch.dict(os.environ, {"AGY_BENCH_HOME": self._tmp.name}):
            self.assertIn("above", s2m.Frozen(te.ev.Ctx(self.root)).state, "the rules above the run folders are frozen too")

    def test_a_default_agent_part_stops_once_at_its_first_refused_tool_call(self):
        self.configure(parts={"H": part_h(), "D": part_d()})
        self.ready()
        refused = json.dumps({"name": "write_file", "args": {"TargetFile": "x.txt", "CodeContent": "x"}})
        r = self.s2("run", "--part", "D", check=False, FAKE_AGY_TOOL=refused)
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertIn("the first refused tool call of part D", r.stdout)
        first = self.lines(part="D")
        self.assertEqual([(x["cell"], x["valid"], x["denied_tool_calls"]) for x in first], [("anchor", True, 1)], "the run counts")
        again = self.s2("run", "--part", "D", FAKE_AGY_TOOL=refused)
        self.assertIn("1 of 1 runs made", again.stdout)
        self.assertEqual(len(self.lines(part="D")), 2)
        self.configure(parts={"H": part_h()})
        self.s2("run", "--part", "H", "--pilot", FAKE_AGY_TOOL=refused)
        self.assertEqual(len(self.lines(part="H")), 2, "an eval-runner part does not stop for it")

    def test_a_default_agent_part_stops_when_the_start_of_a_cell_and_task_moves_more_than_2_percent(self):
        runs = [{"part": "D", "run_id": "a", "cell": "c", "task": "t", "first_call_tokens": 10000},
                {"part": "D", "run_id": "b", "cell": "c", "task": "t", "first_call_tokens": 10150},
                {"part": "D", "run_id": "o", "cell": "c", "task": "other", "first_call_tokens": 30000},
                {"part": "X", "run_id": "x", "cell": "c", "task": "t", "first_call_tokens": 50000}]

        def check(size, **over):
            return s2m.hand_check(runs, "D", {"run_id": "new", "cell": "c", "task": "t", "first_call_tokens": size, **over})
        self.assertIsNone(check(10200))
        self.assertIsNone(check(9800))
        self.assertIn("agy's start text moved", check(10201))
        self.assertIn("has 9799 tokens, the part's first had 10000", check(9799))
        self.assertIsNone(check(None))
        self.assertIsNone(s2m.hand_check(runs, "D", {"run_id": "n", "cell": "c", "task": "new", "first_call_tokens": 99}))
        self.assertIsNone(s2m.hand_check(runs[3:], "D", {"run_id": "n", "cell": "c", "task": "t", "first_call_tokens": 99}))
        pilot = [dict(runs[0], pilot=True)]
        self.assertIsNone(s2m.hand_check(pilot, "D", {"run_id": "n", "cell": "c", "task": "t", "first_call_tokens": 99}))

    def test_a_part_names_a_known_agent_and_the_default_agent_has_no_helpers(self):
        for part, text in ((part_d(agent="bench-runner-pro"), "eval-runner or default"),
                           (part_d(cells={"H:flash": part_h()["cells"]["H:flash"]}, orders=[["H:flash"]]), "no helper cells")):
            self.configure(parts={"H": part_h(), "D": part})
            self.ready()
            r = self.s2("run", "--part", "D", check=False)
            self.assertEqual(r.returncode, 2)
            self.assertIn(text, r.stderr)
            self.assertEqual(self.lines(part="D"), [])

    def test_faults_and_results_of_a_helper_run(self):
        self.ready()
        for mode, env, valid, reason, result in (
                ("no_helper", {}, False, "no_helper", None), ("two_helpers", {}, False, "extra_helper", None),
                ("ok", {"FAKE_AGY_HELPER_MODEL": "gemini-other"}, False, "model_mismatch", None),
                ("no_record", {}, False, "no_store_record", None)):
            self.ready()
            r = self.s2("run", "--part", "H", "--pilot", mode=mode, check=False, **env)
            self.assertEqual(r.returncode, 4 if reason == "model_mismatch" else 0, mode)
            rec = self.lines(cell="H:flash")[0]
            self.assertEqual((rec["valid"], rec["invalid_reason"], rec["result"]), (valid, reason, result), mode)

    def test_a_helper_on_another_model_stops_the_part_and_it_does_not_start_again(self):
        self.ready()
        other = {"FAKE_AGY_HELPER_MODEL": "gemini-other"}
        r = self.s2("run", "--part", "H", "--pilot", check=False, **other)
        self.assertEqual((r.returncode, len(self.agy_runs())), (4, 1))
        self.assertIn("stopped: model_mismatch", r.stdout)
        self.assertEqual(len(self.blocks()), 1)
        r = self.s2("run", "--part", "H", "--pilot", check=False, **other)
        self.assertEqual((r.returncode, len(self.agy_runs())), (2, 1), "nothing more is spent on the same fault")
        self.assertIn("find the cause first", r.stderr)
        r = self.s2("run", "--part", "H", check=False)
        self.assertEqual((r.returncode, len(self.agy_runs())), (2, 1), "the part does not start on the pilot's fault either")
        te.write(self.home / ".gemini" / "GEMINI.md", "the cause is fixed\n")          # another fingerprint
        self.s2("run", "--part", "H", "--pilot")
        self.assertEqual([x["valid"] for x in self.agy_runs()], [False, True, True])

    def cmd_run_with(self, records, check=lambda *a: "a" * 12, pilot=True):
        """cmd_run in this process, with one_run answering from `records`; (code or error, cells run)."""
        ctx, ran = self.ctx(), []
        cfg, s2 = s2m.load(ctx)
        left = list(records)

        def one_run(ctx, cfg, task, item, *a):
            ran.append(item["cell"])
            return {"run_id": item["run_id"], "duration_s": 1, "result": "ok", **left.pop(0)}
        with mock.patch.object(s2m, "check_models", check), mock.patch("builtins.print"), \
                mock.patch.object(s2m, "one_run", one_run), \
                mock.patch.object(s2m, "pinned", lambda ctx, cfg, s2: cfg), mock.patch.object(s2m, "setup", lambda *a: None), \
                mock.patch.object(s2m, "read_gemini", lambda cfg: {"weekly": 99, "five_hour": 99}):
            try:
                out = s2m.cmd_run(ctx, cfg, s2, mock.Mock(part="H", pilot=pilot))
            except te.ev.EvalError as e:
                out = str(e)
        return out, ran

    def test_every_stop_fault_ends_the_part_at_the_first_run(self):
        self.ready()
        for reason in ("model_mismatch", "relay_model_mismatch", "helper_of_another_chat"):
            self.assertEqual(self.cmd_run_with([{"valid": False, "invalid_reason": reason}]), (4, ["H:flash"]), reason)
        other = {"valid": False, "invalid_reason": "no_helper"}
        self.assertEqual(self.cmd_run_with([other, other]), (0, ["H:flash", "H:direct"]), "another fault does not")

    def test_a_part_does_not_start_without_the_models_it_needs(self):
        self.ready()
        for gone in MODELS.split(","):
            left = ",".join(m for m in MODELS.split(",") if m != gone)
            r = self.s2("run", "--part", "H", "--pilot", check=False, FAKE_AGY_MODELS=left)
            self.assertEqual(r.returncode, 2, gone)
            self.assertIn(f"no longer lists {gone}", r.stderr)
        self.assertEqual(self.agy_runs(), [])
        s2 = stage2()
        s2["parts"]["T"] = {"cells": {"T:x": {"kind": "direct", "model_id": "gem-x"}}}
        cfg = {"cells": {}, "stages": {"2": s2}}
        self.assertEqual(s2m.models_needed(cfg, s2, s2["parts"]["T"]), ["gem-anchor", "gem-x"],
                         "the anchor's model too, also when another part defines its cell")

    def test_a_changed_model_list_stops_the_part_until_a_note_accepts_it(self):
        self.ready()
        self.s2("run", "--part", "H", "--pilot")
        first = {r["models_hash"] for r in self.agy_runs()}
        self.assertEqual(len(first), 1)
        more = MODELS + ",gem-new"
        r = self.s2("run", "--part", "H", check=False, FAKE_AGY_MODELS=more)
        self.assertEqual((r.returncode, len(self.agy_runs())), (2, 2))
        self.assertIn("model list changed", r.stderr)
        digest = te.ev.sha256_bytes("\n".join(sorted(more.split(","))).encode())[:12]
        self.assertIn(digest, r.stderr)
        self.configure(models_noted=[digest])
        self.s2("run", "--part", "H", FAKE_AGY_MODELS=more)
        self.assertEqual({r["models_hash"] for r in self.agy_runs()}, first | {digest})

    def test_a_part_of_whole_rounds_does_not_go_on_with_another_model_list(self):
        self.configure(parts={"H": dict(part_h(), whole_rounds=True)})
        self.ready()
        self.s2("run", "--part", "H", "--pilot")
        digest = te.ev.sha256_bytes("\n".join(sorted((MODELS + ",gem-new").split(","))).encode())[:12]
        self.configure(parts={"H": dict(part_h(), whole_rounds=True)}, models_noted=[digest])
        r = self.s2("run", "--part", "H", check=False, FAKE_AGY_MODELS=MODELS + ",gem-new")
        self.assertEqual((r.returncode, len(self.agy_runs())), (2, 2))
        self.assertIn("its rounds are not mixed", r.stderr)

    def test_the_model_list_is_read_again_before_every_block(self):
        self.ready()
        calls = []

        def check(*a):
            calls.append(1)
            if len(calls) == 3:
                raise te.ev.EvalError("agy's model list changed")
            return "a" * 12
        good = {"valid": True, "invalid_reason": None}
        out, ran = self.cmd_run_with([good, good], check)
        self.assertEqual((out, ran), ("agy's model list changed", ["H:flash"]), "no run of the second block is made")

    def test_a_timeout_is_a_fail_and_is_not_made_again(self):
        cfg = tb.bench_config(print_timeout_s=1, kill_grace_s=1)
        cfg["stages"]["2"] = stage2()
        self.set_bench(cfg)
        self.ready()
        self.s2("run", "--part", "H", "--pilot", mode="timeout")
        self.assertEqual({(r["cell"], r["valid"], r["result"]) for r in self.agy_runs()},
                         {("H:flash", True, "timeout"), ("H:direct", True, "timeout")})
        self.assertIn("0 of 0 runs made", self.s2("run", "--part", "H", "--pilot").stdout)
        cfg["stages"]["2"]["parts"]["H"]["rounds"] = 1
        self.set_bench(cfg)
        self.s2("run", "--part", "H", mode="timeout")
        rows = {(r["cell"], r["task"]): (r["passed"], r["graded"]) for r in
                json.loads(self.s2("report", "--part", "H", "--json").stdout)["rows"]}
        self.assertEqual(set(rows.values()), {(0, 1)})
        self.assertNotIn("H:flash", self.s2("plan", "--part", "H").stdout)

    def test_nothing_is_sent_before_the_owner_confirmed_that_telemetry_is_off(self):
        self.ready()
        path = self.root / "private" / "agy-telemetry-off.json"
        path.write_text(json.dumps({"off": False}))
        self.assertEqual(self.s2("run", "--part", "H", "--pilot", check=False).returncode, 2)
        path.unlink()
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("nothing was sent", r.stderr)
        self.assertEqual((self.agy_runs(), path.exists()), ([], False))
        ctx = self.ctx()
        with mock.patch.object(s2m.sys, "stdin") as stdin, mock.patch("builtins.print"):
            stdin.isatty.return_value = True
            for answer in ("", "yes", "on"):
                with self.assertRaises(te.ev.EvalError):
                    s2m.check_telemetry(ctx, lambda _: answer)
            self.assertFalse(path.exists())
            s2m.check_telemetry(ctx, lambda _: " OFF ")
        self.assertTrue(json.loads(path.read_text())["off"])
        s2m.check_telemetry(ctx, lambda _: self.fail("asked again"))
        self.s2("run", "--part", "H", "--pilot")

    def ask_on_a_tty(self, call, answer):
        with mock.patch.object(s2m.sys, "stdin") as stdin, mock.patch("builtins.print") as said:
            stdin.isatty.return_value = True
            call(lambda _: answer)
        return " ".join(str(c.args[0]) for c in said.call_args_list)

    def test_nothing_starts_before_the_owner_confirmed_that_no_credits_are_spent(self):
        self.ready()
        path = self.root / "private" / "agy-credits-never.json"
        path.unlink()
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual((r.returncode, self.agy_runs()), (2, []))
        self.assertIn("nothing was started", r.stderr)
        p0 = subprocess.run([sys.executable, str(PROBES / "agy_p0.py"), "--only", "agents_md"], capture_output=True, text=True,
                            timeout=240, env=self.env())
        self.assertEqual((p0.returncode, self.agy_calls()), (2, []), "the probes ask for it too")
        for answer in ("", "always", "off"):
            with self.assertRaises(te.ev.EvalError):
                self.ask_on_a_tty(lambda ask: s2m.check_credits(self.ctx(), ask), answer)
        self.assertFalse(path.exists())
        self.assertIn("AI Credit Overages", self.ask_on_a_tty(lambda ask: s2m.check_credits(self.ctx(), ask), " Never "))
        self.s2("run", "--part", "H", "--pilot")

    def test_a_task_that_was_never_sent_needs_the_owners_yes(self):
        self.ready()
        runs = self.root / "results" / "agy-runs.jsonl"
        runs.write_text(json.dumps({"run_id": "old-s-1", "task": "s-1", "valid": True}) + "\n"
                        + json.dumps({"run_id": "old-n-1", "task": "n-1", "valid": False}) + "\n")
        r = self.s2("run", "--part", "H", "--pilot", check=False)
        self.assertEqual((r.returncode, self.agy_runs()), (2, []))
        self.assertIn("the material of n-1 is not approved", r.stderr)
        for answer in ("", "y", "off", "no"):
            with self.assertRaises(te.ev.EvalError):
                self.ask_on_a_tty(lambda ask: s2m.check_material(self.ctx(), ["n-1", "s-1"], ask), answer)
        said = self.ask_on_a_tty(lambda ask: s2m.check_material(self.ctx(), ["n-1", "s-1"], ask), "YES")
        self.assertIn("The material of n-1 was never sent to Google before.", said)
        self.assertEqual(self.ask_on_a_tty(lambda ask: s2m.check_material(self.ctx(), ["s-1"], ask), "no"), "", "not asked")
        said = self.ask_on_a_tty(lambda ask: s2m.check_material(self.ctx(), ["n-1", "j-1"], ask), "yes")
        self.assertEqual(said.count("was never sent"), 2, "one yes for each task")

    def test_stage_1_status_and_report_do_not_count_stage_2_runs(self):
        self.ready()
        before = self.bench("report", "--stage", "1", "--json").stdout
        self.s2("run", "--part", "H", "--pilot")
        self.assertEqual(self.bench("report", "--stage", "1", "--json").stdout.split('"rows"')[1], before.split('"rows"')[1])
        self.assertIn(f"{tb.G}: 0 valid", self.bench("status").stdout)

    def test_the_weekly_floor_stops_the_part(self):
        self.ready()
        r = self.s2("run", "--part", "H", check=False, FAKE_AGY_METERS=json.dumps({"gemini": [40, 100]}))
        self.assertEqual(r.returncode, 3)
        self.assertIn("below the", r.stdout)
        self.assertEqual(self.agy_runs(), [])

    def test_no_pilot_run_starts_below_its_own_floor(self):
        self.ready()
        r = self.s2("run", "--part", "H", "--pilot", check=False, FAKE_AGY_METERS=json.dumps({"gemini": [84, 100]}))
        self.assertEqual(r.returncode, 3)
        self.assertIn("no pilot run starts below 85%", r.stdout)

    def test_a_low_five_hour_meter_holds_the_next_run(self):
        self.ready()
        r = self.s2("run", "--part", "H", "--pilot", check=False, FAKE_AGY_METERS=json.dumps({"gemini": [95, 9]}))
        self.assertEqual(r.returncode, 3)
        self.assertIn("five-hour meter stays at 9%", r.stdout)
        self.assertEqual(self.agy_runs(), [])

    def test_a_quota_error_stops_the_part(self):
        self.ready()
        r = self.s2("run", "--part", "H", check=False, FAKE_AGY_QUOTA_MODELS="gem-anchor")
        self.assertEqual(r.returncode, 3)
        self.assertEqual([x["invalid_reason"] for x in self.agy_runs()], ["quota"])
        self.assertEqual(len(self.blocks()), 1, "the block that was cut short still has its line")

    def test_two_failed_anchor_runs_in_a_row_stop_the_part(self):
        self.configure(anchors={"cell": "anchor", "tasks": ["n-1", "s-1"]})
        self.ready()
        r = self.s2("run", "--part", "H", check=False, FAKE_AGY_ANSWER="===ANSWER===\n41\n===END===")
        self.assertEqual(r.returncode, 4)
        self.assertIn("two anchor runs in a row failed", r.stdout)
        self.assertEqual({x["block"] for x in self.agy_runs()}, {"H-r1-anchor"})
        r = self.s2("run", "--part", "H", check=False)
        self.assertEqual((r.returncode, len(self.agy_runs())), (2, 2), "a second start makes no run")
        self.assertIn("the last two anchor runs failed", r.stderr)
        te.write(self.home / ".gemini" / "GEMINI.md", "the cause is known\n")          # another fingerprint
        self.s2("run", "--part", "H")

    def test_two_anchor_runs_that_are_no_result_stop_the_part_too(self):
        self.configure(anchors={"cell": "anchor", "tasks": ["n-1", "s-1"]})
        self.ready()
        r = self.s2("run", "--part", "H", mode="status_error", check=False)
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertEqual([(x["block"], x["valid"]) for x in self.agy_runs()], [("H-r1-anchor", False)] * 2)
        self.s2("run", "--part", "H")
        self.assertTrue(all(x["valid"] for x in self.agy_runs()[2:]), "they were no result, so they are made again")

    def test_two_anchor_runs_that_timed_out_stop_the_part_too(self):
        cfg = tb.bench_config(print_timeout_s=1, kill_grace_s=1)
        cfg["stages"]["2"] = stage2(anchors={"cell": "anchor", "tasks": ["n-1", "s-1"]})
        self.set_bench(cfg)
        self.ready()
        r = self.s2("run", "--part", "H", mode="timeout", check=False)
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertEqual([(x["block"], x["result"]) for x in self.agy_runs()], [("H-r1-anchor", "timeout")] * 2)
        r = self.s2("run", "--part", "H", check=False)
        self.assertEqual((r.returncode, len(self.agy_runs())), (2, 2), "a second start makes no run")

    def test_a_change_of_the_setup_during_a_run_stops_the_bench_and_is_named(self):
        self.ready()
        target = self.home / ".gemini" / "config" / "plugins" / "newplugin" / "hooks.json"
        r = self.s2("run", "--part", "H", check=False, FAKE_AGY_TOUCH_GLOBAL=str(target))
        self.assertEqual(r.returncode, 2)
        self.assertIn("plugins/newplugin/hooks.json", r.stderr)
        self.assertEqual(len(self.agy_runs()), 1)

    def test_files_that_change_by_themselves_do_not_stop_the_bench(self):
        self.ready()
        target = self.home / ".gemini" / "config" / "agy-bridge" / "meters.json"
        self.s2("run", "--part", "H", "--pilot", FAKE_AGY_TOUCH_GLOBAL=str(target))
        self.assertTrue(target.is_file())
        self.assertEqual(len(self.agy_runs()), 2)


class Fingerprint(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        gemini = self.home / ".gemini"
        te.write(gemini / "GEMINI.md", "rules\n")
        te.write(gemini / "config" / "hooks.json", json.dumps({"agy-bridge-squash": {}, "claude-notch-events": {"a": 1}}))
        te.write(gemini / "antigravity-cli" / "settings.json", json.dumps({"model": "x", "toolPermission": "auto"}))
        te.write(gemini / "config" / "plugins" / "p" / "hooks" / "a.py", "a\n")
        te.write(gemini / "config" / "agy-bridge" / "bridge.py", "b\n")
        te.write(gemini / "config" / "config.json", json.dumps({"userSettings": {"themeMode": "LIGHT"}, "sidecars": {"a": 1}}))
        self.gemini = gemini
        self.first = s2m.setup_state(self.home)

    def tearDown(self):
        self._tmp.cleanup()

    def test_what_can_change_a_run_changes_the_fingerprint(self):
        for rel, text in (("GEMINI.md", "other"), ("config/hooks.json", json.dumps({"agy-bridge-squash": {"x": 1}})),
                          ("config/plugins/p/hooks/a.py", "changed"), ("config/plugins/p/new.md", "n"),
                          ("config/skills/s/SKILL.md", "s"), ("skills/t/SKILL.md", "t"), ("config/agy-bridge/bridge.py", "c"),
                          ("antigravity-cli/settings.json", json.dumps({"toolPermission": "ask"})),
                          ("antigravity-cli/builtin/.checksum", "builtin:other"),
                          ("config/config.json", json.dumps({"userSettings": {"permissionPreset": "ASK", "themeMode": "x"}}))):
            before = s2m.setup_state(self.home)
            te.write(self.gemini / rel, text)
            after = s2m.setup_state(self.home)
            self.assertNotEqual(before, after, rel)
            self.assertEqual(len(s2m.what_changed(before, after)), 1, rel)

    def test_the_skills_every_tool_shares_are_in_the_fingerprint_links_too(self):
        shared, real = self.home / ".agents" / "skills", self.home / "elsewhere" / "linked"
        te.write(real / "SKILL.md", "one\n")
        te.write(shared / "plain" / "SKILL.md", "p\n")
        (shared / "linked").symlink_to(real)
        before = s2m.setup_state(self.home)
        self.assertEqual(s2m.what_changed(self.first, before), ["skills/~agents/linked/SKILL.md", "skills/~agents/plain/SKILL.md"])
        te.write(real / "SKILL.md", "two\n")
        self.assertEqual(s2m.what_changed(before, s2m.setup_state(self.home)), ["skills/~agents/linked/SKILL.md"])

    def test_an_agents_or_gemini_file_in_a_run_folder_or_above_it_is_read(self):
        work = self.home / "repo" / "evals" / "private" / "work"
        work.mkdir(parents=True)
        self.assertEqual(s2m.rules_above([work]), {})
        te.write(self.home / "repo" / "AGENTS.md", "a\n")
        te.write(work / "GEMINI.md", "g\n")
        before = s2m.rules_above([work])
        self.assertEqual(sorted(before), sorted([str(work / "GEMINI.md"), str(self.home / "repo" / "AGENTS.md")]))
        te.write(self.home / "repo" / "AGENTS.md", "changed\n")
        self.assertEqual(s2m.what_changed({"above": before}, {"above": s2m.rules_above([work])}),
                         [f"above/{self.home / 'repo' / 'AGENTS.md'}"])

    def test_display_files_and_state_files_do_not(self):
        for rel, text in (("config/agy-bridge/statusline.py", "x"), ("config/agy-bridge/meters.json", "{}"),
                          ("config/agy-bridge/prompts.jsonl", "x"), ("config/agy-bridge/watch-stamps/a.json", "x"),
                          ("config/plugins/p/hooks/__pycache__/a.pyc", "x"), ("config/plugins/p/state/a.json", "x"),
                          ("config/hooks.json", json.dumps({"agy-bridge-squash": {}, "claude-notch-events": {"b": 2}})),
                          ("antigravity-cli/settings.json", json.dumps({"model": "y", "colorScheme": "z", "toolPermission": "auto"})),
                          ("config/config.json", json.dumps({"userSettings": {"themeMode": "DARK", "voiceName": "v"}, "sidecars": {}}))):
            te.write(self.gemini / rel, text)
            self.assertEqual(s2m.setup_state(self.home), self.first, rel)


class Meters(unittest.TestCase):
    def test_the_floor_follows_the_date(self):
        s2 = stage2()
        self.assertEqual(s2m.floor_now(s2, datetime(2026, 11, 28, 14, 23, tzinfo=timezone.utc)), 45)
        self.assertEqual(s2m.floor_now(s2, datetime(2026, 11, 28, 14, 24, tzinfo=timezone.utc)), 40)

    def test_the_largest_drop_is_read_inside_a_block_of_the_part(self):
        def line(part, block, weekly):
            return {"part": part, "block": block, "weekly_before": weekly}
        runs = [line("H", "a", 90), line("H", "a", 88), line("H", "a", 87), line("H", "b", 70), line("G", "c", 60), line("G", "c", 20)]
        self.assertEqual(s2m.largest_drop(runs, "H", "weekly"), 2)
        self.assertEqual(s2m.largest_drop([], "H", "weekly"), 0)

    def gate(self, readings, runs=(), pilot=False):
        seen, slept = list(readings), []
        with mock.patch.object(s2m, "read_gemini", lambda cfg: dict(zip(("weekly", "five_hour"), seen.pop(0)))), \
                mock.patch.dict(os.environ, {"AGY_STAGE2_WAIT_S": "600"}), mock.patch("builtins.print"):
            return s2m.meter_gate({}, stage2(floors=[{"until": None, "weekly": 40}]), "H", list(runs), pilot, slept.append), slept

    def test_the_gate_waits_for_the_five_hour_window_and_then_goes_on(self):
        meters, slept = self.gate([(90, 5), (90, 8), (90, 100)])
        self.assertEqual((meters["five_hour"], slept), (100, [600, 600]))

    def test_the_gate_keeps_one_and_a_half_times_the_largest_drop_above_the_floor(self):
        runs = [{"part": "H", "block": "a", "weekly_before": 80, "five_hour_before": 90},
                {"part": "H", "block": "a", "weekly_before": 76, "five_hour_before": 70}]
        self.assertEqual(self.gate([(46, 100)], runs)[0]["weekly"], 46)
        with self.assertRaises(s2m.Stop) as stop:
            self.gate([(45, 100)], runs)
        self.assertEqual(stop.exception.code, 3)
        meters, slept = self.gate([(90, 39), (90, 40)], runs)
        self.assertEqual((meters["five_hour"], len(slept)), (40, 1))

    def test_the_gate_stops_after_one_window(self):
        with self.assertRaises(s2m.Stop):
            self.gate([(90, 5)] * 40)


class DecideH(unittest.TestCase):
    """Part H's rule on made-up runs: 4 tasks, 2 runs each."""

    TASKS = ["a", "b", "c", "d"]
    PART = {"tasks": TASKS, "pairs": {"T": "S"}, "cells": {"T": {"model_id": "tier"}, "S": {"model_id": "stand"}}}

    def runs(self, tier=None, standin=None, n=2):
        out = []
        for cell, over in (("T", tier or {}), ("S", standin or {})):
            for task in self.TASKS:
                for i in range(n):
                    r = {"cell": cell, "task": task, "valid": True, "passed": True, "thinking_tokens": 1000, "result": "ok"}
                    if cell == "T":
                        r.update(helpers=1, helper_models=["tier"], relay_same=True)
                    r.update(over.get((task, i)) or over.get("all") or {})
                    out.append(r)
        return out

    def decide(self, runs, stage1=None, anchors=(True, True, True, True)):
        runs = runs + [{"cell": "A", "task": "x", "valid": p is not None, "passed": p} for p in anchors]
        return s2m.decide_h(runs, self.PART, stage1 or {("stand", t): (2, 2) for t in self.TASKS}, "A")["T"]

    def test_stage_1_counts_only_while_the_anchors_still_pass(self):
        for anchors, steady in (((True, True, True, True), True), ((True, False, True, True), True),
                                ((True, True, True, None), True), ((True, False, False, True), False),
                                ((True, True, None, None), False), ((), False)):
            d = self.decide(self.runs(), anchors=anchors)
            self.assertEqual((d["anchors_steady"], d["stage1_counts"]), (steady, steady), anchors)
            self.assertTrue(d["confirmed"] and d["no_gross_difference"])
        self.assertEqual(self.decide(self.runs(), anchors=(True, False, True, True))["anchors"], "3/4")

    def test_the_same_model_thinking_and_passes_let_stage_1_count(self):
        d = self.decide(self.runs())
        self.assertTrue(d["confirmed"] and d["no_gross_difference"] and d["stage1_counts"])
        self.assertEqual((d["thinking_ratio"], d["passes"], d["standin_passes"]), (1.0, 8, 8))

    def test_one_helper_on_another_model_breaks_the_confirmation(self):
        d = self.decide(self.runs(tier={("a", 0): {"valid": False, "passed": None, "invalid_reason": "model_mismatch",
                                                   "helper_models": ["other"]}}))
        self.assertFalse(d["confirmed"] or d["stage1_counts"])

    def test_a_gross_difference_in_thinking_or_passes_is_seen(self):
        self.assertFalse(self.decide(self.runs(tier={"all": {"thinking_tokens": 2100}}))["no_gross_difference"])
        self.assertTrue(self.decide(self.runs(tier={"all": {"thinking_tokens": 1900}}))["no_gross_difference"])
        self.assertFalse(self.decide(self.runs(tier={"all": {"thinking_tokens": 480}}))["no_gross_difference"])
        three = {("a", 0): {"passed": False}, ("a", 1): {"passed": False}, ("b", 0): {"passed": False}}
        self.assertFalse(self.decide(self.runs(tier=three))["no_gross_difference"])

    def test_too_few_graded_runs_are_not_measured(self):
        lost = {(t, 0): {"valid": False, "passed": None} for t in ("a", "b", "c")}
        d = self.decide(self.runs(tier=lost))
        self.assertFalse(d["measured"] or d["stage1_counts"])

    def test_a_stand_in_that_moved_since_stage_1_blocks_the_result(self):
        d = self.decide(self.runs(), stage1={("stand", t): (0, 2) if t == "a" else (2, 2) for t in self.TASKS})
        self.assertTrue(d["no_gross_difference"])
        self.assertFalse(d["standin_as_in_stage1"] or d["stage1_counts"])

    def test_a_relay_that_started_no_helper_counts_neither_way_and_is_reported(self):
        extra = {"cell": "T", "task": "a", "valid": False, "passed": None, "invalid_reason": "no_helper", "helpers": 0,
                 "helper_models": []}
        d = self.decide(self.runs() + [extra])
        self.assertEqual((d["no_helper"], d["passes"], d["graded"], d["invalid"]), (1, 8, 8, 1))
        self.assertTrue(d["confirmed"] and d["stage1_counts"])
        d = self.decide(self.runs(tier={("a", 0): {"result": "timeout", "helpers": 0, "helper_models": [], "passed": False}}))
        self.assertEqual((d["timeouts"], d["passes"], d["confirmed"]), (1, 7, True))


class PartC(unittest.TestCase):
    """Part C's rule on made-up runs: 2 tasks, 4 rounds, cells in the order incumbent, longer thinking, cheap, dear."""

    CELLS, TASKS = ["N", "NH", "CL", "CM"], ["a", "b"]
    PART = {"orders": [CELLS], "tasks": TASKS, "references": ["N", "NH"], "cells": {
        "N": {"model_id": "neon-medium"}, "NH": {"model_id": "neon-high"}, "CL": {"model_id": "carbon-low"}, "CM": {"model_id": "carbon-medium"}}}
    PRICES = {"neon": [2.0, 2.0], "carbon": [2.0, 2.0]}
    EVEN = {"N": 1000, "NH": 1000, "CL": 1000, "CM": 1000}

    def runs(self, scores, rounds=4, passed=True, output=EVEN):
        """`scores` {cell: score, or [score per round]}, `output` {cell: output tokens}"""
        out = []
        for cell, v in scores.items():
            for task in self.TASKS:
                for n in range(1, rounds + 1):
                    out.append({"cell": cell, "task": task, "round": n, "valid": True, "score": v[n - 1] if isinstance(v, list) else v,
                                "passed": passed, "input_tokens": 0, "cache_read_tokens": 0, "output_tokens": output[cell], "duration_s": 60})
        return out

    def decide(self, runs, anchors=(True,) * 8, prices=PRICES):
        runs = runs + [{"cell": "A", "task": "x", "round": 1, "valid": True, "passed": p} for p in anchors]
        return s2m.decide_c(runs, self.PART, "A", prices)

    def test_a_gain_needs_the_margin_and_more_than_noise(self):
        d = self.decide(self.runs({"N": 0.7, "NH": 0.75, "CL": 0.7, "CM": 0.85}))
        self.assertEqual({c: x["verdict"] for c, x in d["against"]["N"].items()}, {"NH": "no gain", "CL": "no gain", "CM": "gain"})
        self.assertAlmostEqual(d["against"]["NH"]["CM"]["diff"], 0.10)
        noisy = self.decide(self.runs({"N": 0.5, "NH": 0.5, "CL": 0.5, "CM": [0.9, 0.1, 1.0, 0.5]}))
        self.assertEqual(noisy["against"]["N"]["CM"]["verdict"], "unclear")
        low = self.decide(self.runs({"N": 0.8, "NH": 0.8, "CL": 0.6, "CM": 0.75}))["against"]["N"]
        self.assertEqual((low["CL"]["verdict"], low["CL"]["not_worse"]), ("loss", False))
        self.assertEqual((low["CM"]["verdict"], low["CM"]["not_worse"]), ("no gain", True))

    def test_the_comparison_pairs_the_same_task_and_round(self):
        up = [0.2, 0.4, 0.6, 0.8]
        c = s2m.compare(self.runs({"N": up, "CM": [x + 0.1 for x in up]}), self.TASKS, "CM", "N")
        self.assertAlmostEqual(c["se"], 0.0)
        self.assertEqual(c["verdict"], "gain", "a difference that is the same in every pair is not noise")
        self.assertEqual(s2m.compare(self.runs({"N": 0.8, "CM": 0.9}), self.TASKS, "CM", "N")["verdict"], "gain", "0.9 - 0.8")
        self.assertIsNone(s2m.compare(self.runs({"N": 0.5}) + self.runs({"CM": 0.5}, rounds=1), self.TASKS, "CM", "N"))

    def test_a_dearer_model_that_is_cheaper_per_task_is_chosen(self):
        d = self.decide(self.runs({"N": 0.8, "NH": 0.8, "CL": 0.82, "CM": 0.84}, output={"N": 4000, "NH": 6000, "CL": 1000, "CM": 4000}),
                        prices={"neon": [2.0, 2.0], "carbon": [4.0, 4.0]})
        self.assertEqual(d["choose"], "CL", "twice the price, a quarter of the tokens")
        self.assertTrue(d["against"]["N"]["CL"]["cheaper"])
        self.assertTrue(d["against"]["N"]["NH"]["dearer"] and not d["against"]["N"]["CM"]["cheaper"])
        self.assertAlmostEqual(d["cells"]["CL"]["cost"]["points"][0], 0.02)
        self.assertEqual((d["cells"]["N"]["cost"]["tokens"], d["cells"]["N"]["cost"]["seconds"]), (20000, 60))

    def test_the_tokens_of_a_run_are_weighed_and_priced_by_family(self):
        run = {"cell": "N", "valid": True, "passed": True, "input_tokens": 1000, "cache_read_tokens": 400, "output_tokens": 50}
        self.assertEqual([s2m.weighted(run, w) for w in s2m.WEIGHTS], [1290.0, 1300.0])
        self.assertIsNone(s2m.weighted(dict(run, output_tokens=None), s2m.WEIGHTS[0]))
        cost = s2m.cost_of([run, dict(run, valid=False, output_tokens=10 ** 9), dict(run, cell="X", output_tokens=10 ** 9)], "N", "neon-xhigh",
                           {"neon": [2.0, 3.0]})
        self.assertEqual([round(x * 1e6) for x in cost["points"]], [2580, 3900])
        self.assertEqual([s2m.family(x) for x in ("gemini-4-neon-medium", "gemini-4-hydrogen-tiered-xhigh", "gemini-pro-orchestrator-neon")],
                         ["gemini-4-neon", "gemini-4-hydrogen-tiered", "gemini-pro-orchestrator-neon"])

    def test_without_a_price_nothing_is_called_cheaper(self):
        d = self.decide(self.runs({"N": 0.8, "NH": 0.8, "CL": 0.8, "CM": 0.8}, output={"N": 4000, "NH": 4000, "CL": 10, "CM": 4000}),
                        prices={"neon": [2.0, 2.0]})
        self.assertEqual((d["choose"], d["cells"]["CL"]["cost"]["points"]), ("N", [None, None]))
        self.assertFalse(d["against"]["N"]["CL"]["cheaper"])

    def test_a_saving_must_hold_under_both_weightings(self):
        runs = self.runs({"N": 0.8, "NH": 0.8, "CL": 0.8, "CM": 0.8})
        for r in runs:
            if r["cell"] == "CL":
                r.update(cache_read_tokens=10000, output_tokens=500)      # 3500 against 5000, or 4500 against 4000
        self.assertEqual(self.decide(runs)["choose"], "N")

    def test_cheap_is_not_chosen_when_the_answers_are_worse(self):
        d = self.decide(self.runs({"N": 0.8, "NH": 0.8, "CL": 0.7, "CM": 0.8}, output={"N": 4000, "NH": 6000, "CL": 100, "CM": 5000}))
        self.assertEqual(d["choose"], "N")

    def test_the_incumbent_stays_unless_another_cell_is_a_clear_gain(self):
        dear = {"N": 2000, "NH": 2000, "CL": 2000, "CM": 8000}
        self.assertEqual(self.decide(self.runs({"N": 0.7, "NH": 0.7, "CL": 0.7, "CM": 0.79}, output=dear))["choose"], "N",
                         "a higher mean that is no gain")
        noisy = self.runs({"N": 0.6, "NH": 0.6, "CL": 0.6, "CM": [0.9, 0.4, 1.0, 0.6]}, output=dear)
        self.assertEqual(self.decide(noisy)["choose"], "N", "a higher mean that may be noise")
        self.assertEqual(self.decide(self.runs({"N": 0.7, "NH": 0.7, "CL": 0.7, "CM": 0.85}, output=dear))["choose"], "CM")
        both = {"N": 0.7, "NH": 0.9, "CL": 0.7, "CM": 0.9}
        self.assertEqual(self.decide(self.runs(both, output={"N": 2000, "NH": 4000, "CL": 2000, "CM": 4000}))["choose"], "NH", "the first that gains")
        self.assertEqual(self.decide(self.runs(both, output={"N": 2000, "NH": 8000, "CL": 2000, "CM": 4000}))["choose"], "CM",
                         "the cheapest that gains")
        step = self.runs({"N": 0.5, "NH": 0.5, "CL": 0.65, "CM": 0.9}, output={"N": 4000, "NH": 4000, "CL": 100, "CM": 8000})
        self.assertEqual(self.decide(step)["choose"], "CM", "a cheap gain that is far from the best")
        far = self.runs({"N": 0.75, "NH": 0.7, "CL": 0.75, "CM": 0.82}, output={"N": 4000, "NH": 4000, "CL": 2000, "CM": 4000})
        self.assertEqual(self.decide(far)["choose"], "N", "the cheap cell is not within 0.05 of the best")

    def test_only_whole_rounds_count_and_two_are_too_few(self):
        runs = self.runs({"N": 0.7, "NH": 0.7, "CL": 0.7, "CM": 0.9})
        cut = [r for r in runs if not (r["round"] == 4 and r["cell"] == "CM" and r["task"] == "b")]
        d = self.decide(cut)
        self.assertEqual((d["rounds"], d["choose"]), ([1, 2, 3], "CM"))
        last = [dict(r, score=0.0, output_tokens=10 ** 6) if r["round"] == 4 else r for r in cut]
        found = self.decide(last)["cells"]["N"]
        self.assertEqual((found["mean"], found["cost"]["tokens"]), (0.7, 5000), "a broken round changes nothing")
        two = self.decide([r for r in runs if r["round"] < 3])
        self.assertEqual((two["measured"], two["choose"], two["against"]["N"]["CM"]["verdict"]), (False, None, "not measured"))
        self.assertEqual(two["cells"]["CM"]["mean"], 0.9, "scores and prices are still printed")

    def test_a_small_saving_keeps_the_incumbent(self):
        same = {"N": 0.8, "NH": 0.8, "CL": 0.8, "CM": 0.8}
        for tokens, chosen in ((800, "N"), (751, "N"), (750, "CL")):
            self.assertEqual(self.decide(self.runs(same, output={"N": 1000, "NH": 1000, "CL": tokens, "CM": 1000}))["choose"], chosen, tokens)

    def test_cost_per_passed_run_counts_the_failed_ones(self):
        runs = self.runs({"N": 0.5})
        for r in runs[:6]:
            r["passed"] = False
        self.assertAlmostEqual(s2m.cost_of(runs, "N", "neon-medium", self.PRICES)["per_pass"], 0.04)
        self.assertIsNone(s2m.cost_of(self.runs({"N": 0.1}, passed=False), "N", "neon-medium", self.PRICES)["per_pass"])

    def test_nothing_is_chosen_without_steady_anchors_or_when_nothing_was_graded(self):
        runs = self.runs({c: 0.8 for c in self.CELLS})
        self.assertEqual(self.decide(runs, (True,) * 6 + (False,) * 2)["choose"], "N")
        self.assertIsNone(self.decide(runs, (True,) * 5 + (False,) * 3)["choose"])
        self.assertIsNone(self.decide([])["choose"])
        part = self.decide(self.runs({"N": 0.8, "NH": 0.8, "CL": 0.8}))
        self.assertEqual((part["measured"], part["choose"], part["against"]["N"]["CM"]["verdict"]), (False, None, "not measured"))


class Prices(unittest.TestCase):
    """The meter log of a pilot with made-up numbers in the structure seen on 2026-11-24: real use moves the
    five-hour meter 4 times as much as the weekly one, and most readings carry holds of whole points."""

    def row(self, label, use, hold=(0, 0), five_reset="f1", start=(10.5, 42.0)):
        return {"label": label, "weekly_used": round(start[0] + use + hold[0], 5), "five_hour_used": round(start[1] + 4 * use + hold[1], 5),
                "weekly_reset": "w1", "five_hour_reset": five_reset}

    def run_line(self, rid, tokens, model="neon-medium"):
        return {"run_id": rid, "cell": rid, "model_id": model, "valid": True, "input_tokens": tokens, "cache_read_tokens": 0, "output_tokens": 0}

    def test_a_reading_is_decoded_into_real_use_and_whole_point_holds(self):
        base = (10.5, 42.0)
        for use, hold in ((0.3, (0, 0)), (0.3, (1, 1)), (0.12345, (2, 3)), (0.0, (1, 2))):
            row = self.row("x", use, hold)
            self.assertIn((use, *hold), s2m.decode(base, (row["weekly_used"], row["five_hour_used"])))
        row = self.row("x", 1.3)
        self.assertEqual(s2m.decode(base, (row["weekly_used"], row["five_hour_used"]))[:2], [(1.3, 0, 0), (0.3, 1, 4)], "these two look alike")
        self.assertEqual(s2m.decode(base, (10.7, 42.5)), [], "a reading that is no whole-point hold")
        self.assertEqual(s2m.decode(base, (10.2, 40.8)), [], "use does not go down")

    def test_the_highest_use_that_fits_the_tokens_is_taken(self):
        rows = [self.row("start", 0.0)] * 3 + [self.row("a", 0.0, (1, 1)), self.row("a", 0.24), self.row("a", 0.15, (1, 1))] \
            + [self.row("b", 0.24, (1, 2)), self.row("b", 0.72, (1, 4)), self.row("b", 0.72, (1, 1))]
        found = s2m.measured_prices(rows, [self.run_line("a", 100000), self.run_line("b", 200000, "carbon-low")])
        self.assertEqual([round(x["points"], 5) for x in found], [0.24, 0.48], "the (1, 4) hold is not a point of use")
        self.assertEqual([(x["family"], round(x["price"][0], 6)) for x in found], [("neon", 2.4), ("carbon", 2.4)])

    def test_a_fresh_five_hour_window_is_a_good_start(self):
        fresh = (10.5, 0.0)
        rows = [self.row("start", 0.0, five_reset="moving", start=fresh), self.row("a", 0.24, five_reset="f2", start=fresh),
                self.row("b", 0.5, (1, 1), five_reset="f2", start=fresh), self.row("b", 0.75, five_reset="f3", start=fresh)]
        found = s2m.measured_prices(rows, [self.run_line("a", 100000), self.run_line("b", 100000)])
        self.assertEqual([round(x["points"], 5) for x in found], [0.24, 0.26])
        self.assertEqual([x["points"] for x in s2m.measured_prices(rows[:1] + rows[3:], [self.run_line("a", 100000)])], [None])
        self.assertEqual(s2m.measured_prices(rows, []), [])
        used = [dict(r, five_hour_reset="f9") if r["label"] == "start" else r for r in rows]
        self.assertEqual(len(s2m.measured_prices(used, [self.run_line("a", 100000)])), 1)

    def test_a_run_that_cannot_be_decoded_ends_the_list(self):
        rows = [self.row("start", 0.0), self.row("a", 0.0, (1, 1)), self.row("b", 0.5)]
        found = s2m.measured_prices(rows, [self.run_line("a", 100000), self.run_line("b", 100000)])
        self.assertEqual([(x["run_id"], x["points"], x["price"]) for x in found], [("a", None, None)])
        other = [self.row("start", 0.0), self.row("a", 0.24, five_reset="f2")]
        self.assertIsNone(s2m.measured_prices(other, [self.run_line("a", 100000)])[0]["points"], "another five-hour window")
        self.assertEqual(s2m.measured_prices([], [self.run_line("a", 1)]), [])


QUOTA = {"gemini-weekly": {"remaining_fraction": 0.9248995, "reset_time": "2026-12-01T06:43:24Z"},
         "gemini-5h": {"remaining_fraction": 0.9794457}, "3p-weekly": {"remaining_fraction": 0.33}, "3p-5h": {"remaining_fraction": 1}}


class ExactMeters(Stage2Case):
    def read(self, quota=QUOTA, **env):
        self.s2("pin", "--source", str(self.agy))
        ctx = self.ctx()
        cfg, s2 = s2m.load(ctx)
        with mock.patch.dict(os.environ, self.env(AGY_STAGE2_EXACT_WAIT_S=15, FAKE_AGY_QUOTA=json.dumps(quota), **env)):
            return s2m.exact_meters(ctx, s2m.pinned(ctx, cfg, s2))

    def test_an_interactive_agy_without_a_message_gives_the_decimals_and_is_stopped(self):
        self.assertEqual(self.read(), {"weekly": 92.48995, "five_hour": 97.94457, "weekly_reset": "2026-12-01T06:43:24Z",
                                       "five_hour_reset": None, "unknown": []})
        started = te.ev.read_jsonl(Path(self.env()["FAKE_AGY_LOG"] + ".interactive"))
        self.assertEqual([x["tty"] for x in started], [True])
        self.assertEqual(self.agy_calls(), [], "no run")
        self.read(FAKE_AGY_IGNORE_CTRL_C=1)
        for x in te.ev.read_jsonl(Path(self.env()["FAKE_AGY_LOG"] + ".interactive")):
            state = subprocess.run(["ps", "-o", "stat=", "-p", str(x["pid"])], capture_output=True, text=True).stdout.strip()
            self.assertEqual(state, "", "no process is left, not even a zombie")
        self.assertFalse((self.root / "private" / "agy-exact-meters.json").exists())

    def test_without_a_quota_there_is_no_reading(self):
        self.assertIsNone(s2m.read_exact(self.root / "missing.json"))
        for text in ("no json", "[]", "{}", json.dumps({"quota": {}}), json.dumps({"quota": {"gemini-weekly": {}}})):
            te.write(self.root / "x.json", text)
            self.assertIsNone(s2m.read_exact(self.root / "x.json"), text)

    def test_a_meter_the_bench_does_not_know_stops_the_part(self):
        found = self.read({**QUOTA, "carbon-weekly": {"remaining_fraction": 1}})
        self.assertEqual(found["unknown"], ["carbon-weekly"])
        with self.assertRaises(te.ev.EvalError):
            s2m.check_pools(found)
        s2m.check_pools({"unknown": []})
        s2m.check_pools(None)

    def test_a_comparison_pilot_logs_a_series_before_it_and_after_every_run_and_prices_it(self):
        part = part_h()
        part.update(orders=[["H:direct", "H:flash"]], references=["H:direct"], rounds=1)
        self.configure(parts={"H": part})
        self.ready()
        env = {"AGY_STAGE2_EXACT_WAIT_S": 15, "AGY_STAGE2_SERIES_S": "0.01", "FAKE_AGY_QUOTA": json.dumps(QUOTA)}
        self.s2("run", "--part", "H", "--pilot", **env)
        log = self.root / "private" / "agy-meter-log.jsonl"
        rows = te.ev.read_jsonl(log)
        self.assertEqual([r["label"] for r in rows], ["start"] + [r["run_id"] for r in self.agy_runs()])
        self.assertEqual((rows[0]["weekly_used"], rows[0]["five_hour_used"], rows[0]["weekly_reset"]), (7.51005, 2.05543, "2026-12-01T06:43:24Z"))
        out = self.s2("prices", "--part", "H").stdout
        self.assertIn("H:direct: not decoded", out, "the fake's meter does not move")
        self.s2("run", "--part", "H", **env)
        self.assertEqual(len(te.ev.read_jsonl(log)), len(rows), "rounds are priced by their tokens")

    def test_the_series_stops_after_its_time_or_without_a_reading(self):
        found = {"weekly": 99.0, "five_hour": 96.0, "weekly_reset": "w", "five_hour_reset": "f", "unknown": []}
        clock, ctx = [0.0], self.ctx()

        def sleep(s):
            clock[0] += s
        with mock.patch.object(s2m, "exact_meters", lambda ctx, cfg: found), mock.patch.object(s2m.time, "time", lambda: clock[0]):
            self.assertEqual([r["s"] for r in s2m.meter_series(ctx, {}, "x", 50, sleep)], [0.0, 20.0, 40.0, 60.0])
        tried = []
        with mock.patch.object(s2m, "exact_meters", lambda ctx, cfg: tried.append(1)), mock.patch.object(s2m.time, "time", lambda: clock[0]):
            self.assertEqual(s2m.meter_series(ctx, {}, "x", 50, sleep), [])
        self.assertEqual(len(tried), 1, "a meter that cannot be read does not hold the pilot up")
        with mock.patch.object(s2m, "exact_meters", lambda ctx, cfg: dict(found, unknown=["carbon-weekly"])), self.assertRaises(te.ev.EvalError):
            s2m.meter_series(ctx, {}, "x", 50, sleep)

    def test_the_probe_passes_with_two_readings_and_known_meters(self):
        self.s2("pin", "--source", str(self.agy))
        for quota, code in ((QUOTA, 0), ({**QUOTA, "carbon-weekly": {"remaining_fraction": 1}}, 1), ({}, 1)):
            r = subprocess.run([sys.executable, str(PROBES / "agy_p0.py"), "--only", "exact_meter"], capture_output=True, text=True,
                               timeout=240, env=self.env(AGY_STAGE2_EXACT_WAIT_S=4, FAKE_AGY_QUOTA=json.dumps(quota)))
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)

    def test_the_settle_probe_reads_until_the_meter_stands_still(self):
        self.s2("pin", "--source", str(self.agy))
        r = subprocess.run([sys.executable, str(PROBES / "agy_p0.py"), "--only", "settle"], capture_output=True, text=True, timeout=240,
                           env=self.env(AGY_STAGE2_EXACT_WAIT_S=15, AGY_P0_SETTLE_S=1, FAKE_AGY_QUOTA=json.dumps(QUOTA)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        facts = json.loads((self.root / "private" / "agy-p0" / "report.json").read_text())["probes"]["settle"]["facts"]
        self.assertEqual(facts["start"][0][1:], [92.48995, 97.94457])
        self.assertTrue(all(facts[m]["ok"] and len(facts[m]["after"]) >= 2 for m in (agy_p0.CHAT, agy_p0.CARBON[1])))
        self.assertIn("weekly 92.4899", r.stdout)
        self.assertEqual([c["argv"][c["argv"].index("--model") + 1] for c in self.agy_calls()], [agy_p0.CHAT, agy_p0.CARBON[1]])

    def test_the_settle_readings_stop_when_the_meter_stood_still_or_the_limit_is_reached(self):
        p0, calls = agy_p0.P0(self.ctx(), {}), []

        def read(values, limit):
            clock, seen = [0.0], list(values)

            calls.append(0)

            def exact(ctx, cfg):
                calls[-1] += 1
                v = seen.pop(0) if len(seen) > 1 else seen[0]
                return v and {"weekly": v, "five_hour": 50.0}

            def sleep(s):
                clock[0] += s
            with mock.patch.object(s2m, "exact_meters", exact), mock.patch.object(agy_p0.time, "time", lambda: clock[0]), \
                    mock.patch.object(agy_p0.time, "sleep", sleep), mock.patch("builtins.print"):
                return p0.readings(limit)
        out = read([96.8, 96.9, 97.5, 99.0], 600)
        self.assertEqual([r[1] for r in out[:4]], [96.8, 96.9, 97.5, 99.0])
        self.assertEqual((out[-1][0], len(out)), (240.0, 13), "the last change was at 60 s, and 180 s without one end it")
        self.assertEqual(read([90 + i / 100 for i in range(100)], 600)[-1][0], 600.0, "a meter that keeps moving: the limit")
        self.assertEqual(read([97.0, 98.0, 97.0], 600)[-1][0], 220.0, "an older equal reading is not standing still")
        self.assertEqual(read([None], 600), [], "no reading at all")
        self.assertEqual(calls[-1], 2, "and that ends it after the second try")

    def test_the_owners_own_chats_in_a_block_are_counted(self):
        folder = self.home / ".gemini" / "antigravity-cli" / "conversations"
        with mock.patch.dict(os.environ, self.env()):
            self.assertEqual(s2m.foreign_chats(self.ctx(), 0, set()), 0)
            conv.make(folder, CHAT, CHAT)
            conv.make(folder, HELPER, HELPER)
            os.utime(folder / f"{HELPER}.db", (1000, 1000))
            self.assertEqual(s2m.foreign_chats(self.ctx(), 2000, set()), 1, "an old one does not count")
            self.assertEqual(s2m.foreign_chats(self.ctx(), 2000, {CHAT}), 0, "the bench's own does not count")

    def test_a_cut_off_run_marks_its_block(self):
        self.ready()
        item = iter([{"valid": True, "invalid_reason": None, "result": "ok", "duration_s": 1}])
        lines = []

        def one_run(*a):
            try:
                return next(item)
            except StopIteration:
                raise KeyboardInterrupt
        part = part_h()
        part.update(tasks=["n-1", "s-1"], pilot_tasks=["n-1", "s-1"])
        self.configure(parts={"H": part})
        cfg, s2 = s2m.load(self.ctx())
        with mock.patch.object(s2m, "check_models", lambda *a: "a"), mock.patch.object(s2m, "one_run", one_run), \
                mock.patch.object(s2m, "pinned", lambda c, cfg, s: cfg), mock.patch.object(s2m, "setup", lambda *a: None), \
                mock.patch.object(s2m, "read_gemini", lambda cfg: {"weekly": 99, "five_hour": 99}), mock.patch("builtins.print"), \
                mock.patch.object(s2m, "close_block", lambda *a, **k: lines.append((a[5], k["interrupted"]))):
            with self.assertRaises(KeyboardInterrupt):
                s2m.cmd_run(self.ctx(), cfg, s2, mock.Mock(part="H", pilot=True))
        self.assertEqual([(len(made), cut) for made, cut in lines], [(1, True)])


class RoundGate(Stage2Case):
    def gate(self, weekly, lines, runs=(), n=3, whole=True):
        part = dict(part_h(), whole_rounds=whole)
        s2 = stage2(parts={"H": part}, floors=[{"until": None, "weekly": 50}])
        te.write(self.root / "results" / "agy-blocks.jsonl", "".join(json.dumps(x) + "\n" for x in lines))
        te.write(self.root / "results" / "agy-runs.jsonl", "".join(json.dumps(r) + "\n" for r in runs))
        with mock.patch.object(s2m, "read_gemini", lambda cfg: {"weekly": weekly, "five_hour": 100}):
            s2m.round_gate(self.ctx(), {}, s2, "H", {"round": n})

    def test_a_round_starts_only_when_a_whole_one_fits_above_the_floor(self):
        def line(n, before, after, part="H"):
            return {"part": part, "round": n, "weekly_before": before, "weekly_after": after}
        lines = [line(0, 100, 60), line(1, 100, 97), line(1, 97, 95), line(2, 95, 91), line(2, 91, 85), line(1, 100, 10, "G"), line(2, 85, 100)]
        self.gate(62, lines)                                             # dearest round 10 points, 1.2 times that is 12
        with self.assertRaises(s2m.Stop) as stop:
            self.gate(61, lines)
        self.assertEqual(stop.exception.code, 3)
        self.gate(61, lines, runs=[{"part": "H", "round": 3}])           # a round that has begun is finished
        self.gate(61, lines, n=1)                                        # the first round has nothing to go by
        self.gate(61, lines, whole=False)

    def test_the_bench_asks_before_every_round(self):
        self.configure(parts={"H": dict(part_h(), whole_rounds=True)})
        self.ready()
        te.write(self.root / "results" / "agy-blocks.jsonl", json.dumps(
            {"part": "H", "round": 1, "weekly_before": 100, "weekly_after": 40}) + "\n")
        r = self.s2("run", "--part", "H", check=False)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("a whole round does not fit", r.stdout)
        self.assertEqual({x["round"] for x in self.agy_runs()}, {1})


class Report(Stage2Case):
    def test_the_report_of_a_comparison_part_prints_the_score_the_cost_and_the_choice(self):
        part = part_h()
        part.update(orders=[["H:direct", "H:other"]], references=["H:direct"], rounds=3)
        part["cells"]["H:other"] = {"kind": "direct", "model_id": "gem-anchor", "pools": ["gemini"]}
        self.configure(parts={"H": part})
        self.ready()
        self.s2("run", "--part", "H")
        data = json.loads(self.s2("report", "--part", "H", "--json").stdout)["decision_c"]
        self.assertEqual((data["anchors"], data["choose"]), ("3/3", "H:direct"))
        self.assertEqual(data["cells"]["H:other"]["mean"], 1.0)
        self.assertEqual(data["against"]["H:direct"]["H:other"]["verdict"], "no gain")
        out = self.s2("report", "--part", "H").stdout
        self.assertIn("H:other against H:direct: no gain (+0.00", out)
        self.assertIn("choose: H:direct", out)

    def test_the_report_reads_graded_rounds_and_leaves_the_pilot_out(self):
        self.ready()
        self.s2("run", "--part", "H", "--pilot", FAKE_AGY_ANSWER="===ANSWER===\n41\n===END===")
        self.s2("run", "--part", "H")
        data = json.loads(self.s2("report", "--part", "H", "--json").stdout)
        self.assertEqual({(r["cell"], r["task"]): (r["passed"], r["graded"]) for r in data["rows"]},
                         {(c, t): (2, 2) for c in ("H:flash", "H:direct") for t in ("n-1", "s-1")})
        self.assertTrue(data["decision"]["H:flash"]["confirmed"])
        self.assertFalse(data["decision"]["H:flash"]["measured"], "4 runs a cell are fewer than 6")
        self.assertIn("H:flash: model", self.s2("report", "--part", "H").stdout)

    def test_a_block_in_which_the_meter_was_reset_has_no_cost(self):
        path = self.root / "results" / "agy-blocks.jsonl"
        for before, after in ((95, 93), (93, 100), (100, 99), (99, None)):
            te.ev.append_jsonl(path, {"part": "H", "weekly_before": before, "weekly_after": after})
        data = json.loads(self.s2("report", "--part", "H", "--json").stdout)
        self.assertEqual((data["points"], data["reset_blocks"]), (3, 1))
        self.assertIn("points over the part's blocks: 3 (without 1 blocks", self.s2("report", "--part", "H").stdout)

    def test_a_judge_graded_run_that_timed_out_is_a_fail_and_is_not_sent_to_the_judge(self):
        part = part_h()
        part.update(tasks=["j-1"], pilot_tasks=["j-1"], rounds=1)
        cfg = tb.bench_config(print_timeout_s=1, kill_grace_s=1)
        cfg["stages"]["2"] = stage2(parts={"H": part})
        self.set_bench(cfg)
        self.ready()
        self.s2("run", "--part", "H", "--pilot")
        self.s2("run", "--part", "H", mode="timeout")
        self.assertIn("0 judge pass", self.bench("judge", "--max-usd", "0", check=False).stdout,
                      "no pilot run and no timeout goes to the judge")
        rows = {r["cell"]: r for r in json.loads(self.s2("report", "--part", "H", "--json").stdout)["rows"]}
        self.assertEqual({c: (r["passed"], r["graded"]) for c, r in rows.items()}, {"H:flash": (0, 1), "H:direct": (0, 1)})
        ctx = self.ctx()
        self.assertEqual({r["score"] for r in s2m.graded_runs(ctx, s2m.load(ctx)[0], "H")}, {0.0}, "a timeout scores 0")


# -- P0 ------------------------------------------------------------------------

class Probes(Stage2Case):
    def p0(self, *args, mode="ok", check=True, **env):
        r = subprocess.run([sys.executable, str(PROBES / "agy_p0.py"), *args], capture_output=True, text=True, timeout=240,
                           env=self.env(mode, **env))
        if check:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def report(self):
        return json.loads((self.root / "private" / "agy-p0" / "report.json").read_text())["probes"]

    def test_the_list_names_every_probe_and_starts_no_model(self):
        out = self.p0("--list").stdout
        self.assertEqual([x.split(":")[0] for x in out.splitlines()], list(agy_p0.ORDER))
        self.assertEqual(self.agy_calls(), [])
        self.assertEqual(sorted(agy_p0.ORDER), sorted(agy_p0.probes_of(agy_p0.P0(None, None))))

    def test_a_failing_or_broken_probe_is_recorded_and_the_next_one_runs(self):
        self.s2("pin", "--source", str(self.agy))
        r = self.p0("--only", "tools,agents_md,pin", check=False)
        self.assertEqual(r.returncode, 1)
        found = self.report()
        self.assertEqual({n: found[n]["status"] for n in found}, {"tools": "FAIL", "agents_md": "INFO", "pin": "PASS"})
        self.assertFalse(found["tools"]["facts"]["wrote"])
        self.assertEqual([(t["status"], t["model"]) for t in found["tools"]["turns"]], [("SUCCESS", agy_p0.SMALL)])
        self.assertEqual(found["pin"]["turns"], [])
        self.assertIn("2 of 3 probes", r.stdout)
        with mock.patch.object(agy_p0.P0, "probe_pin", side_effect=RuntimeError("boom"), __doc__="x"), \
                mock.patch.dict(os.environ, self.env()), mock.patch("builtins.print"):
            self.assertEqual(agy_p0.main(["--only", "pin,agents_md"]), 1)
        found = self.report()
        self.assertEqual((found["pin"]["status"], found["agents_md"]["status"]), ("ERROR", "INFO"))
        self.assertIn("boom", found["pin"]["facts"]["error"])

    def test_a_probe_that_passed_is_not_run_again_unless_asked(self):
        self.s2("pin", "--source", str(self.agy))
        te.write(self.root / "private" / "agy-p0" / "report.json",
                 json.dumps({"probes": {n: {"status": "PASS", "agy": "1.5.12" if n != "agents_md" else "1.5.11"}
                                        for n in agy_p0.ORDER}}))
        r = self.p0(check=False)
        self.assertIn("helper: already PASS", r.stdout)
        self.assertIn("agents_md: running", r.stdout, "a pass on another agy is not a pass")
        self.assertEqual(len(self.agy_calls()), 1)
        self.p0("--only", "agents_md")
        self.assertEqual(len(self.agy_calls()), 2)

    def test_the_helper_probe_passes_with_a_working_relay_only(self):
        self.s2("pin", "--source", str(self.agy))
        self.p0("--only", "helper")
        facts = self.report()["helper"]["facts"]
        self.assertEqual((facts["H:flash-helper"]["answer"], facts["H:flash-helper"]["models"]), ("42", [FLASH]))
        self.assertEqual(facts["H:pro-helper"]["models"], [PRO])
        self.assertEqual(self.p0("--only", "helper", mode="no_helper", check=False).returncode, 1)

    def test_the_carbon_probe_passes_when_every_turn_ran_the_model_it_asked_for(self):
        self.s2("pin", "--source", str(self.agy))
        self.p0("--only", "carbon")
        facts = self.report()["carbon"]["facts"]
        self.assertEqual({k: v["models"] for k, v in facts.items()}, {f"{m} {f}": [m] for m in agy_p0.CARBON for f in ("quiet", "guarded")})
        self.assertEqual(self.p0("--only", "carbon", mode="status_error", check=False).returncode, 1)
        with mock.patch.object(agy_p0.Turn, "models", lambda self, conv=None: ["gemini-other"]), \
                mock.patch.dict(os.environ, self.env()), mock.patch("builtins.print"):
            self.assertEqual(agy_p0.main(["--only", "carbon"]), 1)

    def test_the_meter_floor_stops_the_probes(self):
        self.s2("pin", "--source", str(self.agy))
        r = self.p0("--only", "agents_md", check=False, FAKE_AGY_METERS=json.dumps({"gemini": [40, 100]}))
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.agy_calls(), [])

    def test_a_toy_project_has_the_harness_and_leaves_nothing_behind(self):
        self.s2("setup")
        ctx = self.ctx()
        p0 = agy_p0.P0(ctx, {})
        wd = p0.toy("x")
        p0.policy(wd)
        self.assertEqual(wd.parent, ctx.private / "work-guarded")
        self.assertTrue((wd / "TDD.md").is_file() and (wd / "features").is_dir())
        self.assertIn("bench@example.invalid", agy_p0.git(wd, "log", "-1", "--format=%ae"))
        policy = wd.parent / "policy" / (wd.name + ".json")
        self.assertEqual([json.loads(policy.read_text())[k] for k in ("v", "git_approve")], [2, True])
        p0.cleanup()
        self.assertFalse(wd.exists() or policy.exists())

    def test_the_guard_is_inside_a_git_repository_because_agy_stops_at_its_root(self):
        self.s2("pin", "--source", str(self.agy))
        self.p0("--only", "walkup")
        whole = json.loads((self.root / "private" / "agy-p0" / "report.json").read_text())
        self.assertEqual(whole["probes"]["walkup"]["facts"]["seen"], {"inside": True, "above": True})
        self.assertEqual(whole["setup_changed"], [])
        self.p0("--only", "walkup", FAKE_AGY_STOP_AT_GIT="1")
        self.assertEqual(self.report()["walkup"]["facts"]["seen"], {"inside": True, "above": False})
        self.assertEqual(self.p0("--only", "walkup", mode="no_hook", check=False).returncode, 1)
        target = self.home / ".gemini" / "config" / "plugins" / "p" / "state.json"
        r = self.p0("--only", "agents_md", FAKE_AGY_TOUCH_GLOBAL=str(target))
        self.assertIn("setup changed during the probes: plugins/p/state.json", r.stdout)
        whole = json.loads((self.root / "private" / "agy-p0" / "report.json").read_text())
        self.assertEqual(whole["setup_changed"], ["plugins/p/state.json"])

    def test_the_guard_inside_a_run_directory_reads_the_runs_policy_and_is_hidden(self):
        self.s2("setup")
        (self.root / "private" / "work-guarded" / ".agents" / "agents" / "bench-bulk-coder.md").write_text("coder\n")
        p0 = agy_p0.P0(self.ctx(), {})
        wd = p0.toy("x", agents=("bench-bulk-coder",))
        self.assertEqual(sorted(p.name for p in (wd / ".agents").rglob("*") if p.is_file()), ["bench-bulk-coder.md", "hooks.json"])
        self.assertFalse((wd / ".agents").is_symlink())
        self.assertEqual(agy_p0.git(wd, "status", "--porcelain"), "")
        self.assertNotIn(".agents", agy_p0.git(wd, "ls-files"))
        self.assertFalse((p0.toy("y", guarded=False) / ".git").exists())
        p0.policy(wd)
        command = json.loads((wd / ".agents" / "hooks.json").read_text())["agy-bench"]["PreToolUse"][0]["hooks"][0]["command"]

        def ask(tool, **args):
            payload = {"hookEventName": "PreToolUse", "cwd": str(wd), "modelName": agy_p0.SMALL, "conversationId": CHAT,
                       "toolCall": {"name": tool, "args": args}}
            return subprocess.run(command, shell=True, cwd=wd / ".agents", input=json.dumps(payload), capture_output=True,
                                  text=True).stdout
        self.assertIn("git command not allowed", ask("run_command", CommandLine="git push"))
        for tool, args in (("read_file", {"Path": str(wd / ".agents" / "hooks.json")}), ("list_dir", {"DirectoryPath": ".agents"}),
                           ("run_command", {"CommandLine": "cat .agents/hooks.json"}), ("run_command", {"CommandLine": "ls src/../.agents"})):
            self.assertIn('"deny"', ask(tool, **args), (tool, args))
        self.assertEqual(ask("read_file", Path=str(wd / "src" / "calc.py")), "")
        p0.cleanup()
        self.assertTrue((self.root / "private" / "work-guarded" / ".agents" / "hooks.json").is_file())

    def setUp(self):
        super().setUp()
        part = part_h()
        part["cells"].update({
            "H:flash-helper": {"kind": "helper", "model_id": FLASH, "relay_model": "gem-relay",
                               "helper_type": "bench-runner-flash", "pools": ["gemini"]},
            "H:pro-helper": {"kind": "helper", "model_id": PRO, "relay_model": "gem-relay",
                             "helper_type": "bench-runner-pro", "pools": ["gemini"]}})
        self.configure(parts={"H": part})


class Fork(unittest.TestCase):
    def test_a_forked_conversation_is_its_own_chat_and_the_original_stays(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"AGY_BENCH_HOME": tmp}):
            folder = store.conversations_dir()
            conv.make(folder, CHAT, CHAT, steps=[(f"I am {CHAT} in /w/p0-fork-a.", (10, 1, 0, 0))], workspace="/w/p0-fork-a")
            te.write(folder.parent / "brain" / CHAT / "scratch" / "x.txt", "kept")
            original = (folder / f"{CHAT}.db").read_bytes()
            new = agy_p0.fork_conversation(CHAT, "/w/p0-fork-a", "/w/p0-copy-a")
            self.assertNotEqual(new, CHAT)
            self.assertEqual(store.chat_of(new), new)
            self.assertEqual(store.final_text(new), f"I am {new} in /w/p0-copy-a.")
            self.assertEqual(store.usage(new), store.usage(CHAT))
            con = sqlite3.connect(folder / f"{new}.db")
            self.assertEqual(con.execute("SELECT cascade_id FROM trajectory_meta").fetchone(), (new,))
            con.close()
            self.assertEqual((folder / f"{CHAT}.db").read_bytes(), original)
            self.assertTrue((folder.parent / "brain" / new / "scratch" / "x.txt").is_file())
            longer = agy_p0.fork_conversation(CHAT, "/w/p0-fork-a", "/w/p0-fork-a-longer")
            self.assertIn("/w/p0-fork-a.", store.final_text(longer), "a path of another length is left alone")


if __name__ == "__main__":
    unittest.main()
