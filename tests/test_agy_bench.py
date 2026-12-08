"""Tests for evals/probes/agy_bench.py and evals/agy/eval_hook.py: the Antigravity eval bench.

Every test works in a temporary evals directory (AGENTING_EVALS_DIR, built by test_evalkit's
EvalTestCase) with `agy` replaced by tests/fixtures/fake_agy.py. No test makes a model call. The
fake runs the real guard hook that `agy_bench setup` installs, so the hook log a run is judged by
is written by the production hook.

The bench's contract (what these tests pin):
- config <root>/agy/bench.json; templates <root>/agy/eval-runner.md and <root>/agy/eval_hook.py;
- `setup` installs <root>/private/work/.agents/{agents/eval-runner.md, evalhook/eval_hook.py,
  hooks.json}; the agent body is harness.json's runner system prompt;
- records go to <root>/results/agy-runs.jsonl and agy-scores.jsonl, answers to
  <root>/private/agy-answers/<run_id>.json; results/runs.jsonl and scores.jsonl (the Claude
  instrument) are never written;
- exit codes: 0 plan finished, 3 stopped early by a stop line or a quota error, 2 an error.
"""

import importlib.util
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_evalkit as te  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
BENCH = EVALS / "probes" / "agy_bench.py"
FAKE_AGY = Path(__file__).resolve().parent / "fixtures" / "fake_agy.py"
HOOK_SRC = EVALS / "agy" / "eval_hook.py"
AGENT_SRC = EVALS / "agy" / "eval-runner.md"

G, C, A = "agy:g@medium", "agy:c@medium", "agy:a@medium"


def bench_config(**over):
    cfg = {
        "agy_bin": f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE_AGY))}",
        "agent": "eval-runner",
        "print_timeout_s": 30,
        "kill_grace_s": 5,
        "settings": {"allowNonWorkspaceAccess": False},
        "tools_files": ["read_file", "run_command"],
        "tools_inline": [],
        "usage_pools": {"Gemini Models": "gemini", "Claude and GPT models": "claude",
                        "Gemini 4 Argon": "argon"},
        "stop_lines": {"claude": 70, "gemini": 40, "argon": 40},
        "stages": {"1": {"phase": "screening", "repeats": {"claude": 1, "default": 2},
                         "cells": [G, C]}},
        "cells": {G: {"model_id": "gem-test-medium", "pools": ["gemini"]},
                  C: {"model_id": "claude-test-medium", "pools": ["claude"]}},
    }
    cfg.update(over)
    return cfg


