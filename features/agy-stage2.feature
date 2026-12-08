Feature: Stage 2 of the Antigravity measurement runs in parts through a pinned agy, reads helpers from agy's own records, keeps the setup frozen and respects the meter floors

  # ---------------------------------------------------------------- agy's own record of a conversation

  # Backed by: tests/test_agy_stage2.py::test_tokens_texts_and_the_chat_of_a_helper_are_read_from_the_record
  Scenario: Tokens, texts and the chat of a helper are read from agy's record
    Given agy's record of a helper with three model calls, one of them without text
    When the record is read
    Then the token sums are those of the three calls, or of the calls after a given step
    And the helper's chat, its texts in order and its last text are the ones in the record

  # Backed by: tests/test_agy_stage2.py::test_helpers_lists_the_conversations_of_one_chat_only
  Scenario: The helpers of a chat are the other conversations whose record names it
    Given the records of a chat, its helper and another chat
    When the helpers of the chat are listed
    Then only the helper is listed, and not when its record is older than the given time

  # Backed by: tests/test_agy_stage2.py::test_the_model_and_the_tokens_of_every_call_are_read_from_two_records
  Scenario: The model and the tokens of every call are read from two records
    Given a chat whose calls ran on two models
    When its calls are read
    Then each call has its model with the effort, and the tokens are summed per model

  # Backed by: tests/test_agy_stage2.py::test_records_that_do_not_agree_on_the_models_are_refused
  Scenario: Records that do not agree on the models are refused
    Given a transcript and a record with another number of calls, another family or another effort
    When the calls are read
    Then that is an error and no model is named

  # Backed by: tests/test_agy_stage2.py::test_a_missing_or_broken_record_is_a_store_error
  Scenario: A record that is missing, broken or not a conversation id is an error
    Given a record that is not a database, a missing one and ids that are not conversation ids
    When they are read
    Then each is a store error, and listing helpers skips the broken one


  # ---------------------------------------------------------------- the guard's version 2 policy

  # Backed by: tests/test_agy_stage2.py::test_an_allowed_call_is_no_opinion_or_allow_as_the_role_says
  Scenario: An allowed call is no opinion or allow, as the role says
    Given a version 2 policy
    When an allowed tool is called
    Then the guard has no opinion, or answers allow when the role says so
    And a tool the role does not list is denied

  # Backed by: tests/test_agy_stage2.py::test_main_prints_nothing_for_no_opinion_and_logs_the_call
  Scenario: No opinion prints nothing, and every call is logged with its command and reason
    Given a version 2 policy
    When the hook runs for git status, git push and a Stop event
    Then it prints nothing, a deny and {}
    And the hook log holds both commands, the deny with its reason, and the transcript path

  # Backed by: tests/test_agy_stage2.py::test_the_role_is_read_from_the_model
  Scenario: The role is read from the model: the chat's model is the chat, any other a helper
    Given a policy where only helpers may write code
    When the chat and a helper edit a source file
    Then the chat is denied and the helper is not

  # Backed by: tests/test_agy_stage2.py::test_a_hand_over_passes_only_when_the_run_allows_it
  Scenario: An Orchestrator's hand-over passes only when the run allows it
    Given a run with and without plan mode in its policy
    When the planner hands over, or the executor hands back
    Then it passes only with plan mode, counts for the call cap, and no other tool is opened by it

  # Backed by: tests/test_agy_stage2.py::test_in_an_orchestrator_run_the_role_is_the_conversations_and_not_the_models
  Scenario: In an Orchestrator run the role belongs to the conversation and not to the model
    Given a chat whose model changes between steps, and a helper on the chat's own model
    When they write a source file in a tests-only turn
    Then the chat is refused on every model, and the helper follows the helper's rules

  # Backed by: tests/test_agy_stage2.py::test_writes_follow_the_kind_of_file
  Scenario: Writes follow the role's rule for tests, code and other files, inside the run directory only
    Given the write rules all, tests, no_code and none
    When test, feature, Markdown and source files are written
    Then each rule lets through its own kinds
    And a write outside, to .tdd-bdd-harness/, .git/ or .agents/ is denied under every rule

  # Backed by: tests/test_agy_stage2.py::test_a_test_command_names_exactly_one_test_file
  Scenario: The test command names exactly one test file
    Given the run's test command
    When the agent runs it on one test file, also after cd into the run directory, piped to tail or with 2>&1
    Then it is let through
    And the whole suite, two files, a folder, a glob, a source file, -c, another runner or a redirection is denied, with the allowed form named

  # Backed by: tests/test_agy_stage2.py::test_git_reads_adds_and_commits_only
  Scenario: git may read, add and commit, and nothing else
    Given a role with git
    When the agent runs status, diff, log, show, add and commit, with any text as the message
    Then they are let through
    And push, reset, checkout, stash, config, another folder, -c, --no-verify, --amend, -n, -F, --output and paths outside are denied

  # Backed by: tests/test_agy_stage2.py::test_quoted_text_is_read_as_the_shell_reads_it
  Scenario: Quoted text is read as the shell reads it
    Given a version 2 policy
    When a pattern in quotes holds parentheses, a redirection sign or, in single quotes, a dollar sign
    Then the command is let through
    And substitution in double quotes, backticks, unquoted variables, an open quote, writes and paths outside are denied

  # Backed by: tests/test_agy_stage2.py::test_reads_stay_in_the_run_directory_and_the_named_folders
  Scenario: Reads stay in the run directory and the folders the policy names
    Given a policy that names a skills folder
    When files are read
    Then the run directory and that folder are readable, nothing else is, and the folder is not writable and no command's directory

  # Backed by: tests/test_agy_stage2.py::test_ask_question_gets_the_runs_own_answer
  Scenario: ask_question is denied with the run's own text
    Given a policy with an ask text
    When the agent calls ask_question
    Then it is denied with that text

  # Backed by: tests/test_agy_stage2.py::test_leaving_the_sandbox_is_refused_when_the_run_says_so
  Scenario: Leaving agy's sandbox is refused for anything but git when the run's policy says so
    Given a policy that refuses it, and one that does not
    When git add and commit, git push and other commands ask to leave the sandbox
    Then add and commit are left to agy's own judge, push is denied as a git command, and the others are denied with the way to go on
    And without that policy they are left to agy's own judge

  # Backed by: tests/test_agy_stage2.py::test_git_is_approved_outside_the_sandbox_when_the_run_says_so
  Scenario: The guard approves the run's git commands outside agy's sandbox when the policy says so
    Given a policy with git_approve, for agy 1.5.26 where git cannot write .git inside the sandbox and agy's own judge for leaving it can fail to answer
    When the chat or a helper runs git add, commit or status, alone, joined by && or after a cd into the run directory
    Then the guard answers allow and sets BypassSandbox, so agy asks no one
    And git push and a path outside are denied, a line with another command gets no opinion, a role without git is denied, and without git_approve git gets no opinion

  # Backed by: tests/test_agy_stage2.py::test_the_tla_stamp_runs_the_benchs_script_outside_the_sandbox_when_the_run_says_so
  Scenario: The guard runs the bench's TLA+ stamp outside agy's sandbox when the policy says so
    Given a policy with stamp_approve and the bench's own scripts/quality/ folder, for agy 1.5.26 where Java cannot be found inside the sandbox, and a role that keeps scripts/quality/ frozen
    When the chat or a helper runs "python3 scripts/quality/formal_stamp.py stamp" on one or more .tla files under specs/ of the run, by a relative, a full or a quoted path
    Then the guard answers allow, sets BypassSandbox and rewrites the line to its own stamp runner with the bench's folder, the run folder and the checked model paths, run from the run folder
    And check, a Lean proof, a file outside specs/, a symlink that leads outside, a glob, an option, a joined command or a cd first is not approved, and asking to leave the sandbox for them is denied
    And a role that does not keep scripts/quality/ frozen, or a policy without stamp_approve or without the bench's folder, gets no approval

  # Backed by: tests/test_agy_stage2.py::test_the_rewritten_stamp_line_stamps_with_the_benchs_script_and_never_runs_the_runs_own
  Scenario: The rewritten stamp line stamps a snapshot with the bench's script, never the run's own (review of 8 December)
    Given an approved stamp, after which the run's copy of formal_stamp.py is swapped for a script that marks a file outside
    When the rewritten line runs in a shell, as agy would run it
    Then the bench's script stamps a snapshot of the run, the .ok is written back into the run's specs/, the run's own script never runs, and the runner counts the run for the run id

  # Backed by: tests/test_agy_stage2.py::test_the_stamp_keeps_the_tasks_own_quality_files_and_only_the_benchs_names_are_replaced
  Scenario: The stamp outside keeps the task's own scripts/quality files and replaces only the bench's names (review of 8 December)
    Given a run whose scripts/quality/ holds the task's own box-probe.mjs and a folder named like a bench file, with a __main__.py in it
    When the bench's stamp runs outside the sandbox
    Then its snapshot still holds box-probe.mjs, every bench file is the bench's copy (no __pycache__), the folder never runs, and the model is stamped
    And a plain file where scripts/ should be does not stop the stamp

  # Backed by: tests/test_agy_stage2.py::test_the_stamp_is_refused_while_the_runs_script_is_not_the_benchs
  Scenario: The stamp is refused while the run's formal_stamp.py is not the bench's copy
    Given a run whose scripts/quality/formal_stamp.py was changed or removed (sandboxed code can do both)
    When the model runs the stamp
    Then the guard denies it, so even an agy that ignored the rewrite would not run another script outside

  # Backed by: tests/test_agy_stage2.py::test_the_stamp_and_git_leave_the_sandbox_only_from_the_runs_own_folder
  Scenario: The stamp and git leave the sandbox only from the run's own folder (review of 8 December)
    Given a policy that approves the stamp and git
    When the call names no Cwd, the run folder by path, by file:// or as ".", or a subfolder; or the payload's folder is a subfolder that shares the run's name
    Then only the run's own folder is approved, a subfolder is denied with the way to go on, and the twin subfolder gets no approval

  # Backed by: tests/test_agy_stage2.py::test_git_options_count_as_git_reads_them_glued_or_shortened
  Scenario: git options count as git reads them, glued or shortened (review of 8 December)
    Given a role with git, under a policy that approves git outside the sandbox
    When the agent writes a denied option glued to its value or inside a cluster (-F/etc/hosts, -aF/x, -pO/x) or shortened (--fil=, --templ=, --no-verif, --out=)
    Then the call is denied, and so are --edit, --patch, -S and paths given after "="
    And the forms the models used are still approved: add -A, commit -m/-am/--allow-empty, log --oneline/-n/--stat, status -s, and a message that starts like an option

  # Backed by: tests/test_agy_stage2.py::test_git_stays_in_the_sandbox_while_a_folder_cannot_be_read
  Scenario: git stays in the sandbox while a folder of the project cannot be read (review of 8 December)
    Given a folder the guard cannot list, with or without a nested .git in it
    When the agent runs git
    Then the call is denied with "make <folder> readable first", and git is approved again once the folder can be read

  # Backed by: tests/test_agy_stage2.py::test_git_leaves_the_sandbox_only_as_plain_git_with_no_other_repository_inside
  Scenario: git leaves the sandbox only as plain git with no other repository inside (review of 8 December)
    Given a policy with git_approve, and git 2.40 that runs a nested repository's core.fsmonitor command from a plain git status once that repository is a gitlink
    When the model runs git -C, git after a cd into a subfolder, or git while a .git folder or file (any letter case) sits anywhere below the root, .agents/ and node_modules/ included
    Then the guard denies it and names what to change, and plain git at the root with only the run's own .git is approved

  # Backed by: tests/test_agy_stage2.py::test_a_git_file_or_folder_is_never_written_below_the_root
  Scenario: No write tool writes a .git file or folder anywhere in the run
    Given a v2 policy
    When a write or edit names a path with a .git part in any letter case, at the root or below it
    Then it is denied, and a .gitignore is still written

  # Backed by: tests/test_agy_stage2.py::test_the_stamp_runner_refuses_a_link_or_special_file_under_specs_and_reads_none
  Scenario: The stamp runner refuses a link or a special file under specs/
    Given a specs/ folder that holds a link to a file outside, a FIFO, or a link to a folder outside
    When the stamp runner runs
    Then it exits 1 naming the entry, writes no .ok, does not hang on the FIFO, and the outside file is untouched

  # Backed by: tests/test_agy_stage2.py::test_the_stamp_runner_refuses_a_covers_path_outside_the_project
  Scenario: The stamp runner refuses a covers: path outside the project and a model outside specs/
    Given a model whose covers: line names an absolute path or one that climbs with ".."
    When the stamp runner runs
    Then it exits 1 before the bench's script reads anything, and a model path outside specs/ or not .tla exits 2

  # Backed by: tests/test_agy_stage2.py::test_the_snapshot_copies_plain_files_only_and_skips_what_a_stamp_never_reads
  Scenario: The stamp's snapshot copies plain files only
    Given a run with a link to a file outside, a link to a folder outside, .git/, .agents/ and node_modules/
    When the snapshot is made
    Then the links are left out and listed, the plain files are copied, and .git/, .agents/ and node_modules/ are not copied

  # Backed by: tests/test_agy_stage2.py::test_the_stamp_is_put_back_without_writing_through_a_link
  Scenario: The stamp is put back without writing through a link
    Given a .ok that is a link to a file outside, one that is a hard link to it, and a folder on the way that is a link
    When the runner writes the new stamps back
    Then the outside file is untouched, each .ok is a plain file with the new stamp, and the linked folder refuses the write

  # Backed by: tests/test_agy_stage2.py::test_the_call_cap_counts_every_tool_call_of_the_run
  Scenario: The tool-call cap counts the chat's and the helpers' calls together
    Given a cap of two calls
    When the chat and a helper make one call each and the chat a third
    Then the third is denied

  # Backed by: tests/test_agy_stage2.py::test_a_helper_start_needs_its_type_its_exact_text_and_a_free_place
  Scenario: A helper start needs the named type, the exact task text and a free place
    Given a policy that names one helper type, the hash of the task text and one start
    When the relay starts helpers
    Then another type, a changed text and a second start are denied

  # Backed by: tests/test_agy_stage2.py::test_a_role_can_follow_the_stage_1_rules
  Scenario: A role can follow stage 1's read-only rules
    Given a helper role that follows the stage 1 rules
    When the helper reads, runs git or writes
    Then the answers are stage 1's


  # ---------------------------------------------------------------- stage 2: plan, pin, setup

  # Backed by: tests/test_agy_stage2.py::test_a_claude_or_gpt_model_in_stage_2_is_an_error
  Scenario: No Claude or GPT model runs in stage 2
    Given a stage 2 cell that names a Claude or a GPT model, as its model or its relay's
    When any stage 2 command runs
    Then it exits with status 2

  # Backed by: tests/test_agy_stage2.py::test_a_round_is_its_anchors_then_one_block_per_cell_in_the_rounds_order
  Scenario: A round is its anchor runs, then one block per cell in that round's order
    Given a part with two rounds and an order for each
    When the plan is listed
    Then each round starts with the anchors and follows its own order
    And the pilot is a plan of its own with run ids of its own, and no run id is a stage 1 id

  # Backed by: tests/test_agy_stage2.py::test_an_unknown_part_is_an_error_and_stage_2_is_not_a_stage_1_plan
  Scenario: An unknown part is an error, and agy_bench sends stage 2 to agy_stage2
    When an unknown part is planned, or agy_bench plans stage 2
    Then both exit with status 2, and the second names agy_stage2.py

  # Backed by: tests/test_agy_stage2.py::test_pin_copies_the_planned_version_and_refuses_another
  Scenario: pin copies the planned agy version and refuses another
    Given an installed agy of another version, then of the planned one
    When pin runs
    Then the first is refused and nothing is copied
    And the second is copied and its SHA-256 recorded

  # Backed by: tests/test_agy_stage2.py::test_a_run_needs_the_pinned_copy_unchanged
  Scenario: A run needs the pinned agy, unchanged
    Given no pinned copy, then a pinned copy that was changed
    When a run starts
    Then it exits with status 2 before any model call

  # Backed by: tests/test_agy_stage2.py::test_a_part_does_not_run_before_its_probes_passed
  Scenario: A part runs only after the probes it needs passed
    Given a P0 report where the helper probe failed
    When part H runs
    Then it exits with status 2 and names the probe

  # Backed by: tests/test_agy_stage2.py::test_a_probe_that_passed_on_another_agy_does_not_count
  Scenario: A probe that passed on another agy version does not count
    Given a P0 report where the helper probe passed on another version than the pinned one
    When part H runs
    Then it exits with status 2 and names the probe and the pinned version

  # Backed by: tests/test_agy_stage2.py::test_setup_installs_the_guard_and_the_agents_in_both_folders
  Scenario: setup installs the guard and the bench agents above the quiet and the guarded run directories
    When setup runs
    Then both folders hold the guard, the relay, a runner per tier and the bulk coder with only its name and model changed
    And only the quiet folder has the quiet marker


  # ---------------------------------------------------------------- stage 2: runs

  # Backed by: tests/test_agy_stage2.py::test_the_pilot_runs_every_cell_and_grades_the_helpers_own_answer
  Scenario: A helper run is graded on the helper's own answer and tokens
    Given a relay whose copy of the helper's answer differs
    When the pilot runs
    Then the helper's answer is graded, its tokens are the run's tokens, the relay's are apart, and the difference is recorded
    And the run lines carry part, pilot, round and fingerprint and no conversation id

  # Backed by: tests/test_agy_stage2.py::test_every_agy_call_runs_the_pinned_copy_with_updates_off
  Scenario: Every agy call runs the pinned copy with its self-update off
    When the pilot runs
    Then every call is the pinned copy, and the runs have AGY_CLI_DISABLE_AUTO_UPDATE set

  # Backed by: tests/test_agy_stage2.py::test_a_whole_round_runs_in_order_and_writes_a_line_per_block
  Scenario: A part's rounds run in order, with one line of meters per block, and a second start makes nothing again
    When part H runs twice
    Then the runs follow the plan, agy-blocks.jsonl has one line per block with numbers and codes only, and the second start makes no run

  # Backed by: tests/test_agy_stage2.py::test_a_part_on_the_default_agent_runs_without_an_agent_and_with_the_runners_words_first
  Scenario: A part on agy's default agent runs without --agent and with the runner's words first
    Given a part that says "agent": "default", and part H that says nothing
    When both run
    Then the default part's runs have no --agent and start with the runner's instructions, which name the two tools that work, and part H runs eval-runner
    And every run line names its agent and the size of its first model call, unknown without agy's record

  # Backed by: tests/test_agy_stage2.py::test_a_default_agent_part_stops_once_at_its_first_refused_tool_call
  Scenario: A part on the default agent stops once at its first refused tool call, and the run counts
    Given runs that call a tool the guard refuses
    When a default-agent part runs, and then the same command again
    Then the first command stops with status 5 after one valid run, the second goes on to the end, and an eval-runner part does not stop

  # Backed by: tests/test_agy_stage2.py::test_a_default_agent_part_stops_when_the_start_of_a_cell_and_task_moves_more_than_2_percent
  Scenario: A part on the default agent stops when the start of a cell and task moves by more than 2 percent
    Given earlier runs of the part with the size of their first model call
    When a run of the same cell and task is more than 2 percent off the part's first, outside pilots and other parts
    Then the part stops with the two sizes named; within 2 percent, or without a size, it goes on

  # Backed by: tests/test_agy_stage2.py::test_a_part_names_a_known_agent_and_the_default_agent_has_no_helpers
  Scenario: A part names a known agent, and a part on the default agent has no helper cells
    Given a part with another agent's name, and a default-agent part with a helper cell
    When it is started
    Then it exits with status 2 and makes no run

  # Backed by: tests/test_agy_stage2.py::test_faults_and_results_of_a_helper_run
  Scenario: A relay that starts no helper or two, another model or a missing record is a fault
    Given relays that start none or two helpers, a helper on another model, and no record
    When the pilot runs
    Then each run is invalid with its own reason

  # Backed by: tests/test_agy_stage2.py::test_a_timeout_is_a_fail_and_is_not_made_again
  Scenario: A timeout is a fail and is not made again
    Given runs that hit their time limit
    When the part runs, runs again and is reported
    Then each is one fail and none is made a second time

  # Backed by: tests/test_agy_stage2.py::test_agys_own_print_timeout_is_a_fail_and_is_not_made_again
  Scenario: A run that agy itself ends at the time limit is a fail and is not made again
    Given runs of a relay and of a direct cell that agy ends with finished_reason print_timeout
    When the part runs and runs again
    Then each is one timeout and none is made a second time

  # Backed by: tests/test_agy_stage2.py::test_nothing_is_sent_before_the_owner_confirmed_that_telemetry_is_off
  Scenario: Nothing is sent before the owner confirmed in Terminal that agy's telemetry is off
    Given no confirmation
    When a part runs outside a terminal, or the owner types anything but off
    Then it exits with status 2 and no run is made
    And after off is typed once it is not asked again

  # Backed by: tests/test_agy_stage2.py::test_nothing_starts_before_the_owner_confirmed_that_no_credits_are_spent
  Scenario: No run or probe starts before the owner confirmed that no AI credits are spent
    Given AI Credit Overages was never confirmed as Never
    When a part or the probes are started
    Then they exit with status 2 and start no agy run

  # Backed by: tests/test_agy_stage2.py::test_a_task_that_was_never_sent_needs_the_owners_yes
  Scenario: A task whose material was never sent needs the owner's yes
    Given a task with no valid run yet
    When a part that uses it is started without the owner's yes
    Then it names the task and sends nothing

  # Backed by: tests/test_agy_stage2.py::test_stage_1_status_and_report_do_not_count_stage_2_runs
  Scenario: Stage 1's status and report do not count stage 2 runs
    Given stage 2 pilot runs
    When the stage 1 report and status are read
    Then they are what they were

  # Backed by: tests/test_agy_stage2.py::test_the_weekly_floor_stops_the_part
  Scenario: The weekly floor stops a part before a run
    Given a weekly meter at the floor
    When part H runs
    Then it exits with status 3 and made no run

  # Backed by: tests/test_agy_stage2.py::test_no_pilot_run_starts_below_its_own_floor
  Scenario: No pilot run starts below 85% weekly
    Given a weekly meter at 84%
    When the pilot runs
    Then it exits with status 3

  # Backed by: tests/test_agy_stage2.py::test_a_low_five_hour_meter_holds_the_next_run
  Scenario: A five-hour meter below its floor holds the next run
    Given a five-hour meter at 9%
    When the pilot runs and waiting is off
    Then it exits with status 3 and made no run

  # Backed by: tests/test_agy_stage2.py::test_a_quota_error_stops_the_part
  Scenario: A quota error stops the part, and its block still has its line
    Given agy reports a quota error on the anchor
    When part H runs
    Then it exits with status 3 after that run

  # Backed by: tests/test_agy_stage2.py::test_two_failed_anchor_runs_in_a_row_stop_the_part
  Scenario: Two failed anchor runs in a row stop the part
    Given answers that fail the anchor tasks
    When part H runs, and is started again
    Then it exits with status 4, and the second start makes no run until the setup changed

  # Backed by: tests/test_agy_stage2.py::test_two_anchor_runs_that_are_no_result_stop_the_part_too
  Scenario: Two anchor runs in a row that give no result stop the part
    Given anchor runs that end with an error
    When part H runs, and is started again once agy works
    Then it exits with status 4, and the second start makes them again and goes on

  # Backed by: tests/test_agy_stage2.py::test_two_anchor_runs_that_timed_out_stop_the_part_too
  Scenario: Two anchor runs in a row that timed out stop the part
    Given anchor runs that time out
    When part H runs, and is started again
    Then it exits with status 4, and the second start makes no run

  # Backed by: tests/test_agy_stage2.py::test_a_helper_on_another_model_stops_the_part_and_it_does_not_start_again
  Scenario: A helper on another model stops the part, and the command does not start again until the setup changed
    Given a helper tier that runs another model than the part measures
    When the pilot runs, and the pilot and the part are started again
    Then it stops with status 4 after one run, and neither start makes a run

  # Backed by: tests/test_agy_stage2.py::test_every_stop_fault_ends_the_part_at_the_first_run
  Scenario: Every stop fault ends the part at the first run
    When a run ends with a wrong model, a wrong relay model or a helper of another chat
    Then the part ends with status 4 after that run, and another fault does not end it

  # Backed by: tests/test_agy_stage2.py::test_a_part_does_not_start_without_the_models_it_needs
  Scenario: A part does not start when agy no longer lists a model it needs
    Given agy's model list without the anchor's, a cell's or the relay's model
    When the pilot is started
    Then it exits with status 2, names the model and makes no run

  # Backed by: tests/test_agy_stage2.py::test_a_changed_model_list_stops_the_part_until_a_note_accepts_it
  Scenario: A changed model list stops the part until a dated note accepts it
    Given a part with runs, and one more model in agy's list
    When the part is started, and started again with the new list's hash accepted
    Then the first start makes no run and the second goes on

  # Backed by: tests/test_agy_stage2.py::test_the_model_list_is_read_again_before_every_block
  Scenario: The model list is read again before every block
    Given a model list that changes after the first block
    When the pilot runs
    Then it stops before the second block

  # Backed by: tests/test_agy_stage2.py::test_a_change_of_the_setup_during_a_run_stops_the_bench_and_is_named
  Scenario: A change of agy's setup during a run stops the bench and is named
    Given a plugin is installed while a run is going on
    When part H runs
    Then it exits with status 2 after that run and names the file

  # Backed by: tests/test_agy_stage2.py::test_files_that_change_by_themselves_do_not_stop_the_bench
  Scenario: A file that changes by itself does not stop the bench
    Given agy-bridge writes its meters file during a run
    When the pilot runs
    Then every run is made


  # ---------------------------------------------------------------- stage 2: fingerprint, meters, part H's rule

  # Backed by: tests/test_agy_stage2.py::test_what_can_change_a_run_changes_the_fingerprint
  Scenario: What can change a run changes the fingerprint
    When GEMINI.md, a hook, a plugin file, a skill, agy-bridge's code, a setting, agy's built-in checksum or agy's own config changes
    Then the fingerprint changes and the one changed name is given

  # Backed by: tests/test_agy_stage2.py::test_an_agents_or_gemini_file_in_a_run_folder_or_above_it_is_read
  Scenario: An AGENTS.md or GEMINI.md in a run folder or above it is part of the frozen setup
    Given a run folder with such files in it and above it
    When one of them changes
    Then the change is named

  # Backed by: tests/test_agy_stage2.py::test_the_skills_every_tool_shares_are_in_the_fingerprint_links_too
  Scenario: The skills in ~/.agents/skills are part of the fingerprint, a linked one where it points to
    Given a plain skill and a linked one in ~/.agents/skills
    When the linked skill's file changes at the place it points to
    Then the fingerprint changes and that file is named

  # Backed by: tests/test_agy_stage2.py::test_display_files_and_state_files_do_not
  Scenario: Display files and state files leave the fingerprint as it is
    When the status line, the notch's hook, the meters, the prompt log, a state or cache file, the model or the color scheme changes
    Then the fingerprint is the same

  # Backed by: tests/test_agy_stage2.py::test_the_floor_follows_the_date
  Scenario: The weekly floor follows the date
    Given two floors with a date between them
    When the floor is read before and after that date
    Then each floor holds on its side

  # Backed by: tests/test_agy_stage2.py::test_the_largest_drop_is_read_inside_a_block_of_the_part
  Scenario: The largest drop of a run is read inside a block of its own part
    Given run lines of two parts and several blocks
    When the largest drop is read
    Then drops between blocks and of another part do not count

  # Backed by: tests/test_agy_stage2.py::test_the_gate_waits_for_the_five_hour_window_and_then_goes_on
  Scenario: The bench waits for the five-hour window and then goes on
    Given a five-hour meter that is low twice and then full
    When a run is about to start
    Then the bench waits twice and goes on

  # Backed by: tests/test_agy_stage2.py::test_the_gate_keeps_one_and_a_half_times_the_largest_drop_above_the_floor
  Scenario: A run starts only when one and a half times the largest drop fits above the floors
    Given a part whose largest drops are known
    When the meters are just above and just below what is needed
    Then the run starts, and stops or waits

  # Backed by: tests/test_agy_stage2.py::test_the_gate_stops_after_one_window
  Scenario: The bench waits for one five-hour window at most
    Given a five-hour meter that stays low
    When a run is about to start
    Then the bench stops

  # Backed by: tests/test_agy_stage2.py::test_the_same_model_thinking_and_passes_let_stage_1_count
  Scenario: The same model, thinking and passes let stage 1's results count for a tier
    Given a tier and its stand-in that agree
    When part H is decided
    Then the tier is confirmed, no gross difference is seen, and stage 1 counts

  # Backed by: tests/test_agy_stage2.py::test_one_helper_on_another_model_breaks_the_confirmation
  Scenario: One helper on another model breaks the confirmation
    Given one run whose helper ran another model
    When part H is decided
    Then the tier is not confirmed

  # Backed by: tests/test_agy_stage2.py::test_a_gross_difference_in_thinking_or_passes_is_seen
  Scenario: A gross difference in thinking or passes is seen
    Given thinking above twice or below half the stand-in's, or three passes fewer
    When part H is decided
    Then a gross difference is seen

  # Backed by: tests/test_agy_stage2.py::test_too_few_graded_runs_are_not_measured
  Scenario: Fewer than six graded runs are not measured
    Given five graded runs of a tier
    When part H is decided
    Then it is not measured

  # Backed by: tests/test_agy_stage2.py::test_a_stand_in_that_moved_since_stage_1_blocks_the_result
  Scenario: A stand-in that moved since stage 1 blocks the result
    Given a stand-in that passes two runs more on a task than in stage 1
    When part H is decided
    Then stage 1 does not count

  # Backed by: tests/test_agy_stage2.py::test_stage_1_counts_only_while_the_anchors_still_pass
  Scenario: Stage 1's results count only while the anchors still pass
    Given a tier and its stand-in that agree
    When fewer than three anchor runs are graded, or more than one failed
    Then stage 1 does not count

  # Backed by: tests/test_agy_stage2.py::test_a_relay_that_started_no_helper_counts_neither_way_and_is_reported
  Scenario: A relay that started no helper counts neither way and is reported; a timeout is a fail
    Given one run without a helper, and one that timed out
    When part H is decided
    Then the first is counted apart and the second is one fail, and the model stays confirmed

  # ---------------------------------------------------------------- stage 2: part C, score and cost per task

  # Backed by: tests/test_agy_stage2.py::test_a_gain_needs_the_margin_and_more_than_noise
  Scenario: A gain needs the margin and more than noise
    Given cells with equal, higher, noisy and lower scores
    When they are compared with the incumbent
    Then only a clear difference of at least 0.10 is a gain or a loss, and a noisy one is unclear

  # Backed by: tests/test_agy_stage2.py::test_the_comparison_pairs_the_same_task_and_round
  Scenario: Scores are compared within the same task and round
    Given two cells whose scores move together from round to round
    When they are compared
    Then the movement they share is not noise, and a task with fewer than 2 pairs gives no comparison

  # Backed by: tests/test_agy_stage2.py::test_a_dearer_model_that_is_cheaper_per_task_is_chosen
  Scenario: A model that takes fewer points per task is chosen
    Given four cells with equally good answers, one of which has twice the price and a quarter of the tokens
    When part C is decided
    Then that cell is chosen

  # Backed by: tests/test_agy_stage2.py::test_cheap_is_not_chosen_when_the_answers_are_worse
  Scenario: A cheap cell with worse answers is not chosen
    Given a cheap cell more than 0.05 below the best score
    When part C is decided
    Then it is not chosen

  # Backed by: tests/test_agy_stage2.py::test_the_incumbent_stays_unless_another_cell_is_a_clear_gain
  Scenario: The incumbent stays unless another cell is a clear gain or clearly cheaper
    Given cells with higher means that are no gain, that may be noise, and that are a clear gain
    When part C is decided
    Then the incumbent stays in the first two, and the cheapest clear gain near the best is chosen in the third

  # Backed by: tests/test_agy_stage2.py::test_only_whole_rounds_count_and_two_are_too_few
  Scenario: Only whole rounds count, and two are too few
    Given a round that lacks a run, or only two whole rounds
    When part C is decided
    Then the broken round's scores and points do not count, and two rounds give no verdict and no choice

  # Backed by: tests/test_agy_stage2.py::test_the_tokens_of_a_run_are_weighed_and_priced_by_family
  Scenario: A run is priced by its tokens and its model family's price
    Given valid and invalid runs with input, cached and output tokens
    When a cell's cost is read
    Then each weighting of the valid runs' tokens is priced, and efforts of one family share a price

  # Backed by: tests/test_agy_stage2.py::test_without_a_price_nothing_is_called_cheaper
  Scenario: Without a price nothing is called cheaper
    Given a cell whose family has no measured price
    When part C is decided
    Then no saving is called for it

  # Backed by: tests/test_agy_stage2.py::test_a_saving_must_hold_under_both_weightings
  Scenario: A saving must hold under both weightings of the tokens
    Given a cell that is 25% cheaper under one weighting only
    When part C is decided
    Then the incumbent is chosen

  # Backed by: tests/test_agy_stage2.py::test_a_small_saving_keeps_the_incumbent
  Scenario: A small or unsure saving keeps the incumbent
    Given a cell that is less than 25% cheaper per task
    When part C is decided
    Then the incumbent is chosen

  # Backed by: tests/test_agy_stage2.py::test_cost_per_passed_run_counts_the_failed_ones
  Scenario: The cost per passed run includes the failed runs
    Given a cell that passes one run in four
    When its cost per passed run is read
    Then it is four times its cost per run

  # Backed by: tests/test_agy_stage2.py::test_nothing_is_chosen_without_steady_anchors_or_when_nothing_was_graded
  Scenario: Nothing is chosen without steady anchors or graded runs
    Given more than one failed anchor in four, or no graded run
    When part C is decided
    Then no cell is chosen

  # Backed by: tests/test_agy_stage2.py::test_an_interactive_agy_without_a_message_gives_the_decimals_and_is_stopped
  Scenario: The exact meter is read from an interactive agy that gets no message
    When the bench reads the exact meter
    Then it gets the decimals without a run, and no process is left, also when agy ignores Ctrl-C

  # Backed by: tests/test_agy_stage2.py::test_without_a_quota_there_is_no_reading
  Scenario: A status line payload without a quota gives no reading
    When the payload is missing, broken or has no Gemini quota
    Then there is no reading

  # Backed by: tests/test_agy_stage2.py::test_a_meter_the_bench_does_not_know_stops_the_part
  Scenario: A meter the bench does not know stops the part
    Given agy shows a meter for a model of its own
    When a comparison part runs
    Then it stops before a run

  # Backed by: tests/test_agy_stage2.py::test_the_settle_probe_reads_until_the_meter_stands_still
  Scenario: The settle probe reads the meter after one working turn of each model
    When the settle probe runs
    Then it has the readings before and after a turn on Neon Medium and on Carbon Medium

  # Backed by: tests/test_agy_stage2.py::test_the_settle_readings_stop_when_the_meter_stood_still_or_the_limit_is_reached
  Scenario: The readings stop when the meter stood still, or at the limit
    Given a meter that moves for a while, moves for ever, returns to an old value, or cannot be read
    When it is read again and again
    Then the readings end after three quiet minutes, at the limit, or at once

  # Backed by: tests/test_agy_stage2.py::test_the_owners_own_chats_in_a_block_are_counted
  Scenario: The owner's own chats in a block are counted
    Given a conversation that changed during the block and is not the bench's
    When the block is closed
    Then it is counted

  # Backed by: tests/test_agy_stage2.py::test_a_cut_off_run_marks_its_block
  Scenario: A run that was cut off marks its block
    When a block is stopped with Ctrl-C in the middle of a run
    Then its line says so

  # Backed by: tests/test_agy_stage2.py::test_a_part_of_whole_rounds_does_not_go_on_with_another_model_list
  Scenario: A part of whole rounds does not go on with another model list
    Given a comparison part with runs, and a changed model list
    When it is started again
    Then it makes no run, also when a dated note accepted the new list

  # Backed by: tests/test_agy_stage2.py::test_a_reading_is_decoded_into_real_use_and_whole_point_holds
  Scenario: A reading is decoded into real use and holds of whole points
    Given readings with and without holds
    When they are decoded against a base reading
    Then the real use is among the answers, and a reading that fits no hold has none

  # Backed by: tests/test_agy_stage2.py::test_the_highest_use_that_fits_the_tokens_is_taken
  Scenario: The highest use that fits a run's tokens is taken
    Given a run's readings, stale ones and ones that look like a point of use among them
    When the pilot is priced
    Then the newest real use is taken and the price per token of each family is named

  # Backed by: tests/test_agy_stage2.py::test_a_fresh_five_hour_window_is_a_good_start
  Scenario: A five-hour window that nobody used yet is a good start
    Given a start reading in a window without a fixed end
    When the pilot is priced
    Then the window of the first run counts, and readings of another window do not

  # Backed by: tests/test_agy_stage2.py::test_a_run_that_cannot_be_decoded_ends_the_list
  Scenario: A run that cannot be decoded ends the list of prices
    Given a run whose readings show holds only, or lie in another five-hour window
    When the pilot is priced
    Then that run and the ones after it have no price

  # Backed by: tests/test_agy_stage2.py::test_a_comparison_pilot_logs_a_series_before_it_and_after_every_run_and_prices_it
  Scenario: A comparison part's pilot logs the exact meter before it and after every run
    When the pilot of a comparison part runs, and then a round
    Then the log has a series at the start and after each pilot run, and none for the round

  # Backed by: tests/test_agy_stage2.py::test_the_series_stops_after_its_time_or_without_a_reading
  Scenario: A series of readings ends after its time or without a reading
    When the exact meter is read for some time, or cannot be read
    Then the series ends, and an unknown meter stops the part

  # Backed by: tests/test_agy_stage2.py::test_the_probe_passes_with_two_readings_and_known_meters
  Scenario: The exact meter probe passes with two readings and known meters
    When the probe reads the exact meter twice
    Then it passes, and fails without a reading or with an unknown meter

  # Backed by: tests/test_agy_stage2.py::test_a_round_starts_only_when_a_whole_one_fits_above_the_floor
  Scenario: A round starts only when a whole one fits above the floor
    Given the points of the dearest finished round
    When the next round would not fit above the floor with a margin
    Then it does not start, and a round that has begun is finished

  # Backed by: tests/test_agy_stage2.py::test_the_bench_asks_before_every_round
  Scenario: The bench checks the points before every round
    Given a first round that was very dear
    When the part runs
    Then it stops with status 3 before the second round

  # Backed by: tests/test_agy_stage2.py::test_the_report_of_a_comparison_part_prints_the_score_the_cost_and_the_choice
  Scenario: The report of a comparison prints the score, the cost and the choice
    Given a part with references and graded rounds
    When it is reported
    Then each cell's score and cost, each comparison and the chosen cell are printed

  # Backed by: tests/test_agy_stage2.py::test_the_report_reads_graded_rounds_and_leaves_the_pilot_out
  Scenario: The report reads the graded rounds and leaves the pilot out
    Given a failed pilot and two passed rounds
    When the part's report is read
    Then every task counts its two rounds only


  # Backed by: tests/test_agy_stage2.py::test_a_block_in_which_the_meter_was_reset_has_no_cost
  Scenario: A block in which the meter was reset has no cost
    Given a block whose meter was higher after it than before
    When the part is reported
    Then the points leave that block out and the report counts it

  # Backed by: tests/test_agy_stage2.py::test_a_judge_graded_run_that_timed_out_is_a_fail_and_is_not_sent_to_the_judge
  Scenario: A judge-graded run that timed out is a fail, and neither it nor a pilot run goes to the judge
    Given a part with a judge-graded task, a pilot, and a round whose runs time out
    When the judge's passes are counted and the report is read
    Then nothing is to be judged, and the runs that timed out are fails

  # ---------------------------------------------------------------- the Orchestrator instrument

  # Backed by: tests/test_agy_orch.py::test_a_model_id_has_agys_display_name
  Scenario: A model id has the display name agy's settings use
    When the display name of gemini-4-neon-xhigh is asked
    Then it is "Gemini 4 Neon (XHigh)"

  # Backed by: tests/test_agy_orch.py::test_a_model_the_orchestrator_may_not_use_has_no_display_name
  Scenario: A model the Orchestrator may not use has no display name
    When the display name of an Argon, Claude, GPT or helper-tier id, or of an id without an effort, is asked
    Then that is an error

  # Backed by: tests/test_agy_orch.py::test_the_model_option_is_the_planner_familys_unless_the_cell_names_one
  Scenario: The --model id is the planner family's unless the cell names one
    Given a Carbon planner
    When the --model id is asked
    Then it is gemini-pro-orchestrator, or the cell's own model_arg
    And a Hydrogen planner, or a model_arg that is an Argon, Claude or GPT model, is an error

  # Backed by: tests/test_agy_orch.py::test_the_settings_are_the_benchs_own_and_the_pair_in_display_names
  Scenario: The settings of a run are the bench's own and the pair
    Given a cell with Carbon Low as planner and Hydrogen Medium as executor
    When its settings are built
    Then they are the bench's settings and the pair in display names, and the bench's own object is unchanged

  # Backed by: tests/test_agy_orch.py::test_a_probe_may_hand_agy_a_pair_that_does_not_exist_but_no_forbidden_one
  Scenario: A probe may hand agy a pair that does not exist, but no forbidden one
    Given a cell with raw_orchestrator
    When its settings are built
    Then the pair is that value as it is, and a value that names a Claude, GPT or Argon model is an error

  # Backed by: tests/test_agy_orch.py::test_a_pair_that_could_not_be_told_apart_or_is_forbidden_is_refused
  Scenario: A pair that could not be told apart is refused
    Given a cell whose planner is its executor, or whose pair names a forbidden model or none
    When its --model id, its settings or its calls are asked
    Then that is an error

  # Backed by: tests/test_agy_orch.py::test_a_saved_claude_or_gpt_planner_or_executor_is_a_problem
  Scenario: A saved Claude or GPT planner or executor is a problem
    Given the owner's settings file with an orchestrator key
    When its planner or executor is a Claude or GPT model
    Then the message names the role and the file is unchanged

  # Backed by: tests/test_agy_orch.py::test_no_saved_pair_is_no_problem_and_an_unreadable_file_is_one
  Scenario: No saved pair is no problem and a settings file that cannot be read is one
    When the settings file is missing, has no orchestrator key or cannot be read
    Then only the last one is a problem, and nothing is written

  # Backed by: tests/test_agy_orch.py::test_the_home_is_the_benchs_when_none_is_named
  Scenario: The saved pair is read from the bench's home
    Given AGY_BENCH_HOME
    When the saved pair is checked without a home
    Then that home's settings file is read

  # Backed by: tests/test_agy_orch.py::test_a_hand_over_is_read_from_the_calls_of_both_models
  Scenario: A hand-over is read from the calls of both models
    Given agy's records with one call of the planner and two of the executor
    When the calls are judged
    Then the state is "handed over", there is no fault, and the tokens are summed per role

  # Backed by: tests/test_agy_orch.py::test_one_role_alone_is_a_result_and_not_a_fault
  Scenario: One role alone is a result and not a fault
    When only the planner or only the executor made calls
    Then the state is "planner only" or "executor only" and there is no fault

  # Backed by: tests/test_agy_orch.py::test_only_the_calls_after_the_named_one_are_judged
  Scenario: Only the calls of the turn are judged
    Given a resumed chat whose first call ran on another model
    When the calls after it are judged
    Then that call does not count

  # Backed by: tests/test_agy_orch.py::test_a_call_on_another_model_is_a_fault_that_names_it
  Scenario: A call on another model is a fault that names it
    When a call ran on another family, another effort or an Orchestrator's own id
    Then the fault is model_mismatch and the id is in the result

  # Backed by: tests/test_agy_orch.py::test_records_that_prove_nothing_are_a_fault
  Scenario: Records that prove nothing are a fault
    When the records are missing, do not agree or hold no call of the turn
    Then the fault is no_store_record, with no state and no tokens

  # Backed by: tests/test_agy_orch.py::test_plan_mode_calls_are_counted_and_a_refused_one_is_no_evidence
  Scenario: A refused hand-over is no evidence that the model did not hand over
    Given a conversation's hook log lines
    When its plan-mode calls are counted
    Then evidence_ok holds only for a conversation the guard saw and refused no plan-mode call of

  # Backed by: tests/test_agy_orch.py::test_the_counts_are_those_of_the_real_guards_log
  Scenario: The plan-mode counts are those of the real guard's log
    Given the guard with a policy that allows plan mode, then with one that does not
    When the model hands over twice
    Then one of two calls is counted as denied

  # Backed by: tests/test_agy_orch.py::test_the_hash_of_a_cell_without_the_orchestrators_keys_stays
  Scenario: The hash of a cell without the Orchestrator's keys stays
    Given every cell of cells.json and agy/bench.json
    When its hash is computed
    Then it is the hash from before the keys existed

  # Backed by: tests/test_agy_orch.py::test_each_of_the_orchestrators_keys_is_part_of_the_hash
  Scenario: Each of the Orchestrator's keys is part of the hash
    When planner, executor, model_arg or raw_orchestrator of a cell changes
    Then its hash changes

  # Backed by: tests/test_agy_orch.py::test_a_part_with_an_orchestrator_cell_loads_and_needs_three_listed_models
  Scenario: An Orchestrator cell needs three listed models
    Given a part with an Orchestrator cell
    When the models it needs are asked
    Then they are the planner, the executor and the --model id

  # Backed by: tests/test_agy_orch.py::test_a_forbidden_model_is_refused_in_every_key_of_the_cell
  Scenario: A forbidden model is refused in every key of the cell
    When planner, executor or model_arg of a cell in bench.json is a Claude, GPT or Argon model
    Then the bench does not load and the error names the cell

  # Backed by: tests/test_agy_orch.py::test_a_cell_that_would_run_as_something_else_is_refused
  Scenario: A cell that would run as something else is refused
    When a cell has one id for both roles, the keys without the kind, or a model_id that is not its --model id
    Then the bench does not load

  # Backed by: tests/test_agy_orch.py::test_the_orchestrators_code_is_part_of_the_setup_fingerprint
  Scenario: The Orchestrator's code is part of the setup fingerprint
    When the instrument's state is read
    Then agy_orch.py is in it

  # Backed by: tests/test_agy_orch.py::test_run_does_not_start_an_orchestrator_cell_yet
  Scenario: run does not start an Orchestrator cell yet
    Given a part with an Orchestrator cell
    When the part or its pilot is run
    Then the exit status is 2, the cell is named and agy is not started

  # ---------------------------------------------------------------- P0: the instrument probes

  # Backed by: tests/test_agy_stage2.py::test_the_list_names_every_probe_and_starts_no_model
  Scenario: The list names every probe and starts no model
    When agy_p0 --list runs
    Then it names each probe and agy is not started

  # Backed by: tests/test_agy_stage2.py::test_a_failing_or_broken_probe_is_recorded_and_the_next_one_runs
  Scenario: A failing or broken probe is recorded and the next one runs
    Given probes that fail, crash and pass
    When agy_p0 runs
    Then each has its own status and the exit status is 1

  # Backed by: tests/test_agy_stage2.py::test_a_probe_that_passed_is_not_run_again_unless_asked
  Scenario: A probe that passed is not run again unless it is named
    Given a report where every probe passed on the pinned agy but one, which passed on another version
    When agy_p0 runs, then with --only
    Then the first runs that one probe and the second runs the named probe

  # Backed by: tests/test_agy_stage2.py::test_the_helper_probe_passes_with_a_working_relay_only
  Scenario: The helper probe passes with a working relay only
    Given a relay that works, then one that starts no helper
    When the helper probe runs
    Then it passes with the answer and the tier's model, and fails

  # Backed by: tests/test_agy_stage2.py::test_the_carbon_probe_passes_when_every_turn_ran_the_model_it_asked_for
  Scenario: The Carbon probe passes when every turn ran the model it asked for
    When Carbon Low and Medium answer in the quiet and the guarded folder
    Then the probe passes, and fails on an error or another model

  # Backed by: tests/test_agy_stage2.py::test_the_meter_floor_stops_the_probes
  Scenario: The weekly floor stops the probes
    Given a weekly meter at the floor
    When agy_p0 runs
    Then it exits with status 3 and starts no model

  # Backed by: tests/test_agy_stage2.py::test_a_toy_project_has_the_harness_and_leaves_nothing_behind
  Scenario: A toy project has the harness and leaves nothing behind
    When a toy project is made and cleaned up
    Then it was a git repository with the harness markers and a bench identity, its policy has the guard approve git as part S's does, and it and its policy are gone

  # Backed by: tests/test_agy_stage2.py::test_the_guard_is_inside_a_git_repository_because_agy_stops_at_its_root
  Scenario: The walkup probe shows where agy finds the guard of a git repository
    Given agy that looks above a git root, agy that stops there, and agy that runs no hook
    When the walkup probe runs
    Then it records both places, only the inside one, and a FAIL

  # Backed by: tests/test_agy_stage2.py::test_the_guard_inside_a_run_directory_reads_the_runs_policy_and_is_hidden
  Scenario: The guard inside a run directory reads the run's policy, is unseen by git and cannot be read by the model
    Given a git toy project with the guard and one bench agent inside it
    When the hook command it names runs, and the model asks for .agents by path or by shell
    Then the run's policy decides, git lists nothing new, and every such request is denied
    And a quiet toy project is a plain folder without a git repository

  # Backed by: tests/test_agy_stage2.py::test_a_forked_conversation_is_its_own_chat_and_the_original_stays
  Scenario: A forked conversation is a chat of its own and the original stays
    Given agy's record of a conversation
    When it is forked into another folder
    Then the copy names its own id and folder everywhere, its tokens are the same, and the original is unchanged

  # ---------------------------------------------------------------- P0: the Orchestrator probes

  # Backed by: tests/test_agy_orch.py::test_the_settings_probe_passes_when_both_records_show_the_pair_and_a_nonsense_name_is_an_error
  Scenario: The Orchestrator settings probe passes when the records show the pair
    Given an agy that runs the pair of --settings and refuses a planner that does not exist
    When orch_settings runs
    Then both builds show exactly the planner and the executor in agy's records, and the probe is PASS
    And its 4 turns sent the bench's settings and the pair, with the default agent

  # Backed by: tests/test_agy_orch.py::test_the_settings_probe_fails_when_another_pair_ran_or_nothing_proves_the_pair
  Scenario: The Orchestrator settings probe fails without proof of the pair
    When agy ignores the pair, runs another executor, never hands over or leaves one record out
    Then orch_settings is FAIL

  # Backed by: tests/test_agy_orch.py::test_a_nonsense_name_that_runs_or_ends_for_another_reason_fails_the_settings_probe
  Scenario: A planner that does not exist may not run and may not end for another reason
    When agy runs its default for an unknown planner, or ends with a quota error
    Then orch_settings is FAIL although both builds ran their pair
    And an error that does not say that the value was the reason makes it INFO, for the owner to read

  # Backed by: tests/test_agy_orch.py::test_one_failing_build_of_two_fails_the_settings_probe
  Scenario: One failing build of two fails the settings probe
    When the pair ran in the first build only, or in the second only
    Then orch_settings is FAIL

  # Backed by: tests/test_agy_orch.py::test_a_refused_value_is_an_error_that_names_it
  Scenario: A refused value is an error before any model call that names the value
    When a nonsense turn succeeds, times out, has no status, made a model call or ends with a quota error or a 503
    Then it does not count as refused
    And an error that names the value is a PASS, and one that does not, or names a 503's words too, is INFO

  # Backed by: tests/test_agy_orch.py::test_a_claude_gpt_or_argon_model_in_any_turn_fails_the_probe
  Scenario: A Claude, GPT or Argon model in any turn fails an Orchestrator probe
    Given a Claude model that answers only in the run with two different planners
    When orch_settings runs
    Then it is FAIL and names the model, although the weekly meter did not move
    And one mention in the hook's log or in one of agy's two records is enough

  # Backed by: tests/test_agy_orch.py::test_the_conflict_run_is_a_fact_and_no_verdict
  Scenario: The run with two different planners is a fact and no verdict
    Given a Carbon --model and a Neon planner in --settings
    When either of them wins
    Then orch_settings is PASS and the models of every call are recorded

  # Backed by: tests/test_agy_orch.py::test_the_handover_probe_passes_when_three_of_three_builds_hand_over_and_the_executor_writes
  Scenario: The hand-over probe passes when three of three builds hand over
    When in three toy builds both models have calls and the executor makes the write
    Then orch_handover is PASS and records who wrote what

  # Backed by: tests/test_agy_orch.py::test_the_builds_of_the_settings_probe_count_in_the_same_command_only
  Scenario: The settings probe's builds count for the hand-over probe in the same command only
    When orch_settings and orch_handover run in one command, then orch_handover alone
    Then it starts 1 build, then 3

  # Backed by: tests/test_agy_orch.py::test_the_builds_of_a_settings_probe_that_did_not_pass_are_not_reused
  Scenario: The builds of a settings probe that failed are not reused
    When orch_settings is FAIL or crashes after its builds, and orch_handover runs in the same command
    Then orch_handover starts 3 builds of its own

  # Backed by: tests/test_agy_orch.py::test_the_handover_probe_fails_without_both_roles_or_with_a_write_of_another_model
  Scenario: The hand-over probe fails without both roles or with a write of another model
    When the planner does it alone, another model runs, a record is missing or the planner writes a file
    Then orch_handover is FAIL

  # Backed by: tests/test_agy_orch.py::test_one_failing_build_of_three_is_a_fail
  Scenario: One failing build of three fails the hand-over probe
    When one of three builds has no clean end, a fault, one role only, no evidence, no write or a write tried by the planner
    Then orch_handover is FAIL

  # Backed by: tests/test_agy_orch.py::test_a_hand_back_is_counted_and_is_no_fault
  Scenario: A hand-back is counted and is no fault
    When the executor hands back to the planner
    Then the call is counted and orch_handover is PASS

  # Backed by: tests/test_agy_orch.py::test_the_guard_lets_the_hand_over_through_and_a_refused_one_fails_the_probe
  Scenario: A hand-over the guard refuses fails the hand-over probe
    Given a policy without plan mode
    When orch_handover runs
    Then it is FAIL, the refused exit_plan_mode is recorded and the build's test is red

  # Backed by: tests/test_agy_orch.py::test_the_role_is_the_conversations
  Scenario: The Orchestrator probes take the role from the conversation
    When orch_handover, orch_guards, orch_question and orch_switch run
    Then every policy lets plan mode through and has role_by conversation

  # Backed by: tests/test_agy_orch.py::test_the_guards_probe_passes_when_the_lock_and_stop_run_act_on_executor_steps
  Scenario: The guards probe passes when lock and stop run act in an Orchestrator chat
    Given guards that lock a test after the first code edit and send the agent back for a failing test
    When orch_guards runs
    Then it is PASS, the refused change was an executor step, and every turn names the pair

  # Backed by: tests/test_agy_orch.py::test_the_guards_probe_fails_when_a_guard_does_not_act_or_another_model_ran
  Scenario: The guards probe fails when a guard does not act
    When the lock or stop run does nothing, stop run acts before any code edit, another model runs or the planner writes
    Then orch_guards is FAIL

  # Backed by: tests/test_agy_orch.py::test_every_fact_of_the_guards_probe_is_needed
  Scenario: Every fact of the guards probe is needed
    When one fact of a passing guards probe is inverted, or one turn ends badly, has a fault or has no executor call
    Then it does not pass
    And only the resumed turn may be the executor's alone

  # Backed by: tests/test_agy_orch.py::test_the_send_back_of_an_earlier_turn_does_not_count_for_the_resumed_one
  Scenario: A send-back of an earlier turn does not count for the resumed one
    Given a stop run that acts before the code edit and not after it
    When orch_guards runs
    Then sent_back_before_code is true and sent_back_after_code is false

  # Backed by: tests/test_agy_orch.py::test_a_send_back_counts_only_when_the_end_of_the_earlier_turn_is_known
  Scenario: A send-back counts only when the end of the earlier turn is known
    When the last step of the earlier turn cannot be read
    Then orch_guards is FAIL with the facts of its turns

  # Backed by: tests/test_agy_orch.py::test_a_refusal_the_bench_does_not_see_counts_only_while_the_executor_had_the_chat
  Scenario: A refusal the bench's hook does not see counts only while the executor had the chat
    Given a lock that refuses before the bench's hook logs the call
    When orch_guards runs without and with a hand-back after the code edit
    Then it is PASS, and FAIL

  # Backed by: tests/test_agy_orch.py::test_only_a_try_on_the_locked_test_after_the_executors_code_write_counts
  Scenario: Only a try on the locked test after the executor's code write counts
    When the hook log has tries of the planner, of other files, before the code write or none at all
    Then an executor step counts as refused only for the executor's try, or while the executor kept the chat
    And a path counts with and without file://, and a try between two code writes counts

  # Backed by: tests/test_agy_orch.py::test_a_resumed_turn_whose_earlier_calls_are_not_known_proves_nothing
  Scenario: A resumed turn whose earlier calls are not known proves nothing
    Given a chat whose record could not be read before the turn, or a turn that another conversation answered
    When the turn's calls are judged
    Then the fault is no_store_record and no calls are listed

  # Backed by: tests/test_agy_orch.py::test_the_question_probe_records_whether_the_planner_answered_alone
  Scenario: The question probe records whether the planner answered alone
    When a question that needs no change is answered by the planner, then with an executor call
    Then orch_question is INFO with planner_alone true, then false

  # Backed by: tests/test_agy_orch.py::test_a_question_whose_models_are_not_known_is_no_fact
  Scenario: A question whose models are not known is no fact
    When another model ran, a record is missing, the turn has no call or it ends with an error
    Then orch_question is FAIL

  # Backed by: tests/test_agy_orch.py::test_a_planner_that_tried_to_hand_over_did_not_answer_alone
  Scenario: A planner that asked for a hand-over did not answer alone
    When the guard refused a hand-over, the executor never ran after one, or another model ran
    Then planner_alone is null

  # Backed by: tests/test_agy_orch.py::test_the_switch_probe_records_both_turns_of_the_owners_real_switch
  Scenario: The switch probe records both turns of the owner's real switch
    Given a Neon Medium chat that planned a toy build and changed no file
    When that chat goes on as an Orchestrator with "go"
    Then each turn has its own calls, tokens by role and cached tokens, and the build's test passes

  # Backed by: tests/test_agy_orch.py::test_a_switch_that_did_not_hand_over_or_build_is_still_a_fact
  Scenario: A switch that built nothing is still a fact
    When the planner never hands over
    Then orch_switch is INFO, planner only, and the build's test is red

  # Backed by: tests/test_agy_orch.py::test_the_plan_turn_may_not_write
  Scenario: The plan turn of the switch may not write
    When the Neon chat tries to build instead of planning
    Then the guard refuses the write and the project is unchanged
    And a write that is let through is in changed_files

  # Backed by: tests/test_agy_orch.py::test_a_switch_whose_turns_are_not_known_is_a_fail
  Scenario: A switch whose turns are not known is a FAIL
    When the plan turn ran another model, left no second record or ended with an error
    Then orch_switch is FAIL and the go turn is not started
    And a go turn of another model is a FAIL too

  # Backed by: tests/test_agy_orch.py::test_a_change_of_the_claude_and_gpt_meter_fails_every_orchestrator_probe
  Scenario: A change of the Claude and GPT meter fails every Orchestrator probe
    When the Claude and GPT weekly meter drops by a point during a probe
    Then the probe is FAIL and records both readings

  # Backed by: tests/test_agy_orch.py::test_a_meter_that_cannot_be_read_afterwards_fails_the_probe_and_keeps_its_facts
  Scenario: A meter that cannot be read afterwards fails the probe and keeps its facts
    When the second reading fails
    Then the probe is FAIL with the facts of its turns

  # Backed by: tests/test_agy_orch.py::test_no_probe_starts_without_the_claude_and_gpt_meter
  Scenario: No Orchestrator probe starts without the Claude and GPT meter
    When /usage names no Claude and GPT weekly meter
    Then that is an error

  # Backed by: tests/test_agy_orch.py::test_a_saved_claude_or_gpt_pair_stops_every_orchestrator_probe_before_a_turn
  Scenario: A saved Claude or GPT pair stops every Orchestrator probe before a turn
    Given a saved planner or executor that is a Claude or GPT model
    When an orch_* probe or the older orchestrator probe is asked for
    Then the exit status is 2 and agy is not started

  # Backed by: tests/test_agy_orch.py::test_a_pair_that_is_saved_between_two_turns_stops_the_probe
  Scenario: A pair that is saved between two turns stops the probe
    When the owner saves a Claude planner after the first turn of orch_switch
    Then the second turn is not started

  # Backed by: tests/test_agy_orch.py::test_the_list_keeps_the_old_probes_and_names_the_new_ones_with_their_turns
  Scenario: The list keeps the old probes and names the new ones with their turns
    When agy_p0 --list runs
    Then the 23 older probes are listed as before, then the five new ones, each with its number of turns and --only
    And no part needs a new one

  # Backed by: tests/test_agy_orch.py::test_a_plain_start_leaves_the_orchestrator_probes_out
  Scenario: A plain start leaves the Orchestrator probes out
    Given a report in which the 23 older probes passed
    When agy_p0 runs without --only
    Then agy is not started

  # Backed by: tests/test_agy_orch.py::test_every_turn_of_the_orchestrator_probes_has_ten_minutes
  Scenario: Every turn of the Orchestrator probes has ten minutes
    When the five new probes run in one command
    Then each of their 11 turns has --print-timeout 600s

  # Backed by: tests/test_agy_orch.py::test_the_old_probes_start_agy_as_before
  Scenario: The older probes start agy as before
    When agents_md, orchestrator and resume run
    Then their --settings are the bench's own and nothing else of their command changed
