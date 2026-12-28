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
    return gr.update(choices=choices(saved), value=None), "" if saved else "Nothing saved yet. Generate a prompt and it will appear here.", None


def show(entry_id, saved):
    e = find(saved, entry_id)
    if not e:
        return "", None
    return format_markdown(e["result"], idea=e["idea"], rewrites=e["rewrites"]), None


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
        return None
    path = export_result(
        e["result"], "markdown", output_dir=tempfile.mkdtemp(prefix="seedscene_"),
        idea=e["idea"], rewrites=e["rewrites"],
    )
    return str(path)


def render_history(idea, mode, style, state):
    saved = gr.BrowserState([], storage_key="seedscene_history", secret=SECRET)

    with gr.Accordion("Your saved prompts", open=False) as panel:
        picker = gr.Dropdown(choices=[], value=None, label="Saved prompts", interactive=True)
        preview = gr.Markdown()
        with gr.Row():
            reuse_btn = gr.Button("Reuse idea")
            download_btn = gr.Button("Download")
            delete_btn = gr.Button("Delete", variant="stop")
        file = gr.File(label="Download", interactive=False)

    state.change(add_entry, [state, saved], saved)
    gr.on([panel.expand, saved.change], refresh, saved, [picker, preview, file])
    picker.input(show, [picker, saved], [preview, file])
    reuse_btn.click(reuse, [picker, saved], [idea, mode, style])
    download_btn.click(download, [picker, saved], file)
    delete_btn.click(delete, [picker, saved], saved)
