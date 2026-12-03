# Goldfish review after a grill

- **Date:** 2026-12-03
- **Status:** Agreed in a grill session on 2026-12-03. The grill asked 14 questions and
  they produced 11 decisions, D1 to D11. Some questions refined the same decision, and the
  last two confirmed the shared understanding and chose this note's review level. D12 is
  not an owner decision: it follows from the facts recorded with it. The note is under
  review by the Elephant-Goldfish Model (EGM) full review; results go to the *Review*
  section at the end.
- **Owner:** the plugin owner. Suggestions that were not discussed in the grill, and points
  the review raised for the owner, are listed once, under *Open questions*. The Phase 2
  test design in the plan is a proposal as a whole, settled when its pre-registration is
  written.
- **Links:** files in this repository are linked. Files elsewhere on the owner's machine
  (the grill patch kit, taste-detector, `~/.claude/`) are named, not linked.

## Summary

At the end of a grill whose decisions later work will build on, the main chat offers a
"goldfish" review: fresh reviewers that never saw the conversation read a short design
note written from the grill and report what is unclear, missing or wrong. agenting starts
those reviewers, so it chooses how they run and on which model and effort. Before the
daily feature is built, a test measures whether fresh reviewers find more than a reviewer
who saw the chat. Only a measured win gives the goldfish a place in agenting. The one
exception is the version record (D8): the owner asked for it separately, and it is useful
even without goldfish review, because impeccable and Emil's guides are in daily use.

Roadmap: Phase 1 builds the version record for impeccable and Emil's guides, and Phase 2
runs the worth-it test and adds EGM's record. Only if the test passes: Phase 3 measures
the model and effort per disposition, Phase 4 (after Phase 3) builds daily use, and
Phase 5 ports it to Antigravity.

## Terms

- **agenting:** this plugin. It decides where agent work runs (in the main chat or in an
  agent) and on which model and effort, and its hooks deny agent starts that would take a
  model by accident.
- **Main chat:** the session the owner talks to. It holds the grill's context; EGM calls
  it the *elephant*.
- **Goldfish:** a reviewer that starts with no conversation history and reads only the
  files it is given.
- **Agent guard:** [`hooks/agent-routing-guard.py`](../../hooks/agent-routing-guard.py),
  which runs before every Agent start.
- **Advisor and the work-alone sentence:** Claude Code can give a session an `advisor`
  tool, a stronger model the main chat may consult. agenting's skill asks every agent
  that is not one of its own to carry this sentence, verbatim: "Work alone. The `advisor`
  tool belongs to the lead that started you, so do not call it: decide from the brief and
  the files, and when something blocks you, say so in your result." While a session has
  an advisor, the agent guard denies a start whose prompt lacks it. The guard's own test
  is looser: a line with "Work alone." followed within 40 characters by "advisor", or a
  line `advisor: allowed`; a fork is exempt. When the advisor is off, the guard skips
  this rule. The owner's settings configure an advisor (`advisorModel`).
- **Mode and disposition:** agenting's per-session settings. The mode is `auto` (the main
  chat decides the routing) or `manual` (it asks first). The disposition is `cheapest`,
  `fast` or `balanced` and picks which cell of the routing table applies; a job the owner
  calls "critical" gets the careful cell. The owner also calls dispositions "modes".
- **Routing table, row and cell:** the table in
  [`skills/agenting/SKILL.md`](../../skills/agenting/SKILL.md). A row is a kind of task
  (for example "Adversarial verify"); a cell is the model and effort a row gets in one
  disposition, written `model@effort`, for example `sonnet-5-5@high`. There is no goldfish
  row yet; Phase 3 would add one.
- **Vehicle:** how an agent is started: a single Agent call, a Workflow, a clean run or a
  teammate.
- **Workflow agent and relay:** an agent started from a Workflow script. Claude Code passes
  ("relays") the main chat's newest typed message to each one.
- **Clean run:** [`scripts/cleanrun.py`](../../scripts/cleanrun.py), which starts a fresh
  `claude -p` process in a copy folder holding only the files copied in.
- **Grill:** an interview in which the main chat questions the owner until every decision
  of a plan is settled (details under *Background*). A *round* is one set of up to four
  questions; the *question form* is
  the AskUserQuestion form that carries a round; the *frontier* is the set of decisions
  whose prerequisites are settled, so they can be asked now; the *house rules* are the
  owner's extra grill rules (one form per round, teach before asking, show progress).
- **taste-detector, impeccable and Emil Kowalski's guides:** taste-detector is the
  owner's plugin that points a session to two outside design guides when UI or motion
  work starts: impeccable, an installed design skill read where it is installed, and Emil
  Kowalski's animation guides, a copy kept inside taste-detector. They are the other
  outside parts the version record (D8) covers.
