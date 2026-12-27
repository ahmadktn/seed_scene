import json

import pytest
from pydantic import ValidationError

from ai_core import inference
from ai_core.config import SUPPORTED_MODES, SUPPORTED_REWRITE_FORMATS, SUPPORTED_STYLES
from ai_core.prompts import build_generation_messages, build_rewrite_messages
from ai_core.schemas import ImagePromptOutput, VideoStoryboardOutput

FIELDS = ("subject", "setting", "lighting", "colors", "camera_angle", "mood", "final_prompt")


def image(style="cartoon"):
    return {"mode": "image", "style": style, **{f: "x" for f in FIELDS}}


def video(numbers=(1, 2, 3)):
    scene = {f: "x" for f in ("visual", "action", "camera", "lighting_colors", "mood")}
    return {
        "mode": "video", "style": "cartoon", "title": "t", "combined_prompt": "c",
        "scenes": [{**scene, "scene": n, "duration_sec": 4} for n in numbers],
    }


def fake_model(monkeypatch, *replies):
    queue = list(replies)
    monkeypatch.setattr(
        inference, "call_model",
        lambda **kwargs: (queue.pop(0), 1.0, {"completion_tokens": 10}),
    )


def test_valid_schemas():
    assert ImagePromptOutput.model_validate(image()).negative_prompt == ""
    assert len(VideoStoryboardOutput.model_validate(video()).scenes) == 3


@pytest.mark.parametrize("field", FIELDS)
def test_empty_field_rejected(field):
    with pytest.raises(ValidationError):
        ImagePromptOutput.model_validate({**image(), field: ""})


@pytest.mark.parametrize("numbers", [(1, 2), (1, 2, 3, 3)])
def test_wrong_scene_count_rejected(numbers):
    with pytest.raises(ValidationError):
        VideoStoryboardOutput.model_validate(video(numbers))


@pytest.mark.parametrize("mode", SUPPORTED_MODES)
@pytest.mark.parametrize("style", SUPPORTED_STYLES)
def test_generation_prompt(mode, style):
    system, user = build_generation_messages("  Kano market  ", mode, style)
    assert system["role"] == "system"
    assert "Idea: Kano market\n" in user["content"]
    assert f"Style: {style}" in user["content"]


@pytest.mark.parametrize("target", SUPPORTED_REWRITE_FORMATS)
def test_rewrite_prompt(target):
    messages = build_rewrite_messages(image(), target, "image")
    assert f"Target format: {target}" in messages[1]["content"]


@pytest.mark.parametrize(
    "idea,mode,style",
    [("", "image", "cartoon"), ("   ", "image", "cartoon"), (None, "image", "cartoon"),
     ("goat", "audio", "cartoon"), ("goat", "image", "anime")],
)
def test_bad_input_rejected(idea, mode, style):
    with pytest.raises(ValueError):
        inference.generate_visual_output(idea, mode, style)


@pytest.mark.parametrize("target,mode", [("poem", "image"), ("prose", "audio")])
def test_bad_rewrite_rejected(target, mode):
    with pytest.raises(ValueError):
        inference.rewrite_output("x", target, mode)


@pytest.mark.parametrize(
    "raw", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure! {"a": 1} Done.']
)
def test_extract_json(raw):
    assert inference.extract_json_object(raw) == {"a": 1}


def test_extract_json_fails_without_object():
    with pytest.raises(ValueError):
        inference.extract_json_object("no json here")


def test_retry_then_success(monkeypatch):
    fake_model(monkeypatch, "bad", json.dumps(image()))
    out = inference.generate_visual_output("goat", "image", "cartoon")
    assert out["ok"] and out["meta"]["attempts"] == 2


def test_gives_up_after_retries(monkeypatch):
    fake_model(monkeypatch, "bad", "still bad")
    out = inference.generate_visual_output("goat", "image", "cartoon")
    assert not out["ok"] and out["raw_output"] == "still bad"


# Known gaps: strict xfail keeps CI green and flags when each one is fixed.
@pytest.mark.xfail(strict=True, reason="no input length limit")
def test_very_long_idea_rejected(monkeypatch):
    fake_model(monkeypatch, json.dumps(image()))
    with pytest.raises(ValueError):
        inference.generate_visual_output("goat " * 10_000, "image", "cartoon")


@pytest.mark.xfail(strict=True, reason="returned style is not checked against request")
def test_style_matches_request():
    assert inference.validate_output(image("realistic"), "image", "cartoon")["style"] == "cartoon"


@pytest.mark.xfail(strict=True, reason="duplicate scene numbers accepted")
def test_duplicate_scene_numbers_rejected():
    with pytest.raises(ValidationError):
        VideoStoryboardOutput.model_validate(video((1, 1, 1)))
