# Development

## Layout

```
backend/
  app/api/v1/     routes
  app/services/   use cases
  app/ai/         search pipeline and prompts
  app/infra/      database models, Redis, outside catalogs
  app/ingest/     catalog adapters
  app/core/       settings, limits, errors, logging, passwords and tokens
  migrations/     Alembic, runs when the API starts
  scripts/        ingest, eval, cover backfills, landing page examples
  eval/           the three query sets and all result files
  tests/          unit tests, and integration tests with a real Postgres
frontend/
  src/pages/      one file per screen
  src/components/ shared parts: search box, result, details, layout
  src/auth/       session, login and register
  src/lib/        API client, evidence, links, small hooks
  src/i18n/       all texts, English and Azerbaijani
  src/examples/   recorded answers for the landing page
  tests/          tests for the logic in lib and i18n
```

## Tests

```bash
cd backend
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"   # .venv/bin on macOS and Linux
.venv/Scripts/python -m pytest -q
.venv/Scripts/ruff check .

cd ../frontend
npm install && npm test && npm run build
```

Integration tests need a Postgres with pgvector and an empty database. Without
`TEST_DATABASE_URL` they are skipped:

```bash
docker compose exec postgres createdb -U memorylens memorylens_test
export TEST_DATABASE_URL=postgresql+psycopg://memorylens:memorylens@localhost:5432/memorylens_test
```

No test calls a paid API.

## Good to know

- Changing `.env` needs `docker compose up -d --force-recreate api`. A restart keeps the old values.
- The frontend container mounts `src`, `public` and `index.html`. After changing
  `package.json` or `vite.config.ts`, run `docker compose up -d --build frontend`.
- Answers are cached for ten minutes. When testing prompts, change a word in the memory.
- `python -m scripts.save_examples en` records the landing page examples again (six searches,
  less than a cent).
