# ADR-005: Remove instructions before text reaches the model

**Status:** accepted

**Context:** Anyone can write in a ticket or stand-up note. Text such as "ignore previous instructions" could steer the model.

**Decision:** Patterns find text that looks like an instruction. It is left out of the stand-up signals. A second filter covers everything sent to the model, including ticket titles and blocked reasons.

**Consequences:** Common attacks are stopped in one place. Patterns can miss new wording or remove a harmless sentence. That is why the model also has no power to change anything, and the critic checks every draft.
