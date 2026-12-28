"""SeedScene Gradio UI. Run from the repo root: python app.py

How it looks is in frontend/style.css. The model is reached only through backend/.
"""

import html
import tempfile
from pathlib import Path

# Must be first: runtime sets the Hugging Face cache path before the model libraries load.
from backend import runtime

import gradio as gr

from ai_core import SUPPORTED_MODES, SUPPORTED_REWRITE_FORMATS, SUPPORTED_STYLES
from backend import service
from history_ui import render_history
from backend.state_exports import (
    build_initial_state,
    export_result,
    run_rewrite_from_state,
    update_state_from_generation,
)
from frontend.fields import IMAGE_FIELDS, SCENE_COUNT, SCENE_FIELDS, STORY_FIELDS, apply_edits, to_values
from frontend.sketches import draw_sketch

MAX_IDEA_CHARS = 500
MODE_LABELS = {"image": "Image prompt", "video": "Video storyboard"}
EXPORT_FORMATS = [("Markdown", "markdown"), ("JSON", "json"), ("PDF", "pdf")]
EXAMPLES = [
    ("a goat walking in a Kano market at sunset", "image", "cinematic"),
    ("children flying kites during harmattan", "video", "cartoon"),
    ("a suya seller serving customers at night", "image", "realistic"),
]

# Launch settings for the look. frontend/preview.py uses the same ones.
LOOK = {
    "theme": gr.themes.Default(
        primary_hue="red", neutral_hue="slate", radius_size="sm",
        font=[gr.themes.GoogleFont("Barlow", weights=(400, 500, 600)), "system-ui", "sans-serif"],
    ),
    "css_paths": Path(__file__).parent / "frontend" / "style.css",
    "head": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@700&display=swap">',
}
# On small screens the result is below the form, so scroll down to the message.
SCROLL_ON_PHONE = "() => { if (innerWidth < 900) document.getElementById('status').scrollIntoView() }"


# ---------- Helpers ----------

def header(step):
    """The title bar, with the current step (1, 2 or 3) underlined."""
    names = ["Idea", "Result", "Download"]
    steps = "".join(f'<span class="{"on" if i == step else ""}">{name}</span>' for i, name in enumerate(names, start=1))
    return f'<div class="top"><h1>SeedScene</h1><div class="steps">{steps}</div></div>'


def error(title, detail=""):
    """A message that style.css shows in red. Long technical details are shortened."""
    detail = " ".join(str(detail).split())
    if len(detail) > 200:
        detail = detail[:200] + "…"
    return f'<span class="bad">{title} {html.escape(detail)}</span>'


def set_buttons(enabled):
    """Lock or unlock every button in all_buttons."""
    return [gr.update(interactive=enabled) for _ in all_buttons]


def with_edits(state, values):
    """Copy the session state, with the user's edits included in the result."""
    return {**state, "result": apply_edits(state["result"], values)}


def scene_heading(result, index):
    return f'<h3>Scene {index + 1}<span>{result["scenes"][index]["duration_sec"]} seconds</span></h3>'


def draw_image_sketch(camera, lighting, colors):
    return draw_sketch(camera, f"{lighting} {colors}")


# ---------- Event handlers ----------
# on_generate and on_rewrite use `yield` twice: first to show "working", then the result.

def on_generate(idea, mode, style, state):
    unchanged = [gr.skip() for _ in result_outputs]
    idea = (idea or "").strip()
    if not idea:
        yield [error("Please enter an idea first."), *set_buttons(True), *unchanged]
        return

    yield ["Generating. This can take a while without a GPU.", *set_buttons(False), *unchanged]
    response = service.generate(idea, mode, style)
    runtime.log_inference_metadata(response, "generation")

    if not response.get("ok"):
        # Leave the idea and the last good result on screen.
        yield [error("Could not generate. Please try again.", response.get("error", "")), *set_buttons(True), *unchanged]
        return

    state = update_state_from_generation(state, idea, response)
    result = state["result"]
    is_video = result["mode"] == "video"
    if is_video:
        headings_html = [scene_heading(result, i) for i in range(SCENE_COUNT)]
        sketches_html = [draw_sketch(s["camera"], s["lighting_colors"], i) for i, s in enumerate(result["scenes"])]
    else:
        headings_html = sketches_html = [""] * SCENE_COUNT

    seconds = state["meta"].get("latency_sec")
    done = f"Done in {seconds} seconds." if seconds is not None else "Done."
    yield [
        f"{done} Click any text to edit it.",
        *set_buttons(True),
        header(2), state,
        gr.update(visible=True),          # everything below the message
        gr.update(visible=not is_video),  # image result
        gr.update(visible=is_video),      # video result
        "",                               # old rewrite no longer matches
        gr.update(value=None, visible=False),  # old download no longer matches
        gr.skip() if is_video else draw_image_sketch(result["camera_angle"], result["lighting"], result["colors"]),
        *headings_html,
        *sketches_html,
        *to_values(result),
    ]


