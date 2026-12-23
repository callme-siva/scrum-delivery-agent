# ADR-002: The critic is code

**Status:** accepted

**Context:** A second model could judge the draft, but it can make the same mistakes, costs money and gives changing answers.

**Decision:** The critic is a set of rules in Python. A refused draft gets one retry with the reasons. After a second refusal the run ends without a brief.

**Consequences:** The same draft always gets the same result. The rules catch only what they describe, so weak reasoning can pass. Sometimes a good draft is refused.
