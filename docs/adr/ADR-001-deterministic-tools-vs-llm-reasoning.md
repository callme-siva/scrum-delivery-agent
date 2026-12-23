# ADR-001: Code calculates, the model writes

**Status:** accepted

**Context:** Delivery numbers must be exact and repeatable. Language models make calculation mistakes and give different answers each time.

**Decision:** All calculations are Python functions. The model chooses checks and writes text. Code runs any check the model skips.

**Consequences:** Every number can be tested and traced. A new measure needs code, not only a new prompt. The planner has little real influence, which is intended: a model must not be able to hide a risk.
