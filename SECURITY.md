# Security

Found a problem? Please report it privately: open the **Security** tab of this repository and choose **Report a vulnerability**. Please don't open a public issue.

## How your data and key are handled

- **An API key** (optional) stays in the memory of one browser tab. It goes to your agent server, which passes it to the provider you chose. It is not saved, logged or put in a web address. Choosing another provider clears it.
- **The provider** receives ticket titles, states and check results. See [what the model gets to see](docs/AGENT_DESIGN.md#what-the-model-gets-to-see).
- **Saved runs** are in a local SQLite file, in plain text and without the key.
- **The server** answers only to known host names and web addresses, and limits the size of requests. It has no login or rate limit, so keep it on your own computer.
- **Ollama** is only called on your own computer.
- **The web page** has a strict content policy.
- **All sample data** is made up.

AI risks are in [docs/AI-RISKS.md](docs/AI-RISKS.md).
