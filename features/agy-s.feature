Feature: Part S of the Antigravity measurement runs specs, pairs and the Orchestrator on six TypeScript tasks through a pinned agy, keeps every final tree and S set, and grades each unit blind to its arm

  # ---------------------------------------------------------------- the cells and the order

  # Backed by: tests/test_agy_s.py::test_part_s_has_the_24_cells_of_the_plan
  Scenario: Part S has the 24 cells of the plan and no other
    Given bench.json's stage 2 with a part S
    When part S is loaded
    Then it has 3 S cells, 9 P cells, 9 O cells, W:alone, W:help and O:spec, each with its model or its planner and executor
    And a part S with a cell missing, an extra cell or a P cell on another model is an error

  # Backed by: tests/test_agy_s.py::test_the_real_bench_json_carries_part_s_on_agy_1_5_27
  Scenario: The real bench.json carries part S on agy 1.5.27 and stays loadable by stage 2
    Given the repository's evals/agy/bench.json
    When stage 2 and part S are loaded from it
    Then the pin is 1.5.27, part S lists the six tasks in the plan's order with their codes and formal rules, and stage 2's loader accepts every cell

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

  # Backed by: tests/test_agy_s.py::test_an_s_set_counts_only_while_its_s_unit_has_a_valid_line
  Scenario: An S set counts only while its S unit has a valid line (review of 8 December)
    Given a kept short S set of S:neon-medium, left by an earlier try whose line was moved aside
    When the S sets P and O:spec may build on are read, by the run, the plan command or watch
    Then it counts only when the S unit's run id has a valid line, a short set never counts for a full run, and watch shows the P units waiting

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
    And every run's policy has the guard approve its git commands outside agy's sandbox
    And every run's policy has the guard approve the TLA+ stamp outside agy's sandbox, where Java can be found

  # Backed by: tests/test_agy_s.py::test_the_stamp_runs_from_the_benchs_quality_folder_named_in_the_policy
  Scenario: The policy names the bench's scripts/quality/ folder for the stamp
    Given the cells of part S
    When a policy is made with and without the bench's folder
    Then it carries stamp_quality only when the folder is given, the folder is the scaffold's own common/scripts/quality/, and the guard's runner word is the one the validity looks for

  # Backed by: tests/test_agy_s.py::test_an_s_unit_made_again_removes_its_earlier_s_set_before_it_starts
  Scenario: An S unit made again removes its earlier S set before it starts
    Given an S set kept by an earlier try of the S unit
    When the S unit runs again
    Then the set is gone when agy starts, an invalid try keeps none, and a valid try keeps only its own spec files

  # Backed by: tests/test_agy_s.py::test_a_unit_made_again_never_meets_an_earlier_trys_answer
  Scenario: A unit made again never meets an earlier try's answer (review of 8 December)
    Given an answer kept by an earlier try of the unit
    When the unit runs again and ends invalid, so it writes no answer of its own
    Then the earlier answer is gone before agy starts and is not there after, so grading never reads it as this try's

  # Backed by: tests/test_agy_s.py::test_a_unit_runs_under_a_policy_that_names_the_benchs_quality_folder
  Scenario: A unit runs under a policy that names the bench's scripts/quality/ folder
    Given the scaffold built
    When a unit starts
    Then its policy's stamp_quality is the scaffold's scripts/quality/ folder, which holds formal_stamp.py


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

  # Backed by: tests/test_agy_s.py::test_an_orchestrator_cell_and_o_spec_run_with_their_pair_in_the_settings
  Scenario: An Orchestrator cell and O:spec run with their pair in the settings (O:spec's pair set on 15 December)
    Given part S and the pinned agy
    When the command of O:neon-xhigh+hydrogen-medium and of O:spec is made
    Then both run the Neon Orchestrator with their planner and executor display names in --settings, O:spec with Neon High and Hydrogen High, both without --agent
    And neither is left to the pair in the owner's own agy settings

  # Backed by: tests/test_agy_s.py::test_a_line_counts_only_when_the_pair_it_recorded_is_its_cells_pair
  Scenario: A unit counts only when the pair it recorded is its cell's pair (production bug, 15 December)
    Given valid lines of Orchestrator cells whose recorded planner and executor match their cell, differ from it, or are unknown
    When the run, the plan, watch and the report read which units are done
    Then a line whose recorded pair differs from its cell's does not count and is no failed try either, so the unit is made again, and a line with an unknown pair or of a direct cell counts as before
    And the report takes each unit's last line that counts, not its last line

  # Backed by: tests/test_agy_s.py::test_a_unit_made_again_after_its_score_is_graded_again_from_its_new_line
  Scenario: A unit made again after its score is graded again from its new line
    Given a graded task and one of its units made again, followed by a line of that unit that does not count
    When grade runs twice more
    Then the unit made again is graded once from the line that counts, each score names the line it graded, and nothing else is graded again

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

  # Backed by: tests/test_agy_s.py::test_a_guard_that_failed_or_denied_the_chat_its_own_tool_makes_the_unit_invalid
  Scenario: A guard that failed or denied the chat its own tool makes the unit invalid (production bug of 8 December)
    Given a unit whose main chat got one guard answer: a part S tool "not available in this task", a guard failure, a tool outside part S, or a refused command
    When its validity is read
    Then the first two make it invalid with the reason guard_fault, and the model's own refusals leave it valid

  # Backed by: tests/test_agy_s.py::test_a_guard_fault_stops_the_run_at_once
  Scenario: A guard fault stops the run at once
    Given a fake agy whose main chat was denied edit_file as "not available in this task"
    When run is started
    Then one unit ran, it is invalid with the reason guard_fault, the exit code is 4 and the stop names the cause

  # Backed by: tests/test_agy_s.py::test_an_approved_stamp_that_its_runner_never_ran_makes_the_unit_invalid
  Scenario: An approved stamp that the guard's runner never ran makes the unit invalid
    Given a unit whose hook log holds a stamp the guard approved by rewriting the line to its runner
    When the runner's count for the run id is zero, or one
    Then the unit is invalid with the reason stamp_not_rewritten (agy ran the model's own line in place of the rewritten one), or valid

  # Backed by: tests/test_agy_s.py::test_a_guard_fault_or_an_unrun_stamp_outranks_a_timeout
  Scenario: A guard fault or an unrun stamp outranks a timeout (review of 8 December)
    Given a unit stopped at its time limit, so agy left no output and no conversation id
    When a hook log of its folder holds a guard fault, or a stamp approval that the runner never ran
    Then the unit is invalid with guard_fault or stamp_not_rewritten (and the run stops), and otherwise it is valid with the result timeout

  # Backed by: tests/test_agy_s.py::test_a_large_task_waits_for_its_claude_reference_runs_and_is_dropped_when_none_passed
  Scenario: A large task waits for its Claude reference runs and is dropped when none passed (ON16, 10 December)
    Given large-01 and its Claude reference runs (code_bench reference)
    When the run reaches it, one at a time or in parallel
    Then it stops with exit 3 and the command to run while they are missing or unfinished, drops the task (never sent to Google) when none of the three is correct, and runs it when one is; small tasks never wait

  # Backed by: tests/test_agy_s.py::test_three_slots_run_three_units_at_once_and_a_unit_never_starts_before_its_s_set
  Scenario: run --slots 3 runs three units at once and never starts a unit before its S set (owner, 9 December)
    Given a task of 24 units whose first S unit is quick and whose other two S units are slow
    When the owner runs it with --slots 3
    Then at most and at some point exactly three units run at once, in the seeded order, the third only after a unit of this start ended valid, no unit starts before its S unit has a valid line, every line carries slots 3 and how many units ran at once, and no agy is left running

  # Backed by: tests/test_agy_s.py::test_ctrl_c_kills_every_running_agy_and_its_units_write_no_line
  Scenario: Ctrl-C in a parallel run kills every running agy, and their units write no line
    Given a parallel run whose agy is running (each agy runs in a session of its own, out of the terminal's reach)
    When the owner presses Ctrl-C
    Then within seconds no agy is left, no line is written for the units it cut off (they run again on the next start), and no policy file is left

  # Backed by: tests/test_agy_s.py::test_a_fault_starts_nothing_more_lets_the_running_units_end_and_exits_4
  Scenario: A fault in a parallel run starts nothing more, lets the running units end, and exits 4
    Given a parallel run whose first unit ends with a guard fault while a second one runs (two slots open until a unit ends valid)
    When its line is read
    Then no further unit starts, the running unit ends with its line, and the run stops with exit 4

  # Backed by: tests/test_agy_s.py::test_quota_errors_of_parallel_units_stop_the_run_as_a_quota_stop
  Scenario: Quota errors of parallel units stop the run as a quota stop (review of 9 December)
    Given two or more parallel units that end with quota errors
    When their lines are read
    Then the run stops with exit 3 as a quota stop, never as "two invalid units in a row" (exit 4)

  # Backed by: tests/test_agy_s.py::test_a_unit_that_ends_during_the_gap_before_a_start_is_read_first
  Scenario: A unit that ends during the gap before a start is read first (review of 9 December)
    Given a running unit that ends with a fault while the runner reads the meters or waits the 5 s between starts
    When the next unit would start
    Then the ended unit is read first, nothing more starts, and the run stops with exit 4

  # Backed by: tests/test_agy_s.py::test_a_closed_terminal_or_kill_stops_every_agy_as_ctrl_c_does
  Scenario: A closed Terminal window or kill stops every agy as Ctrl-C does (review of 9 December)
    Given a run whose agy is running in a session of its own
    When the runner gets SIGTERM or SIGHUP
    Then every agy is killed within seconds, no line is written for the units it cut off, and the old signal handlers are back

  # Backed by: tests/test_agy_s.py::test_the_slot_gate_keeps_room_for_every_running_unit
  Scenario: The meter gate of a parallel run keeps room for every running unit
    Given a largest drop of 3 weekly and 9 five-hour points per unit
    When one more unit may start beside 0, 1 or 2 running ones
    Then it starts only while each meter, less the running count plus one times 1.5 times that drop, stays at its floor, waits for a running unit otherwise, and stops when nothing runs and the weekly meter has no room
    And with no one-at-a-time drop to learn from, a unit counts as at least 2 weekly and 9 five-hour points (review of 9 December)

  # Backed by: tests/test_agy_s.py::test_a_parallel_line_never_feeds_the_quota_estimate_of_either_path
  Scenario: A parallel line never feeds the quota estimate of either path
    Given lines of units that ran alone and of units that ran three at once, whose readings overlap
    When the meter gate of a run, one at a time or parallel, takes the largest drop of a unit
    Then no drop is taken across a parallel line (9, not the 19 of overlapping units)

  # Backed by: tests/test_agy_s.py::test_throttling_is_a_quota_error_never_a_failed_try
  Scenario: Throttling is a quota error, never a failed try
    Given an agy error that says 429, too many requests, rate limit, resource_exhausted or quota
    When the unit's validity is decided
    Then it is a quota error (not counted as a failed try; the run stops with exit 3), and a word like "4290" is not

  # Backed by: tests/test_agy_s.py::test_slots_are_one_to_four_and_one_by_default
  Scenario: Slots are 1 to 4, and 1 by default
    Given the run command
    When it is given no --slots, --slots 3, or --slots 0 or 5
    Then it runs one unit at a time, three at a time, or refuses with "--slots is 1 to 4"

  # Backed by: tests/test_agy_s.py::test_an_approved_stamp_that_never_reached_its_runner_stops_the_run_at_once
  Scenario: An approved stamp that never reached its runner stops the run at once
    Given a fake agy whose unit had a stamp approved and the runner never ran
    When run is started
    Then one unit ran, it is invalid with the reason stamp_not_rewritten, the exit code is 4 and the stop says agy did not run the rewritten line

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

  # ---------------------------------------------------------------- what runs now: watch and run's live line

  # Backed by: tests/test_agy_s.py::test_watch_shows_the_running_unit_its_progress_and_the_plan_and_starts_no_agy
  Scenario: watch shows the unit running now, its progress and the plan, and starts no agy
    Given a short run of code-03 with one unit done, its S set kept, and W:alone at work in its run folder
    When watch draws its screen
    Then the runner's process, the counts and every unit of the plan are shown in order
    And W:alone shows its time of the limit, its tool calls with the denied ones, its model and its last call, counted only from the hook logs of its own folder written since it started
    And the done unit shows its result, minutes, tool calls and the Gemini weekly quota left before and after
    And no agy command was started, and only python running agy_s.py run counts as the runner, also behind caffeinate, nohup or env, never a shell or a search that names it
    And its last call and model sit on a line of their own
    And with no runner alive the same unit is shown as stale, left by a run that stopped

  # Backed by: tests/test_agy_s.py::test_watch_with_nothing_running_shows_the_last_task_and_a_unit_to_try_again
  Scenario: watch with nothing running shows the last task and a unit to try again
    Given no unit at work and a runs file whose last line is an invalid unit of large-01
    When watch draws its screen once
    Then it shows large-01, the runner as not running, and that unit as invalid with its reason and that it is tried again on the next start
    And a unit with more invalid lines than max_retries_invalid shows that it is exhausted and not tried again
    And a unit that ended on a fault stop, model_mismatch or stamp_not_rewritten, shows that its cause must be found before starting again
    And in a terminal with fewer rows than the plan, the head stays and the screen shows the units from the first not done on, with one line for those below
    And with --task it shows that task instead, and --once draws without clearing the screen

  # Backed by: tests/test_agy_s.py::test_run_shows_each_units_place_a_live_line_on_a_terminal_and_its_result
  Scenario: run shows each unit's place, a live line on a terminal and the unit's result
    Given a short run whose output is a terminal
    When each unit works
    Then a line "[<place>/6 · <d> done] code-03 <cell> · started HH:MM · limit <m> min" comes first
    And one line is redrawn in place with the time used of the limit, the tool calls and the last call
    And it is cleared for the unit's result: "ok" or "invalid (<reason>)", minutes and tool calls

  # Backed by: tests/test_agy_s.py::test_run_draws_no_live_line_when_its_output_is_not_a_terminal
  Scenario: run draws no live line when its output is not a terminal or AGY_S_LIVE is 0
    Given a short run whose output goes to a file
    When it runs
    Then the lines before and after each unit are printed, and no line is redrawn in place
    And when W:alone is invalid, each header gives the unit's place in the seeded order (the number watch shows) and how many were done when it started, which then differ
    And AGY_S_LIVE=0 turns the live line off on a terminal too

  # Backed by: tests/test_agy_s.py::test_the_live_line_counts_the_units_tool_calls_and_never_touches_the_run
  Scenario: The live line counts the unit's tool calls and never touches the run
    Given a unit at work whose hook log holds a write, a denied command and a torn last line
    When the live line draws
    Then it says the run folder is being set up until the unit's policy file exists, and from then counts the time from that file
    And it shows two tool calls with one denied, the latest model and the denied last call, says nothing about the torn line, and is cleared at the end
    And it is cut to the terminal's width, so a redraw never leaves a wrapped line behind
    And a fault inside it only ends the line, an error in the unit passes through and stops its thread, and a live line that is off draws nothing

  # Backed by: tests/test_agy_s.py::test_watch_wraps_a_long_line_under_its_column_and_cuts_nothing
  Scenario: watch wraps a long line under its own column and cuts nothing
    Given a terminal narrower than a unit's line
    When watch draws its screen
    Then the line breaks between its " · " parts first, then at spaces, then inside a word longer than a line
    And every line after the first starts under the unit's detail column, or near the left edge when too few columns would be left there
    And no line is wider than the terminal, none ends cut with "…", and every character of the unwrapped screen is still there

  # Backed by: tests/test_agy_s.py::test_watch_breaks_a_long_word_without_putting_a_space_inside_it
  Scenario: watch breaks a long word without putting a space inside it (review of 8 December)
    Given a path longer than a line, on the unit's own line or on a line of its own, at widths from 30 to 120 columns
    When watch wraps it
    Then the pieces joined again give the path exactly, with no space inside it, and no line is wider than the terminal

  # Backed by: tests/test_agy_s.py::test_watch_shows_a_calls_text_printable_and_whole_up_to_its_limit
  Scenario: watch shows a call's text printable, and whole up to 400 characters (review of 8 December)
    Given a running unit whose last call is a 300-character command, and calls whose path or command holds a newline, a tab or an escape sequence
    When watch draws its screen
    Then the whole command is there over several lines, every control character shows as "?", no escape reaches the terminal, and only a call longer than 400 characters is cut, with "..."

  # Backed by: tests/test_agy_s.py::test_watch_once_wraps_to_the_terminal
  Scenario: watch --once wraps to the terminal and shows every unit
    Given a task with a long result line
    When watch --once draws on a 50-column terminal, and on a pipe
    Then on the terminal no line is wider than it and all 24 units are there, and on the pipe the lines are left as they are

  # Backed by: tests/test_agy_s.py::test_the_window_always_shows_the_focus_unit_within_the_room
  Scenario: watch's window always shows the running unit within the rows it has (review of 8 December)
    Given twelve units whose running one takes five lines, and a window of 1 to 19 rows, with or without a width
    When watch picks the lines to show
    Then it never shows more lines than the window has, the running unit's row is always there, its whole block is there once the window has room for it, and a wrapped "above" line is counted with all its rows

  # Backed by: tests/test_agy_s.py::test_watch_writes_nothing_draws_no_seed_outlives_a_read_error_and_leaves_quietly
  Scenario: watch writes nothing, draws no seed, outlives a read error and leaves quietly on Ctrl-C
    Given part S with no plan file yet
    When watch draws its screen
    Then it says to run plan once, and no plan file and no seed is made
    And with a plan, a screen that cannot be read is shown as one line and tried again on the next redraw
    And Ctrl-C ends watch with exit 0 and "watch closed; the run goes on", never a message that agy was killed
    And neither the loop nor `agy_s.py watch --once` adds, removes or starts anything: the evals folder's files are the same and no agy command ran
    And in a 60x14 terminal the screen fits its rows and columns, with a unit's wrapped result continuing under its cell column, the footer's own wrapped lines counted

  # Backed by: tests/test_agy_s.py::test_a_unit_made_again_starts_with_fresh_guard_counters
  Scenario: A unit made again starts with fresh guard counters (production bug of 8 December)
    Given the guard's call count, helper count, chat conversation and stamp-runner count left by an earlier try of the same unit
    When the unit runs again
    Then none of them exists when agy starts, so an Orchestrator's new chat is taken for the chat and not a helper
    And the counters the guard writes during the unit are removed after it, while another unit's counter is left alone
