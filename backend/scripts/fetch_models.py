# /// script
# requires-python = ">=3.12"
# dependencies = ["onnx==1.24.0", "protobuf==7.37.1", "numpy>=2.1"]
# ///
"""Download the two local models in exactly these versions and check every file.

    uv run scripts/fetch_models.py [folder]     # default: models/
    python scripts/fetch_models.py [folder]     # with the packages above installed

Runs while the app is built, so that no model is downloaded when it runs. The ONNX files are
the ones the authors of the models published.

The weights of the embedder are float16 numbers stored as float32. Stored as float16 the file
has half the size, and the results are exactly the same. Without that the app doesn't fit into
a Vercel function.

After switching to another embedding model, or another version of it, the stored vectors have
to be made again: `python -m scripts.ingest --embed-again`."""

import hashlib
import sys
import urllib.request
from pathlib import Path

# SHA-256 of the published files. Both models use the same tokenizer.
TOKENIZER = "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"
MODELS = {
    "embedder": {
        "repo": "BAAI/bge-small-en-v1.5",
        "revision": "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
        "files": {
            "onnx/model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
            "tokenizer.json": TOKENIZER,
        },
        "halved": "5a967f7219a0a2c550472606e60079d7d22a32153501dde7114bbc44b54ff6b3",
    },
    "reranker": {
        "repo": "cross-encoder/ms-marco-MiniLM-L6-v2",
        "revision": "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "files": {
            "onnx/model.onnx": "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
            "tokenizer.json": TOKENIZER,
        },
    },
}


def fetch(folder: Path) -> None:
    for name, model in MODELS.items():
        for path, checksum in model["files"].items():
            target = folder / name / Path(path).name
            halved = model.get("halved") if target.suffix == ".onnx" else None
            if target.exists() and _sha256(target) == (halved or checksum):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_suffix(".partial")
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{path}"
            with urllib.request.urlopen(url, timeout=60) as source, partial.open("wb") as file:
                while chunk := source.read(1 << 20):
                    file.write(chunk)
            _check(partial, checksum)
            if halved:
                _halve(partial)
                _check(partial, halved)
            partial.replace(target)
            print(f"{target} ({target.stat().st_size / 1e6:.0f} MB)")


def _halve(path: Path) -> None:
    """Store the weights as float16 wherever that loses nothing. When the model loads, they
    are turned back into float32, which it still calculates with."""
    import numpy as np
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    model = onnx.load(path)
    to_float32 = []
    for weight in model.graph.initializer:
        if weight.data_type != TensorProto.FLOAT:
            continue
        values = numpy_helper.to_array(weight)
        half = values.astype(np.float16)
        if not np.array_equal(half, values):
            continue
        name = weight.name
        weight.CopyFrom(numpy_helper.from_array(half, f"{name}.half"))
        to_float32.append(helper.make_node("Cast", [f"{name}.half"], [name], to=TensorProto.FLOAT))
    nodes = [*to_float32, *model.graph.node]
    del model.graph.node[:]
    model.graph.node.extend(nodes)
    onnx.save(model, path)


def _check(path: Path, checksum: str) -> None:
    if (found := _sha256(path)) != checksum:
        path.unlink()
        raise SystemExit(f"{path} has the checksum {found}, expected {checksum}")


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


if __name__ == "__main__":
    fetch(Path(sys.argv[1] if len(sys.argv) > 1 else "models"))
