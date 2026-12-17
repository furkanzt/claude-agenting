# Pre-registered: the `balanced` re-check with Opus Low and Medium (written 2026-12-16 15:58 +03, before any run)

## Why

The owner (16 December 2026) sees Opus Medium finish work faster and no dearer than the Sonnet High or Extra-high
cells of the routing table, and suspects a model or harness update since the table was measured (October and
November 2026, Claude Code 2.1.295 to 2.1.325; today 2.1.348). The stored runs partly agree: on synthesize,
Opus Medium took 166 s at $1.35 against Opus Extra-high's 539 s at $2.38; on verify and classify Opus Low cost
about 1.6 and 2 times the Sonnet cell. Stored runs are never compared with new ones here: every row re-runs
today's cell beside the candidates, in the same invocation.

## The owner's answers (16 December 2026, in the chat)

- Time counts in `balanced`: a cell may cost up to 10% more when it is clearly faster, and 10% cheaper is
  enough of a saving (the old bar asked 25%). The cost-only bar stays for `cheapest`; `fast` and "critical"
  are not changed by this re-check.
- "Clearly faster" is at least 25% faster (the owner chose it over 15% and 40%).
- Scope: everything, including two rows that had no instrument: review (new tasks to be built) and UI/UX
  design (the owner judges blind pairs again).
- Spending cap: $250 for the whole re-check, judges included.

## Rows and cells

Today's `balanced` cell is the baseline in every row; it is re-run fresh.

| Row (table) | Instrument | Baseline | Candidates |
|---|---|---|---|
| Mechanical cleanup | evalkit `cleanup` | `sonnet-5-5@low` | `opus-5-5@low`, `opus-5-5@medium` |
| Prose to rules, classify, judge | evalkit `classify` | `sonnet-5-5@medium` | `opus-5-5@low`, `opus-5-5@medium` |
| Adversarial verify | evalkit `adversarial-verify` | `sonnet-5-5@high` | `opus-5-5@low`, `opus-5-5@medium` |
| Review a build | evalkit, a new row `review` (tasks built for this re-check) | `sonnet-5-5@high` | `opus-5-5@low`, `opus-5-5@medium` |
| Architecture decision | evalkit `design-decision` | `sonnet-5-5@xhigh` | `opus-5-5@low`, `opus-5-5@medium` |
| Synthesize | evalkit `synthesize` | `opus-5-5@xhigh` | `opus-5-5@low`, `opus-5-5@medium` |
| Plan a build and write its tests | `probes/code_bench.py` step T | `opus-5-5@high` | `opus-5-5@low`, `opus-5-5@medium` |
| UI/UX design | `probes/ux_blind.py` | `opus-5-5@xhigh` | `opus-5-5@medium` |

Rows whose `balanced` cell is Haiku (list, read and report, don't-guess, bulk coding) are not re-checked:
Opus cannot come within 10% of their cost. Screening tasks and repeats as in `rows.json` (3 repeats a task);
the review row gets at least 3 screening and 2 confirmation tasks, each checked by an independent reviewer
before use (README, "Authoring new tasks").

## The rule (balanced)

1. **Quality, unchanged.** A silent-damage row's candidate passes every screening run and then every run of at
   least two confirmation tasks. A noticed row's (cleanup) fails at most one run more than the baseline and
   passes at least half. Code bench step T: usable suites and "rejects correct code" by the 2026-11-14 coding
   prereg's rule (at most 10%). UI/UX: the owner's blind picks by the 2026-11-13 think-first prereg's rules,
   with the candidate in place of arm F.
2. **Cost and time** are means per run over the row's fresh screening runs (cost: measured `cost_usd`, judge
   cost not counted; time: `duration_ms`). A candidate that meets 1 moves the row when either holds:
   - (a) it costs at least 10% less than the fresh baseline, and is not 25% or more slower; or
   - (b) it costs at most 10% more, is at least 25% faster, and its median time is lower than the
     baseline's on every screening task (a speed gap that holds task by task, not only on average).
3. **Several qualify:** the fastest one moves in; a tie within 5% of time goes to the cheaper.
4. **Nobody qualifies, or the fresh baseline fails its row:** the row keeps its cell and the report says so;
   a failing baseline is reported with the cheapest passing cell, as `decide` does today.
5. **Confirmation runs** are spent only on a candidate that meets 2 on the screening runs.

## Order and stop lines

