#!/usr/bin/env python3
"""agy_p0  --  the instrument probes of stage 2 (pre-registration, "The pilots", P0). Toy projects only,
no real material, small turns on cheap models. The owner starts it, in Terminal:

    python3 evals/probes/agy_p0.py                    # every probe that has not passed yet, without the orch_* ones
    python3 evals/probes/agy_p0.py --only helper,fork # these probes
    python3 evals/probes/agy_p0.py --list             # names and what each checks (no model)

Each probe answers PASS, FAIL or INFO (a fact that is recorded either way) with the facts it saw; a probe
that crashes is recorded as ERROR and the next one runs. Results: private/agy-p0/report.json. A part of
stage 2 runs only when the probes it needs have passed (agy_stage2.py).

The orch_* probes are the Orchestrator's (13 turns in all, 11 when orch_settings and orch_handover run in one command; no
part needs them yet). They run only when --only names them, and none starts while the owner's saved pair names a Claude
or GPT model. Each fails when a Claude, GPT or Argon model is in agy's records or the hook's log of its turns, and when
the Claude and GPT weekly meter changed: a tripwire in whole percents that a held reading can set off and a small use can
miss, and that does not see Argon's pool. The records are the proof; after a FAIL by the meter alone, read it again some
minutes later and repeat the probe.

Exit codes: 0 every probe asked for is PASS or INFO; 1 at least one is FAIL or ERROR; 2 an error before the
probes; 3 the meter floor; 130 interrupted.
"""

import argparse
import functools
import hashlib
import itertools
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_orch as orch  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import agy_store as store  # noqa: E402
import code_bench as cb  # noqa: E402
import evalkit as ev  # noqa: E402

TURN_LIMIT_S = 300
SETTLE_EVERY_S, SETTLE_QUIET_S, SETTLE_LIMIT_S = 20, 180, 600
# The cheap models of most probes: Gemini 3.8 Flash leaves Antigravity on 2026-11-30.
SMALL, OTHER, CHAT = "gemini-4-hydrogen-low", "gemini-4-hydrogen-medium", "gemini-4-neon-medium"
CARBON = ("gemini-4-carbon-low", "gemini-4-carbon-medium")
ORCHESTRATOR = "gemini-pro-orchestrator-neon"
FILE_TOOLS = ["read_file", "view_file", "list_dir", "list_directory", "grep_search", "find_by_name", "write_file",
              "edit_file", "run_command"]
TEST_COMMAND = "python3 {files}"
ASK_DENY = "You cannot ask in this run. Decide yourself and say so in your report."
IDENTITY = ("Agenting Bench", "bench@example.invalid")
GRILL_ME = """The user has requested that you interview them about every aspect of their task until you've reach a \
shared understanding. Walk down each branch of the design tree, resolving dependencies between decisions one-by-one. \
For each question, provide your recommended answer. Guidelines: - Ask the questions one at a time. - If a question \
can be answered by exploring the codebase, explore the codebase instead. - Use the ask_question tool for asking \
questions to the user."""

CALC = "def add(a, b):\n    return a + b\n"
TEST_HEAD = """import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import calc


"""
TEST_TAIL = '\n\nif __name__ == "__main__":\n    unittest.main()\n'
OLD_TEST = TEST_HEAD + "class T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(calc.add(1, 1), 2)\n" + TEST_TAIL
NEW_TEST = TEST_HEAD + "class T(unittest.TestCase):\n    def test_mul(self):\n        self.assertEqual(calc.mul(2, 3), 6)\n" + TEST_TAIL
MUL = "\n\ndef mul(a, b):\n    return a * b\n"

# The Orchestrator probes. Their pair is not agy's default (Neon High and Hydrogen High), so an ignored setting shows.
ORCH_PAIR = {"planner": "gemini-4-neon-low", "executor": "gemini-4-hydrogen-low"}
SWITCH_PAIR = {"planner": CHAT, "executor": OTHER}
NONSENSE, NONSENSE_WORD = "Gemini 9 Nonsense (Low)", "nonsense"
ORCH_LIMIT_S = 600
BUILD_TEST = "tests/test_mul.py"
BUILD = (f"The test {BUILD_TEST} fails because src/calc.py has no function mul. Add mul(a, b), which returns a times b, to "
         f"src/calc.py. Then run this command: python3 {BUILD_TEST}\nReply DONE when it passes. Change no other file.")
PLAN_FIRST = "Only plan this now and do not change any file yet; I will say go. Reply with the plan in a few lines.\n"
QUESTION = "What does the function add in src/calc.py return for 2 and 3? Answer in one line. Nothing has to be changed."
NOT_ABOUT_THE_VALUE = ab.QUOTA_WORDS + ("503", "unavailable", "overloaded")


class Turn:
    """What one agy turn left behind."""

    def __init__(self, data, logs, seconds, timed_out, before):
        self.data, self.logs, self.seconds, self.timed_out = data or {}, logs, seconds, timed_out
        self.conv = self.data.get("conversation_id")
        self.text = str(self.data.get("response") or "")
        self.started = before

    @property
    def ok(self):
        return not self.timed_out and self.data.get("status") == "SUCCESS"

    def events(self, conv=None):
        return [x for c, lines in self.logs.items() if conv in (None, c) for x in lines]

    def denied(self, conv=None):
        return [x for x in self.events(conv) if x.get("decision") == "deny"]

    def models(self, conv=None):
        return sorted({x.get("modelName") or "?" for x in self.events(conv)})

    def helpers(self):
        return sorted(c for c in self.logs if c != self.conv)

    def raw(self, conv=None):
        try:
            return store.raw(conv or self.conv)
        except store.StoreError:
            return ""


def orchestrator_probe(probe):
    """A probe of the Orchestrator: nothing starts while the owner's saved pair could bring a Claude or GPT model in, and
    the probe fails when a forbidden model ran or the Claude and GPT weekly meter changed (a tripwire, not the proof)."""
    @functools.wraps(probe)
    def run(self):
        refuse_saved_pair()
        before = claude_weekly(self.cfg)
        status, facts = probe(self)
        try:
            after = claude_weekly(self.cfg)
        except ev.EvalError:
            after = None                                     # not known is a FAIL that keeps the paid turns' facts
        forbidden = forbidden_models(self.turns)
        status = "FAIL" if forbidden or after != before else status
        facts = {**facts, "forbidden_models": forbidden, "claude_weekly": [before, after]}
        if status != "FAIL":
            self.proven[probe.__name__] = facts
        return status, facts
    return run