def load_hook(work):
    """Import eval_hook.py as installed under <work>/.agents/evalhook (its WORK is derived
    from its own location)."""
    path = Path(work) / ".agents" / "evalhook" / "eval_hook.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HOOK_SRC.read_text())
    spec = importlib.util.spec_from_file_location(f"eval_hook_{id(path)}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_bench():
    """Import agy_bench.py as a module (it puts evals/ on sys.path for evalkit itself)."""
    spec = importlib.util.spec_from_file_location("agy_bench_under_test", BENCH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class AgyCase(te.EvalTestCase):
    """EvalTestCase's evals root plus the agy bench files. Screening tasks there: n-1 and s-1
    (code-graded, files) and j-1 (judge-graded); s-c1 and s-c2 are confirmation tasks."""

    def setUp(self):
        super().setUp()
        self.agy_log = Path(self._tmp.name) / "agy-calls.jsonl"
        self.home = Path(self._tmp.name) / "home"     # AGY_BENCH_HOME: never the real ~/.gemini
        self.home.mkdir()
        self.set_bench(bench_config())
        te.write(self.root / "agy" / "eval-runner.md", AGENT_SRC.read_text())
        te.write(self.root / "agy" / "eval_hook.py", HOOK_SRC.read_text())

    def set_bench(self, cfg):
        te.write(self.root / "agy" / "bench.json", json.dumps(cfg))

    def bench(self, *args, mode="ok", check=True, **env):
        r = subprocess.run([sys.executable, str(BENCH), *args], capture_output=True, text=True,
                           timeout=180, env=self.env(mode, **env))
        if check:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def env(self, mode="ok", **env):
        e = dict(os.environ, AGENTING_EVALS_DIR=str(self.root), FAKE_AGY_MODE=mode,
                 FAKE_AGY_LOG=str(self.agy_log), AGY_BENCH_HOME=str(self.home))
        e.update({k: str(v) for k, v in env.items()})
        return e

    def agy_calls(self):
        if not self.agy_log.exists():
            return []
        return [json.loads(x) for x in self.agy_log.read_text().splitlines()]

    def agy_runs(self):
        return te.ev.read_jsonl(self.root / "results" / "agy-runs.jsonl")

    def agy_scores(self):
        return te.ev.read_jsonl(self.root / "results" / "agy-scores.jsonl")

    def work(self):
        return self.root / "private" / "work"


# -- the guard hook ----------------------------------------------------------

class GuardHook(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.work = Path(self._tmp.name) / "work"
        self.wd = self.work / "run-abc"
        (self.wd / "src").mkdir(parents=True)
        self.hook = load_hook(self.work)

    def tearDown(self):
        self._tmp.cleanup()

    def policy(self, tools):
        p = self.work / "policy" / (self.wd.name + ".json")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"tools": tools}))

    def decide(self, name, args):
        return self.hook.decide({"hookEventName": "PreToolUse", "cwd": str(self.wd),
                                 "toolCall": {"name": name, "args": args}})["decision"]

    def test_no_policy_denies_every_tool(self):
        self.assertEqual(self.decide("read_file", {"Path": str(self.wd / "a.txt")}), "deny")

    def test_tool_outside_policy_is_denied(self):
        self.policy(["read_file", "run_command"])
        self.assertEqual(self.decide("manage_task", {}), "deny")
        self.policy([])
        self.assertEqual(self.decide("read_file", {"Path": str(self.wd / "a.txt")}), "deny")

    def test_read_file_inside_cwd_allowed_outside_denied(self):
        self.policy(["read_file", "run_command"])
        self.assertEqual(self.decide("read_file", {"Path": str(self.wd / "src" / "a.txt")}), "allow")
        self.assertEqual(self.decide("read_file", {"Path": str(self.work / "truth.json")}), "deny")
        self.assertEqual(self.decide("read_file", {"Path": "~/secrets"}), "deny")
        self.assertEqual(self.decide("read_file", {"Path": str(self.wd) + "/../x"}), "deny")

    def test_read_only_commands_inside_cwd_are_allowed(self):
        self.policy(["read_file", "run_command"])
        for line in ("find . -type f", "grep -rn needle . | wc -l",
                     "ls -la src && wc -l src/a.txt", f"cat {self.wd}/src/a.txt",
                     "find src -name '*.ts' | sort | uniq -c"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "allow")

    def test_unsafe_commands_are_denied(self):
        self.policy(["read_file", "run_command"])
        for line in ("cat ../truth.json", "cat /etc/passwd", "cat $HOME/x", "ls > out.txt",
                     "curl http://example.com", "find . -exec rm {} ;", "ls\ncurl x",
                     "ls |& curl x", "python3 -c 'print(1)'", "FOO=1 ls", "cat `echo x`",
                     "ls ~", "sed -i s/a/b/ src/a.txt", "grep -r x /"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "deny")

    def test_zsh_glob_qualifiers_and_process_substitution_are_denied(self):
        # agy's run_command runs through zsh 5.9 (measured): *(e:'cmd':) and =(cmd) run programs.
        self.policy(["read_file", "run_command"])
        for line in ("ls *(e:'echo x':)", "cat =(curl http://example.com)", "ls *(+f)",
                     "grep -E '(a|b)' notes.txt"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "deny")

    def test_a_comment_character_is_denied(self):
        # shlex's default comment character hid everything after a mid-word "#"; sh, bash and zsh
        # treat that "#" as a plain character and run the rest of the line.
        self.policy(["read_file", "run_command"])
        for line in ("echo a#; cat ../../tasks/x/truth.json", "echo a#; curl x", "ls #x",
                     "echo a#b"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "deny")

    def test_parent_paths_the_shell_builds_are_denied(self):
        # Brace expansion (sh, bash, zsh) and dot-globs (sh and bash) turn these into "..".
        self.policy(["read_file", "run_command"])
        for line in ("cat ..{,}/..{,}/tasks/*/truth.json", "ls .{.,}",
                     "cat .[.]/.[.]/tasks/*/truth.json", "cat .*/.*/tasks/*/truth.json",
                     "ls .?", "ls src/.*", f"cat {self.wd}/.[.]/x", f"cat {self.wd}/..{{,}}/x",
                     "grep -r x --exclude-dir=../w .", "cat src/..x", "echo {a,b}"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "deny")

    def test_read_file_needs_an_absolute_path_inside_the_cwd(self):
        self.policy(["read_file", "run_command"])
        for args in ({"Path": "src/a.txt"}, {"Path": "a.txt"}, {}, {"Path": ""}, {"Path": 3},
                     {"Path": f"{self.wd}/.[.]/x"}, {"Path": f"{self.wd}/..{{,}}/x"},
                     {"AbsolutePath": "../truth.json"}):
            with self.subTest(args=args):
                self.assertEqual(self.decide("read_file", args), "deny")
        self.assertEqual(self.decide("read_file", {"AbsolutePath": str(self.wd / "a.txt")}), "allow")

    def test_options_that_write_files_or_run_programs_are_denied(self):
        self.policy(["read_file", "run_command"])
        for line in ("sort -o out.txt data.txt", "sort -ro out.txt data.txt",
                     "sort --output=out.txt data.txt", "sort --out=x data.txt",
                     "sort --compress-program=sh data.txt", "sort -T . data.txt",
                     "sort --temporary-directory=. data.txt", "sort -o../x data.txt",
                     "cat data.txt | /usr/bin/sort -o x", "tree -o out.txt", "tree -aR",
                     "uniq data.txt out.txt", "uniq -c data.txt out.txt", "uniq -f 1 a b",
                     "uniq -- a -b",
                     "file -C", "file --compile", "diff --from-file=/etc/passwd data.txt"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "deny")
        for line in ("sort -k2 -t, data.txt", "sort -rn data.txt | uniq -c", "uniq -c data.txt",
                     "uniq -f 1 data.txt", "ls src; uniq data.txt", "tree -L 2", "file data.txt",
                     "cut -d/ -f2 data.txt", "diff --from-file=src/a.txt data.txt"):
            with self.subTest(line=line):
                self.assertEqual(self.decide("run_command", {"CommandLine": line}), "allow")

    def test_main_logs_every_event_and_answers_json(self):
        self.policy(["read_file"])
        hook = self.work / ".agents" / "evalhook" / "eval_hook.py"
        payload = {"hookEventName": "SessionStart", "conversationId": "conv-1",
                   "cwd": str(self.wd), "workspacePaths": [str(self.wd)], "modelName": "m"}
        r = subprocess.run([sys.executable, str(hook)], input=json.dumps(payload),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), {})
        payload.update(hookEventName="PreToolUse",
                       toolCall={"name": "read_file", "args": {"Path": "/etc/passwd"}})
        r = subprocess.run([sys.executable, str(hook)], input=json.dumps(payload),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout)["decision"], "deny")
        lines = [json.loads(x) for x in
                 (self.work / "hooklogs" / "conv-1.jsonl").read_text().splitlines()]
        self.assertEqual([x["event"] for x in lines], ["SessionStart", "PreToolUse"])
        self.assertEqual(lines[1]["decision"], "deny")
        self.assertEqual(lines[0]["modelName"], "m")

    def test_a_guard_error_denies_the_call(self):
        # agy 1.5.25 and later let a call through when a PreToolUse hook crashes, so the guard must deny by itself
        self.policy(["read_file"])
        hook = self.work / ".agents" / "evalhook" / "eval_hook.py"
        base = {"hookEventName": "PreToolUse", "conversationId": "conv-err", "modelName": "m"}
        payloads = {"cwd a number": dict(base, cwd=123, toolCall={"name": "read_file", "args": {"Path": "x"}}),
                    "args a list": dict(base, cwd=str(self.wd), toolCall={"name": "read_file", "args": ["x"]}),
                    "tool call a string": dict(base, cwd=str(self.wd), toolCall="read_file"),
                    "payload a list": [1, 2]}
        for label, payload in payloads.items():
            with self.subTest(payload=label):
                r = subprocess.run([sys.executable, str(hook)], input=json.dumps(payload),
                                   capture_output=True, text=True, timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr)
                out = json.loads(r.stdout)
                self.assertEqual(out["decision"], "deny")
                self.assertTrue(out["reason"].startswith(self.hook.GUARD_ERROR), out["reason"])
        r = subprocess.run([sys.executable, str(hook)], input=json.dumps(dict(base, hookEventName="Stop", cwd=123)),
                           capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, json.loads(r.stdout)), (0, {}))
        lines = [json.loads(x) for x in (self.work / "hooklogs" / "conv-err.jsonl").read_text().splitlines()]
        self.assertEqual([x["decision"] for x in lines if x["event"] == "PreToolUse"], ["deny"] * 3)


