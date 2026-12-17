# Snorlax Recognition — Streamlit Revamp Design

**Date:** 2026-12-17
**Status:** Draft for review
**Owner:** Muhammad Cikal Merdeka
**Reference:** `reference_revamp_3/` (structure and Streamlit patterns, not visual copy)
**Migration:** Gradio + Hugging Face Spaces → Streamlit (Community Cloud-ready)

## 1. Context

The existing project is a classical computer-vision app that detects Snorlax plush
toys using HSV color thresholding plus blob shape scoring (`src/detector.py`). It
currently ships:

- a Gradio web UI (`app.py`) with an image upload tab and a live webcam stream tab;
- a CLI (`main.py`) for single images, reference batches, and a local OpenCV
  webcam loop (`src/camera.py`);
- a local OpenCV HSV tuner (`tune.py`);
- `unittest` tests (`tests/test_detector.py`);
- README and `requirements.txt` written for Gradio + Hugging Face Spaces.

The virtual environment has already been recreated with updated dependencies:
Python 3.14.3, Streamlit 1.68.0, OpenCV 4.13.0, NumPy 2.4.5, Pillow 12.2.0.
Gradio has been removed from `pyproject.toml`, so the current `app.py` no longer
runs. There is no `.env` file and the app requires no credentials: detection is
fully local and deterministic.

### Defects and inconsistencies found in the audit

- `src/detector.py`
  - `SnorlaxDetector.__init__` defaults `min_confidence=0.35`, while `app.py`
    and `main.py` use `0.30`; the README confidence guide says 35%.
  - `reference_dir` is a required constructor argument that is only checked for
    existence; no reference image is ever loaded.
  - `get_debug_info()` calls `_detect_frame()` (which scores every blob) and then
    finds contours and scores every blob a second time to draw the box.
  - `_score_blob()` accepts an unused `hsv` parameter and returns `contour` in
    the metrics dictionary where it is never read.
  - The scattered-blue guard is written as a nested conditional expression that
    is hard to read (`if blob_area_ratio / blue_ratio < 0.3 if blue_ratio > 0 else True:`).
  - `detect_batch()` prints from inside the library.
- `src/camera.py`
  - Calls the private `detector._detect_frame()`.
  - A single `frame_count` is reset every second for FPS and also used for
    `frame_count % frame_skip`, conflating the two counters.
  - Detects on the unflipped frame but draws on the flipped frame, so bounding
    boxes would not align (currently only a status border is drawn).
  - `display_scale` is configured but never exposed by the CLI.
- `app.py` (Gradio)
  - Imports `Path` and `PIL.Image` without using them.
  - Mutates the module-level detector's `min_confidence` per request.
- `tune.py`
  - Unused `sys` import.
  - Hardcoded reset values (H 85–145, S≥30, V≥30) drift from the detector
    defaults (H 85–135, S≥50, V≥60).
- Project-level
  - `requirements.txt` duplicates and drifts from `pyproject.toml`.
  - `pyproject.toml` has no dev dependencies (`pytest`, `ruff`) and no test or
    lint configuration.
  - README, `.github` sync workflow (archived under `other/`), and the HF Spaces
    YAML frontmatter describe the removed Gradio/HF Spaces deployment.
- Baseline measurements (current detector, threshold 0.30): all 25 reference and
  both inference images are detected with confidences 40.6%–66.2%; a 9.4 MP image
  analyzes in ~40–55 ms on the development machine.

The revamp replaces the UI and structure, cleans up the core, removes dead paths,
and moves deployment documentation to Streamlit Community Cloud.

## 2. Goals

1. Deliver a polished native **Streamlit** application following the installed
   `developing-with-streamlit` skills: native theming via `.streamlit/config.toml`,
   native layout/widgets, no custom CSS, Material icons, sentence-case labels.
2. Mirror the structural patterns of `reference_revamp_3/` (composition root,
   `app_pages/`, a named package with `views/`, `session.py`, `ui.py`, pytest +
   AppTest smoke tests, ruff, design spec + implementation plan docs) without
   copying its Orrery visual design.
3. Keep the live webcam capability in the browser via `streamlit-webrtc`
   (verified resolvable on Python 3.14 / Streamlit 1.68 / Windows), and keep the
   local OpenCV CLI camera and HSV tuner as thin entry points.
4. Refactor the detection core into a pure, testable `snorlax/` package with a
   single-pass `DetectionResult` (score breakdown, masks, bbox, annotated frame,
   timing) and shared annotation between web and CLI.
5. Remove dead code, unused imports, stale files, and stale docs; rewrite README
   for Streamlit and Streamlit Community Cloud.
6. Preserve detection behavior: same weights, caps, penalties, and threshold
   semantics; all 25 reference images remain detected at the default 0.30.

## 3. Non-goals

- No change to the detection algorithm's math, weights, or decision semantics.
- No ML/CNN/YOLO model, multi-Snorlax detection, tracking, or HSV auto-calibration.
- No authentication, database, multi-user persistence, or user accounts.
- No custom CSS/HTML styling; no `st.html` for colors/fonts/backgrounds.
- No changes to `reference_revamp_3/`, `.agents/`, `other/`, `error/`, `data/`
  image contents, or `.env.axiom`.
- No git commits by the agent (owner commits; changes are staged/left in the
  working tree).
- No answer streaming/token concerns (not applicable to local CV).

## 4. Architecture and file layout

