# Changelog

Oldest first. Numbers and names in older entries are from their time; the current ones are in
the README. `git log` has the full record.

## Foundation (Phases 0–8)

The core product, built in eight phases.

- **Phase 0 — Scaffold** (`a096638`): backend/frontend/infra skeleton, Docker Compose.
- **Phase 1 — Data model** (`9bd1436`): tables + initial migration; per-category JSONB.
- **Phase 2 — Ingestion + embeddings** (`7988f80`): catalog adapters, local bge embeddings.
- **Phase 3 — Retrieval** (`282437f`): hybrid pgvector + tsvector, RRF fusion, cross-encoder rerank.
- **Phase 4 — Reasoning** (`ec303c2`): LLM ranking/explanation, full pipeline, confidence.
- **Phase 5 — API + auth** (`1be42e5`): REST, JWT, history, rate limiting.
- **Phase 6 — Frontend SPA** (`4717911`): the "Lens/Recall" React app.
- **Phase 7 — Observability** (`c4b9cff`): structured logs, caching, readiness, metrics.
- **Phase 8 — CI** (`c2b267a`): GitHub Actions — backend lint+tests, frontend build.

## Real catalog & search quality

- Live OpenLibrary (books) + RAWG (games) adapters (`5fbd2d6`); 46 curated songs
  (`3fcef90`).
- Search quality: keyword OR, HyDE, weighted RRF, deeper rerank (`885a9c8`).

## AI upgrade & free-form fallback

- OpenAI `gpt-4.1-nano` primary with OpenRouter fallback (`0d1d2f8`).
- Free-form LLM fallback when the catalog match is weak (`0019421`), later made
  engageable — materialized, saveable, votable, sourced (`086067a`).
- Result visualization redesign: hero card, aperture dial, AI-knowledge badge (`3f0152d`).

## Frontend transformation

- Tailwind v4 + framer-motion, UI primitive library, premium layout, route
  code-splitting (`33660e4`→`9fb9666`).
- Aurora/glass visual system: living background, 3D tilt cards, glass surfaces,
  spatial page transitions (`3a9a3ba`→`1815b36`).

## Multilingual & correctness fixes

- Azerbaijani search (translate for retrieval, answer in-language) (`8f91c83`).
- Language-slip guards: no Russian/Portuguese drift (`7e7ff5f`, `bb426bb`).
- Grey-zone verification, category-instance answers, no blank reasons
  (`07f57de`, `b13255e`, `38203fa`).
- Free-form images for all six categories (OMDb/TMDB/iTunes/OpenLibrary/RAWG)
  (`88a0b85`, `3f1037d`, `3f6a14f`, `eb9d828`).

## Engagement features

- Similar items, collections, feedback loop, public share, analytics dashboard
  (`cb668c1`→`7d479d2`).

## The nine-feature batch

- Photo-develop poster reveal (`f5f962e`).
- Voice input with live waveform + silence auto-stop (`b7691d7`, `624db8d`).
- Multi-fragment recall board (`024c1b2`).
- Confidence breakdown rings that explain themselves (`5246517`→`455b91f`).
- Memory Lane — history as a poster timeline (`77d1106`).
- Memory Constellation — similarity star map with pan/zoom (`d94511c`, `a846406`).
- Akinator mode — one clarifying question (`3820173`).
- Daily challenge — three flipping clues (`e4f3541`).
- Cinematic scroll landing for signed-out visitors (`7bb9c85`).
- Duplicate-hero / rich-description / real-explanation fixes (`d6001de`).

## Evaluation & security (pre-deploy)

- **Retrieval benchmark** (`a780013`): 48-query dataset, recall@k/MRR harness, 6
  ablations. Retrieval 54% recall@1 vs full pipeline 92%. See
  [../backend/eval/RESULTS.md](../backend/eval/RESULTS.md).
- **Security hardening** (`368a316`→`4e1aa5d`): login-required search + per-user rate
  limit & daily quota, feedback IDOR fix, similar-items cap, JWT prod fail-fast,
  docs/metrics gating, security headers, production compose + non-root API image. See
  [SECURITY.md](SECURITY.md).
- **Documentation**: this `docs/` set.

## December 2026: rework

- **Name**: MemoryLens became Misremember. Repository, database and package names stayed.
- **Search**: catalog texts of actors and books rewritten, exact title matching, results show
  the matching catalog sentences, `gpt-6-luna` replaces the discontinued `gpt-4.1-nano`.
- **Evaluation**: two new query sets, stricter scoring, everything measured again.
  See [../backend/eval/RESULTS.md](../backend/eval/RESULTS.md).
- **Security**: limits survive forged headers and a Redis failure, keys stay out of logs,
  usage figures are per user, prompt injection tests. See [SECURITY.md](SECURITY.md).
- **Interface**: rebuilt from scratch around the matching sentences, with a dark and a light
  theme. The menus and switches are glass, with a lens that can be dragged. The fragment board,
  the star map with zoom and the confidence rings are gone.
- **Tests**: integration tests against a real Postgres, and the first frontend tests.
- **Local models**: ONNX Runtime instead of PyTorch, with the same weights and the same results.
  The model files are part of the image. `EMBEDDING_MODEL` and `RERANKER_MODEL` are gone, their
  versions are pinned in `backend/scripts/fetch_models.py`.
- **Hosting**: runs on Vercel with Neon and Upstash. Limits are counted in Postgres while Redis is
  down, a sleeping database gets a second try, and the page says when the server is waking up.
  `scripts.load_catalog` copies the local catalog into a hosted database.
- **Visits**: Vercel Web Analytics counts page views, without cookies. Share links and search numbers
  are removed before anything is sent.
