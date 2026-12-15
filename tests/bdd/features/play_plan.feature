Feature: Play Plan composition
  Budget-derived recommendations, split-risk heuristic, determinism (SC-006),
  and retrospective labelling.

  Scenario: Budget-derived recommendation count
    Given a synthetic store with a pozo of 100000000 soles
    And a plan request with budget 30 soles
    When the Play Plan is composed
    Then the plan contains 6 recommendations
    And each recommendation stakes 5.0 soles
    And the recommendation count source is "budget"

  Scenario: Explicit play override
    Given a synthetic store with a pozo of 100000000 soles
    And a plan request with budget 30 soles and 2 plays
    When the Play Plan is composed
    Then the plan contains 2 recommendations
    And the recommendation count source is "explicit"

  Scenario: Split-risk heuristic is applied and labelled
    Given a synthetic store with a pozo of 100000000 soles
    And a plan request with budget 60 soles
    When the Play Plan is composed
    Then no play consists entirely of numbers 1-31
    And no play contains a forbidden pattern
    And the split-risk note labels the heuristic

  Scenario: Same seed yields byte-identical plans
    Given a synthetic store with a pozo of 100000000 soles
    And a plan request with budget 30 soles and seed 42
    When the Play Plan is composed twice
    Then both plans are byte-identical

  Scenario: Retrospective plans are labelled
    Given a synthetic store with a pozo of 100000000 soles
    And a plan request with budget 30 soles
    And a plan request for a past draw date
    When the Play Plan is composed with retrospective allowed
    Then the plan is labelled retrospective
