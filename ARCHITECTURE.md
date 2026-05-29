# Snorlax Recognition — Architecture

## 1. Goals & Non-Goals

### Goals (what we WILL build)
- Detect Snorlax plush toys in images using computer vision
- Run **live real-time detection** from webcam feed
- Provide stable confidence scores (not fluctuating wildly)
- Prevent false positives from blue shirts, containers, and backgrounds
- Offer a simple CLI for single images, batches, and live camera
- Provide an interactive **Gradio web UI** for image upload and live webcam streaming
- Auto-deploy to **Hugging Face Spaces** via GitHub Actions
- Include unit tests for core detection logic

### Non-Goals (what we WON'T build — prevents scope creep)
- Detection of other Pokemon or objects
- Training custom neural networks (uses classical CV methods)
- Mobile or edge deployment
- Tracking Snorlax movement across frames

---

## 2. Core Principles

1. **Color over texture** — HSV color detection beats ORB/SIFT for smooth plush surfaces
2. **Blob-centric scoring** — Score each blue object individually, not frame-wide pixel counts
3. **Uv-native workflow** — All execution uses `uv run`; no global pip pollution
4. **Explicit confidence** — Every detection includes a confidence score and breakdown
5. **Fail fast, fail clear** — Invalid images, missing references, and low-confidence results produce clear messages
6. **Calibrate for your hardware** — Webcam colors vary; provide tuner tool for HSV adjustment

---

## 3. System Overview

```
+---------------+     +---------------+     +---------------+
| Webcam Frame  |---->| BGR -> HSV    |---->| Blue Mask     |
| (live capture)|     | Conversion    |     | Thresholding  |
+---------------+     +---------------+     +---------------+
                                                      |
                                                      v
+---------------+     +---------------+     +---------------+
| Visual Overlay|<----| Blob Scoring  |<----| Contour       |
| (border+text) |     | (shape+cream) |     | Detection     |
+---------------+     +---------------+     +---------------+
                              |
                              | Cream Mask (center check)
                              v
                     +---------------+
                     | Detected?     |
                     | score >= thresh
                     +---------------+
```

**Live Camera Flow:**
1. Capture frame from webcam via `cv2.VideoCapture`
2. Convert BGR -> HSV color space
3. Threshold blue regions (Snorlax body)
4. Dilate mask to merge broken pieces (e.g., hand separating blue arms from body)
5. Find connected contours (blobs)
6. For each blob: score aspect ratio, fill, circularity, cream center, blue border
7. Best blob = Snorlax candidate
8. Draw overlay: green border if detected, red if not, confidence + FPS text
9. Mirror display horizontally for natural feel
10. Repeat at ~25-30 FPS

**Static Image Flow:**
1. Load image from disk
2. Same pipeline as steps 2-7 above
3. Print result to console

**Gradio Web UI Flow:**
1. User visits the web page (locally or on Hugging Face Spaces)
2. **Image Upload tab** — user uploads an image or snaps a photo
3. Image is sent to the Python backend as an RGB numpy array
4. Backend runs `detect_snorlax()` → converts RGB→BGR, runs blob-centric detection, returns annotated RGB image + masks
5. **Live Camera Stream tab** — user clicks the camera icon to start the webcam
6. Browser captures frames continuously via `getUserMedia`
7. Gradio `.stream()` event sends each frame to the backend at ~6.7 FPS
8. Backend runs `detect_stream()` → lightweight inference, returns annotated frame + status text
9. Stream auto-stops after 60 seconds to keep the HF Spaces queue fair

---

## 4. Tech Stack

| Component | Library | Version | Role |
|---|---|---|---|
| Language | Python | 3.14+ | Runtime |
| Package Manager | uv | 0.7.x | Environment + dependency management |
| Computer Vision | OpenCV (opencv-python) | >=4.13.0 | HSV conversion, thresholding, contours, webcam |
| Numerical Computing | NumPy | >=2.4.5 | Array operations, mask calculations |
| Web UI Framework | Gradio | >=6.15.2 | Interactive image upload, live webcam stream, debug visualisations |
| Image I/O | Pillow | >=12.2.0 | Image loading fallback |
| Testing | unittest | built-in | Unit tests |
| CI/CD | GitHub Actions | N/A | Auto-sync to Hugging Face Spaces on every push to `main` |

**Avoided alternatives:**
- **YOLO/SSD/CNN**: Overkill; requires training data, GPU, and does not leverage Snorlax's distinctive color signature
- **ORB/SIFT/SURF**: Texture-based feature matching fails on smooth plush surfaces; confidence fluctuates 20-80%
- **Flask/FastAPI**: No web interface needed; CLI + live window is sufficient
- **PyTorch/TensorFlow**: No custom model training needed for this classical CV approach

