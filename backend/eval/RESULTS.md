# Evaluation

## The three sets

| File | Queries | Used for |
|---|---|---|
| `dataset.json` | 48 English, 8 per category | The original set. The app was developed against it. |
| `tuning.json` | 96 English, 16 per category | Choosing between the later changes. The first ones, the new catalog texts among them, were chosen on `dataset`. Titles were drawn at random from the catalog, the queries were written without looking at its texts. |
| `heldout.json` | 48 English, 12 Azerbaijani | Checking the result. No change was chosen because of it, but it was looked at a few times. |

A hit needs the exact title, or an alias listed with the query. Until December 2026 any title
that contained the other counted, so "Avengers: Infinity War" passed for "The Avengers".
Every expected title is in the catalog.

- **recall@k**: share of queries with the right title among the first k.
- **MRR**: average of 1 / place.
- **catalog entry first**: like recall@1, but a title the model only named, without its
  catalog entry, doesn't count. Only entries have a text that can be shown as the reason.

## The whole pipeline, before and after

30 December 2026. "First version" is the code and catalog text of commit `141f5aa`. Its model,
`gpt-4.1-nano`, was shut down in October 2026, so both versions were run with `gpt-4o-mini`,
and the current one again with its new default, `gpt-6-luna`.

| Set | Version | Model | recall@1 | MRR | catalog entry first |
|---|---|---|---|---|---|
| dataset | first | gpt-4o-mini | .958 | .958 | .792 |
| dataset | now | gpt-4o-mini | 1.000 | 1.000 | 1.000 |
| dataset | now | gpt-6-luna | .979 | .990 | **.979** |
| heldout | first | gpt-4o-mini | .950 | .958 | .700 |
| heldout | now | gpt-4o-mini | .933 | .939 | .933 |
| heldout | now | gpt-6-luna | .983 | .992 | **.983** |
| tuning | now | gpt-6-luna | .990 | .990 | **.990** |

Held-out by language, recall@1:

| | first, gpt-4o-mini | now, gpt-4o-mini | now, gpt-6-luna |
|---|---|---|---|
| English (48) | .979 | .979 | .979 |
| Azerbaijani (12) | .833 | .750 | 1.000 |

With the same model the current code loses one more Azerbaijani query than the first version.
That is one query, but it is there.

The misses that remain with `gpt-6-luna`: the model said "La casa de papel" for "Money Heist"
and "Nineteen Eighty-Four" for "1984", so its answer stood above the right entry. The third is
an actor on the tuning set.

