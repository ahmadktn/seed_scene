"""BE 2: Gradio state management, rewrite pipeline, SQLite history, and exports."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import textwrap
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

SUPPORTED_REWRITE_FORMATS = ("structured", "prose", "tags", "midjourney", "script")
SUPPORTED_EXPORT_FORMATS = ("markdown", "md", "json", "pdf")

_DEFAULT_DB_PATH = Path(
    os.environ.get("SEED_SCENE_HISTORY_DB", "data/seedscene_history.db")
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def build_initial_state() -> dict[str, Any]:
    """Return a clean initial gr.State payload for a Gradio session."""
    return {
        "result": None,
        "idea": "",
        "mode": None,
        "style": None,
        "meta": {},
        "rewrites": {},
        "history_id": None,
    }


def update_state_from_generation(
    state: Optional[dict[str, Any]],
    idea: str,
    response: dict[str, Any],
    history_store: Optional["HistoryStore"] = None,
) -> dict[str, Any]:
    """Update session state after a generate_visual_output() call.

    Preserves the last valid result if generation failed so the user can
    still inspect, rewrite, or export their previous work.
    """
    current = dict(build_initial_state(), **(state or {}))
    if not response or not response.get("ok") or not response.get("result"):
        return current

    result = response["result"]
    meta = response.get("meta") or {}
    history_id = current.get("history_id")

    if history_store is not None:
        history_id = history_store.save_generation(
            idea=idea,
            result=result,
            meta=meta,
            rewrites={},
        )

    return {
        "result": result,
        "idea": idea,
        "mode": result.get("mode"),
        "style": result.get("style"),
        "meta": meta,
        "rewrites": {},
        "history_id": history_id,
    }


def _resolve_rewrite_fn(
    rewrite_fn: Optional[Callable[..., dict[str, Any]]],
) -> Callable[..., dict[str, Any]]:
    if rewrite_fn is not None:
        return rewrite_fn
    try:
        from backend.service import rewrite_visual_output  # type: ignore

        return rewrite_visual_output
    except ImportError:
        from ai_core import rewrite_output

        return rewrite_output


def run_rewrite_from_state(
    state: Optional[dict[str, Any]],
    target_format: str,
    rewrite_fn: Optional[Callable[..., dict[str, Any]]] = None,
    history_store: Optional["HistoryStore"] = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run rewrite_output() using the cached res['result'] in gr.State."""
    current = dict(build_initial_state(), **(state or {}))
    result = current.get("result")

    if not isinstance(result, dict) or not result:
        return (
            {
                "ok": False,
                "error": "No generated prompt or storyboard in session state. Generate one first.",
            },
            current,
        )

    if target_format not in SUPPORTED_REWRITE_FORMATS:
        return (
            {
                "ok": False,
                "error": (
                    f"Unsupported rewrite format '{target_format}'. "
                    f"Choose from {SUPPORTED_REWRITE_FORMATS}."
                ),
            },
            current,
        )

    mode = result.get("mode")
    if mode not in ("image", "video"):
        return (
            {"ok": False, "error": f"Invalid mode '{mode}' in session state."},
            current,
        )

    fn = _resolve_rewrite_fn(rewrite_fn)
    try:
        response = fn(
            previous_output=result,
            target_format=target_format,
            mode=mode,
        )
    except Exception as exc:  # pragma: no cover - defensive guard for runtime errors
        return ({"ok": False, "error": f"Rewrite failed: {exc}"}, current)

    if response.get("ok") and "text" in response:
        rewrites = dict(current.get("rewrites") or {})
        rewrites[target_format] = response["text"]
        current["rewrites"] = rewrites
        if history_store is not None and current.get("history_id") is not None:
            history_store.update_rewrites(current["history_id"], rewrites)

    return response, current


