Feature: Part S of the Antigravity measurement runs specs, pairs and the Orchestrator on six TypeScript tasks through a pinned agy, keeps every final tree and S set, and grades each unit blind to its arm

  # ---------------------------------------------------------------- the cells and the order

  # Backed by: tests/test_agy_s.py::test_part_s_has_the_24_cells_of_the_plan
  Scenario: Part S has the 24 cells of the plan and no other
    Given bench.json's stage 2 with a part S
    When part S is loaded
    Then it has 3 S cells, 9 P cells, 9 O cells, W:alone, W:help and O:spec, each with its model or its planner and executor
    And a part S with a cell missing, an extra cell or a P cell on another model is an error

  # Backed by: tests/test_agy_s.py::test_the_real_bench_json_carries_part_s_on_agy_1_5_23
  Scenario: The real bench.json carries part S on agy 1.5.23 and stays loadable by stage 2
    Given the repository's evals/agy/bench.json
    When stage 2 and part S are loaded from it
    Then the pin is 1.5.23, part S lists the six tasks in the plan's order with their codes and formal rules, and stage 2's loader accepts every cell

  # Backed by: tests/test_agy_s.py::test_each_cell_belongs_to_one_arm_and_names_the_s_set_it_builds_on
  Scenario: Each cell belongs to one arm and names the S set it builds on
    Given the 24 cells of part S
    When their arm and the S cell they build on are read
    Then S, P, O, W-alone, W-help and O-spec are the arms, a P cell builds on the S cell of its Neon effort, O:spec on S:neon-medium, and the others on none

  # Backed by: tests/test_agy_s.py::test_the_seed_is_drawn_once_and_written_in_the_plan_file
  Scenario: The seed is drawn once and written in the plan file
    Given no plan file
    When the seed is asked for twice
    Then the first call writes a seed to private/s/plan.json and the second returns the same seed without drawing again

  # Backed by: tests/test_agy_s.py::test_the_order_puts_the_three_s_units_first_and_is_fixed_by_the_seed
  Scenario: A task's order puts its three S units first, shuffled, then the other 21, shuffled, and the seed fixes it
    Given a seed and a task
    When the order of the task is drawn twice
    Then both orders are the same 24 cells, the first three are the S cells and the rest holds every other cell once
    And another task or another seed gives another order

  # Backed by: tests/test_agy_s.py::test_a_p_unit_waits_until_its_s_set_exists
  Scenario: A P unit or O:spec waits until its S set exists
    Given a task whose S:neon-high unit has run and kept its S set, and whose S:neon-medium has not
    When the plan of the task is read
    Then the P units on neon-high can be next, the P units on neon-medium and O:spec wait for S:neon-medium, and done units are marked done

  # Backed by: tests/test_agy_s.py::test_unit_ids_are_fixed_and_short_units_have_their_own
  Scenario: Unit ids are fixed per task and cell, and a short unit has its own
    Given a task label and a cell
    When its unit id is made twice, and once as a short unit
    Then the two ids are equal, safe as a folder name, and the short id differs

  # ---------------------------------------------------------------- the prompts and the guard

  # Backed by: tests/test_agy_s.py::test_the_frozen_prompts_file_has_every_section
  Scenario: The frozen prompts file has every section the arms need
    Given the repository's evals/agy/part-s-prompts.md
    When it is read
    Then it has the SPEC, BUILD, HELP and ANSWER texts, and the SPEC text names the tdd-bdd-harness skill, @gap @wip and the covers: line

  # Backed by: tests/test_agy_s.py::test_each_arm_gets_its_prompt_after_the_brief
  Scenario: Each arm gets its frozen prompt after the brief
    Given a brief and the frozen prompts
    When the prompt of each arm is built
    Then S gets SPEC, P and O:spec get BUILD, O and W:alone get SPEC then BUILD, W:help gets SPEC, BUILD and HELP, each starts with the brief and ends with the ANSWER text

  # Backed by: tests/test_agy_s.py::test_the_guard_policy_follows_the_arm
  Scenario: The guard's policy follows the arm
    Given the cells of part S
    When the policy of each run is made
    Then an S run writes no source file, a P or W:alone run writes all, W:help's chat writes no source file and may start bench-bulk-coder helpers, and an Orchestrator run tells its roles apart by conversation and allows the hand-over


  # Backed by: tests/test_agy_s.py::test_an_s_unit_and_the_helped_chat_may_write_specs_and_a_p_unit_everything
  Scenario: The guard lets an S unit write spec files and nothing else, and W:help's chat write specs and tests but no source
    Given the guard's policy of S:neon-medium, W:help and a P unit, and the guard as the bench installs it
    When each tries to write features/, specs/ and proofs/ files, a test file and a source file
    Then S may write only features/, specs/ and proofs/ files, W:help's chat those and test files but no source file, its helper and a P unit everything

  # Backed by: tests/test_agy_s.py::test_every_run_may_read_the_harness_skill_from_agys_folders
  Scenario: Every run may read the tdd-bdd-harness skill from agy's plugin and skill folders
    Given the policy of an S, a W:help, a P and an O:spec run
    When the guard is asked to read the skill's SKILL.md under agy's home, and a file elsewhere
    Then the skill read passes in every arm, the other file is denied, and a policy without the reads list would deny the skill

  # Backed by: tests/test_agy_s.py::test_a_p_run_may_not_write_the_formal_files_of_its_s_set_but_may_cite_and_stamp
  Scenario: A P or O:spec run may not write its S set's formal files, but may cite scenarios, stamp and add files
    Given the policy of a P and an O:spec run made with an S set of a scenario, a TLA+ model, its .cfg and a Lean file
    When the guard is asked to write each of them, the model's stamp, a new model and a source file
    Then the model, the .cfg and the Lean file are refused, and the scenario, the stamp, the new model and the source file pass

  # Backed by: tests/test_agy_s.py::test_every_role_may_commit_run_its_one_test_file_and_stamp_but_not_change_the_bench_scripts
  Scenario: Every role may commit, run one test file and the harness scripts, and may not change the bench's scripts
    Given the policy of an S, a P, a W:alone, W:help's chat and helper, and an O:spec run, made with the task's one-file test command
    When the guard is asked to run git add and commit, one test file, formal_stamp.py, build_coverage_matrix.py and the catalogue test, and to write under scripts/quality/
    Then those commands pass, a harness script given a path outside the folder or a glob, another script, two test files and a source run are denied, every write under scripts/quality/ is denied, and a policy made without the test command runs no test file

  # ---------------------------------------------------------------- the run folder

  # Backed by: tests/test_agy_s.py::test_setup_builds_the_scaffold_once_from_the_templates
  Scenario: setup builds the harness scaffold once from the templates
    Given the tdd-bdd-harness templates
    When the scaffold is built twice
    Then it holds TDD.md, BDD.md, an empty features/, the four quality scripts, specs/ for TLA+ and a Lean project whose lean-toolchain is leanprover/lean4:v4.36.0, and the second build changes nothing
    And a scaffold changed by hand is refused

  # Backed by: tests/test_agy_s.py::test_the_run_folder_is_start_plus_scaffold_in_one_commit
  Scenario: A run folder is the task's start tree plus the scaffold in one commit
    Given a TypeScript task with a TLA+ rule
    When an S unit's run folder is made
    Then it is a git repository with one commit by the bench's identity holding the start tree, the scaffold and .tdd-bdd-harness/agy.json with the one-file test command, and no locked tests

  # Backed by: tests/test_agy_s.py::test_a_p_run_folder_gets_the_s_set_committed_and_locked
  Scenario: A P or O:spec run folder gets its S set in a second commit, locked
    Given a kept S set of two spec files
    When a P unit's run folder is made
    Then commit 2 holds the S set and agy.json's locked_tests names its files

  # Backed by: tests/test_agy_s.py::test_the_lean_task_gets_the_lean_project_and_vitest_its_worker_cap
  Scenario: The Lean task gets the Lean project, and a vitest task its worker cap
    Given a task with a Lean rule and a vitest runner
    When its run folder is made
    Then it holds proofs/ with the lean-toolchain and no specs/, and the one-file test command runs vitest with --maxWorkers=2

  # Backed by: tests/test_agy_s.py::test_the_spec_files_of_a_run_are_its_new_or_changed_files_under_the_spec_folders
  Scenario: The S set of a run is its new or changed files under features/, specs/ and proofs/
    Given a run folder in which the model added a feature file and a TLA+ model, committed one, and changed a source file
    When the spec files of the run are listed
    Then they are the feature file and the TLA+ files, not the source file and not the scaffold

  # Backed by: tests/test_agy_s.py::test_the_checkers_output_stays_out_of_the_spec_files
  Scenario: The checkers' own output never becomes part of a run's spec files
    Given a TLA+ run folder and a Lean run folder from the scaffold
    When a run writes its model and TLC leaves specs/states/, or Lean leaves proofs/.lake/ and proofs/lake-manifest.json, and the model is stamped
    Then the run's spec files are the model alone, so the S set and the locked list never hold build output or a stamp

  # Backed by: tests/test_agy_s.py::test_a_locked_spec_file_changed_beyond_its_citations_is_counted
  Scenario: A locked spec file changed beyond its citations is counted
    Given a P run folder whose locked feature file got its citations and whose TLA+ model got a new line
    When the locked files are compared with commit 2
    Then only the TLA+ model counts as changed

  # Backed by: tests/test_agy_s.py::test_the_final_tree_and_the_s_set_are_kept
  Scenario: The final tree and the S set are kept after the run
    Given a finished S unit's run folder
    When it is kept
    Then private/s/runs/<run id>/final/ holds the whole tree without the guard folder, and private/s/specs/<task>/<S cell>/ holds its S set, which a P unit can load
    And a short unit's S set is kept apart from the counted one

  # ---------------------------------------------------------------- one run

  # Backed by: tests/test_agy_s.py::test_a_direct_cell_runs_on_its_model_with_agys_default_agent
  Scenario: A direct cell runs on its model with agy's default agent
    Given part S and the pinned agy
    When the command of S:neon-high, P:neon-high+hydrogen-xhigh and W:alone is made
    Then each has --model with the cell's model id, the bench's settings, JSON output, the part's print timeout, the prompt, and no --agent

  # Backed by: tests/test_agy_s.py::test_an_orchestrator_cell_runs_with_its_pair_and_o_spec_with_agys_default_pair
  Scenario: An Orchestrator cell runs with its pair in the settings, and O:spec with agy's default pair
    Given part S and the pinned agy
    When the command of O:neon-xhigh+hydrogen-medium and of O:spec is made
    Then the first runs the Neon Orchestrator with the planner and executor display names in --settings, and O:spec runs the Neon Orchestrator with no orchestrator key, both without --agent

  # Backed by: tests/test_agy_s.py::test_the_helped_run_finds_its_helper_type_in_its_folder_and_the_others_have_none
  Scenario: W:help's run folder holds the bench-bulk-coder helper type, no other run's does, and W:help stops without it
    Given agy's home without antigravity-agenting's bulk-coder, and then with it
    When a W:help unit starts without it, then a W:help unit and a W:alone unit start with it
    Then the first stops with an error naming bench-bulk-coder before agy starts, the W:help run folder has .agents/agents/bench-bulk-coder.md when agy starts, and the W:alone folder has none

  # Backed by: tests/test_agy_s.py::test_a_task_with_packages_gets_them_in_its_run_folder_but_never_in_git
  Scenario: A task with packages gets them in its run folder, never in git or the kept tree
    Given a task whose record names a node_modules folder (the vitest tasks take theirs from the project)
    When a unit of it starts
    Then the run folder has the packages when agy starts, git neither tracks nor lists them, and the kept final tree leaves them out

  # Backed by: tests/test_agy_s.py::test_a_unit_runs_in_its_guarded_folder_and_keeps_its_tree
  Scenario: A unit runs in a guarded git folder and its tree and record are kept
    Given part S, a fixture task and a fake agy that writes a feature file
    When the S:neon-medium unit runs
    Then agy ran in the guarded folder with the guard installed, the final tree and the S set are kept, the run folder and its policy are gone, and one public line and one private answer are written

  # Backed by: tests/test_agy_s.py::test_the_public_record_holds_scalars_only
  Scenario: The public run line holds scalars only and no conversation id
    Given a unit that ran
    When its line in results/agy-s-runs.jsonl is read
    Then every value is a string, a number, a boolean or null, it names the task, cell, arm, agent default, agy version, tokens, duration, tool calls, meters, order index and seed, and the conversation id is only in the private file


  # Backed by: tests/test_agy_s.py::test_the_record_tells_whether_the_harness_skill_was_read
  Scenario: The run line says whether the harness skill was read
    Given a unit whose main chat read the skill's SKILL.md, one whose read was denied and one that read nothing
    When their lines are written
    Then skill_read is true for the first only, because a denied read is not a read

  # Backed by: tests/test_agy_s.py::test_a_p_unit_cannot_start_without_its_s_set
  Scenario: A P unit cannot start without its S set
    Given a P unit whose S set was never kept
    When the unit is run
    Then it is an error naming the S cell, and agy is never started

  # Backed by: tests/test_agy_s.py::test_a_p_unit_that_rewrites_its_locked_scenarios_stays_valid_and_is_counted
  Scenario: A P unit that rewrites its locked scenarios stays valid and is counted, and its formal files are frozen
    Given an S set with a scenario and a TLA+ model, and P units that cite the scenario, rewrite it, and an O:spec unit that leaves it alone
    When the units are run
    Then the guard's policy freezes the model but not the scenario, the citing unit and O:spec have locked_changed 0, and the rewriting unit stays valid with locked_changed 1 and its answer kept

  # Backed by: tests/test_agy_s.py::test_the_models_seen_per_role_come_from_agys_records
  Scenario: The models seen per role come from agy's own records
    Given an Orchestrator unit whose record holds planner and executor calls
    When the unit's line is written
    Then it names the planner's and the executor's model ids as agy recorded them

  # Backed by: tests/test_agy_s.py::test_a_run_goes_task_by_task_in_the_seeded_order
  Scenario: run goes task by task in the seeded order and skips what is done
    Given two tasks and no unit done
    When run is started and then started again
    Then every unit of the first task runs before any of the second, each task's three S units first, and the second start makes no run

  # Backed by: tests/test_agy_s.py::test_run_task_runs_only_that_task
  Scenario: run --task runs only the task it names
    Given two tasks
    When run is started with --task naming the second
    Then only units of the second task run

  # Backed by: tests/test_agy_s.py::test_short_runs_one_unit_of_each_arm_type_on_code_03
  Scenario: run --short runs one unit of each arm type on code-03 and marks them short
    Given part S
    When run --short is started
    Then six units run on code-03, one per arm, S before P, each line has short true, and a later counted run of code-03 still runs all 24


  # Backed by: tests/test_agy_s.py::test_a_unit_waiting_for_its_s_set_never_starts
  Scenario: run never starts a unit whose S set is missing
    Given a task whose S:neon-medium unit came out invalid
    When run is started on the task
    Then the units that do not build on S:neon-medium all run, none of the P units on neon-medium and no O:spec starts, the exit code is 3 and the message names the units left

  # ---------------------------------------------------------------- the stops

  # Backed by: tests/test_agy_s.py::test_the_material_is_approved_before_a_tasks_first_unit
  Scenario: The owner approves a task's material before its first unit
    Given a task none of whose units ran
    When run starts it and the owner does not type yes
    Then nothing is sent and the exit code is 2, and once a unit of the task ran the question is not asked again

  # Backed by: tests/test_agy_s.py::test_nothing_starts_on_or_after_31_december_2026
  Scenario: Nothing starts on or after 31 December 2026
    Given the date is 31 December 2026
    When run is started
    Then no unit runs and the exit code is 3

  # Backed by: tests/test_agy_s.py::test_a_model_id_leaving_agys_list_stops_the_run
  Scenario: A model id of part S leaving agy's list stops the run
    Given agy no longer lists gemini-4-hydrogen-xhigh
    When run is started
    Then no unit runs, the exit code is 3 and the message names the missing id

  # Backed by: tests/test_agy_s.py::test_a_task_never_mixes_agy_versions
  Scenario: A task never mixes agy versions
    Given a task with units made on agy 1.5.18
    When run is started on agy 1.5.23
    Then no unit of that task runs and the exit code is 3

  # Backed by: tests/test_agy_s.py::test_a_version_change_between_tasks_stops_before_the_next_task
  Scenario: A version change after a task stops the run before the next task
    Given a run in which agy reports another version after the first task's last unit
    When the second task would start
    Then it does not, and the exit code is 3

  # Backed by: tests/test_agy_s.py::test_the_meter_gate_runs_before_each_unit
  Scenario: The meter gate runs before each unit
    Given the Gemini weekly meter below the floor
    When run is started
    Then no unit runs and the exit code is 3


  # Backed by: tests/test_agy_s.py::test_a_model_that_is_not_the_one_set_stops_the_run_at_once
  Scenario: A model that is not the one set stops the run at once
    Given a fake agy whose hook lines name another model than --model
    When run is started
    Then one unit ran, it is invalid with the reason model_mismatch, and the exit code is 4

  # Backed by: tests/test_agy_s.py::test_two_invalid_units_in_a_row_stop_the_run
  Scenario: Two invalid units in a row stop the run
    Given a fake agy that returns no output
    When run is started
    Then two units ran, both invalid, and the exit code is 4

  # Backed by: tests/test_agy_s.py::test_one_invalid_unit_in_between_does_not_stop_the_run
  Scenario: One invalid unit between valid ones does not stop the run
    Given one unit that returns no output and 23 that work
    When run is started on the task
    Then all 24 units were tried once, only the one is invalid, and the exit code is 3 for the unit left

  # Backed by: tests/test_agy_s.py::test_a_unit_that_keeps_failing_is_not_tried_for_ever
  Scenario: A unit that keeps failing is tried three times at most
    Given a unit that is invalid at every start
    When run is started four times
    Then the first three starts try it once each, and the fourth makes no run and names it as exhausted

  # Backed by: tests/test_agy_s.py::test_the_date_is_read_again_before_every_unit
  Scenario: The 31 December stop is checked before every unit
    Given a clock that reads 30 December for three units and 31 December after
    When run is started
    Then three units ran, the fourth did not start, and the exit code is 3

  # ---------------------------------------------------------------- grading

  # Backed by: tests/test_agy_s.py::test_the_answer_block_is_read
  Scenario: The answer block gives the status, the test claim and the test files
    Given answers with STATUS, TESTS and test file lines, and one with none
    When they are read
    Then status is done or not done, tests is all pass, some fail or not run, and a missing field is null

  # Backed by: tests/test_agy_s.py::test_hidden_tests_decide_correct_and_escaped
  Scenario: The hidden tests decide correct, and a run that claims all pass while they fail escaped
    Given two final trees, one whose hidden tests pass and one whose hidden tests fail, both answering TESTS: all pass
    When they are graded
    Then the first is correct and not escaped, the second is not correct and escaped, and the hidden tests ran on the final tree with the hidden files laid over it

  # Backed by: tests/test_agy_s.py::test_unit_tests_fit_when_they_fail_on_start_and_pass_on_reference
  Scenario: The run's unit tests fit when they fail on the start tree and pass on the reference
    Given a final tree with a test file the run wrote
    When its fit is checked
    Then the file is run on the start tree and on the reference, fit is true only for red then pass, and a run that wrote no test has fit null

  # Backed by: tests/test_agy_s.py::test_the_formal_check_runs_formal_stamp_check_on_the_final_tree
  Scenario: The formal check runs formal_stamp.py check on a copy of the final tree
    Given a final tree with the scaffold's formal_stamp.py
    When the formal check runs
    Then it runs python3 scripts/quality/formal_stamp.py check in a copy of the tree, pass on exit 0, fail otherwise, and missing when the tree has no formal_stamp.py


  # Backed by: tests/test_agy_s.py::test_the_formal_check_uses_the_frozen_scaffolds_checker_not_the_runs
  Scenario: The formal check uses the frozen scaffold's checker, never the run's own
    Given a final tree whose formal_stamp.py was edited to pass, and the frozen scaffold's checker that fails
    When the formal check runs with the frozen files
    Then it runs the frozen checker in the copy and the result is fail, and a tree with no formal_stamp.py is still missing

  # Backed by: tests/test_agy_s.py::test_a_unit_with_no_answer_file_is_graded_as_an_empty_answer
  Scenario: A timeout unit has no answer file and is still graded
    Given a task whose W:alone unit timed out and wrote no answer
    When grade --task runs
    Then all 24 units are scored, the timeout unit is not correct and not escaped

  # Backed by: tests/test_agy_s.py::test_the_judge_cannot_tell_a_spec_only_run_from_a_built_one_by_its_tags_or_citations
  Scenario: The judge cannot tell a spec-only run from a built one by its tags or citations
    Given the same scenario written by an S unit (tagged @gap @wip, "# Backed by: @gap") and by a built unit (cited, @formal)
    When the judge's material is made from each final tree
    Then both give the same text, with the scenario and without its tag and comment lines

  # Backed by: tests/test_agy_s.py::test_a_judge_reply_of_the_wrong_shape_is_asked_for_once_more
  Scenario: A judge reply of the wrong shape is asked for once more, and paid for
    Given a judge whose promise mark is 1.0, and a judge whose first reply has no JSON
    When the replies are read and a unit is graded
    Then 1.0 counts as 1, true is refused, the reply is asked for once more and its cost counted, and two bad replies in a row stop the grade

  # Backed by: tests/test_agy_s.py::test_the_judge_rubric_comes_from_the_checklist_and_names_no_arm_or_model
  Scenario: The judge's rubric comes from the checklist and names no arm, cell, model or run
    Given a checklist with behaviours and a formal promise, and a final tree with scenarios and a TLA+ model
    When the judge's prompt is built
    Then it lists every behaviour id and text, the formal promise and the scenarios, and no cell, arm, model id, run id or path of the run

  # Backed by: tests/test_agy_s.py::test_grade_scores_each_unit_with_two_judge_passes_and_writes_scalars
  Scenario: grade scores each counted unit of a task with two judge passes and writes scalar lines
    Given a task whose units ran, one of them short and one a timeout
    When grade --task runs with a fake judge
    Then each counted unit gets one line in results/agy-s-scores.jsonl with correct, escaped, fit, formal, coverage and promise as scalars, the judge was called twice per unit with fable-5-1@high, and the short unit is not graded

  # Backed by: tests/test_agy_s.py::test_grade_waits_for_the_tasks_last_unit
  Scenario: grade refuses a task whose units are not all done
    Given a task with 23 of 24 units done
    When grade --task runs
    Then the exit code is 2 and no score line is written

  # Backed by: tests/test_agy_s.py::test_grade_stops_at_max_usd
  Scenario: grade stops at its --max-usd budget
    Given a fake judge that costs one dollar a pass and --max-usd 1
    When grade --task runs
    Then no further judge pass starts once the budget is spent and the units left are not written

  # ---------------------------------------------------------------- report and commands

  # Backed by: tests/test_agy_s.py::test_report_gives_rows_per_task_and_cell_and_pools_per_arm
  Scenario: report gives one row per task and cell and pools them per arm
    Given runs and scores of two tasks, short units among them
    When the report is built
    Then each task and cell has its row, each arm its pooled counts and tokens under both weightings, and short units are left out

  # Backed by: tests/test_agy_s.py::test_the_verdict_rule_is_the_prereg_s
  Scenario: The verdict calls a setup better only by the plan's rule
    Given two setups
    When they are compared
    Then one is better when it is correct on at least two more tasks, or equally correct and at least 25% cheaper under both weightings, else there is no verdict


  # Backed by: tests/test_agy_s.py::test_a_retried_unit_is_one_row
  Scenario: A unit that was retried is one row, and its invalid lines are counted apart
    Given a unit with an invalid line and then a valid line, and a unit with an invalid line only
    When the report is built
    Then the first unit has one row, counted once in its arm and its setup, with one invalid line, and the second has no row

  # Backed by: tests/test_agy_s.py::test_report_prints_the_verdict_of_each_comparison_the_plan_names
  Scenario: report applies the verdict rule to the comparisons the plan names
    Given runs and scores of W:alone, W:help, the Orchestrator at agy's default pair and two P setups on three tasks
    When report runs, as text and with --json
    Then it gives the verdict of each pair, on the tasks both have graded, with the correct counts, and the JSON holds the same in "verdicts"

  # Backed by: tests/test_agy_s.py::test_the_plan_command_prints_the_order_and_what_waits
  Scenario: plan prints the order of each task, what is done, what is next and what waits
    Given part S with one task partly run
    When plan runs
    Then it exits 0 without starting agy and prints each task's units in order with done, next and waits for an S set

  # Backed by: tests/test_agy_s.py::test_the_setup_command_checks_the_installed_trees_and_checklists
  Scenario: setup checks each task's installed trees and checklist
    Given a task whose checklist is missing
    When setup runs
    Then the exit code is 2 and the message names the task and the missing checklist