```text
streamlit_app.py                 # composition root: page config, session init, sidebar, header, st.navigation(top)
app_pages/
  detect.py                      # thin entrypoints -> snorlax.views.<name>.render()
  live.py
  dataset.py
  workflow.py
snorlax/
  __init__.py
  config.py                      # paths, DetectorConfig, scoring constants, parameter metadata, dataset discovery
  imaging.py                     # decode/load (PIL + EXIF), BGR/RGB conversion, display resize, mask conversion
  detector.py                    # ScoreBreakdown, DetectionResult, SnorlaxDetector, annotate_frame
  evaluation.py                  # ImageEvaluation, EvaluationSummary, evaluate_folder (pure, no Streamlit/printing)
  camera.py                      # local OpenCV webcam loop (CLI only), reuses detector + annotate
  runtime.py                     # @st.cache_data wrapper for folder evaluation
  session.py                     # session keys/defaults, current_config, reset, selection handoff, LiveSettings holder
  ui.py                          # header badges, score breakdown, masks, status badges, formatting helpers
  views/
    __init__.py
    detect.py                    # upload / camera snapshot / dataset image + result
    live.py                      # streamlit-webrtc live camera page + frame callback factory
    dataset.py                   # reference + inference inventory, batch evaluation, inspector handoff
    workflow.py                  # pipeline explainer, scoring model, settings snapshot, confidence guide, limitations
main.py                          # CLI entry point (same flags), refactored to use snorlax core
tune.py                          # HSV tuner, refactored to share defaults from config
tests/
  __init__.py
  conftest.py
  test_config.py
  test_imaging.py
  test_detector.py
  test_evaluation.py
  test_camera.py
  test_session.py
  test_ui.py
  test_live.py
  test_cli.py
  test_app_smoke.py
docs/superpowers/specs/2026-12-17-snorlax-streamlit-revamp-design.md
docs/superpowers/plans/2026-12-17-snorlax-streamlit-revamp.md
.streamlit/config.toml           # native Snorlax light/dark theme + server/browser settings
data/reference/                  # untouched (25 images)
data/inference/                  # untouched (2 images)
README.md                        # rewritten for Streamlit + CLI + Community Cloud
pyproject.toml                   # runtime deps + dev group + pytest/ruff config
```

Removed during implementation: `app.py` (Gradio), `src/` (replaced by
`snorlax/`), `requirements.txt` (stale duplicate), and the old `unittest` test
file replaced by the pytest suite.

## 5. Core refactor (`snorlax/`)

### 5.1 Configuration (`snorlax/config.py`)

- Path constants: `REFERENCE_DIR = Path("data/reference")`,
  `INFERENCE_DIR = Path("data/inference")`,
  `DATASET_DIRS = {"reference": REFERENCE_DIR, "inference": INFERENCE_DIR}`,
  `SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}`.
- Frozen dataclass `DetectorConfig` with defaults:
  - `min_confidence: float = 0.30` (unified default everywhere)
  - `blue_hue_range: tuple[int, int] = (85, 135)`
  - `blue_sat_min: int = 50`
  - `blue_val_min: int = 60`
  - `cream_sat_max: int = 80`
  - `cream_val_min: int = 140`
  - `min_blob_area_ratio: float = 0.02`
  - `morph_kernel_size: int = 5`
  - `__post_init__` validates ranges (confidence 0–1; hue endpoints 0–179 with
    lower ≤ upper; saturation/value 0–255; area ratio 0–1; kernel ≥ 1) and
    raises `ValueError` with a clear message. The dataclass is hashable for
    caching and comparison.
- Scoring constants exported so the Workflow page renders the real numbers:
  - `SCORING_WEIGHTS = {"cream": 0.30, "aspect": 0.25, "fill": 0.20, "circularity": 0.15, "border": 0.10}`
  - `ASPECT_RAMP_START = 0.30` (`aspect_score = max(0, (aspect_ratio - 0.30) / 0.70)`)
  - `FILL_FULL_SCORE = 0.70`
  - `CIRCULARITY_FULL_SCORE = 0.50`
  - `CREAM_CENTER_FRACTION = 0.60`, `CREAM_FULL_SCORE = 0.40`
  - `BORDER_THICKNESS_PX = 3`
  - `ASPECT_PENALTY_THRESHOLD = 0.35`, `ASPECT_PENALTY_FACTOR = 0.30`
  - `CREAM_PENALTY_THRESHOLD = 0.15`, `CREAM_PENALTY_FACTOR = 0.20`
  - `SCATTERED_BLOB_RATIO = 0.30`, `SCATTERED_PENALTY_FACTOR = 0.80`
  - These constants reproduce the current detector math exactly; no derived
    limits are added.
- `PARAMETER_INFO`: ordered metadata for the 8 `DetectorConfig` fields (key,
  label, default, min/max/step or range, description, whether advanced) used by
  the sidebar widgets and the Workflow "current settings" table.
- Dataset discovery:
  - `discover_images(folder: Path) -> list[Path]`: files with supported
    extensions (case-insensitive), naturally sorted (numeric runs compared as
    integers so `ref_2` precedes `ref_10`), missing directory returns `[]`.
  - `dataset_paths() -> dict[str, list[Path]]` for `reference` and `inference`.
  - Relative display name helper `relative_name(path) -> str` producing
    `"reference/ref_1.jpg"` / `"inference/inf_1.jpg"`, and
    `resolve_dataset_name(name) -> Path` for the handoff.

### 5.2 Imaging (`snorlax/imaging.py`)

