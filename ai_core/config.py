"""Configuration for the SeedScene AI core (Granite-3.3-2B-Instruct GGUF on llama.cpp)."""

import os

SUPPORTED_MODES: tuple[str, ...] = ("image", "video")
SUPPORTED_STYLES: tuple[str, ...] = ("realistic", "cartoon", "cinematic")
SUPPORTED_REWRITE_FORMATS: tuple[str, ...] = (
    "structured",
    "prose",
    "tags",
    "midjourney",
    "script",
)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


CONFIG: dict = {
    # Official IBM GGUF repo & 4-bit quantized file (~1.55 GB)
    "hf_repo_id": os.getenv(
        "SEED_SCENE_HF_REPO",
        "ibm-granite/granite-3.3-2b-instruct-GGUF",
    ),
    "gguf_filename": os.getenv(
        "SEED_SCENE_GGUF_FILE",
        "granite-3.3-2b-instruct-Q4_K_M.gguf",
    ),
    # llama.cpp CPU runtime settings
    "n_ctx": _env_int("SEED_SCENE_N_CTX", 4096),
    "n_batch": _env_int("SEED_SCENE_N_BATCH", 512),
    "n_threads": _env_int("SEED_SCENE_N_THREADS", max(1, os.cpu_count() or 4)),
    "n_gpu_layers": _env_int("SEED_SCENE_N_GPU_LAYERS", 0),
    # Generation limits
    "max_tokens_image": 450,
    "max_tokens_video": 750,
    "max_tokens_rewrite": 500,
    # Decoding parameters
    "temperature_structured": 0.35,
    "temperature_rewrite": 0.55,
    "top_p": 0.9,
    "repeat_penalty": 1.05,
    # Retry budget when JSON parsing or validation fails
    "max_parse_retries": 1,
    # Set SEED_SCENE_VERBOSE=true to inspect llama.cpp timing/load logs
    "verbose": _env_bool("SEED_SCENE_VERBOSE", False),
}
