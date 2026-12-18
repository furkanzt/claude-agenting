# Goldfish review after a grill

- **Date:** 2026-12-03
- **Status:** decisions agreed in grills on 2026-12-03, 2026-12-04 and 2026-12-05. D12
  follows from facts, not from the owner. Under the Elephant-Goldfish Model (EGM) full
  review since 2026-12-03; the results go to the *Review* section at the end of this note.
- **Owner:** the plugin owner. Everything still open, decisions and facts to check, is
  listed under *Open questions*.
- **Links:** files in this repository are linked. EGM's files are linked to its repository
  at the pinned commit on first mention and named after that. Other files on the owner's
  machine (the grill patch kit, taste-detector, `~/.claude/`) are named, not linked.

## Summary

At the end of a grill whose decisions later work will build on, the main chat offers a
"goldfish" review: fresh reviewers that never saw the conversation read a short design
note written from the grill and report what is unclear, missing or wrong. agenting starts
those reviewers, so it chooses how they run and on which model and effort. Before the
daily feature (the offer and the review at the end of a grill that passes the Think-first
test) is built, a test measures whether fresh reviewers find more than a reviewer who saw
the chat. Only a measured win gives the goldfish a place in agenting. The version record
for outside parts, which the first grill added to this note, moves to a separate note that
is not written yet (D13).

Roadmap: Phase 1 moves to the version-record note. Phase 2 runs the worth-it test. Only if
the test is won, or the owner accepts an unclear result: Phase 3 measures the model and
effort per disposition, then Phase 4 builds daily use, and Phase 5 ports it to
Antigravity.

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
  calls "critical" gets a stronger cell (agenting's `skills/agenting/reference/modes.md`).
  When the owner says "modes" for cheapest, fast and balanced, the dispositions are meant.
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
  questions; the *question form* is the AskUserQuestion form that carries a round; the
  *frontier* is the set of decisions whose prerequisites are settled, so they can be asked
  now; the *house rules* are the owner's extra grill rules (one form per round, teach
  before asking, show progress).
- **taste-detector:** the owner's plugin that points a session to outside design guides
  when UI or motion work starts, through session-start hooks.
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
  that project's files (see *Facts that settle the vehicle*). The two orchestration agents
  have wider tools: the synthesizer can start agents and write files, and the bootstrap
  orchestrator can also run Bash and edit files.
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
  - with the work-alone sentence added as well, it was let through (the guard returned no
    denial).

  The real starts of this note's own review were also let through: six `egm:*` reviewer
  types, each start carrying a model, an effort and the work-alone sentence.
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
   The test judges the 4-reviewer level only. The 1-reviewer and full levels are offered
   as the owner's options without their own win test, and G1 against G4 informs the
   recommendation. The reviewer "who saw the chat" is a fresh reviewer given the grill
   transcript; the test cannot show how the main chat checking its own note compares
   (2026-12-05). Only after a win, or when the owner chooses to build on an unclear
   result (D10), measure which model and effort fit each disposition (Phase 3).
6. Moves to the version-record note, not written yet (D13): recording which version of
   each outside part was tested. This note keeps D6.

## Non-goals

- No hook starts EGM or a goldfish review on its own. No offer at session start.
- No change to EGM's own files: no fork, no patch.
- No goldfish review of code diffs. Diffs are already covered by the delegation-playbook
  review depth rules, `agenting:reviewer` and the `code-review` skill.
