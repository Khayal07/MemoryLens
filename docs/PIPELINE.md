# The search pipeline

`SearchPipeline.run` in `backend/app/ai/pipeline.py`. Files below are in `backend/app/ai/`.

## 1. Clean and translate (`cleaning.py`, `language.py`)

A memory has 3 to 1000 characters. Repeated spaces and line breaks become one space, the words
stay as they are.

The embedding model and the reranker only know English, so other memories are translated
first: those with a letter outside a to z, with a common Azerbaijani word ("bir film var idi"),
or without any common English word. The language model still gets the original
text and answers in the language of the page. If the translation fails, the original text is
searched.

## 2. Find candidates (`retriever.py`, `fusion.py`)

Two searches in one category:

| Search | How | Finds |
|---|---|---|
| By meaning | cosine distance between `bge-small-en-v1.5` vectors (384 numbers) | "dad" for "father" |
| By words | Postgres full text; one shared word is enough | names and rare words |

Their rankings are merged with weighted reciprocal rank fusion: an item gets
`weight / (60 + rank)` from each list, with weight 1.0 for meaning and 0.6 for words. It uses
places instead of scores, because the two scores can't be compared.

Songs get one step more. The catalog has no lyrics, so a quoted line would find nothing. The
model first names the song it thinks of, and that title is added to both searches.

## 3. Read closely (`reranker.py`)

The vectors were made without knowing the question. A cross-encoder
(`ms-marco-MiniLM-L6-v2`) reads memory and catalog text together, which is slower and more
exact. It orders the best 30 and passes on 12.

Both local models run with ONNX Runtime on the CPU (`local_model.py`), one text at a time. On one
CPU the 30 texts take 1.6 seconds this way, and 5.6 seconds and six times the memory as one batch.

## 4. Ask the model (`llm.py`, `llm_output.py`, `prompts/`)

Three calls run in parallel:

- **Rate**: how well does each of the 12 fit, and why. Ids that weren't in the list are dropped.
- **Name**: which title is this, from your own knowledge.
- **Ask**: one question that would separate the candidates.

Replies must be JSON of a fixed shape and are checked with Pydantic. A rating that can't be read
is asked for once more; the other two are left out. Memory and catalog texts are passed as
marked data, not as instructions, and the model has no tools, so a hidden instruction in a text
has nothing to act on. `tests/test_prompt_injection.py` covers this.

OpenAI is asked first, OpenRouter if it fails. If neither answers, the local ranking is the
result and `degraded` is true.

## 5. Order the results (`confidence.py`, `matching.py`, `outside.py`)

Results come in the order of the model's rating, or of the reranker if the model didn't answer.

Confidence is a sum: 50 points for the model's rating, 35 for the reranker, 15 for the search.
Without a rating the other two are scaled up. The page doesn't show the sum, because it is
not a probability. It decides two things:

- Below 73, the title the model named is considered. If search found the same title, that
  row moves up. If the catalog has it but search missed it, the row is fetched. Otherwise it
  is added as a title from outside the catalog, marked as such, with at most 90.
- Below 65, or with an outside title on top, the follow-up question is shown.

Votes move an item by at most 8 points in later searches.

## 6. Show why (`evidence.py`, `sentences.py`)

The memory is split into up to four parts. For each part and each result, the embedding model
finds the closest sentence of the catalog text. Words both texts share, also in another form
("tattoos", "tattooed"), are returned for marking.

Two unrelated texts already have a closeness of about 0.48, so the page treats less than 0.5
as no match.

## Cache

The same memory in the same category and language is answered from Redis for ten minutes and
doesn't count towards the daily limit. Votes are applied after the cache, so they work at once.
