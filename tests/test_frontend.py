"""Frontend checks. No Gradio and no model needed, so they run in CI."""
import pytest

from frontend.fields import IMAGE_FIELDS, SCENE_COUNT, SCENE_FIELDS, STORY_FIELDS, apply_edits, to_values
from frontend.sketches import draw_sketch

IMAGE = {"mode": "image", "style": "cinematic", **{name: f"old {name}" for name, _ in IMAGE_FIELDS}}
VIDEO = {
    "mode": "video", "style": "cartoon", "title": "Old title", "combined_prompt": "Old prompt",
    "scenes": [
        {"scene": n, "duration_sec": 4, **{name: f"{name} {n}" for name, _ in SCENE_FIELDS}}
        for n in range(1, SCENE_COUNT + 1)
    ],
}
FIRST_SCENE_BOX = len(IMAGE_FIELDS) + len(STORY_FIELDS)


@pytest.mark.parametrize("result", [IMAGE, VIDEO])
def test_nothing_changes_without_an_edit(result):
    assert apply_edits(result, to_values(result)) == result


def test_image_and_video_fill_the_same_number_of_boxes():
    assert len(to_values(IMAGE)) == len(to_values(VIDEO))


def test_image_edit_is_kept_and_original_is_untouched():
    values = to_values(IMAGE)
    values[0] = "my new prompt"
    assert apply_edits(IMAGE, values)["final_prompt"] == "my new prompt"
    assert IMAGE["final_prompt"] == "old final_prompt"


def test_scene_edit_changes_only_that_scene():
    values = to_values(VIDEO)
    values[FIRST_SCENE_BOX + len(SCENE_FIELDS)] = "new visual"  # first box of scene 2
    edited = apply_edits(VIDEO, values)
    assert edited["scenes"][1]["visual"] == "new visual"
    assert edited["scenes"][0] == VIDEO["scenes"][0]
    assert edited["scenes"][2] == VIDEO["scenes"][2]


def test_sketch_follows_camera_and_lighting():
    assert draw_sketch("Wide shot", "warm") != draw_sketch("Close-up", "warm")
    assert draw_sketch("Wide shot", "warm") != draw_sketch("Wide shot", "cool blue")


def test_slow_is_not_mistaken_for_low():
    assert 'M0 112Q' in draw_sketch("Slow pan", "")
    assert 'M0 148Q' in draw_sketch("Low angle", "")


def test_sketch_escapes_text():
    assert "<script>" not in draw_sketch("<script>", "")
