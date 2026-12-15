Feature: The split bench compares one test writer with split test writing and applies the registered rules

  evals/probes/split_bench.py is the tool of evals/results/PREREGISTERED-2026-12-15-split-tests.md: the version
  check, a split set (step S writes scenarios and acceptance tests, step U unit tests, step R resumes S's session
  to review them), coding against a named suite, the spend stop and the round projection, the version rule, the
  Antigravity overlap note, fit and cross. evals/probes/split_bench_analysis.py applies the rules to the public
  records split-runs.jsonl and code-runs.jsonl. The model steps run against tests/fixtures/code_fake_claude.py,
  a stub claude that writes files as each test scripts it and returns a session id; test runs are real
  sandboxed pytest runs on a tiny project in a temp folder. The analysis tests build synthetic record lines.
  No test calls a model or reaches the network.

  # Backed by: tests/test_split_bench.py::test_public_line_refuses_text_unknown_keys_and_unknown_words
  Scenario: The public record refuses text, unknown keys and words outside its vocabularies
    Given a model line of step R with a path as its suite, or resume "lukewarm", or a gap written as text
    When the line is checked before it is written to split-runs.jsonl
    Then it is refused, and a line with fixed words and numbers is accepted

  # Backed by: tests/test_split_bench.py::test_plan_prints_every_steps_projection_and_the_rounds_with_no_model
  Scenario: Plan prints every step's projected cost and the rounds with no model call
    Given an empty record
    When plan runs
    Then code-01's set reads $0.844 + $0.328 + $0.443 + $0.015 = $1.630
    And round 3 ends at $45.85 and fits, and round 4 ends at $60.41 and fits under the $93.50 stop
    And no claude process starts

  # Backed by: tests/test_split_bench.py::test_max_usd_above_the_stop_is_refused
  Scenario: A spend stop above $93.50 is refused
    Given --max-usd 93.51
    When plan, version-check or run starts
    Then it ends with error max_usd_above_stop and no claude process starts

  # Backed by: tests/test_split_bench.py::test_version_check_runs_two_fresh_opus_step_t_runs_and_is_valid_inside_the_band
  Scenario: The version check runs two fresh Opus step-T runs and is valid inside the band
    Given stored opus-5-5@high step-T runs of $0.25 on code-01 and code-05
    When version-check runs and each fresh run costs $0.30
    Then two step-T processes of Opus run, one per task, and the band is $0.188 to $0.312
    And the version check says valid

  # Backed by: tests/test_split_bench.py::test_version_check_outside_the_band_is_not_valid_and_no_round_starts
  Scenario: A version check outside the band is not valid and no round starts
    Given a fresh run of $0.32 against a stored mean of $0.25
    When version-check ends
    Then it exits 1 with "not valid"
    And run --round 1 ends with error version_check_failed and starts no process

  # Backed by: tests/test_split_bench.py::test_no_round_starts_before_the_version_check
  Scenario: No round starts before the version check
    Given no version-check line in the record
    When run --round 1 starts
    Then it ends with error version_check_missing and starts no process

  # Backed by: tests/test_split_bench.py::test_a_split_set_runs_s_u_and_r_in_one_folder_and_r_resumes_the_session_of_s
  Scenario: A split set runs S, U and R in one folder and R resumes the session of S
    Given a valid version check and the stored one-writer suites
    When run --round 1 --task code-01 makes split set 1
    Then S runs Opus, U Sonnet and R Opus in the same working folder
    And R runs with --resume and the session id of S, without --no-session-persistence, and S persists its session
    And R's line says resume warm with a gap under 300 s
    And the coder (Haiku medium) gets the .feature file, the acceptance test and the unit test

  # Backed by: tests/test_split_bench.py::test_round_1_codes_each_stored_one_writer_suite_twice_before_the_split_set
  Scenario: Round 1 codes each stored one-writer suite twice before the split set
    Given stored suites opus-5-5@high#1 and #2, one of them not fit
    When run --round 1 --task code-01 runs
    Then the processes run in the order B, B, B, B, S, U, R, B
    And coding runs 1 and 2 use suite #1 and runs 3 and 4 suite #2
    And a second invocation starts nothing

  # Backed by: tests/test_split_bench.py::test_step_s_scenarios_must_be_named_by_an_acceptance_test_and_the_acceptance_tests_red
  Scenario: Step S needs every scenario named by an acceptance test and acceptance tests that are red
    Given step S writes two scenarios and names one, then names both with tests that pass on start
    When its checks run
    Then try 2 is told which scenario is not named and try 3 that the tests did not fail
    And the scenarios check of try 1 is fail with 2 scenarios and 1 not named

  # Backed by: tests/test_split_bench.py::test_the_scenarios_check_reads_scenario_lines_and_comment_lines
  Scenario: The scenarios check reads Gherkin scenario lines and "Scenario:" comment lines
    Given a feature with a commented-out scenario, a Scenario Outline and an Example
    When acceptance test files name them in comment lines with other letter case and spacing
    Then only runnable files with "acceptance" in the name count, and the names match ignoring case and spaces

  # Backed by: tests/test_split_bench.py::test_step_s_keeps_test_and_feature_files_and_reverts_every_other_change
  Scenario: Step S keeps test files and .feature files in features/ and reverts every other change
    Given step S also changes mod.py, adds notes.txt, features/readme.txt and docs/x.feature
    When its try is settled
    Then those four changes are reverted and counted as files_dropped 4

  # Backed by: tests/test_split_bench.py::test_step_u_works_with_the_scenarios_locked_and_must_leave_red_unit_tests
  Scenario: Step U works with the scenarios locked and must leave red unit tests
    Given step U edits the acceptance test and pytest.ini, then writes a unit test that passes on start
    When its checks run
    Then the locked files are put back, the try is locked_changed and the next try names them
    And a unit test that is not red gets another try, and the third try's red unit test is kept

  # Backed by: tests/test_split_bench.py::test_step_r_may_change_add_or_delete_unit_tests_only
  Scenario: Step R may change, add or delete unit tests only
    Given step R changes one unit test, adds one, deletes one, and edits the acceptance test and mod.py
    When its process ends
    Then the acceptance test and mod.py are put back (files_dropped 2) and unit_changed is 3

  # Backed by: tests/test_split_bench.py::test_a_resume_after_the_cache_life_is_cold_and_the_set_stays_whole
  Scenario: A resume more than 300 s after S ended is cold and the set stays whole
    Given a clock on which R starts more than 300 s after S's last process ended
    When R runs
    Then it still resumes S's session, its line says resume cold, and the set is stored and coded

  # Backed by: tests/test_split_bench.py::test_with_no_session_id_step_r_runs_fresh_with_the_brief
  Scenario: With no session id step R runs fresh with the brief
    Given step S's last process returned no session id
    When R runs
    Then it has no --resume, its prompt starts with the brief, and its line says resume fresh

  # Backed by: tests/test_split_bench.py::test_the_coder_of_a_split_set_sees_the_feature_files_locked
  Scenario: The coder of a split set sees the .feature files, locked
    Given a stored split set
    When the coder edits features/mul.feature
    Then the file is put back, the try is locked_changed, and the next try names it

  # Backed by: tests/test_split_bench.py::test_no_model_process_starts_once_the_spend_reaches_the_stop
  Scenario: No model process starts once the spend reaches the stop
    Given a record that holds $0.50 and --max-usd 0.6
    When a coding try costs $0.25
    Then no second process starts and run exits 3 with the spend stop at $0.75 of $0.60

  # Backed by: tests/test_split_bench.py::test_a_round_whose_projection_does_not_fit_under_the_stop_does_not_start
  Scenario: A round whose projection does not fit under the stop does not start
    Given a spend of $0.50 and round 1 on code-01 projected at $1.69
    When run --round 1 --task code-01 --max-usd 2.18 starts
    Then it exits 3, says nothing started, and no claude process starts

  # Backed by: tests/test_split_bench.py::test_rounds_run_in_order
  Scenario: Rounds run in order
    Given round 1 not made on code-01
    When run --round 2 --task code-01 starts
    Then it ends with error round_order, and --round 5 ends with error round_invalid

  # Backed by: tests/test_split_bench.py::test_round_2_makes_split_set_2_once_round_1_is_stored
  Scenario: Round 2 makes split set 2 once round 1 is stored
    Given round 1 stored on code-01
    When run --round 2 --task code-01 runs
    Then S, U, R and the coder run once, every split line says round 2, run 2 and suite split#2
    And set 2 and its coding run are stored, set 1 is untouched, and a second invocation starts nothing

  # Backed by: tests/test_split_bench.py::test_an_api_error_cuts_the_set_and_the_next_invocation_makes_it_again_from_step_s
  Scenario: Three API errors in step S, U or R cut the set and the next invocation makes it again from step S
    Given step S, U or R answers with an API error (status 529) three times
    When run ends
    Then it exits 4, no later step and no coder runs, and the set is not stored
    And an API error in step R stays an API error, not a failed resume
    And status prints the spend of the set cut and not yet made again
    And the next invocation starts again at step S, after which plan counts that spend as made again

  # Backed by: tests/test_split_bench.py::test_the_spend_stop_between_steps_stores_no_set_and_the_next_invocation_makes_it_again
  Scenario: The spend stop between steps S, U and R stores no set and the next invocation makes it again
    Given a round whose projection fits under --max-usd 0.6
    When step S, or step U, takes the spend past $0.60
    Then the next step does not start, run exits 3, and neither the set nor its coding run is stored
    And status prints that step's spend on 1 unit cut and not yet made again
    And with a higher stop the next invocation makes the set again from step S

  # Backed by: tests/test_split_bench.py::test_a_resume_that_never_ran_stops_the_command_and_stores_no_set
  Scenario: A resume that never ran stops the command and stores no set
    Given step R's resume answers "No conversation found" with no JSON, or text that is not JSON, or is_error with no output and no API status
    When step R ends
    Then its one line says resume failed, valid false and infra false, with no retry and no wait
    And the set is neither stored nor coded, and run ends with error resume_failed for code-01
    And the next invocation makes the set again from step S

  # Backed by: tests/test_split_bench.py::test_an_invalid_review_that_ran_is_stored_as_the_one_review
  Scenario: An invalid review that ran is stored as the one review
    Given step R resumes the session and its answer is a refusal
    When step R ends
    Then its line says resume warm and valid false, and the set is stored and coded with no retry

  # Backed by: tests/test_split_bench.py::test_a_check_infra_test_run_stops_the_command_and_stores_nothing
  Scenario: A check_infra test run in step S, step U or the coder stops the command and stores nothing
    Given the test runner fails to start on step S's, step U's or the coder's check
    When that check comes back check_infra
    Then run ends with error check_infra, no further process starts, and the set or the coding run is not stored
    And the private record keeps the runner's detail, and once the runner works the next invocation stores them

  # Backed by: tests/test_split_bench.py::test_a_command_that_writes_records_takes_evalkits_lock
  Scenario: A command that writes records takes evalkit's lock
    Given evalkit's lock is held
    When run, version-check, fit or cross starts
    Then it ends with error locked and no claude process starts

  # Backed by: tests/test_split_bench.py::test_the_installed_version_is_recorded_and_a_change_stops_the_next_invocation
  Scenario: The installed Claude Code version is recorded and a change stops the next invocation
    Given version-check ran on 2.1.347 and every model line records cli_version 2.1.347
    When claude --version says 2.1.348 and run starts
    Then it ends with error version_changed and no claude process starts

  # Backed by: tests/test_split_bench.py::test_a_version_change_during_an_invocation_stops_before_the_next_process
  Scenario: A version change during an invocation stops before the next process
    Given claude --version changes after the first process
    When the next process would start
    Then none starts and run ends with error version_changed

  # Backed by: tests/test_split_bench.py::test_every_process_runs_with_the_advisor_and_the_automatic_updater_off
  Scenario: Every process runs with the advisor and the automatic updater off
    Given CLAUDE_CODE_DISABLE_ADVISOR_TOOL is 0 in the parent
    When the eight processes of round 1 on code-01 run
    Then each child has DISABLE_AUTOUPDATER 1 and CLAUDE_CODE_DISABLE_ADVISOR_TOOL 1
    And a cell that names an advisor ends the command with error advisor_cell

  # Backed by: tests/test_split_bench.py::test_every_model_line_notes_whether_an_antigravity_unit_was_running
  Scenario: Every model line notes whether an Antigravity unit was running
    Given the process listing shows "agy_s.py run" or the pinned agy-bin folder
    When a model process runs
    Then its line says agy_overlap true; an unrelated listing gives false and an unreadable one null

  # Backed by: tests/test_split_bench.py::test_the_overlap_watch_reads_the_process_listing_during_the_process
  Scenario: The overlap note also reads the process listing while the process runs
    Given an Antigravity unit that starts after a model process started and ends before it ends
    When the listing is read at the start, every poll interval (15 s; 0.01 s in the test) and at the end
    Then the process is noted as overlapping, and with no unit running it is not

  # Backed by: tests/test_split_bench.py::test_analyze_applies_the_rules_to_this_tools_two_records
  Scenario: analyze applies the rules to this tool's two records
    Given a version check of $0.25 against a stored mean of $0.25 and no split set
    When split_bench analyze runs, with and without --json
    Then it reads the tool's split record and its record of 2026-11-14, says the version check is valid, and exits 3 while pending

  # Backed by: tests/test_split_bench.py::test_fit_scores_every_split_suite_and_cross_runs_the_fit_ones_on_the_stored_copies
  Scenario: Fit scores every split suite and cross runs the fit ones on the stored copies
    Given a fit split suite, an unfit one, three changed copies of arms A and C and one unchanged copy
    When fit and then cross run
    Then 1 of 2 suites is fit and cross runs 3 pairs of the fit suite only, once

  # Backed by: tests/test_split_bench.py::test_no_private_text_reaches_the_public_record_or_the_terminal
  Scenario: No private text reaches the public record or the terminal
    Given a brief and scenario names that hold a marker
    When a split set runs
    Then the marker and the paths appear in the private attempts.jsonl only

  # Backed by: tests/test_split_bench_analysis.py::test_version_check_is_valid_inside_the_band_not_valid_outside_and_pending_without_a_run
  Scenario: The version check is valid inside 0.75 to 1.25 times the stored mean
    Given stored step-T runs of $1.00
    When the fresh runs cost $1.25, $1.26, $0.74 or are missing
    Then the check is valid, not valid, not valid, pending

  # Backed by: tests/test_split_bench_analysis.py::test_wr_fit_counts_fit_suites_and_wr_all_adds_an_unfit_suite_against_every_correct_copy
  Scenario: WR-fit counts fit suites and WR-all adds an unfit suite against every correct copy
    Given 11 fit one-writer suites with 2 correct copies each, one wrong rejection, and 1 unfit suite
    When the analysis reads the records
    Then WR-fit is 1 of 22 and WR-all is 3 of 24

  # Backed by: tests/test_split_bench_analysis.py::test_rule_1_drops_the_split_when_it_is_worse_on_quality
  Scenario: Rule 1 drops the split when it is worse on quality
    Given a correct share 11 points below, 2 of 19 finished runs escaped, WR-all 20.6% or WR-fit 15% on 20 pairs
    When the rules are applied
    Then the verdict is DROP by rule 1, and exactly 10 points below or 1 in 10 escaped is not

  # Backed by: tests/test_split_bench_analysis.py::test_rule_2_replaces_at_a_25_percent_saving_with_wr_fit_at_most_10_percent_on_10_pairs
  Scenario: Rule 2 replaces at a 25% saving with WR-fit at most 10% on at least 10 pairs
    Given K(split) at 0.75 times K(one writer) and WR-fit 1 of 10
    When the rules are applied
    Then the verdict is REPLACE, and at 0.76 times or with 9 pairs it is TRIAL

  # Backed by: tests/test_split_bench_analysis.py::test_rule_3_keeps_the_split_as_a_trial_by_cost_or_by_quality_at_most_twice_the_cost
  Scenario: Rule 3 keeps the split as a trial by cost or by quality at most twice the cost
    Given K(split) at 1.25 times, or WR-all 5 points below at 2.0 times
    When the rules are applied
    Then the verdict is TRIAL, and at 2.01 times or WR-all only 4.3 points below it is DROP

  # Backed by: tests/test_split_bench_analysis.py::test_rule_4_drops_otherwise_and_no_correct_split_run_has_no_cost
  Scenario: Rule 4 drops the split otherwise
    Given K(split) at 1.3 times and WR-all equal to the one writer's
    When the rules are applied
    Then the verdict is DROP by rule 4

  # Backed by: tests/test_split_bench_analysis.py::test_rule_0_caps_the_result_at_trial_with_fewer_than_three_rounds
  Scenario: Rule 0 caps the result at TRIAL with fewer than three rounds
    Given a REPLACE result with two split rounds made
    When the rules are applied
    Then the verdict is TRIAL, capped by rule 0

  # Backed by: tests/test_split_bench_analysis.py::test_a_k_ratio_between_1_9_and_2_1_is_reported_at_the_edge
  Scenario: A K ratio between 1.9 and 2.1 is reported at the edge
    Given a K ratio of 1.9, 2.0 or 2.1
    When the result is printed
    Then it says "at the edge, inside the noise"; at 1.89 it does not

  # Backed by: tests/test_split_bench_analysis.py::test_k_charges_every_coding_run_the_cost_of_the_suite_it_used
  Scenario: K charges every coding run the cost of the suite it used
    Given one-writer coding runs of $0.02 on stored suites of $1.00, and split sets of $0.20 + $0.10 + $0.20 + $0.02
    When the analysis reads the records
    Then K(one writer) is $1.02 and K(split) is $0.52

  # Backed by: tests/test_split_bench_analysis.py::test_a_set_is_read_from_its_last_step_s_start_and_a_cut_set_costs_only_the_spend
  Scenario: A set is read from its last step-S start and a cut set costs only the spend
    Given a set cut after S and U ($10.00), then made again
    When the analysis reads the records
    Then the set's S and U are those of the final incarnation and the $10.00 counts in the spend only

  # Backed by: tests/test_split_bench_analysis.py::test_correct_escaped_and_wrong_rejections_inside_a_run_are_counted_per_arm
  Scenario: Correct, escaped and wrong rejections inside a run are counted per arm
    Given a split run whose given suite failed while the hidden tests passed, one that escaped and one locked_changed try
    When the analysis reads the records
    Then 17 of 18 are correct, 1 escaped, and 1 wrong rejection inside a run is counted

  # Backed by: tests/test_split_bench_analysis.py::test_rounds_made_count_rounds_ended_on_all_six_tasks
  Scenario: Rounds made count the rounds ended on all six tasks
    Given round 3 not made on code-06
    When the analysis reads the records
    Then two rounds are made and rule 0 applies

  # Backed by: tests/test_split_bench_analysis.py::test_one_task_that_carries_the_verdict_is_named
  Scenario: One task that carries the verdict is named
    Given split sets on code-05 that cost $3.00 more
    When the analysis leaves each task out in turn
    Then the verdict TRIAL changes only without code-05, and code-05 is named

  # Backed by: tests/test_split_bench_analysis.py::test_cold_and_fresh_resumes_overlaps_and_reviews_are_reported
  Scenario: Cold and fresh resumes, Antigravity overlaps and reviews are reported
    Given a cold resume after 412 s, a fresh one, an overlapping process and a review that changed nothing
    When the result is printed
    Then the deviations, the overlap count and 17 of 18 reviews that changed unit tests are listed

  # Backed by: tests/test_split_bench_analysis.py::test_a_failed_resume_is_no_built_set_and_an_invalid_review_that_ran_is_counted
  Scenario: A failed resume is no built set, and an invalid review that ran is counted
    Given a set whose step R line says resume failed, made again from step S, and a set whose review was refused
    When the analysis reads the records
    Then the failed incarnation's cost counts as cut, the refused review's set is built, and the report counts 1 of each
    And a set whose last incarnation ends on a failed resume is not built, so no fit is pending for it

  # Backed by: tests/test_split_bench_analysis.py::test_the_projection_uses_measured_means_and_scales_the_registered_estimates
  Scenario: The projection uses measured means and scales the registered estimates
    Given step S measured at $1.688 on code-01, twice its estimate
    When the projection is made
    Then code-01's S is $1.688 and code-02's S is twice its $0.848 estimate

  # Backed by: tests/test_split_bench_analysis.py::test_the_command_line_exits_0_when_decided_3_while_pending_and_2_on_a_bad_record
  Scenario: The analysis exits 0 when decided, 3 while pending and 2 on a bad record
    Given a complete record, one missing cross lines, a version check not valid and an unreadable line
    When the command line runs
    Then the exits are 0, 3, 3 and 2

  # Backed by: tests/test_split_bench_analysis.py::test_the_one_writer_figures_and_the_sonnet_reference_come_from_the_record_of_2026_11_14
  Scenario: The one writer's figures and the Sonnet reference come from the record of 2026-11-14
    Given stored Sonnet high suites, all fit, and 24 arm-B runs of Haiku medium on them
    When the analysis reads the records
    Then the reference says 12 of 12 fit and 24 of 24 correct, and the one writer's unfit suite counts in WR-all
