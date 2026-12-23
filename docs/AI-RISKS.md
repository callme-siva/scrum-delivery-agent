# AI risks

How this project handles each risk in the [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/). This is my own assessment, not an audit.

| Risk | What this project does | What remains |
|---|---|---|
| LLM01 Prompt injection | Text that looks like an instruction is removed before it reaches the model. The model has no tool that changes anything. The critic checks every draft | The filter knows common English wording only. Other wording can get through |
| LLM02 Sensitive information disclosure | No speaker names or full stand-up notes are sent. Keys are not stored or logged | Ticket titles, blocked reasons and matching stand-up sentences do go to the provider, and can contain names |
| LLM03 Supply chain | Locked versions, automated vulnerability checks, fixed versions of CI actions | A new problem can appear in any package |
| LLM04 Data and model poisoning | Nothing is trained or fine-tuned | The provider's model is trusted as it is |
| LLM05 Improper output handling | Answers must match a fixed structure. The page shows them as plain text | None known |
| LLM06 Excessive agency | Read-only checks from a fixed list. A person decides on every item | A person can approve without reading |
| LLM07 System prompt leakage | The prompts are public and contain no secrets | None |
| LLM08 Vector and embedding weaknesses | Not used | Not applicable |
| LLM09 Misinformation | Numbers, tickets and evidence are checked by code. Missing risks are shown | Numbers in words and weak reasoning are not caught |
| LLM10 Unbounded consumption | At most 3 planning rounds and 2 drafts per run, time limits, request size limits | The API has no rate limit |

## Effect on people

The agent talks about work, not about individuals. Owners are roles, blaming words are refused, and every brief states what it does not conclude. Don't use it to judge a person's performance.