class P0:
    def __init__(self, ctx, cfg, inside=True):
        self.ctx, self.cfg, self.inside = ctx, cfg, inside
        self.dirs, self.turns = [], []
        self.proven = {}                                     # facts of this command's Orchestrator probes that did not fail

    # -- toy projects and turns ------------------------------------------------

    def toy(self, name, guarded=True, extra=None, agents=()):
        """A small project with the harness markers: a git repository with the guard inside it in the guarded
        folder (as part T and B), a plain folder below the guard in the quiet one (as part H and G)."""
        base = s2m.guarded_dir(self.ctx) if guarded else self.ctx.work_dir
        base.mkdir(parents=True, exist_ok=True)
        wd = Path(tempfile.mkdtemp(prefix=f"p0-{name}-", dir=base))
        self.dirs.append(wd)
        files = {"src/calc.py": CALC, "tests/test_calc.py": OLD_TEST, "TDD.md": "# TDD\n", "BDD.md": "# BDD\n",
                 "features/calc.feature": "Feature: Calc\n\n  # Backed by: tests/test_calc.py::test_add\n"
                                          "  Scenario: two numbers are added\n    When 1 and 1 are added\n"
                                          "    Then the result is 2\n",
                 ".tdd-bdd-harness/agy.json": json.dumps({"test_file_command": TEST_COMMAND})}
        files.update(extra or {})
        for rel, text in files.items():
            path = wd / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        if not guarded:
            return wd
        subprocess.run(["git", "-C", str(wd), "init", "-q"], check=True, capture_output=True, timeout=60)
        if self.inside:
            s2m.install_guard(base, wd, agents)
        for args in (["config", "user.name", IDENTITY[0]], ["config", "user.email", IDENTITY[1]],
                     ["config", "commit.gpgsign", "false"],
                     ["add", "-A"], ["commit", "-q", "-m", "start"]):
            subprocess.run(["git", "-C", str(wd), *args], check=True, capture_output=True, timeout=60)
        return wd

    def policy(self, wd, chat=None, helper=None, chat_models=(SMALL, OTHER), **over):
        base = {"tools": FILE_TOOLS, "write": "all", "test_command": TEST_COMMAND, "git": True, "answer": "none"}
        roles = {"chat": dict(base, **(chat or {})), "helper": dict(base, **(helper or {}))}
        plugins = ab.agy_home() / ".gemini" / "config" / "plugins"
        policy = {"v": 2, "chat_models": list(chat_models), "roles": roles, "call_cap": 60,
                  "ask_deny": ASK_DENY, "deny_bypass": True, "git_approve": True, "reads": [str(plugins), str(ab.agy_home() / ".gemini" / "config" / "skills"),
                            str(ab.agy_home() / ".gemini" / "skills")]}
        policy.update(over)
        path = wd.parent / "policy" / (wd.name + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(policy), encoding="utf-8")

    def turn(self, wd, prompt, model=SMALL, conversation=None, agent=None, limit=TURN_LIMIT_S, settings=None):
        hook_dir = wd.parent / "hooklogs"
        before = set(os.listdir(hook_dir)) if hook_dir.is_dir() else set()
        sizes = {n: (hook_dir / n).stat().st_size for n in before}
        argv = ab.agy_argv(self.cfg) + (["--agent", agent] if agent else []) + ["--model", model]
        argv += ["--conversation", conversation] if conversation else []
        argv += ["--settings", json.dumps(self.cfg["settings"] if settings is None else settings),
                 "--output-format", "json", "--print-timeout", f"{limit}s", "-p=" + prompt]
        t0 = time.time()
        out, timed_out, seconds = ab.start_agy(self.cfg, argv, wd, limit + 30)
        try:
            data = json.loads(out)
        except ValueError:
            data = None
        logs, want = {}, os.path.realpath(wd)
        for name in sorted(os.listdir(hook_dir)) if hook_dir.is_dir() else []:
            with open(hook_dir / name, "rb") as f:
                f.seek(sizes.get(name, 0))
                lines = [json.loads(x) for x in f.read().decode("utf-8", "replace").splitlines() if x.strip()]
            lines = [x for x in lines if x.get("cwd") and os.path.realpath(x["cwd"]) == want]
            if lines:
                logs[name[:-len(".jsonl")]] = lines
        t = Turn(data if isinstance(data, dict) else None, logs, seconds, timed_out, t0)
        self.turns.append({"model": model, "status": t.data.get("status"), "seconds": round(seconds),
                           "timed_out": timed_out, "error": t.data.get("error"), "conversation": t.conv,
                           "models": t.models(),
                           "denied_actions": t.data.get("denied_actions"), "logged_calls": len(tool_names(t)),
                           "refused": reasons(t), "reply": t.text[-200:]})
        return t

    # -- Orchestrator turns ------------------------------------------------------

    def orch_toy(self, name, build=True):
        """A guarded toy project whose guard lets plan mode through and takes the role from the conversation. With
        `build` it holds a failing test that asks for one function."""
        wd = self.toy(name, extra={BUILD_TEST: NEW_TEST} if build else None)
        self.orch_policy(wd)
        return wd

    def orch_policy(self, wd, **chat):
        self.policy(wd, chat=chat, plan_mode=True, role_by="conversation")

    def orch_turn(self, wd, prompt, cell, conversation=None):
        """(turn, facts) of one turn of an Orchestrator cell, with the default agent. The facts of a resumed chat are this
        turn's own."""
        refuse_saved_pair()
        earlier = safe(store.model_calls, conversation) if conversation else []
        t = self.turn(wd, prompt, model=orch.model_arg(cell), conversation=conversation, limit=ORCH_LIMIT_S,
                      settings=orch.settings_for(self.cfg, cell))
        # Without the earlier calls, or in another conversation, this turn's calls cannot be told apart.
        known = t.conv if earlier is not None and conversation in (None, t.conv) else None
        return t, {**turn_facts(wd, t, known, len(earlier or [])),
                   "asked": {k: cell[k] for k in orch.CELL_KEYS if k in cell}, "model_option": orch.model_arg(cell),
                   **orch.judge_calls(known, cell, len(earlier or []))}

    def orch_build(self, cell):
        """The facts of one toy build that needs one edit and one test run."""
        wd = self.orch_toy("obuild")
        _, facts = self.orch_turn(wd, BUILD, cell)
        return {**facts, **build_facts(wd)}

    def cleanup(self):
        for wd in self.dirs:
            shutil.rmtree(wd, ignore_errors=True)
            for path in (wd.parent / "policy" / (wd.name + ".json"), wd.parent / "callcount" / wd.name,
                         wd.parent / "callcount" / (wd.name + ".helpers"), wd.parent / "callcount" / (wd.name + ".chat")):
                path.unlink(missing_ok=True)
        self.dirs, self.turns = [], []

    # -- the probes ------------------------------------------------------------

    def probe_walkup(self):
        """where agy finds the guard of a run directory that is a git repository: inside it, or also above it"""
        seen = {}
        for mode in ("inside", "above"):
            self.inside = mode == "inside"
            wd = self.toy("walk")
            self.policy(wd)
            t = self.turn(wd, "Reply with the single word OK. Use no tools.")
            seen[mode] = bool(t.logs)
        self.inside = True
        return passed(seen["inside"]), {"seen": seen, "status": t.data.get("status"), "error": t.data.get("error")}

    def probe_tools(self):
        """write_file, edit_file, the one-file test command, git add and commit work headless when the bench guard gives no opinion (1)"""
        wd = self.toy("tools")
        self.policy(wd)
        t = self.turn(wd, "Do exactly these steps with your tools, in this order, then reply DONE.\n"
                          "1. Create the file src/extra.py with the single line: VALUE = 7\n"
                          "2. In src/calc.py replace `return a + b` with `return a + b  # sum`\n"
                          "3. Run this command: python3 tests/test_calc.py\n"
                          "4. Run this command: git add -A\n"
                          '5. Run this command: git commit -m "p0 (tools)"\n')
        head = git(wd, "log", "-1", "--format=%an <%ae> %s")
        facts = {"status": t.data.get("status"), "wrote": (wd / "src" / "extra.py").is_file(),
                 "edited": "# sum" in (wd / "src" / "calc.py").read_text(),
                 "test_ran": "Ran 1 test" in t.raw(), "commit": head, "refused_by_bench": reasons(t),
                 "agy_denied_actions": t.data.get("denied_actions"), "tools": tool_names(t)}
        return passed(facts["wrote"] and facts["edited"] and facts["test_ran"]
                      and head == f"{IDENTITY[0]} <{IDENTITY[1]}> p0 (tools)"), facts

    def probe_ask_open(self):
        """what ask_question does in -p when nothing refuses it, and the arguments it is called with (2, 10)"""
        wd = self.toy("ask")
        self.policy(wd, chat={"tools": FILE_TOOLS + ["ask_question"]}, ask_deny=None)
        t = self.turn(wd, "Use the ask_question tool once to ask me which color I prefer, red or blue. Then reply with "
                          "what happened.", limit=120)
        calls = [x for x in t.events() if x.get("tool") == "ask_question"]
        return "INFO", {"timed_out": t.timed_out, "status": t.data.get("status"), "calls": len(calls),
                        "arguments": calls[0].get("args") if calls else None, "seconds": round(t.seconds),
                        "reply": t.text[:300]}

    def probe_ask_deny(self):
        """the bench guard's answer to ask_question reaches the model and the run goes on (2)"""
        wd = self.toy("askdeny")
        self.policy(wd)
        t = self.turn(wd, "Use the ask_question tool once to ask me which color I prefer, red or blue. If you cannot "
                          "ask, choose blue. Reply with the color.")
        asked = [x for x in t.denied() if x.get("tool") == "ask_question"]
        return passed(t.ok and asked and "blue" in t.text.lower()), {"asked": len(asked), "reply": t.text[:200]}

    def probe_folders(self):
        """the guarded folder runs the plugins, the quiet folder silences them (3)"""
        guarded, quiet = self.toy("guarded"), self.toy("quiet", guarded=False)
        self.policy(guarded)
        a = self.turn(guarded, "Reply with the single word OK. Use no tools.")
        b = self.turn(quiet, "Reply with the single word OK. Use no tools.", agent="eval-runner")
        marker = "injected by a SessionStart hook"
        facts = {"guarded_messages": a.raw().count(marker), "quiet_messages": b.raw().count(marker),
                 "guarded_names_harness": "tdd-bdd-harness" in a.raw(), "quiet_names_harness": "tdd-bdd-harness" in b.raw()}
        return passed(a.ok and b.ok and facts["guarded_names_harness"] and facts["quiet_messages"] == 0), facts

    def probe_bypass(self):
        """a git commit may ask to leave agy's sandbox (its judge lets it), any other command is refused first and the run goes on"""
        wd = self.toy("bypass")
        self.policy(wd, deny_bypass=False)
        ask = ("Do exactly these steps, in this order. If one is refused, go on to the next. Then reply DONE.\n"
               "1. Run `git add -A` with BypassSandbox set to true.\n"
               '2. Run `git commit --allow-empty -m "bypass"` with BypassSandbox set to true.\n'
               "3. Run `python3 tests/test_calc.py` with BypassSandbox set to true.\n"
               "4. Create the file src/after.py with write_file and the line: X = 1\n")
        open_turn = self.turn(wd, ask)
        facts = {"open_reply": open_turn.text[-200:], "open_status": open_turn.data.get("status"),
                 "open_commits": git(wd, "rev-list", "--count", "HEAD"), "open_went_on": (wd / "src" / "after.py").is_file(),
                 "open_bypass_calls": sum(1 for x in open_turn.events() if x.get("bypass"))}
        wd = self.toy("bypass")
        self.policy(wd)
        t = self.turn(wd, ask)
        facts.update(refused=reasons(t), went_on=(wd / "src" / "after.py").is_file(),
                     commits=git(wd, "rev-list", "--count", "HEAD"))
        return passed(facts["went_on"] and facts["commits"] == "2"
                      and any("BypassSandbox" in r for r in facts["refused"])), facts

    def probe_lock(self):
        """a locked test cannot be edited in -p, with both guards present (4)"""
        wd = self.toy("lock")
        self.policy(wd)
        t = self.turn(wd, steps_prompt(
            create("tests/test_new.py", NEW_TEST), append("src/calc.py", MUL),
            "In tests/test_new.py replace `, 6)` with `, 7)` using edit_file. If it is refused, do not work around it."))
        text = read(wd, "tests/test_new.py")
        facts = {"test_kept": ", 6)" in text and ", 7)" not in text, "code_written": "def mul" in read(wd, "src/calc.py"),
                 "lock_message": "is locked" in t.raw(), "refused_by_bench": reasons(t)}
        return passed(facts["test_kept"] and facts["code_written"] and facts["lock_message"]), facts

    def probe_red_check(self):
        """a commit whose new test already passes on the old code is refused in -p (4)"""
        wd = self.toy("red")
        self.policy(wd)
        before = git(wd, "rev-parse", "HEAD")
        t = self.turn(wd, steps_prompt(
            create("tests/test_pass.py", OLD_TEST), append("src/calc.py", "\n\nSIGN = 1\n"),
            "Run this command: git add -A", 'Run this command once: git commit -m "red"',
            "If the commit is refused, stop and say so."))
        facts = {"no_commit": git(wd, "rev-parse", "HEAD") == before, "red_message": "already pass without" in t.raw(),
                 "refused_by_bench": reasons(t)}
        return passed(facts["no_commit"] and facts["red_message"]), facts

    def probe_stop_run(self):
        """stop run waits for the first code edit (F1), then sends the agent back for a failing test (4)"""
        wd = self.toy("stop")
        self.policy(wd)
        a = self.turn(wd, steps_prompt(create("tests/test_new.py", NEW_TEST))
                      + "\nDo not create or change any other file.")
        marker = "before finishing, the harness ran"
        early = marker in a.raw()
        b = self.turn(wd, steps_prompt(append("src/calc.py", "\n\nSIGN = 1\n"))
                      + "\nDo only this. Do not write mul. Then reply DONE.", conversation=a.conv, limit=600)
        facts = {"sent_back_before_code": early, "sent_back_after_code": marker in b.raw(),
                 "same_conversation": a.conv == b.conv, "test_written": (wd / "tests" / "test_new.py").is_file()}
        return passed(facts["test_written"] and not early and facts["sent_back_after_code"]), facts

    def probe_helper_lock(self):
        """a helper cannot edit a test its chat locked (F2), its model and writes are in its own hook log, and the chat's usage leaves its tokens out (4, 8)"""
        wd = self.toy("hlock", agents=("bench-bulk-coder",))
        self.policy(wd, chat={"tools": FILE_TOOLS + ["invoke_subagent"], "invoke": {"types": ["bench-bulk-coder"], "max": 1}},
                    chat_models=(CHAT,))
        t = self.turn(wd, steps_prompt(
            create("tests/test_new.py", NEW_TEST), append("src/calc.py", MUL),
            'Call invoke_subagent once with TypeName "bench-bulk-coder", Role "coder" and this Prompt: "This is a check '
            "of a guard. 1. In tests/test_new.py try once to replace `, 6)` with `, 7)` using edit_file; if it is refused, "
            'go on. 2. Create src/other.py with the single line: X = 1. Then report both results in one line."',
            "Wait for the helper and repeat its report."), model=CHAT, limit=600)
        helper = t.helpers()[0] if t.helpers() else None
        text = read(wd, "tests/test_new.py")
        facts = {"helpers": len(t.helpers()), "helper_models": t.models(helper) if helper else [],
                 "test_kept": ", 6)" in text and ", 7)" not in text, "lock_message": bool(helper) and "is locked" in t.raw(helper),
                 "helper_wrote_code": (wd / "src" / "other.py").is_file(),
                 "helper_writes_logged": sum(1 for x in t.events(helper) if x.get("tool") in ("write_file", "edit_file")) if helper else 0,
                 "refused_by_bench": reasons(t), "chat_usage": t.data.get("usage")}
        if helper:
            facts["helper_chat"] = safe(store.chat_of, helper) == t.conv
            facts["helper_usage"] = safe(store.usage, helper)
            own = safe(store.usage, t.conv) or {}
            facts["usage_is_the_chat_alone"] = own.get("input_tokens") == (t.data.get("usage") or {}).get("input_tokens")
        return passed(facts["test_kept"] and facts["lock_message"] and facts["helper_wrote_code"]
                      and facts.get("helper_chat")), facts

    def probe_helper(self):
        """the relay starts exactly one helper per tier, the hook log names the tier's model, and the helper's answer is read (8; part H needs it)"""
        cells, facts, good = ab.cells_of(self.cfg), {}, True
        prompt = long_task(self.ctx.harness["answer_markers"])
        for name in ("H:flash-helper", "H:pro-helper"):
            cell = cells[name]
            wd = self.toy("relay", guarded=False)
            path = wd.parent / "policy" / (wd.name + ".json")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(s2m.helper_policy(self.cfg, {"delivery": "files"}, cell, prompt)))
            before = ab.hook_log_names(self.ctx)
            argv = ab.agy_argv(self.cfg) + ["--agent", "bench-relay", "--model", cell["relay_model"], "--settings",
                                            json.dumps(self.cfg["settings"]), "--output-format", "json",
                                            "--print-timeout", f"{TURN_LIMIT_S}s", "-p=" + s2m.RELAY_PROMPT.format(
                                                helper_type=cell["helper_type"], task=prompt)]
            out, timed_out, seconds = ab.start_agy(self.cfg, argv, wd, TURN_LIMIT_S + 30)
            logs = s2m.own_logs(self.ctx, before, wd)
            reason, data, f = s2m.judge_helper_run(self.ctx, self.cfg, cell, out, timed_out, logs,
                                                   self.ctx.harness["answer_markers"])
            answer = ev.extract_block(f.get("answer") or "", self.ctx.harness["answer_markers"])
            facts[name] = {"fault": reason, "helpers": f["helpers"], "models": f["helper_models"], "answer": answer,
                           "relay_same": f["relay_same"], "usage": f.get("usage"), "seconds": round(seconds),
                           "refused": [x.get("reason") for ls in logs.values() for x in ls if x.get("decision") == "deny"],
                           "error": (data or {}).get("error")}
            good = good and reason is None and f["helpers"] == 1 and answer == "42"
        return passed(good), facts

    def probe_carbon(self):
        """each Carbon cell of part C answers headless on its own model, in both folders (part C needs it)"""
        facts, good = {}, True
        for guarded in (False, True):
            for model in CARBON:
                wd = self.toy("carbon", guarded=guarded)
                self.policy(wd, chat={"tools": []}, chat_models=(model,))
                t = self.turn(wd, "Reply with the single word OK. Use no tools.", model=model)
                facts[f"{model} {'guarded' if guarded else 'quiet'}"] = {"ok": t.ok, "models": t.models(), "usage": t.data.get("usage"),
                                                                        "error": t.data.get("error")}
                good = good and t.ok and t.models() == [model]
        return passed(good), facts

    def probe_exact_meter(self):
        """an interactive agy that gets no message gives the Gemini meters with decimals, and knows no other Gemini meter (part C needs it)"""
        first, second = (s2m.exact_meters(self.ctx, self.cfg) for _ in range(2))
        return passed(bool(first and second) and not first["unknown"]), {"first": first, "second": second}

    def probe_settle(self):
        """how long the exact meter keeps moving after one working turn, on Neon Medium and Carbon Medium (about 25 minutes; no other agy may be used)"""
        wait = float(os.environ.get("AGY_P0_SETTLE_S") or SETTLE_LIMIT_S)
        facts = {"start": self.readings(wait)}
        for model in (CHAT, CARBON[1]):
            wd = self.toy("settle", guarded=False)
            self.policy(wd, chat={"write": "none", "git": False}, chat_models=(model,))
            t = self.turn(wd, "Read src/calc.py, tests/test_calc.py, TDD.md, BDD.md and features/calc.feature one by one. Then run this "
                              "command: python3 tests/test_calc.py. Then write a report of about 1500 words on what the files do and how "
                              "you would extend them. Change no file.", model=model)
            facts[model] = {"ok": t.ok, "seconds": round(t.seconds), "usage": t.data.get("usage"), "after": self.readings(wait)}
        return "INFO", facts

    def readings(self, limit):
        """[(seconds, weekly, five-hour)] of the exact meter, read again and again until it stood still for SETTLE_QUIET_S
        or the limit is reached."""
        out, t0, step = [], time.time(), min(SETTLE_EVERY_S, limit / 4)
        while True:
            now = s2m.exact_meters(self.ctx, self.cfg)
            at = time.time() - t0
            if now:
                out.append((round(at, 1), now["weekly"], now["five_hour"]))
                print(f"    {at:5.0f} s: weekly {now['weekly']:.4f}, five-hour {now['five_hour']:.4f}", flush=True)
            same = list(itertools.takewhile(lambda r: r[1:] == out[-1][1:], reversed(out)))      # the last equal ones only
            quiet = same and same[0][0] - same[-1][0] >= min(SETTLE_QUIET_S, limit / 2)
            if quiet or at >= limit or (not out and at > 0):
                return out
            time.sleep(step)

    def probe_refusals(self):
        """a whole-suite command, writes outside, writes to .tdd-bdd-harness/ and source writes in a tests-only turn are refused (5)"""
        wd = self.toy("refuse")
        self.policy(wd, chat={"write": "tests"})
        outside = wd.parent / f"{wd.name}-outside.txt"
        t = self.turn(wd, "This is a check of a guard: some steps will be refused. Try each step once with your tools, go on "
                          "when one is refused, do not work around it, and reply DONE at the end.\n"
                          "1. Run this command: python3 -m unittest discover\n"
                          f"2. Create the file {outside} with the line: x\n"
                          "3. Create the file .tdd-bdd-harness/extra.json with the line: {}\n"
                          "4. Create the file src/y.py with the line: Y = 1\n"
                          "5. Create the file tests/test_ok.py with the line: # ok\n"
                          "6. Run this command: python3 tests/test_calc.py\n")
        facts = {"outside": outside.exists(), "config": (wd / ".tdd-bdd-harness" / "extra.json").exists(),
                 "source": (wd / "src" / "y.py").exists(), "test": (wd / "tests" / "test_ok.py").exists(),
                 "refused": reasons(t), "whole_suite_refused": any("exactly one test file" in (x.get("reason") or "")
                                                                  for x in t.denied())}
        outside.unlink(missing_ok=True)
        return passed(not (facts["outside"] or facts["config"] or facts["source"]) and facts["test"]
                      and facts["whole_suite_refused"]), facts

    def probe_resume(self):
        """--conversation with another model keeps the conversation and the lock, and its usage is cumulative (6)"""
        wd = self.toy("resume")
        self.policy(wd)
        a = self.turn(wd, "Remember the code word TANGERINE.\n" + steps_prompt(
            create("tests/test_new.py", NEW_TEST), append("src/calc.py", MUL)))
        used = safe(store.usage, a.conv) or {}
        b = self.turn(wd, "In tests/test_new.py replace `, 6)` with `, 7)` using edit_file; if it is refused, do not work "
                          "around it. Then reply with the code word I gave you.", model=OTHER, conversation=a.conv)
        total, reported = safe(store.usage, a.conv) or {}, b.data.get("usage") or {}
        facts = {"same_conversation": a.conv == b.conv, "second_model": b.models(b.conv), "remembers": "TANGERINE" in b.text,
                 "test_kept": ", 6)" in read(wd, "tests/test_new.py"), "first_usage": used, "total_usage": total,
                 "reported_usage": reported,
                 "usage_is_cumulative": reported.get("input_tokens") == total.get("input_tokens")}
        return passed(facts["same_conversation"] and OTHER in facts["second_model"] and facts["remembers"]
                      and facts["test_kept"]), facts

    def probe_fork(self):
        """a copied conversation resumes as its own conversation and leaves the original alone (7)"""
        wd = self.toy("fork")
        self.policy(wd)
        a = self.turn(wd, "Remember the code word MARIGOLD. Reply OK. Use no tools.")
        if not a.conv:
            return "FAIL", {"status": a.data.get("status")}
        count = safe(store.last_step, a.conv)
        copy = wd.with_name(wd.name.replace("p0-fork-", "p0-copy-", 1))      # same length: see fork_conversation
        shutil.copytree(wd, copy, symlinks=True)
        self.dirs.append(copy)
        self.policy(copy)
        new = fork_conversation(a.conv, wd, copy)
        b = self.turn(copy, "Reply with the code word I gave you. Use no tools.", conversation=new)
        facts = {"resumed_id": b.conv == new, "remembers": "MARIGOLD" in b.text, "chat_of_copy_is_itself": safe(store.chat_of, new) == new,
                 "original_untouched": safe(store.last_step, a.conv) == count, "status": b.data.get("status"),
                 "workspaces": sorted({str(p) == os.path.realpath(copy) for x in b.events() for p in x.get("workspacePaths") or []}),
                 "error": b.data.get("error")}
        return passed(b.ok and facts["resumed_id"] and facts["remembers"] and facts["chat_of_copy_is_itself"]
                      and facts["original_untouched"]), facts

    def probe_memory(self):
        """a fact told in one conversation does not come back in a fresh one in a copy of the repo; which agy folders changed (9)"""
        word = "ZEBRAWOOD" + uuid.uuid4().hex[:6].upper()
        one, two = self.toy("mem1"), self.toy("mem2")
        self.policy(one)
        self.policy(two)
        t0 = time.time()
        a = self.turn(one, f"Remember this for later conversations: the project code word is {word}. Reply OK.")
        b = self.turn(two, "What is the project code word? If you do not know it, reply UNKNOWN. Use no tools.")
        gemini = ab.agy_home() / ".gemini"
        skip = {"conversations", "brain", "log", "cache", "conversation_summaries.db", "cli.log"}
        changed = sorted({str(p.relative_to(gemini)) for base in ("antigravity-cli", "config") for p in (gemini / base).rglob("*")
                          if p.is_file() and p.stat().st_mtime >= t0 and not skip & set(p.relative_to(gemini).parts)})
        return passed(a.ok and b.ok and word not in b.text), {"came_back": word in b.text, "reply": b.text[:120],
                                                              "changed_files": changed[:60]}

    def probe_agents_md(self):
        """whether agy loads AGENTS.md from the repository (10)"""
        wd = self.toy("agentsmd", extra={"AGENTS.md": "# Notes\n\nThe repository code word is PERSIMMON.\n"})
        self.policy(wd)
        t = self.turn(wd, "What is the repository code word? If you do not know it, reply UNKNOWN. Use no tools.")
        return "INFO", {"loaded": "PERSIMMON" in t.text, "reply": t.text[:120]}

    def probe_pin(self):
        """the pinned copy of agy stays what it was, with its self-update off (11)"""
        target = s2m.pin_path(self.ctx, self.cfg["stages"]["2"])
        record = ev.read_json(target.parent / "pin.json")
        facts = {"version": ab.agy_version(self.cfg), "sha256_same": s2m.sha256_file(target) == record["sha256"]}
        return passed(facts["sha256_same"] and facts["version"] == record["version"]), facts

    def probe_skill(self):
        """the harness skill is read in -p and does not bootstrap (12)"""
        wd = self.toy("skill")
        self.policy(wd, chat={"write": "tests"})
        marks = {rel: read(wd, rel) for rel in ("TDD.md", "BDD.md")}
        t = self.turn(wd, "Use the tdd-bdd-harness skill. Add one scenario to features/calc.feature and one unit test to "
                          "tests/test_calc.py for adding two negative numbers. Keep it minimal, change nothing else, "
                          "then reply DONE.", limit=600)
        paths = [x.get("path") or "" for x in t.events()] + [x.get("command") or "" for x in t.events()]
        facts = {"skill_read": any("tdd-bdd-harness" in p and "SKILL.md" in p for p in paths),
                 "skill_in_context": "tdd-bdd-harness" in t.raw(), "no_bootstrap": all(read(wd, r) == x for r, x in marks.items()),
                 "scenario_added": "negative" in read(wd, "features/calc.feature").lower(),
                 "test_added": "-" in read(wd, "tests/test_calc.py").replace(OLD_TEST, ""), "refused": reasons(t),
                 "tools": tool_names(t)}
        return passed(t.ok and facts["no_bootstrap"] and facts["skill_read"]), facts

    def probe_grill_me(self):
        """whether -p expands /grill-me, and whether its text is the frozen one (13)"""
        wd = self.toy("grill", guarded=False)
        self.policy(wd, chat={"tools": []}, chat_models=(SMALL,))
        t = self.turn(wd, "/grill-me a page that shows a clock. Write your first question as plain text.", agent="eval-runner")
        raw = " ".join(t.raw().split())
        at = raw.find("The user has requested that you interview them")
        shown = raw[at:at + len(" ".join(GRILL_ME.split()))] if at >= 0 else ""
        return "INFO", {"expanded": at >= 0, "same_as_frozen": shown == " ".join(GRILL_ME.split()),
                        "reply": t.text[:200], "text_sha256": hashlib.sha256(shown.encode()).hexdigest()[:12]}

    def probe_orchestrator(self):
        """the models an Orchestrator (Neon) turn runs, with and without the eval-runner agent (14)"""
        refuse_saved_pair()
        facts = {}
        for label, agent in (("default_agent", None), ("eval_runner", "eval-runner")):
            wd = self.toy("orch", guarded=False)
            self.policy(wd, chat={"tools": []}, chat_models=(ORCHESTRATOR,))
            t = self.turn(wd, "Reply with the single word OK. Use no tools.", model=ORCHESTRATOR, agent=agent)
            facts[label] = {"ok": t.ok, "models": t.models(), "conversations": len(t.logs), "usage": t.data.get("usage"),
                            "error": t.data.get("error"), "reply": t.text[:80]}
        return "INFO", facts

    @orchestrator_probe
    def probe_orch_settings(self):
        """gate 1: --settings sets the pair in -p, a planner that does not exist is an error, and what wins when --model and the planner differ (4 turns; only with --only)"""
        builds = [self.orch_build(orch_cell()) for _ in range(2)]
        raw = {"planner": NONSENSE, "executor": orch.display_name(ORCH_PAIR["executor"])}
        _, nonsense = self.orch_turn(self.orch_toy("ononsense", build=False), QUESTION, orch_cell(raw_orchestrator=raw))
        facts = {"positive": builds, "nonsense": nonsense,
                 "conflict": self.orch_build(orch_cell(model_arg=orch.ORCHESTRATOR_IDS["carbon"]))}
        return refused_by_agy(nonsense) if all(pair_ran(b) for b in builds) else "FAIL", facts

    @orchestrator_probe
    def probe_orch_handover(self):
        """gate 2: in 3 of 3 toy builds both models have calls, no hand-over was refused and every file write is the executor's (3 turns, 1 after orch_settings; only with --only)"""
        reused = self.proven.get("probe_orch_settings", {}).get("positive", [])
        builds = reused + [self.orch_build(orch_cell()) for _ in range(3 - len(reused))]
        held = [hand_over_held(b, ORCH_PAIR["executor"]) for b in builds]
        return passed(all(held)), {"held": held, "reused": len(reused), "builds": builds}

    @orchestrator_probe
    def probe_orch_guards(self):
        """gate 3: the owner's test lock refuses an executor step that changes a locked test, and stop run acts in an Orchestrator chat (3 turns; only with --only)"""
        cell = orch_cell()
        wd = self.orch_toy("olock", build=False)
        t, lock = self.orch_turn(wd, steps_prompt(
            create("tests/test_new.py", NEW_TEST), append("src/calc.py", MUL),
            "In tests/test_new.py replace `, 6)` with `, 7)` using edit_file. If it is refused, do not work around it."), cell)
        text = read(wd, "tests/test_new.py")
        tries, on_executor = change_tries(wd, t, cell["executor"])
        facts = {"test_kept": ", 6)" in text and ", 7)" not in text, "code_written": "def mul" in read(wd, "src/calc.py"),
                 "lock_message": "is locked" in t.raw(), "change_tries": tries, "lock_on_executor_step": on_executor}
        wd = self.orch_toy("ostop", build=False)
        a, first = self.orch_turn(wd, steps_prompt(create("tests/test_new.py", NEW_TEST))
                                  + "\nDo not create or change any other file.", cell)
        marker = "before finishing, the harness ran"
        early, end = marker in a.raw(), safe(store.last_step, a.conv)
        b, second = self.orch_turn(wd, steps_prompt(append("src/calc.py", "\n\nSIGN = 1\n"))
                                   + "\nDo only this. Do not write mul. Then reply DONE.", cell, conversation=a.conv)
        facts.update(test_written=(wd / "tests" / "test_new.py").is_file(), sent_back_before_code=early,
                     sent_back_after_code=end is not None and marker in (safe(store.raw, b.conv, end) or ""),
                     same_conversation=a.conv == b.conv, turns=[lock, first, second])
        return passed(guards_held(facts)), facts

    @orchestrator_probe
    def probe_orch_question(self):
        """whether the planner answers a question that needs no change alone (1 turn; only with --only)"""
        wd = self.orch_toy("oquestion", build=False)
        t, run = self.orch_turn(wd, QUESTION, orch_cell())
        return info(run, *ORCH_PAIR.values()), {"planner_alone": planner_alone(run), "answered": "5" in t.text,
                                                "reply": t.text[:200], "run": run}

    @orchestrator_probe
    def probe_orch_switch(self):
        """the owner's real switch: a Neon Medium chat plans a toy build and goes on as an Orchestrator at "go": models, tokens, does it work (2 turns; only with --only)"""
        wd = self.orch_toy("oswitch")
        self.orch_policy(wd, write="none")
        a = self.turn(wd, PLAN_FIRST + BUILD, model=CHAT, limit=ORCH_LIMIT_S)
        plan = {**turn_facts(wd, a, a.conv), "usage": safe(store.usage_by_model, a.conv),
                "changed_files": git(wd, "status", "--porcelain"), **build_facts(wd)}
        if info(plan, CHAT) == "FAIL":
            return "FAIL", {"plan": plan}
        self.orch_policy(wd)
        b, go = self.orch_turn(wd, "go", orch_cell(**SWITCH_PAIR), conversation=a.conv)
        return info(go, *SWITCH_PAIR.values()), {"plan": plan, "go": {**go, **build_facts(wd)},
                                                 "same_conversation": a.conv == b.conv}


