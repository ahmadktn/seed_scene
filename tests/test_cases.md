# SeedScene QA Test Plan & Edge Cases

## 1. Image Mode (`mode="image"`)
- **TC-IMG-01 (Happy Path):** Valid idea + `realistic` / `cinematic` style. Verify `res["ok"] == True` and `res["result"]` contains all required `ImagePromptOutput` keys (`mode`, `style`, `subject`, `setting`, `lighting`, `colors`, `camera_angle`, `mood`, `final_prompt`, `negative_prompt`).
- **TC-IMG-02 (Telemetry Bar):** Confirm `res["meta"]` renders `latency_sec` and `tokens_per_sec` accurately in FE 1's stats bar.
- **TC-IMG-03 (Copy UX):** Verify FE 3's copy-to-clipboard button copies `final_prompt` cleanly without extra whitespace or broken formatting.

## 2. Video Mode (`mode="video"`)
- **TC-VID-01 (Happy Path):** Valid idea + supported style. Verify `VideoStoryboardOutput` renders `title`, `combined_prompt`, and **exactly 3 scenes**.
- **TC-VID-02 (Scene Card Schema):** Each of the 3 scene cards must display `scene`, `duration`, `action`, `camera`, `lighting_colors`, and `mood`.
- **TC-VID-03 (Responsive Grid):** Check that the 3-scene card grid doesn't overflow or clip on narrower viewports.

## 3. Rewrite Flow & State (`rewrite_output()`)
- **TC-RW-01 (State Persistence):** Run Rewrite *after* generation and verify it uses `gr.State` (`previous_output=res["result"]`) without triggering a full re-generation.
- **TC-RW-02 (All Formats):** Test every format in `SUPPORTED_REWRITE_FORMATS` (`structured`, `tags`, `midjourney`, `script`, etc.) and verify `rewritten["text"]` renders and copies properly.
- **TC-RW-03 (Premature Rewrite):** Click Rewrite *before* generating any output (`gr.State` is empty/None). Verify a clean error/warning banner appears instead of a crash.

## 4. Concurrency, Thread Safety & Edge Cases
- **TC-CON-01 (CPU Serialization):** Open two browser tabs and trigger `Generate` simultaneously. Confirm `threading.Lock()` + `.queue(default_concurrency_limit=1)` serializes requests cleanly with loading/queue status and no `llama.cpp` segfault or race condition.
- **TC-EDGE-01 (Empty / Whitespace Input):** Submit `""` or `"   "`. App must validate input and display a graceful error banner (`res["ok"] == False` handling).
- **TC-EDGE-02 (Long / Special Char Prompt):** Submit a very long prompt or special characters/emojis. Verify no UI break, JSON parsing failure, or unhandled timeout.
- **TC-EXP-01 (Exports):** Trigger Markdown, JSON, and PDF downloads for both Image and Video outputs and verify files are non-empty and properly formatted.
- **TC-UX-01 (Keyboard Shortcut):** Verify `Ctrl+Enter` / `Cmd+Enter` triggers generation.
