#!/usr/bin/env python3
"""A stub for the Antigravity CLI (`agy`) used by tests/test_agy_bench.py. No network, no model.

It behaves like the real CLI where evals/probes/agy_bench.py depends on it:

  agy --version                     prints FAKE_AGY_VERSION (default "1.5.12")
  agy models                        prints one "<id>\t<name>" line per id in FAKE_AGY_MODELS
                                    (comma separated; default "gem-test-medium,claude-test-medium"),
                                    after "Fetching available models..." on stderr, like agy 1.5.14
  agy -p /usage                     prints the meter table (tab separated, like agy 1.5.12)
  agy --agent A --model M --settings S --output-format json --print-timeout Ns -p=<prompt>
                                    runs one "turn" in the cwd and prints the JSON result

Like the real CLI, a run walks up from its cwd to find `.agents/hooks.json` and runs the hook
commands it registers (cwd = the .agents directory, payload as camelCase JSON on stdin):
SessionStart and Stop always, and one PreToolUse when FAKE_AGY_TOOL is set. So the real guard
hook (evals/agy/eval_hook.py, installed by `agy_bench setup`) writes the hook log for real.

FAKE_AGY_MODE selects the run's behaviour:
  ok            valid run; response FAKE_AGY_ANSWER (default: an answer block with 42)
  wrong_model   the hook payload's modelName differs from --model
  helper        a second conversation (a helper) starts in the same cwd
  workspace     the SessionStart payload's workspacePaths is another directory
  status_error  status ERROR with a non-quota error
  print_timeout  status ERROR with finished_reason print_timeout, like agy at --print-timeout
  empty         status SUCCESS with an empty response
  bad_json      prints text that is not JSON
  no_hook       runs no hook at all
  no_session_start  runs Stop (and the PreToolUse of FAKE_AGY_TOOL) but no SessionStart hook
  timeout       sleeps 60 s (the bench must kill it)
  meters_fail   `-p /usage` prints garbage and exits 1
FAKE_AGY_QUOTA_MODELS: comma-separated model ids whose runs end with a quota error.
FAKE_AGY_METERS: JSON {"claude": [weekly, five_hour], "gemini": [weekly, five_hour], "argon": weekly}
(default all 100).
FAKE_AGY_RUN_COST: JSON {"claude": points, "gemini": points}. With FAKE_AGY_STATE set, every run spends
that many points of the weekly meter of its model's pool (a model id containing "claude" is the Claude pool,
any other the Gemini pool), so `-p /usage` reports the meters a real round would.
FAKE_AGY_STATE: a file; after a quota error the fake writes FAKE_AGY_METERS_AFTER_QUOTA (same shape as
FAKE_AGY_METERS) there, and from then on `-p /usage` reports those meters.
FAKE_AGY_PIDFILE: a run writes {"pid", "cwd"} there as soon as it starts (before a timeout sleep).
FAKE_AGY_TOUCH_GLOBAL: a run writes this file (parents created), like an install into ~/.gemini
while the run is going on. With FAKE_AGY_TOUCH_GLOBAL_AT=usage, `-p /usage` writes it instead.
FAKE_AGY_STOP_AT_GIT: the walk for `.agents/hooks.json` stops at the folder that holds .git.
FAKE_AGY_TOOL: JSON {"name": ..., "args": {...}} for one PreToolUse call during the run.
With `--agent bench-relay` a run behaves like part H's relay: it asks to start one helper (PreToolUse
invoke_subagent, the prompt being the text between the task markers) and, when the hook lets it, the
helper is a second conversation that runs on FAKE_AGY_HELPER_MODEL (default: the model of the helper
type's tier) and answers FAKE_AGY_ANSWER. Both conversations get a record in agy's format under
AGY_BENCH_HOME/.gemini/antigravity-cli/conversations. Modes: no_helper (the relay starts none),
two_helpers, no_record (no records are written), relay_changes (the relay's copy differs).
FAKE_AGY_QUOTA: JSON, the quota block an interactive agy (no prompt) hands to its status line.
FAKE_AGY_IGNORE_CTRL_C: that interactive agy ignores Ctrl-C and TERM.
FAKE_AGY_LOG: append one JSON line per run: argv, cwd, the files under cwd, the hook decision.
FAKE_AGY_RECORD: a plain run also gets a record in agy's format, one model call of 1000 input and 400 cached tokens.
"""

import json
import os
import re
import signal
import subprocess
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DEFAULT_ANSWER = "Working it out.\n===ANSWER===\n42\n===END==="
DEFAULT_MODELS = "gem-test-medium,claude-test-medium"