class HistoryStore:
    """SQLite-backed session history store for generated prompts and storyboards."""

    def __init__(self, db_path: str | Path = _DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS generations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    idea TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    style TEXT NOT NULL,
                    title_or_subject TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    meta_json TEXT NOT NULL,
                    rewrites_json TEXT NOT NULL
                )
                """
            )

    def save_generation(
        self,
        idea: str,
        result: dict[str, Any],
        meta: Optional[dict[str, Any]] = None,
        rewrites: Optional[dict[str, str]] = None,
    ) -> int:
        """Persist a validated generation result and return its row ID."""
        mode = str(result.get("mode", ""))
        style = str(result.get("style", ""))
        title_or_subject = str(
            result.get("title") or result.get("subject") or idea or "Untitled"
        )
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO generations (
                    created_at, idea, mode, style, title_or_subject,
                    result_json, meta_json, rewrites_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _utc_now_iso(),
                    idea,
                    mode,
                    style,
                    title_or_subject,
                    json.dumps(result, ensure_ascii=False),
                    json.dumps(meta or {}, ensure_ascii=False),
                    json.dumps(rewrites or {}, ensure_ascii=False),
                ),
            )
            return int(cursor.lastrowid)

    def update_rewrites(self, record_id: int, rewrites: dict[str, str]) -> None:
        """Update cached rewrites for an existing history record."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE generations SET rewrites_json = ? WHERE id = ?",
                (json.dumps(rewrites, ensure_ascii=False), record_id),
            )

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "idea": row["idea"],
            "mode": row["mode"],
            "style": row["style"],
            "title_or_subject": row["title_or_subject"],
            "result": json.loads(row["result_json"]),
            "meta": json.loads(row["meta_json"]),
            "rewrites": json.loads(row["rewrites_json"]),
        }

    def list_history(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return recent generations ordered newest-first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM generations ORDER BY id DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def get_entry(self, record_id: int) -> Optional[dict[str, Any]]:
        """Fetch a single generation record by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM generations WHERE id = ?",
                (record_id,),
            ).fetchone()
        return self._row_to_dict(row) if row is not None else None

    def delete_entry(self, record_id: int) -> bool:
        """Delete a single history record; return True if a row was removed."""
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM generations WHERE id = ?",
                (record_id,),
            )
            return cursor.rowcount > 0

    def clear_history(self) -> int:
        """Delete all history records and return the number of rows removed."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM generations")
            return int(cursor.rowcount)


def _validate_result_for_export(result: dict[str, Any]) -> str:
    if not isinstance(result, dict) or not result:
        raise ValueError("Cannot export an empty result.")
    mode = result.get("mode")
    if mode not in ("image", "video"):
        raise ValueError(f"Unsupported result mode '{mode}' for export.")
    return mode


