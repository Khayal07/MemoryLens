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
  migrations/     Alembic, both compose files run them before the API starts
  scripts/        ingest, eval, cover backfills, landing page examples, copying the catalog
  eval/           the three query sets and all result files
  tests/          unit tests, and integration tests with a real Postgres
frontend/
  src/pages/      one file per screen
  src/components/ shared parts: search box, result, details, layout
  src/auth/       session, login and register
  src/lib/        API client, evidence, links, small hooks
  src/i18n/       all texts, English and Azerbaijani
  src/examples/   recorded answers for the landing page
  middleware.ts   runs on Vercel in front of /api and adds the visitor's address
  tests/          tests for the logic in lib and i18n
```

## Tests

You need Python 3.12 and Node 24.

```bash
cd backend
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]" uv   # .venv/bin on macOS and Linux
.venv/Scripts/uv run scripts/fetch_models.py                      # downloads 225 MB, keeps 160
.venv/Scripts/python -m pytest -q
.venv/Scripts/ruff check .

cd ../frontend
npm install && npm test && npm run build
```

Without the model files, the tests that compare their numbers with the expected ones are skipped.

Integration tests need a Postgres with pgvector and a database of their own: they empty it, so
its name must end in `_test`. Without `TEST_DATABASE_URL` they are skipped:

```bash
docker compose exec postgres createdb -U memorylens memorylens_test
export TEST_DATABASE_URL=postgresql+psycopg://memorylens:memorylens@localhost:5432/memorylens_test
```

In PowerShell the second line is `$env:TEST_DATABASE_URL = "..."`.

No test calls a paid API.

## Good to know

- Changing `.env` needs `docker compose up -d --force-recreate api`. A restart keeps the old
  values.
- After a change of `backend/pyproject.toml` or `scripts/fetch_models.py`, run
  `docker compose up -d --build api`.
- The frontend container mounts `src`, `public` and `index.html`. After changing
  `package.json` or `vite.config.ts`, run `docker compose up -d --build frontend`.
- Answers are cached for ten minutes. When testing prompts, change a word in the memory.
- The landing page shows recorded answers. To record them again (six searches per language, less
  than a cent), use Git Bash or another Unix shell, because PowerShell 5 writes UTF-16:

  ```bash
  docker compose exec -T api python -m scripts.save_examples en > frontend/src/examples/en.json
  ```
