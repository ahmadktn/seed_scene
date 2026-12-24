"""Lazy singleton loader for Granite-3.3-2B-Instruct GGUF using llama.cpp."""

import logging
import threading
import time
from typing import Optional

from llama_cpp import Llama

from .config import CONFIG

logger = logging.getLogger(__name__)

_LOCK = threading.Lock()
_LLM_INSTANCE: Optional[Llama] = None


def load_model(
    repo_id: Optional[str] = None,
    filename: Optional[str] = None,
) -> Llama:
    """Download/cache (if needed) and return a singleton Llama instance."""
    global _LLM_INSTANCE
    if _LLM_INSTANCE is not None:
        return _LLM_INSTANCE

    with _LOCK:
        if _LLM_INSTANCE is not None:
            return _LLM_INSTANCE

        target_repo = repo_id or CONFIG["hf_repo_id"]
        target_file = filename or CONFIG["gguf_filename"]

        logger.info(
            "Loading GGUF model %s / %s (threads=%d, n_ctx=%d, n_gpu_layers=%d)",
            target_repo,
            target_file,
            CONFIG["n_threads"],
            CONFIG["n_ctx"],
            CONFIG["n_gpu_layers"],
        )
        start = time.perf_counter()

        _LLM_INSTANCE = Llama.from_pretrained(
            repo_id=target_repo,
            filename=target_file,
            n_ctx=CONFIG["n_ctx"],
            n_batch=CONFIG["n_batch"],
            n_threads=CONFIG["n_threads"],
            n_gpu_layers=CONFIG["n_gpu_layers"],
            verbose=CONFIG["verbose"],
        )

        logger.info("Model loaded in %.1fs.", time.perf_counter() - start)
        return _LLM_INSTANCE


def unload_model() -> None:
    """Release the cached Llama instance from memory."""
    global _LLM_INSTANCE
    with _LOCK:
        _LLM_INSTANCE = None
