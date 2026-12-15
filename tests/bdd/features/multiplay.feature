Feature: Multi-Play analysis on the CLI (002-cli-multi-play)
  A player can analyse any 7–15 number Multi-Play selection over the stored
  history in a single command, or request a proposed selection from a strategy
  or model. The analysis is advisory-only and never alters Play Plans (FR-009).

  Scenario: Analyze a valid user selection
    Given an ingested draw history
    When the user asks for a multi-play analysis of numbers "2,17,21,23,25,44,49"
    Then the command succeeds
    And the output shows the selection, cost, returns and comparison
    And the output states the analysis never alters Play Plan recommendations

  Scenario: An invalid selection is rejected without producing output
    Given an ingested draw history
    When the user asks for a multi-play analysis with duplicate numbers
    Then the command exits with code 2
    And no analysis is produced