- EGM's skills keep their own use:
  - for the full level, the main chat follows `egm-review`'s uninterrupted flow from its
    [`skills/egm-review/SKILL.md`](https://github.com/google/elephant-goldfish-model/blob/41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf/skills/egm-review/SKILL.md) (D3);
  - `egm-review-loop` and `egm-resolve` are not used at any level: the main chat sorts
    the findings under D7;
  - `egm-brainstorm`, `egm-draft`, `egm-lite`, `egm-bootstrap` and `egm-drift-report`
    stay manual slash commands.
- The offer is never made in retired projects (see *Terms*).

## Decisions from the grill

| # | Decision | Why |
|---|---|---|
| D1 | The offer comes at the end of a grill, as the grill's last question form, after the owner confirms the shared understanding (the house rule: one form per round). | The decisions are settled at that moment and the owner is already answering questions. |
| D2 | The offer is made only when agenting's Think-first test passes, judged on what the grill decided (Flow step 2). When it fails (for example a small bug fix), no goldfish question is asked. | It reuses agenting's existing Think-first test, and small grills stay short. |
| D3 | The question offers levels every time: no review, 1 reviewer, 4 reviewers, or the full EGM review. The main chat recommends one from the situation; the owner chooses. The full level runs EGM's uninterrupted way: stages 5, 6, 7 and 9 back to back (Stage 8 is left out, Flow step 3), one consolidated report, and one stop for the owner, after the stages; the main chat answers EGM's intake questions itself (Flow step 3) (2026-12-04). Phase 2's win bar judges the 4-reviewer level only; the other levels are offered without their own win test. | Depth should follow the risk of the decision, not a fixed setting. One stop fits the house rule of one form per round; the interactive way stays available by hand as `/egm:egm-review`. |
| D4 | When the owner picks any level other than "no review", the main chat writes a design note to `docs/plans/<YYYY-MM-DD>-<topic>.md` in the project, in English, and commits it. It holds the decisions, why each was made, the options turned down, and the open risks, and it ends with a *Detailed Implementation Plan* in EGM's format: every file to create or change, why, and how to verify the result (the plan part of EGM's design-doc template, read from the installed EGM, D18). Before a note's first commit in a repository, the main chat checks whether the repository is public (`gh repo view --json visibility`); when it is public, or the check fails, it asks the owner first. It never commits other staged work with the note (2026-12-04). | Goldfish reviewers read only files. A committed note is also a record. Some of the owner's repositories are public, and a push sends every commit at once. |
| D5 | Each note ends with a *Review* section (findings and the owner's verdict on each). Each project keeps a `docs/plans/LESSONS.md` that collects blind spots that repeat. The next grill in that project reads both before its first question: the *Review* sections of the three newest notes, and the lines of `LESSONS.md` whose tag matches its topic, or the whole file while it is short. Size rule for `LESSONS.md` (2026-12-04): one line per lesson, with a topic tag, the date last seen, how many notes raised it and the note it came from; at most about 30 lines; a lesson that none of the last 10 notes raised moves under an "Archive" heading that grills do not read. New or changed lessons are listed to the owner in the D7 round, one line each, and the owner can strike any. A *Review* section holds one line per finding: the finding and its verdict. | The notes are learning data for later designs in the same project. Nothing is trained; later sessions read the records. Without a size rule the file only grows, and a wrong lesson stays a standing instruction. |
| D6 | Reviewer personas are read from the installed EGM plugin, with a version stamp: each test result and each review report records the EGM version and commit it ran on. | One copy of the text serves both the manual `/egm:egm-review` and agenting, and EGM's reviewers already keep the user-level CLAUDE.md out and are read-only. Whether EGM can update without the owner is a fact still to check (*Open questions*). |
| D7 | The main chat, which remembers the grill, sorts the findings. It fixes clear ones in the note. When the fixes and the owner's answers change the note enough, it runs one zoom-out re-scope (Flow step 6). Findings that need the owner become a new grill round under the house rules. Findings it contests or declines are listed to the owner in the same round, one line each with the reason. | The grill context is still present. EGM's own resolve step asks one question at a time, which breaks the house rule of one form per round. Listing the dismissed findings keeps the note's author from being the only judge of its gaps. The re-scope (Flow step 6, 2026-12-05) runs without asking because the changes it checks already exist; at most once, so it cannot become rounds. |
| D8 | Moves (2026-12-04) to a separate note, not written yet (D13): the version record for outside parts (EGM, impeccable, Emil Kowalski's guides). This note keeps D6. | The owner chose to split it out after the review's zoom-out reviewer found that it does not serve the goldfish question. |
| D9 | Tests come first. Only what the worth-it test needs is built; the daily feature is built only if goldfish review wins, or if the owner chooses to build on an unclear result (D10). The version record, the one exception before, moves to a separate note (D13). | "Tests decide" is the owner's rule, and agenting's routing table changes only on measured results. |
| D10 | Win bar: the goldfish arm (G4) finds at least 25% more of the planted gaps than the arm that saw the chat (C4), as a relative gain, and at least 3 more; and G4's noise is at most double C4's. A pilot runs first. The result is win, unclear or no win; on unclear, the owner decides from the report whether to build. The rules are under *D10 in detail*, below this table (2026-12-04, 2026-12-05). | The 25% is the same number as agenting's cost-saving bar (`min_saving_fraction: 0.25` in [`evals/harness.json`](../../evals/harness.json)), applied to a different measure. Noise may at most double; it may not grow without limit. The minimum of 3 stops a lead of 1 or 2 from counting as a win when C4 finds few gaps; such a lead may be luck, so the owner judges it instead of the rule throwing it away. |
| D11 | Antigravity comes only after the worth-it test is won, or the owner accepts an unclear result (D10). | One harness to debug first. |
| D12 | Daily goldfish runs are single Agent starts, one per reviewer. This is not an owner decision; it follows from the facts below. | Of the three vehicles checked (Workflow, single Agent start, clean run), only this one gives a reviewer no parent history and still lets it search the repository. The teammate vehicle is rejected under *Alternatives*. |
| D13 | The version record moves to a separate note in agenting's `docs/plans/`, not written yet (the main chat proposes writing it after this review ends): the old D8, the *Version record* section (removed here), Phase 1, its two Phase 2 rows, the warning before reviewers start when EGM changed, and the question whether Claude Code is recorded too (2026-12-04). The text agreed before the move is in commit `e48dff5` of this repository. | It does not serve the goldfish question (raised by this note's zoom-out reviewer), and one note should own one file format. |
| D14 | Each review's raw reviewer reports are kept in a `<note file name>.reviews/` folder beside the note, committed under D4's public-repository check (2026-12-04). This note's own review files are not covered: the owner chose to keep them out of git (`.gitignore`, 2026-12-04). | They are the only check on the main chat judging its own note, and data for later tests. |
| D15 | The 1-reviewer level, and the test's G1 arm, use `egm:egm-comprehension` (2026-12-04). | It looks for what is assumed but not written, the gap the Problem names. 12 of its 16 findings were Blocker or Major, the most of any single reviewer in the first pass of this note's review, counted from its Stage 6 report (kept out of git, D14). One note only. |
| D16 | Phase 4 adds an offer test: example grills where the offer must fire and where it must not, scored from transcripts (2026-12-04). | The offer is the feature's only entry point, so a quiet misfire would hide the feature. |
| D17 | The Phase 2 test design stands as written under *Phase 2*: the isolation probe first, the planted-gap kinds, the arms, the judge, and a fidelity check on one note (2026-12-04). | Confirmed by the owner in the second grill. |
| D18 | The note's plan part follows EGM's format, so the 4-reviewer level keeps its four reviewers: zoom-out and comprehension read the whole note, and implementation readiness and codebase details read only the plan part, with `implementation-readiness-standard`, as EGM's Stage 9 does. The main chat writes the note itself and borrows only the format. When the grill has not settled which files change, it asks in its normal rounds, before the owner confirms the shared understanding. The test's notes get plan parts too (2026-12-05). | The builder and code-check reviewers are made to check a build plan; without one they would flag its absence on every note. EGM's own drafting step (`egm-draft`) stops for approval after each section, which breaks the house rule of one form per round. |

**D10 in detail.**
- **Size:** 6 notes with 4 planted gaps each, 24 gaps.
- **Found:** a gap counts as found by an arm when that arm finds it in at least 2 of its 3
  repeats.
- **Win:** G4 finds at least 25% more planted gaps than C4, and at least 3 more, and its
  noise is within the bound below. Examples: 16 of 24 against 12 of 24 is +33% and 4
  more, a win; 5 against 4 is +25% but only 1 more, not a win.
- **Unclear:** G4 finds more planted gaps than C4 but misses the win bar, and its noise is
  within the bound. Examples: 14 against 12 (+17%); 5 against 4. The report shows the
  lead and the cost, and the owner decides whether to build. No extra runs.
- **No win:** G4 finds no more planted gaps than C4, or its noise is above the bound.
- **Pilot:** before the full test, one note runs once per arm (8 runs), to check that the
  planted gaps are neither too easy nor too hard. Gaps may be adjusted after it, so its
  results do not count toward the result.
- **Labels:** the pinned judge labels each finding *planted* (it names a planted gap),
  *other valid* (true, but not planted) or *noise* (wrong or out of scope). A valid
  finding that was not planted is not noise.
- **Blinding:** before judging, quotes of the transcript are removed from C4's findings,
  and the judge does not know which arm wrote a finding. How the judge's two passes are
  reconciled is fixed in the pre-registration.
- **Noise:** an arm's noise per note is its average over all notes and repeats. G4's may
  be at most twice C4's, where C4's counts as at least 1, so an in-context noise of 0
  allows up to 2.
- **Cost:** cost per arm is measured and reported next to the result. It is not part of
  the rule; the owner judges it before Phase 3.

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

  The agent guard let these starts through when each carried a model, an effort and the
  work-alone sentence (see *Background*).
- **A clean run** sees only the files copied into its folder, so it cannot search a
  repository. Whether it loads the user-level CLAUDE.md has not been checked. Phase 2
  checks it before the test is built.

So daily goldfish runs use single Agent starts (D12). Clean runs fit the eval, where every
file a reviewer may read is known in advance. Phase 2 also runs one task through the daily
path, to check that the two give the same planted-gap share, within a margin fixed in the
pre-registration.

## Design

### Components

| Piece | Lives in | Owns |
|---|---|---|
| Grill patch kit (outside this repository) | `rules.md`, `rules-agy.md` | When to offer the review (D1 to D3), and reading the lessons at grill start |
| agenting (this repository) | The goldfish procedure (Phase 4), the goldfish routing row (Phase 3), the worth-it eval (Phase 2), the agent guard | How the reviewers run: vehicle, model and effort |
| EGM (installed plugin) | Personas in `agents/`, standards in `resources/document_standards/` | What each reviewer looks for. Read, never changed |
| Each project | The note, its review reports in a `<note file name>.reviews/` folder (D14), `docs/plans/LESSONS.md` (D5) | The records |

Rule text lives in one place. The patch kit's rule points to agenting's procedure, and
nothing is copied.

### Flow at the end of a grill

1. The grill's frontier is empty and the owner confirms the shared understanding.
2. The main chat applies the Think-first test to what the grill decided. This reinterprets
   the test: it was written for a choice still ahead, so condition 2 ("the files do not
   settle which") is read as "the grill had to settle it". If the test fails, the grill
   ends as before.
3. If it passes, the grill's last form asks one question on its own, because it depends on
   the confirmation (house rule 1): the review level, with the main chat's recommendation
   first. Levels:
   - **No review.**
   - **1 reviewer:** `egm:egm-comprehension`, the newcomer who lists what is assumed but
     not written (D15).
   - **4 reviewers at once:**
     - `egm:egm-zoom-out`: scope; is there a simpler way?
     - `egm:egm-comprehension`: the newcomer;
     - `egm:egm-implementation-readiness`: the builder; could someone build it from the
       plan part alone?
     - `egm:egm-codebase-details`: the code check; does the plan part match the code?

     The builder and the code check read only the plan part (D18).
   - **Full EGM review:** EGM's `egm-review`, run by the main chat from EGM's own
     `SKILL.md`, the uninterrupted way (D3). Every reviewer is started directly by the
     main chat, never through `egm:egm-synthesizer`, and each start carries a model, an
     effort and the work-alone sentence. The stages:

     | Stage | What it checks | Reviewers |
     |---|---|---|
     | 5, zoom-out | Scope and simplicity | zoom-out, inventive catalyst |
     | 6, comprehension | Can a newcomer follow the note alone? | comprehension |
     | 7, critic | Design, structure and writing | design, structural, style |
     | 8, intermediate zoom-out | Scope again, "auditing Comprehension/Critic additions" (EGM's words). Left out at this level (below) | zoom-out |
     | 9, implementation readiness | Can the plan be built as written? | implementation readiness, codebase details, style |

     EGM looks for a plan heading (`## Detailed Implementation Plan` or one of three
     synonyms). When it finds one, Stage 9 reviews the plan; when it finds none, it offers
     to run stages 5 to 8 only. In the uninterrupted way, EGM's `SKILL.md` runs the stages
     back to back "without interactive checkpoint pauses", writes each stage's report, and
     then writes one `consolidated_review_report.md` with the findings ranked and a
     traceability matrix. Stages 7 and 9 run as a single pass, not in rounds until clean.
     Nothing edits the note between stages in this way: EGM shows its resolve step only
     "unless `uninterrupted`", so fixes wait for the end (D7). Stage 8 would therefore
     repeat Stage 5: the same reviewer type, persona, standard, note and context files,
     plus only the path to Stage 5's report; it is not given the reports of stages 6 and
     7. So the main chat leaves Stage 8 out. The owner's rule (2026-12-05): the same type
     of reviewer runs again only when the note changed enough since it last ran, meaning a
     decision, goal, non-goal or phase was added, removed or changed in meaning; fixes to
     wording, numbers or clarity are not enough. A re-scope after the owner's answers can
     still run (step 6). The main chat then sorts the findings under D7, in one grill
     round.

     EGM's intake can ask the owner before the stages start. The main chat answers each
     of these questions itself, so the owner sees one stop, after the stages:
     - the review way and the context files: it passes `uninterrupted` and the context
       files;
     - links that point outside the working folder or to a web page: it follows EGM's own
       rule for unattended runs and leaves them out, and it adds the files outside the
       working folder that the note relies on to the context files itself;
     - no plan heading: it runs stages 5 to 7;
     - several headings that could be the plan: it takes the first candidate.
4. For any level other than "no review", the main chat writes the design note, including
   its plan part (D18), and commits it under D4, including its public-repository check.
5. The main chat follows agenting's goldfish procedure. The procedure is written in
   Phase 4, after Phase 3 has measured the goldfish row, and this Flow is its source:
   - find the EGM install folder from `~/.claude/plugins/installed_plugins.json`
     (`installPath` of `egm@egm`), never by guessing a version folder;
   - read the installed EGM version and commit from the same entry, for the reports (D6);
   - start each reviewer as a single Agent call with:
     - `subagent_type: egm:egm-<role>`;
     - the model and effort of the goldfish row for the session's disposition;
     - the work-alone sentence;
     - absolute paths to the note, the persona file, the role's standard file and any
       context files (comprehension gets no context files, as in EGM's Stage 6);
   - write each reviewer's report, headed with the EGM version and commit, to
     `docs/plans/<YYYY-MM-DD>-<topic>.reviews/`, the `<note file name>.reviews/` folder of
     D14.

   Each role's standard:

   | Role | Standard |
   |---|---|
   | zoom-out | `zoom-out-standard` |
   | design, structural | `feature-spec-standard` |
   | implementation readiness, codebase details | `implementation-readiness-standard` |
   | comprehension, style, inventive catalyst | none |

   What happens when a start fails is under *Risks and limits*.
6. The main chat sorts the findings (D7), lists the findings it contested or declined to
   the owner, and applies the fixes and the owner's answers. If that changed the note
   enough (the rule in step 3) and the level included the zoom-out reviewer (4 reviewers
   or full), the main chat runs one zoom-out reviewer on the changed note without asking,
   giving it the earlier zoom-out report, and sorts its findings the same way. This
   re-scope runs at most once per review. Then the main chat writes the *Review* section,
   updates `docs/plans/LESSONS.md` under its size rule (D5), lists the new or changed
   lessons to the owner in the same round, and commits under D4's public-repository check.
7. At the start of the next grill in the same project, the grill reads the matching lines
   of `docs/plans/LESSONS.md` and the *Review* sections of the three newest notes (D5).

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
  - writing new personas, because it gives up EGM's maintained wording;
  - `agenting:reviewer` as the single fresh reader, because it is a code reviewer pinned to
    `opus` at `xhigh`, and its file does not keep CLAUDE.md files out.
- **Review depth.** Rejected:
  - always 1, always 4, or always the full review, because a fixed level either
    overspends on small notes or underspends on risky ones. Choosing per run (D3) costs
    one extra question;
  - one measured level only, offered as yes or no (raised by the review), because a single
    level cannot follow the risk of the decision: it overspends on small notes or
    underspends on risky ones;
  - the full level in EGM's interactive way, because it stops for the owner after every
    stage: this note's own review stopped after each of Stages 5, 6 and 7 before its
    second critic round. `/egm:egm-review` keeps that way available by hand.
- **Findings.** Rejected:
  - a report only, because the grill context is gone later;
  - EGM's resolve step, because it asks one question at a time, which breaks the house
    rule of one form per round.
- **Vehicle.** Rejected:
  - a Workflow, because it relays the owner's messages, so the reviewer is not fresh;
  - EGM's synthesizer agent starting the reviewers, because its nested starts would carry
    no model or effort and the agent guard would deny them. This is inferred from the
    guard's code, not tested;
  - a teammate, because teammates suit long-running workers that talk to each other, and a
    teammate takes its effort only from its agent file, and EGM's reviewer files set
    none.
- **Build order.** Rejected: everything now with a temporary tier, because the test may
  reject what was built.
- **Win bar.** Rejected:
  - any gain, because it pays for a tiny difference;
  - at least 50% more, because it may reject something useful.
- **Version record.** Moves, with its alternatives, to the version-record note (D13).
- **Settled in the second grill (2026-12-04).** Rejected:
  - for the test size, keeping 4 notes with 3 gaps each, because a win of about 2 gaps
    could be luck (a judgement: run-to-run variation was not measured); and a cost limit
    inside the pass rule, because which arm uses more tokens is not yet known, and the
    owner judges cost before Phase 3;
  - for notes in public repositories, never committing them, because they would have no
    history and could be lost; and always committing, because a push sends every commit
    at once;
  - for `LESSONS.md`, waiting until real notes show repeating blind spots, and keeping it
    with no size rule, because the file would only grow;
  - for the raw reports, keeping them uncommitted or not keeping them, because then nobody
    can check later what the main chat dismissed;
  - for the 1-reviewer level, `egm:egm-zoom-out` and `egm:egm-design`, because they look
    less for what the note leaves unsaid;
  - for the fidelity check, none, because the test could then not say whether it predicts
    daily use; and one on every note, because one note is enough to catch a large
    difference;
  - for the offer, no test, because a quiet misfire would hide the feature.
- **Settled in the third grill (2026-12-05).** Rejected:
  - for the 4-reviewer level, swapping the builder for the design reviewer, because then
    EGM's plan check is never used; and EGM's whole design-doc template, because its extra
    sections (user journeys, non-functional requirements) make every note longer;
  - for a small lead, a rule with no minimum, because the daily feature could be built on
    luck; and running the test again on an unclear result, because the owner prefers to
    judge the lead and its cost from the report;
  - for the full level, EGM's Stage 8, because in the uninterrupted way it would read the
    same note as Stage 5, with the same reviewer and inputs (Flow step 3);
  - for the comparison, a self-check arm (a resumed copy of each past grill chat reviews
    its own note), because each run reloads a whole long chat, it is the most expensive
    arm, and running it unattended is untested.

## Risks and limits

| Risk | Mitigation |
|---|---|
| **Fresh eyes may not help.** | Phase 2 measures it. On no win, nothing after Phase 2 is built and EGM stays a manual tool. On an unclear result, the owner decides (D10). |
| **Noise.** Fresh readers may report many low-value findings. | The win bar caps noise at double the in-context arm, with a floor of 1. The pinned judge labels noise without knowing the arm, and a valid finding that was not planted is not noise (*D10 in detail*). |
| **The eval vehicle differs from the daily one** (clean runs against single Agent starts). | Phase 2 runs one task through the daily path as a fidelity check. |
| **Isolation is partial.** The project's CLAUDE.md reaches a reviewer that reads a project file, and there is no filesystem isolation. | Treat the project's CLAUDE.md as part of a reviewer's context whenever the reviewer reads project files. The user-level file was measured to stay out of single Agent starts; the Phase 2 probe checks the same for clean runs. |
| **"Pass prompts verbatim."** EGM asks callers to pass reviewer prompts verbatim ([`resources/execution_instructions.md`](https://github.com/google/elephant-goldfish-model/blob/41e31c5b748f8cfabd3a4c8030c2a5c6b8dbffaf/resources/execution_instructions.md)). The model, the effort and the work-alone sentence are additions that agenting's guard requires. | The additions are kept to those three. Whether they change what reviewers find has not been tested. |
| **EGM updates.** | Not mitigated yet: until the version-record note (D13) is built, nothing warns before a run. Each report's stamp shows afterwards which version ran (D6). EGM documents that a reviewer that cannot read its persona or standard must report this and stop (`docs/claude.md`, "Invocation and resources"); this has not been observed here. |
| **Grills that load no grill skill** (a plain "grill me" in chat) never see the house rules, so they never make the offer. | Evidence, not a mitigation: counted on 2026-12-04 over all top-level session transcripts on this Mac, counts only. In 76 sessions a typed prompt mentions "grill", and 75 of those sessions loaded a grill skill. The match is on text, so a prompt that mentions a grill without asking for one also counts. The gap is small, so Phase 4 does not count it again. |
| **Notes in public repositories.** Notes, review reports and `LESSONS.md` hold decisions and open risks, and some of the owner's repositories, this one included, are public. | D4: before a note's first commit the main chat checks the repository's visibility, and asks the owner when it is public or the check fails. Test material built from real grill transcripts lives only in `evals/private/`, which is gitignored. |
| **Cost of a review.** This note's review (`sonnet` at effort `high`) measured 28k to 73k subagent tokens and 54 seconds to 5 minutes per reviewer (*Measured cost per reviewer*, below). Estimates per level: about 31k tokens for 1 reviewer (comprehension, measured); about 155k for 4 reviewers (73k measured for zoom-out and comprehension, plus 41k each for the two that have not run, the mean of the nine measured runs); about 340k to 370k for the full level (stages 5 to 7 measured at 222k to 252k, Stage 9 estimated at about 120k; Stage 8 is left out, Flow step 3). A re-scope adds about 55k when it runs (Flow step 6; measured once, on this note). The main chat's own tokens are not measured. | Phase 3 measures cheaper cells for the goldfish row. |
| **Cost and machine load of the eval.** An eval run starts many `claude -p` workers, which the owner's memory guard counts as one heavy job. At the harness runner's cap of $6 per run (`max_budget_usd_per_run` in [`evals/harness.json`](../../evals/harness.json)), 144 subject runs cost at most $864, plus judge runs: a ceiling, not an estimate. | Every paid run is shown first with its run count and cost bound, and starts only after the owner says go. |
| **Reviewers can read other files in the repository** (earlier reviews, `LESSONS.md`, other notes), so a reviewer may see verdicts on other notes. | Daily use runs one pass per note, so no reviewer sees an earlier review of the same note. Other files are not shielded: not mitigated yet. The Phase 2 fidelity check runs from a copy folder, away from `evals/private/`. |
| **Read cost at grill start.** Every grill in a project with notes reads up to about 30 lines of `LESSONS.md` and three *Review* sections. | D5 keeps both short: the size rule, and one line per finding in *Review*. The cost is not measured. |
| **A reviewer start fails or is denied.** | Retry once, then record the reviewer as "not run" (EGM `skills/egm-review/SKILL.md`, "Failed Reviewers"). An empty or malformed report counts as not run. A guard update that starts denying the starts is reported to the owner, never routed around. |
| **EGM is not installed, or `installed_plugins.json` cannot be read.** | The main chat says so and starts no reviewer. |
| **Two sessions in one project write the same files.** | The note's file name carries the date and the topic, and each commit names only the note's own files. |
| **`LESSONS.md` and the review reports grow without limit.** Every grill reads `LESSONS.md`, so a wrong lesson becomes a standing instruction. | D5's size rule caps `LESSONS.md` at about 30 tagged lines and moves stale lessons to an archive that grills do not read. Review reports stay with their note (D14), and no grill reads them. |
| **The offer gate is misjudged.** The Think-first judgement may misfire in either direction. | Phase 4 adds an offer test with example grills where the offer must fire and where it must not (D16). |

### Measured cost per reviewer

This note's review, `sonnet` at effort `high`, subagent tokens as Claude Code reported
them:

| Stage | Reviewer | Tokens | Seconds |
|---|---|---|---|
| 5 | zoom-out | 42k | 82 |
| 5 | inventive catalyst | 29k | 54 |
| 6 | comprehension | 31k | 299 |
| 7, round 1 | design | 54k | 138 |
| 7, round 1 | structural | 28k | 55 |
| 7, round 1 | style | 38k | 92 |
| 7, round 2 | design | 73k | 146 |
| 7, round 2 | structural | 39k | 72 |
| 7, round 2 | style | 38k | 76 |
| Re-scope (Flow step 6) | zoom-out | 55k | 98 |

## Open questions

No owner decision is open; the third grill (2026-12-05) settled the last four.

Facts to check:

| Fact | How it is checked | Before |
|---|---|---|
| Whether a clean-run child loads the user-level CLAUDE.md | The isolation probe | Phase 2's tasks are built |
| Whether six past grills settled which files change, so the test notes' plan parts come from transcripts | Count them in the session transcripts | Phase 2's tasks are written |
| Whether the three prompt additions (model, effort, work-alone sentence) change what reviewers find | Partly by the Phase 2 fidelity check | Phase 4 |
| Whether Claude Code updates a third-party plugin such as EGM on its own; `known_marketplaces.json` sets no auto-update for `egm`, and the default is not verified | Claude Code's documentation and settings | The version-record note |

## Detailed Implementation Plan

Phase 2 is built now; Phase 1 moves to the version-record note (D13). Phases 3 to 5 are
built only after a win in Phase 2 or the owner's go on an unclear result, and Phase 4
starts only after Phase 3. Each phase leaves every repository's tests green and is
committed on its own; a behaviour change ships in one commit with its scenario, its test
and the regenerated coverage matrix (this repository's CLAUDE.md). Nothing is pushed
without the owner's word.

### Phase 1: version record (moves to the version-record note, D13)

The text agreed for this phase before the move is in commit `e48dff5` of this repository.

### Phase 2: worth-it test (agenting)

Files:

| Path | Change |
|---|---|
| `evals/results/PREREGISTERED-<date>-goldfish-worth.md` | New, committed before any task exists. Arms, metric, win bar (D10), repeats, sizes, what counts as noise, how the judge's two passes are reconciled, and the fidelity-check margin. |
| `evals/private/tasks/goldfish-*/` | New, gitignored. Ordinary evalkit tasks, judge-graded, one per note, reviewer and arm (6 × 4 × 2 = 48), run on one cell. Per task: `prompt.md`; `material/` with the note, the persona and standard copied from the installed EGM, and, for C4, the grill transcript; `truth.json`, the note's four planted gaps; `rubric.md`, the judge's frozen rubric; `task.json`. Each note is written from a real past grill whose transcript settled which files change, so its plan part (D18) comes from the transcript, not invented. |
| `evals/probes/goldfish_analysis.py` | New. Applies the pre-registered rules to the stored runs and scores, as `evals/probes/think_first_analysis.py` does: the union of a 4-reviewer arm, the 2-of-3 rule, the win rule and noise. No model call. Whether evalkit can run the tasks as they are is checked first; if it cannot, the pre-registration says why, and a bench script is written instead. |
| `features/goldfish-analysis.feature`, `tests/test_goldfish_analysis.py` | New. Scenarios and tests on stored-run fixtures for the union, the 2-of-3 rule, the win rule and noise counting. Red-proof each test. |
| `evals/results/REPORT-<date>-goldfish-worth.md` | New. Results, the cost per arm, the EGM version and commit the runs used (D6), and the decision. |

The two version-record rows that stood in this table (agenting's `tested-with.json` and its
session-start line) move to the version-record note (D13).

Test design (D17):

- **Order:** the isolation probe runs first, before the tasks are built.
- **Planted gaps:** four per note, each one a reader can find from the note and its cited
  files alone, in the decisions part or the plan part. So the test measures whether
  having the chat hides gaps that the note itself shows, which is the hypothesis in
  *Problem*. They are drawn from these kinds:
  - an internal contradiction;
  - a term or step that is used but never defined;
  - a claim the cited code disproves;
  - an omitted decision that leaves a visible hole: something the note relies on but
    never states.
- **Arms:** all on `sonnet-5-5@high` (the verify row's balanced cell), with the same
  personas, standards, model and effort; G4 and C4 differ only in the transcript:
  - G4: the four reviewer personas, note and material only; comprehension gets the note
    only, as in daily use, and the builder and the code check read only the plan part
    (D18);
  - C4: the same four personas, plus the grill transcript;
  - G1: read off G4's comprehension runs, with no runs of its own.
- **Judge:** the pinned judge cell in [`evals/harness.json`](../../evals/harness.json),
  two passes, with the labels and the blinding of *D10 in detail*.
- **Size:** 6 notes × 3 repeats × 8 reviewer runs (G4 and C4) = 144 subject runs, plus
  the pilot (8 runs, not counted), the fidelity check and the judge runs. `evalkit.py
  plan` gives the run count and a cost bound before anything runs.
- **Fidelity check:** one task, one repeat, through single Agent starts of `egm:*` types
  (the daily path), judged the same way and compared with the clean-run result. It passes
  when the planted-gap share agrees within a margin fixed in the pre-registration. It
  runs from a session whose working folder is a copy holding only that task's note and
  material, never inside this repository, where `evals/private/` holds the answers.
- **Pilot and win rule:** as in *D10 in detail*. G1 against G4 is reported, not judged: it
  informs the level recommendation.
- **Isolation probe:** one run checks whether a `claude -p` child in a copy folder
  receives the user-level CLAUDE.md; the result goes in the report.

Exit: the report states win, unclear or no win under the pre-registered rule. On no win,
stop here; `/egm:egm-review` stays available by hand. On unclear, the owner decides
whether Phase 3 starts.

### Phase 3: model and effort per disposition (after a win, or the owner's go)

- `evals/rows.json`: new row `goldfish` ("Fresh-eyes review of a design note"), baseline
  `sonnet-5-5@high`, measured against cheaper and stronger cells from Haiku to Opus; the
  grid is fixed in Phase 3's pre-registration.
- New tasks on further notes, a new pre-registration, and a report.
- `skills/agenting/SKILL.md` (routing table row), `skills/agenting/reference/modes.md`
  (cell per disposition and for "critical"), `skills/agenting/reference/evidence.md`
  (numbers). Nothing is assigned to a disposition before it is measured.

### Phase 4: daily use (only after Phase 3)

- Grill patch kit: `rules.md` gains rule 5 (the end-of-grill offer, D1 to D3, and the
  plan-part questions of D18, pointing to agenting's goldfish procedure) and rule 6 (at
  grill start, read the matching lines of `LESSONS.md` and the *Review* sections of the
  three newest notes, D5). Then `python3 apply.py` and `python3 apply.py --check`.
- agenting: `skills/agenting/reference/goldfish.md` (new: the procedure in *Flow at the
  end of a grill*, steps 4 to 6, with D4's public-repository check and the intake answers
  of Flow step 3), a pointer in `skills/agenting/SKILL.md`, `features/goldfish.feature`
  with tests, and the offer test (D16): example grills where the offer must fire and where
  it must not, scored from transcripts.
- Projects get `docs/plans/<date>-<topic>.md`, its review reports in a
  `<note file name>.reviews/` folder (D14) and `docs/plans/LESSONS.md` (D5) on first use.

### Phase 5: Antigravity (only after Phase 4)

`rules-agy.md` twin of rules 5 and 6, the goldfish procedure in the Antigravity port of
agenting, and `agy plugin install https://github.com/google/elephant-goldfish-model`.

## Review

Filled in when the EGM full review that started on 2026-12-03 ends.
