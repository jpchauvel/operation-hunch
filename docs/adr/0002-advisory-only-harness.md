# Advisory-Only Harness

The harness analyses history, computes metrics, and produces Play Plans, but it never
purchases plays: the human buys them manually on latinka.com.pe and records them in
the Play Log. We decided this because automated purchasing would require account
credentials and browser automation against the operator's site, adding ToS-violation
and account-ban risk while contributing nothing to the analytical goal.

**Considered Options**: (a) automated purchasing via browser automation; rejected for
ToS/account-security risk and because it widens scope away from the AI-front-first
analysis goal. (b) semi-automated (one-click deep links); deferred — not needed for
v1's advisory value.

**Consequences**: strategy performance is only measurable if plays are faithfully
logged, so the Play Log is a hard requirement, not an optional convenience.