1. cleanup, classify, adversarial-verify (cheap; they show whether costs shifted at all);
2. review (after its tasks are built and checked);
3. design-decision, synthesize;
4. code bench step T;
5. UI/UX (designer and builder runs, then the owner's 24 blind pairs).

Then confirmation runs for the candidates that met rule 2. Every command takes `--max-usd`, and the whole
re-check stops at $243.50 spent (the cap less a $6 single-run budget and $0.50 margin). A step that cannot
finish under the cap is not started; the report names what was not run.

## Also reported (no decision)

- The fresh baseline against its stored runs, cost and time: a direct check of the "hidden update" idea.
- Model ids observed in every run (alias drift).

## Changes to the table

Only where the rule moves a row. `balanced` column of `skills/agenting/reference/modes.md` and the routing table
of `skills/agenting/SKILL.md`; `rows.json` baselines brought up to date first (dont-guess and
design-decision were stale). Findings to `results/REPORT-2026-12-16-balanced-recheck.md`.

## Deviation: the UI/UX pick rule (17 December 2026, 19:21 +03, the owner, before any pick was read)

- **Old:** the think-first thresholds on block 1 alone (10 and 11 of 12 pairs for `opus-5-5@medium`).
- **New:** `opus-5-5@medium` takes the `balanced` UI/UX row when the owner prefers its page in **at least 10 of
  all 24 pairs** and the checklist condition holds as before (its block-1 mean not below Extra-high's by the 0.05
  margin).
- **Why:** the old thresholds were set for a dearer candidate (Fable 5.2), which had to be clearly better. Here
  the candidate is the cheaper one, so "about as good" is the right question. If the owner truly likes both
  equally, the new rule passes about 85% of the time; at a true preference of 30% it passes about 15%.
- **What was known at the time:** the round's cost and time per arm ($0.66 and 201 s a page against $0.96 and
  338 s). The owner had judged some pairs, still blind; the results file did not exist yet, and neither the
  page-to-arm map nor the checklist scores had been looked at.
- The cost and time part of the rule is unchanged.

## Deviation: two owner exceptions and a check of the cheaper test writer (17 December 2026, the owner, after the screening results, before any run named here)

**Owner exceptions (these do not follow rule 2).** The owner saw the screening results and accepts a higher cost on
two rows. `opus-5-5@medium` takes each row only if it passes every confirmation run (two unseen tasks, three runs
each); one failed run and the row keeps its cell.

- Architecture decision: 21% dearer and 49% faster than `sonnet-5-5@xhigh` on screening, both 3 of 3.
- Review a build: 58% dearer than `sonnet-5-5@high`, which failed 1 of 9 screening runs (0 of 9 for the candidate).

**Plan and tests.** Step T alone names `opus-5-5@low`, but its catch rate was "too few to tell" (2 pairs). Before
the row moves, two more checks on the round's fit suites, for `low`, `medium` and `high`:

1. **Planted bugs (no model call).** Small single-point mutations of the source lines the real change added or
   altered in each task's reference, up to 30 a task, chosen by a fixed seed. Only a mutant that the task's hidden
   tests reject counts. A suite catches a mutant when it does not pass on it. A cell's score is the mean over tasks
   of the mean over its fit suites, on the tasks where the candidate and `high` both have a fit suite.
   **Pass:** the candidate's score is at most 10 points below `high`'s.
2. **Coding.** `haiku-5-5@medium` codes against each fit suite, two runs a suite, at most three tries, as in arm B
   of the coding prereg. **Pass:** the candidate's share of correct runs is at most 5 points below `high`'s, and its
   share of escaped runs (the suite passes, the hidden tests do not) is at most 5 points above.

`low` moves in when it passes both. If it fails one, `medium` is judged the same way (rule 3 picks again among the
rest); if that fails too, `high` stays. Check 2 is expected to be weak on its own: in November Haiku was correct in
96% of runs on these tasks with no tests at all. Check 1 is the one that can tell the writers apart.

## Deviation: `cheapest` and `fast` on two rows (17 December 2026, 20:30 +0300, the owner, after both rows were decided for `balanced`)

- **Old:** this re-check changes the `balanced` column only.
- **New:** `cheapest` and `fast` also take `opus-5-5@medium` on synthesize (today `opus-5-5@high`) and on UI/UX
  design (today `opus-5-5@xhigh`). "critical" stays `opus-5-5@xhigh` on both.
- **Why:** otherwise the two cheaper modes would run a higher effort than `balanced` on these rows.
- **What carries it, and what does not:** `opus-5-5@medium` passed 9 of 9 synthesize runs (3 screening, 6
  confirmation), and the owner preferred its UI page in 13 of 24 blind pairs. `opus-5-5@high` was not run on
  synthesize in this round, so the saving against it was not measured here.
- No other cell of `cheapest` or `fast` changes.