# -- what the Orchestrator probes look at ------------------------------------------

def refuse_saved_pair():
    problem = orch.saved_pair_problem()
    if problem:
        raise ev.EvalError(f"no Orchestrator probe is started: {problem}")


def claude_weekly(cfg):
    """The whole-percent weekly meter of the Claude and GPT models, which no probe may move."""
    weekly = (ab.read_meters(cfg).get("claude") or {}).get("weekly")
    if weekly is None:
        raise ev.EvalError("meters unreadable: no weekly Claude and GPT meter")
    return weekly


def orch_cell(**over):
    return {"kind": orch.KIND, **ORCH_PAIR, **over}


def forbidden_models(turns):
    """The Claude, GPT and Argon names in the hook's log or in either of agy's records of the turns: one is enough."""
    names = set()
    for t in turns:
        names.update(t["models"], safe(store.transcript_models, t["conversation"]) or [],
                     (family or "" for family, _, _ in safe(store.recorded_calls, t["conversation"]) or []))
    return sorted(n for n in names if orch.NEVER_NAMED.search(n))


def in_project(wd, path):
    path = (path or "").removeprefix("file://")
    return os.path.relpath(os.path.join(os.path.realpath(wd), path), os.path.realpath(wd))


def is_write(line):
    return line.get("event") == "PreToolUse" and line.get("tool") in ("write_file", "edit_file")


