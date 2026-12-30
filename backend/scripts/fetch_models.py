"""Download the two local models in exactly these versions and check every file.

    python scripts/fetch_models.py [folder]     # default: models/

Runs while the image is built, so that nothing is downloaded when the app runs. Needs only
the standard library. The ONNX files are the ones the authors of the models published.

After switching to another embedding model, or another version of it, the stored vectors have
to be made again: `python -m scripts.ingest --embed-again`."""

import hashlib
import sys
import urllib.request
from pathlib import Path

# The checksums are SHA-256. Both models use the same tokenizer.
TOKENIZER = "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"
MODELS = {
    "embedder": {
        "repo": "BAAI/bge-small-en-v1.5",
        "revision": "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
        "files": {
            "onnx/model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
            "tokenizer.json": TOKENIZER,
        },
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
            if target.exists() and _sha256(target) == checksum:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_suffix(".partial")
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{path}"
            with urllib.request.urlopen(url, timeout=60) as source, partial.open("wb") as file:
                while chunk := source.read(1 << 20):
                    file.write(chunk)
            if (found := _sha256(partial)) != checksum:
                partial.unlink()
                raise SystemExit(f"{url} has the checksum {found}, expected {checksum}")
            partial.replace(target)
            print(f"{target} ({target.stat().st_size / 1e6:.0f} MB)")


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


if __name__ == "__main__":
    fetch(Path(sys.argv[1] if len(sys.argv) > 1 else "models"))
