"""The local models must keep giving the numbers the catalog was embedded with. The expected
ones come from PyTorch and sentence-transformers, which the app used before."""

import io
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.ai.local_model import LocalModel, cpu_limit, load_once
from app.core.config import get_settings
from scripts import fetch_models

FILES = [Path(get_settings().model_dir) / name / "model.onnx" for name in fetch_models.MODELS]
needs_models = pytest.mark.skipif(
    not all(file.exists() for file in FILES) and not os.environ.get("CI"),
    reason="run scripts/fetch_models.py first",
)
LONG = "A lighthouse keeper finds a stranger on the beach. " * 80  # more than 512 tokens

# The first numbers of each vector.
VECTORS = {
    "Finding Nemo. Nemo, an adventurous young clownfish, is unexpectedly taken from his home.": [
        -0.02609, 0.00686, 0.0769, -0.02102, -0.01391, -0.06017,
    ],
    "Bir adam təyyarə qəzasından sonra adada tək qalır və topla danışır": [
        -0.01773, 0.02242, -0.01166, -0.0115, -0.01883, 0.00292,
    ],
    "İSTANBUL’da qış: “Ətir”, naïve café 東京 😀": [
        -0.03013, 0.00984, 0.01501, 0.04346, -0.02102, -0.02545,
    ],
    LONG: [-0.04276, 0.00975, -0.0309, -0.01074, 0.06804, 0.00766],
}  # fmt: skip
SCORES = {
    "a clownfish looks for his son": [6.525, -11.3274, -11.2237, -10.9989],
    "balaca balığı dalğıc aparır, atası onu axtarır": [-11.1108, -10.8285, -10.2584, -10.3503],
}


@needs_models
def test_vectors_fit_the_stored_ones():
    from app.ai.embedder import Embedder

    embedder = Embedder()
    for vector, expected in zip(embedder.embed_texts(list(VECTORS)), VECTORS.values(), strict=True):
        assert len(vector) == 384
        assert sum(x * x for x in vector) == pytest.approx(1)
        assert vector[:6] == pytest.approx(expected, abs=2e-5)
    assert embedder.embed_query("a clownfish looks for his son")[:6] == pytest.approx(
        [0.03193, 0.00545, -0.00955, -0.03196, -0.00158, -0.07768], abs=2e-5
    )


@needs_models
def test_reranker_scores():
    from app.ai.reranker import CrossEncoderReranker
    from app.ai.types import Candidate

    candidates = [
        Candidate(
            1,
            "Finding Nemo",
            "Nemo, a young clownfish, is taken from his home and his father looks for him.",
        ),
        Candidate(2, "Jaws", "A shark attacks swimmers at a summer resort."),
        Candidate(3, "Bohemian Rhapsody", "", metadata={"artist": "Queen"}),
        Candidate(4, "Long", LONG),
    ]
    reranker = CrossEncoderReranker()
    for query, expected in SCORES.items():
        ranked = reranker.rerank(query, candidates)
        assert [c.rerank_score for c in candidates] == pytest.approx(expected, abs=2e-4)
        assert ranked[0].item_id == expected.index(max(expected)) + 1


@pytest.mark.parametrize(
    ("cpu_max", "cpus"),
    [("100000 100000", 1), ("50000 100000", 1), ("250000 100000", 2), ("max 100000", None)],
)
def test_cpu_limit_of_a_container(tmp_path, monkeypatch, cpu_max, cpus):
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: range(os.cpu_count()), raising=False)
    file = tmp_path / "cpu.max"
    file.write_text(cpu_max + "\n")
    assert cpu_limit(file) == cpus


def test_a_container_tied_to_one_core(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: {3}, raising=False)
    assert cpu_limit(tmp_path / "missing") == 1


def test_simultaneous_first_searches_load_the_models_once():
    loads = []

    @load_once
    def load():
        loads.append(1)
        time.sleep(0.05)
        return object()

    with ThreadPoolExecutor(8) as pool:
        models = list(pool.map(lambda _: load(), range(8)))
    assert len(loads) == 1
    assert len(set(models)) == 1


def test_a_missing_model_says_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "model_dir", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="fetch_models"):
        LocalModel("embedder")


def test_a_changed_model_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(
        fetch_models.urllib.request, "urlopen", lambda *_, **__: io.BytesIO(b"something else")
    )
    with pytest.raises(SystemExit, match="checksum"):
        fetch_models.fetch(tmp_path)
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == []
