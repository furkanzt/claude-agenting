Feature: A small probe compares the meter use of two agy versions, by rules written before it runs

  # Backed by: tests/test_agy_price.py::test_the_meter_is_read_before_the_first_run_and_after_each_and_the_order_is_old_new_new_old
  Scenario: The order is old, new, new, old, with the meter before the first run and after each
    Given four runs of one task
    When the series is made
    Then each run's points are the fall of what is left, and a version's price is points per 1,000 output tokens over its two runs

  # Backed by: tests/test_agy_price.py::test_a_reading_is_the_lowest_of_five_because_some_servers_are_behind
  Scenario: A reading is the lowest of five
    Given servers that still show an older, higher value
    When the decimal meter is read
    Then the lowest of five readings counts, and fewer than three readings are a fault

  # Backed by: tests/test_agy_price.py::test_the_four_answers
  Scenario: The answer follows from the two prices
    Given a price up to 0.13 is cheap and from 0.18 is dear
    When only the new version is dear, both are, neither is, or a price lies between
    Then the answer is the version, Google's side, over, or unclear

  # Backed by: tests/test_agy_price.py::test_a_run_that_is_not_valid_or_a_refill_is_a_fault_and_no_verdict
  Scenario: A run that is not valid or a refilled window is a fault
    When a run ends on an error, or the meter rises by more than 0.7 between two runs
    Then the probe stops without a verdict

  # Backed by: tests/test_agy_price.py::test_four_runs_on_the_two_files_leave_the_benchs_results_alone
  Scenario: The four runs use the two files and leave the bench's results alone
    Given the kept copy of the old version and the pinned new one
    When the probe runs
    Then the old file makes the first and the last run, and the bench's runs and blocks have no new line

  # Backed by: tests/test_agy_price.py::test_another_old_file_too_little_meter_or_a_running_measurement_starts_nothing
  Scenario: Another old file, too little meter or a running measurement starts nothing
    When the kept copy is not the measured file, the meter is too low, or a bench command holds the lock
    Then the probe exits with status 2 and makes no run

  # Backed by: tests/test_agy_price.py::test_a_run_that_ends_badly_writes_no_report
  Scenario: A run that ends badly writes no report
    Given an agy that ends every run with an error
    When the probe runs
    Then it exits with status 2 and writes no report
