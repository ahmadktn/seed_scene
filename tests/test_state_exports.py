"""Unit tests for backend.state_exports (BE 2)."""

import json
import tempfile
import unittest
from pathlib import Path

from backend.state_exports import (
    HistoryStore,
    build_initial_state,
    build_pdf_bytes,
    export_result,
    format_json,
    format_markdown,
    run_rewrite_from_state,
    update_state_from_generation,
)

SAMPLE_IMAGE_RESULT = {
    "mode": "image",
    "style": "cinematic",
    "subject": "A white goat walking through a bustling market",
    "setting": "Kano open-air market with spice stalls",
    "lighting": "Warm golden sunset backlighting",
    "colors": "Amber, terracotta, deep indigo shadows",
    "camera_angle": "Low-angle 35mm tracking shot",
    "mood": "Vibrant and atmospheric",
    "final_prompt": "Cinematic low-angle shot of a white goat in a Kano market at sunset",
    "negative_prompt": "blurry, watermark, lowres",
}

SAMPLE_VIDEO_RESULT = {
    "mode": "video",
    "style": "realistic",
    "title": "Sunset Walk in Kano Market",
    "scenes": [
        {
            "scene": 1,
            "duration_sec": 4,
            "visual": "Wide shot of market entrance at dusk",
            "action": "Goat steps onto the dusty path",
            "camera": "Slow dolly forward",
            "lighting_colors": "Golden hour warm orange",
            "mood": "Calm anticipation",
        },
        {
            "scene": 2,
            "duration_sec": 5,
            "visual": "Close-up past colorful fabric stalls",
            "action": "Goat weaves between shoppers",
            "camera": "Steadicam tracking left",
            "lighting_colors": "Rich reds and golds",
            "mood": "Lively",
        },
        {
            "scene": 3,
            "duration_sec": 4,
            "visual": "Silhouette against the setting sun",
            "action": "Goat pauses near a lantern stall",
            "camera": "Static wide frame",
            "lighting_colors": "Deep amber and twilight blue",
            "mood": "Serene",
        },
    ],
    "combined_prompt": "3-scene realistic sequence of a goat walking through Kano market at sunset.",
}


class TestStateAndRewritePipeline(unittest.TestCase):
    def test_update_state_preserves_previous_result_on_failure(self) -> None:
        state = build_initial_state()
        ok_resp = {
            "ok": True,
            "result": SAMPLE_IMAGE_RESULT,
            "meta": {"engine": "llama.cpp", "latency_sec": 1.2},
        }
        state = update_state_from_generation(state, "goat in market", ok_resp)
        self.assertEqual(state["result"], SAMPLE_IMAGE_RESULT)
        self.assertEqual(state["mode"], "image")

        fail_resp = {"ok": False, "error": "timeout"}
        after_fail = update_state_from_generation(state, "new failing idea", fail_resp)
        self.assertEqual(after_fail["result"], SAMPLE_IMAGE_RESULT)
        self.assertEqual(after_fail["idea"], "goat in market")

    def test_run_rewrite_from_state_requires_result(self) -> None:
        resp, _ = run_rewrite_from_state(build_initial_state(), "midjourney")
        self.assertFalse(resp["ok"])
        self.assertIn("No generated prompt", resp["error"])

    def test_run_rewrite_from_state_caches_and_updates_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = HistoryStore(Path(tmp) / "history.db")
            state = update_state_from_generation(
                build_initial_state(),
                "goat in Kano",
                {"ok": True, "result": SAMPLE_VIDEO_RESULT, "meta": {"latency_sec": 2.1}},
                history_store=store,
            )

            called = {}

            def fake_rewrite(*, previous_output, target_format, mode):
                called["args"] = (previous_output, target_format, mode)
                return {"ok": True, "format": target_format, "text": "REWRITTEN_SCRIPT"}

            resp, updated = run_rewrite_from_state(
                state,
                "script",
                rewrite_fn=fake_rewrite,
                history_store=store,
            )
            self.assertTrue(resp["ok"])
            self.assertEqual(called["args"], (SAMPLE_VIDEO_RESULT, "script", "video"))
            self.assertEqual(updated["rewrites"]["script"], "REWRITTEN_SCRIPT")

            entry = store.get_entry(updated["history_id"])
            self.assertIsNotNone(entry)
            self.assertEqual(entry["rewrites"]["script"], "REWRITTEN_SCRIPT")


class TestHistoryStore(unittest.TestCase):
    def test_crud_operations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = HistoryStore(Path(tmp) / "history.db")
            id1 = store.save_generation("idea 1", SAMPLE_IMAGE_RESULT, {"latency_sec": 1.0})
            id2 = store.save_generation("idea 2", SAMPLE_VIDEO_RESULT, {"latency_sec": 2.5})

            items = store.list_history()
            self.assertEqual([item["id"] for item in items], [id2, id1])
            self.assertEqual(items[0]["title_or_subject"], "Sunset Walk in Kano Market")

            self.assertTrue(store.delete_entry(id1))
            self.assertIsNone(store.get_entry(id1))
            self.assertEqual(store.clear_history(), 1)
            self.assertEqual(store.list_history(), [])


class TestExports(unittest.TestCase):
    def test_markdown_and_json_for_both_modes(self) -> None:
        md_img = format_markdown(SAMPLE_IMAGE_RESULT, idea="goat", rewrites={"tags": "goat, market"})
        self.assertIn("# SeedScene Image Prompt", md_img)
        self.assertIn("Cinematic low-angle shot", md_img)
        self.assertIn("### Format: tags", md_img)

        md_vid = format_markdown(SAMPLE_VIDEO_RESULT, idea="goat video")
        self.assertIn("# Sunset Walk in Kano Market", md_vid)
        self.assertIn("### Scene 1 (4s)", md_vid)
        self.assertIn("### Scene 3 (4s)", md_vid)

        parsed = json.loads(format_json(SAMPLE_VIDEO_RESULT, idea="goat video"))
        self.assertEqual(parsed["mode"], "video")
        self.assertEqual(len(parsed["result"]["scenes"]), 3)

    def test_pdf_bytes_and_file_exports(self) -> None:
        pdf_bytes = build_pdf_bytes(SAMPLE_VIDEO_RESULT, idea="goat video")
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", pdf_bytes)
        self.assertIn(b"Sunset Walk in Kano Market", pdf_bytes)

        with tempfile.TemporaryDirectory() as tmp:
            md_path = export_result(SAMPLE_IMAGE_RESULT, "markdown", output_dir=tmp)
            json_path = export_result(SAMPLE_IMAGE_RESULT, "json", output_dir=tmp)
            pdf_path = export_result(SAMPLE_VIDEO_RESULT, "pdf", output_dir=tmp)

            self.assertTrue(md_path.exists() and md_path.suffix == ".md")
            self.assertTrue(json_path.exists() and json_path.suffix == ".json")
            self.assertTrue(pdf_path.exists() and pdf_path.suffix == ".pdf")


if __name__ == "__main__":
    unittest.main()