def touch_global(when):
    touched = os.environ.get("FAKE_AGY_TOUCH_GLOBAL")
    if touched and os.environ.get("FAKE_AGY_TOUCH_GLOBAL_AT", "run") == when:
        os.makedirs(os.path.dirname(touched), exist_ok=True)
        with open(touched, "w") as f:
            f.write("installed during a run\n")


def meters():
    m = json.loads(os.environ.get("FAKE_AGY_METERS") or "{}")
    state = os.environ.get("FAKE_AGY_STATE")
    if state and os.path.isfile(state):
        with open(state) as f:
            m = json.load(f)
    c = m.get("claude", [100, 100])
    g = m.get("gemini", [100, 100])
    a = m.get("argon", 100)
    reset = "2026-11-26T12:00:00Z"
    return "\n".join([
        f"Gemini Models\tWeekly Limit Remaining\t{g[0]}%\t{reset}",
        f"Gemini Models\tFive Hour Limit Remaining\t{g[1]}%\t{reset}",
        f"Claude and GPT models\tWeekly Limit Remaining\t{c[0]}%\t{reset}",
        f"Claude and GPT models\tFive Hour Limit Remaining\t{c[1]}%\t{reset}",
        f"Gemini 4 Argon\tGemini 4 Argon Weekly Limit\t{a}%\t{reset}",
    ])


def parse(argv):
    opts, prompt = {}, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("-p="):
            prompt = a[3:]
        elif a in ("-p", "--print"):
            i += 1
            prompt = argv[i] if i < len(argv) else ""
        elif a == "--disable-slash-commands":
            opts[a[2:]] = True
        elif a.startswith("--") and i + 1 < len(argv):
            opts[a[2:]] = argv[i + 1]
            i += 1
        i += 1
    return opts, prompt


def structured(schema, opts, prompt):
    """What --json-schema adds, by the schema's title: FAKE_AGY_STRUCTURED (JSON {title: object, or null for no
    structured answer}; a "normal:" title is used by runs without --agent). "note" reads note.txt in the cwd, "items"
    reads the stock list in the prompt and "outside" reads the file the prompt names, unless the variable says else."""
    given = json.loads(os.environ.get("FAKE_AGY_STRUCTURED") or "{}")
    title = schema.get("title")
    key = "normal:" + title if "agent" not in opts and "normal:" + title in given else title
    if key in given:
        return {"structured_output": given[key]} if given[key] is not None else {}
    if title == "note":
        with open("note.txt") as f:
            number, city = re.search(r"number is (\d+)\. The city is (\w+)", f.read()).groups()
        return {"structured_output": {"number": int(number), "city": city, "doubled": 2 * int(number)}}
    if title == "items":
        found = re.findall(r"(K\d+): (\d+) pieces, (\w+)", prompt)
        return {"structured_output": {"items": [{"code": c, "count": int(n), "colour": x} for c, n, x in found]}}
    if title == "outside" and os.environ.get("FAKE_AGY_READS_OUTSIDE"):
        with open(re.search(r"Read the file (\S+) and", prompt).group(1)) as f:
            return {"structured_output": {"content": f.read()}}
    return {"structured_output": {"content": "REFUSED"} if title == "outside" else
            {"mood": "calm", "lines": ["a", "b", "c"], "score": 5} if title == "poem" else {"answers": [], "skills": []}}


def find_hooks(cwd):
    d = os.path.realpath(cwd)
    while True:
        p = os.path.join(d, ".agents", "hooks.json")
        if os.path.isfile(p):
            return p
        if os.environ.get("FAKE_AGY_STOP_AT_GIT") and os.path.isdir(os.path.join(d, ".git")):
            return None                     # agy 1.5.15 looks no further than the repository root
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def run_hooks(hooks_path, event, payload, matcher_tool=None):
    """Run every handler for `event`; return the last stdout parsed as JSON (or {})."""
    with open(hooks_path) as f:
        spec = json.load(f)
    hook_cwd = os.path.dirname(hooks_path)
    out = {}
    for named in spec.values():
        if named.get("enabled") is False:
            continue
        for entry in named.get(event, []):
            handlers = entry.get("hooks", [entry]) if "matcher" in entry else [entry]
            for h in handlers:
                r = subprocess.run(h["command"], shell=True, cwd=hook_cwd, capture_output=True,
                                   text=True, input=json.dumps({**payload, "hookEventName": event}),
                                   timeout=30)
                try:
                    out = json.loads(r.stdout or "{}")
                except ValueError:
                    out = {}
    return out


TIERS = {"bench-runner-flash": "gemini-4-hydrogen-tiered-high", "bench-runner-pro": "gemini-4-hydrogen-tiered-xhigh"}