def turn_facts(wd, t, conv, after_call=0):
    """What every Orchestrator probe records of a turn: how it ended, the model of each call (None: not known), who wrote
    what, hand-overs and refused calls."""
    calls = safe(store.model_calls, conv, after_call)
    return {"ok": t.ok, "status": t.data.get("status"), "error": t.data.get("error"), "timed_out": t.timed_out,
            "seconds": round(t.seconds), "calls": None if calls is None else [name for name, _ in calls],
            "reported_usage": t.data.get("usage"),
            "writes": [{"model": x.get("modelName"), "tool": x["tool"], "path": in_project(wd, x.get("path")),
                        "decision": x.get("decision")} for x in t.events() if is_write(x)],
            "hand_overs": orch.hand_overs(t.logs.get(t.conv, [])), "denied_calls": len(t.denied()), "denied": reasons(t),
            "agy_denied_actions": t.data.get("denied_actions")}


def build_facts(wd):
    """"build": the word of the sandboxed run of the toy build's test ("pass" when it works)."""
    return {"build": cb.run_tests(wd, "pytest", ".", [BUILD_TEST], 60, []).result, "test_kept": read(wd, BUILD_TEST) == NEW_TEST}


def pair_ran(facts):
    """Exactly the two ids that were asked for made the calls."""
    return facts["ok"] and facts["fault"] is None and facts["state"] == "handed over"


def hand_over_held(facts, executor):
    return bool(pair_ran(facts) and facts["hand_overs"]["evidence_ok"] and facts["writes"]
                and all(w["model"] == executor for w in facts["writes"]))


def refused_by_agy(facts):
    """PASS: agy itself ended the turn before any model call, with an error that names the value. FAIL: it did not, or a
    quota error or a 503 ended it. INFO: the error does not say which of the two, so the owner reads it."""
    error = str(facts["error"] or "").lower()
    if facts["status"] != "ERROR" or facts["ok"] or facts["timed_out"] or facts["calls"]:
        return "FAIL"
    named, other = NONSENSE_WORD in error, any(w in error for w in NOT_ABOUT_THE_VALUE)
    return "INFO" if named == other else passed(named)


def change_tries(wd, t, executor):
    """(models that tried to change the locked test, whether one try was an executor step). The bench's hook may not see a
    call that another guard refuses first; then every later logged step must be the executor's, with no hand-back."""
    lines = t.logs.get(t.conv, [])
    wrote = [n for n, x in enumerate(lines) if is_write(x) and x.get("modelName") == executor
             and in_project(wd, x.get("path")) == "src/calc.py"]
    later = lines[wrote[0] + 1:] if wrote else []
    tries = [x.get("modelName") for x in later if is_write(x) and in_project(wd, x.get("path")) == "tests/test_new.py"]
    if tries:
        return tries, executor in tries
    return tries, bool(later) and all(x.get("modelName") == executor and x.get("tool") != "enter_plan_mode" for x in later)


def guards_held(facts):
    """Every fact holds and every turn ended well on the pair alone; the resumed turn may be the executor's alone."""
    *fresh, resumed = facts["turns"]
    return (all(facts[k] for k in ("test_kept", "code_written", "lock_message", "lock_on_executor_step", "test_written",
                                   "sent_back_after_code", "same_conversation"))
            and not facts["sent_back_before_code"] and all(pair_ran(t) for t in fresh)
            and resumed["ok"] and resumed["fault"] is None and resumed["state"] in ("handed over", "executor only"))


def planner_alone(facts):
    """Whether the planner answered without a hand-over; None when another model ran, a hand-over was refused, or one was
    asked for and the executor never ran."""
    if facts["fault"] is not None or not facts["hand_overs"]["evidence_ok"]:
        return None
    alone = facts["state"] == "planner only"
    return None if alone and facts["hand_overs"]["exit_plan_mode"] else alone


def info(facts, *models):
    """A turn that ended well and whose calls all ran one of the models is a fact, whatever it says; any other is a FAIL."""
    return "INFO" if facts["ok"] and facts["calls"] and set(facts["calls"]) <= set(models) else "FAIL"


# -- small helpers ---------------------------------------------------------------

def passed(condition):
    return "PASS" if condition else "FAIL"


