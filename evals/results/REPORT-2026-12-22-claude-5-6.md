# Opus 5.6 and Sonnet 5.6 on the routing table (22 December 2026)

**State: interim.** The round is still running. Three rows moved; the rest of this file is what is known so far. Rules, written
before the runs they decide, with every deviation dated: [PREREGISTERED-2026-12-22-claude-5-6.md](PREREGISTERED-2026-12-22-claude-5-6.md).
Claude Code 2.1.354, list prices (Opus 5.6 $4/$20, Sonnet 5.6 $2/$10 per MTok), one run at a time per process.

## What moved

| Row | From | To | Why |
|---|---|---|---|
| Adversarial verify | Sonnet `high` | Sonnet `medium` | 45 of 45 runs passed; $0.089 against $0.110 and 18 s against 25 s |
| Synthesize | Opus `medium` | Sonnet `medium` | 8 of 9 runs against 7 of 9; $0.54 against $1.05 and 68 s against 77 s on the screening task |
| Review a build | Opus `medium` | Sonnet `low` for a small change, `high` for a large one | below |

`fast` moves with `balanced` on the three rows. For review that goes beyond the pre-registration, which let `fast` change only
where it named the replaced cell: at Sonnet `high` for every review it would have been slower than `balanced`.
`cheapest` moves on synthesize only. "critical" is unchanged and is the owner's to decide.

## Review

Regular tasks: five changes of 4 to 8 files (3,000 to 4,400 tokens). Hard tasks: 9, 19 and 22 files (6,000 to 15,600 tokens).

| Cell | Five small reviews | Hard 01 (9 files) | Hard 02 (19) | Hard 03 (22) | Cost, hard | Time, hard |
|---|---|---|---|---|---|---|
| `sonnet-5-6@low` | 75 of 75 | 10 of 10 | 5 of 10 | 3 of 10 | $0.118 | 26 s |
| `sonnet-5-6@medium` | 75 of 75 | 5 of 5 | 2 of 5 | 4 of 5 | $0.126 | 29 s |
| `sonnet-5-6@high` | 15 of 15 | 10 of 10 | 10 of 10 | 8 of 10 | $0.144 | 37 s |
| `sonnet-5-6@xhigh` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.169 | 50 s |
| `opus-5-6@medium` | 15 of 15 | 5 of 5 | 5 of 5 | 3 of 5 | $0.233 | 24 s |
| `opus-5-6@high` | 9 of 9 (three tasks) | 5 of 5 | 5 of 5 | 5 of 5 | $0.245 | 28 s |
| `haiku-5-5@xhigh` | not run | 4 of 5 | 5 of 5 | 5 of 5 | $0.027 | 157 s |

The line between small and large, about 10 files, is read off these eight tasks: `low` never failed at 9 files or fewer and failed
at 19 and 22. Nothing was measured between.

## Architecture (kept)

Passes in nine runs over three tasks: `sonnet-5-6@xhigh` 7, `@high` 6, `@medium` 5, `@low` 5. Eleven of the 13 failed runs are on
design-02. More runs and the Opus levels on that task are under way.

## The difficulty ladder so far

On the first three hard tasks of classify, verify, synthesize, architecture and don't-guess every measured level passed, `low` included (one
run a task). Harder ones are being run or built.

## Not measured

UI/UX design (needs the owner's blind picks), the Haiku rows' own cells (their model did not change), plan and tests and bulk coding
(queued). The advisor cells were dropped on 22 December: Claude Code turns the advisor off on 5 January 2027.
