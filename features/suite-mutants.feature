Feature: Planted bugs show whether a round's test suites catch wrong code

  evals/probes/suite_mutants.py is check 1 of the deviation of 17 December 2026 in
  evals/results/PREREGISTERED-2026-12-16-balanced-recheck.md. It makes small single-point changes ("mutants") in the
  source lines a task's real change added or altered, keeps as bugs the ones the task's hidden tests reject, and runs
  the fit suites of a code_bench round on each. No model is called. The tests use small synthetic projects in a temp
  folder; the end-to-end ones make real sandboxed runs of pytest and node --test.

  # Backed by: tests/test_suite_mutants.py::test_python_mutants_are_the_listed_single_changes_and_never_in_a_string_or_a_comment
  Scenario: Python mutants are the listed single changes, never inside a string or a comment
    Given a Python function with comparisons, and/or, integers, + and -, an if, a return, a call, a raise, and the same signs in a docstring, a comment, a string and an f-string
    When its mutants are made
    Then they are exactly the flipped comparisons, the swapped and/or, the integers plus and minus one, the swapped + and -, the negated ifs, the return without its value and the deleted statements, each compiles, the "in" of a for loop stays, and 0 only becomes 1

  # Backed by: tests/test_suite_mutants.py::test_typescript_mutants_are_the_listed_single_changes_and_never_in_a_string_a_template_or_a_type
  Scenario: TypeScript mutants are the listed single changes, never inside a string, a template, a regular expression or a generic type
    Given a TypeScript file with the same constructs, an interface, a generic type, a regular expression and a template literal that holds code
    When its mutants are made
    Then they are exactly the listed changes of the code, a call over two lines without a semicolon is deleted whole, and Map<string, Array<number>>, the regular expression, the template and the decimal 1.5 stay as they are

  # Backed by: tests/test_suite_mutants.py::test_only_the_lines_the_change_added_or_altered_get_mutants
  Scenario: Only the source lines the change added or altered get mutants
    Given a start and a reference tree that differ in one line of m.py, a new new.ts, a new test file, a new .d.ts and a new .json
    When the changed lines are read and the mutants made
    Then every mutant lies on that line of m.py or in new.ts, and a statement over two lines is changed only when both lines are new

  # Backed by: tests/test_suite_mutants.py::test_the_pick_is_the_same_every_time_and_takes_turns_over_operators_and_files
  Scenario: At most 30 mutants are picked, the same ones every time, in turns over operators and files
    Given a long file with many integers and deletable statements and a small file
    When mutants are picked twice, with the candidates in another order, and once for another task
    Then both picks are the same 30, the other task's differ, the operators take turns, all four mutants of the small file are in, and a mutant that does not compile is never picked

  # Backed by: tests/test_suite_mutants.py::test_a_run_counts_only_bugs_the_hidden_tests_reject_and_the_report_compares_the_cells
  Scenario: A mutant counts only when the hidden tests reject it, and the report compares the cells
    Given a reference with one function the hidden tests check and one they do not, and six fit suites: strong ones for high, weak ones for low, a strong and a half one for medium
    When run and then report run
    Then 4 of 9 mutants count, each different suite runs once on each of them after it passed on the unmutated reference, high catches 100%, low 0% and medium 87.5%, low and medium fail the 10-point bound, and no file name, test name or output reaches the terminal

  # Backed by: tests/test_suite_mutants.py::test_a_stopped_run_keeps_what_is_finished_and_a_finished_one_makes_no_test_run
  Scenario: A stopped run keeps what is finished, and a finished one makes no test run
    Given a run that is interrupted after 15 test runs
    When report runs, then run twice, then the task's hidden tests change and run runs again
    Then the report is PENDING with exit 3, the second run makes only the missing test runs, the third makes none, and the changed task starts from nothing

  # Backed by: tests/test_suite_mutants.py::test_a_mutant_that_times_out_counts_and_one_that_does_not_load_does_not
  Scenario: A mutant that times out counts, and one that does not load does not
    Given a reference with a loop that some mutants make endless, and a line at import that one mutant breaks
    When run runs
    Then the endless mutants are timeout and count, the broken import is load_error and does not, and the suites run on the counted mutants only

  # Backed by: tests/test_suite_mutants.py::test_a_typescript_task_runs_with_node_and_a_suite_that_does_not_pass_catches
  Scenario: A TypeScript task runs with node, and a cell with no fit suite is not measured
    Given a TypeScript task, one strong suite of high, one weak suite of low and no fit suite of medium
    When run and then report run
    Then high catches every counted mutant, low only some, and medium is "not measured" with the task left out because medium has no fit suite

  # Backed by: tests/test_suite_mutants.py::test_the_run_stops_with_a_code_word_when_its_ground_is_not_sound
  Scenario: The run stops with one code word when its ground is not sound
    Given a reference that fails its hidden tests, a fit suite that fails on the unmutated reference, a runner that cannot start, --jobs 9, a held lock, a failed self-test, or the round "../x"
    When run runs
    Then it exits 2 with reference_fails, suite_not_fit, check_infra, jobs_invalid, locked, selftest_failed or round_invalid, and keeps no result word of a mutant

  # Backed by: tests/test_suite_mutants.py::test_plan_counts_mutants_and_runs_per_task_and_starts_no_test
  Scenario: plan counts the mutants and the test runs, and starts no test
    Given a task with nine possible mutants and three different fit suites, and a task outside the round
    When plan runs
    Then it prints the mutants per operator and at most 36 test runs for the round's task only, runs no test and writes no file

  # Backed by: tests/test_suite_mutants.py::test_a_candidate_passes_at_ten_points_below_over_the_tasks_where_both_have_a_fit_suite
  Scenario: A candidate passes at ten points below, over the tasks where both cells have a fit suite
    Given stored results where low is exactly ten points below high on the two tasks they share, and high has no fit suite on the third
    When report runs, then with one more bug missed, then with one suite run missing
    Then low passes over two tasks with the third listed as left out, then fails, and with the missing run every verdict is PENDING and the exit code is 3

  # Backed by: tests/test_suite_mutants.py::test_the_report_compares_a_rounds_own_cells_with_that_rounds_baseline
  Scenario: The report compares a round's own cells with that round's baseline
    Given the rounds claude-5-6-2026-12-22 and recheck-2026-12-16
    When each is reported
    Then the first compares opus-5-6@medium and sonnet-5-6@low, @medium and @high with opus-5-6@low, and the second keeps opus-5-5@high as its baseline
