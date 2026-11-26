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
    Then the run directory and that folder are readable, nothing else is, and the folder is not writable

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
    Then it was a git repository with the harness markers and a bench identity, and it and its policy are gone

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