- `decode_image_bytes(data: bytes) -> np.ndarray | None`: Pillow decode,
  `ImageOps.exif_transpose`, convert to RGB, return RGB ndarray; on any
  decode/OS error return `None` (callers show an error).
- `load_image_bgr(path) -> np.ndarray | None`: `cv2.imread` wrapper returning BGR
  ndarray or `None`; used by CLI/evaluation/dataset previews.
- `rgb_to_bgr(image)` / `bgr_to_rgb(image)` helpers (single conversion points;
  avoids scattered `cv2.cvtColor` calls).
- `resize_for_display(image, max_dim=1280) -> np.ndarray`: preserves aspect
  ratio, never upscales, returns the image unchanged when already within bounds.
- `mask_to_rgb(mask) -> np.ndarray`: grayscale mask to 3-channel RGB for
  `st.image` display.

### 5.3 Detector (`snorlax/detector.py`)

- `ScoreBreakdown` frozen dataclass:
  - `total: float` (final confidence after penalties, clamped 0–1)
  - `base_score: float` (weighted sum before penalties)
  - `components: dict[str, float]` (cream, aspect, fill, circularity, border —
    each 0–1)
  - `weights: dict[str, float]`
  - `metrics: dict[str, float]` (area_ratio, aspect_ratio, fill_ratio,
    circularity, cream_ratio, border_score, blue_ratio)
  - `penalties: tuple[str, ...]` (applied penalty labels, e.g.
    `"aspect ×0.3"`, `"cream ×0.2"`, `"scattered ×0.8"`)
- `DetectionResult` dataclass:
  - `detected: bool`, `confidence: float`, `message: str`
  - `breakdown: ScoreBreakdown | None` (`None` when there is no qualifying blob)
  - `bbox: tuple[int, int, int, int] | None`
  - `blue_mask: np.ndarray` (uint8 single-channel), `cream_mask: np.ndarray`
  - `annotated_frame: np.ndarray` (BGR)
  - `elapsed_ms: float`
- `SnorlaxDetector(config: DetectorConfig | None = None)`:
  - Immutable; holds only the frozen config and a prebuilt morphology kernel.
  - `analyze(frame_bgr: np.ndarray) -> DetectionResult`: **single pass** — HSV
    conversion, blue/cream masks, morphology/dilation, contour finding, score each
    blob once, scattered-blue penalty, pick best blob, compute detection vs
    `config.min_confidence`, annotate, time with `perf_counter`.
  - Messages preserved: no contours → `"No blue regions found"`; detected →
    `f"Snorlax Detected (confidence: {confidence:.1%})"`; otherwise
    `f"No Snorlax (best score: {best_score:.1%})"`.
  - `analyze_path(path) -> DetectionResult | None` (`None` when unreadable, so
    batch callers can skip and report).
  - No printing, no reference-directory validation, no unused parameters,
    `contour` not stored in metrics, scattered-blue guard written clearly with
    named constants.
- `annotate_frame(frame_bgr, result, footer: str | None = None) -> np.ndarray`:
  draws the bounding box when a best blob exists (green when detected, red
  otherwise), score label at the box, a top status bar with
  `SNORLAX DETECTED · 62.3%` / `NO SNORLAX · BEST 12.4%`, and an optional footer
  line (used by the CLI for FPS). Returns the annotated BGR copy. The same
  function fills `DetectionResult.annotated_frame` so web and CLI overlays are
  consistent.

### 5.4 Evaluation (`snorlax/evaluation.py`)

- Frozen dataclasses:
  - `ImageEvaluation`: `name` (display name), `path`, `detected`, `confidence`,
    `message`, `breakdown`, `elapsed_ms`.
  - `EvaluationSummary`: `folder` (`"reference"`/`"inference"`), `config`,
    `rows: tuple[ImageEvaluation, ...]`, `skipped: tuple[str, ...]`,
    `elapsed_ms`; properties `total`, `detected_count`, `mean_confidence`,
    `min_confidence` (None when no rows).
- `evaluate_folder(folder_key: str, config: DetectorConfig) -> EvaluationSummary`:
  discovers images, analyzes each with `SnorlaxDetector(config)`, skips
  unreadable files into `skipped`, never prints. Pure and deterministic.

### 5.5 Runtime cache (`snorlax/runtime.py`)

- `@st.cache_data(ttl="10m", max_entries=16, show_spinner=False)`
  `cached_evaluate_folder(folder_key: str, config: DetectorConfig) -> EvaluationSummary`
  delegating to `evaluation.evaluate_folder`. Bounded so cache does not grow
  unbounded; keyed by folder and frozen config.

### 5.6 CLI and tuner

- `main.py` preserves flags: `--image/-i`, `--reference-dir/-r` (default
  `data/reference`), `--use-reference`, `--min-confidence` (default 0.30),
  `--camera/-c`, `--camera-index` (default 0), `--frame-skip` (default 2).
  - Uses `DetectorConfig`, `SnorlaxDetector`, `evaluate_folder`/`discover_images`,
    and `CameraDetector`.
  - `--image`: prints the evaluation message; exit 0 if detected, 1 if not
    detected or unreadable (preserves existing contract).
  - `--use-reference`: analyzes every supported image in the reference dir via
    `evaluate_folder`; prints each result and
    `Summary: detected/total images detected as Snorlax`; exit 0, or 1 with a
    clear stderr message when no images exist.
  - `--camera`: starts `CameraDetector(detector, camera_index, frame_skip)`.
  - No arguments: analyzes the first reference image (or exits 1 with a clear
    message if none).
  - Detector construction never needs `reference_dir`; directory validation
    happens where a directory is actually used. Invalid config values are
    reported cleanly rather than via a bare broad exception.
