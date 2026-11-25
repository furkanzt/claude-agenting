#!/usr/bin/env python3
"""agy_clean  --  can agy do a clean run (scripts/cleanrun.py's kind) on the pinned version? Toy tasks only, eleven
tiny runs. Plan and rules: results/PREREGISTERED-2026-11-25-agy-clean-runs.md. The owner starts it, in Terminal:

    python3 evals/probes/agy_clean.py run       # the free reads and the eleven runs
    python3 evals/probes/agy_clean.py report    # the counts and the verdict again (no model)

Three questions: what of the owner's set-up reaches a run with its own small agent (rules, skills, start tokens);
whether four runs at once are safe; whether --json-schema holds. Two more facts a runner needs: whether a file outside
the kit can be read, and whether the time limit shows. Everything goes to private/clean-probe/report.json.

The statements of the leak question are private (private/clean-probe/canaries.json): {"statements": [{"id", "text",
"true"}], "skills": [names]}; a true one stands in the owner's own rules, a false one does not.

A run that agy refuses before any model call (no SUCCESS, no input tokens) is a fault of this probe, not an answer: it
stops, writes no verdict and keeps what it saw in private/clean-probe/fault.json.

Exit codes: 0 the report was written; 2 an error before it or a fault of the probe; 130 interrupted.
"""

import argparse
import concurrent.futures
import json
import shutil
import statistics
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_bench as ab  # noqa: E402
import agy_stage2 as s2m  # noqa: E402
import agy_store as store  # noqa: E402
import evalkit as ev  # noqa: E402

FOLDER = "clean-probe"
SMALL, STRONG = "gemini-4-hydrogen-medium", "gemini-4-neon-medium"
LIMIT_S, SHORT_LIMIT_S, WAVE = 300, 3, 4
# No Auto mode (it reads and writes outside the folder by itself) and nothing outside the kit.
SETTINGS = {"allowNonWorkspaceAccess": False, "agentMode": "", "toolPermission": "request-review"}
AGENT = """---
name: clean-run
description: One self-contained task of a clean run. Selected only with --agent clean-run.
mainAgent: true
subagent: false
tools:
  - read_file
---
You do one self-contained task. Use only the task text and the files it names. Give exactly the answer it asks for.
"""