- **The two `check-setup.py` files:** [`scripts/check-setup.py`](../../scripts/check-setup.py)
  checks agenting itself; `~/.claude/check-setup.py` checks the owner's whole setup and is
  in no repository. D8 changes only the second.
- **Antigravity and `agy`:** another agent harness the owner uses; `agy` is its command
  line. agenting has a port there.
- **Pre-registration and the pinned judge:** in agenting's evals, a test's rules are
  written and committed before any task exists (`evals/results/PREREGISTERED-*.md`), and
  answers are scored by a fixed judge model set in
  [`evals/harness.json`](../../evals/harness.json).
- **Memory guard:** the owner's hook that lets only one heavy job run at a time on the
  Mac.
- **Retired projects:** projects the owner lists as retired in their own setup.

## Background

- **Grill.** A grill is an interview skill (`mattpocock-skills:grilling` and its wrappers
  `grill-me` and `grill-with-docs`). It works through a tree of decisions in rounds until
  the frontier is empty. A private patch kit, `mattpocock-grill-patch`, appends the house
  rules to those skills and re-applies them after each plugin update. Its `rules-agy.md`
  is the Antigravity wording of the same rules and changes together with `rules.md`.
- **EGM.** The [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model)
  is an Apache-2.0 plugin from Google, installed on 2026-12-03 as `egm@egm` 0.2.0 (commit
  [`41e31c5`](https://github.com/google/elephant-goldfish-model/tree/41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf)).
  It ships eight skills (`egm-review`, `egm-review-loop`, `egm-resolve`, `egm-brainstorm`,
  `egm-draft`, `egm-lite`, `egm-bootstrap`, `egm-drift-report`) and ten agent types:
  - eight reviewers: `egm:egm-zoom-out`, `egm:egm-inventive-catalyst`,
    `egm:egm-comprehension`, `egm:egm-design`, `egm:egm-structural`, `egm:egm-style`,
    `egm:egm-implementation-readiness` and `egm:egm-codebase-details`;
  - two orchestration agents: `egm:egm-synthesizer` and `egm:egm-bootstrap-orchestrator`.

  Each reviewer reads its persona text (what to look for) from the plugin's `agents/`
  folder, and its quality bar from `resources/document_standards/`. The eight reviewers
  are set to skip CLAUDE.md files (`omitClaudeMd: true`), may only Read, Grep and Glob,
  and inherit the session's model. Measured here, `omitClaudeMd` keeps out the
  user-level CLAUDE.md but not a project's CLAUDE.md that a reviewer reaches by reading
  that project's files (see *Facts that settle the vehicle*). The two orchestration agents have wider tools: the synthesizer can
  start agents and write files, and the bootstrap orchestrator can also run Bash and edit
  files.
- **Why EGM needs agenting's rules to run unattended.** Three things stand in the way:
  - Every EGM skill has `disable-model-invocation: true`, so only a typed slash command
    starts one. EGM's Claude Code notes
    ([`docs/claude.md`](https://github.com/google/elephant-goldfish-model/blob/41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf/docs/claude.md),
    "Invocation and resources") say the Skill tool refuses them.
  - EGM's router design lists "hooks that activate EGM" as a non-goal
    ([`docs/designs/egm_router.md`, line 52](https://github.com/google/elephant-goldfish-model/blob/41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf/docs/designs/egm_router.md#L52)).
  - This plugin's agent guard denies reviewer starts written the way EGM's skills write
    them.

  On 2026-12-03 the guard was fed three test starts of `egm:egm-zoom-out` as JSON
  payloads:
  - with no model and no effort, it was denied;
  - with a model and an effort, it was denied again, for the advisor rule (see *Terms*);
  - with the work-alone sentence added as well, it was allowed.

  The real reviewer starts of this note's own review passed the same way.
- **Think first.** This plugin's skill
  ([`skills/agenting/SKILL.md`](../../skills/agenting/SKILL.md)) has a "Think first?" test.
  It holds when all three conditions are true:
  - later work is built on the choice;
  - at least two options would work, and the files do not settle which;
  - a wrong choice is expensive to undo: about a day of rework, or it reaches players or
    production.

## Problem

A grill settles decisions in the chat. Afterwards nothing reads those decisions with
fresh eyes. The working hypothesis is that a reviewer who saw the chat shares its blind
spots: it "knows" what was said, so it does not notice what the written result leaves
out or leaves unclear. Nobody has measured whether a fresh reader finds more, so there is
no evidence yet that a goldfish review is worth its cost.

## Goals

1. Offer a review by fresh reviewers at the end of a grill that passes the Think-first
   test, and let the owner choose its depth each time.
2. Turn the grill's outcome into a design note file that reviewers can read.
3. Start the reviewers under agenting's rules: the vehicle, the model and the effort come
   from agenting, per disposition.
4. Bring findings back: clear fixes go into the note, decisions go back to the owner as a
   grill round, and every verdict is kept in the project's records (D5) for later grills
   to read.
5. Measure whether goldfish review finds more than a reviewer who saw the chat (Phase 2).
   Only if it does, measure which model and effort fit each disposition (Phase 3).
6. Record which version of each outside part (EGM, impeccable, Emil Kowalski's guides)
   was tested, and say when the version in use has changed since it was recorded.

## Non-goals

- No hook starts EGM or a goldfish review on its own. No offer at session start.
- No change to EGM's own files: no fork, no patch.
- No goldfish review of code diffs. Diffs are already covered by the delegation-playbook
  review depth rules, `agenting:reviewer` and the `code-review` skill.
- EGM's skills keep their own use:
  - for the full level, the main chat follows `egm-review` from its `SKILL.md`, and
    `egm-review-loop` only if the full level runs EGM's interactive way (open; see
    *Open questions*);
  - `egm-resolve` is not used at any level: the main chat sorts the findings under D7;
  - `egm-brainstorm`, `egm-draft`, `egm-lite`, `egm-bootstrap` and `egm-drift-report`
    stay manual slash commands.
- The offer is never made in retired projects (see *Terms*).

## Decisions from the grill

| # | Decision | Why |
|---|---|---|
| D1 | The offer comes at the end of a grill, in the grill's last question form (the house rule: one form per round). | The decisions are settled at that moment and the owner is already answering questions. |
| D2 | The offer is made only when agenting's Think-first test passes, judged on what the grill decided (Flow step 2). When it fails (for example a small bug fix), no goldfish question is asked. | It reuses agenting's existing Think-first test, and small grills stay short. |
| D3 | The question offers levels every time: no review, 1 reviewer, 4 reviewers, or the full EGM review. The main chat recommends one from the situation; the owner chooses. | Depth should follow the risk of the decision, not a fixed setting. |
| D4 | When the owner picks any level other than "no review", the main chat writes a design note to `docs/plans/<YYYY-MM-DD>-<topic>.md` in the project, in English, and commits it. It holds the decisions, why each was made, the options turned down, and the open risks. | Goldfish reviewers read only files. A committed note is also a record. |
| D5 | Each note ends with a *Review* section (findings and the owner's verdict on each). Each project keeps a `docs/plans/LESSONS.md` that collects blind spots that repeat. The next grill in that project reads both before its first question. | The notes are learning data for later designs in the same project. Nothing is trained; later sessions read the records. |
| D6 | Reviewer personas are read from the installed EGM plugin, with a version stamp: each test result records the EGM version it was measured on. | One copy of the text serves both the manual `/egm:egm-review` and agenting, and EGM's reviewers already keep the user-level CLAUDE.md out and are read-only. `known_marketplaces.json` sets no auto-update for `egm`. Claude Code's default for third-party marketplaces is assumed to be off, which has not been verified. If so, updates land only when the owner runs them. |
| D7 | The main chat, which remembers the grill, sorts the findings. It fixes clear ones in the note. Findings that need the owner become a new grill round under the house rules. Findings it contests or declines are listed to the owner in the same round, one line each with the reason. | The grill context is still present. EGM's own resolve step asks one question at a time, which breaks the house rule of one form per round. Listing the dismissed findings keeps the note's author from being the only judge of its gaps. |
| D8 | Version record: a `tested-with.json` file in agenting (for EGM) and in taste-detector (for impeccable and Emil's guides). For each part it records the version installed when the file was stamped (and, where known, its commit) and the version last tested, or none yet. `~/.claude/check-setup.py` shows the tested, installed and newest upstream versions. A session-start line appears only when the version installed now differs from the recorded one. taste-detector's line covers impeccable, and agenting's covers EGM once Phase 2 has stamped it. Emil's guides are a copy, so only `check-setup.py` checks them against upstream. EGM is also compared at use time (Flow step 5). | Tells the owner which version was tested before an update is trusted. |
| D9 | Tests come first. Only what the worth-it test needs is built; the daily feature is built only if goldfish review wins. The exception is the version record (D8), which the owner asked for separately. It is useful even if goldfish review is dropped, because impeccable and Emil's guides are in daily use. | "Tests decide" is the owner's rule, and agenting's routing table changes only on measured results. |
| D10 | Win bar: the goldfish arm finds at least 25% more of the planted gaps than the arm that saw the chat, as a relative gain (for example 9 of 12 against 7 of 12 is +29%, a win). Its noise (wrong or useless findings) is at most double. How noise is labelled and how the repeats enter the rule are open (see *Open questions*). | It uses the same number as agenting's cost-saving bar (`min_saving_fraction: 0.25` in [`evals/harness.json`](../../evals/harness.json)), applied to a different measure. Noise may at most double; it may not grow without limit. |
| D11 | Antigravity comes only after the worth-it test passes. | One harness to debug first. |
| D12 | Daily goldfish runs are single Agent starts, one per reviewer. This is not an owner decision; it follows from the facts below. | Only this vehicle gives a reviewer no parent history and still lets it search the repository. |

### Facts that settle the vehicle

These were found while preparing the grill and during this note's review; they are not
choices.

- **A Workflow agent is not fresh.**
  - Claude Code relays the main chat's newest typed message to every Workflow agent. This
    was measured live on 2026-11-20, and the result is recorded in the docstring of
    [`hooks/workflow-relay-repair.py`](../../hooks/workflow-relay-repair.py).
  - That hook then adds the turn's other typed messages.
  - A grill message can hold the owner's whole proposal.
- **A single Agent start gets no parent history.** This is Claude Code's normal subagent
  behaviour (EGM `docs/claude.md`, "Reviewer isolation"). This note's review measured the
  rest on 2026-12-03:
  - the owner's user-level CLAUDE.md did not reach the reviewers;
  - this project's CLAUDE.md did reach them, as a nested-memory attachment, when a
    reviewer read a file inside the project;
  - there is no filesystem isolation: a reviewer can read any file it has access to,
    including `~/.claude/` (EGM `docs/claude.md`: "context and tool isolation, not
    filesystem isolation").

  The agent guard allows the start when the call carries a model, an effort and the
  work-alone sentence.
- **A clean run** sees only the files copied into its folder, so it cannot search a
  repository. Whether it loads the user-level CLAUDE.md has not been checked. Phase 2
  checks it before the test is built.

So daily goldfish runs use single Agent starts (D12). Clean runs fit the eval, where every
file a reviewer may read is known in advance. Phase 2 also runs one task through the daily
path, to check that the two give the same picture.

## Design

### Components

| Piece | Lives in | Owns |
|---|---|---|
| Grill patch kit (outside this repository) | `rules.md`, `rules-agy.md` | When to offer the review (D1 to D3), and reading the lessons at grill start |
| agenting (this repository) | The goldfish procedure (Phase 4), the goldfish routing row (Phase 3), the worth-it eval (Phase 2), `tested-with.json` for EGM, the agent guard | How the reviewers run: vehicle, model and effort |
| EGM (installed plugin) | Personas in `agents/`, standards in `resources/document_standards/` | What each reviewer looks for. Read, never changed |
| Each project | The note, its review reports (proposed: a `.reviews/` folder), `docs/plans/LESSONS.md` | The records |
| taste-detector | Its `tested-with.json` and session-start line | The version record for impeccable and Emil's guides |
| `~/.claude/check-setup.py` | The owner's setup | Upstream checks for all outside parts |

Rule text lives in one place. The patch kit's rule points to agenting's procedure, and
nothing is copied.

### Flow at the end of a grill

1. The grill's frontier is empty and the owner confirms the shared understanding.
2. The main chat applies the Think-first test to what the grill decided. This reinterprets
   the test: it was written for a choice still ahead, so condition 2 ("the files do not
   settle which") is read as "the grill had to settle it". If the test fails, the grill
   ends as before.
3. If it passes, the last grill round carries one more question: the review level, with
   the main chat's recommendation first. Levels:
   - **No review.**
   - **1 reviewer:** `egm:egm-comprehension`, the newcomer who lists what is assumed but
     not written (proposed; see *Open questions*).
   - **4 reviewers at once:**
     - `egm:egm-zoom-out`: scope; is there a simpler way?
     - `egm:egm-comprehension`: the newcomer;
     - `egm:egm-implementation-readiness`: the builder; could someone build it from the
       note alone?
     - `egm:egm-codebase-details`: the code check; does the note match the code?
   - **Full EGM review:** EGM's `egm-review`, run by the main chat from EGM's own
     `SKILL.md`. Every reviewer is started directly by the main chat, never through
     `egm:egm-synthesizer`, and each start carries a model, an effort and the work-alone
     sentence. The stages:

     | Stage | What it checks | Reviewers |
     |---|---|---|
     | 5, zoom-out | Scope and simplicity | zoom-out, inventive catalyst |
     | 6, comprehension | Can a newcomer follow the note alone? | comprehension |
     | 7, critic | Design, structure and writing | design, structural, style |
     | 8, intermediate zoom-out | Scope again, after the edits | zoom-out |
     | 9, implementation readiness | Can the plan be built as written? | implementation readiness, codebase details, style |

     Stage 9 runs only when the note has a "Detailed Implementation Plan" section;
     otherwise EGM runs stages 5 to 8. EGM can run these stages in two ways: interactive
     (a question to the owner after each stage) or uninterrupted (all stages, then one
     consolidated report). Which way the full level uses is open (see *Open questions*).
     Either way, the main chat sorts the findings under D7.
4. For any level other than "no review", the main chat writes the design note (D4) and
   commits it.
5. The main chat follows agenting's goldfish procedure. The procedure is written in
   Phase 4, after Phase 3 has measured the goldfish row, and this Flow is its source:
   - find the EGM install folder from `~/.claude/plugins/installed_plugins.json`
     (`installPath` of `egm@egm`), never by guessing a version folder;
   - compare the installed EGM version with `tested` in agenting's `tested-with.json`;
     when they differ, tell the owner before starting any reviewer;
   - start each reviewer as a single Agent call with:
     - `subagent_type: egm:egm-<role>`;
     - the model and effort of the goldfish row for the session's disposition;
     - the work-alone sentence;
     - absolute paths to the note, the persona file, the role's standard file and any
       context files;
   - write each reviewer's report to `docs/plans/<YYYY-MM-DD>-<topic>.reviews/`
     (proposed; see *Open questions*).

   Each role's standard:

   | Role | Standard |
   |---|---|
   | zoom-out | `zoom-out-standard` |
   | design, structural | `feature-spec-standard` |
   | implementation readiness, codebase details | `implementation-readiness-standard` |
   | comprehension, style, inventive catalyst | none |

   What happens when a start fails is under *Risks and limits*.
6. The main chat sorts the findings (D7), lists the findings it contested or declined to
   the owner, writes the *Review* section, updates `docs/plans/LESSONS.md`, and commits.
7. At the start of the next grill in the same project, the grill reads
   `docs/plans/LESSONS.md` and the *Review* sections of recent notes. How many notes it
   reads is open.

### Version record

`tested-with.json` lists each outside part. An installed part records:
- `installed`: the version installed when the file was stamped, plus `commit` where the
  installer records one (EGM does; impeccable does not);
- `tested`: the version last tested, or `null` when none has been;
- `tested_on`: the date of that test;
- `evidence`: where the test result is.

`installed` is set when the file is first written. Who updates the file after a test is
open (proposed: the test run that used the part sets `tested`, `tested_on` and
`evidence`, and moves `installed` to the version it tested; for impeccable that is
taste-detector's routing eval, `tests/eval/`, and for EGM the Phase 2 test). A vendored
part records the commit of its copy and its upstream.

Example for taste-detector:

```json
{
  "parts": {
    "impeccable": {"kind": "installed", "installed": "4.8.2", "tested": null,
                   "tested_on": null,
                   "evidence": "not tested before 2026-12-03; set by the next tests/eval run"},
    "emil-skills": {"kind": "vendored", "commit": "85e8e2363b713506e1d5b6e07a0eb2da66be1bc3",
                    "upstream": "https://github.com/emilkowalski/skill"}
  }
}
```

Example for agenting, once Phase 2 has stamped it:

```json
{
  "parts": {
    "egm": {"kind": "installed", "installed": "0.2.0",
            "commit": "41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf",
            "tested": "0.2.0", "tested_on": "<date of the Phase 2 report>",
            "evidence": "evals/results/REPORT-<date>-goldfish-worth.md"}
  }
}
```

- `kind: installed`: the session-start check compares the version installed now with
  `installed`, and prints one line when they differ. The line gives `tested`, or says
  "never tested" when `tested` is `null`. Comparing with `installed` rather than
  `tested` is proposed (see *Open questions*): comparing with `tested` would print a line
  in every session until a first test exists.
- `kind: vendored`: the copy in the repository cannot drift, so only `check-setup.py`
  checks upstream (online, on demand).

## Alternatives considered

- **A separate plugin with hooks** (a "goldfish-detector" built like taste-detector,
  nudging when a design document is written). Rejected because:
  - the end of a grill is a settled moment, while a file-write hook fires on drafts;
  - three enabled plugins (agenting, taste-detector and tdd-bdd-harness) already have
    session-start hooks;
  - agenting owns the guard that blocks EGM's reviewer starts.
- **Leave EGM manual.** The grill ends with a one-line suggestion to run
  `/egm:egm-review`, and the guard learns to allow `egm:*` types. Rejected because:
  - the manual flow's choices are EGM's stages, not the levels of D3;
  - it has no routing per disposition and no learning record;
  - a guard exemption would let EGM's reviewers take the main chat's model by accident.

  It stays the fallback if Phase 2 fails.
- **Where the feature lives:** a hook plugin (above), the patch kit alone, the agenting
  skill alone, or a pointer in the skill's Think-first section. Rejected because:
  - the patch kit alone cannot route reviewers;
  - the agenting skill alone is not loaded at the end of every grill;
  - a pointer in the Think-first section adds text to every session that loads the skill.

  The chosen split is under *Components*.
- **When to offer.** Rejected:
  - a 4-or-more-files rule, because a large mechanical rename passes while a small risky
    design fails;
  - asking after every grill, because it adds a question to every small grill.
- **What goldfish read.** Rejected:
  - a note in the temporary scratchpad, because macOS removes files there that are
    untouched for three days, which leaves no record;
  - only a document the owner names, because most grills end with no document.
- **Learning use.** Rejected:
  - eval material only, because it brings no gain in daily work;
  - the *Review* section alone, because a pattern across notes stays invisible until
    someone reads every note. `LESSONS.md` collects those patterns.
- **Persona source.** Rejected:
  - a fixed copy inside agenting, because it gives no update signal without an extra
    check, and the reviewers' isolation settings (`omitClaudeMd`) would have to be
    rebuilt;
  - writing new personas, because it gives up EGM's maintained wording.
- **Review depth.** Rejected: always 1, always 4, or always the full review, because a
  fixed level either overspends on small notes or underspends on risky ones. Choosing per
  run (D3) costs one extra question.
- **Findings.** Rejected:
  - a report only, because the grill context is gone later;
  - EGM's resolve step, because it asks one question at a time, which breaks the house
    rule of one form per round.
- **Vehicle.** Rejected:
  - a Workflow, because it relays the owner's messages, so the reviewer is not fresh;
  - EGM's synthesizer agent starting the reviewers, because its nested starts would carry
    no model or effort and the agent guard would deny them. This is inferred from the
    guard's code, not tested.
- **Build order.** Rejected: everything now with a temporary tier, because the test may
  reject what was built.
- **Win bar.** Rejected:
  - any gain, because it pays for a tiny difference;
  - at least 50% more, because it may reject something useful.
- **Version record.** Rejected:
  - `check-setup.py` only, because it runs only when the owner runs it, not at session
    start;
  - no file, because test results would not say which version they measured.

## Risks and limits

| Risk | Mitigation |
|---|---|
| **Fresh eyes may not help.** | Phase 2 measures it. If goldfish review does not win, nothing after Phase 2 is built and EGM stays a manual tool. |
| **Noise.** Fresh readers may report many low-value findings. | The win bar caps noise at double the in-context arm. How noise is labelled is open. |
| **The eval vehicle differs from the daily one** (clean runs against single Agent starts). | Phase 2 runs one task through the daily path as a fidelity check. |
| **Isolation is partial.** The project's CLAUDE.md reaches a reviewer that reads a project file, and there is no filesystem isolation. | Treat the project's CLAUDE.md as part of a reviewer's context whenever the reviewer reads project files. The user-level file was measured to stay out of single Agent starts; the Phase 2 probe checks the same for clean runs. |
| **"Pass prompts verbatim."** EGM asks callers to pass reviewer prompts verbatim ([`resources/execution_instructions.md`](https://github.com/google/elephant-goldfish-model/blob/41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf/resources/execution_instructions.md)). The model, the effort and the work-alone sentence are additions that agenting's guard requires. | The additions are kept to those three. Whether they change what reviewers find has not been tested. |
| **EGM updates.** | EGM documents that a reviewer that cannot read its persona or standard must report this and stop (`docs/claude.md`, "Invocation and resources"); this has not been observed here. The version record warns after any update. |
| **Grills that load no grill skill** (a plain "grill me" in chat) never see the house rules, so they never make the offer. | A known gap of the patch kit. Phase 4 counts how many of the owner's real grills load the skill, so the owner can judge the reach (proposed). |
| **Notes in public repositories.** Notes, review reports and `LESSONS.md` hold decisions and open risks, and some of the owner's repositories, this one included, are public. | Open (see *Open questions*). Test material built from real grill transcripts lives only in `evals/private/`, which is gitignored. |
| **Cost of a review.** This note's review (`sonnet` at effort `high`) measured about 28k to 54k subagent tokens and 1 to 5 minutes per reviewer (table below): about 30k to 55k tokens for the 1-reviewer level and about 160k for 4 reviewers. | Phase 3 measures cheaper cells for the goldfish row. |
| **Cost and machine load of the eval.** An eval run starts many `claude -p` workers, which the owner's memory guard counts as one heavy job. | Every paid run is shown first with its run count and cost bound, and starts only after the owner says go. |
| **A reviewer start fails or is denied.** | Retry once, then record the reviewer as "not run" (EGM `skills/egm-review/SKILL.md`, "Failed Reviewers"). An empty or malformed report counts as not run. A guard update that starts denying the starts is reported to the owner, never routed around. |
| **EGM is not installed, or `installed_plugins.json` cannot be read.** | The main chat says so and starts no reviewer. |
| **Two sessions in one project write the same files.** | The note's file name carries the date and the topic, and each commit names only the note's own files. |
| **`LESSONS.md` and the review reports grow without limit.** Every grill reads `LESSONS.md`, so a wrong lesson becomes a standing instruction. | Open (see *Open questions*). |
| **The offer gate is misjudged.** The Think-first judgement may misfire in either direction. | Phase 4 adds a check with prompts where the offer must not fire (proposed; see *Open questions*). |

Measured cost of this note's review so far, per reviewer (`sonnet`, effort `high`,
subagent tokens as Claude Code reported them):

| Stage | Reviewer | Tokens | Seconds |
|---|---|---|---|
| 5 | zoom-out | 42k | 82 |
| 5 | inventive catalyst | 29k | 54 |
| 6 | comprehension | 31k | 299 |
| 7 | design | 54k | 138 |
| 7 | structural | 28k | 55 |
| 7 | style | 38k | 92 |

## Open questions

The owner decides each of these. Points marked "from the review" were raised in this
note's EGM review (see *Review*).

| Question | Proposal | Decide before |
|---|---|---|
| Which persona the 1-reviewer level uses | `egm:egm-comprehension` | Phase 2, whose G1 arm uses it |
| How many recent notes the next grill reads | Three | Phase 4 |
| Where review reports are stored | A `.reviews/` folder beside the note | Phase 4 |
| Whether Phase 4 adds an offer-gate check with prompts where the offer must not fire | Yes | Phase 4 |
| Whether the full level runs EGM's interactive or uninterrupted way (from the review) | None yet | Phase 4 |
| Whether the version record also covers Claude Code itself, since EGM's reviewer isolation needs Claude Code 2.1.271 or later (from the review) | None yet | Phase 1 |
| How `LESSONS.md` stays short, and when an entry is removed (from the review) | None yet | Phase 4 |
| Whether notes are committed in public repositories (from the review) | None yet | Phase 4; it also applies to this note's own review files |
| The win-bar details for the pre-registration: how the repeats count, how noise is labelled, whether cost enters the rule, and how big the test is (from the review) | The plan below: 4 notes, 3 planted gaps each, 3 repeats | Phase 2 |
| The rest of the Phase 2 test design: planted-gap kinds, arms, judge passes, fidelity check | As in the plan | Phase 2 |
| What the session-start version line compares against (D8 says "the tested one") | The recorded `installed` value, so the line appears once an update lands, not in every session before a first test | Phase 1 |
| Who updates `tested-with.json` after a test | The test run that used the part (see *Version record*) | Phase 1 |
| How to count grills that load no grill skill | A count from the owner's real session transcripts, counts only, nothing copied | Phase 4 |

One fact also stays open: whether a clean-run child loads the user-level CLAUDE.md. It is
checked at the start of Phase 2, before the test is built.

## Detailed Implementation Plan

Phases 1 and 2 are built now. Phases 3 to 5 are built only if Phase 2 passes, and Phase 4
starts only after Phase 3. Each phase leaves every repository's tests green and is
committed on its own; nothing is pushed without the owner's word.

### Phase 1: version record (the D9 exception: built whatever the test shows)

Files:

| Repository | Path | Change |
|---|---|---|
| taste-detector | `tested-with.json` | New. impeccable: `installed` 4.8.2, `tested` null (`kind: installed`). Emil's guides at commit `85e8e2363b713506e1d5b6e07a0eb2da66be1bc3` (`kind: vendored`). |
| taste-detector | `hooks/session-pointer.sh` | Modify. When the Claude Code copy of impeccable (the `version:` line of `~/.claude/skills/impeccable/SKILL.md`; not `scripts/VERSION`, which holds a different number, 0.1.21) differs from `installed` in `tested-with.json`, add one line: `[taste-detector] impeccable is now <current>, recorded as <installed>, last tested: <tested, or never>. Re-run tests/eval before relying on it.` Silent when equal, when either side is missing, and when the taste gate says declined. |
| taste-detector | `tests/hooks.test.sh` | Modify. Cases: equal (silent), different (one line), missing `tested-with.json` (silent), declined gate (silent). Red-proof each by inverting the comparison. |
| taste-detector | `README.md`, `CHANGELOG.md` | Modify. Describe the file and the line. |
| owner's setup | `~/.claude/check-setup.py` | Modify (not under git: copy to a dated backup first). New section "outside parts": per part, tested / installed / newest upstream. EGM: `gitCommitSha` in `installed_plugins.json` against `git ls-remote https://github.com/google/elephant-goldfish-model HEAD`. impeccable: the `SKILL.md` `version:` line against `npm view impeccable version` (on 2026-12-04: 4.8.2 installed, 4.13.2 on npm). Emil: the vendored commit against `git ls-remote https://github.com/emilkowalski/skill HEAD`. A difference is a WARN; no network is a WARN "upstream unknown". |

Exit: `bash tests/hooks.test.sh` passes in taste-detector, and `python3 ~/.claude/check-setup.py`
shows the new section.

### Phase 2: worth-it test (agenting)

Files:

| Path | Change |
|---|---|
| `evals/results/PREREGISTERED-<date>-goldfish-worth.md` | New, committed before any task exists. Arms, metric, win bar (D10), repeats, sizes, what counts as noise. |
| `evals/probes/goldfish_bench.py` | New. Runs each arm through `claude -p` (as the other probes do), unions the findings of a multi-reviewer arm, and hands them to the judge. |
| `evals/private/tasks/goldfish-01` to `goldfish-04/` | New, gitignored. Per task: `note.md` written from a real past grill transcript; `transcript.md`, the grill transcript the in-context arm gets; `material/`, the repository files the note cites; `truth.json`, three planted gaps; `rubric.md`, the judge's frozen rubric; `task.json`. |
| `features/goldfish-bench.feature`, `tests/test_goldfish_bench.py` | New. Scenarios and stubbed-`claude` tests for arm assembly, union of findings, the win rule and noise counting. Red-proof each test. |
| `evals/results/REPORT-<date>-goldfish-worth.md` | New. Results and the decision. |
| `tested-with.json` | New. EGM: `installed` 0.2.0, commit `41e31c5`; `tested` stamped by the report. |
| `hooks/session-continuity.py`, `features/session-continuity.feature`, `tests/test_session_continuity.py` | Modify. One drift line when the installed EGM differs from `installed` in `tested-with.json`. |

Test design (proposed):

- **Order:** the isolation probe runs first, before the bench is built.
- **Planted gaps:** three per note, each one a reader can find from the note and its cited
  files alone. They are drawn from these kinds:
  - an internal contradiction;
  - a term or step that is used but never defined;
  - a claim the cited code disproves;
  - an omitted decision that leaves a visible hole: something the note relies on but
    never states.
- **Arms:** all on `sonnet-5-5@high` (the verify row's balanced cell), with the same
  personas, standards, model and effort; G4 and C4 differ only in the transcript:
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
- **Fidelity check:** one task, one repeat, through single Agent starts of `egm:*` types
  (the daily path), judged the same way and compared with the clean-run result.
- **Win rule (D10):** G4's pooled share of planted gaps found is at least 1.25 times
  C4's, and G4's noise per note is at most twice C4's. How the repeats are pooled and
  how a C4 noise of 0 is handled are open (see *Open questions*). G1 against G4 is reported, not
  judged: it informs the level recommendation.
- **Isolation probe:** one run checks whether a `claude -p` child in a copy folder
  receives the user-level CLAUDE.md; the result goes in the report.

Exit: the report states pass or fail under the pre-registered rule. On fail, stop here;
`/egm:egm-review` stays available by hand.

### Phase 3: model and effort per disposition (only if Phase 2 passes)

- `evals/rows.json`: new row `goldfish` ("Fresh-eyes review of a design note"), baseline
  `sonnet-5-5@high`, grid from `haiku-5-5@high` and `haiku-5-5@xhigh` through
  `sonnet-5-5@low`, `@medium`, `@high`, `@xhigh` to `opus-5-5@high`.
- New tasks `goldfish-05` onward, a new pre-registration, and a report.
- `skills/agenting/SKILL.md` (routing table row), `skills/agenting/reference/modes.md`
  (cell per disposition and for "critical"), `skills/agenting/reference/evidence.md`
  (numbers). Nothing is assigned to a disposition before it is measured.

### Phase 4: daily use (only after Phase 3)

- Grill patch kit: `rules.md` gains rule 5 (the end-of-grill offer, D1 to D3, pointing to
  agenting's goldfish procedure) and rule 6 (read `LESSONS.md` and recent *Review*
  sections at grill start). Then `python3 apply.py` and `python3 apply.py --check`.
- agenting: `skills/agenting/reference/goldfish.md` (new: the procedure in *Flow at the
  end of a grill*, steps 4 to 6), a pointer in `skills/agenting/SKILL.md`,
  `features/goldfish.feature` with tests, and an offer-gate eval with prompts where the
  offer must fire and must not fire, scored from transcripts (proposed). Also a count,
  from the owner's real session transcripts, of grills that ran without loading a grill
  skill, so the owner can judge the feature's reach (proposed; counts only).
- Projects get `docs/plans/<date>-<topic>.md`, its review reports (proposed: a
  `.reviews/` folder) and `docs/plans/LESSONS.md` on first use.

### Phase 5: Antigravity (only after Phase 4)

`rules-agy.md` twin of rules 5 and 6, the goldfish procedure in the Antigravity port of
agenting, and `agy plugin install https://github.com/google/elephant-goldfish-model`.

## Review

Filled in when the EGM full review that started on 2026-12-03 ends.
