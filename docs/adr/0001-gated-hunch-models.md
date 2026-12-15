# Gated Hunch Models

Draw outcomes of a physical lottery are almost certainly independent and uniform, so
any Hunch Model (frequency weighting, Random Forest, etc.) trained on history will
mostly learn noise. We decided that a Hunch Model's recommendations may influence a
Play Plan only if the model beats a uniform-random baseline in a walk-forward backtest
over the full draw history, evaluated on realized prize money with strict
no-data-peeking (training data must precede each simulated draw); pass/fail and
margins are reported on every run.

**Considered Options**: (a) report-only — treat model output as commentary with no
gate; rejected because it lets noise masquerade as signal in the deliverable the user
acts on. (b) free weighting — let any model bias number selection unconditionally;
rejected as the worst of both worlds. (c) human gate — surface evidence and let the
user decide each time; rejected because it makes the deliverable non-reproducible and
shifts statistical judgment onto the human at every draw.

**Consequences**: the expected outcome is that models fail the Gate and plays fall
back to uniform selection plus split-risk avoidance; the system must treat "no effect
found" as a first-class reported result. A Gate pass on historical noise still
guarantees no future edge, and every Gate report must say so.
