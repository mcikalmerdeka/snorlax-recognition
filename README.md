# Snorlax Recognition

A computer-vision app that detects Snorlax plush toys in images and live webcam
video using **HSV color + blob shape analysis**. It ships as a native **Streamlit**
application with four pages plus a CLI, a local OpenCV webcam viewer, and an HSV
calibration tuner.

## Features

- **Detect** — upload an image, take a camera snapshot, or pick a packaged dataset
  image. See the annotated result, confidence vs threshold, per-component score
  breakdown, and debug masks.
- **Live camera** — real-time detection in the browser via WebRTC
  (`streamlit-webrtc`) with bounding box, status bar, and confidence drawn on
  every frame. Sidebar threshold changes apply live.
- **Dataset** — reference (25 images) and inference (2 images) inventory, cached
  batch evaluation, stale-settings detection, and an "Open in Detect" handoff.
- **Workflow** — pipeline diagram, step catalog, scoring model with real
  constants, current detector settings table, confidence guide, and limitations.
- **Native light/dark theme** — Snorlax blue + cream palette configured through
  `.streamlit/config.toml`; no custom CSS.
- **CLI + tuner** — `main.py` for single images, reference batches, and a local
  OpenCV camera window; `tune.py` for calibrating HSV ranges.
- **No API keys or network calls** — detection is local and deterministic.

## How it works

The detector uses a **blob-centric HSV** approach that scores each blue object
individually instead of summing pixels across the whole frame. A blue shirt next
to a white wall would fool a frame-wide count; blob scoring requires the blue to
form one round, filled shape with cream in the center.

```mermaid
flowchart TD
    INPUT[Input image] --> HSV[Convert BGR to HSV]
    HSV --> MASKS[Threshold blue body and cream belly]
    MASKS --> DILATE[Dilate the blue mask]
    DILATE --> CONTOURS[Find connected blue blobs]
    CONTOURS --> GATE[Skip blobs below minimum area]
    GATE --> SCORE[Score each blob]
    SCORE --> PENALTY[Apply hard-constraint penalties]
    PENALTY --> DECIDE{Best score >= threshold?}
    DECIDE -->|Yes| DETECTED[Annotate: Snorlax detected]
    DECIDE -->|No| NOTDETECTED[Annotate: No Snorlax]
```

Each blob is scored on five components:

| Component | Weight | Full score at | What it checks |
| --- | --- | --- | --- |
| Cream center | 0.30 | cream ratio ≥ 0.40 (central 60%) | Cream belly inside the blob center |
| Aspect ratio | 0.25 | roundness 1.0 (ramps from 0.30) | Round or squarish blob, not elongated |
| Fill ratio | 0.20 | fill ratio ≥ 0.70 | Solid filled shape |
| Circularity | 0.15 | circularity ≥ 0.50 | Round contour |
| Blue border | 0.10 | blue border ratio | Blue surrounds the cream center |

Hard constraints: aspect ratio < 0.35 → score ×0.3; cream ratio < 0.15 → score
×0.2; scattered blue (blob/blue ratio < 0.30) → score ×0.8. The best blob's final
score (clamped to 0–1) is the confidence; detection triggers when the score is at
least the confidence threshold (default **0.30**).

## Quick start

Requires **Python 3.14** and `uv`.

```bash
uv sync
uv run streamlit run streamlit_app.py
```

Open `http://localhost:8501`. No `.env` or secrets are needed.

## Pages

| Page | What you can do |
| --- | --- |
| **Detect** | Choose Upload image, Camera snapshot, or Dataset image, preview it, and select **Detect Snorlax**. Result shows the annotated image, status and confidence badges, margin over threshold, score breakdown table, and blue/cream debug masks. Settings changed since the result show a stale caption. |
| **Live camera** | Select **Start**, allow camera access, and run detection on every frame. The preview is mirrored like a selfie camera. Adjust confidence and HSV settings in the sidebar while streaming. |
| **Dataset** | View reference/inference counts and run a cached evaluation with the current settings. Results table shows detection, confidence, component ratios, and per-image time. Select an image and choose **Open in Detect**. |
| **Workflow** | Read the pipeline explanation, Mermaid diagram, step catalog, live scoring model, current-vs-default settings table, confidence guide, and limitations. |

The sidebar holds the global detector settings: confidence threshold, plus
advanced HSV ranges, cream thresholds, minimum blob area, and morphology kernel
size in a popover. **Reset settings** restores defaults.

## CLI

```bash
# Analyze one image (exit 0 detected, 1 not detected/unreadable)
uv run python main.py --image data/inference/inf_1.jpg

# Evaluate all reference images
uv run python main.py --use-reference

# Choose another folder or threshold
uv run python main.py --use-reference --reference-dir data/reference --min-confidence 0.25

# Local OpenCV webcam window (press q to quit, s for screenshot)
uv run python main.py --camera

# External camera, process every 3rd frame
uv run python main.py --camera --camera-index 1 --frame-skip 3
```