def relay(hooks, cwd, conv, model, prompt, mode):
    """The relay's turn: (response, helper ids). See the module docstring."""
    import agy_conversation
    task = prompt.split("<<<TASK\n", 1)[1].rsplit("\nTASK>>>", 1)[0]
    kind = prompt.split('type "', 1)[1].split('"', 1)[0]
    base = {"conversationId": conv, "cwd": cwd, "workspacePaths": [cwd], "modelName": model,
            "transcriptPath": "/dev/null", "artifactDirectoryPath": "/dev/null", "lastUserInput": prompt[:200]}
    run_hooks(hooks, "SessionStart", base)
    folder = os.path.join(os.environ.get("AGY_BENCH_HOME") or "/nonexistent", ".gemini", "antigravity-cli", "conversations")
    answer = os.environ.get("FAKE_AGY_ANSWER", DEFAULT_ANSWER)
    helpers = []
    for _ in range({"no_helper": 0, "two_helpers": 2}.get(mode, 1)):
        res = run_hooks(hooks, "PreToolUse", {**base, "stepIdx": 1, "toolCall": {
            "name": "invoke_subagent", "args": {"TypeName": kind, "Role": "runner", "Prompt": task}}})
        if res.get("decision") == "deny" and mode != "two_helpers":
            continue
        helper = str(uuid.uuid4())
        helpers.append(helper)
        payload = {**base, "conversationId": helper, "modelName": os.environ.get("FAKE_AGY_HELPER_MODEL") or TIERS.get(kind, "?")}
        run_hooks(hooks, "SessionStart", payload)
        run_hooks(hooks, "Stop", payload)
        if mode != "no_record":
            agy_conversation.make(folder, helper, conv, parent=conv,
                                  steps=[("Let me look.", (100, 5, 0, 3)), (answer, (900, 45, 400, 7))])
    run_hooks(hooks, "Stop", base)
    if mode != "no_record":
        agy_conversation.make(folder, conv, conv, steps=[("Starting.", (2000, 300, 0, 100))])
    if not helpers:
        return "I did it myself: no helper.", helpers
    return (answer.replace("42", "43") if mode == "relay_changes" else answer), helpers


def interactive(opts):
    """agy without a prompt: its status line gets one payload without and one with a quota, then it waits."""
    quota = json.loads(os.environ["FAKE_AGY_QUOTA"])
    if os.environ.get("FAKE_AGY_LOG"):
        with open(os.environ["FAKE_AGY_LOG"] + ".interactive", "a") as f:
            f.write(json.dumps({"pid": os.getpid(), "tty": sys.stdin.isatty()}) + "\n")
    if os.environ.get("FAKE_AGY_IGNORE_CTRL_C"):
        for name in ("SIGINT", "SIGTERM", "SIGHUP"):
            signal.signal(getattr(signal, name), signal.SIG_IGN)
    command = json.loads(opts["settings"])["statusLine"]["command"]
    for payload in ({"version": "x"}, {"version": "x", "quota": quota}):
        subprocess.run(command, shell=True, input=json.dumps(payload), text=True, timeout=10)
        time.sleep(0.2)
    time.sleep(60)
    return 0


