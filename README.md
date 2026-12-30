# Misremember

**Misremember it. We'll still find it.**

You remember a scene but not the title: *"twelve people arguing in one room over a verdict"*.
Misremember finds the movie, TV show, song, book, game or actor, and shows which sentences of
its catalog match which part of your memory. In English and Azerbaijani.

## The problem

A keyword search needs words from the title or the description, and those are exactly what you
forgot. A language model can guess, but it sounds just as sure when it is wrong, and it can't
show where the answer comes from.

So Misremember searches a real catalog of 2,723 titles first and uses the model to judge what
was found. The reason under a result is a quote from the catalog next to your own words, not
something the model wrote. If the model knows a title the catalog doesn't have, the page
says so.

## How it works

```
 memory ─► translate if needed
            │
            ├─► search by meaning (pgvector) ─┐
            └─► search by words (Postgres) ───┴─► merge ─► cross-encoder reads the best 30
                                                                   │ keeps 12
                    language model: rate the 12, name a title, ask one question
                                                                   │
              order the results ─► find the matching sentences ─► answer
```

| Part | Built with |
|---|---|
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Search | Postgres 16 with pgvector, full text, reciprocal rank fusion |
| Local models | `bge-small-en-v1.5` for vectors, `ms-marco-MiniLM-L6-v2` for reranking |
| Language model | OpenAI `gpt-6-luna`, OpenRouter as fallback |
| Cache and limits | Redis |
| Frontend | React, TypeScript, Vite, plain CSS |

Everything except the language model runs on the CPU of the server. A search costs about
$0.0005. Without an API key it still works, with the local ranking only.

More: [architecture](ARCHITECTURE.md), [the pipeline step by step](docs/PIPELINE.md),
[security](docs/SECURITY.md), [API](docs/API.md), [catalog](docs/CATALOG.md),
[database](docs/DATA-MODEL.md), [settings](docs/CONFIGURATION.md),
[development](docs/DEVELOPMENT.md), [history](docs/CHANGELOG.md).

## Results

Measured on 30 December 2026. A hit needs the exact title in first place.

| | First version | Now, same model | Now |
|---|---|---|---|
| Language model | gpt-4o-mini | gpt-4o-mini | gpt-6-luna |
| **Right catalog entry first**, development set (48) | 79.2% | 100% | **97.9%** |
| **Right catalog entry first**, held-out set (60) | 70.0% | 93.3% | **98.3%** |
| Right title first, also from outside the catalog, development set | 95.8% | 100% | 97.9% |
| Right title first, also from outside the catalog, held-out set | 95.0% | 93.3% | 98.3% |
| Search alone, no language model, development set | 56.2% | 70.8% | |
| Search alone, no language model, held-out set | 45.0% | 63.3% | |

How to read this:

- The first version often named the right title but didn't connect it to the catalog, so there
  was nothing to show as a reason. That is the main improvement.
- The queries describe well-known titles, and the model knows most of them. In 14 of the 48
  development queries the search alone missed and the model's knowledge found the entry.
  Expect less for obscure titles.
- The sets are small: one query is about 2 points. Changes were chosen on a third set of 96
  queries, the held-out set only checks them.
- The held-out set has 12 Azerbaijani queries. The search alone puts 1 of them first, because
  these numbers leave the translation out; the whole pipeline all 12.
- The first version ran with `gpt-4.1-nano`, which no longer exists, so it was measured with
  `gpt-4o-mini`.

What each part contributes, what was tried and rejected, and how to repeat it:
[backend/eval/RESULTS.md](backend/eval/RESULTS.md).

## Run it

You need Docker.

```bash
cp .env.example .env          # add OPENAI_API_KEY, and TMDB_API_KEY and RAWG_API_KEY for the full catalog
docker compose up --build -d
docker compose exec api python -m scripts.ingest --all
```

Open http://localhost:5173 and create an account. The first search takes longer, because the
local models are loaded then.

Books and songs load without a key. Movies, TV, games and actors get a sample of 5 to 8 items
each if their key is missing; TMDB and RAWG keys are free.

If port 5432 or 6379 is taken, set `POSTGRES_HOST_PORT` or `REDIS_HOST_PORT` in `.env`.

## Deploy it

`docker-compose.prod.yml` runs the same app with a built frontend behind nginx and no open
database ports:

```bash
cp .env.example .env.prod     # then set the values below
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

| Setting | Value |
|---|---|
| `ENV` | `production` |
| `JWT_SECRET` | `openssl rand -hex 32`. The API doesn't start without it. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | your own, also inside `DATABASE_URL` |
| `REDIS_PASSWORD` | your own, also inside `REDIS_URL`: `redis://:<password>@redis:6379/0` |
| `OPENAI_API_KEY` | with a monthly limit set at OpenAI |

The site is on port 8080. Put a proxy with TLS in front of it.

It also runs on Vercel (`frontend/`, see `vercel.json`) with the API on Railway. Then set
`CLIENT_IP_HEADER`, as [docs/SECURITY.md](docs/SECURITY.md) explains.

---

Titles and images come from TMDB, iTunes, Open Library and RAWG. This product uses the TMDB API
but is not endorsed or certified by TMDB. The project started as the final project of an AI
course.
