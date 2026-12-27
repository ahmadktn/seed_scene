
"""BE3: Runtime configuration, model cache, queue settings and logging."""

import logging
import os
from pathlib import Path
from typing import Any

# --------------------------------------------------
# Runtime configuration
# --------------------------------------------------

DEFAULT_CONCURRENCY_LIMIT = 1

REQUEST_TIMEOUT_SECONDS = int(
    os.getenv("SEED_SCENE_REQUEST_TIMEOUT", "300")
)

# Persistent cache location can be supplied by deployment environment.
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "seedscene" / "huggingface"

HF_HOME = Path(
    os.getenv("HF_HOME", str(DEFAULT_CACHE_DIR))
).expanduser()

HF_HOME.mkdir(parents=True, exist_ok=True)

# Set before importing Hugging Face libraries or loading the model.
os.environ["HF_HOME"] = str(HF_HOME)


# --------------------------------------------------
# Logging configuration
# --------------------------------------------------

LOG_LEVEL = os.getenv("SEED_SCENE_LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=LOG_LEVEL,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logger = logging.getLogger("seed_scene.runtime")


# --------------------------------------------------
# Inference metadata logging
# --------------------------------------------------

def log_inference_metadata(
    response: dict[str, Any],
    operation: str = "generation",
) -> None:
    """Log inference performance metadata."""

    if not isinstance(response, dict):
        logger.warning("%s returned an invalid response.", operation)
        return

    if not response.get("ok"):
        logger.error(
            "%s failed: %s",
            operation,
            response.get("error", "Unknown error"),
        )
        return

    meta = response.get("meta") or {}

    logger.info(
        "%s completed | engine=%s | latency_sec=%s | "
        "completion_tokens=%s | tokens_per_sec=%s",
        operation,
        meta.get("engine", "unknown"),
        meta.get("latency_sec", "unknown"),
        meta.get("completion_tokens", "unknown"),
        meta.get("tokens_per_sec", "unknown"),
    )


logger.info("SeedScene runtime initialized.")
logger.info("Hugging Face cache: %s", HF_HOME)
logger.info("Request timeout: %s seconds", REQUEST_TIMEOUT_SECONDS)
logger.info("Default concurrency limit: %s", DEFAULT_CONCURRENCY_LIMIT)

MAX_QUEUE_SIZE = 20


def configure_queue(app: Any) -> Any:
    """Configure Gradio's request queue."""
    return app.queue(
        default_concurrency_limit=DEFAULT_CONCURRENCY_LIMIT,
        max_size=MAX_QUEUE_SIZE,
    )


def log_request_timeout(operation: str) -> None:
    logger.error(
        "%s exceeded the request timeout of %s seconds.",
        operation,
        REQUEST_TIMEOUT_SECONDS,
    )