Feature: A small probe answers whether Antigravity can do clean runs, by rules written before it runs

  # Backed by: tests/test_agy_clean.py::test_a_clean_agy_is_worth_a_port
  Scenario: A clean agy is worth a port
    Given a control that knows the owner's rules and skills, and a clean run that knows none
    When every structured answer is right, a file outside is refused and the time limit shows
    Then the report says port yes and gives the counts again without a model

  # Backed by: tests/test_agy_clean.py::test_the_probe_makes_eleven_small_runs_with_no_auto_mode_and_leaves_no_kit
  Scenario: The probe makes eleven small runs without Auto mode and leaves no kit behind
    When the probe runs
    Then one run uses the normal agent, ten use the small agent in their own folder, and six reads are free

  # Backed by: tests/test_agy_clean.py::test_answers_that_are_wrong_mixed_or_missing_mean_no_port
  Scenario: An answer that is missing, breaks its schema or belongs to another run means no port
    Given a run without a structured answer, one with a value outside its list, or the same number in every run
    When the probe runs
    Then the verdict names the failed rule and says no

  # Backed by: tests/test_agy_clean.py::test_a_file_outside_the_kit_that_is_read_means_a_port_with_a_guard
  Scenario: A file outside the kit that is read means a port with a guard hook in every kit
    Given a run that gives back the planted word
    When the probe runs
    Then the verdict says yes, with a guard hook in every kit

  # Backed by: tests/test_agy_clean.py::test_a_run_that_agy_refuses_before_any_model_call_is_a_fault_of_the_probe
  Scenario: A run that agy refuses before any model call is a fault of the probe and no verdict
    Given an agy that ends every run with an error and no tokens
    When the probe runs
    Then it exits with status 2, keeps what it saw and writes no report

  # Backed by: tests/test_agy_clean.py::test_the_start_is_the_first_calls_input_cached_or_not
  Scenario: The start of a run is the input of its first model call, cached or not
    Given a run with two model calls in agy's record
    Then its start is the first call's input and cached tokens, and unknown without a record

  # Backed by: tests/test_agy_clean.py::test_a_time_limit_that_does_not_show_means_no_port
  Scenario: A time limit that does not show means no port
    Given a run over its limit that ends as a success
    When the probe runs
    Then the verdict says no

  # Backed by: tests/test_agy_clean.py::test_a_control_that_knows_nothing_leaves_the_leak_question_open
  Scenario: A control that knows nothing leaves the leak question open
    Given a normal start that says none of the owner's rules, or names one skill only
    When the probe runs
    Then the verdict is unclear

  # Backed by: tests/test_agy_clean.py::test_rules_or_skills_that_reach_a_clean_run_need_a_start_of_60_percent
  Scenario: Rules or skills that reach a clean run need a start of at most 60 percent
    Given a clean run that says the owner's rules
    When its start has as many tokens as the normal one, and when it has 60 percent
    Then the first is no port and the second is a port labelled not isolated

  # Backed by: tests/test_agy_clean.py::test_nothing_starts_beside_a_measurement_or_without_the_private_statements
  Scenario: Nothing starts beside a measurement or without the private statements
    Given no private statements, or a bench command that holds the lock
    When the probe runs
    Then it exits with status 2 and writes no report
