"""Session state management and export helpers for SeedScene."""

from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from typing import Any, Callable

SUPPORTED_EXPORT_FORMATS = ("markdown", "json", "pdf")


def build_initial_state() -> dict[str, Any]:
    """Return a clean initial Gradio session state."""
    return {
        "idea": "",
        "result": None,
        "meta": {},
        "rewrites": {},
    }


def update_state_from_generation(
    state: dict[str, Any] | None,
    idea: str,
    response: dict[str, Any],
) -> dict[str, Any]:
    """Return a new state populated from a successful generation response."""
    _ = state  # Keep signature consistent; generation resets prior rewrites.
    if not response or not response.get("ok") or not response.get("result"):
        raise ValueError("Cannot update state from an unsuccessful generation response.")

    return {
        "idea": (idea or "").strip(),
        "result": response["result"],
        "meta": dict(response.get("meta") or {}),
        "rewrites": {},
    }


def run_rewrite_from_state(
    state: dict[str, Any] | None,
    target_format: str,
    rewrite_fn: Callable[..., dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run a rewrite against the current state's result and record it if successful."""
    current = dict(state or build_initial_state())
    result = current.get("result")
    if not result:
        return (
            {
                "ok": False,
                "error": "Generate a prompt first before rewriting.",
                "meta": {},
            },
            current,
        )

    mode = result.get("mode", "image")
    try:
        response = rewrite_fn(
            previous_output=result,
            target_format=target_format,
            mode=mode,
        )
    except Exception as exc:
        return (
            {
                "ok": False,
                "error": f"Rewrite failed: {exc}",
                "meta": {},
            },
            current,
        )

    if response.get("ok"):
        rewrites = dict(current.get("rewrites") or {})
        rewrites[target_format] = response.get("text", "")
        current["rewrites"] = rewrites

    return response, current


def format_markdown(
    result: dict[str, Any],
    idea: str = "",
    meta: dict[str, Any] | None = None,
    rewrites: dict[str, str] | None = None,
) -> str:
    """Format an image prompt or video storyboard result as Markdown."""
    if not isinstance(result, dict) or not result:
        raise ValueError("Result must be a non-empty dictionary.")

    mode = result.get("mode", "image")
    style = result.get("style", "")
    lines: list[str] = []

    if mode == "video":
        title = result.get("title") or "Video Storyboard"
        lines.append(f"# {title}")
    else:
        lines.append("# SeedScene Image Prompt")

    lines.append("")
    if idea:
        lines.append(f"**Idea:** {idea}")
    lines.append(f"**Mode:** {mode}")
    if style:
        lines.append(f"**Style:** {style}")
    lines.append("")

    if mode == "video":
        lines.append("## Scenes")
        lines.append("")
        for scene in result.get("scenes", []):
            num = scene.get("scene", "?")
            duration = scene.get("duration_sec", "?")
            lines.append(f"### Scene {num} ({duration}s)")
            lines.append(f"- **Visual:** {scene.get('visual', '')}")
            lines.append(f"- **Action:** {scene.get('action', '')}")
            lines.append(f"- **Camera:** {scene.get('camera', '')}")
            lines.append(f"- **Lighting & Colors:** {scene.get('lighting_colors', '')}")
            lines.append(f"- **Mood:** {scene.get('mood', '')}")
            lines.append("")

        lines.append("## Combined Prompt")
        lines.append("")
        lines.append(result.get("combined_prompt", ""))
    else:
        lines.append("## Breakdown")
        lines.append("")
        lines.append(f"- **Subject:** {result.get('subject', '')}")
        lines.append(f"- **Setting:** {result.get('setting', '')}")
        lines.append(f"- **Lighting:** {result.get('lighting', '')}")
        lines.append(f"- **Colors:** {result.get('colors', '')}")
        lines.append(f"- **Camera Angle:** {result.get('camera_angle', '')}")
        lines.append(f"- **Mood:** {result.get('mood', '')}")
        lines.append("")
        lines.append("## Final Prompt")
        lines.append("")
        lines.append(result.get("final_prompt", ""))
        negative = result.get("negative_prompt", "")
        if negative:
            lines.append("")
            lines.append("## Negative Prompt")
            lines.append("")
            lines.append(negative)

    if rewrites:
        lines.append("")
        lines.append("## Rewrites")
        for fmt, text in rewrites.items():
            lines.append("")
            lines.append(f"### {fmt}")
            lines.append("")
            lines.append(text)

    if meta:
        parts = []
        for key in ("engine", "latency_sec", "completion_tokens", "tokens_per_sec"):
            if key in meta and meta[key] is not None:
                parts.append(f"{key}={meta[key]}")
        if parts:
            lines.append("")
            lines.append("---")
            lines.append("*Metadata:* " + ", ".join(parts))

    return "\n".join(lines).strip() + "\n"


def _format_plain_text(
    result: dict[str, Any],
    idea: str = "",
    meta: dict[str, Any] | None = None,
    rewrites: dict[str, str] | None = None,
) -> str:
    """Convert a result into readable plain text for PDF export."""
    md = format_markdown(result, idea=idea, meta=meta, rewrites=rewrites)
    cleaned_lines: list[str] = []
    for line in md.splitlines():
        line = re.sub(r"^#{1,6}\s+", "", line)
        line = line.replace("**", "").replace("*", "")
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _escape_pdf_text(text: str) -> str:
    """Normalize text to WinAnsi-safe ASCII and escape PDF string literals."""
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pdf_bytes(text: str) -> bytes:
    """Build a minimal valid multi-page PDF document using built-in Helvetica."""
    page_width = 612
    page_height = 792
    margin_x = 50
    margin_top = 56
    margin_bottom = 50
    font_size = 10
    leading = 14
    max_chars = 90

    wrapped_lines: list[str] = []
    for raw_line in text.splitlines():
        if not raw_line.strip():
            wrapped_lines.append("")
            continue
        wrapped_lines.extend(
            textwrap.wrap(
                raw_line,
                width=max_chars,
                break_long_words=True,
                break_on_hyphens=False,
            )
            or [""]
        )

    lines_per_page = max(1, (page_height - margin_top - margin_bottom) // leading)
    pages_lines = [
        wrapped_lines[i : i + lines_per_page]
        for i in range(0, max(1, len(wrapped_lines)), lines_per_page)
    ]

    # Object numbering:
    # 1: Catalog
    # 2: Pages
    # 3: Font (Helvetica)
    # Then pairs of (Page, Content) for each page.
    objects: list[bytes] = []
    page_obj_ids: list[int] = []
    next_id = 4
    for _ in pages_lines:
        page_obj_ids.append(next_id)
        next_id += 2

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    kids = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [ {kids} ] /Count {len(page_obj_ids)} >>\nendobj\n".encode(
            "ascii"
        )
    )
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )

    y_start = page_height - margin_top
    for idx, page_lines in enumerate(pages_lines):
        page_id = page_obj_ids[idx]
        content_id = page_id + 1

        stream_cmds = [
            "BT",
            f"/F1 {font_size} Tf",
            f"{leading} TL",
            f"{margin_x} {y_start} Td",
        ]
        for line in page_lines:
            stream_cmds.append(f"({_escape_pdf_text(line)}) Tj")
            stream_cmds.append("T*")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="replace")

        objects.append(
            (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_width} {page_height}] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\n"
                f"endobj\n"
            ).encode("ascii")
        )
        objects.append(
            f"{content_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out)


def _safe_stem(result: dict[str, Any], idea: str) -> str:
    mode = result.get("mode", "prompt")
    raw = result.get("title") or idea or mode
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", raw.lower()).strip("_")[:40]
    return f"seedscene_{mode}_{slug}" if slug else f"seedscene_{mode}"


def export_result(
    result: dict[str, Any],
    export_format: str,
    output_dir: str | Path,
    idea: str = "",
    meta: dict[str, Any] | None = None,
    rewrites: dict[str, str] | None = None,
) -> Path:
    """Export a generation result to markdown, json, or pdf and return the file path."""
    if not isinstance(result, dict) or not result:
        raise ValueError("No result available to export.")

    fmt = (export_format or "").strip().lower()
    if fmt == "md":
        fmt = "markdown"
    if fmt not in SUPPORTED_EXPORT_FORMATS:
        raise ValueError(
            f"Unsupported export format '{export_format}'. Choose from {SUPPORTED_EXPORT_FORMATS}."
        )

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_stem(result, idea)

    if fmt == "markdown":
        path = out_dir / f"{stem}.md"
        content = format_markdown(result, idea=idea, meta=meta, rewrites=rewrites)
        path.write_text(content, encoding="utf-8")
        return path

    if fmt == "json":
        path = out_dir / f"{stem}.json"
        payload = {
            "idea": idea,
            "result": result,
            "meta": meta or {},
            "rewrites": rewrites or {},
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    # fmt == "pdf"
    path = out_dir / f"{stem}.pdf"
    plain_text = _format_plain_text(result, idea=idea, meta=meta, rewrites=rewrites)
    path.write_bytes(_build_pdf_bytes(plain_text))
    return path
