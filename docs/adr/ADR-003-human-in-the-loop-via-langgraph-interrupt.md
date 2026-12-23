# ADR-003: A person decides, using a LangGraph interrupt

**Status:** accepted

**Context:** A wrong message to a team damages trust. A Scrum Master must stay responsible for what is said.

**Decision:** The graph pauses with LangGraph's `interrupt` until a person approves, edits or rejects items. Edits are checked again. Items without a decision are left out, and each decision is recorded.

**Consequences:** Nothing is final by itself. The paused graph is kept in memory only. After a restart the run is completed from the saved record instead.
