# Goldfish review after a grill

- **Date:** 2026-12-03
- **Status:** Agreed in a grill session on 2026-12-03 (14 decisions, listed below). Under
  review by the Elephant-Goldfish Model (EGM) full review; results go to the *Review*
  section at the end.
- **Owner:** the plugin owner. Decisions marked **(proposed)** were not discussed in the
  grill; they are this note's suggestion and need the owner's yes.

## Summary

At the end of a grill whose decisions later work will build on, Claude offers a
"goldfish" review: fresh reviewers that never saw the conversation read a short design
note written from the grill and report what is unclear, missing or wrong. agenting starts
those reviewers, so it chooses how they run and on which model and effort. Before any of
that is built, a test measures whether fresh reviewers find more than a reviewer who saw
the chat. Only a measured win gives the goldfish a place in agenting.

## Background

- **Grill.** A grill is an interview skill (`mattpocock-skills:grilling` and its wrappers
  `grill-me` and `grill-with-docs`). It works through a tree of decisions in rounds of up
  to four questions until nothing is left open. The owner's house rules for grills (one
  question form per round, teach before asking, show progress) are appended to those
  skills by a private patch kit, `mattpocock-grill-patch`, which re-applies them after
  every plugin update. The kit keeps an Antigravity twin of the rules (`rules-agy.md`).
- **EGM.** The [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model)
  is an Apache-2.0 plugin from Google, installed on 2026-12-03 as `egm@egm` 0.2.0
  (commit `41e31c5`). The *elephant* is the session that holds the context and writes
  the document. *Goldfish* reviewers read only the document and the files they are given.
  EGM ships eight skills and ten reviewer agent types (`egm:egm-zoom-out`,
  `egm:egm-comprehension`, `egm:egm-design`, `egm:egm-implementation-readiness`,
  `egm:egm-codebase-details`, `egm:egm-structural`, `egm:egm-style`,
  `egm:egm-inventive-catalyst`, `egm:egm-synthesizer`,
  `egm:egm-bootstrap-orchestrator`). Each reviewer type reads its persona text (what to
  look for) from the plugin's `agents/` folder and its quality bar from
  `resources/document_standards/`. The reviewer types skip CLAUDE.md files
  (`omitClaudeMd: true`), may only Read, Grep and Glob, and inherit the session's model.
- **Why EGM cannot be used automatically as it is.** Every EGM skill has
  `disable-model-invocation: true`: only a typed slash command starts one, and the Skill
  tool refuses them. EGM's own design notes list "hooks that activate EGM" as a non-goal.
  And this plugin's agent guard ([`hooks/agent-routing-guard.py`](../../hooks/agent-routing-guard.py))
  denies the reviewer starts EGM writes. On 2026-12-03 the guard was fed three test
  starts of `egm:egm-zoom-out`. With no model and no effort it was denied. With a model
  and an effort it was denied again, for the advisor rule. With the work-alone sentence
  added as well, it was allowed.
- **Think first.** This plugin's skill ([`skills/agenting/SKILL.md`](../../skills/agenting/SKILL.md))
  has a "Think first?" test that holds when all three conditions are true: later work is
  built on the choice; at least two options would work; and a wrong choice costs about a
  day of rework or reaches users or production.

## Problem

A grill settles decisions in the chat. Afterwards nothing reads those decisions with
fresh eyes. A reviewer who saw the chat shares its blind spots: it "knows" what was said,
so it does not notice what the written result leaves out. Nobody has measured whether a
fresh reader finds more, so there is no evidence yet that a goldfish review is worth its
cost.

## Goals

1. Offer a fresh-eyes review at the end of a grill that passes the Think-first test, and
   let the owner choose its depth each time.
2. Turn the grill's outcome into a design note file that reviewers can read.
3. Start the reviewers under agenting's rules: the vehicle, the model and the effort come
   from agenting, per mode.
4. Bring findings back: clear fixes go into the note, decisions go back to the owner as a
   grill round, and every verdict is kept as project learning.
5. Decide by measurement whether goldfish review earns a place in agenting, and with
   which model and effort in each mode.
