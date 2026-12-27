# Contributing to SeedScene

Thanks for helping build SeedScene, the AI Visual Prompt & Storyboard Assistant (SWE4206, Group 2). Please follow the workflow below so every change is reviewed and easy to trace.

## Workflow

1. **Pick an issue.** Open the Issues tab and take one assigned to you (or ask the Project Manager).
2. **Fork** this repository to your own GitHub account.
3. **Clone your fork** and add this repo as `upstream`:
   ```bash
   git clone https://github.com/<your-username>/seed_scene.git
   cd seed_scene
   git remote add upstream https://github.com/ahmadktn/seed_scene.git
   git checkout dev
   ```
4. **Create a feature branch** named after your task:
   ```bash
   git checkout -b feature/<short-task-name>
   ```
5. **Make small, focused commits** with messages such as `feat: add Gradio UI` or `fix: reject empty idea`.
6. **Keep your branch up to date** with `git pull upstream dev` before opening a PR.
7. **Push to your fork** and open a **Pull Request into `dev`**. Write `Closes #<issue-number>` in the description.
8. **Wait for review.** A QA/Code Reviewer must review and approve every PR. Reply to comments and push fixes.

## Rules

- Never commit directly to `main`.
- Never merge your own PR. Only the course tutor merges into `main`.
- Never commit model weights (`.gguf`, `.bin`, `.safetensors`, `.pt`) or secrets (`.env`). Weights are downloaded at runtime.
- CI must pass before a PR is approved.
- Be respectful in reviews and comments.

## Local setup

See the [README](README.md). To run the tests (no model download needed):

```bash
pip install pytest pydantic
python -m pytest -q
```

## Reporting bugs

Open a GitHub Issue with the `bug` label. Include what you did, what you expected, what happened, and the input text if relevant.

## Licence

By contributing you agree that your contributions are licensed under the Apache License 2.0.