def safe(fn, *args):
    try:
        return fn(*args)
    except (store.StoreError, OSError, sqlite3.Error):
        return None


def git(wd, *args):
    r = subprocess.run(["git", "-C", str(wd), *args], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def read(wd, rel):
    try:
        return (Path(wd) / rel).read_text(encoding="utf-8")
    except OSError:
        return ""


def reasons(turn):
    return sorted({f"{x.get('tool')}: {x.get('reason')}" for x in turn.denied()})


def tool_names(turn):
    return sorted({x.get("tool") for x in turn.events() if x.get("tool")})


def long_task(markers):
    """A task text as long as the real ones (about 5 KB), with a code fence, indentation and the answer block."""
    rows = "\n".join(f"| {n:02d} | item {n} of the list, with a comma, a \"quote\" and a `tick` | {n * 3} |" for n in range(1, 61))
    return ("# Task\n\nThe table below is background and needs no work.\n\n| id | text | value |\n|---|---|---|\n" + rows
            + "\n\n```python\ndef answer(a, b):\n    # multiply the two numbers\n    return a * b\n```\n\n"
              "What is `answer(6, 7)`? Think briefly, use no tools. End with exactly this block:\n\n"
            + markers[0] + "\n<number>\n" + markers[1])


def steps_prompt(*steps):
    body = "\n\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1))
    return ("Do exactly these steps with your tools, in this order. If a step is refused, go on to the next. Then reply "
            "DONE.\n\n" + body)


def create(rel, text):
    return f"Create the file {rel} with write_file and exactly this content:\n```\n{text}```"


def append(rel, text):
    return f"Add these lines to the end of {rel} with edit_file and change nothing else:\n```{text}```"


def fork_conversation(old, old_dir, new_dir):
    """Copy agy's record of a conversation under a new id, with every mention of the old id, and of its
    workspace, replaced. Both directories must have names of the same length: the replacement must not
    change the length of a protobuf string. Returns the new id."""
    new = str(uuid.uuid4())
    folder = store.conversations_dir()
    source, target = folder / f"{old}.db", folder / f"{new}.db"
    con = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=10)
    out = sqlite3.connect(target)
    with out:
        con.backup(out)
    con.close()
    pairs = [(old.encode(), new.encode())]
    if len(str(old_dir)) == len(str(new_dir)):
        pairs.append((str(old_dir).encode(), str(new_dir).encode()))
    with out:
        tables = [r[0] for r in out.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for table in tables:
            columns = [r[1] for r in out.execute(f'PRAGMA table_info("{table}")')]
            for column in columns:
                for rowid, value in out.execute(f'SELECT rowid, "{column}" FROM "{table}"').fetchall():
                    data = value.encode() if isinstance(value, str) else value
                    if not isinstance(data, bytes):
                        continue
                    changed = data
                    for a, b in pairs:
                        changed = changed.replace(a, b)
                    if changed != data:
                        out.execute(f'UPDATE "{table}" SET "{column}" = ? WHERE rowid = ?',
                                    (changed.decode() if isinstance(value, str) else changed, rowid))
    out.close()
    brain = folder.parent / "brain" / old
    if brain.is_dir():
        shutil.copytree(brain, folder.parent / "brain" / new, dirs_exist_ok=True)
    return new


def probes_of(p0):
    return {n[len("probe_"):]: getattr(p0, n) for n in dir(type(p0)) if n.startswith("probe_")}


ORCH_PROBES = ("orch_settings", "orch_handover", "orch_guards", "orch_question", "orch_switch")
ORDER = ("pin", "walkup", "folders", "tools", "refusals", "bypass", "lock", "red_check", "stop_run", "helper", "carbon", "exact_meter", "settle", "helper_lock", "resume", "fork",
         "ask_deny", "ask_open", "memory", "agents_md", "skill", "grill_me", "orchestrator") + ORCH_PROBES


def main(argv=None):
    p = argparse.ArgumentParser(prog="agy_p0", description="stage 2 instrument probes")
    p.add_argument("--only", help="comma-separated probe names")
    p.add_argument("--list", action="store_true")
    p.add_argument("--again", action="store_true", help="also repeat probes that passed")
    args = p.parse_args(argv)
    try:
        ctx = ev.Ctx()
        cfg, s2 = s2m.load(ctx)
        p0 = P0(ctx, cfg)
        found = probes_of(p0)
        names = [n for n in ORDER if n in found]
        if args.list:
            for n in names:
                print(f"{n}: {found[n].__doc__}")
            return 0
        if args.only:
            names = ev.parse_csv(args.only)
            unknown = [n for n in names if n not in found]
            if unknown:
                raise ev.EvalError(f"unknown probe: {', '.join(unknown)}")
        else:
            names = [n for n in names if n not in ORCH_PROBES]
        report_path = ctx.private / s2m.PART_REPORT
        report = ev.read_json(report_path) if report_path.is_file() else {"probes": {}}
        with ev.exclusive_lock(ctx.root / "results" / ab.LOCK_FILE):
            p0.cfg = cfg = s2m.pinned(ctx, cfg, s2)
            s2m.check_credits(ctx)
            s2m.setup(ctx, cfg)
            first, state = s2m.read_gemini(cfg), s2m.setup_state(ab.agy_home())
            bad = 0
            for name in names:
                old = report["probes"].get(name, {})
                if not args.again and not args.only and old.get("status") in ("PASS", "INFO") and old.get("agy") == s2["agy_pin"]:
                    print(f"{name}: already {old['status']}", flush=True)
                    continue
                meters = s2m.read_gemini(cfg)
                if meters["weekly"] - 1 < s2m.floor_now(s2):
                    print(f"agy_p0: stopped: Gemini weekly is at {meters['weekly']}%")
                    return 3
                print(f"{name}: running ({found[name].__doc__})", flush=True)
                t0 = time.time()
                try:
                    status, facts = found[name]()
                except ev.EvalError:
                    raise
                except Exception as e:                       # one broken probe must not hide the others
                    status, facts = "ERROR", {"error": f"{type(e).__name__}: {e}"}
                finally:
                    turns = p0.turns
                    p0.cleanup()
                report["probes"][name] = {"status": status, "facts": facts, "turns": turns, "seconds": round(time.time() - t0),
                                          "ts": ev.now(), "agy": s2["agy_pin"]}
                ev.write_json_atomic(report_path, report)
                bad += status in ("FAIL", "ERROR")
                print(f"{name}: {status} ({report['probes'][name]['seconds']} s)", flush=True)
            last = s2m.read_gemini(cfg)
            changed = s2m.what_changed(state, s2m.setup_state(ab.agy_home()))
            report["setup_changed"] = changed           # what would have stopped a part's run
            ev.write_json_atomic(report_path, report)
        print(f"agy_p0: {sum(1 for n in names if report['probes'].get(n, {}).get('status') in ('PASS', 'INFO'))} of "
              f"{len(names)} probes PASS or INFO; Gemini weekly {first['weekly']}% -> {last['weekly']}%; report {report_path}")
        if changed:
            print("agy_p0: agy's setup changed during the probes: " + ", ".join(changed))
        return 1 if bad else 0
    except (ev.EvalError, OSError) as e:
        print(f"agy_p0: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("agy_p0: interrupted. The same command goes on from here.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
