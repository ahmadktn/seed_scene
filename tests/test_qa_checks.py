from pathlib import Path

FORBIDDEN_EXTENSIONS = {".bin", ".safetensors", ".pt", ".gguf"}
REQUIRED_FILES = ["app.py", "requirements.txt", "README.md", "CONTRIBUTING.md", "LICENSE"]


def test_required_repo_files_exist():
    for filename in REQUIRED_FILES:
        assert Path(filename).exists(), f"Missing required file: {filename}"


def test_no_model_weight_binaries_committed():
    for path in Path(".").rglob("*"):
        if ".git" in path.parts:
            continue
        assert path.suffix.lower() not in FORBIDDEN_EXTENSIONS, (
            f"Forbidden model binary committed: {path}"
        )


def test_no_banned_commercial_sdks_in_requirements():
    req_path = Path("requirements.txt")
    if not req_path.exists():
        return
    reqs = req_path.read_text(encoding="utf-8").lower()
    for banned in ("openai", "anthropic", "google-generativeai", "google-genai"):
        assert banned not in reqs, f"Banned commercial SDK found: {banned}"