6. Record which version of each outside part (EGM, impeccable, Emil Kowalski's guides)
   was tested, and say when the installed version differs.

## Non-goals

- No hook starts EGM or a goldfish review on its own. No offer at session start.
- No change to EGM's own files: no fork, no patch.
- No goldfish review of code diffs. Diffs already have owners: the delegation-playbook
  review depth rules, `agenting:reviewer` and the `code-review` skill.
- EGM's `egm-brainstorm`, `egm-draft`, `egm-lite`, `egm-bootstrap` and
  `egm-drift-report` stay manual slash commands.
- Never used in the owner's retired projects.
- No Antigravity support until the worth-it test passes.

## Decisions from the grill

| # | Decision | Why |
|---|---|---|
| D1 | The offer comes at the end of a grill, as part of the grill's question form. | The decisions are settled at that moment and the owner is already answering questions. |
| D2 | The offer is made only when agenting's Think-first test passes. When it fails (for example a small bug fix), no goldfish question is asked. | One rule the owner already trusts; small grills stay short. |
| D3 | The question offers levels every time: no review, 1 reviewer, 4 reviewers, or the full EGM review. The model recommends one from the situation; the owner chooses. | Depth should follow the risk of the decision, not a fixed setting. |
| D4 | After a "yes", the main chat writes a design note to `docs/plans/<YYYY-MM-DD>-<topic>.md` in the project, in English, and commits it. It holds the decisions, why each was made, the options turned down, and the open risks. | Goldfish reviewers read only files. A committed note is also a record. |
| D5 | Each note ends with a *Review* section (findings and the owner's verdict on each). Each project keeps a `docs/plans/LESSONS.md` that collects blind spots that repeat. The next grill in that project reads both before its first question. | The notes are learning data for later designs in the same project. Nothing is trained; later sessions read the records. |
| D6 | Reviewer personas are read from the installed EGM plugin, with a version stamp: each test result records the EGM version it was measured on. | One copy of the text for both the manual `/egm:egm-review` and agenting. EGM's reviewer types already skip CLAUDE.md and are read-only. Plugin auto-update is off for the EGM marketplace, so updates land only when the owner runs them. |
| D7 | The main chat, which remembers the grill, sorts the findings. It fixes clear ones in the note. Findings that need the owner become a new grill round under the house rules. Findings it disagrees with are written down with the reason. | The grill context is still present; EGM's own resolve step asks one question at a time, which breaks the house rule of one form per round. |
| D8 | Version record: a `tested-with.json` file in agenting (for EGM) and in taste-detector (for impeccable and Emil's guides). `check-setup.py` shows tested, installed and newest upstream versions. A session-start line appears only when an installed version differs from the tested one. | A ground to check which version of each part was in use before trusting an update. |
| D9 | Tests come first. Only what the worth-it test needs is built; the daily feature is built only if goldfish review wins. | "Tests decide" is the owner's rule, and agenting's routing table changes only on measured results. |
| D10 | Win bar: the goldfish arm finds at least 25% more of the planted gaps than the arm that saw the chat, and its wrong or useless findings are at most double. Example: 9 of 12 against 7 of 12 is a win. | The 25% matches agenting's existing saving rule; noise may grow a little, not without limit. |
| D11 | Antigravity comes only after the worth-it test passes. | One harness to debug first. |

**Facts that settle the vehicle** (found while preparing the grill, not a choice):

- A **Workflow agent is not fresh**. Claude Code relays the parent chat's newest typed
  message to every Workflow agent, and this plugin's relay-repair hook
  ([`hooks/workflow-relay-repair.py`](../../hooks/workflow-relay-repair.py)) adds the
  turn's other typed messages. A grill message can hold the owner's whole proposal.
- A **single Agent start** of an EGM reviewer type gets no parent history and no
  CLAUDE.md. The agent guard allows it when the call carries a model, an effort and the
  work-alone sentence.
- A **clean run** ([`scripts/cleanrun.py`](../../scripts/cleanrun.py)) starts a fresh
  `claude -p` in a copy folder. It sees only the files copied in, so it cannot search a
  repository. Whether it loads the user-level CLAUDE.md has not been checked.

So daily goldfish runs use single Agent starts. Clean runs fit the eval, where every file
a reviewer may read is known in advance.

## Design

### Flow at the end of a grill

1. The grill's frontier is empty and the owner confirms the shared understanding.
2. The main chat applies the Think-first test to what the grill decided. If it fails, the
   grill ends as before.
3. If it passes, the last grill round carries one more question: the review level, with
   the model's recommendation first. Levels:
   - **No review.**
   - **1 reviewer:** `egm:egm-comprehension`, the newcomer who lists what is assumed but
     not written **(proposed)**.
   - **4 reviewers at once:** `egm:egm-zoom-out` (scope: is there a simpler way?),
     `egm:egm-comprehension` (newcomer), `egm:egm-implementation-readiness` (builder:
     could someone build it from the note alone?), `egm:egm-codebase-details` (code
     check: does the note match the code?).
   - **Full EGM review:** EGM's `egm-review` stages 5 to 9, run by the main chat from
     EGM's own `SKILL.md`, with every reviewer start carrying model, effort and the
     work-alone sentence.
4. For any level other than "no review", the main chat writes the design note (D4) and
   commits it.
5. The main chat follows agenting's goldfish procedure (Phase 4 below):
   - finds the EGM install folder from `~/.claude/plugins/installed_plugins.json`
     (`installPath` of `egm@egm`), never by guessing a version folder;
   - compares the installed EGM version with `tested-with.json` and says so when they
     differ;
   - starts each reviewer as a single Agent call: `subagent_type: egm:egm-<role>`, the
     model and effort of the goldfish row for the session's mode, the work-alone
     sentence, and absolute paths to the note, the persona file, the standard file and
     any context files;
   - writes each reviewer's report to `docs/plans/<YYYY-MM-DD>-<topic>.reviews/`
     **(proposed)**.
6. The main chat sorts the findings (D7), writes the *Review* section, updates
   `docs/plans/LESSONS.md`, and commits.
7. At the start of the next grill in the same project, the grill reads
   `docs/plans/LESSONS.md` and the *Review* sections of the three newest notes **(proposed:
   three)**.

### Version record

`tested-with.json` lists each outside part, the version last tested, the date and the
evidence. Example for taste-detector:

```json
{
  "parts": {
    "impeccable": {"kind": "installed", "version": "4.8.2", "tested_on": null,
                   "evidence": "not recorded before 2026-12-03; stamped by the next eval run"},
    "emil-skills": {"kind": "vendored", "commit": "85e8e2363b713506e1d5b6e07a0eb2da66be1bc3",
                    "upstream": "https://github.com/emilkowalski/skill"}
  }
}
```

- `kind: installed`: the session-start check compares the installed version with
  `version` and prints one line when they differ.
- `kind: vendored`: the copy in the repo cannot drift, so only `check-setup.py` checks
  upstream (online, on demand).

## Alternatives considered

- **A separate plugin with hooks** (a "goldfish-detector" built like taste-detector,
  nudging when a design document is written). Rejected: the end of a grill is a settled
  moment, while a file-write hook fires on drafts. Users already get three session-start
  lines from other plugins. And agenting owns the guard that blocks EGM's reviewer
  starts.
- **When to offer:** a 4-or-more-files rule (rejected: a large mechanical rename passes
  while a small risky design fails); asking after every grill (rejected: one more
  question on every small grill).
- **What goldfish read:** a note in the temporary scratchpad (rejected: deleted after
  about three days, no record); only a document the owner names (rejected: most grills
  end with no document).
- **Learning use:** eval material only (rejected: no gain in daily work). A *Review*
  section alone was the simpler option; the owner added `LESSONS.md` for a quick
  summary.
- **Persona source:** a fixed copy inside agenting (rejected: no update signal without
  an extra check, and the reviewer types' CLAUDE.md isolation would have to be rebuilt);
  writing new personas (rejected: loses EGM's tested wording).
- **Review depth:** always 4, always the full review, or always 1. Rejected in favour of
  D3: the owner picks per run.
- **Findings:** a report only (rejected: the grill context is gone later); EGM's resolve
  step (rejected: one-question gates break the house rule).
- **Vehicle:** a Workflow (rejected: it relays the owner's messages, so the reviewer is
  not fresh); EGM's synthesizer agent starting the reviewers (rejected: its nested starts
  carry no model or effort, so the agent guard would deny them).
- **Build order:** everything now with a temporary tier (rejected: the test may reject
  what was built).
- **Win bar:** any gain (rejected: pays for a tiny difference); at least 50% more
  (rejected: may reject something useful).
- **Version record:** `check-setup.py` only (rejected: easy to forget after an update);
  no file (rejected: test results would not say which version they measured).

## Risks and limits

- **Fresh eyes may not help.** That is what Phase 2 measures. If goldfish review does
  not win, nothing after Phase 2 is built and EGM stays a manual tool.
- **Noise.** Fresh readers may report many low-value findings. The win bar caps noise at
  double the in-context arm.
- **Isolation is unproven on this machine.** Whether reviewer types really run without
  CLAUDE.md, and whether reading the plugin folder triggers permission prompts, is
  checked during the first real run (the review of this note).
- **"Pass prompts verbatim."** EGM asks callers to pass reviewer prompts verbatim. The
  work-alone sentence, model and effort are additions that agenting's guard requires.
- **EGM updates.** A renamed persona file makes a reviewer stop and say so; the version
  record warns after any update. EGM is at 0.2.0 and changes often.
- **Grills that load no grill skill** (a plain "grill me" in chat) never see the house
  rules, so they never make the offer. This is a known gap of the patch kit.
- **Public repository.** This repository is public. Test material built from real grill
  transcripts lives only in `evals/private/`, which is gitignored.
- **Cost and machine load.** An eval run starts many `claude -p` workers, which the
  owner's memory guard counts as one heavy job. Every paid run is shown first with its
  run count and cost bound, and starts only after the owner says go.
- **Offer gate misjudged.** The Think-first judgement can offer too often or too rarely.
  Phase 4 adds a check with prompts where the offer must not fire **(proposed)**.

## Open questions

- Which persona the 1-reviewer level uses (proposed: `egm:egm-comprehension`).
- How many recent notes the next grill reads (proposed: three).
- Where review reports are stored (proposed: a `.reviews/` folder beside the note).
- Whether a clean-run child loads the user-level CLAUDE.md (a fact to check in Phase 2).
- Who keeps `LESSONS.md` short, and when an entry is removed.
- How big the worth-it test is (proposed below: 4 notes, 3 planted gaps each, 3 repeats).

## Detailed Implementation Plan

Phases 1 and 2 are built now. Phases 3 to 5 are built only if Phase 2 passes. Each phase
leaves every repository's tests green and is committed on its own; nothing is pushed
without the owner's word.

### Phase 1: version record (does not depend on the test)

Files:

| Repository | Path | Change |
|---|---|---|
| taste-detector | `tested-with.json` | New. impeccable 4.8.2 (`kind: installed`), Emil's guides at commit `85e8e2363b713506e1d5b6e07a0eb2da66be1bc3` (`kind: vendored`). |
| taste-detector | `hooks/session-pointer.sh` | Modify. When the Claude Code copy of impeccable (`~/.claude/skills/impeccable/scripts/VERSION`) differs from `tested-with.json`, add one line: `[taste-detector] impeccable is <installed>, last tested with <tested>: re-run tests/eval before relying on it.` Silent when equal, when either side is missing, and when the taste gate says declined. |
| taste-detector | `tests/hooks.test.sh` | Modify. Cases: equal (silent), different (one line), missing `tested-with.json` (silent), declined gate (silent). Red-proof each by inverting the comparison. |
| taste-detector | `README.md`, `CHANGELOG.md` | Modify. Describe the file and the line. |
| owner's setup | `~/.claude/check-setup.py` | Modify (not under git: copy to a dated backup first). New section "outside parts": per part, tested / installed / newest upstream. EGM: `gitCommitSha` in `installed_plugins.json` against `git ls-remote https://github.com/google/elephant-goldfish-model HEAD`. impeccable: the `VERSION` file against `npm view impeccable version`. Emil: the vendored commit against `git ls-remote https://github.com/emilkowalski/skill HEAD`. A difference is a WARN; no network is a WARN "upstream unknown". |

Exit: `bash tests/hooks.test.sh` passes in taste-detector, and `python3 ~/.claude/check-setup.py`
shows the new section.

### Phase 2: worth-it test (agenting)

Files:

| Path | Change |
|---|---|
| `evals/results/PREREGISTERED-<date>-goldfish-worth.md` | New, committed before any task exists. Arms, metric, win bar (D10), repeats, sizes, what counts as noise. |
| `evals/probes/goldfish_bench.py` | New. Runs each arm through `claude -p` (as the other probes do), unions the findings of a multi-reviewer arm, and hands them to the judge. |
| `evals/private/tasks/goldfish-01` to `goldfish-04/` | New, gitignored. Per task: `note.md` written from a real past grill transcript; `transcript.md`, the grill excerpt the in-context arm gets; `material/`, the repository files the note cites; `truth.json`, three planted gaps; `rubric.md`, the judge's frozen rubric; `task.json`. |
| `features/goldfish-bench.feature`, `tests/test_goldfish_bench.py` | New. Scenarios and stubbed-`claude` tests for arm assembly, union of findings, the win rule and noise counting. Red-proof each test. |
| `evals/results/REPORT-<date>-goldfish-worth.md` | New. Results and the decision. |
| `tested-with.json` | New. EGM 0.2.0, commit `41e31c5`, stamped by the report. |
| `hooks/session-continuity.py`, `features/session-continuity.feature`, `tests/test_session_continuity.py` | Modify. One drift line when the installed EGM differs from `tested-with.json`. |

Test design (proposed):

- **Planted gaps:** per note, two decisions made in the grill but left out of the note,
  and one statement that contradicts the cited code.
- **Arms**, all on `sonnet-5-5@high` (the verify row's balanced cell):
  - G4: the four reviewer personas, note and material only;
  - C4: the same four personas, plus the grill transcript;
  - G1: `comprehension` alone, note only;
  - N: no review (the zero line, no runs).
- **Judge:** the pinned judge cell in [`evals/harness.json`](../../evals/harness.json),
  two passes. For each answer it marks which planted gaps were named, and whether each
  other finding is valid or noise.
- **Size:** 4 tasks × 3 repeats × 9 reviewer runs = 108 subject runs, plus judge runs.
  `evalkit.py plan`-style output gives the run count and a cost bound before anything
  runs.
- **Win rule (D10):** G4's pooled share of planted gaps found is at least 1.25 times
  C4's, and G4's noise per note is at most twice C4's. G1 against G4 is reported, not
  judged: it informs the level recommendation.
- **Isolation probe:** one run checks whether a `claude -p` child in a copy folder
  receives the user-level CLAUDE.md; the result goes in the report.

Exit: the report states pass or fail under the pre-registered rule. On fail, stop here;
`/egm:egm-review` stays available by hand.

### Phase 3: model and effort per mode (only if Phase 2 passes)

- `evals/rows.json`: new row `goldfish` ("Fresh-eyes review of a design note"), baseline
  `sonnet-5-5@high`, grid from `haiku-5-5@high` and `haiku-5-5@xhigh` through
  `sonnet-5-5@low`, `@medium`, `@high`, `@xhigh` to `opus-5-5@high`.
- New tasks `goldfish-05` onward, a new pre-registration, and a report.
- `skills/agenting/SKILL.md` (routing table row), `skills/agenting/reference/modes.md`
  (cell per disposition and for "critical"), `skills/agenting/reference/evidence.md`
  (numbers). Nothing is assigned to a mode before it is measured.

### Phase 4: daily use (only if Phase 2 passes)

- Grill patch kit: `rules.md` gains rule 5 (the end-of-grill offer, D1 to D3, pointing to
  agenting's goldfish procedure) and rule 6 (read `LESSONS.md` and recent *Review*
  sections at grill start). Then `python3 apply.py` and `python3 apply.py --check`.
- agenting: `skills/agenting/reference/goldfish.md` (new: the procedure in *Flow at the
  end of a grill*, steps 4 to 6), a pointer in `skills/agenting/SKILL.md`,
  `features/goldfish.feature` with tests, and an offer-gate eval with prompts where the
  offer must fire and must not fire, scored from transcripts **(proposed)**.
- Projects get `docs/plans/<date>-<topic>.md`, its `.reviews/` folder and
  `docs/plans/LESSONS.md` on first use.

### Phase 5: Antigravity (only after Phase 4)

`rules-agy.md` twin of rules 5 and 6, the goldfish procedure in the Antigravity port of
agenting, and `agy plugin install https://github.com/google/elephant-goldfish-model`.

## Review

Filled in after the EGM full review of 2026-12-03.