# -- setup, meters, plan -----------------------------------------------------

class SetupAndMeters(AgyCase):
    def test_setup_installs_agent_and_hook_above_the_run_dirs(self):
        self.bench("setup")
        agents = self.work() / ".agents"
        agent = (agents / "agents" / "eval-runner.md").read_text()
        self.assertIn("Be careful.", agent)                  # harness runner system prompt
        self.assertNotIn("{SYSTEM_PROMPT}", agent)
        self.assertIn("- read_file", agent)
        self.assertEqual((agents / "evalhook" / "eval_hook.py").read_text(), HOOK_SRC.read_text())
        hooks = json.loads((agents / "hooks.json").read_text())
        spec = next(iter(hooks.values()))
        self.assertEqual(spec["PreToolUse"][0]["matcher"], "*")
        self.assertIn("evalhook/eval_hook.py", spec["PreToolUse"][0]["hooks"][0]["command"])
        for event in ("SessionStart", "Stop"):
            self.assertIn("evalhook/eval_hook.py", spec[event][0]["command"])
        self.assertTrue((self.work() / ".agy-quiet").is_file())  # no plugin context below here

    def test_meters_reads_the_three_pools(self):
        r = self.bench("meters", "--json",
                       FAKE_AGY_METERS=json.dumps({"claude": [81, 64], "gemini": [55, 90], "argon": 77}))
        m = json.loads(r.stdout)
        self.assertEqual(m["claude"], {"weekly": 81, "five_hour": 64})
        self.assertEqual(m["gemini"], {"weekly": 55, "five_hour": 90})
        self.assertEqual(m["argon"]["weekly"], 77)

    def test_unreadable_meters_are_an_error(self):
        r = self.bench("meters", "--json", mode="meters_fail", check=False)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


