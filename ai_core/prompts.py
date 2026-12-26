"""Prompt templates, style guides, and message builders for SeedScene."""

import json
from typing import Union

from .schemas import FormatType, ModeType, StyleType

STYLE_GUIDES: dict[StyleType, str] = {
    "realistic": (
        "Photorealistic, natural textures, authentic human/animal proportions, "
        "believable lighting, real-world lens depth of field, documentary clarity."
    ),
    "cartoon": (
        "Stylized 2D/3D illustration, expressive shapes, clean outlines or playful shading, "
        "vibrant cohesive color palette, lively animated energy."
    ),
    "cinematic": (
        "Film-still composition, dramatic lighting contrast, rich atmospheric depth, "
        "intentional camera movement or framing, movie-grade color grading."
    ),
}

IMAGE_SYSTEM_PROMPT = (
    "You are an expert visual prompt engineer for image generators. "
    "Expand the user's short idea into a rich, vivid, copy-paste-ready image prompt "
    "matching the requested style. Preserve all cultural, geographical, and subject details "
    "from the user's idea. "
    "Respond ONLY with a single valid JSON object matching the required schema:\n"
    "{\n"
    '  "mode": "image",\n'
    '  "style": "<realistic|cartoon|cinematic>",\n'
    '  "subject": "...",\n'
    '  "setting": "...",\n'
    '  "lighting": "...",\n'
    '  "colors": "...",\n'
    '  "camera_angle": "...",\n'
    '  "mood": "...",\n'
    '  "final_prompt": "<one cohesive detailed prompt paragraph>",\n'
    '  "negative_prompt": "<things to avoid, comma-separated>"\n'
    "}"
)

VIDEO_SYSTEM_PROMPT = (
    "You are an expert short-form video storyboard director. "
    "Turn the user's short idea into a cohesive 3-scene video storyboard (each scene 3-5 seconds) "
    "matching the requested style. Preserve all cultural, geographical, and subject details "
    "from the user's idea. "
    "Respond ONLY with a single valid JSON object with EXACTLY 3 scenes:\n"
    "{\n"
    '  "mode": "video",\n'
    '  "style": "<realistic|cartoon|cinematic>",\n'
    '  "title": "<short title>",\n'
    '  "scenes": [\n'
    "    {\n"
    '      "scene": 1,\n'
    '      "duration_sec": 4,\n'
    '      "visual": "...",\n'
    '      "action": "...",\n'
    '      "camera": "...",\n'
    '      "lighting_colors": "...",\n'
    '      "mood": "..."\n'
    "    },\n"
    '    {"scene": 2, ...},\n'
    '    {"scene": 3, ...}\n'
    "  ],\n"
    '  "combined_prompt": "<single cohesive video generation prompt combining all 3 scenes>"\n'
    "}"
)

REWRITE_INSTRUCTIONS: dict[str, str] = {
    "structured": (
        "Rewrite the content as a clean, labeled multi-line breakdown "
        "(Subject, Setting, Lighting, Colors, Camera Angle, Mood; or Scene 1, Scene 2, Scene 3 for video)."
    ),
    "prose": (
        "Rewrite the content as one flowing, vivid natural-language paragraph "
        "ready to paste directly into an AI image or video tool."
    ),
    "tags": (
        "Rewrite the content as a compact comma-separated list of descriptive visual tags "
        "suitable for SDXL / Flux style prompt boxes. No bullet points or numbering."
    ),
    "midjourney": (
        "Rewrite the content as a concise Midjourney-style prompt with strong visual descriptors "
        "and appropriate flags at the end (e.g. --ar 16:9 --stylize 250)."
    ),
    "script": (
        "Rewrite the content as a crisp shoot/animation shot-list script with Scene headings, "
        "Duration, Visual, Action, Camera, and Lighting/Mood notes."
    ),
}


def build_generation_messages(idea: str, mode: ModeType, style: StyleType) -> list[dict]:
    system_prompt = IMAGE_SYSTEM_PROMPT if mode == "image" else VIDEO_SYSTEM_PROMPT
    user_prompt = (
        f"Idea: {idea.strip()}\n"
        f"Mode: {mode}\n"
        f"Style: {style} ({STYLE_GUIDES[style]})\n"
        "Return only the JSON object."
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_rewrite_messages(
    previous_output: Union[dict, str],
    target_format: FormatType,
    mode: ModeType,
) -> list[dict]:
    source_text = (
        json.dumps(previous_output, indent=2, ensure_ascii=False)
        if isinstance(previous_output, dict)
        else str(previous_output).strip()
    )
    system_prompt = (
        "You are an expert prompt editor. Rewrite the provided visual prompt or storyboard "
        "into the requested format without dropping important subject, lighting, color, "
        "camera, mood, or scene details. Output ONLY the rewritten result with no preamble."
    )
    user_prompt = (
        f"Mode: {mode}\n"
        f"Target format: {target_format}\n"
        f"Instructions: {REWRITE_INSTRUCTIONS[target_format]}\n\n"
        f"Original content:\n{source_text}"
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
