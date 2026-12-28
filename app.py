"""SeedScene Gradio UI. Run from the repo root: python app.py"""

import tempfile

# Must be first: runtime sets the Hugging Face cache path before the model libraries load.
from backend import runtime

import gradio as gr

from ai_core import SUPPORTED_MODES, SUPPORTED_REWRITE_FORMATS, SUPPORTED_STYLES
from backend import service
from history_ui import render_history
from backend.state_exports import (
    build_initial_state,
    export_result,
    format_markdown,
    run_rewrite_from_state,
    update_state_from_generation,
)

MAX_IDEA_CHARS = 500
EXPORT_FORMATS = ["markdown", "json", "pdf"]
EXAMPLES = [
    ["a goat walking in a Kano market at sunset", "image", "cinematic"],
    ["children flying kites during harmattan", "video", "cartoon"],
    ["a suya seller serving customers at night", "image", "realistic"],
]


def on_generate(idea, mode, style, state):
    """Outputs: state, status, prompt, negative prompt, breakdown, rewrite box, download file."""
    idea = (idea or "").strip()
    response = service.generate(idea, mode, style)
    runtime.log_inference_metadata(response, "generation")

    if not response.get("ok"):
        # Leave the last good result on screen.
        status = f"**Could not generate.** {response.get('error', 'Unknown error')}"
        return (state, status) + (gr.update(),) * 5

    state = update_state_from_generation(state, idea, response)
    result = state["result"]
    is_image = result["mode"] == "image"
    seconds = state["meta"].get("latency_sec")
    status = f"Done in {seconds}s." if seconds is not None else "Done."

    return (
        state,
        status,
        result["final_prompt"] if is_image else result["combined_prompt"],
        gr.update(value=result.get("negative_prompt", ""), visible=is_image),
        format_markdown(result, idea=idea),
        "",    # old rewrite no longer matches
        None,  # old download no longer matches
    )


def on_rewrite(target_format, state):
    """Outputs: state, status, rewrite box, download file."""
    response, state = run_rewrite_from_state(state, target_format, rewrite_fn=service.rewrite)
    runtime.log_inference_metadata(response, "rewrite")

    if not response.get("ok"):
        status = f"**Could not rewrite.** {response.get('error', 'Unknown error')}"
        return state, status, gr.update(), gr.update()

    return state, f"Rewritten as {target_format}.", response["text"], None


def on_export(export_format, state):
    """Outputs: status, download file."""
    if not state.get("result"):
        return "**Nothing to download yet.** Generate a prompt first.", None
    try:
        path = export_result(
            state["result"],
            export_format,
            output_dir=tempfile.mkdtemp(prefix="seedscene_"),  # one folder per request
            idea=state["idea"],
            meta=state["meta"],
            rewrites=state["rewrites"],
        )
    except (OSError, ValueError) as exc:
        return f"**Could not export.** {exc}", None
    return "File ready below.", str(path)


with gr.Blocks(title="SeedScene") as demo:
    gr.Markdown(
        "# SeedScene\n"
        "Turn a rough idea into an image prompt or a 3-scene video storyboard."
    )
    state = gr.State(build_initial_state())

    with gr.Row():
        with gr.Column(scale=2, min_width=300):
            idea = gr.Textbox(
                label="Your idea",
                placeholder="a goat walking in a Kano market at sunset",
                lines=3,
                max_length=MAX_IDEA_CHARS,
                info=f"Up to {MAX_IDEA_CHARS} characters",
            )
            mode = gr.Radio(list(SUPPORTED_MODES), value="image", label="Mode")
            style = gr.Radio(list(SUPPORTED_STYLES), value="cinematic", label="Style")
            generate_btn = gr.Button("Generate", variant="primary")
            gr.Examples(EXAMPLES, inputs=[idea, mode, style])

        with gr.Column(scale=3, min_width=300):
            status = gr.Markdown()
            prompt = gr.Textbox(label="Prompt", lines=6, elem_id="prompt", buttons=["copy"])
            negative = gr.Textbox(label="Negative prompt", lines=2, elem_id="negative", buttons=["copy"])
            with gr.Accordion("Full breakdown", open=False):
                breakdown = gr.Markdown()

            with gr.Row():
                target = gr.Dropdown(
                    list(SUPPORTED_REWRITE_FORMATS), value="prose", label="Rewrite as"
                )
                rewrite_btn = gr.Button("Rewrite")
            rewritten = gr.Textbox(label="Rewritten", lines=6, elem_id="rewritten", buttons=["copy"])

            with gr.Row():
                export_format = gr.Radio(EXPORT_FORMATS, value="markdown", label="Download as")
                export_btn = gr.Button("Prepare file")
            download = gr.File(label="Download", interactive=False)

    gr.on(
        triggers=[generate_btn.click, idea.submit],
        fn=on_generate,
        inputs=[idea, mode, style, state],
        outputs=[state, status, prompt, negative, breakdown, rewritten, download],
    )
    rewrite_btn.click(on_rewrite, [target, state], [state, status, rewritten, download])
    export_btn.click(on_export, [export_format, state], [status, download])
    render_history(idea, mode, style, state)
runtime.configure_queue(demo)

if __name__ == "__main__":
    service.startup()  # load the model once, before the first request
    demo.launch()
