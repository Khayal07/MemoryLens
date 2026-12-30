# Configuration

All settings load from environment / `.env` via pydantic-settings
(`backend/app/core/config.py`). Copy `.env.example` → `.env` and fill in. `.env` is
gitignored and must never be committed.

## AI provider

| Variable | Default | Effect |
|---|---|---|
| `OPENAI_API_KEY` | — | Without it, searches use the local ranking only. |
| `OPENAI_MODEL` | `gpt-6-luna` | Must accept `reasoning_effort: "none"` if it is newer than gpt-4. |
| `SONG_IDENTIFY_MODEL` | — | Another model for songs. Blank: the same one. |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | |
| `OPENROUTER_API_KEY` | — | Optional fallback provider (slower, free). |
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

## Database & cache

| Variable | Default | Notes |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `memorylens` | **Change in production.** |
| `DATABASE_URL` | `postgresql+psycopg://memorylens:memorylens@postgres:5432/memorylens` | |
| `REDIS_URL` | `redis://redis:6379/0` | In prod, add a password: `redis://:<pw>@redis:6379/0`. |

## Auth

| Variable | Default | Notes |
|---|---|---|
| `JWT_SECRET` | `change-me-in-production` | **In production (`ENV != development`) the API refuses to start unless changed.** Generate: `openssl rand -hex 32`. |
| `JWT_ACCESS_TTL_MIN` | `15` | Access-token lifetime. |
| `JWT_REFRESH_TTL_DAYS` | `7` | Refresh-token lifetime. |

## Cost / abuse controls

| Variable | Default | Effect |
|---|---|---|
| `SEARCH_RATE_PER_MIN` | `10` | Per-user burst limit on `/search`. |
| `SEARCH_DAILY_QUOTA` | `50` | Searches per user and day. Cached answers don't count. |
| `SEARCH_DAILY_TOTAL` | `1000` | Searches per day for all users together. |
| `CLIENT_IP_HEADER` | — | Header in which your proxy sends the visitor's address, see [SECURITY.md](SECURITY.md). |
| `METRICS_TOKEN` | — | Sent as `X-Metrics-Token`. Blank: `/metrics` is open in development and off in production. |
| `ADMIN_TOKEN` | — | Sent as `X-Admin-Token`. Blank: `/admin` doesn't exist. |

## Retrieval tuning

| Variable | Default | Effect |
|---|---|---|
| `RRF_VECTOR_WEIGHT` | `1.0` | Weight of the semantic leg in fusion. |
| `RRF_KEYWORD_WEIGHT` | `0.6` | Weight of the keyword leg. |
| `RERANK_TOP_N` | `12` | Candidates handed to the cross-encoder / LLM. |
| `HYDE_ENABLED` | `false` | Search with a description the model imagines. One more call per search. |
| `SONG_GUESS_ENABLED` | `true` | Let the model name the song before searching. One more call per song search. |
| `TRANSLATE_ENABLED` | `true` | Translate Azerbaijani memories for the search. |
| `FREEFORM_ENABLED` | `true` | Let the model name a title from its own knowledge. |
| `FREEFORM_CONFIDENCE_FLOOR` | `65` | That title is used if no result reaches this value plus the margin. |
| `FREEFORM_GREY_MARGIN` | `8` | The margin. |
| `CLARIFY_ENABLED` | `true` | Ask one question if the match is weak. |
| `CLARIFY_FLOOR` | `65` | "Weak" means below this. |

## Local models

| Variable | Default |
|---|---|
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` (384-dim) |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L6-v2` |

Another `EMBEDDING_MODEL` needs the matching `EMBEDDING_DIM` in `backend/app/infra/models.py`, a
migration of the vector column if the size differs, and the whole catalog loaded again.

## App

| Variable | Default | Effect |
|---|---|---|
| `ENV` | `production` | `development` allows the default `JWT_SECRET` and opens `/docs` and `/metrics`. `.env.example` sets it. |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed origins. |
