# Configuration

Settings come from the environment or from `.env`, a copy of `.env.example`. Git ignores
`.env`. They are read in `backend/app/core/config.py`.

## AI provider

| Variable | Default | Effect |
|---|---|---|
| `OPENAI_API_KEY` | none | Without it, searches use the local ranking only. |
| `OPENAI_MODEL` | `gpt-6-luna` | Must accept `reasoning_effort: "none"` if it is newer than gpt-4. |
| `SONG_IDENTIFY_MODEL` | none | Another model for songs. Blank: the same one. |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | |
| `OPENROUTER_API_KEY` | none | Optional fallback provider (slower, free). |
| `OPENROUTER_MODEL` | `openrouter/free` | |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | |
| `LLM_FALLBACK_ENABLED` | `true` | Ask OpenRouter if OpenAI fails. |

A search with `gpt-6-luna` costs about $0.0005. Set a limit in the OpenAI dashboard too.

## Outside catalogs (optional, a small sample is loaded without them)

| Variable | Used for |
|---|---|
| `TMDB_API_KEY` | Movies, TV, actors. |
| `RAWG_API_KEY` | Games. |
| `OMDB_API_KEY` | Posters TMDB doesn't have (free key at omdbapi.com). |

Books and song covers need no key.

## Database and cache

| Variable | Default | Notes |
|---|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `memorylens` | For the Postgres container. Change them in production. |
| `DATABASE_URL` | the same on `localhost:5432` | `.env.example` has the address inside Docker. `postgresql://` works as well. With a connection pooler, use its address here. |
| `REDIS_URL` | `redis://localhost:6379/0` | With a password: `redis://:<password>@redis:6379/0`. `rediss://` uses TLS and checks the certificate. Blank: no Redis, limits are counted in Postgres. |
| `REDIS_PASSWORD` | none | For the Redis container, production only. |
| `POSTGRES_HOST_PORT`, `REDIS_HOST_PORT` | `5432`, `6379` | Ports on your machine, development only. |

## Auth

| Variable | Default | Notes |
|---|---|---|
| `JWT_SECRET` | `change-me-in-production` | In production the API refuses to start with this value. Make one with `openssl rand -hex 32`. |
| `JWT_ACCESS_TTL_MIN` | `15` | Life of an access token. |
| `JWT_REFRESH_TTL_DAYS` | `7` | Life of a refresh token. |

## Limits and tokens

| Variable | Default | Effect |
|---|---|---|
| `SEARCH_RATE_PER_MIN` | `10` | Searches per user and minute. |
| `SEARCH_DAILY_QUOTA` | `50` | Searches per user and day. Cached answers don't count. |
| `SEARCH_DAILY_TOTAL` | `1000` | Searches per day for all users together. |
| `CLIENT_IP_HEADER` | none | Header in which your proxy sends the visitor's address, see [SECURITY.md](SECURITY.md). |
| `ORIGIN_SECRET` | none | Only on Vercel: the same random value for website and API, so the API believes the address the website sends. |
| `METRICS_TOKEN` | none | Sent as `X-Metrics-Token`. Blank: `/metrics` is open in development and off in production. |
| `ADMIN_TOKEN` | none | Sent as `X-Admin-Token`. Blank: `/admin` doesn't exist. |

## Search

| Variable | Default | Effect |
|---|---|---|
| `RRF_VECTOR_WEIGHT` | `1.0` | Weight of the search by meaning. |
| `RRF_KEYWORD_WEIGHT` | `0.6` | Weight of the search by words. |
| `RERANK_TOP_N` | `12` | Candidates the reranker passes on to the language model. |
| `HYDE_ENABLED` | `false` | Search with a description the model imagines. One more call per search. |
| `SONG_GUESS_ENABLED` | `true` | Let the model name the song before searching. One more call per song search. |
| `TRANSLATE_ENABLED` | `true` | Translate memories that aren't in English for the search. |
| `FREEFORM_ENABLED` | `true` | Let the model name a title from its own knowledge. |
| `FREEFORM_CONFIDENCE_FLOOR` | `65` | That title is used if no result reaches this value plus the margin. |
| `FREEFORM_GREY_MARGIN` | `8` | The margin. |
| `CLARIFY_ENABLED` | `true` | Ask one question if the match is weak. |
| `CLARIFY_FLOOR` | `65` | "Weak" means below this. |

## Local models

| Variable | Default | Effect |
|---|---|---|
| `MODEL_DIR` | `models`, in the image `/opt/models` | Folder with the files of both models. |

Which models these are, their exact versions and checksums are in
`backend/scripts/fetch_models.py`. It runs while the image is built, so the app itself downloads
nothing. After a change of the embedding model run `python -m scripts.ingest --embed-again`.
Another vector size also needs a migration and `EMBEDDING_DIM` in `backend/app/infra/models.py`.

## App

| Variable | Default | Effect |
|---|---|---|
| `ENV` | `production` | `development` allows the default `JWT_SECRET` and opens `/docs` and `/metrics`. `.env.example` sets it. |
| `CORS_ORIGINS` | `http://localhost:5173` | Sites that may call the API, separated by commas. |
