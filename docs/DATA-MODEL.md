# Database

Postgres 16 with pgvector. The tables are in `backend/app/infra/models.py`, the migrations in
`backend/migrations/versions/`.

Fields that only one category has live in `items.metadata` (JSONB), so a new category needs an
adapter and a `categories` row, but no new tables or columns.

## Tables

### `users`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| email | varchar(320) | unique, indexed |
| password_hash | varchar(255) | Argon2 |
| created_at | timestamptz | |

### `categories`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| key | varchar(32) | unique: `movies`, `tv`, `songs`, `books`, `games`, `actors` |
| display_name | varchar(64) | |
| config_json | jsonb | not used any more |

### `items`: the catalog
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| category_id | FK → categories | indexed |
| external_id | varchar(128) | id in the source, or `gpt:<slug>` for titles from outside the catalog |
| title | varchar(512) | indexed |
| description | text | |
| metadata | jsonb | year, artist, author and so on, depending on the category |
| image_url, source_url | text | cover, and the page of the title |
| created_at | timestamptz | |

Unique: `(category_id, external_id)`. A title the model named and the catalog doesn't have is
stored as a `gpt:<slug>` row without a vector. It can be saved and voted on, but never found.

### `item_embeddings`: the search index
| Column | Type | Notes |
|---|---|---|
| item_id | FK → items PK | cascade delete |
| embedding | vector(384) | from bge-small-en-v1.5, HNSW index |
| search_tsv | tsvector | for the search by words, GIN index |

Both searches join this table, so rows without an entry here are never found.

### `searches`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | FK → users (SET NULL) | indexed |
| category_id | FK → categories | |
| raw_query | text | |
| share_token | varchar(22) | unique, empty until the search is shared |
| response_json | jsonb | the whole answer, which history and shared links show again |
| created_at | timestamptz | |

### `search_results`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| search_id | FK → searches | cascade |
| item_id | FK → items | |
| confidence | float | |
| rank | int | |
| reason | text | |

### `result_feedback`
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | FK → users (CASCADE) | |
| search_id | FK → searches (SET NULL) | only linked if owned by the voter |
| item_id | FK → items (CASCADE) | |
| vote | smallint | 1 or -1 |
| created_at | timestamptz | |

Unique: `(user_id, item_id)`. A second vote replaces the first.

### `collections`, `collection_items`
Saved titles in named lists. Unique: `(user_id, name)` and `(collection_id, item_id)`. Deleted
with their user.

### `daily_challenges`, `challenge_attempts`
- `daily_challenges`: one row per `challenge_date` (unique), an `item_id`, and three
  `clues` (JSONB). The model writes them once a day for everyone.
- `challenge_attempts`: one row per player and day with `guesses_used` and `solved`.

### `rate_limits`
Request counters, only used without Redis: `key`, `count` and `expires_at`. Rows whose time is over
are deleted when another counter starts.

## Relationships

```
users 1─* searches 1─* search_results *─1 items *─1 categories
users 1─* collections 1─* collection_items *─1 items
users 1─* result_feedback *─1 items
users 1─* challenge_attempts *─1 daily_challenges *─1 items
items 1─1 item_embeddings
```

## Migration history

| Rev | Adds |
|---|---|
| `0001_initial` | users, categories, items, item_embeddings, searches, search_results, search indexes |
| `0002_collections` | collections, collection_items |
| `0003_feedback` | result_feedback |
| `0004_share` | searches.share_token, searches.response_json |
| `0005_challenge` | daily_challenges, challenge_attempts |
| `0006_rate_limits` | rate_limits |

Both compose files run `alembic upgrade head` before the API starts. The image alone doesn't, and
neither does Vercel. There `scripts.load_catalog` does it.
