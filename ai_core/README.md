# `ai_core` — SeedScene Inference Package

Powered by **`ibm-granite/granite-3.3-2b-instruct-GGUF`** (`Q4_K_M`, ~1.55 GB) running on **`llama.cpp`** (`llama-cpp-python`) for fast CPU inference with native JSON schema enforcement.

## Install

```bash
pip install "llama-cpp-python>=0.3.2" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
pip install "huggingface-hub>=0.24.0" "pydantic>=2.7.0"
```

The first call to `generate_visual_output()` (or `load_model()`) automatically downloads and caches the GGUF model from Hugging Face.

## Quick Usage (for Gradio integration)

```python
from ai_core import (
    SUPPORTED_MODES,
    SUPPORTED_REWRITE_FORMATS,
    SUPPORTED_STYLES,
    generate_visual_output,
    rewrite_output,
)

# 1. Generate an image prompt or 3-scene video storyboard
res = generate_visual_output(
    idea="a goat walking in a Kano market at sunset",
    mode="image",       # "image" | "video"
    style="cinematic",  # "realistic" | "cartoon" | "cinematic"
)

if res["ok"]:
    data = res["result"]   # validated dict matching ImagePromptOutput / VideoStoryboardOutput
    meta = res["meta"]     # {"engine": "llama.cpp", "latency_sec": ..., "completion_tokens": ..., "tokens_per_sec": ...}

# 2. Rewrite into another format
rewritten = rewrite_output(
    previous_output=res["result"],
    target_format="midjourney",  # "structured" | "prose" | "tags" | "midjourney" | "script"
    mode=res["result"]["mode"],
)
print(rewritten["text"])
```

## Output Schemas

- **`mode="image"` (`ImagePromptOutput`)**:
  `mode`, `style`, `subject`, `setting`, `lighting`, `colors`, `camera_angle`, `mood`, `final_prompt`, `negative_prompt`
- **`mode="video"` (`VideoStoryboardOutput`)**:
  `mode`, `style`, `title`, `scenes` (3 items: `scene`, `duration_sec`, `visual`, `action`, `camera`, `lighting_colors`, `mood`), `combined_prompt`

## Environment Variables (Optional)

| Variable | Default | Description |
| --- | --- | --- |
| `SEED_SCENE_HF_REPO` | `ibm-granite/granite-3.3-2b-instruct-GGUF` | Hugging Face GGUF repository |
| `SEED_SCENE_GGUF_FILE` | `granite-3.3-2b-instruct-Q4_K_M.gguf` | GGUF quantization filename |
| `SEED_SCENE_N_THREADS` | CPU core count | Number of CPU threads for `llama.cpp` |
| `SEED_SCENE_N_CTX` | `4096` | Context window size |
| `SEED_SCENE_N_BATCH` | `512` | Prompt batch size |
| `SEED_SCENE_N_GPU_LAYERS` | `0` | GPU offload layers (`0` = CPU only) |
| `SEED_SCENE_VERBOSE` | `false` | Print `llama.cpp` load/timing logs |