**What these numbers don't say.** The queries describe well-known titles, and a strong model
knows most of them by heart. In 14 of the 48 `dataset` queries the search alone didn't put the
right title first (in 8 it wasn't among the first five), and the model did.

## The search alone

No language model, free, repeatable. Azerbaijani queries are not translated here, so 11 of the
12 fail.

| Set | Version | recall@1 | recall@3 | recall@5 | MRR |
|---|---|---|---|---|---|
| dataset | first | .562 | .688 | .708 | .630 |
| dataset | now | .708 | .833 | .833 | .764 |
| tuning | first | .562 | .677 | .729 | .629 |
| tuning | now | .698 | .812 | .865 | .765 |
| heldout | first | .450 | .567 | .600 | .507 |
| heldout | now | .633 | .717 | .717 | .672 |

What each part adds, current code, recall@1 / MRR:

| | dataset | tuning | heldout |
|---|---|---|---|
| words only | .500 / .552 | .448 / .524 | .383 / .448 |
| meaning only | .646 / .702 | .542 / .637 | .533 / .578 |
| both, merged | .688 / .752 | .625 / .678 | .533 / .586 |
| both, then the reranker | .708 / .764 | .698 / .765 | .633 / .672 |

## From PyTorch to ONNX Runtime

Since 31 December 2026 the two local models run with ONNX Runtime. Weights, tokenizer and
versions are the same, so nothing should change, and nothing does:

| Compared with PyTorch | |
|---|---|
| 2,723 stored catalog vectors | largest difference of any number 4.5e-07 |
| 204 queries, 12 of them Azerbaijani | the same 30 nearest entries in the same order, for all |
| 6,120 reranker scores | largest difference 8.6e-06, the same order for all queries |
| Search on all three sets | the same first five for all 204 queries, so the tables of the search alone still hold |

Quantized models are a quarter of the size, but not the same. The vectors no longer fit the
stored ones (cosine down to .945, other nearest entries for 200 of 204 queries), and the
reranker put another entry first in 7 of 68 queries.

What it changes is the server it needs. One container with one CPU of a laptop (Ryzen 5 4600HS),
without the language model, 12 queries from all categories except songs:

| | PyTorch | ONNX Runtime |
|---|---|---|
| Memory after a search | 506 MB | 396 MB |
| Most memory, one search at a time | 791 MB | 396 MB |
| Most memory, four at once | 1,013 MB | 422 MB |
| With a limit of 500 MB | stopped at the first search | runs, also with 8 first searches at once |
| Start until the first answer | 19.9 s | 5.5 s |
| Later searches, median | 10.4 s | 2.3 s |
| Image, uncompressed, with models | 1,876 MB | 646 MB |

PyTorch started one thread for each core of the machine, although the container had one CPU. Told
to use one thread, it needed 14.8 s for the first answer and 3.9 s for later ones, so a part of the
gain comes from that.

On a restored copy of the database `heldout` gives .650 instead of .633, with PyTorch as well. For
large categories Postgres may choose its approximate vector index, and a restored database builds
that index in another order. One query more or less after moving the database is normal.

Later the same day the embedding model was stored as float16, 67 instead of 133 MB. Its weights fit
into float16 without rounding and are turned back while loading, so the vectors stay the same: 547
texts gave identical numbers. The reranker would lose a little, so it stays as it is.

## What helped

- **Better catalog text.** Actors had only a biography, books often only a list of subjects.
  Now actors have their roles and the plots of their known films, books their description.
  This gave most of the gain of the search: nothing can match a text that isn't there.
- **The artist in the text the reranker reads.** Songs in first place went from 17 to 20 of 24.
- **If the catalog has the title the model named, that entry moves up.** The first version often
  showed the model's own answer above it. It still goes wrong for other forms of a title, as in
  the two misses above.
- **`gpt-6-luna`** for all steps, cheaper than `gpt-4o-mini` and better in Azerbaijani.

## What was tried and rejected

- 26 ways to combine search and reranker, among them BM25 and a weighted blend. The best was
  +.019 MRR on 144 queries, with a 90% interval from -.009 to +.047. That can be chance, so the
  simple version stayed. On the 48 original queries alone one of them had looked like a big win.
- Two other embedding models (`arctic-embed-s`, `multilingual-e5-small`).
- Matching each part of a memory against single sentences: better for actors, worse for the
  rest, and it needs another table.
- Ordering results by the confidence they show: -.05 MRR.
- Removing the reranker, which costs time: -.057 MRR (interval -.107 to -.008), so it stays.
- Asking the model for "titles as English catalogs list them": better on `dataset`, worse on
  `tuning`, which decides.

## Repeat it

```bash
docker compose exec api python -m scripts.run_eval --dataset heldout
docker compose exec api python -m scripts.run_eval --dataset tuning --leg vector --no-rerank
docker compose exec api python -m scripts.run_eval --dataset dataset --full     # paid, about $0.03
```

This needs the full catalog. If an expected title is missing from yours, the run stops and lists
it. That can happen with actors, because TMDB's list of popular people changes every day. Each
run is saved in `results/`, one file with the id of every query, its place and the titles found.

## Older numbers

In July 2026 the README reported 91.7% recall@1 for the full pipeline and 54.2% for the search.
Those runs (`results/20260709-*`) counted similar titles as hits and used a model that no longer
exists, so they can't be compared with the tables above.
