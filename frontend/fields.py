"""Which result fields appear on screen, and how edits get back into the result.

This file does not import Gradio, so its tests run quickly in CI.
Each pair is (name in the AI result, label on screen).
"""
import copy

IMAGE_FIELDS = [
    ("final_prompt", "Image prompt"),
    ("negative_prompt", "Things to avoid (negative prompt)"),
    ("subject", "Subject"),
    ("setting", "Setting"),
    ("camera_angle", "Camera angle"),
    ("lighting", "Lighting"),
    ("colors", "Colours"),
    ("mood", "Mood"),
]
STORY_FIELDS = [("title", "Title"), ("combined_prompt", "Full video prompt")]
SCENE_FIELDS = [
    ("visual", "Visual"),
    ("action", "Action"),
    ("camera", "Camera"),
    ("lighting_colors", "Lighting and colours"),
    ("mood", "Mood"),
]
SCENE_COUNT = 3  # ai_core always returns exactly 3 scenes


def to_values(result):
    """Result -> one flat list of text, in the same order as the boxes on screen."""
    scenes = result.get("scenes") or [{}] * SCENE_COUNT
    values = [result.get(name, "") for name, _ in IMAGE_FIELDS + STORY_FIELDS]
    for scene in scenes:
        values += [scene.get(name, "") for name, _ in SCENE_FIELDS]
    return values


def apply_edits(result, values):
    """Return a copy of the result that contains the text now in the boxes."""
    edited = copy.deepcopy(result)
    values = list(values)
    image_values = values[: len(IMAGE_FIELDS)]
    story_values = values[len(IMAGE_FIELDS): len(IMAGE_FIELDS) + len(STORY_FIELDS)]
    scene_values = values[len(IMAGE_FIELDS) + len(STORY_FIELDS):]

    if edited["mode"] == "image":
        for (name, _), value in zip(IMAGE_FIELDS, image_values):
            edited[name] = value
        return edited

    for (name, _), value in zip(STORY_FIELDS, story_values):
        edited[name] = value
    for i, scene in enumerate(edited["scenes"]):
        start = i * len(SCENE_FIELDS)
        for (name, _), value in zip(SCENE_FIELDS, scene_values[start: start + len(SCENE_FIELDS)]):
            scene[name] = value
    return edited
