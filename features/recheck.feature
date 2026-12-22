Feature: The balanced re-check runs only the pre-registered cells in its own round, keeps a spend ledger under the stop line, and applies the pre-registered rule

  evals/probes/recheck.py drives evalkit's plan, run and judge for the rows and cells of
  evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md under a round harness version (recheck-2026-12-16), so
  stored runs are never reused. evals/probes/recheck_analysis.py applies "The rule (balanced)", points 1 to 5, to the
  round's runs and reports the drift of the fresh baseline against its stored runs. Every test works in a temporary
  evals folder with a copy of the real cells and rows and the stub claude; none calls a model.

  # Backed by: tests/test_recheck.py::test_a_bare_plan_lists_only_the_cells_the_pre_registration_names
  Scenario: A bare plan lists only the pre-registered cells, never the whole grid
    Given the six rows of the pre-registration and rows whose grids hold many more cells
    When plan runs without --rows
    Then every row lists only its baseline and its two Opus candidates, and classify lists 6 runs of each for 2 screening tasks and 3 repeats

  # Backed by: tests/test_recheck.py::test_screening_plans_no_confirmation_task
  Scenario: A screening plan holds no confirmation task
    Given a row with 2 screening and 2 confirmation tasks
    When plan runs in the screening phase
    Then it lists 18 runs, not 36

  # Backed by: tests/test_recheck.py::test_a_row_without_tasks_plans_nothing_and_says_why
  Scenario: A row without tasks plans nothing and says so
    Given the review row, which has no tasks yet
    When plan runs
    Then it lists 0 runs and the note says the screening tasks are not built yet

  # Backed by: tests/test_recheck.py::test_an_unknown_row_or_one_outside_the_pre_registration_is_refused
  Scenario: A row the pre-registration does not name is refused
    Given the scan row, which is not in the pre-registration
    When plan runs with --rows scan
    Then it exits 2 and says "unknown row: scan"

  # Backed by: tests/test_recheck.py::test_a_baseline_that_differs_from_the_pre_registration_is_refused
  Scenario: A rows.json baseline that differs from the pre-registered one is refused
    Given rows.json names sonnet-5-5@high as the baseline of classify
    When plan runs
    Then it exits 2 and says the baseline differs from the pre-registered one and is none of its candidates

  # Backed by: tests/test_recheck.py::test_a_row_the_round_already_moved_still_measures_against_the_pre_registered_baseline
  Scenario: A row the round already moved still measures against the pre-registered baseline
    Given rows.json names the candidate opus-5-5@medium as the baseline of classify
    When plan and analyze run
    Then both use the pre-registered baseline sonnet-5-5@medium

  # Backed by: tests/test_recheck.py::test_a_row_a_later_round_moved_to_a_newer_model_still_measures_against_the_pre_registered_baseline
  Scenario: A row a later round moved to a newer model still measures against the pre-registered baseline
    Given a rows.json whose classify baseline is sonnet-5-6@medium, a cell of a newer model than the round's
    When the round is planned and analysed for classify
    Then both use the pre-registered sonnet-5-5@medium as the baseline

  # Backed by: tests/test_recheck.py::test_a_pre_registered_cell_missing_from_the_grid_is_refused
  Scenario: A pre-registered cell missing from a row's grid is refused
    Given the cleanup grid without opus-5-5@medium
    When plan runs
    Then it exits 2 and names the cell

  # Backed by: tests/test_recheck.py::test_the_real_rows_json_carries_every_pre_registered_cell_and_baseline
  Scenario: The real rows.json carries every pre-registered cell, a baseline among them, and the new review row
    Given the repository's own rows.json
    When the pre-registered rows are selected
    Then all six pass, and review is a silent-damage row with the pre-registered baseline sonnet-5-5@high and the grid sonnet-5-5@high, opus-5-5@low and opus-5-5@medium

  # Backed by: tests/test_recheck.py::test_the_real_rows_json_baselines_equal_the_balanced_column_of_modes_md
  Scenario: Every baseline in rows.json equals the balanced column of the modes table
    Given reference/modes.md and the repository's own rows.json
    When each row's baseline is compared with its balanced cell
    Then all nine rows agree, each with the model its alias runs: haiku-5-5, sonnet-5-6 or opus-5-6
    And a cell with two efforts gives the row its first and the row's hard twin (hard-review) its second

  # Backed by: tests/test_recheck.py::test_the_round_has_its_own_harness_version_and_run_ids
  Scenario: The round has its own harness version and run ids
    Given harness.json with harness_version 1
    When the round's context is made
    Then its harness_version is recheck-2026-12-16 and the same task and cell get a different run id

  # Backed by: tests/test_recheck.py::test_stored_runs_are_never_reused_the_plan_still_lists_every_run
  Scenario: A stored run is never reused by the round
    Given stored valid runs of the classify baseline under harness_version 1
    When plan runs
    Then it still lists all 6 baseline runs

  # Backed by: tests/test_recheck.py::test_a_run_writes_round_lines_that_evalkits_own_plan_does_not_see
  Scenario: A run writes round lines that evalkit's own plan does not see
    Given a run of the cleanup row with 1 repeat
    When it finishes
    Then runs.jsonl holds 3 lines, all with harness_version recheck-2026-12-16, evalkit's plan under version 1 still lists the 3 runs, and the round's plan lists none

  # Backed by: tests/test_recheck.py::test_the_analysis_reads_round_runs_only
  Scenario: The analysis reads the round's runs only
    Given stored runs of the baseline and no round run
    When the row is analysed
    Then it is INSUFFICIENT_DATA with 0 baseline runs

  # Backed by: tests/test_recheck.py::test_the_ledger_sums_every_instrument_of_the_round_and_nothing_older
  Scenario: The ledger sums every instrument of the round and nothing older
    Given round run lines, judge costs of round runs, an unrecorded-judge line, code bench model lines and UX attempts of the round, plus older rounds' lines of each kind, a code bench line of another round_tag and a judge cost of a run outside the round
    When the ledger is read
    Then it adds up the round's lines only, by instrument, to 11.25, and counts the other-named code bench line as a stray

  # Backed by: tests/test_recheck.py::test_the_ledger_reads_the_round_key_code_bench_writes
  Scenario: The ledger counts code bench lines by the round key code bench itself writes
    Given a code bench model line carrying code_bench's ROUND_KEY ("round_tag") with the round name and another carrying a key named "round"
    When the ledger is read
    Then only the line under code_bench's own round key is counted, and the other is a stray

  # Backed by: tests/test_recheck.py::test_status_warns_about_a_code_bench_line_under_another_round_name
  Scenario: Status warns about a code bench line written under another round name
    Given a code bench model line after the round started whose round name is a typo
    When status runs
    Then it prints a WARNING that the spend is not in the total, and the total stays $0.00

  # Backed by: tests/test_recheck.py::test_a_run_of_unknown_cost_is_charged_the_per_run_cap
  Scenario: A run of unknown cost is charged the per-run cap
    Given a round run line with no known cost and a per-run cap of $1
    When the ledger is read
    Then the runs total is 1.0 and one unknown run is counted

  # Backed by: tests/test_recheck.py::test_status_prints_the_ledger_by_instrument
  Scenario: Status prints the ledger by instrument
    Given a round run that cost $2.00
    When status runs
    Then it prints "spent $2.00 of stop line $243.50" and "evalkit runs $2.00"

  # Backed by: tests/test_recheck.py::test_run_refuses_when_spent_plus_bound_passes_the_stop_line_and_starts_nothing
  Scenario: Run refuses when the bound passes the stop line and starts nothing
    Given a stop line of $0.50 and a plan whose bound is larger
    When run starts
    Then it exits 2 with "refused", writes no run line and starts no model process

  # Backed by: tests/test_recheck.py::test_the_refusal_counts_what_is_already_spent
  Scenario: The refusal counts what the round has already spent
    Given a stop line of $1.00, a bound of about $0.23 and $0.97 already spent by the round
    When run starts
    Then it exits 2 and names the $0.97 spent

  # Backed by: tests/test_recheck.py::test_a_run_inside_the_stop_line_goes_ahead_and_prints_the_round_spend
  Scenario: A run inside the stop line goes ahead and prints the round's spend
    Given the cleanup row with 1 repeat and runs of $0.01
    When run starts with --max-usd 5
    Then it exits 0 and prints "round spend $0.03 of stop line $243.50"

  # Backed by: tests/test_recheck.py::test_judge_is_refused_the_same_way
  Scenario: Judge is refused the same way
    Given a stop line of $0.50 and 3 unjudged round runs
    When judge starts
    Then it exits 2 with "judge refused" and no model process starts

  # Backed by: tests/test_recheck.py::test_money_commands_require_max_usd
  Scenario: Run and judge require --max-usd
    Given no --max-usd
    When run or judge starts
    Then it exits 2 with "--max-usd is required" and no model process starts

  # Backed by: tests/test_recheck.py::test_max_usd_stops_launching_runs
  Scenario: --max-usd stops launching runs
    Given runs of $0.30 each, one worker and --max-usd 0.5
    When run starts
    Then 2 runs are written and the rest are skipped for the budget

  # Backed by: tests/test_recheck.py::test_the_stop_line_also_stops_launching_when_max_usd_is_higher
  Scenario: The stop line also stops launching when --max-usd is higher
    Given a stop line of $0.30, runs of $0.20 each and --max-usd 50
    When run starts
    Then 2 round runs are written

  # Backed by: tests/test_recheck.py::test_dry_run_is_a_plan_and_spends_nothing
  Scenario: A dry run is a plan and spends nothing
    Given the cleanup row
    When run --dry-run starts
    Then it prints "would run" and no run line or model process exists

  # Backed by: tests/test_recheck.py::test_the_bound_falls_back_to_the_dearest_sibling_then_the_cell_then_the_cap
  Scenario: The bound's cost estimate falls back from the task's own mean to the dearest sibling, the cell, then the cap
    Given stored mean costs for some task and cell pairs
    When a run's cost is estimated
    Then its own mean is used first, then the dearest cell of the row on that task, then the cell's mean over all tasks, then the per-run cap flagged unknown

  # Backed by: tests/test_recheck.py::test_judge_passes_are_counted_from_their_score_lines
  Scenario: Judge passes are counted from their score lines
    Given 3 round runs judged by 2 passes of $0.02
    When the ledger is read
    Then the judge total is 0.12 and nothing is unrecorded

  # Backed by: tests/test_recheck.py::test_money_spent_on_a_judge_pass_that_stays_missing_goes_into_the_ledger_file
  Scenario: Money spent on a judge pass that stays missing goes into the ledger file
    Given 6 judge passes whose replies are never a judgment, 3 attempts of $0.02 each
    When judge runs
    Then no score line is written and recheck-ledger.jsonl holds one line of $0.36 for the row, which the ledger adds to the round's spend

  # Backed by: tests/test_recheck.py::test_rule_a_ten_percent_cheaper_and_not_25_percent_slower
  Scenario: Rule 2 (a): at least 10% cheaper and not 25% slower moves the row
    Given a baseline of $1.00 and 100 s and a candidate of $0.85 and 110 s that passes every run and its confirmation runs
    When the row is analysed
    Then it is MOVE_TO that candidate by rule a

  # Backed by: tests/test_recheck.py::test_rule_a_boundaries_exactly_10_percent_cheaper_just_under_25_percent_slower
  Scenario: Rule 2 (a) holds at exactly 10% cheaper and fails at exactly 25% slower
    Given candidates at $0.90 with 124.9 s and with 125 s against $1.00 and 100 s
    When the row is analysed
    Then the first meets rule a and the second meets neither rule

  # Backed by: tests/test_recheck.py::test_rule_a_does_not_hold_when_the_saving_is_under_10_percent
  Scenario: A saving under 10% does not move the row
    Given a candidate at $0.91 and the same time as the baseline
    When the row is analysed
    Then it is KEEP and the reason says it saves under 10%

  # Backed by: tests/test_recheck.py::test_rule_a_does_not_hold_for_a_cheaper_cell_25_percent_slower
  Scenario: A cheaper cell that is 25% slower or more does not move the row
    Given a candidate at $0.50 and 130 s against $1.00 and 100 s
    When the row is analysed
    Then it is KEEP and the reason says 25% slower or more

  # Backed by: tests/test_recheck.py::test_rule_b_ten_percent_dearer_is_fine_when_25_percent_faster_on_every_task
  Scenario: Rule 2 (b): up to 10% dearer is fine when 25% faster on every task
    Given a candidate at $1.10 and 75 s on both screening tasks against $1.00 and 100 s
    When the row is analysed
    Then it is MOVE_TO that candidate by rule b

  # Backed by: tests/test_recheck.py::test_rule_b_does_not_hold_when_dearer_than_10_percent
  Scenario: More than 10% dearer never moves the row, however fast
    Given a candidate at $1.11 and 40 s
    When the row is analysed
    Then it is KEEP and the reason says it is dearer than 10% more

  # Backed by: tests/test_recheck.py::test_rule_b_does_not_hold_for_a_gap_of_just_under_25_percent
  Scenario: A speed gap just under 25% is not clearly faster
    Given a candidate at $1.05 and 75.1 s on every task
    When the row is analysed
    Then it is KEEP

  # Backed by: tests/test_recheck.py::test_rule_b_needs_the_speed_gap_task_by_task_not_only_on_average
  Scenario: Rule 2 (b) needs the gap task by task, not only on average
    Given a candidate at $1.05 that takes 40 s on one screening task and 105 s on the other, against 100 s on both
    When the row is analysed
    Then its mean time is 27.5% lower, it is not faster on every task, and the row is KEEP

  # Backed by: tests/test_recheck.py::test_the_task_check_uses_each_tasks_median_not_one_slow_run
  Scenario: The task-by-task check uses each task's median, not one slow run
    Given a candidate with runs of 10 s, 10 s and 300 s on one task and 10 s on the other
    When the row is analysed
    Then the row moves by rule b, because each task's median is below the baseline's

  # Backed by: tests/test_recheck.py::test_a_task_whose_median_only_equals_the_baselines_is_not_faster
  Scenario: A task whose median only equals the baseline's is not faster
    Given a candidate with the baseline's median time on one task and a tenth of it on the other
    When the row is analysed
    Then every_task_faster is false and the row is KEEP

  # Backed by: tests/test_recheck.py::test_both_rules_holding_is_named_a
  Scenario: Where both rules hold, rule a is named
    Given a candidate at $0.80 and 60 s
    When the row is analysed
    Then the rule is a and the reason says b also holds

  # Backed by: tests/test_recheck.py::test_several_qualify_the_fastest_moves_in
  Scenario: Rule 3: of several qualifying candidates the fastest moves in
    Given two qualifying candidates, one faster and one cheaper
    When the row is analysed
    Then the faster one is chosen

  # Backed by: tests/test_recheck.py::test_a_tie_within_5_percent_of_time_goes_to_the_cheaper
  Scenario: Rule 3: a tie within 5% of the fastest time goes to the cheaper
    Given two qualifying candidates at 70 s and 73.5 s, the second cheaper
    When the row is analysed
    Then the cheaper one is chosen, and a cell outside the pre-registration changes nothing

  # Backed by: tests/test_recheck.py::test_just_over_5_percent_slower_is_not_a_tie
  Scenario: Just over 5% slower is not a tie
    Given two qualifying candidates at 70 s and 73.6 s, the second cheaper
    When the row is analysed
    Then the faster one is chosen

  # Backed by: tests/test_recheck.py::test_a_silent_damage_candidate_that_failed_one_screening_run_cannot_qualify
  Scenario: A silent-damage candidate that failed one screening run cannot qualify
    Given a much cheaper and faster candidate with one failed screening run
    When the row is analysed
    Then it is KEEP and the candidate does not meet rule 1

  # Backed by: tests/test_recheck.py::test_nobody_qualifies_keeps_the_row
  Scenario: Nobody qualifies keeps the row
    Given one candidate with no saving and one that is 50% dearer
    When the row is analysed
    Then it is KEEP with no cell

  # Backed by: tests/test_recheck.py::test_a_failing_baseline_ends_the_row_and_names_the_cheapest_passing_cell
  Scenario: Rule 4: a failing baseline ends the row and names the cheapest passing cell
    Given a baseline with one failed screening run and two candidates that pass every run, the cheaper one meeting rule a
    When the row is analysed
    Then it is BASELINE_FAILS naming the cheaper candidate, and a note says it is not confirmed and met rule 2

  # Backed by: tests/test_recheck.py::test_a_failing_baseline_with_no_passing_candidate_names_none
  Scenario: A failing baseline with no passing candidate names none
    Given a baseline and two candidates that each failed a screening run
    When the row is analysed
    Then it is BASELINE_FAILS with no cell

  # Backed by: tests/test_recheck.py::test_a_silent_damage_candidate_needs_its_confirmation_runs
  Scenario: Rule 5: a qualifying silent-damage candidate needs its confirmation runs
    Given a candidate that meets rules 1 and 2 on screening and no confirmation runs
    When the row is analysed
    Then it is NEEDS_CONFIRMATION naming the candidate and the 6 missing runs, and it is the confirmation target

  # Backed by: tests/test_recheck.py::test_a_failed_confirmation_run_drops_the_candidate_and_the_next_one_is_picked
  Scenario: A failed confirmation run drops the candidate and the next one is picked
    Given two qualifying candidates and the faster one failing confirmation runs
    When the row is analysed, and again after the second one fails too
    Then it first asks to confirm the second candidate and then is KEEP

  # Backed by: tests/test_recheck.py::test_fewer_than_two_confirmation_tasks_is_asked_for_not_decided
  Scenario: Fewer than two confirmation tasks is asked for, not decided
    Given a qualifying candidate and one confirmation task whose runs all pass
    When the row is analysed
    Then it is NEEDS_CONFIRMATION and a note asks for 1 more confirmation task

  # Backed by: tests/test_recheck.py::test_the_plan_for_confirmation_covers_only_the_picked_candidate
  Scenario: The confirmation plan covers only the picked candidate
    Given one qualifying candidate and one that is far too dear
    When plan runs with --phase confirmation
    Then it lists 6 runs of the qualifying candidate and nothing else

  # Backed by: tests/test_recheck.py::test_the_plan_for_confirmation_is_empty_before_the_screening_runs_exist
  Scenario: The confirmation plan is empty before the screening runs exist
    Given no round runs
    When plan runs with --phase confirmation
    Then it lists 0 runs and gives a note

  # Backed by: tests/test_recheck.py::test_a_noticed_row_has_no_confirmation_runs_to_plan
  Scenario: A noticed row has no confirmation runs to plan
    Given the cleanup row with finished screening runs
    When plan runs with --phase confirmation
    Then it lists 0 runs and says a noticed row needs no confirmation runs

  # Backed by: tests/test_recheck.py::test_a_noticed_row_moves_on_screening_alone_and_tolerates_one_more_failed_run
  Scenario: A noticed row moves on screening alone and tolerates one more failed run
    Given the baseline with no failed run, one candidate with one failed run and one with two, both cheaper and faster
    When the cleanup row is analysed
    Then it is MOVE_TO the first by rule a, and the second does not meet rule 1

  # Backed by: tests/test_recheck.py::test_a_noticed_baseline_that_fails_half_its_runs_fails_its_row
  Scenario: A noticed baseline that fails half its runs fails its row
    Given a cleanup baseline that passes only 1 of 3 runs
    When the row is analysed
    Then it is BASELINE_FAILS naming the cheapest candidate that passes

  # Backed by: tests/test_recheck.py::test_a_missing_baseline_is_insufficient_data_and_names_the_runs
  Scenario: A missing baseline is insufficient data and names the runs
    Given candidate runs only
    When the row is analysed
    Then it is INSUFFICIENT_DATA listing the 6 missing baseline runs

  # Backed by: tests/test_recheck.py::test_an_incomplete_candidate_makes_the_answer_provisional
  Scenario: An incomplete candidate makes the answer provisional
    Given a complete baseline, a complete candidate with no saving and a candidate with half its runs
    When the row is analysed
    Then it is KEEP, provisional, and the incomplete candidate's reason says incomplete

  # Backed by: tests/test_recheck.py::test_no_complete_candidate_is_insufficient_data
  Scenario: No complete candidate is insufficient data
    Given a complete baseline and no candidate runs
    When the row is analysed
    Then it is INSUFFICIENT_DATA

  # Backed by: tests/test_recheck.py::test_a_cost_or_time_that_is_unknown_is_never_read_as_zero
  Scenario: An unknown time is never read as zero
    Given a candidate with one run whose duration is unknown
    When the row is analysed
    Then that candidate cannot be compared and the other candidate is still judged

  # Backed by: tests/test_recheck.py::test_a_row_with_no_screening_tasks_is_insufficient_data
  Scenario: A row with no screening tasks is insufficient data
    Given the review row without tasks
    When it is analysed
    Then it is INSUFFICIENT_DATA with the note "no screening tasks"

  # Backed by: tests/test_recheck.py::test_the_fresh_baseline_is_compared_with_its_stored_runs
  Scenario: The drift report compares the fresh baseline with its stored runs
    Given 6 stored runs at $1.00 and 100 s and 6 fresh runs at $1.50 and 60 s with different claude versions
    When the drift report is made
    Then the cost ratio is 1.5, the time ratio is 0.6 and both claude versions are listed

  # Backed by: tests/test_recheck.py::test_stored_runs_of_a_changed_task_are_not_compared
  Scenario: Stored runs of a changed task are not compared
    Given stored runs under another task hash
    When the drift report is made
    Then it counts 0 stored runs and no ratio

  # Backed by: tests/test_recheck.py::test_a_cell_observed_under_another_model_id_is_flagged
  Scenario: A cell observed under another model id is flagged
    Given a round line for opus-5-5@low observed as claude-opus-5-5-next
    When the observed model ids are read
    Then that cell is flagged as drift and the baseline is not

  # Backed by: tests/test_recheck.py::test_the_report_prints_the_rows_the_drift_and_exits_0
  Scenario: The report prints the rows and the drift and exits 0, also as JSON
    Given a complete baseline only
    When analyze runs, plainly and with --json
    Then the text holds INSUFFICIENT_DATA and the drift heading, and the JSON names the round

  # Backed by: tests/test_recheck.py::test_the_owners_exceptions_are_the_two_rows_of_the_deviation
  Scenario: The owner's exceptions are the two rows the deviation names
    Given the pre-registration's deviation of 17 December 2026
    When the exceptions are read
    Then they are design-decision and review, each with opus-5-5@medium

  # Backed by: tests/test_recheck.py::test_an_owner_exception_needs_its_confirmation_runs_and_then_moves
  Scenario: An owner exception still needs its confirmation runs
    Given a named cell that passed every screening run and costs 50% more than the baseline
    When its confirmation runs are missing, and then all passed
    Then the row first needs confirmation of that cell and then moves to it, printed as an owner exception

  # Backed by: tests/test_recheck.py::test_an_owner_exception_also_holds_when_the_fresh_baseline_fails
  Scenario: An owner exception also holds when the fresh baseline fails its row
    Given a baseline with a failed screening run and a confirmed named cell
    When the row is analysed
    Then it moves to the named cell and the note says the rule alone gives BASELINE_FAILS

  # Backed by: tests/test_recheck.py::test_one_failed_run_ends_an_owner_exception
  Scenario: One failed confirmation run ends an owner exception
    Given a named cell that fails one confirmation run
    When the row is analysed
    Then the row keeps its cell

  # Backed by: tests/test_recheck.py::test_a_failed_screening_run_gives_no_owner_exception
  Scenario: A failed screening run gives no owner exception
    Given a named cell that failed a screening run
    When the row is analysed
    Then the row keeps its cell and no confirmation run is planned