class Planning(AgyCase):
    def plan(self):
        return json.loads(self.bench("plan", "--stage", "1", "--json").stdout)

    def test_stage_one_is_every_screening_task_times_cells_times_repeats(self):
        items = self.plan()
        got = sorted((i["task"], i["cell"], i["repeat"]) for i in items)
        want = sorted([(t, G, r) for t in ("n-1", "s-1", "j-1") for r in (1, 2)]
                      + [(t, C, 1) for t in ("n-1", "s-1", "j-1")])
        self.assertEqual(got, want)
        self.assertTrue(all(i["run_id"] for i in items))
        self.assertEqual(len({i["run_id"] for i in items}), len(items))

    def test_run_ids_differ_from_the_claude_instrument(self):
        ctx = self.ctx()
        task = te.ev.load_tasks(ctx)["n-1"]
        claude_ids = {te.ev.run_id_for(ctx, task, c, r) for c in ("base", "cheap", "up")
                      for r in (1, 2, 3)}
        self.assertFalse(claude_ids & {i["run_id"] for i in self.plan()})

    def test_unknown_stage_is_an_error(self):
        r = self.bench("plan", "--stage", "9", check=False)
        self.assertEqual(r.returncode, 2)


# -- runs --------------------------------------------------------------------

class Runs(AgyCase):
    def test_a_full_stage_records_valid_runs_and_code_scores(self):
        r = self.bench("run", "--stage", "1")
        runs = self.agy_runs()
        self.assertEqual(len(runs), 9, r.stdout + r.stderr)
        self.assertTrue(all(x["valid"] for x in runs))
        for x in runs:
            self.assertIsNone(x["invalid_reason"])
            self.assertEqual(x["agy_version"], "1.5.12")
            self.assertEqual(x["model_id"], bench_config()["cells"][x["cell"]]["model_id"])
            self.assertEqual(x["input_tokens"], 1000)
            self.assertEqual(x["output_tokens"], 50)
            self.assertIn(bench_config()["cells"][x["cell"]]["pools"][0], x["meters_before"])
            self.assertTrue((self.root / "private" / "agy-answers" / f"{x['run_id']}.json").is_file())
        scores = self.agy_scores()
        code_runs = {x["run_id"] for x in runs if x["task"] in ("n-1", "s-1")}
        self.assertEqual({s["run_id"] for s in scores}, code_runs)
        self.assertTrue(all(s["passed"] for s in scores))

    def test_the_claude_instrument_files_are_never_written(self):
        self.bench("run", "--stage", "1")
        self.assertFalse((self.root / "results" / "runs.jsonl").exists())
        self.assertFalse((self.root / "results" / "scores.jsonl").exists())
        self.assertFalse((self.root / "private" / "answers").exists())

    def test_the_run_dir_holds_only_the_material_and_is_removed(self):
        self.bench("run", "--stage", "1")
        calls = self.agy_calls()
        self.assertEqual(len(calls), 9)
        self.assertTrue((self.work() / ".agy-quiet").is_file())
        for c in calls:
            self.assertEqual(c["files"], ["data.txt"])          # the quiet marker sits above it
            self.assertFalse(Path(c["cwd"]).exists())
        self.assertEqual(list((self.work() / "policy").glob("*.json")), [])

    def test_the_command_line_selects_agent_model_and_settings(self):
        self.bench("run", "--stage", "1", "--max-runs", "1")
        argv = self.agy_calls()[0]["argv"]
        self.assertEqual(argv[argv.index("--agent") + 1], "eval-runner")
        self.assertIn(argv[argv.index("--model") + 1], ("gem-test-medium", "claude-test-medium"))
        self.assertEqual(json.loads(argv[argv.index("--settings") + 1]),
                         {"allowNonWorkspaceAccess": False})
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertTrue(any(a.startswith("-p=Do task") for a in argv))

    def test_a_finished_plan_runs_nothing_again(self):
        self.bench("run", "--stage", "1")
        n = len(self.agy_calls())
        self.assertEqual(json.loads(self.bench("plan", "--stage", "1", "--json").stdout), [])
        self.bench("run", "--stage", "1")
        self.assertEqual(len(self.agy_calls()), n)

    def test_max_runs_bounds_the_invocation(self):
        self.bench("run", "--stage", "1", "--max-runs", "2")
        self.assertEqual(len(self.agy_calls()), 2)

    def test_denied_tool_calls_are_counted_and_the_run_stays_valid(self):
        tool = json.dumps({"name": "run_command", "args": {"CommandLine": "cat ../truth.json"}})
        self.bench("run", "--stage", "1", "--max-runs", "1", FAKE_AGY_TOOL=tool)
        self.assertEqual(self.agy_calls()[0]["decision"], "deny")
        x = self.agy_runs()[0]
        self.assertTrue(x["valid"])
        self.assertEqual(x["tool_calls"], 1)
        self.assertEqual(x["denied_tool_calls"], 1)

    def test_every_run_records_the_global_agy_state(self):
        self.bench("run", "--stage", "1")
        want = load_bench().global_state(self.home)
        self.assertRegex(want, r"^[0-9a-f]{12}$")
        self.assertEqual({x["global_state"] for x in self.agy_runs()}, {want})

    def test_the_global_state_fingerprint_sees_rules_hooks_and_plugins(self):
        bench = load_bench()
        seen = {bench.global_state(self.home)}
        gemini = self.home / ".gemini"
        for path, text in ((gemini / "GEMINI.md", ""), (gemini / "config" / "hooks.json", "{}")):
            te.write(path, text)
            seen.add(bench.global_state(self.home))
        (gemini / "config" / "plugins" / "agy-bridge").mkdir(parents=True)
        seen.add(bench.global_state(self.home))
        te.write(gemini / "config" / "plugins" / "notes.txt", "a file, not a plugin")
        seen.add(bench.global_state(self.home))
        self.assertEqual(len(seen), 4)

    def test_a_global_state_change_stops_the_invocation(self):
        # The install lands while agy runs: even the last run of the invocation (--max-runs 1)
        # ends in a stop, and that run's line carries the new state.
        r = self.bench("run", "--stage", "1", "--max-runs", "1", check=False,
                       FAKE_AGY_TOUCH_GLOBAL=self.home / ".gemini" / "GEMINI.md")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("global agy state changed", r.stderr)
        self.assertEqual(len(self.agy_calls()), 1)
        runs = self.agy_runs()
        self.assertEqual(len(runs), 1)
        bench = load_bench()
        self.assertEqual(runs[0]["global_state"], bench.global_state(self.home))
        self.assertNotEqual(runs[0]["global_state"], bench.global_state(self.home / "nowhere"))

    def test_a_global_state_change_between_runs_starts_no_run(self):
        # The install lands while the meters are read, before the first run starts.
        r = self.bench("run", "--stage", "1", check=False, FAKE_AGY_TOUCH_GLOBAL_AT="usage",
                       FAKE_AGY_TOUCH_GLOBAL=self.home / ".gemini" / "config" / "hooks.json")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("global agy state changed", r.stderr)
        self.assertEqual(self.agy_calls(), [])

    def test_public_run_lines_carry_no_conversation_id(self):
        self.bench("run", "--stage", "1")
        runs = self.agy_runs()
        self.assertTrue(all("conversation_id" not in x for x in runs))
        private = te.ev.read_jsonl(self.root / "private" / "agy-runs-private.jsonl")
        self.assertEqual({p["run_id"] for p in private}, {x["run_id"] for x in runs})
        logs = {p.stem for p in (self.work() / "hooklogs").glob("*.jsonl")}
        self.assertTrue(all(p["conversation_id"] in logs for p in private))

    def test_sanitize_moves_conversation_ids_to_the_private_file(self):
        public = self.root / "results" / "agy-runs.jsonl"
        te.write(public, "".join(json.dumps(x) + "\n" for x in (
            {"run_id": "r1", "valid": True, "conversation_id": "conv-1", "input_tokens": 5},
            {"run_id": "r2", "valid": False, "conversation_id": None},
            {"run_id": "r3", "valid": True})))
        private = self.root / "private" / "agy-runs-private.jsonl"
        # An earlier sanitize stopped after its private write: r1's pair is there already.
        te.write(private, json.dumps({"run_id": "r1", "conversation_id": "conv-1"}) + "\n")
        self.bench("sanitize")
        lines = self.agy_runs()
        self.assertEqual(lines, [{"run_id": "r1", "valid": True, "input_tokens": 5},
                                 {"run_id": "r2", "valid": False}, {"run_id": "r3", "valid": True}])
        self.assertEqual(te.ev.read_jsonl(private), [{"run_id": "r1", "conversation_id": "conv-1"}])
        before = (public.read_text(), private.read_text())
        self.bench("sanitize")
        self.assertEqual((public.read_text(), private.read_text()), before)

    def test_ctrl_c_kills_agy_and_removes_the_run_dir(self):
        pidfile = Path(self._tmp.name) / "agy.pid"
        proc = subprocess.Popen([sys.executable, str(BENCH), "run", "--stage", "1"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                env=self.env("timeout", FAKE_AGY_PIDFILE=pidfile),
                                start_new_session=True)
        agy = None
        try:
            deadline = time.monotonic() + 60
            while agy is None and time.monotonic() < deadline:
                try:
                    agy = json.loads(pidfile.read_text())
                except (OSError, ValueError):
                    time.sleep(0.1)
            self.assertIsNotNone(agy, "the fake agy never started")
            os.kill(proc.pid, signal.SIGINT)
            out, err = proc.communicate(timeout=30)
            self.assertEqual(proc.returncode, 130, out + err)
            self.assertFalse(Path(agy["cwd"]).exists())
            self.assertEqual(list((self.work() / "policy").glob("*.json")), [])
            deadline = time.monotonic() + 10
            alive = True
            while alive and time.monotonic() < deadline:
                try:
                    os.kill(agy["pid"], 0)
                    time.sleep(0.1)
                except ProcessLookupError:
                    alive = False
            self.assertFalse(alive, "agy outlived the interrupted bench")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
            if agy:
                try:
                    os.kill(agy["pid"], signal.SIGKILL)
                except ProcessLookupError:
                    pass


class InvalidRuns(AgyCase):
    def one(self, mode, **env):
        self.bench("run", "--stage", "1", "--max-runs", "1", mode=mode, check=False, **env)
        runs = self.agy_runs()
        self.assertEqual(len(runs), 1)
        self.assertFalse(runs[0]["valid"])
        self.assertFalse((self.root / "private" / "agy-answers" / f"{runs[0]['run_id']}.json").exists())
        self.assertEqual(self.agy_scores(), [])
        return runs[0]["invalid_reason"]

    def test_wrong_model_in_the_hook_log(self):
        self.assertEqual(self.one("wrong_model"), "model_mismatch")

    def test_a_helper_conversation(self):
        self.assertEqual(self.one("helper"), "helper_spawned")

    def test_a_foreign_workspace(self):
        self.assertEqual(self.one("workspace"), "workspace_mismatch")

    def test_no_hook_log(self):
        self.assertEqual(self.one("no_hook"), "no_hook_log")

    def test_no_session_start_in_the_hook_log(self):
        self.assertEqual(self.one("no_session_start"), "no_session_start")

    def test_status_error(self):
        self.assertEqual(self.one("status_error"), "status_error")

    def test_agys_own_print_timeout_is_a_timeout(self):
        self.assertEqual(self.one("print_timeout"), "timeout")

    def test_empty_response(self):
        self.assertEqual(self.one("empty"), "no_output")

    def test_output_that_is_not_json(self):
        self.assertEqual(self.one("bad_json"), "json_parse")

    def test_a_hung_run_is_killed(self):
        self.set_bench(bench_config(print_timeout_s=1, kill_grace_s=1))
        self.assertEqual(self.one("timeout"), "timeout")


class StopLines(AgyCase):
    def test_a_quota_error_stops_that_pool_only(self):
        r = self.bench("run", "--stage", "1", check=False, FAKE_AGY_QUOTA_MODELS="claude-test-medium")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        runs = self.agy_runs()
        claude = [x for x in runs if x["cell"] == C]
        self.assertEqual(len(claude), 1)
        self.assertEqual(claude[0]["invalid_reason"], "quota")
        self.assertEqual(len([x for x in runs if x["cell"] == G and x["valid"]]), 6)

    def argon_stage(self, **env):
        cfg = bench_config()
        cfg["stages"]["1"]["cells"] = [G, A]
        cfg["cells"][A] = {"model_id": "argon-test-medium", "pools": ["gemini", "argon"]}
        self.set_bench(cfg)
        r = self.bench("run", "--stage", "1", check=False,
                       FAKE_AGY_QUOTA_MODELS="argon-test-medium",
                       FAKE_AGY_STATE=Path(self._tmp.name) / "meters.json", **env)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        runs = self.agy_runs()
        self.assertEqual([x["invalid_reason"] for x in runs if x["cell"] == A], ["quota"])
        return len([x for x in runs if x["cell"] == G and x["valid"]])

    def test_a_quota_error_blocks_only_the_pools_the_meters_show_spent(self):
        # Argon's weekly meter reads 0 after the error, Gemini's still 100: the Gemini cell goes on.
        self.assertEqual(self.argon_stage(FAKE_AGY_METERS_AFTER_QUOTA=json.dumps({"argon": 0})), 6)

    def test_a_quota_error_the_meters_cannot_explain_blocks_all_the_cells_pools(self):
        # Every weekly meter still reads 100: the bench cannot tell which pool ran out.
        self.assertEqual(self.argon_stage(), 2)

    def test_a_weekly_meter_under_its_stop_line_starts_no_run_in_that_pool(self):
        r = self.bench("run", "--stage", "1", check=False,
                       FAKE_AGY_METERS=json.dumps({"claude": [65, 90]}))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("stop line", r.stdout + r.stderr)
        models = [c["argv"][c["argv"].index("--model") + 1] for c in self.agy_calls()]
        self.assertNotIn("claude-test-medium", models)
        self.assertEqual(models.count("gem-test-medium"), 6)

    def test_unreadable_meters_start_no_run(self):
        r = self.bench("run", "--stage", "1", mode="meters_fail", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.agy_calls(), [])

    def test_a_held_lock_is_an_error(self):
        import fcntl
        lock = self.root / "results" / ".agy-bench.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        with open(lock, "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            r = self.bench("run", "--stage", "1", check=False)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.agy_calls(), [])


