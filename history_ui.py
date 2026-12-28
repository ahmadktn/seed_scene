"""Saved prompt history, kept in each visitor's own browser.

Use inside app.py's gr.Blocks:  render_history(idea, mode, style, state)
"""

import os
import tempfile
import uuid
from datetime import datetime, timezone

import gradio as gr

from backend.state_exports import export_result, format_markdown

MAX_SAVED = 20
# A fixed secret lets saved history be read again after the server restarts.
SECRET = os.getenv("SEED_SCENE_STORAGE_SECRET", "seedscene-history")


# Same colours, fonts and borders as frontend/style.css, without editing that file.
CSS = """<style>
#saved { border-top: 1.5px solid var(--ink); padding: 24px max(2.5vw, 16px) 40px; gap: 14px; }
#saved .label-wrap { min-height: 44px; font-size: 16px; font-weight: 600; color: var(--ink); }
#saved [data-testid="block-info"] { color: var(--soft); font-size: 14px; font-weight: 500; margin-bottom: 6px; }
#saved .wrap-inner { background: var(--field); border: 1.5px solid var(--ink); border-radius: 4px; min-height: 44px; padding: 0 12px; }
#saved-preview:has(h1) { border: 1.5px solid var(--line); border-radius: 4px; padding: 16px 20px !important; }
#saved-preview h1 { font-size: 26px !important; margin-bottom: 8px; }
#saved-preview :is(h2, h3) { font-size: 20px !important; margin: 16px 0 6px; }
#saved-preview p, #saved-preview ul { margin: 6px 0; }
#saved-buttons { justify-content: flex-start; }
#saved-buttons button { flex: 0 1 160px; }
</style>"""


def add_entry(state, saved):
    """Return the history with the current result on top, without duplicates."""
    saved = list(saved or [])
    result = (state or {}).get("result")
    if not result:
        return saved
    old = next((e for e in saved if e["result"] == result), None)
    entry = {
        "id": old["id"] if old else uuid.uuid4().hex,
        "saved_at": old["saved_at"] if old else datetime.now(timezone.utc).strftime("%d %b %H:%M UTC"),
        "idea": state.get("idea", ""),
        "result": result,
        "rewrites": state.get("rewrites") or {},
    }
    if old:  # e.g. a new rewrite: update it where it is
        return [entry if e["id"] == entry["id"] else e for e in saved]
    return [entry, *saved][:MAX_SAVED]


def find(saved, entry_id):
    return next((e for e in saved or [] if e["id"] == entry_id), None)


def choices(saved):
    return [
        (f"{e['idea'][:60]} ({e['result']['mode']}, {e['saved_at']})", e["id"])
        for e in saved or []
    ]


def refresh(saved):
    message = "" if saved else "Nothing saved yet. Generate a prompt and it will appear here."
    return gr.update(choices=choices(saved), value=None), message, gr.update(value=None, visible=False)


def show(entry_id, saved):
    e = find(saved, entry_id)
    if not e:
        return "", gr.update(value=None, visible=False)
    return format_markdown(e["result"], idea=e["idea"], rewrites=e["rewrites"]), gr.update(value=None, visible=False)


def reuse(entry_id, saved):
    e = find(saved, entry_id)
    if not e:
        return gr.update(), gr.update(), gr.update()
    return e["idea"], e["result"]["mode"], e["result"]["style"]


def delete(entry_id, saved):
    return [e for e in saved or [] if e["id"] != entry_id]


def download(entry_id, saved):
    e = find(saved, entry_id)
    if not e:
        return gr.update(value=None, visible=False)
    path = export_result(
        e["result"], "markdown", output_dir=tempfile.mkdtemp(prefix="seedscene_"),
        idea=e["idea"], rewrites=e["rewrites"],
    )
    return gr.update(value=str(path), visible=True)


def render_history(idea, mode, style, state):
    saved = gr.BrowserState([], storage_key="seedscene_history", secret=SECRET)

    with gr.Column(elem_id="saved"):
        gr.HTML(CSS)
        gr.Markdown("## Your saved prompts")
        with gr.Accordion("Show saved prompts", open=False) as panel:
            picker = gr.Dropdown(choices=[], value=None, label="Pick a prompt", interactive=True)
            preview = gr.Markdown(elem_id="saved-preview")
            with gr.Row(elem_id="saved-buttons"):
                reuse_btn = gr.Button("Reuse idea")
                download_btn = gr.Button("Download")
                delete_btn = gr.Button("Delete")
            file = gr.File(label="Your file", visible=False, interactive=False)

    state.change(add_entry, [state, saved], saved)
    gr.on([panel.expand, saved.change], refresh, saved, [picker, preview, file])
    picker.input(show, [picker, saved], [preview, file])
    reuse_btn.click(reuse, [picker, saved], [idea, mode, style])
    download_btn.click(download, [picker, saved], file)
    delete_btn.click(delete, [picker, saved], saved)