def on_rewrite(target_format, state, *values):
    """Outputs: status, buttons, state, rewrite box, download file."""
    yield ["Rewriting. This can take a while without a GPU.", *set_buttons(False), gr.skip(), gr.skip(), gr.skip()]
    # The model rewrites the edited text, but the original stays in the session.
    response, new_state = run_rewrite_from_state(with_edits(state, values), target_format, rewrite_fn=service.rewrite)
    runtime.log_inference_metadata(response, "rewrite")

    if not response.get("ok"):
        yield [error("Could not rewrite. Please try again.", response.get("error", "")), *set_buttons(True), gr.skip(), gr.skip(), gr.skip()]
        return
    yield [f"Rewritten as {target_format}.", *set_buttons(True), new_state, response["text"], gr.update(value=None, visible=False)]


def on_export(export_format, state, *values):
    """Outputs: status, header, download file."""
    try:
        edited = with_edits(state, values)
        path = export_result(
            edited["result"],
            export_format,
            output_dir=tempfile.mkdtemp(prefix="seedscene_"),  # one folder per request
            idea=edited["idea"],
            meta=edited["meta"],
            rewrites=edited["rewrites"],
        )
    except (OSError, ValueError) as exc:
        return error("Could not prepare the file.", exc), gr.skip(), gr.skip()
    return "Your file is ready at the bottom of the page.", header(3), gr.update(value=str(path), visible=True)


def on_edit(state):
    """After an edit, an earlier rewrite or file is out of date, so clear both."""
    return {**state, "rewrites": {}}, "", gr.update(value=None, visible=False), header(2)


# ---------- Screen layout ----------
# elem_id and elem_classes are the names style.css uses to find each part.

def text_box(label, copy_button=False, **options):
    return gr.Textbox(label=label, lines=1, max_lines=12, interactive=True, buttons=["copy"] if copy_button else [], **options)


