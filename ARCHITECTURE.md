# Architecture

```
 browser            React app (Vite, TypeScript)
    │  /api/v1
 FastAPI            api/v1      routes: validation, login, limits
    │               services    one module per use case
    │               ai          the search pipeline
    │               infra       database, Redis, outside catalogs
    ├── Postgres 16 + pgvector  catalog, vectors, keyword index, users, searches
    ├── Redis                   answer cache and request limits
    ├── local models            embeddings and reranker, ONNX Runtime on the CPU
    └── OpenAI → OpenRouter     translation, song names, rating, naming, one question
```

## The search

`ai/pipeline.py` runs these steps. [docs/PIPELINE.md](docs/PIPELINE.md) explains each one.

1. Clean the text. Translate it to English if needed: the local models only know English.
2. Search the catalog twice, by meaning (vectors) and by words (full text), and merge the
   two rankings.
3. Let a cross-encoder read the memory together with each of the best 30 and keep 12.
4. Ask the language model three things at once: rate the 12, name a title from your own
   knowledge, write one follow-up question.
5. Order the results. The named title is used only if the catalog has no confident match.
6. For each part of the memory, find the closest sentence of the catalog text. This is what
   the page shows as the reason.

Steps 2, 3 and 6 run locally and cost nothing, except that for songs the model names a title
before step 2. If the model doesn't answer, the search returns the local ranking and says so
(`degraded`).

## Decisions worth knowing

- **Evidence is computed, not written.** The sentences next to a result come from the same
  embedding model that found it. A language model can invent a reason, a quote from the
  catalog can't be invented. The model's own words are only added where a quote isn't enough.
- **Titles from outside the catalog are stored but never searched.** They get a row without
  a vector, so they can be saved and shared but can't show up as catalog matches.
- **The database connection is given back while the model is thinking.** Calls take seconds,
  and a few slow searches would otherwise use up the pool.
- **The local models are part of the image**, in pinned versions with checksums. Nothing is
  downloaded when the app starts, and the vectors keep fitting the ones in the database. The usage
  reports that ONNX Runtime sends to Microsoft by default are switched off.
- **Limits survive a Redis failure.** Counters move to Postgres, because an outage must not open
  the paid search or the login.
- **Nothing is kept in the process that another copy would need**, and no work is left for after
  the answer. So the API can run as a function that is started, copied and frozen at any time.
- **A sleeping database is given a second try.** If it still doesn't answer, the reply is a 503
  that the page can explain.
- **Past answers are stored whole.** History and shared links show what was found then,
  without running or paying for the search again.
- **One category per search.** It is a filter in SQL, so a film search never returns a song.
  If the memory sounds like another category, the page suggests it.

## Adding a category

1. Add it to `backend/app/domain/categories.py`, and its row to the database with a migration.
2. Write an adapter in `backend/app/ingest/` and add it to `registry.py` there.
3. Add an image lookup in `backend/app/ai/outside.py`.
4. In the frontend, add the key to `lib/types.ts`, its name and two example memories to both
   files of `i18n/`, and an answer to both files of `examples/`.
5. Run `python -m scripts.ingest --category <key>`.

Fields that only one category has live in `items.metadata`, so the tables stay the same.
