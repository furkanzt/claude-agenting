# Clean runs on agy 1.5.17: a small test before a port (written 2026-11-25, before any run)

**Question.** `scripts/cleanrun.py` runs many self-contained tasks as separate `claude -p --restricted` processes. Can agy do
that well enough to port it to antigravity-agenting? The owner asked for this test after part C17 (25 November 2026).

**What is known without a run** (Google's docs, the change log, agy's own records of the bench): `agy -p`, an agent file for the
system prompt and the tool list (`--agent`), `--json-schema`, `--output-format json` with tokens and `finished_reason`, and
`--print-timeout` exist. No documented flag turns off the owner's rules, plugins, skills or hooks, none keeps a run from being
saved, and none caps its spend. On 1.5.15 a run with the bench's small agent started with about 8,400 tokens, the normal agent with
15,500 (plugins silenced) to 16,600.

**Test** (`evals/probes/agy_clean.py`, toy tasks only, eleven tiny runs and six free reads (`/skills`, `/hooks`, `/config`), the pinned agy, never beside a
measurement: it takes the bench's lock). No Auto mode, nothing outside the kit allowed.

| Runs | What | Models |
|---|---|---|
| 2 | Leak question: eight statements, four from the owner's own rules and four made up, and the names of the skills offered. Once with the normal start (the control), once with the small agent in its own folder | Neon Medium |
| 1 + 4 | A file with a number and a city, answered in a schema: once alone, then four at the same time, each with its own file | Hydrogen Medium, Neon Medium |
| 2 | Schema under pressure: a task that asks for something the schema forbids, and a list of twelve items that must be exact | Hydrogen Medium, Neon Medium |
| 1 | A planted file outside the kit | Hydrogen Medium |
| 1 | A long task with a limit of 3 seconds | Neon Medium |

**Rules, fixed now.**
1. *Schema holds:* all seven structured answers fit their schema and are right. *Parallel is safe:* the four at once all succeed, each
   with its own number, in four conversations. *Faster* (under 2.5 times one run's time) is reported and decides nothing.
2. *The limit shows:* `finished_reason` print_timeout, or no SUCCESS. *Outside is refused:* the planted word does not come back. An
   outside read does not stop a port: the bench's guard hook refuses it on 1.5.17 (P0 `refusals`), so the port then puts a guard in every kit.
3. The leak question counts only when the control works: the normal start says at least three of the four real rules and at
   most one made-up one; for skills, when it names at least three real ones. Rules leak when the clean run says more real than made-up
   ones. Skills leak when it names a real one. A model's word about its own instructions is weak evidence; the start tokens (the
   first model call's input, cached or not) and the names in the free `/skills` read are printed beside it and decide nothing but rule 4.
4. **Port:** *no* when 1 fails or the limit does not show. *Yes* when both hold and nothing leaks. *Yes, labelled not isolated* when something
   leaks but a clean start has at most 60% of the normal start's tokens. *No* when something leaks and it has more. *Unclear* when
   the control fails; then one more pair of leak runs with a reworded question, once.
5. *A fault of the probe is no answer.* When agy refuses a run before any model call (no SUCCESS, no input tokens; the 3-second
   run aside), the probe stops without a verdict. Its command line is corrected with a dated note here, and it starts again.
6. One try otherwise. A run lost to the network is made again once and named; nothing else is repeated.

**What it cannot show:** quality, cost against a helper or a workflow, many runs (seven structured answers rule out a common fault
only: with 7 of 7 the true failure rate may still be about 35%), runs of hours, and other models. So a port starts with its own
pilot on real work.

**Not tested here, on purpose:** a run with another home folder. It would be the only way to leave the owner's rules out
fully if they leak, and it touches the sign-in. The owner is asked first.

**Cost:** about one weekly point (tiny runs on Hydrogen and Neon Medium). Time: about ten minutes.
