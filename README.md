---
title: Snorlax Recognition
emoji: 🧸
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: "6.15.2"
python_version: "3.14"
app_file: app.py
pinned: false
---

![Snorlax Recognition](assets/header.png)

# Snorlax Recognition

A computer vision application that detects Snorlax plush toys in images and live webcam feed using **HSV color + blob shape analysis**.

**Live Demo:** [Hugging Face Space](https://huggingface.co/spaces/mcikalmerdeka/snorlax-recognition)

## How It Works

The detector uses a **blob-centric approach** that scores each blue object individually:

1. **Blue mask** — Thresholds HSV color space to find blue regions (Snorlax's body)
2. **Blob analysis** — Finds connected blue blobs and scores each one
3. **Shape checks** — Validates round aspect ratio, solid fill, and circularity
4. **Cream belly verification** — Checks the blob's center for cream/white (Snorlax's face/belly)
5. **Blue border check** — Confirms blue surrounds the cream center
6. **Confidence output** — Combines all signals into a stable 0-100% confidence

This blob-centric approach prevents false positives from scattered blue pixels (e.g., blue shirts, containers) by requiring the blue to form a round, filled shape with cream in the center.

## Setup

This project uses `uv` as the package manager.

```bash
# Install dependencies (creates virtual environment)
uv sync

# Or install without locking
uv pip install -r requirements.txt
```

**Dependencies:** OpenCV, NumPy, Pillow, Gradio (all specified in `pyproject.toml`)

## Usage

### 🌐 Web UI (Gradio)

Launch the interactive web interface for image upload and webcam detection:

```bash
uv run python app.py
```

Then open the local URL (typically `http://127.0.0.1:7860`).

**Web UI Features:**

| Tab | What you can do |
|---|---|
| **📸 Image Upload** | Drag & drop an image, snap a photo with your webcam, or pick an example image. Click *Detect Snorlax* to run inference. Toggle *Debug Visualisations* to see the blue mask and cream mask. |
| **📹 Live Camera Stream** | Click the camera icon to start your webcam. Detection runs **automatically on every frame** in real time. Adjust the confidence slider at any time — changes apply to the next frame instantly. The stream stops after 60 seconds (re-click the camera icon to restart). |

### 🖥️ CLI (Command Line)

#### Detect Snorlax in a single image

```bash
uv run python main.py --image data/inference/inf_1.jpg
```

### Test detection on all reference images

```bash
uv run python main.py --use-reference
```

### Live camera detection

```bash
# Default webcam
uv run python main.py --camera

# External USB camera
uv run python main.py --camera --camera-index 1

# Adjust sensitivity (lower = more sensitive)
uv run python main.py --camera --min-confidence 0.25
```

**Camera controls:**
- Press `q` to quit
- Press `s` to save a screenshot

### Tune HSV parameters for your webcam

If detection is too strict or too loose for your specific webcam and lighting, use the tuner to find the optimal blue range:

```bash
uv run python tune.py
```

This opens a window with sliders for hue/saturation/value. Adjust them while pointing your webcam at Snorlax until the blue mask on the right shows a solid white blob. Note the final values and update `src/detector.py` if needed.

### Adjust detection sensitivity

```bash
# Stricter (fewer false positives, may miss distant Snorlax)
uv run python main.py --camera --min-confidence 0.50

# More sensitive (catches distant Snorlax, may have more false positives)
uv run python main.py --camera --min-confidence 0.20
```

## Running Tests

```bash
# Run all tests
uv run python -m unittest discover tests -v

# Or run the specific test file
uv run python -m unittest tests.test_detector -v
```

Tests cover:
- Detector initialization
- Detection on known reference images (should detect)
- Invalid image handling
- Batch detection on multiple images

## Project Structure

```
.
├── src/
│   ├── __init__.py
│   ├── detector.py    # Core detection logic (HSV color + blob analysis)
│   └── camera.py      # Live webcam inference with overlay
├── tests/
│   ├── __init__.py
│   └── test_detector.py
├── data/
│   ├── reference/     # Reference Snorlax images (ref_1.jpg to ref_25.jpg)
│   └── inference/     # Images to test/infer on (inf_1.jpg, inf_2.jpg)
├── app.py             # Gradio web UI entry point
├── main.py            # CLI entry point
├── tune.py            # HSV parameter tuner for webcam calibration
├── ARCHITECTURE.md    # System design and technical decisions
├── pyproject.toml     # Uv project config + dependencies
├── requirements.txt   # Pip-style dependencies
└── README.md          # This file
```

## Adding More Reference Images

Simply drop new JPG/PNG images into `data/reference/`. The detector dynamically loads all images from this folder. No code changes needed. Name them sequentially (e.g., `ref_26.jpg`) for organization.

## Confidence Guide

| Confidence | Meaning |
|---|---|
| 70%+ | Snorlax is close, well-lit, and clearly visible |
| 50-70% | Snorlax detected at normal distance or angle |
| 35-50% | Snorlax is farther away, partially occluded, or at extreme angle |
| < 35% | No Snorlax detected (below threshold) |
| 10-30% | Blue object present but wrong shape (e.g., shirt, container) |
| < 10% | No significant blue detected |

## Troubleshooting

**"SNORLAX DETECTED" when no Snorlax is present**
- Your shirt/background may be blue. Increase `--min-confidence` or tighten `blue_sat_min`/`blue_val_min` in `src/detector.py`

**"NO SNORLAX" when Snorlax is clearly visible**
- Webcam color may differ from photos. Run `uv run python tune.py` to find your webcam's blue range
- Snorlax may be too far (small blob). Lower `--min-confidence`
- Room may be too dark (blue looks black). Increase `blue_val_min`

**Camera doesn't open**
- Try `--camera-index 1` for external webcams
- Check no other app is using the camera

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for full system design, algorithm details, decision log, and performance characteristics.

## Tech Stack

| Component | Library | Role |
|---|---|---|
| Computer Vision | OpenCV 4.13+ | HSV thresholding, contour analysis, webcam capture |
| Numerical | NumPy 2.4+ | Array operations, mask calculations |
| Web UI | Gradio 6.15.2+ | Interactive image upload, live webcam stream, and debug visualisations |
| Package Manager | uv 0.7+ | Environment management |
| Testing | unittest (built-in) | Unit tests |

## License

Personal project for Snorlax recognition fun.