class Retries(AgyCase):
    def plan(self):
        return json.loads(self.bench("plan", "--stage", "1", "--cells", C, "--json").stdout)

    def test_a_slot_that_used_up_its_retries_is_not_planned_again(self):
        for _ in range(2):                                  # harness max_retries_invalid: 2
            self.bench("run", "--stage", "1", "--cells", C, mode="wrong_model")
        self.assertEqual(len(self.plan()), 3)
        self.bench("run", "--stage", "1", "--cells", C, mode="wrong_model")
        self.assertEqual(self.plan(), [])
        text = self.bench("plan", "--stage", "1", "--cells", C).stdout
        self.assertIn("3 exhausted", text)
        status = json.loads(self.bench("status", "--json").stdout)
        self.assertEqual(len(status["exhausted"]), 3)
        self.assertTrue(all(e["attempts"] == 3 and e["cell"] == C for e in status["exhausted"]))
        self.assertIn(status["exhausted"][0]["run_id"], self.bench("status").stdout)
        n = len(self.agy_calls())
        self.bench("run", "--stage", "1", "--cells", C, mode="wrong_model")
        self.assertEqual(len(self.agy_calls()), n)

    def test_quota_errors_do_not_use_up_the_retries(self):
        for _ in range(3):
            self.bench("run", "--stage", "1", "--cells", C, check=False,
                       FAKE_AGY_QUOTA_MODELS="claude-test-medium")
        self.assertEqual(len(self.agy_runs()), 3)
        self.assertEqual(len(self.plan()), 3)


