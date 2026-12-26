# SeedScene

**AI Visual Prompt & Storyboard Assistant** powered by **`ibm-granite/granite-3.3-2b-instruct-GGUF`** (`Q4_K_M`, ~1.55 GB) running on **`llama.cpp`** (`llama-cpp-python`).

Turn a short idea (e.g., *"a goat walking in a Kano market at sunset"*) into a structured image prompt, a 3-scene video storyboard, or rewrite it into different formats (`structured`, `prose`, `tags`, `midjourney`, `script`).

---

## Project Structure

```text
seed_scene/
├── ai_core/              # AI/ML inference package (ready for Gradio integration)
│   ├── __init__.py       # Public exports
│   ├── config.py         # Model, CPU runtime, and decoding config (+ env overrides)
│   ├── schemas.py        # Pydantic output contracts
│   ├── prompts.py        # System prompts, style guides, and rewrite templates
│   ├── model_loader.py   # Thread-safe singleton llama.cpp loader
│   ├── inference.py      # generate_visual_output() & rewrite_output()
│   └── README.md         # Detailed integration docs & env vars
├── src/seed_scene/       # Main app package
├── pyproject.toml
└── README.md
```

---

## Prerequisites

- **Python** `>= 3.13` (see `.python-version`)
- **~2 GB free disk space** for the quantized GGUF model cache
- **RAM:** ~4 GB+ recommended for smooth CPU inference

---

## Setup Guide

### 1. Clone the repository

```bash
git clone <repo-url>
cd seed_scene
git checkout dev
```

*(While AI core work is in progress, switch to `feat/ai-core` if changes haven't been merged into `dev` yet.)*

### 2. Create a virtual environment

**Using `venv`:**
```bash
python -m venv .venv
source .venv/bin/activate      # Linux / macOS
# .venv\Scripts\activate       # Windows (PowerShell)
```

**Or using `uv`:**
```bash
uv venv
source .venv/bin/activate      # Linux / macOS
# .venv\Scripts\activate       # Windows (PowerShell)
```

### 3. Install required packages

**Core AI/ML packages (CPU wheel — no C++ compiler needed):**
```bash
pip install "llama-cpp-python>=0.3.2" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
pip install "huggingface-hub>=0.24.0" "pydantic>=2.7.0"
```

**Or with `uv`:**
```bash
uv pip install "llama-cpp-python>=0.3.2" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
uv pip install "huggingface-hub>=0.24.0" "pydantic>=2.7.0"
```

**UI team (Gradio):**
```bash
pip install "gradio>=5.0.0"
```

---

## Model Download & Caching

You do **not** need to download the model manually. On the first call to `load_model()`, `generate_visual_output()`, or `rewrite_output()`, `llama-cpp-python` automatically downloads `granite-3.3-2b-instruct-Q4_K_M.gguf` (~1.55 GB) from Hugging Face and caches it locally:

- **Linux / macOS:** `~/.cache/huggingface/hub/`
- **Windows:** `%USERPROFILE%\.cache\huggingface\hub\`

Subsequent runs reuse the cached file automatically.

---

## Quick Usage

```python
from ai_core import (
    load_model,
    generate_visual_output,
    rewrite_output,
)

# Optional: warm up once at app startup (recommended before demo.launch())
load_model()

# Generate an image prompt or 3-scene video storyboard
res = generate_visual_output(
    idea="a goat walking in a Kano market at sunset",
    mode="image",       # "image" | "video"
    style="cinematic",  # "realistic" | "cartoon" | "cinematic"
)

if res["ok"]:
    print(res["result"])
    print(res["meta"])  # engine, latency_sec, completion_tokens, tokens_per_sec

# Rewrite the result into another format
rewritten = rewrite_output(
    previous_output=res["result"],
    target_format="midjourney",  # "structured" | "prose" | "tags" | "midjourney" | "script"
    mode=res["result"]["mode"],
)
print(rewritten["text"])
```

For full output schemas and optional `SEED_SCENE_*` environment variables, see [ai_core/README.md](ai_core/README.md).
