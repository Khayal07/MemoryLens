# The catalog

Search only finds what is in here. The numbers are from the development database on
30 December 2026.

| Category | Items | Source | Key needed |
|---|---|---|---|
| Movies | 719 | TMDB | yes |
| TV | 796 | TMDB | yes |
| Actors | 500 | TMDB | yes |
| Books | 362 | Open Library | no |
| Games | 300 | RAWG | yes |
| Songs | 46 | a list in the repo, covers from iTunes | no |

Songs are a list written for this project. Free music databases have titles and artists but no
description of what a song is about, and that is what people remember.

## Loading it

```bash
docker compose exec api python -m scripts.ingest --all                        # everything
docker compose exec api python -m scripts.ingest --category movies --limit 200
docker compose exec api python -m scripts.ingest --category books --refresh   # same items, current text
docker compose exec api python -m scripts.ingest --embed-again                # same texts, new vectors
docker compose exec api python -m scripts.backfill_song_covers
docker compose exec api python -m scripts.backfill_posters                    # needs OMDB_API_KEY
```

`--limit` is per category and 1000 by default, so a new catalog is larger than the one above.
A category without its key loads a small built-in sample instead (5 to 8 items, songs all
46). `--source fixture` forces the sample, `--source live` forces the outside catalog.

Running it again updates items and never duplicates them: an item is identified by its
category and its id in the source. The vector and the keyword index of each item are written
at the same time, so a search only reads the database.

## Copying it to a hosted database

```bash
docker compose exec api python -m scripts.load_catalog
```

It asks for the address of the other database and doesn't show it. Then it creates or updates the
tables there and copies every item with its vector, so nothing is downloaded or calculated again.
A second run writes only what has changed. It never deletes anything, and accounts, searches and
titles from outside the catalog stay at home. The 2,723 items take 27 MB.

## What text is stored

The search can only match what the text says, so the adapters collect more than the short
blurb:

- **Actors**: the biography plus the roles they are known for and what those films are about.
  People remember "the one who plays Neo", not where someone was born.
- **Books**: the description, or the first sentence if there is none, or else the subjects.
  Plus the author. Titles are the English ones.
- **Songs**: what the song is about, plus title and artist.

## Titles from outside the catalog

If the model names a title the catalog doesn't have, it is stored with an id starting with
`gpt:`, a cover from the matching source, and no vector. It can be saved and shared, but
search never finds it.