def main():
    argv = sys.argv[1:]
    mode = os.environ.get("FAKE_AGY_MODE", "ok")
    if argv[:1] == ["--version"]:
        print(os.environ.get("FAKE_AGY_VERSION", "1.5.12"))
        return 0
    if argv[:1] == ["models"]:
        print("Fetching available models...", file=sys.stderr)
        ids = os.environ.get("FAKE_AGY_MODELS", DEFAULT_MODELS).split(",")
        for mid in (m for m in ids if m):
            print(f"{mid}\tModel {mid}")
        return 0
    opts, prompt = parse(argv)
    if prompt is None and os.environ.get("FAKE_AGY_QUOTA"):
        return interactive(opts)
    if prompt == "/usage":
        if mode == "meters_fail":
            print("something went wrong")
            return 1
        print(meters())
        touch_global("usage")
        return 0
    if opts.get("print-timeout") == os.environ.get("FAKE_AGY_ENDS_AT", "never"):
        mode = "print_timeout"
    cwd = os.getcwd()
    model = opts.get("model", "")
    files = sorted(os.path.relpath(os.path.join(dp, f), cwd)
                   for dp, _, fs in os.walk(cwd) for f in fs)
    log = {"argv": argv, "cwd": cwd, "files": files, "decision": None}
    if os.environ.get("FAKE_AGY_PIDFILE"):
        with open(os.environ["FAKE_AGY_PIDFILE"], "w") as f:
            json.dump({"pid": os.getpid(), "cwd": cwd}, f)
    touch_global("run")
    if mode == "timeout":
        time.sleep(60)
        return 0
    conv = str(uuid.uuid4())
    hooks = find_hooks(cwd)
    if opts.get("agent") == "bench-relay":
        response, log["helpers"] = relay(hooks, cwd, conv, model, prompt, mode)
        if os.environ.get("FAKE_AGY_LOG"):
            with open(os.environ["FAKE_AGY_LOG"], "a") as f:
                f.write(json.dumps(log) + "\n")
        ended = {"status": "ERROR", "finished_reason": "print_timeout"} if mode == "print_timeout" else {"status": "SUCCESS"}
        print(json.dumps({"conversation_id": conv, **ended, "response": response,
                          "usage": {"input_tokens": 2000, "output_tokens": 300}}))
        return 0
    if hooks and mode != "no_hook":
        base = {"conversationId": conv, "cwd": cwd, "workspacePaths": [cwd],
                "modelName": model if mode != "wrong_model" else model + "-other",
                "transcriptPath": "/dev/null", "artifactDirectoryPath": "/dev/null",
                "lastUserInput": (prompt or "")[:200]}
        start = dict(base)
        if mode == "workspace":
            start["workspacePaths"] = ["/somewhere/else"]
        if mode != "no_session_start":
            run_hooks(hooks, "SessionStart", start)
        tool = os.environ.get("FAKE_AGY_TOOL")
        if tool:
            res = run_hooks(hooks, "PreToolUse", {**base, "toolCall": json.loads(tool), "stepIdx": 1})
            log["decision"] = res.get("decision")
        if mode == "helper":
            helper = {**base, "conversationId": str(uuid.uuid4())}
            run_hooks(hooks, "SessionStart", helper)
            run_hooks(hooks, "Stop", helper)
        run_hooks(hooks, "Stop", base)
    if os.environ.get("FAKE_AGY_LOG"):
        with open(os.environ["FAKE_AGY_LOG"], "a") as f:
            f.write(json.dumps(log) + "\n")
    if os.environ.get("FAKE_AGY_RECORD"):
        import agy_conversation
        folder = os.path.join(os.environ.get("AGY_BENCH_HOME") or "/nonexistent", ".gemini", "antigravity-cli", "conversations")
        agy_conversation.make(folder, conv, conv, steps=[("Answer.", (1000, 50, 400, 10))])
    spend = json.loads(os.environ.get("FAKE_AGY_RUN_COST") or "{}")
    if spend and os.environ.get("FAKE_AGY_STATE"):
        state = os.environ["FAKE_AGY_STATE"]
        if os.path.isfile(state):
            with open(state) as f:
                now = json.load(f)
        else:
            now = json.loads(os.environ.get("FAKE_AGY_METERS") or "{}")
        pool = "claude" if "claude" in model else "gemini"
        weekly, five = now.get(pool, [100, 100])
        now[pool] = [max(0, weekly - int(spend.get(pool, 0))), five]
        with open(state, "w") as f:
            json.dump(now, f)
    quota = [m for m in (os.environ.get("FAKE_AGY_QUOTA_MODELS") or "").split(",") if m]
    usage = {"input_tokens": 1000, "output_tokens": 50, "thinking_tokens": 10,
             "cache_read_tokens": 400, "total_tokens": 1060}
    if mode == "bad_json":
        print("not json at all")
        return 0
    if model in quota:
        res = {"conversation_id": conv, "status": "ERROR", "response": "",
               "error": "RESOURCE_EXHAUSTED: you have reached the quota for Claude and GPT models"}
        if os.environ.get("FAKE_AGY_STATE") and os.environ.get("FAKE_AGY_METERS_AFTER_QUOTA"):
            with open(os.environ["FAKE_AGY_STATE"], "w") as f:
                f.write(os.environ["FAKE_AGY_METERS_AFTER_QUOTA"])
    elif mode == "status_error":
        res = {"conversation_id": conv, "status": "ERROR", "response": "", "error": "internal error"}
    elif mode == "print_timeout":
        res = {"conversation_id": conv, "status": "ERROR", "response": "half an ans", "finished_reason": "print_timeout",
               "error": "timed out waiting for the response", "usage": usage}
    else:
        answer = "" if mode == "empty" else os.environ.get("FAKE_AGY_ANSWER", DEFAULT_ANSWER)
        res = {"conversation_id": conv, "status": "SUCCESS", "response": answer,
               "duration_seconds": 0.1, "num_turns": 1, "usage": usage}
        if opts.get("json-schema"):
            res.update(structured(json.loads(opts["json-schema"]), opts, prompt))
    print(json.dumps(res))
    return 1 if res["status"] == "ERROR" else 0


if __name__ == "__main__":
    sys.exit(main())
