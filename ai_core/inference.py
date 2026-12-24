"""Inference and JSON schema validation engine for SeedScene."""

import json
import re
import time
from typing import Optional, Union

from pydantic import ValidationError

from .config import (
    CONFIG,
    SUPPORTED_MODES,
    SUPPORTED_REWRITE_FORMATS,
    SUPPORTED_STYLES,
)
from .model_loader import load_model
from .prompts import build_generation_messages, build_rewrite_messages
from .schemas import (
    FormatType,
    ImagePromptOutput,
    ModeType,
    StyleType,
    VideoStoryboardOutput,
)


def call_model(
    messages: list[dict],
    max_tokens: int,
    temperature: float,
    json_schema: Optional[dict] = None,
) -> tuple[str, float, dict]:
    """Run chat completion against the singleton llama.cpp engine."""
    engine = load_model()

    kwargs: dict = {
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "top_p": CONFIG["top_p"],
        "repeat_penalty": CONFIG["repeat_penalty"],
    }
    if json_schema is not None:
        kwargs["response_format"] = {
            "type": "json_object",
            "schema": json_schema,
        }

    start = time.perf_counter()
    completion = engine.create_chat_completion(**kwargs)
    latency = time.perf_counter() - start

    text = completion["choices"][0]["message"]["content"].strip()
    usage = completion.get("usage", {})
    return text, latency, usage


def extract_json_object(raw_text: str) -> dict:
    """Extract and parse the first JSON object from model output."""
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(cleaned[start : end + 1])

    raise ValueError("No valid JSON object found in model output.")


def validate_output(data: dict, mode: ModeType, style: StyleType) -> dict:
    """Validate parsed JSON against the Pydantic schema for the requested mode."""
    data.setdefault("mode", mode)
    data.setdefault("style", style)
    schema_cls = ImagePromptOutput if mode == "image" else VideoStoryboardOutput
    return schema_cls.model_validate(data).model_dump()


def generate_visual_output(
    idea: str,
    mode: ModeType,
    style: StyleType,
) -> dict:
    """Expand a rough idea into a validated image prompt or 3-scene video storyboard."""
    if not idea or not idea.strip():
        raise ValueError("Idea cannot be empty.")
    if mode not in SUPPORTED_MODES:
        raise ValueError(f"Unsupported mode '{mode}'. Choose from {SUPPORTED_MODES}.")
    if style not in SUPPORTED_STYLES:
        raise ValueError(f"Unsupported style '{style}'. Choose from {SUPPORTED_STYLES}.")

    schema_cls = ImagePromptOutput if mode == "image" else VideoStoryboardOutput
    json_schema = schema_cls.model_json_schema()
    messages = build_generation_messages(idea=idea, mode=mode, style=style)
    max_tokens = CONFIG["max_tokens_image"] if mode == "image" else CONFIG["max_tokens_video"]

    last_error = None
    last_raw = ""
    total_latency = 0.0
    total_completion_tokens = 0

    for attempt in range(CONFIG["max_parse_retries"] + 1):
        raw_text, latency, usage = call_model(
            messages=messages,
            max_tokens=max_tokens,
            temperature=CONFIG["temperature_structured"],
            json_schema=json_schema,
        )
        total_latency += latency
        total_completion_tokens += usage.get("completion_tokens", 0)
        last_raw = raw_text

        try:
            parsed = extract_json_object(raw_text)
            validated = validate_output(parsed, mode=mode, style=style)
            tps = (total_completion_tokens / total_latency) if total_latency > 0 else 0.0
            return {
                "ok": True,
                "result": validated,
                "meta": {
                    "engine": "llama.cpp",
                    "latency_sec": round(total_latency, 2),
                    "completion_tokens": total_completion_tokens,
                    "tokens_per_sec": round(tps, 1),
                    "attempts": attempt + 1,
                },
            }
        except (ValueError, json.JSONDecodeError, ValidationError) as err:
            last_error = str(err)
            messages = messages + [
                {"role": "assistant", "content": raw_text},
                {
                    "role": "user",
                    "content": (
                        f"Your previous response had a JSON/schema error: {last_error}\n"
                        "Fix it and return ONLY the valid JSON object with all required keys."
                    ),
                },
            ]

    return {
        "ok": False,
        "error": f"Failed to produce valid structured output: {last_error}",
        "raw_output": last_raw,
        "meta": {
            "engine": "llama.cpp",
            "latency_sec": round(total_latency, 2),
            "attempts": CONFIG["max_parse_retries"] + 1,
        },
    }


def rewrite_output(
    previous_output: Union[dict, str],
    target_format: FormatType,
    mode: ModeType,
) -> dict:
    """Rewrite an existing prompt or storyboard into another format."""
    if target_format not in SUPPORTED_REWRITE_FORMATS:
        raise ValueError(
            f"Unsupported format '{target_format}'. Choose from {SUPPORTED_REWRITE_FORMATS}."
        )
    if mode not in SUPPORTED_MODES:
        raise ValueError(f"Unsupported mode '{mode}'. Choose from {SUPPORTED_MODES}.")

    messages = build_rewrite_messages(
        previous_output=previous_output,
        target_format=target_format,
        mode=mode,
    )
    rewritten_text, latency, usage = call_model(
        messages=messages,
        max_tokens=CONFIG["max_tokens_rewrite"],
        temperature=CONFIG["temperature_rewrite"],
        json_schema=None,
    )
    completion_tokens = usage.get("completion_tokens", 0)
    tps = (completion_tokens / latency) if latency > 0 else 0.0
    return {
        "ok": True,
        "format": target_format,
        "text": rewritten_text,
        "meta": {
            "engine": "llama.cpp",
            "latency_sec": round(latency, 2),
            "completion_tokens": completion_tokens,
            "tokens_per_sec": round(tps, 1),
        },
    }