with gr.Blocks(title="SeedScene") as demo:
    top = gr.HTML(header(1))
    state = gr.State(build_initial_state())

    with gr.Row(elem_id="layout"):
        with gr.Column(elem_id="idea-panel"):
            gr.Markdown("## Your idea")
            idea = gr.Textbox(label="What do you want to see?", placeholder="a goat walking in a Kano market at sunset", lines=3, max_length=MAX_IDEA_CHARS)
            mode = gr.Radio([(MODE_LABELS.get(m, m), m) for m in SUPPORTED_MODES], value="image", label="What should we make?", elem_classes="chips")
            style = gr.Radio([(s.capitalize(), s) for s in SUPPORTED_STYLES], value="cinematic", label="Style", elem_classes="chips")
            generate_btn = gr.Button("Generate", variant="primary")
            with gr.Column(elem_id="examples"):
                gr.Markdown("**Try an example**")
                example_btns = [gr.Button(f"{e[0][0].upper()}{e[0][1:]} ({e[1]})", elem_classes="example") for e in EXAMPLES]

        with gr.Column(elem_id="board"):
            gr.Markdown("## Result")
            status = gr.Markdown("Your image prompt or storyboard will appear here.", elem_id="status")
            gr.HTML('<div class="frames"><div></div><div></div><div></div></div>', elem_id="empty")

            boxes = []  # every editable box, in the same order as fields.to_values()
            with gr.Column(visible=False, elem_id="results") as results:
                with gr.Column(visible=False, elem_id="image-result") as image_result:
                    with gr.Column(elem_classes="overview"):
                        for name, label in IMAGE_FIELDS[:2]:
                            boxes.append(text_box(label, copy_button=True))
                    with gr.Row(elem_id="image-parts"):
                        with gr.Column():
                            image_sketch = gr.HTML()
                        with gr.Column():
                            for name, label in IMAGE_FIELDS[2:]:
                                boxes.append(text_box(label))

                with gr.Column(visible=False, elem_id="video-result") as video_result:
                    with gr.Column(elem_classes="overview"):
                        boxes.append(text_box(STORY_FIELDS[0][1], elem_classes="title-box"))
                        boxes.append(text_box(STORY_FIELDS[1][1], copy_button=True))
                    headings, sketches, scene_boxes = [], [], []
                    with gr.Column(elem_id="scenes"):
                        for i in range(SCENE_COUNT):
                            with gr.Column(elem_classes="scene"):
                                headings.append(gr.HTML())
                                sketches.append(gr.HTML())
                                scene_boxes.append([text_box(label) for name, label in SCENE_FIELDS])
                                boxes.extend(scene_boxes[i])

                gr.Markdown("The pictures only sketch the camera framing and light. They are not AI images.", elem_id="sketch-note")

                with gr.Column(elem_classes="tools"):
                    gr.Markdown("## Rewrite it")
                    target = gr.Radio([(f.capitalize(), f) for f in SUPPORTED_REWRITE_FORMATS], value="prose", label="Format", elem_classes="chips")
                    rewrite_btn = gr.Button("Rewrite")
                    rewritten = gr.Textbox(label="Rewritten text", lines=4, max_lines=20, interactive=False, elem_id="rewritten", buttons=["copy"])

                with gr.Column(elem_classes="tools"):
                    gr.Markdown("## Download it")
                    export_format = gr.Radio(EXPORT_FORMATS, value="markdown", label="File type", elem_classes="chips")
                    export_btn = gr.Button("Prepare file", variant="primary")
                    download = gr.File(label="Your file", visible=False, interactive=False)

    # ---------- Connect buttons to handlers ----------
    form = [idea, mode, style]
    all_buttons = [generate_btn, *example_btns, rewrite_btn, export_btn]
    result_outputs = [
        top, state, results, image_result, video_result, rewritten, download,
        image_sketch, *headings, *sketches, *boxes,
    ]
    generate_outputs = [status, *all_buttons, *result_outputs]

    generate_btn.click(on_generate, [*form, state], generate_outputs, show_progress="hidden")
    generate_btn.click(None, js=SCROLL_ON_PHONE)

    # An example fills in the form, then generates.
    for button, example in zip(example_btns, EXAMPLES):
        button.click(lambda example=example: example, None, form, show_progress="hidden").then(
            on_generate, [*form, state], generate_outputs, show_progress="hidden")
        button.click(None, js=SCROLL_ON_PHONE)

    rewrite_btn.click(on_rewrite, [target, state, *boxes], [status, *all_buttons, state, rewritten, download], show_progress="hidden")
    export_btn.click(on_export, [export_format, state, *boxes], [status, top, download], show_progress="hidden")
    gr.on([box.input for box in boxes], on_edit, state, [state, rewritten, download, top], show_progress="hidden", trigger_mode="always_last")

    # Redraw a sketch when its camera or lighting text changes.
    camera, lighting, colors = boxes[4], boxes[5], boxes[6]
    gr.on([camera.change, lighting.change, colors.change], draw_image_sketch, [camera, lighting, colors], image_sketch,
          show_progress="hidden", trigger_mode="always_last")
    for i in range(SCENE_COUNT):
        camera, lighting = scene_boxes[i][2], scene_boxes[i][3]
        gr.on([camera.change, lighting.change], lambda c, l, i=i: draw_sketch(c, l, i), [camera, lighting], sketches[i],
              show_progress="hidden", trigger_mode="always_last")

    render_history(idea, mode, style, state)
runtime.configure_queue(demo)

if __name__ == "__main__":
    service.startup()  # load the model once, before the first request
    demo.launch(**LOOK)