def format_markdown(
    result: dict[str, Any],
    idea: str = "",
    rewrites: Optional[dict[str, str]] = None,
) -> str:
    """Render an ImagePromptOutput or VideoStoryboardOutput dict as Markdown."""
    mode = _validate_result_for_export(result)
    style = result.get("style", "")
    lines: list[str] = []

    if mode == "image":
        lines.append("# SeedScene Image Prompt")
        lines.append("")
        if idea:
            lines.append(f"**Original Idea:** {idea}")
        lines.append(f"**Mode:** image | **Style:** {style}")
        lines.append("")
        lines.append("## Breakdown")
        for label, key in (
            ("Subject", "subject"),
            ("Setting", "setting"),
            ("Lighting", "lighting"),
            ("Colors", "colors"),
            ("Camera Angle", "camera_angle"),
            ("Mood", "mood"),
        ):
            lines.append(f"- **{label}:** {result.get(key, '')}")
        lines.append("")
        lines.append("## Final Prompt")
        lines.append(result.get("final_prompt", ""))
        negative = result.get("negative_prompt", "")
        if negative:
            lines.append("")
            lines.append("## Negative Prompt")
            lines.append(negative)
    else:
        title = result.get("title", "Untitled Storyboard")
        lines.append(f"# {title}")
        lines.append("")
        if idea:
            lines.append(f"**Original Idea:** {idea}")
        lines.append(f"**Mode:** video | **Style:** {style}")
        lines.append("")
        lines.append("## Scenes")
        for scene in result.get("scenes", []):
            num = scene.get("scene", "?")
            dur = scene.get("duration_sec", "?")
            lines.append(f"### Scene {num} ({dur}s)")
            for label, key in (
                ("Visual", "visual"),
                ("Action", "action"),
                ("Camera", "camera"),
                ("Lighting & Colors", "lighting_colors"),
                ("Mood", "mood"),
            ):
                lines.append(f"- **{label}:** {scene.get(key, '')}")
            lines.append("")
        lines.append("## Combined Prompt")
        lines.append(result.get("combined_prompt", ""))

    if rewrites:
        lines.append("")
        lines.append("## Rewrites")
        for fmt, text in rewrites.items():
            lines.append(f"### Format: {fmt}")
            lines.append(text)
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def format_json(
    result: dict[str, Any],
    idea: str = "",
    meta: Optional[dict[str, Any]] = None,
    rewrites: Optional[dict[str, str]] = None,
) -> str:
    """Render an ImagePromptOutput or VideoStoryboardOutput dict as pretty JSON."""
    mode = _validate_result_for_export(result)
    payload: dict[str, Any] = {
        "exported_at": _utc_now_iso(),
        "idea": idea,
        "mode": mode,
        "style": result.get("style", ""),
        "result": result,
    }
    if meta:
        payload["meta"] = meta
    if rewrites:
        payload["rewrites"] = rewrites
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _pdf_escape(text: str) -> str:
    ascii_text = text.encode("latin-1", "replace").decode("latin-1")
    return (
        ascii_text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def _build_pdf_lines(
    result: dict[str, Any],
    idea: str = "",
    rewrites: Optional[dict[str, str]] = None,
) -> list[tuple[str, bool]]:
    """Convert result data into (text_line, is_heading) pairs for PDF rendering."""
    mode = _validate_result_for_export(result)
    style = result.get("style", "")
    items: list[tuple[str, bool]] = []

    def add_wrapped(text: str, width: int = 86, bold: bool = False) -> None:
        if not text:
            items.append(("", bold))
            return
        for paragraph in str(text).splitlines() or [""]:
            wrapped = textwrap.wrap(paragraph, width=width) or [""]
            for line in wrapped:
                items.append((line, bold))

    if mode == "image":
        add_wrapped("SeedScene Image Prompt", width=70, bold=True)
        if idea:
            add_wrapped(f"Original Idea: {idea}")
        add_wrapped(f"Mode: image | Style: {style}")
        items.append(("", False))
        add_wrapped("Breakdown", width=70, bold=True)
        for label, key in (
            ("Subject", "subject"),
            ("Setting", "setting"),
            ("Lighting", "lighting"),
            ("Colors", "colors"),
            ("Camera Angle", "camera_angle"),
            ("Mood", "mood"),
        ):
            add_wrapped(f"{label}: {result.get(key, '')}")
        items.append(("", False))
        add_wrapped("Final Prompt", width=70, bold=True)
        add_wrapped(result.get("final_prompt", ""))
        negative = result.get("negative_prompt", "")
        if negative:
            items.append(("", False))
            add_wrapped("Negative Prompt", width=70, bold=True)
            add_wrapped(negative)
    else:
        add_wrapped(result.get("title", "Untitled Storyboard"), width=70, bold=True)
        if idea:
            add_wrapped(f"Original Idea: {idea}")
        add_wrapped(f"Mode: video | Style: {style}")
        items.append(("", False))
        for scene in result.get("scenes", []):
            num = scene.get("scene", "?")
            dur = scene.get("duration_sec", "?")
            add_wrapped(f"Scene {num} ({dur}s)", width=70, bold=True)
            for label, key in (
                ("Visual", "visual"),
                ("Action", "action"),
                ("Camera", "camera"),
                ("Lighting & Colors", "lighting_colors"),
                ("Mood", "mood"),
            ):
                add_wrapped(f"  {label}: {scene.get(key, '')}")
            items.append(("", False))
        add_wrapped("Combined Prompt", width=70, bold=True)
        add_wrapped(result.get("combined_prompt", ""))

    if rewrites:
        items.append(("", False))
        add_wrapped("Rewrites", width=70, bold=True)
        for fmt, text in rewrites.items():
            add_wrapped(f"Format: {fmt}", width=70, bold=True)
            add_wrapped(text)
            items.append(("", False))

    return items


def build_pdf_bytes(
    result: dict[str, Any],
    idea: str = "",
    rewrites: Optional[dict[str, str]] = None,
) -> bytes:
    """Generate a dependency-free PDF 1.4 document for an image prompt or storyboard."""
    lines = _build_pdf_lines(result, idea=idea, rewrites=rewrites)
    page_height = 792
    margin_top = 56
    margin_bottom = 52
    margin_left = 50
    line_height = 15
    lines_per_page = max(1, (page_height - margin_top - margin_bottom) // line_height)

    pages_lines = [
        lines[i : i + lines_per_page] for i in range(0, max(1, len(lines)), lines_per_page)
    ]

    # Object numbers:
    # 1: Catalog, 2: Pages, 3: Helvetica, 4: Helvetica-Bold,
    # then for each page: content stream obj and page obj.
    objects: list[bytes] = []
    page_obj_ids: list[int] = []
    next_id = 5

    content_and_page_objs: list[tuple[int, bytes, int, bytes]] = []
    for page_lines in pages_lines:
        stream_cmds = ["BT"]
        y = page_height - margin_top
        for text, is_bold in page_lines:
            font_ref = "/F2" if is_bold else "/F1"
            font_size = 13 if is_bold else 10
            stream_cmds.append(
                f"{font_ref} {font_size} Tf 1 0 0 1 {margin_left} {y} Tm ({_pdf_escape(text)}) Tj"
            )
            y -= line_height
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1")

        content_id = next_id
        page_id = next_id + 1
        next_id += 2
        page_obj_ids.append(page_id)

        content_obj = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 {page_height}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_and_page_objs.append((content_id, content_obj, page_id, page_obj))

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_ids)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    for _, content_obj, _, page_obj in content_and_page_objs:
        objects.append(content_obj)
        objects.append(page_obj)

    chunks: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets: list[int] = [0]
    current_offset = len(chunks[0])

    for idx, body in enumerate(objects, start=1):
        offsets.append(current_offset)
        entry = f"{idx} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
        chunks.append(entry)
        current_offset += len(entry)

    xref_offset = current_offset
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("ascii"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("ascii")

    return b"".join(chunks + xref_lines + [trailer])


def export_result(
    result: dict[str, Any],
    export_format: str,
    output_dir: Optional[str | Path] = None,
    idea: str = "",
    meta: Optional[dict[str, Any]] = None,
    rewrites: Optional[dict[str, str]] = None,
) -> Path:
    """Write a formatted export file (Markdown, JSON, or PDF) and return its Path."""
    mode = _validate_result_for_export(result)
    fmt = export_format.strip().lower()
    if fmt not in SUPPORTED_EXPORT_FORMATS:
        raise ValueError(
            f"Unsupported export format '{export_format}'. Choose from {SUPPORTED_EXPORT_FORMATS}."
        )

    target_dir = Path(output_dir) if output_dir is not None else Path(tempfile.gettempdir()) / "seedscene_exports"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if fmt in ("markdown", "md"):
        out_path = target_dir / f"seedscene_{mode}_{stamp}.md"
        out_path.write_text(
            format_markdown(result, idea=idea, rewrites=rewrites),
            encoding="utf-8",
        )
        return out_path

    if fmt == "json":
        out_path = target_dir / f"seedscene_{mode}_{stamp}.json"
        out_path.write_text(
            format_json(result, idea=idea, meta=meta, rewrites=rewrites),
            encoding="utf-8",
        )
        return out_path

    out_path = target_dir / f"seedscene_{mode}_{stamp}.pdf"
    out_path.write_bytes(build_pdf_bytes(result, idea=idea, rewrites=rewrites))
    return out_path
