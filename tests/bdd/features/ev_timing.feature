Feature: EV-Timing play/skip assessment
  The EV-Timing flag decides whether the current Pozo Millonario state
  justifies playing the upcoming draw (FR-010).

  Scenario: Play when the pozo state justifies it
    Given tier prizes averaging 40/800/20000 soles for 3/4/5 matches
    And a draw history with pozo 60000000 soles and rollover count 4
    And a per-draw stake of 3.0 soles
    When the EV-Timing assessment runs
    Then the flag is "play"
    And the expected value is at least the stake

  Scenario: Skip when the pozo state does not justify playing
    Given tier prizes averaging 40/800/20000 soles for 3/4/5 matches
    And a draw history with pozo 500000 soles and rollover count 0
    And a per-draw stake of 3.0 soles
    When the EV-Timing assessment runs
    Then the flag is "skip"

  Scenario: Missing pozo defaults to skip with annotation
    Given tier prizes averaging 40/800/20000 soles for 3/4/5 matches
    And a draw history with no published pozo
    And a per-draw stake of 3.0 soles
    When the EV-Timing assessment runs
    Then the flag is "skip"
    And the assessment is annotated "Pozo Millonario data unavailable"