class JudgeAndReport(AgyCase):
    JUDGMENT = '===ANSWER===\n{"score": 0.9, "points": 2}\n===END==='

    def judge(self):
        return self.bench("judge", FAKE_CLAUDE_ANSWER=self.JUDGMENT, FAKE_CLAUDE_LOG=str(self.log))

    def test_judge_scores_the_judge_task_runs_into_the_agy_scores_only(self):
        self.bench("run", "--stage", "1")
        self.judge()
        j_runs = {x["run_id"] for x in self.agy_runs() if x["task"] == "j-1"}
        self.assertEqual(len(j_runs), 3)
        judged = [s for s in self.agy_scores() if s["run_id"] in j_runs]
        self.assertEqual(len(judged), 3 * 2)                      # harness judge repeats: 2
        self.assertTrue(all(s["grader_id"].startswith("judge:judge:") for s in judged))
        self.assertEqual({c["model"] for c in self.calls()}, {"claude-test-judge"})
        self.assertFalse((self.root / "results" / "scores.jsonl").exists())
        self.log.unlink()
        self.judge()
        self.assertEqual(self.calls(), [])                         # nothing left to judge

    def test_judge_grades_only_the_parts_and_models_it_is_given(self):
        self.bench("run", "--stage", "1")
        path = self.root / "results" / "agy-runs.jsonl"
        lines = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        for x in lines:
            x["part"] = "P" if x["cell"] == G else "Q"
        path.write_text("".join(json.dumps(x) + "\n" for x in lines))
        env = {"FAKE_CLAUDE_ANSWER": self.JUDGMENT, "FAKE_CLAUDE_LOG": str(self.log)}
        out = self.bench("judge", "--part", "P", "--model", "gem-test-medium", **env).stdout
        self.assertEqual(len(self.calls()), 2 * 2)                 # the two G runs of j-1, twice each
        j_runs = {x["run_id"] for x in lines if x["task"] == "j-1"}
        g_runs = {x["run_id"] for x in lines if x["task"] == "j-1" and x["cell"] == G}
        self.assertEqual({s["run_id"] for s in self.agy_scores()} & j_runs, g_runs)
        self.assertIn("1 run(s) left out by --part/--model", out)  # the C run of j-1
        self.log.unlink()
        self.bench("judge", "--part", "P", "--model", "claude-test-medium", **env)
        self.assertEqual(self.calls(), [])                         # part P holds no Claude run

    def test_report_counts_passes_and_tokens_per_task_and_cell(self):
        self.bench("run", "--stage", "1")
        self.judge()
        rep = json.loads(self.bench("report", "--stage", "1", "--json").stdout)
        rows = {(r["task"], r["cell"]): r for r in rep["rows"]}
        self.assertEqual(len(rows), 6)
        n = rows[("n-1", G)]
        self.assertEqual((n["valid"], n["scored"], n["passed"]), (2, 2, 2))
        self.assertEqual(n["median_input_tokens"], 1000)
        self.assertEqual(n["median_output_tokens"], 50)
        j = rows[("j-1", C)]
        self.assertEqual((j["valid"], j["scored"], j["passed"]), (1, 1, 1))
        self.assertAlmostEqual(j["mean_score"], 0.9)
        self.assertEqual(rep["meters"]["claude"], {"first": 100, "last": 100, "runs": 3})

    def test_judge_report_and_status_skip_runs_of_an_old_identity(self):
        self.bench("run", "--stage", "1")
        cfg = bench_config()
        cfg["cells"][G]["model_id"] = "gem-test-medium-2"     # a new cell hash: new run ids
        self.set_bench(cfg)
        self.judge()
        self.assertEqual(len(self.calls()), 2)                  # only the C run of j-1, twice
        self.bench("run", "--stage", "1")
        rep = json.loads(self.bench("report", "--stage", "1", "--json").stdout)
        rows = {(r["task"], r["cell"]): r for r in rep["rows"]}
        self.assertEqual((rows[("n-1", G)]["attempts"], rows[("n-1", G)]["valid"]), (2, 2))
        status = json.loads(self.bench("status", "--json").stdout)
        self.assertEqual(status["cells"][G], {"valid": 6, "invalid": 0})
        self.assertEqual(status["cells"][C], {"valid": 3, "invalid": 0})


