import threading

from ai_core import (
    SUPPORTED_MODES,
    SUPPORTED_REWRITE_FORMATS,
    SUPPORTED_STYLES,
    generate_visual_output,
    load_model,
    rewrite_output,
)

_INFERENCE_LOCK = threading.Lock()


def startup() -> None:
    """Load the model once when the app starts (call this from app.py)."""
    load_model()


def _error(message: str, **extra) -> dict:
    """One consistent shape for every failure."""
    return {"ok": False, "error": message, "result": None, "meta": extra.get("meta", {})}


# ---------------------------------------------------------------------------
# Generate: image prompt or 3-scene video storyboard
# ---------------------------------------------------------------------------
def generate(idea: str, mode: str, style: str) -> dict:
    # 1. Validate inputs before touching the model
    if not idea or not idea.strip():
        return _error("Idea cannot be empty.")
    if mode not in SUPPORTED_MODES:
        return _error(f"Unsupported mode '{mode}'. Choose from {SUPPORTED_MODES}.")
    if style not in SUPPORTED_STYLES:
        return _error(f"Unsupported style '{style}'. Choose from {SUPPORTED_STYLES}.")

    # 2. Lock, call the model, unlock
    try:
        with _INFERENCE_LOCK:
            res = generate_visual_output(idea=idea, mode=mode, style=style)
    except Exception as exc:  # any crash becomes a clean error
        return _error(f"Generation failed: {exc}")

    # 3. ai_core already returns {"ok": True/False, ...}; pass it through
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error", "Generation failed."), "result": None, "meta": res.get("meta", {})}
    return res


# ---------------------------------------------------------------------------
# Rewrite: turn an existing result into another format
# ---------------------------------------------------------------------------
def rewrite(previous_output: dict, target_format: str, mode: str) -> dict:
    if target_format not in SUPPORTED_REWRITE_FORMATS:
        return _error(f"Unsupported format '{target_format}'. Choose from {SUPPORTED_REWRITE_FORMATS}.")
    if mode not in SUPPORTED_MODES:
        return _error(f"Unsupported mode '{mode}'. Choose from {SUPPORTED_MODES}.")

    try:
        with _INFERENCE_LOCK:
            res = rewrite_output(
                previous_output=previous_output,
                target_format=target_format,
                mode=mode,
            )
    except Exception as exc:
        return _error(f"Rewrite failed: {exc}")

    if not res.get("ok"):
        return {"ok": False, "error": res.get("error", "Rewrite failed."), "result": None, "meta": res.get("meta", {})}
    return res