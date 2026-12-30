"""Runs a local model with ONNX Runtime on the CPU. The files are downloaded while the image
is built, see scripts/fetch_models.py."""

from collections.abc import Callable
from functools import lru_cache, wraps
from pathlib import Path
from threading import Lock

from app.core.config import get_settings

MAX_TOKENS = 512


def load_once[T](load: Callable[[], T]) -> Callable[[], T]:
    """Like lru_cache, but callers that arrive during the first call wait for its result.
    Otherwise each of them would load the models again, and a small server has no room for a
    second copy."""
    lock = Lock()
    cached = lru_cache(load)

    @wraps(load)
    def get() -> T:
        with lock:
            return cached()

    return get


class LocalModel:
    """Safe to share between threads."""

    def __init__(self, name: str) -> None:
        # Imported here, so that the app and the tests start without them.
        import onnxruntime
        from tokenizers import Tokenizer

        folder = Path(get_settings().model_dir) / name
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.enable_truncation(MAX_TOKENS)
        self._tokenizer.no_padding()

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = cpu_limit() or 0  # 0: all
        self._session = onnxruntime.InferenceSession(
            folder / "model.onnx", options, providers=["CPUExecutionProvider"]
        )

    def run(self, text: str, second: str | None = None):
        """The first output of the model, as a numpy array. One text at a time: on a small
        server batches are slower and need several times the memory."""
        import numpy as np

        encoded = self._tokenizer.encode(text, second)
        inputs = {
            "input_ids": encoded.ids,
            "attention_mask": encoded.attention_mask,
            "token_type_ids": encoded.type_ids,
        }
        batch = {name: np.array([values], dtype=np.int64) for name, values in inputs.items()}
        return self._session.run(None, batch)[0][0]


def cpu_limit(file: Path = Path("/sys/fs/cgroup/cpu.max")) -> int | None:
    """The CPUs this container may use, which os.cpu_count() doesn't know."""
    try:
        quota, period = file.read_text().split()
        return max(1, int(quota) // int(period))
    except (OSError, ValueError):  # not in a container, or "max": no limit
        return None