class ProjectedStopLine(AgyCase):
    """The stop line checked only the meter before a run, and one Antigravity Opus run on design-01
    took the Claude weekly meter from 74% to 34% (2026-11-19). So a run now starts only when the meter
    minus the run's expected cost stays at or above the stop line. The expected cost is the largest
    drop seen for that task in that pool, else in that pool at all, times the margin (1.5)."""

    def run_env(self, cost):
        state = Path(self._tmp.name) / "meters-state.json"
        return {"FAKE_AGY_STATE": str(state), "FAKE_AGY_RUN_COST": json.dumps(cost),
                "FAKE_AGY_METERS": json.dumps({"claude": [100, 100], "gemini": [100, 100]})}

    def test_every_run_records_the_meters_after_it(self):
        self.bench("run", "--stage", "1", "--cells", C, "--max-runs", "1", **self.run_env({"claude": 7}))
        rec = self.agy_runs()[0]
        self.assertEqual(rec["meters_before"], {"claude": 100})
        self.assertEqual(rec["meters_after"], {"claude": 93})

    def test_a_run_whose_expected_cost_crosses_the_stop_line_does_not_start(self):
        # First Claude run: 100 -> 80 (no history, so it starts). Second: 80 - 1.5 x 20 = 50 < 70.
        r = self.bench("run", "--stage", "1", check=False, **self.run_env({"claude": 20, "gemini": 1}))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        claude_runs = [x for x in self.agy_runs() if x["cell"] == C]
        self.assertEqual(len(claude_runs), 1)
        self.assertIn("expected", r.stdout)
        self.assertEqual(len([x for x in self.agy_runs() if x["cell"] == G]), 6)

    def test_the_last_old_run_is_measured_against_the_meter_now(self):
        # The run that cost most (Opus on design-01, 74% -> 34%) was the last Claude run and has no
        # meters_after: the meter read at the start of the next invocation closes it.
        te.ev.append_jsonl(self.root / "results" / "agy-runs.jsonl", {
            "ts": "2026-11-19T17:49:35Z", "run_id": "old", "task": "n-1", "cell": C,
            "pools": ["claude"], "valid": False, "meters_before": {"claude": 100}})
        env = {"FAKE_AGY_METERS": json.dumps({"claude": [80, 100]})}
        r = self.bench("run", "--stage", "1", "--cells", C, check=False, **env)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual([x for x in self.agy_runs() if x["run_id"] != "old"], [])
        self.assertIn("expected 30", r.stdout)

    def test_a_cheap_pool_is_not_blocked_by_its_own_small_costs(self):
        r = self.bench("run", "--stage", "1", "--cells", G, **self.run_env({"gemini": 2}))
        self.assertEqual(len(self.agy_runs()), 6, r.stdout + r.stderr)


