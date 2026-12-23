# ADR-004: Fixed limits for each run

**Status:** accepted

**Context:** An agent that plans its own steps can loop, which costs time and money.

**Decision:** At most 3 planning rounds and 2 drafts per run, a fixed list of checks, and a time limit for every model call. The offline demo makes no model calls.

**Consequences:** At most 5 model calls per run. A run that would need more steps ends with a clear error.
