"""See the interface without downloading the model. Run: python -m frontend.preview

For frontend work only. The text is sample text, NOT output from Granite.
Put "test error" in the idea to see the error message.
"""
import json
import sys
import time
import types

try:
    import llama_cpp  # noqa: F401
except ImportError:  # the model library is not needed for a preview
    sys.modules["llama_cpp"] = types.SimpleNamespace(Llama=None)

import ai_core.inference as inference

SCENES = [
    ("The whole place, before anything happens", "People move through the background", "High wide shot", "Soft morning light", "Calm"),
    ("The main subject comes into view", "The subject moves towards the camera", "Eye-level tracking shot", "Cool blue shadows", "Curious"),
    ("The subject's face fills the frame", "The subject stops and looks up", "Low-angle close-up", "Warm golden glow", "Hopeful"),
]
KEYS = ("visual", "action", "camera", "lighting_colors", "mood")


def fake_model(messages, max_tokens, temperature, json_schema=None):
    time.sleep(1.5)
    request = messages[-1]["content"]
    if json_schema is None:
        return "Sample text: the rewritten prompt would appear here.", 1.5, {}
    if "test error" in request.lower():
        raise RuntimeError("Simulated model failure")
    idea = request.split("Idea: ", 1)[1].split("\n", 1)[0]
    if "scenes" in json_schema["properties"]:
        answer = {
            "title": "Sample storyboard",
            "scenes": [{"scene": n, "duration_sec": 4, **dict(zip(KEYS, scene))} for n, scene in enumerate(SCENES, start=1)],
            "combined_prompt": f"Sample text: {idea}, shown in three connected shots from wide to close.",
        }
    else:
        answer = {
            "subject": idea, "setting": "Sample text: where it happens", "lighting": "Warm golden light",
            "colors": "Orange, brown and deep red", "camera_angle": "Eye-level medium shot", "mood": "Peaceful",
            "final_prompt": f"Sample text: {idea}, warm golden light, eye-level medium shot, peaceful mood.",
            "negative_prompt": "blurry, extra limbs, text, watermark",
        }
    return json.dumps(answer), 1.5, {"completion_tokens": 100}


if __name__ == "__main__":
    inference.call_model = fake_model
    import app

    app.demo.launch(**app.LOOK)