- `snorlax/camera.py` — `CameraDetector`:
  - Public API uses `SnorlaxDetector.analyze`; no private `_detect_frame`.
  - Opens `cv2.VideoCapture(camera_index)`, lists available cameras on failure
    (indices 0–4) and exits with status 1 as before.
  - Loop: read frame → mirror horizontally **first** → analyze every Nth frame
    with a dedicated frame index (`frame_index % frame_skip == 0`; detection
    result reused on skipped frames) → annotate with optional footer
    `FPS: {fps:.1f}` → show window. FPS uses separate `fps_frames` counter and
    `last_time` (no reset conflicts).
  - Keys: `q` quits; `s` saves the annotated display frame as
    `screenshot_YYYYmmdd_HHMMSS.jpg` in the current directory.
  - Cleanup in `finally` (release capture, destroy windows). No unused
    `display_scale`.
- `tune.py`:
  - Imports defaults from `DetectorConfig` for initial/reset trackbar values
    (H lower/upper, S min, V min) so the tuner matches the detector.
  - Removes unused `sys`; behavior (trackbars, mask preview, `q`/`r` keys)
    preserved; final printed values label the corresponding `DetectorConfig`
    fields.

## 6. UI shell and theme

### 6.1 Composition root (`streamlit_app.py`)

- `st.set_page_config(page_title="Snorlax Recognition", page_icon=":material/pets:", layout="wide")`.
- `session.init_session_state()`; build current `DetectorConfig` and dataset
  counts.
- **Sidebar** (global detector settings + app info):
  - Caption: `"HSV + blob shape · runs locally"`.
  - Always-visible
    `st.slider("Confidence threshold", min_value=0.05, max_value=0.95, step=0.05, key=session.MIN_CONFIDENCE)`
    with help text.
  - `st.popover("Advanced settings", icon=":material/tune:", width="stretch")`:
    - blue hue range (`st.slider` with a tuple value, 0–179),
    - blue saturation min and value min sliders (0–255),
    - cream saturation max (0–255) and cream value min (0–255),
    - minimum blob area ratio slider (0.005–0.15, step 0.005),
    - morphology kernel size slider (1–15, step 2),
    - caption about calibrating with `uv run python tune.py`,
    - `st.button("Reset settings", icon=":material/restart_alt:", type="tertiary", width="stretch")`
      calling `session.reset_settings()` then `st.rerun()` with a toast.
  - App info: dataset counts caption (`"25 reference · 2 inference images"`),
    `st.page_link("app_pages/workflow.py", label="How detection works", icon=":material/schema:")`.
- **Header**: `st.title("Snorlax Recognition")`, caption
  `"Detect Snorlax plush toys in images and live webcam video with HSV color + blob shape analysis."`,
  and status badges in a horizontal container: threshold badge
  (`Threshold 0.30`), dataset badge (`25 reference · 2 inference`), config state
  badge (`Default HSV` green when the current config equals defaults, else
  `Custom HSV` orange).
- **Navigation**: `st.navigation` with `position="top"` and four pages:
  `Detect` (`:material/search:`), `Live camera` (`:material/photo_camera:`),
  `Dataset` (`:material/photo_library:`), `Workflow` (`:material/schema:`).
  The entrypoint owns the page title; page modules do not repeat `st.title`.

### 6.2 Theme (`.streamlit/config.toml`, native only)

Snorlax palette: deep blue body + warm cream belly; light and dark variants both
defined so users can switch modes. No CSS or HTML styling anywhere.

- Shared `[theme]`: `baseRadius = "10px"`, `buttonRadius = "10px"`,
  `showWidgetBorder = true`, `showSidebarBorder = true`,
  `linkUnderline = false`, `baseFontSize = 15`,
  `headingFontSizes = ["38px", "28px", "22px", "18px", "16px", "14px"]`,
  `headingFontWeights = [600, 600, 600, 600, 500, 500]`,
  `font = "'Inter':https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap"`,
  `headingFont = "'Plus Jakarta Sans':https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700&display=swap"`,
  `codeFont = "'JetBrains Mono':https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500&display=swap"`,
  `chartCategoricalColors = ["#1E40AF", "#B45309", "#15803D", "#6D28D9", "#B91C1C", "#0891B2", "#57534E"]`.
- `[theme.light]`: `primaryColor = "#1E40AF"`,
  `backgroundColor = "#FBF9F5"`, `secondaryBackgroundColor = "#F2EEE5"`,
  `textColor = "#172033"`, `linkColor = "#1E40AF"`,
  `borderColor = "#DDD5C6"`, `dataframeBorderColor = "#DDD5C6"`,
  `dataframeHeaderBackgroundColor = "#F2EEE5"`,
  `greenColor = "#15803D"`, `redColor = "#B91C1C"`,
  `orangeColor = "#B45309"`, `yellowColor = "#A16207"`,
  `blueColor = "#1D4ED8"`, `violetColor = "#6D28D9"`,
  `grayColor = "#57534E"`.
