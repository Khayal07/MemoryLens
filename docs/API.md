# API

Base path `/api/v1`, JSON in and out. In development the interactive docs are at
http://localhost:8000/docs.

**Login.** Send `Authorization: Bearer <access_token>`. Access tokens last 15 minutes, refresh
tokens 7 days. Everything needs a login except register, login, refresh, shared searches,
similar items and health.

**Errors** look like `{"error": {"code": "not_found", "message": "..."}}`.

| Status | Code | When |
|---|---|---|
| 401 | `unauthorized` | no token, an expired one, or a wrong password |
| 404 | `not_found` | also for things that belong to someone else |
| 409 | `conflict` | email or collection name already taken, or a guess for a finished challenge |
| 413 | `http_error` | body over 64 KB |
| 422 | `validation_error` | the message names the field, not the value |
| 429 | `rate_limited` | too many requests: wait a minute, 15 minutes for logins to one account, an hour for sign-ups |
| 429 | `daily_limit` | no searches left today |
| 500 | `internal_error` | details are only in the log, under the `X-Request-ID` of the reply |
| 503 | `unavailable` | the database didn't answer, also not at the second try |

## Accounts

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/auth/register` | `email`, `password` (8 to 128 characters) | 201, tokens |
| POST | `/auth/login` | `email`, `password` | tokens |
| POST | `/auth/refresh` | `refresh_token` | new tokens |
| GET | `/auth/me` | | `id`, `email` |

## Searches

| Method | Path | Returns |
|---|---|---|
| POST | `/search` | the answer, see below |
| GET | `/searches` | the last 50 searches, newest first |
| GET | `/searches/{id}` | one of them, exactly as it was answered |
| POST | `/searches/{id}/share` | `token` for a public link, the same one every time |
| GET | `/share/{token}` | a shared search, no login needed |

`POST /search` takes `category` (`movies`, `tv`, `songs`, `books`, `games`, `actors`), `query`
(3 to 1000 characters) and optionally `language` (`en` or `az`) for the answer. It returns:

```jsonc
{
  "query": "a little clownfish gets taken by a diver, his nervous dad crosses the ocean to get him back",
  "category": "movies",
  "search_id": 16,
  "results": [                       // best match first, at most 5
    {
      "item_id": 792,
      "title": "Finding Nemo",
      "description": "Nemo, an adventurous young clownfish, ...",
      "image_url": "https://image.tmdb.org/t/p/w500/...",
      "source_url": "https://www.themoviedb.org/movie/12",
      "metadata": {"year": "2003", "popularity": 26.142},
      "evidence": [                  // why: the closest catalog sentence per part of the memory
        {
          "said": "a little clownfish gets taken by a diver",
          "found": "Nemo, an adventurous young clownfish, is unexpectedly taken from ...",
          "closeness": 0.65,         // cosine similarity; unrelated texts get about 0.48
          "shared": [{"said": "clownfish", "found": "clownfish"}]
        }
      ],
      "ranks": {"meaning": 1, "words": 12, "close_reading": 1},  // null: the model named it
      "reason": "This is Finding Nemo: ...",                      // written by the model
      "confidence": 75.1,            // not a probability; results are ordered by the model's rating
      "breakdown": {"llm": 50.0, "rerank": 10.1, "retrieval": 15.0},
      "confidence_note": null
    }
  ],
  "suggestion": null,                // {"suspected_category", "message"}
  "clarifying_question": null,       // one question if the match is weak
  "translation": null,               // the English text that was searched
  "degraded": false,                 // true: the model didn't answer, search results only
  "catalog_size": 719
}
```

A title from outside the catalog has `metadata.source` = `"gpt-knowledge"` and no evidence.

Limits: 10 searches a minute and 50 a day per user, 1000 a day for all users together. Only
searches that really run count towards the day.

| Method | Path | Notes |
|---|---|---|
| GET | `/items/{id}/similar?limit=6` | closest catalog items, at most 50, no login needed |
| POST | `/feedback` | `item_id`, `vote` (1 or -1), optional `search_id`; one vote per user and item |

## Collections

| Method | Path | Body |
|---|---|---|
| GET | `/collections` | |
| POST | `/collections` | `name` (1 to 80 characters) |
| PATCH | `/collections/{id}` | `name` |
| DELETE | `/collections/{id}` | |
| POST | `/collections/{id}/items` | `item_id` |
| DELETE | `/collections/{id}/items/{item_id}` | |

## Map, usage, daily challenge

| Method | Path | Returns |
|---|---|---|
| GET | `/constellation` | `nodes` (best matches and saved items, at most 60) and `edges` between similar ones |
| GET | `/analytics` | counts for the user's own searches and votes |
| GET | `/challenge/today` | the clues earned so far; the answer only after a right guess or three wrong ones |
| POST | `/challenge/guess` | takes `number` (of the challenge shown) and `guess`; the same shape, plus `correct` |

## Operations

| Method | Path | Notes |
|---|---|---|
| GET | `/health`, `/readyz` | `/health` also shows the address the limits count for. `/readyz` is 503 if Postgres or Redis is down |
| GET | `/metrics` | Prometheus. In production only with `METRICS_TOKEN` set, sent as `X-Metrics-Token` |
| GET | `/admin/catalog/stats` | rows per category |
| POST | `/admin/ingest` | `category`, `source`, `limit` |
| POST | `/admin/backfill/song-covers` | fills missing covers |

The admin paths need `ADMIN_TOKEN` to be set, sent as `X-Admin-Token`. Without it they answer
404.
