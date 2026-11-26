Feature: A small probe compares the meter use of agy versions and agents, by rules written before it runs

  # Backed by: tests/test_agy_price.py::test_the_meter_is_read_before_the_first_run_and_after_each_and_the_order_is_mirrored
  Scenario: The order is mirrored, with the meter before the first run and after each
    Given two runs of each of four arms
    When the series is made
    Then each run's points are the fall of what is left, and an arm's price is points per 1,000 weighted tokens over its two runs

  # Backed by: tests/test_agy_price.py::test_a_reading_is_the_lowest_of_five_because_some_servers_are_behind
  Scenario: A reading is the lowest of five
    Given servers that still show an older, higher value
    When the decimal meter is read
    Then the lowest of five readings counts, and fewer than three readings are a fault

  # Backed by: tests/test_agy_price.py::test_the_answers
  Scenario: The answers follow from the four prices
    Given a price up to 0.016 is cheap and from 0.025 is dear
    When 1.5.15 is cheap and each other arm is dear, cheap or between
    Then each arm gets its own answer, and when 1.5.15 is not cheap every answer is unclear

  # Backed by: tests/test_agy_price.py::test_a_run_that_is_not_valid_or_a_refill_is_a_fault_and_no_verdict
  Scenario: A run that is not valid or a refilled window is a fault
    When a run ends on an error, or the meter rises by more than 0.7 between two runs
    Then the probe stops without a verdict

  # Backed by: tests/test_agy_price.py::test_eight_runs_on_the_three_files_leave_the_benchs_results_alone
  Scenario: The eight runs use the three files and leave the bench's results alone
    Given the kept copies of 1.5.15 and 1.5.18 and the pinned 1.5.17
    When the probe runs
    Then each file makes its own runs, the default agent's two runs have no --agent, and the bench's runs and blocks have no new line

  # Backed by: tests/test_agy_price.py::test_another_file_too_little_meter_or_a_running_measurement_starts_nothing
  Scenario: Another file, a missing file, too little meter or a running measurement starts nothing
    When a kept copy is not the recorded file or is missing, the meter is too low, or a bench command holds the lock
    Then the probe exits with status 2 and makes no run

  # Backed by: tests/test_agy_price.py::test_a_run_that_ends_badly_writes_no_report
  Scenario: A run that ends badly writes no report
    Given an agy that ends every run with an error
    When the probe runs
    Then it exits with status 2 and writes no report