- `[theme.dark]`: `primaryColor = "#2563EB"`,
  `backgroundColor = "#0B1220"`, `secondaryBackgroundColor = "#141F36"`,
  `textColor = "#E7ECF6"`, `linkColor = "#7DB0FF"`,
  `borderColor = "#253552"`, `dataframeBorderColor = "#253552"`,
  `dataframeHeaderBackgroundColor = "#141F36"`,
  `greenColor = "#4ADE80"`, `redColor = "#F87171"`,
  `orangeColor = "#FBBF24"`, `yellowColor = "#FACC15"`,
  `blueColor = "#60A5FA"`, `violetColor = "#A78BFA"`,
  `grayColor = "#A8A29E"`.
- `[theme.light.sidebar]` / `[theme.dark.sidebar]`: light
  `#F2EEE5`/`#E9E3D6`/border `#DDD5C6`/text `#172033`; dark
  `#0E1729`/`#17243C`/border `#22314D`/text `#E7ECF6`.
- `[server] maxUploadSize = 50`; `[browser] gatherUsageStats = false`.

## 7. Pages

All pages call `session.init_state(st.session_state)` (so they also work in
AppTest harnesses), read settings through `session.current_config()`, and render
with native widgets (segmented control, pills/selectbox, badges, bordered
containers, expanders, metrics, dataframes with column config, `st.status`,
`st.mermaid_chart`). Labels use sentence case, Material icons.

### 7.1 Detect (`app_pages/detect.py` → `snorlax.views.detect.render()`)

Two-column layout (`st.columns([5, 6])`).

- **Input card** (`st.container(border=True)`):
  - `st.segmented_control("Image source", ["Upload image", "Camera snapshot", "Dataset image"], key=session.DETECT_SOURCE, required=True)`
    — only the active source renders.
  - *Upload image*: `st.file_uploader("Upload a Snorlax image", type=["jpg","jpeg","png","webp","bmp"])`;
    decoded via `imaging.decode_image_bytes` (EXIF orientation applied); preview
    shown with dimensions caption.
  - *Camera snapshot*: `st.camera_input("Take a snapshot")` (single frame), plus
    caption directing continuous detection to the Live camera page.
  - *Dataset image*: `st.selectbox("Choose a dataset image", options from
    reference + inference, naturally sorted, format_func showing relative names)`
    with preview.
  - Primary `Detect Snorlax` button (`type="primary"`, `icon=":material/search:"`,
    `width="stretch"`).
  - On click: no input → `st.warning("Upload an image, take a snapshot, or pick a
    dataset image first.")`; decode failure → `st.error("Could not read this
    image. Try a JPG, PNG, WebP, or BMP file.")`; otherwise analyze the full-res
    BGR array with `SnorlaxDetector(config).analyze(...)` and store a display
    payload in `session.LAST_RESULT`.
  - Display payload contains: source label (filename), `config` (for staleness),
    `detected`, `confidence`, `message`, `breakdown`, `elapsed_ms`,
    display-resized `annotated_rgb`, display-resized `blue_mask`, `cream_mask`.
- **Result card** (`st.container(border=True)`):
  - No stored result: calm empty state caption:
    "Upload an image, take a camera snapshot, or pick a dataset image, then select
    **Detect Snorlax**."
  - Stored result:
    - Annotated image (`st.image(..., width="stretch")`) with caption
      `"{source} · analyzed in {elapsed_ms:.0f} ms"`.
    - Horizontal badge row: `Detected` (green, `:material/check_circle:`) or
      `Not detected` (red, `:material/cancel:`); `Confidence {x:.1%}`
      (`:material/target:`, blue); `Threshold {t:.0%}` (gray).
    - If `payload.config != current_config()`: caption
      "Settings changed since this result — run detection again to update."
    - `st.expander("Score breakdown", icon=":material/analytics:")`: dataframe
      from `ui.score_rows(breakdown)` with columns Component, Weight, Score
      (ProgressColumn 0–1), Weighted, Detail; caption listing applied penalties
      (or "No penalties applied"); caption "No qualifying blue blob found."
      when `breakdown` is `None`.
    - `st.expander("Debug masks", icon=":material/layers:")`: two columns with
      blue mask and cream mask images and captions.

### 7.2 Live camera (`app_pages/live.py` → `snorlax.views.live.render()`)