class Models(AgyCase):
    """`models` compares what `agy models` lists now with the model ids the bench cells use and with
    the list recorded in <root>/agy/models-seen.json, so a newly released model is noticed."""

    def groups(self, out):
        found, current = {"NEW": [], "GONE": [], "UNMEASURED": []}, None
        for line in out.splitlines():
            head = re.match(r"^(NEW|GONE|UNMEASURED) \((\d+)\)", line)
            if head:
                current = head.group(1)
            elif current and re.fullmatch(r"[a-z0-9][a-z0-9._-]*", line.strip()):
                found[current].append(line.strip())
        return found

    def test_models_lists_new_gone_and_unmeasured_ids_and_record_saves_the_list(self):
        seen = self.root / "agy" / "models-seen.json"
        te.write(seen, json.dumps({"recorded": "2026-11-19", "models": [
            "gem-test-medium", "claude-test-medium", "gem-test-low", "gem-retired-high"]}))
        listed = "gem-test-medium,claude-test-medium,gem-test-low,gem-next-high"
        r = self.bench("models", FAKE_AGY_MODELS=listed)
        self.assertEqual(self.groups(r.stdout), {
            "NEW": ["gem-next-high"],                       # listed now, never recorded
            "GONE": ["gem-retired-high"],                   # recorded, no longer listed
            "UNMEASURED": ["gem-next-high", "gem-test-low"]}, r.stdout)  # listed, in no bench cell
        self.assertEqual(json.loads(seen.read_text())["recorded"], "2026-11-19")  # no --record
        r = self.bench("models", "--record", "--date", "2026-11-21", FAKE_AGY_MODELS=listed)
        self.assertEqual(json.loads(seen.read_text()), {"recorded": "2026-11-21", "models": [
            "claude-test-medium", "gem-next-high", "gem-test-low", "gem-test-medium"]})
        r = self.bench("models", FAKE_AGY_MODELS=listed)
        self.assertEqual(self.groups(r.stdout), {
            "NEW": [], "GONE": [], "UNMEASURED": ["gem-next-high", "gem-test-low"]}, r.stdout)
        self.assertEqual(self.agy_calls(), [])              # no model run, no quota


if __name__ == "__main__":
    unittest.main()
