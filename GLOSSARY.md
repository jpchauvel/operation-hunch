# Operation Hunch

An AI front-first advisory harness for analysing historical La Tinka draw results and turning them into strategic Tinka play decisions. This context covers the game domain (as defined by the operator, La Tinka S.A., Peru) and the harness concepts built on top of it.

## Language

### Game domain

**Pool**:
The full set of numbers a **Play** is drawn from: 1 through 53.
_Avoid_: number range, bolillero

**Draw**:
One official Tinka event in which 6 numbers are chosen from the **Pool**.
_Avoid_: sorteo, round, game

**Play**:
A paid entry: one combination of 6 numbers from the **Pool**, submitted for a specific **Draw**.
_Avoid_: ticket, jugada, bet

**Multi-Play**:
A **Play** covering more than 6 numbers (up to 15), equivalent to several simple combinations.
_Avoid_: jugada múltiple, system play

**Boliyapa**:
An operator-defined extra ball associated with a **Draw** that can modify prizes.
_Avoid_: bonus ball, yapa

**Sí o Sí**:
An operator-defined secondary prize draw associated with a **Draw**.
_Avoid_: instant win

**Pozo Millonario**:
The accumulated jackpot awarded for matching all 6 numbers of a **Draw**.
_Avoid_: jackpot, grand prize

**House Edge**:
The operator's retained share of total stakes, measured from payout data across **Draws**.
_Avoid_: rake, margin

### Harness concepts

**Hunch**:
A hypothesis that **Draw** outcomes deviate from uniform randomness in an exploitable way.
_Avoid_: prediction, tip, feeling

**Hunch Model**:
Any algorithm that generates number recommendations from history (e.g. frequency weighting, Random Forest).
_Avoid_: predictor, engine

**Gate**:
The **Backtest** criterion a **Hunch Model** must pass before its output may influence a **Play Plan**.
_Avoid_: filter, validation

**EV-Timing**:
Choosing which **Draws** to enter by comparing each draw's expected value, driven by the **Pozo Millonario**'s size and rollover state; expressed in a **Play Plan** as a play/skip flag.
_Avoid_: jackpot timing, draw picking, play/skip logic

**Play Plan**:
The per-**Draw** advisory deliverable: recommended **Plays** with rationale, an EV/skip assessment, and split-risk notes.
_Avoid_: recommendation list, playthrough

**Play Log**:
The record of **Plays** actually purchased, used to measure real strategy performance.
_Avoid_: purchase history

**Backtest**:
A walk-forward simulation over draw history that measures what a strategy or **Hunch Model** would have won or lost.
_Avoid_: simulation, replay