Exit codes: `0` success/detected, `1` not detected, unreadable image, or empty
reference folder, `2` invalid configuration (for example
`--min-confidence 1.5`).

### HSV tuner

Webcam white balance and lighting vary, so calibrate the blue range when needed:

```bash
uv run python tune.py
```

The window shows the original feed next to the blue mask. Adjust the trackbars
until the mask is a solid blob on Snorlax, note the values (press `r` to reset
to the detector defaults, `q` to print the final values), then enter them in the
sidebar's **Advanced settings** popover.

## Testing and linting

```bash
uv run pytest -q
uv run ruff check .
```

The suite is hermetic: synthetic images exercise the detector, evaluation,
camera loop, CLI, tuner defaults, session helpers, live callback (with real
`av.VideoFrame` objects), and Streamlit AppTest smoke flows for all pages. No
network calls, real webcam, or WebRTC session are required. A regression test
confirms all 25 reference images are still detected at the default threshold.

## Project structure

```text
streamlit_app.py             # composition root: page config, sidebar, header, st.navigation
app_pages/
  detect.py                  # thin page entrypoints -> snorlax.views.<name>.render()
  live.py
  dataset.py
  workflow.py
snorlax/
  config.py                  # paths, DetectorConfig, scoring constants, parameter metadata
  imaging.py                 # decode (PIL + EXIF), RGB/BGR helpers, display resize, masks
  detector.py                # ScoreBreakdown, DetectionResult, SnorlaxDetector, annotate_frame
  evaluation.py              # ImageEvaluation, EvaluationSummary, folder evaluation
  runtime.py                 # @st.cache_data wrapper for folder evaluation
  camera.py                  # local OpenCV webcam loop (CLI only)
  session.py                 # session keys/defaults, config mapping, LiveSettings holder
  ui.py                      # badges, score breakdown, masks, formatting helpers
  views/                     # Detect, Live camera, Dataset, Workflow page renderers
main.py                      # CLI entry point
tune.py                      # HSV trackbar tuner
data/reference/              # 25 reference images
data/inference/              # 2 inference images
tests/                       # pytest unit + AppTest smoke tests
.streamlit/config.toml       # native Snorlax light/dark theme + server/browser settings
docs/superpowers/            # design spec and implementation plan
```

## Deploying to Streamlit Community Cloud

1. Push the repository to GitHub.
2. At <https://share.streamlit.io>, create an app with entry point
   `streamlit_app.py` and select **Python 3.14**.
3. No secrets are required. Community Cloud installs dependencies from
   `uv.lock` (no `requirements.txt` needed).
4. Deploy or reboot.

Static image detection works anywhere. On Linux deployments such as Community
Cloud, `pyproject.toml` installs `opencv-python-headless` so no system OpenGL
libraries are needed; Windows and macOS keep the GUI-capable `opencv-python` for
the local CLI camera and tuner. The **Live camera** page uses WebRTC:
browser camera access needs HTTPS (Community Cloud provides it) and media
streams usually need STUN/TURN relays on Community Cloud. `streamlit-webrtc`
supports TURN credentials via environment variables — for example Cloudflare
Realtime TURN (`CLOUDFLARE_TURN_KEY_ID`, `CLOUDFLARE_TURN_KEY_API_TOKEN`) or
Twilio credentials — configured in the app's secrets/environment. On localhost
no relay is needed and live camera works out of the box. The CLI and tuner are
local desktop features and are not intended for the hosted app.

## Limitations

- Other blue round objects with cream centers (for example a blue ball) can
  score highly.
- Colour balance varies by webcam and lighting; calibrate with `tune.py`.
- Very dark or washed-out lighting reduces accuracy.
- Heavy occlusion shrinks the blue blob below the minimum area.
- Only the highest-scoring blob is reported; multiple plush toys are not tracked
  separately.
- Non-blue Snorlax variants will not match the blue threshold.
- Results are display-resized to at most 1280 px for fast browser transfer while
  analysis runs at full resolution; detection results last for the browser
  session only and reset on refresh.
- Verification of the live webcam stream is manual (browser camera access
  cannot be exercised by the automated test suite).

## Tech stack

| Component | Library | Role |
| --- | --- | --- |
| Runtime | Python 3.14 | Language |
| Web UI | Streamlit 1.68+ | Pages, native theming, session state, caching |
| Live camera | streamlit-webrtc 0.79+ | WebRTC video frames for real-time detection |
| Computer vision | OpenCV 4.13+ | HSV thresholding, morphology, contours, local camera |
| Numerical | NumPy 2.4+ | Array operations, mask calculations |
| Image I/O | Pillow 12.2+ | Upload decoding, EXIF orientation |
| Package manager | uv | Environment + lockfile |
| Testing / lint | pytest, ruff | Hermetic tests, linting + import sorting |

## Author

Developed by **Muhammad Cikal Merdeka** — Data Analyst / Data Scientist

[Email](mailto:mcikalmerdeka@gmail.com) · [GitHub](https://github.com/mcikalmerdeka) · [LinkedIn](https://www.linkedin.com/in/mcikalmerdeka)