---

## 5. Project Structure

```
snorlax_recognition/
├── src/
│   ├── __init__.py
│   ├── detector.py              # Core detection logic (blob-centric HSV scoring)
│   └── camera.py                # Live webcam inference (CameraDetector class)
├── tests/
│   ├── __init__.py
│   └── test_detector.py         # Unit tests for detector
├── data/
│   ├── reference/               # Reference Snorlax images (25 JPGs)
│   │   ├── ref_1.jpg
│   │   ├── ref_2.jpg
│   │   ├── ...
│   │   └── ref_25.jpg
│   └── inference/               # Images to test/infer on
│       ├── inf_1.jpg
│       └── inf_2.jpg
├── app.py                       # Gradio web UI entry point (image upload + live stream)
├── main.py                      # CLI entry point
├── tune.py                      # HSV parameter tuner (live webcam calibration)
├── ARCHITECTURE.md              # This document
├── README.md                    # User-facing documentation
├── requirements.txt             # Pip-style dependencies (for non-uv users)
├── pyproject.toml               # Uv project config + dependencies
├── uv.lock                      # Uv lockfile (reproducible builds)
├── .gitattributes               # Git-LFS/Xet notes (not required — all files < 10 MB)
└── .github/workflows/
    └── sync-to-hub.yml          # GitHub Actions: auto-deploy to HF Spaces
```

---

## 6. Detection Algorithm

### 6.1 Blob-Centric HSV Color Detection

**Why blob-centric instead of frame-wide?**

Frame-wide scoring (summing all blue pixels in the entire image) is fast but produces false positives:
- Blue shirt + white wall = high "blue + cream" score, but no actual Snorlax
- Scattered blue pixels from noise add up

Blob-centric scoring evaluates each connected blue object individually:
- Must be a **single connected blob** (not scattered pixels)
- Must have **round aspect ratio** (not elongated like a shirt)
- Must have **cream center** (inside the blob itself, not the room walls)
- Must have **solid fill** (not sparse or hollow)

### 6.2 Algorithm Steps

```python
# 1. Convert BGR -> HSV
hsv = cv2.cvtColor(frame, COLOR_BGR2HSV)

# 2. Create blue mask (Snorlax body)
blue_mask = inRange(hsv, (85, 50, 60), (135, 255, 255))
blue_mask = morphologicalOpenClose(blue_mask)

# 3. Dilate to merge nearby pieces
blue_mask = cv2.dilate(blue_mask, kernel, iterations=2)

# 4. Create cream mask (belly/face)
cream_mask = inRange(hsv, (0, 0, 140), (179, 80, 255))

# 5. Find blue blobs
contours = cv2.findContours(blue_mask, RETR_EXTERNAL, CHAIN_APPROX_SIMPLE)

# 6. Score each blob
for contour in contours:
    # Must be large enough
    if contour_area / frame_area < 0.02: continue
    
    # Bounding box metrics
    x, y, bw, bh = cv2.boundingRect(contour)
    aspect_ratio = min(bw, bh) / max(bw, bh)  # 0.35-1.0 is good
    fill_ratio = contour_area / (bw * bh)     # 0.7+ is solid
    circularity = 4*pi*area / perimeter^2     # 0.5+ is round
    
    # Cream center INSIDE the blob
    center_cream = cream_mask inside blob bbox
    cream_ratio = cream_pixels / center_area
    
    # Blue border around cream center
    border_blue = blue pixels on blob edge / border_pixels
    
    # Combined score
    score = (0.30*cream + 0.25*aspect + 0.20*fill + 0.15*circ + 0.10*border)
    
    # Hard constraints
    if aspect_ratio < 0.35: score *= 0.3      # Too elongated
    if cream_ratio < 0.15: score *= 0.2       # No cream belly

# 7. Best blob = Snorlax candidate
detected = best_score >= min_confidence
```

### 6.3 Why This Works Better for Live Camera

| Aspect | ORB Features | Frame-Wide Color | Blob-Centric Color |
|---|---|---|---|
| Plush texture | Fails (no corners) | Works | Works |
| Blue shirt FP | N/A | **84% false positive** | **< 15%** (wrong shape) |
| Confidence stability | 20-80% fluctuation | 36-50% stable | **50-66% stable** |
| Occlusion (hand) | Loses features | Still works | Dilate merges pieces |
| Speed | ~300ms/frame | ~30ms/frame | ~30ms/frame |
| Requires calibration | No | No | Yes (HSV tuner) |

### 6.4 Calibration Workflow

Since webcam auto-whitebalance and room lighting vary, the blue hue range needs tuning:

1. Run `uv run python tune.py`
2. Point webcam at Snorlax
3. Adjust H/S/V sliders until blue mask shows solid white blob
4. Note final values
5. Update `src/detector.py` `blue_hue_range`, `blue_sat_min`, `blue_val_min`

---

## 7. Configuration

| Parameter | Default | Range | Description |
|---|---|---|---|
| `reference_dir` | `data/reference` | Any valid path | Directory path (used for API compat, images not loaded) |
| `min_confidence` | 0.35 | 0.0-1.0 | Minimum blob score to trigger detection |
| `blue_hue_range` | (85, 135) | (0, 179) | HSV hue range for Snorlax blue body |
| `blue_sat_min` | 50 | 0-255 | Minimum saturation for blue (higher = exclude gray blues) |
| `blue_val_min` | 60 | 0-255 | Minimum value for blue (higher = exclude dark shadows) |
| `cream_sat_max` | 80 | 0-255 | Maximum saturation for cream belly |
| `cream_val_min` | 140 | 0-255 | Minimum value for cream belly |
| `min_blob_area_ratio` | 0.02 | 0.0-1.0 | Minimum blob area as fraction of image |
| `morph_kernel_size` | 5 | 1-21 | Morphological kernel size for mask cleanup |

---

## 8. API Design

### `SnorlaxDetector` Class

```python
detector = SnorlaxDetector(
    reference_dir="data/reference",
    min_confidence=0.35,
    blue_hue_range=(85, 135),
    blue_sat_min=50,
    blue_val_min=60,
    cream_sat_max=80,
    cream_val_min=140,
    min_blob_area_ratio=0.02,
    morph_kernel_size=5
)

# Single image
detected: bool, confidence: float, message: str = detector.detect("image.jpg")

# Batch
results: List[Tuple[bool, float, str]] = detector.detect_batch(["img1.jpg", "img2.jpg"])

# Frame (for camera integration)
detected, confidence, message = detector._detect_frame(bgr_frame)

# Debug visualization
debug = detector.get_debug_info(bgr_frame)
# Returns: blue_mask, cream_mask, annotated_frame, detected, confidence
```

### `CameraDetector` Class (local CLI only)

```python
camera = CameraDetector(
    detector=detector,
    camera_index=0,
    frame_skip=2
)
camera.start()  # Blocks until 'q' pressed
```

### Gradio Web UI (`app.py`)

```python
# Image upload mode — single-shot detection with debug masks
annotated, status, confidence, blue_mask, cream_mask = detect_snorlax(
    image=rgb_numpy_array,
    min_confidence=0.30
)

# Live stream mode — continuous webcam inference
annotated, status, confidence = detect_stream(
    frame=rgb_numpy_array,
    min_confidence=0.30
)
```

**Stream configuration:**
- `time_limit=60` — max seconds per stream session (queue fairness on HF Spaces)
- `stream_every=0.15` — send frame every 150ms (~6.7 FPS)
- `concurrency_limit=30` — allow multiple concurrent stream sessions

### CLI Interface

```bash
# Detect single image
uv run python main.py --image data/inference/inf_1.jpg

# Test all references
uv run python main.py --use-reference

# Live camera (default webcam)
uv run python main.py --camera

# External USB camera
uv run python main.py --camera --camera-index 1

# Adjust sensitivity
uv run python main.py --camera --min-confidence 0.25

# Custom frame skip (higher = faster, less responsive)
uv run python main.py --camera --frame-skip 3

# HSV tuner
uv run python tune.py
```

---

## 9. Testing Strategy

| Test Type | What It Tests | Approach |
|---|---|---|
| Unit | Detector initialization | Assert reference_dir path exists, confidence param is float |
| Unit | Detection on reference | Known-positive: reference images should detect |
| Unit | Invalid image handling | Known-negative: missing file returns `(False, 0.0, ...)` |
| Unit | Batch detection | Multiple images return correct result count |
| Manual | Real-world detection | Run `--camera` and point at Snorlax |
| Manual | False positive check | Run `--camera` without Snorlax (should show red) |
| Manual | HSV calibration | Run `tune.py`, verify blue mask matches visual |

---

## 10. Performance Considerations

**Current characteristics:**
- Startup: Instant (no pre-computation)
- Single image detection: ~30-50ms (color thresholding + contour analysis)
- Live camera: ~25-30 FPS with `frame_skip=2`
- Memory: ~5MB (lightweight masks, no descriptor storage)

**Optimization levers:**
- Adjust `frame_skip` (higher = faster but less responsive)
- Reduce camera resolution (720p->480p for higher FPS)
- Tighten HSV ranges if false positives occur

**Not expected to be a problem:**
- Real-time performance is excellent (color ops are O(n))
- No reference set size limit (images loaded for path validation only)
- Single-object detection (no multi-class overhead)

