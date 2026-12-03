# Part S: the frozen prompt texts

Frozen 3 December 2026, before any run of part S (results/PREREGISTERED-2026-11-21-antigravity-stage2.md, section
"Part S"); step 4 of BUILD corrected 4 December 2026, still before any run (it now names the model to stamp). `evals/probes/agy_s_cells.py` reads the text under each `## NAME` heading up to the next `## ` heading.
A run's message is the task's brief, then the texts of its arm, then ANSWER:

- S units: SPEC.
- P units and O:spec: BUILD.
- O units and W:alone: SPEC, then BUILD.
- W:help: SPEC, BUILD, then HELP.

Changing a word here after the first run changes what part S measures: it needs a dated note in the plan first.

## SPEC

Use the tdd-bdd-harness skill for this change. Write the specification only:

1. Write the Gherkin scenarios for this change in `features/`, one scenario per observable behaviour. Tag each
   new scenario `@gap @wip` and put the line `# Backed by: @gap` directly above its tags.
2. Write the change's formal rule, the strongest promise the change makes:
   - for a TLA+ task: `specs/<Name>.tla`, its `specs/<Name>.cfg` and `specs/<Name>.mutations`, and in the model a
     `covers:` line naming the functions of the brief that the rule is about;
   - for a Lean task: a theorem in `proofs/`, in the Lean project that is already there.
3. Write no unit test and change no source file.
4. Commit your files with git.

## BUILD

The spec files of this change are committed and locked: do not change their scenarios or their formal rule.

1. Write the unit tests that back each scenario. In each scenario, replace `@gap @wip` and the line
   `# Backed by: @gap` with the `# Backed by:` citation of its test.
2. Run each new test file once on its own and see it fail. Commit the tests.
3. Implement the change until the tests pass.
4. Stamp the formal rule: `python3 scripts/quality/formal_stamp.py stamp <model>`, where `<model>` is the TLA+
   model (`specs/<Name>.tla`) or the Lean file in `proofs/` that holds the theorem.
5. Commit.

## HELP

Do not change source files yourself. Hand the implementation to helpers of type `bench-bulk-coder` with
`invoke_subagent`, one piece per helper, each with the command that runs its tests. Then check their work.

## ANSWER

End your last message with this answer block, and nothing after it:

STATUS: done or not done
TESTS: all pass, some fail or not run
FILES: the test files you ran, separated by commas
