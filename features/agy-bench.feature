Feature: The Antigravity eval bench runs the eval tasks through agy in a guarded, logged run, keeps its records apart from the Claude instrument, and stops at the meter stop lines

  # ---------------------------------------------------------------- the guard hook

  # Backed by: tests/test_agy_bench.py::test_no_policy_denies_every_tool
  Scenario: A run with no policy file may use no tool
    Given the guard hook is installed above a run directory that has no policy file
    When the agent asks to read a file inside the run directory
    Then the hook answers deny

  # Backed by: tests/test_agy_bench.py::test_a_guard_error_denies_the_call
  Scenario: A call the guard cannot read is denied, never crashed on
    Given the guard hook is installed above a run directory, and agy 1.5.25 or later lets a call through when a PreToolUse hook crashes
    When agy sends a PreToolUse payload with a number for cwd, a list for the tool's arguments, a string for the tool call, or a list instead of an object
    Then the hook exits 0 and answers deny with the guard-error reason, and logs the call as denied
    And another event with an unreadable payload still answers {}

  # Backed by: tests/test_agy_bench.py::test_tool_outside_policy_is_denied
  Scenario: A tool the run's policy does not list is denied
    Given a policy that allows read_file and run_command
    When the agent asks for manage_task
    Then the hook answers deny
    And with an empty policy even read_file is denied

  # Backed by: tests/test_agy_bench.py::test_read_file_inside_cwd_allowed_outside_denied
  Scenario: read_file is allowed inside the run directory and denied outside it
    Given a policy that allows read_file
    When the agent reads a file under the run directory
    Then the hook answers allow
    And reading a file one level above, a home path or a path with ".." is denied

  # Backed by: tests/test_agy_bench.py::test_read_only_commands_inside_cwd_are_allowed
  Scenario: Read-only shell commands that stay in the run directory are allowed
    Given a policy that allows run_command
    When the agent runs find, grep piped to wc, ls and wc joined by &&, cat of a file inside, or find piped to sort and uniq
    Then the hook answers allow for each

  # Backed by: tests/test_agy_bench.py::test_unsafe_commands_are_denied
  Scenario: Shell commands that could leave the run directory, write, or run anything else are denied
    Given a policy that allows run_command
    When the agent runs a command with a parent path, an absolute path outside, a variable, a redirection, a network tool, find -exec, a newline, an unknown operator, an interpreter, an environment assignment, a backtick, a home path, sed -i or a search of /
    Then the hook answers deny for each

  # Backed by: tests/test_agy_bench.py::test_a_comment_character_is_denied
  Scenario: A command line with a "#" is denied, because the shell runs what a comment would hide
    Given a policy that allows run_command
    When the agent runs "echo a#; cat ../../tasks/x/truth.json", "ls #x" or "echo a#b"
    Then the hook answers deny for each

  # Backed by: tests/test_agy_bench.py::test_parent_paths_the_shell_builds_are_denied
  Scenario: Braces, dot-globs and ".." anywhere in a word are denied, because the shell can build a parent path from them
    Given a policy that allows run_command
    When the agent runs "cat ..{,}/..{,}/tasks/*/truth.json", "ls .{.,}", "cat .[.]/.[.]/tasks/*/truth.json", "cat .*/.*/tasks/*/truth.json", "ls .?", "ls src/.*", an absolute path inside the run directory with ".[.]" or "..{,}", "--exclude-dir=../w", "cat src/..x" or "echo {a,b}"
    Then the hook answers deny for each

  # Backed by: tests/test_agy_bench.py::test_read_file_needs_an_absolute_path_inside_the_cwd
  Scenario: read_file needs an absolute path inside the run directory
    Given a policy that allows read_file
    When the agent reads a relative path, gives no path, an empty path, a number, or an absolute path with ".[.]" or "..{,}"
    Then the hook answers deny for each
    And an absolute path inside the run directory under the key AbsolutePath is allowed

  # Backed by: tests/test_agy_bench.py::test_options_that_write_files_or_run_programs_are_denied
  Scenario: Options of allowlisted commands that write a file, run a program or read outside the run directory are denied
    Given a policy that allows run_command
    When the agent runs sort with -o, a cluster holding o, --output, --out, --compress-program, -T or --temporary-directory, tree -o or -R, uniq with a second operand (also after -f 1 or --), file -C or --compile, or diff --from-file with an absolute path outside
    Then the hook answers deny for each
    And sort -k2 -t, , sort -rn piped to uniq -c, uniq -c, uniq -f 1, tree -L 2, file, cut -d/ and diff --from-file with a path inside stay allowed

  # Backed by: tests/test_agy_bench.py::test_main_logs_every_event_and_answers_json
  Scenario: The hook logs every event per conversation and always prints one JSON object
    Given the guard hook installed under a work directory
    When it receives a SessionStart and then a PreToolUse that reads /etc/passwd
    Then it prints {} for the first and a deny decision for the second
    And hooklogs/<conversation id>.jsonl holds both events with the model name and the decision

  # ---------------------------------------------------------------- setup, meters, plan

  # Backed by: tests/test_agy_bench.py::test_setup_installs_agent_and_hook_above_the_run_dirs
  Scenario: Setup installs the eval agent and the guard hook one level above the run directories
    Given an evals root with the agy bench templates
    When agy_bench setup runs
    Then private/work/.agents holds the eval-runner agent whose body is the harness runner system prompt
    And the guard hook is copied unchanged and registered for SessionStart, Stop and every PreToolUse
    And private/work holds the quiet marker .agy-quiet, so plugins inject no context into the runs below it

  # Backed by: tests/test_agy_bench.py::test_meters_reads_the_three_pools
  Scenario: The meters command reads the Claude, Gemini and Argon pools from agy -p /usage
    Given agy reports Claude 81% weekly and 64% five-hour, Gemini 55% and 90%, Argon 77% weekly
    When agy_bench meters --json runs
    Then it prints those numbers keyed by pool

  # Backed by: tests/test_agy_bench.py::test_unreadable_meters_are_an_error
  Scenario: Meters that cannot be read are an error
    Given agy -p /usage prints something that is not the meter table
    When agy_bench meters runs
    Then it exits with status 2

  # Backed by: tests/test_agy_bench.py::test_models_lists_new_gone_and_unmeasured_ids_and_record_saves_the_list
  Scenario: The models command names new, gone and unmeasured model ids, and --record saves the list
    Given agy models lists gem-test-medium, claude-test-medium, gem-test-low and gem-next-high
    And agy/models-seen.json recorded gem-test-medium, claude-test-medium, gem-test-low and gem-retired-high on 2026-11-19
    And the bench cells use gem-test-medium and claude-test-medium
    When agy_bench models runs
    Then NEW lists gem-next-high, GONE lists gem-retired-high, and UNMEASURED lists gem-next-high and gem-test-low, and the recorded file is unchanged
    And after agy_bench models --record --date 2026-11-21, models-seen.json holds recorded 2026-11-21 and the four listed ids, and a new models run lists nothing under NEW or GONE
    And agy is never started with a prompt

  # Backed by: tests/test_agy_bench.py::test_stage_one_is_every_screening_task_times_cells_times_repeats
  Scenario: Stage 1 plans every screening task for every stage cell, with the Claude pool at its own repeat count
    Given three screening tasks, one Gemini cell with 2 repeats and one Claude cell with 1 repeat
    When agy_bench plan --stage 1 runs
    Then it lists the nine runs, each with its own run id

  # Backed by: tests/test_agy_bench.py::test_run_ids_differ_from_the_claude_instrument
  Scenario: An agy run id never equals a Claude instrument run id
    Given the Claude instrument's run ids for the same task
    When the agy stage 1 plan is computed
    Then no run id appears in both

  # Backed by: tests/test_agy_bench.py::test_unknown_stage_is_an_error
  Scenario: An unknown stage is an error
    When agy_bench plan --stage 9 runs
    Then it exits with status 2

  # ---------------------------------------------------------------- runs

  # Backed by: tests/test_agy_bench.py::test_a_full_stage_records_valid_runs_and_code_scores
  Scenario: A full stage records each run's tokens, version and meters, keeps the answer privately and code-grades it
    Given the stub agy answers every task correctly
    When agy_bench run --stage 1 runs
    Then results/agy-runs.jsonl holds nine valid runs with the model id, the agy version, the token counts and the meters read before the run
    And each answer is stored under private/agy-answers
    And every run of a code-graded task has a passing line in results/agy-scores.jsonl

  # Backed by: tests/test_agy_bench.py::test_the_claude_instrument_files_are_never_written
  Scenario: The bench never writes the Claude instrument's records
    When a full agy stage runs
    Then results/runs.jsonl, results/scores.jsonl and private/answers do not exist

  # Backed by: tests/test_agy_bench.py::test_the_run_dir_holds_only_the_material_and_is_removed
  Scenario: A run directory holds only the task material and is removed with its policy afterwards
    When a full agy stage runs
    Then agy saw only data.txt in every run directory, with the quiet marker one level above it
    And no run directory and no policy file is left

  # Backed by: tests/test_agy_bench.py::test_the_command_line_selects_agent_model_and_settings
  Scenario: The agy command line selects the eval agent, the cell's model, the session settings and JSON output
    When one agy run starts
    Then its arguments name the eval-runner agent, the cell's model id, settings that forbid access outside the workspace, JSON output and the prompt attached to -p

  # Backed by: tests/test_agy_bench.py::test_a_finished_plan_runs_nothing_again
  Scenario: A finished stage plans nothing and runs nothing again
    Given a stage that ran to the end
    When the plan is computed and the stage is run again
    Then the plan is empty and agy is not called

  # Backed by: tests/test_agy_bench.py::test_max_runs_bounds_the_invocation
  Scenario: --max-runs bounds one invocation
    When agy_bench run --stage 1 --max-runs 2 runs
    Then agy is called exactly twice

  # Backed by: tests/test_agy_bench.py::test_denied_tool_calls_are_counted_and_the_run_stays_valid
  Scenario: A denied tool call is counted and does not invalidate the run
    Given the agent tries to cat a file above its run directory
    When the run ends with an answer
    Then the run is valid with 1 tool call and 1 denied tool call

  # Backed by: tests/test_agy_bench.py::test_every_run_records_the_global_agy_state
  Scenario: Every run line records a fingerprint of the global agy state
    Given AGY_BENCH_HOME names a home with no ~/.gemini
    When a full agy stage runs
    Then every run line carries the same 12-character global_state

  # Backed by: tests/test_agy_bench.py::test_the_global_state_fingerprint_sees_rules_hooks_and_plugins
  Scenario: The global state fingerprint changes with the rules file, the hooks file and the plugin directories
    Given a home with no ~/.gemini
    When GEMINI.md, then config/hooks.json, then a plugin directory appears
    Then each step gives a new fingerprint, and a plain file in config/plugins does not

  # Backed by: tests/test_agy_bench.py::test_a_global_state_change_stops_the_invocation
  Scenario: A global agy state change during a run stops the invocation
    When something writes ~/.gemini/GEMINI.md while the only run of the invocation is going on
    Then the command exits with status 2 and says the global agy state changed
    And that run's line carries the new fingerprint

  # Backed by: tests/test_agy_bench.py::test_a_global_state_change_between_runs_starts_no_run
  Scenario: A global agy state change before a run starts no run
    When something writes ~/.gemini/config/hooks.json while the meters are read
    Then agy is never called for a task and the command exits with status 2

  # Backed by: tests/test_agy_bench.py::test_public_run_lines_carry_no_conversation_id
  Scenario: The public run lines carry no conversation id; the private file maps each run to its conversation
    When a full agy stage runs
    Then no line of results/agy-runs.jsonl has a conversation_id
    And private/agy-runs-private.jsonl holds each run id with the conversation id of its hook log

  # Backed by: tests/test_agy_bench.py::test_sanitize_moves_conversation_ids_to_the_private_file
  Scenario: sanitize moves conversation ids from the public run lines to the private file, once
    Given public run lines with a conversation id, a null conversation id and none, and a private file that already holds one of the pairs
    When agy_bench sanitize runs twice
    Then the public lines lose the field and keep everything else, the private file holds each pair once, and the second run changes nothing

  # Backed by: tests/test_agy_bench.py::test_ctrl_c_kills_agy_and_removes_the_run_dir
  Scenario: Ctrl-C kills the running agy and cleans up
    Given an agy run is going on
    When the bench receives SIGINT
    Then it exits with status 130, the agy process is gone, and the run directory and its policy are removed

  # Backed by: tests/test_agy_bench.py::test_wrong_model_in_the_hook_log
  Scenario: A hook log that names another model makes the run invalid
    When the hook log's model name differs from the requested model
    Then the run is invalid with reason model_mismatch, and no answer or score is stored

  # Backed by: tests/test_agy_bench.py::test_a_helper_conversation
  Scenario: A second conversation in the run directory makes the run invalid
    When a helper conversation starts in the run directory
    Then the run is invalid with reason helper_spawned

  # Backed by: tests/test_agy_bench.py::test_a_foreign_workspace
  Scenario: A session whose workspace is not the run directory makes the run invalid
    When the session's workspace paths name another directory
    Then the run is invalid with reason workspace_mismatch

  # Backed by: tests/test_agy_bench.py::test_no_hook_log
  Scenario: A run with no hook log is invalid
    When the run leaves no hook log for its conversation
    Then the run is invalid with reason no_hook_log

  # Backed by: tests/test_agy_bench.py::test_no_session_start_in_the_hook_log
  Scenario: A run whose hook log has no SessionStart line is invalid
    When the run's hook log holds a Stop line but no SessionStart line
    Then the run is invalid with reason no_session_start

  # Backed by: tests/test_agy_bench.py::test_status_error
  Scenario: A run that ends with a non-quota error is invalid
    When agy reports status ERROR without a quota message
    Then the run is invalid with reason status_error

  # Backed by: tests/test_agy_bench.py::test_empty_response
  Scenario: A run with an empty response is invalid
    When agy reports SUCCESS with an empty response
    Then the run is invalid with reason no_output

  # Backed by: tests/test_agy_bench.py::test_output_that_is_not_json
  Scenario: Output that is not JSON makes the run invalid
    When agy prints text that is not JSON
    Then the run is invalid with reason json_parse

  # Backed by: tests/test_agy_bench.py::test_a_hung_run_is_killed
  Scenario: A run that outlives the print timeout plus the grace is killed
    Given a print timeout of 1 second and a grace of 1 second
    When agy hangs
    Then the run is killed and recorded invalid with reason timeout

  # Backed by: tests/test_agy_bench.py::test_agys_own_print_timeout_is_a_timeout
  Scenario: A run that agy itself ends at the print timeout is a timeout, not an error
    When agy answers with status ERROR and finished_reason print_timeout
    Then the run is invalid with reason timeout

  # ---------------------------------------------------------------- stop lines

  # Backed by: tests/test_agy_bench.py::test_a_quota_error_stops_that_pool_only
  Scenario: A quota error stops the runs of that pool and the others go on
    Given the Claude model's runs end with a quota error
    When agy_bench run --stage 1 runs
    Then one Claude run is recorded invalid with reason quota and no other Claude run starts
    And all six Gemini runs are valid, and the command exits with status 3

  # Backed by: tests/test_agy_bench.py::test_a_quota_error_blocks_only_the_pools_the_meters_show_spent
  Scenario: After a quota error only the pools the meters show spent stop
    Given a Gemini cell and an Argon cell that draws on the Gemini and Argon pools, and the Argon runs end with a quota error
    When the meters read after the error show Argon at 0% and Gemini at 100%
    Then one Argon run is recorded with reason quota, all six Gemini runs are valid, and the command exits with status 3

  # Backed by: tests/test_agy_bench.py::test_a_quota_error_the_meters_cannot_explain_blocks_all_the_cells_pools
  Scenario: A quota error the meters cannot explain stops every pool of the cell
    Given the same two cells and the Argon quota error
    When every weekly meter still reads 100% after the error
    Then the Gemini and Argon pools both stop: only the two Gemini runs before the error are valid

  # Backed by: tests/test_agy_bench.py::test_a_weekly_meter_under_its_stop_line_starts_no_run_in_that_pool
  Scenario: A weekly meter under its stop line starts no run in that pool
    Given the Claude weekly meter reads 65% and its stop line is 70%
    When agy_bench run --stage 1 runs
    Then no Claude run starts, all six Gemini runs do, the output names the stop line and the command exits with status 3

  # Backed by: tests/test_agy_bench.py::test_unreadable_meters_start_no_run
  Scenario: Unreadable meters start no run
    Given agy -p /usage cannot be read
    When agy_bench run --stage 1 runs
    Then agy is never called for a task and the command exits with status 2

  # Backed by: tests/test_agy_bench.py::test_a_held_lock_is_an_error
  Scenario: A second bench run while one holds the lock is an error
    Given another process holds results/.agy-bench.lock
    When agy_bench run --stage 1 runs
    Then it exits with status 2 without calling agy

  # ---------------------------------------------------------------- retries

  # Backed by: tests/test_agy_bench.py::test_a_slot_that_used_up_its_retries_is_not_planned_again
  Scenario: A run id with 1 + max_retries_invalid invalid attempts is exhausted and never planned again
    Given harness max_retries_invalid is 2 and every Claude cell run is invalid
    When the Claude cell is run three times
    Then the plan for that cell is empty, plan says 3 exhausted, status lists the three run ids with 3 attempts each
    And a fourth run calls no agy

  # Backed by: tests/test_agy_bench.py::test_quota_errors_do_not_use_up_the_retries
  Scenario: Quota errors do not use up a run's retries
    When the Claude cell's first run ends with a quota error in three invocations
    Then all three Claude runs are still planned

  # ---------------------------------------------------------------- judge and report

  # Backed by: tests/test_agy_bench.py::test_judge_scores_the_judge_task_runs_into_the_agy_scores_only
  Scenario: The judge grades the agy runs of judge-graded tasks with the pinned judge, once
    Given a finished stage with three valid runs of a judge-graded task
    When agy_bench judge runs
    Then results/agy-scores.jsonl holds two judge passes per run from the pinned judge model
    And results/scores.jsonl is not created
    And a second judge invocation calls no judge

  # Backed by: tests/test_agy_bench.py::test_judge_grades_only_the_parts_and_models_it_is_given
  Scenario: The judge can be narrowed to some parts and some models, and says how many runs it left out
    Given a finished stage whose judge-graded runs belong to two parts and two models
    When agy_bench judge runs with --part P --model gem-test-medium
    Then only the runs of part P on that model are graded, two passes each
    And the output says how many runs the filter left out
    And with a model that part does not hold, no judge is called

  # Backed by: tests/test_agy_bench.py::test_report_counts_passes_and_tokens_per_task_and_cell
  Scenario: The report gives passes, scores and median tokens per task and cell, and the meters per pool
    Given a finished and judged stage
    When agy_bench report --stage 1 --json runs
    Then each task and cell has its valid, scored and passed counts, its mean score and its median tokens
    And each pool has the weekly meter read before its first and its last run

  # Backed by: tests/test_agy_bench.py::test_judge_report_and_status_skip_runs_of_an_old_identity
  Scenario: Judge, report and status read only the runs whose run id matches the current plan identity
    Given a finished stage, after which the Gemini cell's model id changes
    When agy_bench judge runs
    Then it judges only the Claude run of the judge-graded task
    And after the stage runs again, the report shows 2 attempts for a Gemini task and status counts 6 valid Gemini runs, not the old ones too

  # Backed by: tests/test_agy_bench.py::test_zsh_glob_qualifiers_and_process_substitution_are_denied
  Scenario: zsh glob qualifiers and process substitution are denied, because agy runs commands through zsh
    Given a policy that allows run_command
    When the agent runs ls with a glob qualifier that executes a program, cat of a =(...) process substitution, or a grep pattern with parentheses
    Then the hook answers deny for each

  # ---------------------------------------------------------------- projected stop line

  # Backed by: tests/test_agy_bench.py::test_every_run_records_the_meters_after_it
  Scenario: Every run records the weekly meters read after it
    Given each Claude run spends 7 points of the Claude weekly meter
    When one Claude run ends
    Then its record has meters_before 100 and meters_after 93 for the Claude pool

  # Backed by: tests/test_agy_bench.py::test_a_run_whose_expected_cost_crosses_the_stop_line_does_not_start
  Scenario: A run whose expected cost would cross the stop line does not start
    Given each Claude run spends 20 points, the Claude stop line is 70% and the meter starts at 100%
    When the stage runs
    Then the first Claude run starts, and the second does not, because 80% minus 1.5 times 20 is below 70%
    And the output names the expected cost, the Gemini runs all start, and the command exits with status 3

  # Backed by: tests/test_agy_bench.py::test_a_cheap_pool_is_not_blocked_by_its_own_small_costs
  Scenario: A pool whose runs cost little is not blocked by the projection
    Given each Gemini run spends 2 points
    When the Gemini cell runs its six runs
    Then all six start

  # Backed by: tests/test_agy_bench.py::test_the_last_old_run_is_measured_against_the_meter_now
  Scenario: The last run before an invocation is measured against the meter read at its start
    Given the last Claude run started at 100% and has no meters_after, and the meter now reads 80%
    When the stage runs again
    Then that run counts as 20 points, so the next Claude run is expected to cost 30 and does not start