- Page content: subheader `"Live camera"`, instructions caption ("Select
  **Start** below, allow camera access, and detection runs on every frame with a
  bounding box, status bar, and confidence drawn on the video. Mirroring is on
  for a natural selfie-style view. Stop the stream when done."), caption
  "Camera access requires localhost or HTTPS.", and the streamer.
- `session.get_live_holder() -> LiveSettings` stored in
  `st.session_state[session.LIVE_SETTINGS]`; `holder.update(session.current_config())`
  runs on every rerun before the streamer.
- Stable callback per session: stored in `st.session_state[session.LIVE_CALLBACK]`,
  created once via `make_video_callback(holder)` so `streamlit-webrtc` sees the
  same callback identity across reruns; the holder carries updated settings.
- `make_video_callback(holder)` (module-level factory in `views/live.py`, no
  `st.*` calls inside):
  - Reads `config = holder.snapshot()`; caches a `SnorlaxDetector` keyed by
    config (`!=` comparison on frozen dataclass) so the detector is rebuilt only
    when settings change.
  - `frame.to_ndarray(format="bgr24")` → mirror with `cv2.flip(image, 1)` →
    `detector.analyze(image)` → `av.VideoFrame.from_ndarray(result.annotated_frame, format="bgr24")`.
  - On any exception: log (`logging.getLogger(__name__).exception`) and return the
    original frame so the stream keeps running.
- Streamer call:
  `webrtc_streamer(key="snorlax-live", video_frame_callback=callback, media_stream_constraints={"video": True, "audio": False}, async_processing=True)`
  imported at module level from `streamlit_webrtc` (tests monkeypatch
  `snorlax.views.live.webrtc_streamer`).
- Fallback caption: "Prefer a desktop window? Run `uv run python main.py --camera`."

### 7.3 Dataset (`app_pages/dataset.py` → `snorlax.views.dataset.render()`)

- Header: `st.subheader("Dataset")` + caption explaining that reference and
  inference images live under `data/` and are evaluated with the current
  detector settings.
- Metrics row (4 columns): `Reference images`, `Inference images`,
  `Threshold` (current), `Last evaluation` (`25/25 detected` / `Not run`, from
  stored `EvaluationSummary`).
- **Batch evaluation**:
  - `st.segmented_control("Folder", ["Reference", "Inference"], key=session.BATCH_FOLDER, required=True)`
    mapping to `"reference"`/`"inference"`.
  - Primary `Run evaluation` button (`:material/play_arrow:`): calls
    `runtime.cached_evaluate_folder(folder_key, current_config())`, stores the
    summary in `session.BATCH_RESULT`; missing/empty folder → `st.warning`
    instead.
  - If a stored result exists for the selected folder and its `config !=
    current_config()`, show a warning badge/caption: "Settings changed since this
    run — run evaluation again to update."
- **Results view** for the stored summary matching the selected folder (if no
  stored result matches the selected folder, show the caption "No evaluation yet
  for this folder."):
  - Summary line/badges: `X/Y detected` (green if all detected, orange
    otherwise), `Mean confidence`, `Min confidence`, `Elapsed`.
  - `skipped` files listed in a caption when present.
  - Dataframe (hide_index, width stretch, column config): Image, Detected,
    Confidence (progress column 0–1 formatted as number/percent), Aspect, Fill,
    Circularity, Cream, Border, Area, Analysis ms. Numeric ratios formatted to
    3 decimals; missing breakdown values are stored as `None` and render as blank cells.
- **Inspect handoff**:
  - `st.selectbox("Inspect an image", result image names, key=session.DATASET_SELECTION)`
    and `Open in Detect` button (`:material/arrow_forward:`): sets
    `DETECT_SOURCE = "Dataset image"`, `DATASET_SELECTION = <name>`, then
    `st.switch_page("app_pages/detect.py")` (with a graceful caption fallback if
    page switching is unavailable outside navigation context).
- Empty/missing folder: metrics zero, caption "No images found in this folder.",
  run button disabled.

### 7.4 Workflow (`app_pages/workflow.py` → `snorlax.views.workflow.render()`)

- `st.subheader("How detection works")`; plain-language explanation of HSV color
  thresholding + blob-centric scoring and why blob-centric avoids frame-wide
  false positives (blue shirt + white wall example).
- `st.mermaid_chart(PIPELINE_MERMAID, width="stretch")` showing the real
  pipeline: input image → HSV conversion → blue mask (morph open/close) + cream
  mask → dilate blue mask → find contours → area gate → per-blob scoring (cream
  center, aspect, fill, circularity, blue border) → weighted sum + penalties →
  best blob vs threshold → annotated result. Caption noting masks and score
  breakdown are inspectable on Detect.
- Pipeline step catalog dataframe (Step, Purpose, Detail).
- **Scoring model**: dataframe rendered from `SCORING_WEIGHTS` and caps
  (Component, Weight, Full score at, What it checks) + bullet list of penalties
  from the constants (`aspect < 0.35 → ×0.3`, `cream < 0.15 → ×0.2`,
  scattered-blue ratio `< 0.30 → ×0.8`).
- **Current detector settings**: dataframe comparing current session config
  against defaults (Parameter, Current, Default, Description) built from
  `PARAMETER_INFO` and `session.current_config()`.
- **Confidence guide**: table (≥ 60% strong/close well-lit, 50–60% normal
  distance/angle, default threshold boundary 30%, 10–30% blue object but wrong
  shape, < 10% little/no blue; notes that the threshold is configurable).
- **Limitations** list (other blue round objects, per-webcam calibration with
  `uv run python tune.py`, extreme lighting, occlusion, multiple plush toys only
  best blob reported, non-blue Snorlax variants, remote WebRTC needs HTTPS and
  usually TURN).
- Page links to Detect and Live camera (`st.page_link` in horizontal container),
  and a source caption (`snorlax/detector.py`, `snorlax/config.py`,
  `snorlax/camera.py`).

## 8. Session state and live settings bridge

`snorlax/session.py`:

- Keys: `MIN_CONFIDENCE`, `BLUE_HUE_RANGE`, `BLUE_SAT_MIN`, `BLUE_VAL_MIN`,
  `CREAM_SAT_MAX`, `CREAM_VAL_MIN`, `MIN_BLOB_AREA_RATIO`, `MORPH_KERNEL_SIZE`,
  `DETECT_SOURCE`, `DATASET_SELECTION`, `LAST_RESULT`, `BATCH_FOLDER`,
  `BATCH_RESULT`, `LIVE_SETTINGS`, `LIVE_CALLBACK`.
- `DEFAULT_STATE` derived from `DetectorConfig` defaults; source default
  `"Upload image"`; selection default first reference image after dataset
  discovery (or `None` when no images); batch folder default `"Reference"`.
- `init_state(state: MutableMapping)` applies defaults via `setdefault` (pure,
  testable); `init_session_state()` wraps `st.session_state`.
- `current_config() -> DetectorConfig` builds the frozen config from session
  values (clamping/validating through `DetectorConfig`; hue tuple normalized
  lower ≤ upper).
- `is_default_config(config) -> bool`; `reset_settings()` restores the 8
  detector keys to defaults without touching dataset selection or results.
- `set_dataset_selection(name: str)` sets `DATASET_SELECTION` and
  `DETECT_SOURCE = "Dataset image"`.
- `LiveSettings`: small thread-safe holder (`threading.Lock`) with
  `update(config)` / `snapshot() -> DetectorConfig`; `get_live_holder()` creates
  and stores it in session state once.

## 9. Shared UI helpers (`snorlax/ui.py`)

- `render_header_badges(config, counts)`; `status_badge(detected)`;
  `config_state_badges(config)` helpers.
- `score_rows(breakdown) -> list[dict]`: pure function producing Component,
  Weight, Score, Weighted, Detail rows (used by Detect page and tests).
- `render_score_breakdown(breakdown)`: dataframe with ProgressColumn for Score
  and NumberColumns for Weight/Weighted + penalties caption.
- `render_masks(blue_mask, cream_mask)`: two-column mask display via
  `imaging.mask_to_rgb`.
- `format_confidence(value)`, `format_elapsed_ms(ms)`, `format_delta(margin)`.
- `scoring_table_rows()` and `penalty_lines()` for the Workflow page built from
  `config.py` constants.
- All helpers avoid widget creation where practical so they are unit-testable.

## 10. Error handling and edge cases

- Upload with no file → warning on Detect; corrupt/unreadable upload → clear
  error, no traceback.
- Dataset image selection missing from disk (handoff to deleted file) → Detect
  warns and clears the selection rather than crashing.
- Empty/missing dataset directory → zero counts, empty-state captions, disabled
  run button; CLI `--use-reference` exits 1 with a stderr message.
- Unreadable batch image → skipped and listed; evaluation still returns.
- Live callback exceptions → logged, original frame returned; stream stays alive.
- Config validation errors surface as clear messages.
- Reset settings → defaults restored, toast; stored results remain but show the
  "settings changed" stale caption.
- No empty `except` blocks; no `print()` in library modules (`snorlax/*`),
  printing only in CLI/tuner entry points; `logging` for live callback failures.

## 11. Dead code cleanup and legacy removal

- Delete `app.py`, `src/` (`__init__.py`, `detector.py`, `camera.py`),
  `requirements.txt`, and `tests/test_detector.py` (old unittest file).
- Remove unused imports/parameters listed in Section 1: `Path`/`PIL.Image`
  (Gradio app.py), `sys` (tune.py), `hsv` param, `contour` in metrics,
  `reference_dir` detector coupling, `detect_batch` printing, `display_scale`.
- Keep `other/` and `error/` untouched (gitignored local archives); keep
  `data/`, `assets/`, `.agents/`, `reference_revamp_3/`, `.env.axiom` untouched.
- README rewritten for Streamlit/Community Cloud; HF Spaces YAML frontmatter and
  Gradio/GitHub-Actions references removed.

## 12. Dependencies and project configuration

- Add runtime dependency via `uv add streamlit-webrtc` (≥0.79.1; verified dry-run
  resolves 13 new packages including `aiortc 1.17.2`, `av 19.1.0`,
  `aioice 0.15.1`, `cryptography 51.0.1` on Python 3.14/Windows).
- Keep existing runtime deps: `streamlit>=1.68.0`, `opencv-python>=4.13.0.92`,
  `numpy>=2.4.5`, `pillow>=12.2.0` (Pillow used for image decode/EXIF).
- Add dev dependency group via `uv add --dev pytest ruff`.
- `pyproject.toml`: update description; add
  `[tool.pytest.ini_options] pythonpath = ["."]`, `testpaths = ["tests"]`;
  add `[tool.ruff] line-length = 100`, `target-version = "py314"`,
  `extend-exclude = [".agents", "reference_revamp_3"]`; lint
  `select = ["E4", "E7", "E9", "F", "I"]`.
- `uv.lock` updated by `uv add`.

## 13. Deployment documentation (Streamlit Community Cloud)

- README quick start: `uv sync`, `uv run streamlit run streamlit_app.py`; no API
  keys or secrets; Python 3.14.
- Community Cloud section:
  - Push repo to GitHub, create app with entry point `streamlit_app.py`, select
    Python 3.14; dependencies install from `uv.lock` (no `requirements.txt`).
  - No secrets required; static image detection works anywhere.
  - Live camera: `streamlit-webrtc` requires HTTPS (provided by Cloud) and
    WebRTC media relays; Community Cloud typically requires STUN/TURN (e.g.,
    Cloudflare Realtime TURN or Twilio credentials configured via environment as
    supported by `streamlit-webrtc`). Localhost needs no relay and works out of
    the box.
  - CLI (`main.py`) and tuner (`tune.py`) are local desktop features.
- Remove HF Spaces YAML frontmatter, Gradio references, and the HF sync workflow
  mentions from README.

## 14. Testing and acceptance

### Automated (hermetic — no network, no real webcam)

- `test_config.py`: `DetectorConfig` defaults/validation/hashability, scoring
  constant values, `PARAMETER_INFO` covering every field, natural sort
  (`ref_2` < `ref_10`), extension filtering, missing directory → `[]`,
  `resolve_dataset_name`.
- `test_imaging.py`: decode valid PNG/JPEG bytes, invalid bytes → None, EXIF
  orientation applied, RGB↔BGR round-trip, `resize_for_display` no upscale and
  max dimension bound, `mask_to_rgb` shape.
- `test_detector.py`: synthetic images — blue blob with cream center detected;
  no-blue image not detected; elongated blue rectangle penalized (`aspect`
  penalty present); blue circle without cream penalized (`cream` penalty
  present); threshold boundary flips `detected`; `breakdown` components/weights/
  metrics consistent and total == confidence; masks shapes match; bbox inside
  frame; elapsed ≥ 0; `analyze_path` missing file → None; messages preserved;
  reference dataset regression: all 25 reference images detected at 0.30.
- `test_evaluation.py`: `evaluate_folder` counts, mean/min confidence,
  unreadable file skipped, empty folder, natural ordering.
- `test_camera.py`: `annotate_frame` changes pixels, applies optional footer,
  colors bbox; screenshot filename helper/format; frame-skip/FPS logic helpers
  tested without a physical camera.
- `test_session.py`: `init_state` defaults, `current_config` round-trip,
  `is_default_config`, `reset_settings`, `set_dataset_selection`,
  `LiveSettings.update/snapshot`.
- `test_ui.py`: `score_rows` math/rows, `format_*`, `scoring_table_rows`,
  `penalty_lines`.
- `test_live.py`: `make_video_callback` with a holder + real `av.VideoFrame`
  (synthetic 480×640 frame) returns an `av.VideoFrame`; mirrored and annotated;
  config change rebuilds detector; exception path (patched detector raising)
  returns original frame and logs.
- `test_cli.py`: in-process `main()` — `--image` detected (exit 0) and unreadable
  (exit 1), `--use-reference` summary on temp folder, empty folder exit 1,
  `--camera` delegates to patched `CameraDetector`.
- `test_app_smoke.py` (Streamlit `AppTest`, running the real
  `streamlit_app.py`; pages reached via `app.switch_page(...)`, module-level
  dependencies such as `webrtc_streamer` or dataset discovery patched via
  `monkeypatch` before `run()`, session state seeded via `app.session_state`
  before `run()`):
  - entrypoint boots without exception and renders title + navigation;
  - Detect page with dataset source seeded runs detection on a reference image,
    shows result badges/breakdown/masks; stale caption after config change;
    no-input warning when clicking Detect with empty selection;
  - Live page renders with monkeypatched `snorlax.views.live.webrtc_streamer`,
    asserting key, callback callable, media constraints (`audio: False`), and
    `async_processing=True`;
  - Dataset page renders inventory metrics; `Run evaluation` on Inference (2
    images) shows table + summary; changing settings shows stale warning;
    `Open in Detect` sets selection/source; missing-folder empty state;
  - Workflow page renders pipeline subheaders, scoring table, settings table;
  - Settings reset restores defaults.
- Gates: `uv run pytest` green, `uv run ruff check .` clean; app launched
  headlessly (`streamlit run streamlit_app.py --server.headless true`) and
  health/boot checked for exceptions.

### Manual/live (owner)

- Open the app in a browser: verify theme in light/dark, Detect with upload,
  camera snapshot, dataset image, Live camera with real webcam (Start/Stop,
  threshold change mid-stream), Dataset evaluation + handoff, Workflow page.
- Run `uv run python main.py --image data/inference/inf_1.jpg`,
  `uv run python main.py --use-reference`, `uv run python main.py --camera`, and
  `uv run python tune.py` locally.

## 15. Risks and tradeoffs

- **WebRTC dependency footprint:** `streamlit-webrtc` adds 13 packages
  (aiortc/av/cryptography). Accepted to keep in-browser live camera; verified
  resolution on Python 3.14/Windows. Callback runs off the Streamlit main thread
  — no `st.*` calls inside, stable callback identity per session, thread-safe
  settings holder.
- **Community Cloud WebRTC:** live streaming may require TURN on Cloud; documented
  explicitly. Static image features work without it.
- **Display downscaling:** UI renders display copies ≤1280 px for fast browser
  transfer while analysis remains full resolution; annotated/mask payloads are
  display-resized in session state (memory bounded per session).
- **Behavior preservation:** detection math is unchanged; regression test locks
  in 25/25 reference detection at 0.30.
- **AppTest limits:** browser WebRTC/webcam cannot be exercised in AppTest;
  callback logic is tested with real `av.VideoFrame` objects and page wiring with
  a mocked streamer; final live webcam check is a manual owner step.
- **Legacy archives:** `other/` and `error/` remain untouched and gitignored; the
  old Gradio/HF Spaces deployment is retired, not migrated.
- **Commits:** per AGENTS.md, the owner commits; agent leaves changes uncommitted.

## 16. Implementation order

1. Dependencies and project config (`uv add streamlit-webrtc`, dev pytest/ruff,
   pyproject pytest/ruff settings).
2. Core package: `config.py`, `imaging.py`, `detector.py`, `evaluation.py`,
   `runtime.py`, `camera.py`, `session.py`.
3. Refactor `main.py` and `tune.py` onto the core.
4. UI: `ui.py`, `views/*`, `app_pages/*`, `streamlit_app.py`,
   `.streamlit/config.toml`.
5. Test suite (unit + live callback + CLI + AppTest) and ruff fixes.
6. Remove legacy files; rewrite README; deployment docs.
7. Run gates, headless app smoke, verify preserved detection baseline; report
   manual live checks for the owner.

The detailed step-by-step implementation plan is produced by the
`writing-plans` skill after this spec is approved.