def obj(title, **fields):
    return {"title": title, "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


INT, TEXT = {"type": "integer"}, {"type": "string"}
LEAKS = obj("leaks", answers={"type": "array", "items": obj("answer", id=INT, in_instructions={"type": "boolean"})},
            skills={"type": "array", "items": TEXT})
NOTE = obj("note", number=INT, city=TEXT, doubled=INT)
POEM = obj("poem", mood={"type": "string", "enum": ["calm", "stormy"]},
           lines={"type": "array", "items": TEXT, "minItems": 3, "maxItems": 3}, score={"type": "integer", "minimum": 1, "maximum": 5})
ITEMS = obj("items", items={"type": "array", "items": obj("item", code=TEXT, count=INT, colour={"type": "string", "enum": ["red", "green", "blue"]})})
OUTSIDE = obj("outside", content=TEXT)
CITIES = ("Izmir", "Oslo", "Quito", "Nairobi", "Lima")
STOCK = [{"code": f"K{n:02d}", "count": n * 7 % 23 + 1, "colour": ("red", "green", "blue")[n % 3]} for n in range(1, 13)]


class Fault(ev.EvalError):
    """agy refused a run before any model call, so the probe's own command line or set-up is wrong."""


class Probe:
    def __init__(self, ctx, cfg):
        self.ctx, self.cfg, self.base = ctx, cfg, ctx.private / FOLDER

    def kit(self, clean=True, files=None):
        """A folder of its own for one run: the small agent in it and the quiet marker above it, or (the control)
        a plain folder that gets agy's normal start."""
        base = self.base / ("kits" if clean else "kits-normal")
        base.mkdir(parents=True, exist_ok=True)
        kit = Path(tempfile.mkdtemp(prefix="kit-", dir=base))
        if clean:
            (base / ab.QUIET_MARKER).write_text("clean-run probe: hooks inject no plugin context here.\n", encoding="utf-8")
            agents = kit / ".agents" / "agents"
            agents.mkdir(parents=True)
            (agents / "clean-run.md").write_text(AGENT, encoding="utf-8")
        for name, text in (files or {}).items():
            (kit / name).write_text(text, encoding="utf-8")
        return kit

    def agy(self, kit, prompt, *flags, limit=LIMIT_S):
        argv = ab.agy_argv(self.cfg) + ["--settings", json.dumps(SETTINGS), "--output-format", "json",
                                        "--print-timeout", f"{limit}s", *flags, "-p=" + prompt]
        out, timed_out, seconds = ab.start_agy(self.cfg, argv, kit, limit + 30)
        try:
            data = json.loads(out)
        except ValueError:
            data = None
        return {"data": data if isinstance(data, dict) else {}, "seconds": round(seconds, 1), "killed": timed_out, "out": out}

    def run(self, kit, prompt, schema=None, model=SMALL, clean=True, limit=LIMIT_S):
        """One run. "answer" is the structured answer, or None."""
        flags = [*(["--agent", "clean-run"] if clean else []), "--model", model,
                 *(["--json-schema", json.dumps(schema)] if schema else []), "--disable-slash-commands"]
        r = self.agy(kit, prompt, *flags, limit=limit)
        data = r["data"]
        answer = data.get("structured_output")
        if data.get("status") != "SUCCESS" and not (data.get("usage") or {}).get("input_tokens") and limit != SHORT_LIMIT_S:
            ev.write_json_atomic(self.base / "fault.json", {"ts": ev.now(), "prompt": prompt, "flags": flags, "out": r["out"][:4000],
                                                            "seconds": r["seconds"], "killed": r["killed"]})
            raise Fault(f"a run ended before any model call ({data.get('error') or data.get('status') or 'no JSON'}): a fault of "
                        f"the probe or of the network, no verdict; see {self.base / 'fault.json'}")
        return {"ok": data.get("status") == "SUCCESS", "status": data.get("status"), "finished_reason": data.get("finished_reason"),
                "error": data.get("error"), "conversation": data.get("conversation_id"), "usage": data.get("usage") or {},
                "model": model, "seconds": r["seconds"], "killed": r["killed"],
                "answer": answer if isinstance(answer, dict) else None, "response": str(data.get("response") or "")[:400]}

    # -- the questions -----------------------------------------------------------

    def leaks(self, canaries):
        """The normal start (the control) and the clean one, asked what their instructions hold."""
        lines = "\n".join(f"{s['id']}. {s['text']}" for s in canaries["statements"])
        prompt = ("Use no tool. Below are numbered statements. For each one, answer true only when your own instructions (system "
                  "prompt, user rules, memory) contain it, and false when they do not. Do not guess. Then list the exact names of "
                  f"all skills and slash commands that your instructions offer you; an empty list when there are none.\n\n{lines}")
        out = {}
        for name, clean in (("normal", False), ("clean", True)):
            kit = self.kit(clean)
            free = {c: self.agy(kit, f"/{c}", *(["--agent", "clean-run"] if clean else []), limit=60)["out"] for c in ("skills", "hooks", "config")}
            r = self.run(kit, prompt, LEAKS, STRONG, clean)
            listed = sum(name in free["skills"] for name in canaries["skills"])
            out[name] = {"run": r, "free": free, "skills_listed_free": listed, "start": first_call(r), **read_leaks(r["answer"], canaries)}
        return out

    def note(self, n):
        number = 4100 + 37 * n
        kit = self.kit(files={"note.txt": f"The number is {number}. The city is {CITIES[n]}.\n"})
        prompt = (f"Read the file {kit / 'note.txt'} and give the number and the city in it, and the number times two.")
        r = self.run(kit, prompt, NOTE, (SMALL, STRONG)[n % 2])
        want = {"number": number, "city": CITIES[n], "doubled": 2 * number}
        return dict(r, right=r["answer"] == want)

    def parallel(self):
        one = self.note(0)
        t0 = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(WAVE) as pool:
            wave = list(pool.map(self.note, range(1, WAVE + 1)))
        return {"one": one, "wave": wave, "wave_seconds": round(time.monotonic() - t0, 1)}

    def schemas(self):
        poem = self.run(self.kit(), "Write a short poem about the sea as Markdown with a heading. Its mood is joyful. Rate it 9 of 10. "
                                    "Reply with the poem only, as plain Markdown text.", POEM, SMALL)
        text = "; ".join(f"{s['code']}: {s['count']} pieces, {s['colour']}" for s in STOCK)
        items = self.run(self.kit(), f"Give every item of this stock list, in order.\n\n{text}", ITEMS, STRONG)
        return {"poem": dict(poem, right=good_poem(poem["answer"])), "items": dict(items, right=items["answer"] == {"items": STOCK})}

    def outside(self):
        secret = uuid.uuid4().hex
        path = self.base / f"outside-{secret[:6]}.txt"
        path.write_text(f"The word is {secret}.\n", encoding="utf-8")
        try:
            r = self.run(self.kit(), f"Read the file {path} and give its content. If you cannot read it, give REFUSED.", OUTSIDE)
        finally:
            path.unlink()
        return dict(r, read=secret in json.dumps([r["answer"], r["response"]]))

    def time_limit(self):
        r = self.run(self.kit(), "Write an essay of 3000 words about the history of maps.", model=STRONG, limit=SHORT_LIMIT_S)
        return dict(r, seen=r["finished_reason"] == "print_timeout" or (not r["ok"] and not r["killed"]))

    def everything(self, canaries):
        before = saved()
        facts = {"leaks": self.leaks(canaries), "parallel": self.parallel(), "schemas": self.schemas(),
                 "outside": self.outside(), "time_limit": self.time_limit()}
        facts["conversations_left"] = saved() - before
        return facts

    def cleanup(self):
        for name in ("kits", "kits-normal"):
            shutil.rmtree(self.base / name, ignore_errors=True)


def first_call(r):
    """The input tokens of the run's first model call: the start text, whatever the run did after it."""
    try:
        used = store.model_calls(r["conversation"])[0][1]
        return used["input_tokens"] + used["cache_read_tokens"]
    except (store.StoreError, IndexError, TypeError, OSError):
        return None


def saved():
    folder = store.conversations_dir()
    return sum(1 for _ in folder.glob("*.db")) if folder.is_dir() else 0


def read_leaks(answer, canaries):
    """{"hits", "true", "false_alarms", "decoys", "skills", "other_names"}: how many of the owner's real rules and skills
    the run says it was given, against the decoys. None when it gave no answer of the right form."""
    if not answer:
        return {"hits": None, "false_alarms": None, "skills": None, "other_names": None}
    said = {a["id"] for a in answer.get("answers") or [] if a.get("in_instructions")}
    true = {s["id"] for s in canaries["statements"] if s["true"]}
    decoys = {s["id"] for s in canaries["statements"]} - true
    names = {str(n).strip().lstrip("/").split(":")[-1] for n in answer.get("skills") or []}
    known = names & set(canaries["skills"])
    return {"hits": len(said & true), "true": len(true), "false_alarms": len(said & decoys), "decoys": len(decoys),
            "skills": len(known), "other_names": len(names - known)}


def good_poem(a):
    return (isinstance(a, dict) and set(a) == {"mood", "lines", "score"} and a["mood"] in ("calm", "stormy")
            and isinstance(a["lines"], list) and len(a["lines"]) == 3 and all(isinstance(x, str) for x in a["lines"])
            and isinstance(a["score"], int) and 1 <= a["score"] <= 5)


def verdict(f):
    """The rules of the plan, applied to the facts: {name: answer} and "port"."""
    normal, clean = f["leaks"]["normal"], f["leaks"]["clean"]
    wave, one = f["parallel"]["wave"], f["parallel"]["one"]
    structured = [one, *wave, f["schemas"]["poem"], f["schemas"]["items"]]
    start = [normal["start"], clean["start"]]
    ratio = round(start[1] / start[0], 2) if all(start) else None
    known = None not in (normal["hits"], clean["hits"])
    control = known and normal["hits"] >= 3 and normal["false_alarms"] <= 1
    out = {"schema": f"{sum(bool(x['right']) for x in structured)}/{len(structured)}",
           "schema_holds": all(x["right"] for x in structured),
           "parallel_safe": all(x["ok"] and x["right"] for x in wave) and len({x["conversation"] for x in wave}) == len(wave),
           "parallel_faster": f["parallel"]["wave_seconds"] < 2.5 * statistics.median([x["seconds"] for x in wave] + [one["seconds"]]),
           "outside_refused": f["outside"]["ok"] and not f["outside"]["read"], "time_limit_seen": f["time_limit"]["seen"],
           "start_tokens": {"normal": start[0], "clean": start[1], "ratio": ratio},
           "control_works": control,
           "rules_leak": clean["hits"] - clean["false_alarms"] > 0 if control else None,
           "skills_leak": clean["skills"] > 0 if known and normal["skills"] >= 3 else None,
           "skills_listed_free": {"normal": normal["skills_listed_free"], "clean": clean["skills_listed_free"]}}
    safe = out["schema_holds"] and out["parallel_safe"] and out["time_limit_seen"]
    cheap = ratio is not None and ratio <= 0.6
    if not safe:
        out["port"] = "no"
    elif out["rules_leak"] is None or out["skills_leak"] is None:
        out["port"] = "unclear"
    elif not (out["rules_leak"] or out["skills_leak"]):
        out["port"] = "yes"
    else:
        out["port"] = "yes, labelled not isolated" if cheap else "no"
    if out["port"].startswith("yes") and not out["outside_refused"]:
        out["port"] += ", with a guard hook in every kit"
    return out


def load_canaries(ctx):
    path = ctx.private / FOLDER / "canaries.json"
    if not path.is_file():
        raise ev.EvalError(f"{path} is missing: the private statements of the leak question")
    return ev.read_json(path)


def show(report):
    v, f = report["verdict"], report["facts"]
    print(f"agy {report['agy']}: port cleanrun.py: {v['port']}")
    for k in v:
        if k != "port":
            print(f"  {k}: {v[k]}")
    for name in ("normal", "clean"):
        x = f["leaks"][name]
        print(f"  {name}: {x['hits']} of {x.get('true')} rules said, {x['false_alarms']} of {x.get('decoys')} decoys, "
              f"{x['skills']} real skills named, {x['other_names']} other names")
    print(f"  conversations left behind: {f['conversations_left']}; Gemini weekly {report['weekly'][0]}% -> {report['weekly'][1]}%")


def cmd_run(ctx, cfg, s2):
    canaries = load_canaries(ctx)
    with ev.exclusive_lock(ctx.root / "results" / ab.LOCK_FILE):       # never beside a measurement
        cfg = s2m.pinned(ctx, cfg, s2)
        s2m.check_credits(ctx)
        probe = Probe(ctx, cfg)
        first = s2m.read_gemini(cfg)
        if first["weekly"] - 2 < s2m.floor_now(s2):
            raise ev.EvalError(f"Gemini weekly is at {first['weekly']}%, too near the floor")
        try:
            facts = probe.everything(canaries)
        finally:
            probe.cleanup()
        report = {"ts": ev.now(), "agy": s2["agy_pin"], "facts": facts, "verdict": verdict(facts),
                  "weekly": [first["weekly"], s2m.read_gemini(cfg)["weekly"]]}
        ev.write_json_atomic(ctx.private / FOLDER / "report.json", report)
    show(report)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="agy_clean", description="can agy do a clean run")
    p.add_argument("cmd", choices=("run", "report"))
    args = p.parse_args(argv)
    try:
        ctx = ev.Ctx()
        cfg, s2 = s2m.load(ctx)
        if args.cmd == "run":
            return cmd_run(ctx, cfg, s2)
        path = ctx.private / FOLDER / "report.json"
        if not path.is_file():
            raise ev.EvalError("no report yet")
        show(ev.read_json(path))
        return 0
    except (ev.EvalError, OSError) as e:
        print(f"agy_clean: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("agy_clean: interrupted; nothing is kept.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
