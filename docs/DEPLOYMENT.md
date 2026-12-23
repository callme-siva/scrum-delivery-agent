# Deployment

## Offline demo

The `web` folder is a normal Next.js app and needs no settings. You can host it on any service that runs Next.js, with `web` as the root folder. **Not tested on a hosting service yet.**

## Server for live mode

Made for your own computer. There is no login or rate limit, so don't put it on the internet as it is.

| Setting | Meaning | Default |
|---|---|---|
| `SCRUM_AGENT_CORS_ORIGINS` | Web addresses that may use the API | `http://localhost:3000,http://127.0.0.1:3000` |
| `SCRUM_AGENT_ALLOWED_HOSTS` | Host names the API answers to | `localhost,127.0.0.1` |
| `SCRUM_AGENT_DB` | File for saved runs | `runs.sqlite` |
| `SCRUM_AGENT_MODEL_<PROVIDER>` | Another model for a provider | See [MODELS.md](MODELS.md) |

The web app needs `NEXT_PUBLIC_API_BASE_URL` with the server address when you build or start it.

To delete all saved runs, stop the server and delete `runs.sqlite`.