---

## 11. Error Handling

| Scenario | Response |
|---|---|
| Reference directory missing | `FileNotFoundError` at initialization |
| Input image missing | Returns `(False, 0.0, "Could not load...")` |
| No blue pixels in frame | Returns `(False, 0.0, "No blue regions found")` |
| Camera cannot open | Prints available camera indices, exits with code 1 |
| Cream belly missing | Score penalized (x0.2), may fall below threshold |
| Blue blob too elongated | Score penalized (x0.3), likely shirt/sleeve rejected |

---

## 12. Implementation Status

| Component | Status | Notes |
|---|---|---|
| Core detector (`detector.py`) | Done | Blob-centric HSV scoring |
| CLI (`main.py`) | Done | argparse-based: image, batch, camera, tuning |
| Unit tests | Done | 4 test cases, all passing |
| Live camera (`camera.py`) | Done | Real-time detection with overlay |
| HSV tuner (`tune.py`) | Done | Live webcam calibration tool |
| Gradio web UI (`app.py`) | Done | Image upload + live webcam stream tabs |
| HF Spaces deployment | Done | GitHub Actions auto-sync via `hub-sync` |
| README | Done | User-facing docs with troubleshooting |
| ARCHITECTURE.md | Done | This document |

---

## 13. Decision Log

| Decision | Chosen | Rejected | Reason |
|---|---|---|---|
| Detection paradigm | Blob-centric HSV | ORB, frame-wide HSV, CNN | ORB failed on smooth plush; frame-wide gave 84% false positives; CNN is overkill |
| Color space | HSV | RGB, LAB | HSV separates hue from brightness -- robust to lighting changes |
| Scoring unit | Per-blob | Frame-wide | Frame-wide summed any blue + any cream anywhere; blob-centric validates the actual object |
| Morphological ops | Dilate then find contours | Direct contours | Hand holding Snorlax breaks blue into pieces; dilation merges them |
| Calibration | `tune.py` sliders | Hardcoded universal values | Webcam auto-whitebalance varies; user must calibrate for their hardware |
| Package manager | uv | pip, poetry | Faster installs; lockfile for reproducibility; user preference |
| CLI framework | argparse | click, typer | Built-in; no extra dependency |
| Web UI framework | Gradio | Tkinter, Streamlit, FastAPI | Gradio provides built-in webcam streaming, example images, and one-click HF Spaces deployment |
| Test framework | unittest | pytest | Built-in; no extra dependency |

**Key pivots (post-implementation):**
1. **ORB -> frame-wide HSV** -- ORB gave 17-50% confidence, highly unstable on smooth plush
2. **Frame-wide HSV -> blob-centric HSV** -- Frame-wide gave 84% false positive on blue shirt; blob-centric requires round shape + cream center inside the blob

---

## 14. Future Work

**Phase 2 (if needed):**
- [x] Gradio web UI for non-technical users (image upload + live webcam stream)
- [x] Auto-deploy to Hugging Face Spaces via GitHub Actions
- [ ] Multi-Pokemon support (extend with Pikachu yellow, Charmander orange detectors)
- [ ] Bounding box persistence (smooth jitter between frames)
- [ ] Save/load HSV profiles per webcam model

**Phase 3 (stretch):**
- [ ] Evaluate FastRTC / `gradio-webrtc` for lower-latency webcam streaming on HF Spaces
- [ ] Small YOLO model for generic plush detection (not color-specific)
- [ ] Web API with FastAPI for remote detection
- [ ] Dataset expansion: more lighting conditions, backgrounds

---

## 15. Known Limitations

1. **Other blue round objects may false-positive** -- Large blue ball with white center could score highly. Mitigation: aspect ratio and circularity checks help, but not perfect.
2. **Requires calibration per webcam** -- Auto-whitebalance shifts colors. Use `tune.py` to find your webcam's blue range.
3. **Extreme lighting** -- Very dim (blue->black) or very bright (saturation washed out) reduces accuracy.
4. **Occlusion** -- If hand covers >70% of Snorlax, blue blob becomes too small.
5. **Non-blue Snorlax variants** -- Shiny/golden Snorlax won't match blue threshold.
6. **Multiple Snorlax** -- Only scores the largest blob; multiple plushies in frame may confuse detection.
7. **HF Spaces streaming limits** -- Live camera stream is capped at 60 seconds per session with `time_limit` to prevent queue monopolisation. For even lower latency, FastRTC (`gradio-webrtc`) could be evaluated.

**Mitigation:** The blob-centric approach with shape + cream checks significantly reduces false positives vs. frame-wide color detection. Tune HSV ranges if your environment has dominant blue colors.
