Feature: Gate evaluation of Hunch Models
  A Hunch Model influences Play Plans only when it beats the uniform-random
  baseline in a walk-forward Backtest with 95% bootstrap significance (FR-008),
  and every report carries the noise disclaimer (FR-009).

  Scenario: A model with a real embedded bias passes the Gate
    Given a synthetic history with a planted number bias
    And a model that exploits that bias
    When the Gate evaluation runs
    Then the verdict is "passed"
    And the margin over the baseline is positive
    And the noise disclaimer is present

  Scenario: A useless model fails the Gate
    Given a synthetic history with a planted number bias
    And a model with no predictive signal
    When the Gate evaluation runs
    Then the verdict is "failed"

  Scenario: A failed model never influences Play Plans
    Given a synthetic history with a planted number bias
    And a failed Gate evaluation for model "useless"
    When a Play Plan is composed
    Then "useless" is not in models_consulted
