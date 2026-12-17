# Snorlax Recognition Streamlit Revamp — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the retired Gradio/Hugging Face Spaces app with a native Streamlit app (Detect, Live camera, Dataset, Workflow) backed by a clean single-pass `snorlax/` detection package, preserving CLI + tuner and the exact detection math.

**Architecture:** Pure, Streamlit-free package `snorlax/` (config → imaging → detector → evaluation → camera/session/ui) with thin Streamlit views in `snorlax/views/`, 3-line page entrypoints in `app_pages/`, and a composition root `streamlit_app.py`. Live camera uses `streamlit-webrtc` with a thread-safe settings holder and a stable per-session callback. Native light/dark theme via `.streamlit/config.toml`, no custom CSS.

**Tech Stack:** Python 3.14.3, Streamlit 1.68.0, OpenCV 4.13.0, NumPy 2.4.5, Pillow 12.2.0, streamlit-webrtc 0.79.1 (aiortc/av), pytest, ruff, uv.

**Spec:** `docs/superpowers/specs/2026-12-17-snorlax-streamlit-revamp-design.md`

## Global Constraints

- Python 3.14.3 (`requires-python = ">=3.14"`); use `uv run ...` for every command; add runtime dep `streamlit-webrtc>=0.79.1` and dev deps `pytest`, `ruff` via `uv add`.
- Detection math is unchanged: weights `0.30/0.25/0.20/0.15/0.10`; caps `aspect ramp from 0.30`, `fill 0.70`, `circularity 0.50`, `cream 0.40`; penalties `aspect<0.35 ×0.3`, `cream<0.15 ×0.2`, `scattered blob/blue<0.30 ×0.8`; unified default `min_confidence = 0.30`; all 25 reference images must remain detected at defaults.
- No custom CSS/HTML styling; theming only through `.streamlit/config.toml`. Sentence-case labels, Material icons (`:material/...:`), max 4 columns, `width="stretch"` where the spec calls for it.
- Quality lines: no bare `except:` / empty `except` blocks; no `as any` equivalents (no untyped ignores); no `print()` in `snorlax/` library modules (CLI/tuner entry points only; live callback uses `logging`); log with context; keep functions focused and files under 500 lines.
- Owner commits: **never run `git commit`.** Stage only files this plan touches (`git add <explicit paths>`), never `git add -A`/`git add -u` (the repo has pre-existing untracked `reference_revamp_3/` and user modifications).
- Do not modify `reference_revamp_3/`, `.agents/`, `other/`, `error/`, `data/` images, `assets/`, or `.env.axiom`.
- Tests are hermetic: no network, no real webcam/WebRTC; use `AppTest` with `AppTest.from_string(...)` for isolated views and the real `streamlit_app.py` for shell smoke tests; run `uv run pytest` and `uv run ruff check .` after each task.
- Spec docs saved at `docs/superpowers/specs/2026-12-17-snorlax-streamlit-revamp-design.md`; plan at `docs/superpowers/plans/2026-12-17-snorlax-streamlit-revamp.md`.

## Review Focus

Each item is an input/failure mode the spec implies; the owning task must include its test.

1. **RGBA or grayscale uploads** — a transparent PNG or grayscale JPEG must decode to a 3-channel RGB array without crashing the detector (Task 2).
2. **Inverted hue range from the dual-thumb slider** — if the user drags the blue-hue range to `lower > upper`, `session.config_from_state` must normalize it (swap) so `DetectorConfig` never raises during a widget rerun (Task 6).
3. **Tiny or blank images** — a 20×20 black frame or flat gray image must return `detected=False`, `breakdown=None` (no qualifying blob), still return valid masks/annotated frame, and never crash contour/scoring code (Task 3).
4. **Uppercase extensions and non-image files** — `.JPG`/`.PNG` files must be discovered case-insensitively while `.txt` and other non-image files are ignored, in natural order (Task 1).
5. **Live callback failure** — if frame analysis raises, the callback must log the exception and return the original frame object so the WebRTC stream survives (Task 9).
6. **Corrupt upload bytes** — non-image file bytes uploaded as an image must produce a `None` decode and a UI error state, not an exception (Task 2 + Task 8).

---

### Task 1: Project tooling + `snorlax/config.py`

**Files:**
- Modify: `pyproject.toml`, `uv.lock` (via `uv add`)
- Create: `snorlax/__init__.py`, `snorlax/config.py`, `tests/__init__.py`, `tests/test_config.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `SUPPORTED_EXTENSIONS: frozenset[str] = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}`
  - `REFERENCE_DIR = Path("data/reference")`, `INFERENCE_DIR = Path("data/inference")`, `DATASET_DIRS = {"reference": REFERENCE_DIR, "inference": INFERENCE_DIR}`
  - `@dataclass(frozen=True) class DetectorConfig` with fields in order: `min_confidence: float = 0.30`, `blue_hue_range: tuple[int, int] = (85, 135)`, `blue_sat_min: int = 50`, `blue_val_min: int = 60`, `cream_sat_max: int = 80`, `cream_val_min: int = 140`, `min_blob_area_ratio: float = 0.02`, `morph_kernel_size: int = 5`; `__post_init__` validates `0<=min_confidence<=1`, hue endpoints `0..179` with lower<=upper, sat/val `0..255`, `0<=min_blob_area_ratio<=1`, `morph_kernel_size>=1`, raising `ValueError` naming the field.
  - Constants: `SCORING_WEIGHTS` (`cream 0.30, aspect 0.25, fill 0.20, circularity 0.15, border 0.10`), `ASPECT_RAMP_START = 0.30`, `FILL_FULL_SCORE = 0.70`, `CIRCULARITY_FULL_SCORE = 0.50`, `CREAM_CENTER_FRACTION = 0.60`, `CREAM_FULL_SCORE = 0.40`, `BORDER_THICKNESS_PX = 3`, `ASPECT_PENALTY_THRESHOLD = 0.35`, `ASPECT_PENALTY_FACTOR = 0.30`, `CREAM_PENALTY_THRESHOLD = 0.15`, `CREAM_PENALTY_FACTOR = 0.20`, `SCATTERED_BLOB_RATIO = 0.30`, `SCATTERED_PENALTY_FACTOR = 0.80`.
  - `@dataclass(frozen=True) class ParameterInfo(key, label, default, min_value, max_value, step, description, advanced)`; `PARAMETER_INFO: tuple[ParameterInfo, ...]` with one entry per `DetectorConfig` field in declaration order (`min_confidence` advanced=False with 0.05/0.95/0.05; `min_blob_area_ratio` 0.005/0.15/0.005; `morph_kernel_size` 1/15/2; hue 0/179/1; sat/val 0/255/1), `default` equal to `DetectorConfig()` values.
  - `natural_sort_key(name: str) -> tuple`; `discover_images(folder: Path) -> list[Path]`; `folder_path(folder_key: str) -> Path` (raises `ValueError` on unknown key); `dataset_paths() -> dict[str, list[Path]]`; `relative_name(path: Path) -> str` (`"reference/ref_1.jpg"`); `resolve_dataset_name(name: str) -> Path` (validates folder key + single safe filename, raises `ValueError` otherwise).

- [ ] **Step 1: Install dependencies and update project config**

Run in repo root:
```bash
uv add streamlit-webrtc
uv add --dev pytest ruff
```
Update `pyproject.toml`: description `"Snorlax Recognition: HSV color + blob shape detection with a Streamlit UI and CLI"`, add:
```toml
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py314"
extend-exclude = [".agents", "reference_revamp_3"]

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I"]
```
Verify: `uv run python -c "import streamlit_webrtc"` and `uv run ruff --version` and `uv run pytest --version`.

- [ ] **Step 2: Write failing tests (`tests/test_config.py`, `tests/__init__.py` empty)**

```python
import pytest
from pathlib import Path
from dataclasses import fields
from snorlax import config

def test_detector_config_defaults():
    cfg = config.DetectorConfig()
    assert cfg.min_confidence == 0.30
    assert cfg.blue_hue_range == (85, 135)
    assert (cfg.blue_sat_min, cfg.blue_val_min) == (50, 60)
    assert (cfg.cream_sat_max, cfg.cream_val_min) == (80, 140)
    assert cfg.min_blob_area_ratio == 0.02
    assert cfg.morph_kernel_size == 5
    assert hash(cfg) == hash(config.DetectorConfig())
    assert cfg != config.DetectorConfig(min_confidence=0.5)

@pytest.mark.parametrize("kwargs", [
    {"min_confidence": -0.1}, {"min_confidence": 1.1},
    {"blue_hue_range": (150, 100)}, {"blue_hue_range": (0, 180)},
    {"blue_sat_min": 256}, {"blue_val_min": -1}, {"cream_sat_max": 300},
    {"cream_val_min": 256}, {"min_blob_area_ratio": 1.5}, {"morph_kernel_size": 0},
])
def test_detector_config_validation(kwargs):
    with pytest.raises(ValueError):
        config.DetectorConfig(**kwargs)

def test_scoring_constants():
    assert config.SCORING_WEIGHTS == {"cream": 0.30, "aspect": 0.25, "fill": 0.20, "circularity": 0.15, "border": 0.10}
    assert sum(config.SCORING_WEIGHTS.values()) == pytest.approx(1.0)
    assert (config.FILL_FULL_SCORE, config.CIRCULARITY_FULL_SCORE, config.CREAM_FULL_SCORE) == (0.70, 0.50, 0.40)
    assert (config.ASPECT_PENALTY_THRESHOLD, config.ASPECT_PENALTY_FACTOR) == (0.35, 0.30)
    assert (config.CREAM_PENALTY_THRESHOLD, config.CREAM_PENALTY_FACTOR) == (0.15, 0.20)
    assert (config.SCATTERED_BLOB_RATIO, config.SCATTERED_PENALTY_FACTOR) == (0.30, 0.80)

def test_parameter_info_covers_all_fields():
    assert tuple(info.key for info in config.PARAMETER_INFO) == tuple(f.name for f in fields(config.DetectorConfig))
    defaults = config.DetectorConfig()
    for info in config.PARAMETER_INFO:
        assert info.default == getattr(defaults, info.key)
        assert info.label and info.description

def test_discover_images_natural_sort_and_case_insensitive(tmp_path):
    for name in ["ref_10.jpg", "ref_2.jpg", "ref_1.JPG", "ref_3.png", "notes.txt", "ref_4.webp"]:
        (tmp_path / name).write_bytes(b"x")
    names = [p.name for p in config.discover_images(tmp_path)]
    assert names == ["ref_1.JPG", "ref_2.jpg", "ref_3.png", "ref_4.webp", "ref_10.jpg"]
    assert config.discover_images(tmp_path / "missing") == []

def test_dataset_names_roundtrip_and_traversal_rejected():
    path = config.resolve_dataset_name("reference/ref_1.jpg")
    assert path == config.DATASET_DIRS["reference"] / "ref_1.jpg"
    assert config.relative_name(path) == "reference/ref_1.jpg"
    for bad in ["other/x.jpg", "reference/../x.jpg", "reference\\x.jpg", "reference", ""]:
        with pytest.raises(ValueError):
            config.resolve_dataset_name(bad)
    with pytest.raises(ValueError):
        config.folder_path("other")
```

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'snorlax'`.

- [ ] **Step 4: Implement `snorlax/__init__.py` and `snorlax/config.py`**

Create package dirs. Implement exactly the interfaces above. `natural_sort_key` splits `name.casefold()` on digit runs and compares digit runs as ints; `discover_images` filters case-insensitive extensions, ignores non-files/missing dirs, sorts by natural key of `p.name`; `folder_path` validates membership in `DATASET_DIRS`; `resolve_dataset_name` requires exactly `<folder>/<filename>`, rejects `..` and backslashes and empty filename, and returns `DATASET_DIRS[folder] / filename`.

- [ ] **Step 5: Run tests + lint**

Run: `uv run pytest tests/test_config.py -v` → all PASS. Run: `uv run ruff check snorlax tests` → clean.

- [ ] **Step 6: Stage (no commit)**

```bash
git add snorlax/__init__.py snorlax/config.py tests/__init__.py tests/test_config.py pyproject.toml uv.lock
```

---

### Task 2: `snorlax/imaging.py`

**Files:**
- Create: `snorlax/imaging.py`, `tests/test_imaging.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `decode_image_bytes(data: bytes) -> np.ndarray | None` (RGB uint8 `(h, w, 3)`, EXIF orientation applied, RGBA/grayscale normalized to RGB, invalid bytes → `None`)
  - `load_image_bgr(path: str | Path) -> np.ndarray | None`
  - `rgb_to_bgr(image: np.ndarray) -> np.ndarray`; `bgr_to_rgb(image: np.ndarray) -> np.ndarray`
  - `resize_for_display(image: np.ndarray, max_dim: int = 1280) -> np.ndarray` (never upscales; aspect preserved; `cv2.INTER_AREA` downscale)
  - `mask_to_rgb(mask: np.ndarray) -> np.ndarray` (2D grayscale → 3-channel RGB)

- [ ] **Step 1: Write failing tests (`tests/test_imaging.py`)**

```python
import io
import cv2
import numpy as np
from PIL import Image
from snorlax import imaging

def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO(); img.save(buf, format="PNG"); return buf.getvalue()

def test_decode_rgb_rgba_grayscale():
    rgb = Image.new("RGB", (32, 24), (10, 20, 30))
    arr = imaging.decode_image_bytes(_png_bytes(rgb))
    assert arr.shape == (24, 32, 3) and tuple(arr[0, 0]) == (10, 20, 30)
    rgba = Image.new("RGBA", (16, 16), (40, 50, 60, 128))
    assert imaging.decode_image_bytes(_png_bytes(rgba)).shape == (16, 16, 3)
    gray = Image.new("L", (16, 16), 120)
    out = imaging.decode_image_bytes(_png_bytes(gray))
    assert out.shape == (16, 16, 3) and tuple(out[0, 0]) == (120, 120, 120)

def test_decode_invalid_bytes_returns_none():
    assert imaging.decode_image_bytes(b"not an image") is None

def test_decode_applies_exif_orientation():
    img = Image.new("RGB", (40, 20), (1, 2, 3))
    exif = img.getexif(); exif[274] = 6
    buf = io.BytesIO(); img.save(buf, format="JPEG", exif=exif)
    out = imaging.decode_image_bytes(buf.getvalue())
    assert out.shape[:2] == (40, 20)

def test_rgb_bgr_roundtrip():
    arr = np.array([[[10, 20, 30]]], dtype=np.uint8)
    assert tuple(imaging.rgb_to_bgr(arr)[0, 0]) == (30, 20, 10)
    assert np.array_equal(imaging.bgr_to_rgb(imaging.rgb_to_bgr(arr)), arr)

def test_resize_for_display_bounds_and_no_upscale():
    big = np.zeros((1000, 2000, 3), dtype=np.uint8)
    assert imaging.resize_for_display(big, 1280).shape[:2] == (640, 1280)
    small = np.zeros((480, 640, 3), dtype=np.uint8)
    assert imaging.resize_for_display(small, 1280).shape == small.shape

def test_mask_to_rgb_and_load_image_bgr(tmp_path):
    mask = np.array([[0, 255]], dtype=np.uint8)
    assert imaging.mask_to_rgb(mask).shape == (1, 2, 3)
    path = tmp_path / "img.png"
    cv2.imwrite(str(path), np.full((10, 12, 3), 77, dtype=np.uint8))
    loaded = imaging.load_image_bgr(path)
    assert loaded.shape == (10, 12, 3)
    assert imaging.load_image_bgr(tmp_path / "missing.png") is None
    bad = tmp_path / "bad.jpg"; bad.write_bytes(b"nope")
    assert imaging.load_image_bgr(bad) is None
```

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_imaging.py -v` → FAIL `ModuleNotFoundError: snorlax.imaging`.

- [ ] **Step 3: Implement `snorlax/imaging.py`**

Use `PIL.Image.open(io.BytesIO(data))` inside a context manager, `ImageOps.exif_transpose`, `.convert("RGB")`, `np.array(...)` (writable copy); catch `UnidentifiedImageError, OSError, ValueError` → `None`. `load_image_bgr` uses `cv2.imread(str(path), cv2.IMREAD_COLOR)`. `resize_for_display` returns `image` unchanged when `max(image.shape[:2]) <= max_dim`; otherwise scale by `max_dim / longest` with `max(1, round(...))` and `cv2.INTER_AREA`. `mask_to_rgb` handles 2D via `cv2.cvtColor(mask, cv2.COLOR_GRAY2RGB)`.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_imaging.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/imaging.py tests/test_imaging.py
```

---

### Task 3: `snorlax/detector.py`

**Files:**
- Create: `snorlax/detector.py`; replace old unittest file with pytest `tests/test_detector.py`; add fixtures in `tests/conftest.py`

**Interfaces:**
- Consumes: `config.DetectorConfig`, scoring constants, `imaging.load_image_bgr`.
- Produces:
  - `WEIGHT_ORDER = ("cream", "aspect", "fill", "circularity", "border")`
  - `@dataclass(frozen=True) class ScoreBreakdown`: `total: float`, `base_score: float`, `components: dict[str, float]`, `weights: dict[str, float]`, `metrics: dict[str, float]` (keys include `area_ratio, aspect_ratio, fill_ratio, circularity, cream_ratio, border_score, blue_ratio`), `penalties: tuple[str, ...]` (labels `"aspect ×0.3"`, `"cream ×0.2"`, `"scattered ×0.8"`).
  - `@dataclass class DetectionResult`: `detected: bool`, `confidence: float`, `message: str`, `breakdown: ScoreBreakdown | None`, `bbox: tuple[int, int, int, int] | None`, `blue_mask: np.ndarray`, `cream_mask: np.ndarray`, `annotated_frame: np.ndarray`, `elapsed_ms: float`.
  - `class SnorlaxDetector`: `__init__(self, config: DetectorConfig | None = None)`, `analyze(self, frame_bgr: np.ndarray) -> DetectionResult`, `analyze_path(self, path: str | Path) -> DetectionResult | None`.
  - `annotate_frame(frame_bgr: np.ndarray, result: DetectionResult, footer: str | None = None) -> np.ndarray`.

- [ ] **Step 1: Write fixtures (`tests/conftest.py`) and failing tests (`tests/test_detector.py`)**

Fixtures build BGR synthetic images with NumPy/OpenCV: `blue_blob_with_cream` — 480×640 dark gray background `(40, 40, 40)`, filled blue circle BGR `(180, 90, 45)` radius 120 centered at `(320, 240)`, cream ellipse BGR `(215, 235, 245)` axes `(55, 65)` inside; `blue_circle_no_cream` — same blue circle only; `elongated_blue_rect` — frame 480×640, filled blue rectangle `(260, 90)` to `(360, 390)` (100×300, aspect 0.333 < 0.35); `plain_gray` — 480×640 filled `(90, 90, 90)`.

```python
from pathlib import Path
import cv2
import numpy as np
import pytest
from snorlax.config import DetectorConfig, discover_images, REFERENCE_DIR
from snorlax.detector import DetectionResult, SnorlaxDetector, annotate_frame

def test_blue_blob_with_cream_detected():
    result = SnorlaxDetector().analyze(blue_blob_with_cream)
    assert result.detected is True
    assert result.confidence >= 0.30
    assert result.message == f"Snorlax Detected (confidence: {result.confidence:.1%})"
    b = result.breakdown
    assert b is not None and b.total == result.confidence
    assert set(b.components) == {"cream", "aspect", "fill", "circularity", "border"}
    assert b.weights == {"cream": 0.30, "aspect": 0.25, "fill": 0.20, "circularity": 0.15, "border": 0.10}
    assert b.base_score == pytest.approx(sum(b.weights[k] * b.components[k] for k in b.weights))
    assert b.metrics["blue_ratio"] > 0
    assert b.bbox is not None
    x, y, w, h = result.bbox
    assert 0 <= x < 640 and 0 <= y < 480 and x + w <= 640 and y + h <= 480
    assert result.blue_mask.shape == (480, 640) and result.cream_mask.shape == (480, 640)
    assert result.blue_mask.dtype == np.uint8
    assert result.annotated_frame.shape == blue_blob_with_cream.shape
    assert not np.array_equal(result.annotated_frame, blue_blob_with_cream)
    assert result.elapsed_ms >= 0

def test_plain_gray_not_detected():
    result = SnorlaxDetector().analyze(plain_gray)
    assert result.detected is False and result.confidence == 0.0
    assert result.breakdown is None and result.bbox is None
    assert result.message == "No blue regions found"
    assert int(result.blue_mask.sum()) == 0

@pytest.mark.parametrize("shape", [(20, 20, 3), (480, 640, 3)])
def test_tiny_or_blank_image_does_not_crash(shape):
    frame = np.zeros(shape, dtype=np.uint8)
    result = SnorlaxDetector().analyze(frame)
    assert result.detected is False and result.breakdown is None
    assert result.blue_mask.shape == shape[:2]

def test_elongated_and_no_cream_are_penalized():
    elong = SnorlaxDetector().analyze(elongated_blue_rect)
    assert elong.detected is False
    assert elong.breakdown is not None
    assert "aspect ×0.3" in elong.breakdown.penalties
    assert "cream ×0.2" in elong.breakdown.penalties
    circle = SnorlaxDetector().analyze(blue_circle_no_cream)
    assert circle.detected is False
    assert circle.breakdown is not None
    assert "cream ×0.2" in circle.breakdown.penalties
    assert "aspect ×0.3" not in circle.breakdown.penalties

def test_threshold_flips_decision_with_same_confidence():
    low = SnorlaxDetector(DetectorConfig(min_confidence=0.01)).analyze(blue_blob_with_cream)
    high = SnorlaxDetector(DetectorConfig(min_confidence=0.99)).analyze(blue_blob_with_cream)
    assert low.detected is True and high.detected is False
    assert low.confidence == high.confidence

def test_analyze_path_valid_and_missing(tmp_path):
    path = tmp_path / "blob.png"
    cv2.imwrite(str(path), blue_blob_with_cream)
    assert SnorlaxDetector().analyze_path(path).detected is True
    assert SnorlaxDetector().analyze_path(tmp_path / "missing.png") is None

def test_annotate_frame_shape_and_footer():
    detector = SnorlaxDetector()
    result = detector.analyze(blue_blob_with_cream)
    no_footer = annotate_frame(blue_blob_with_cream, result)
    with_footer = annotate_frame(blue_blob_with_cream, result, footer="FPS: 12.0")
    assert no_footer.shape == blue_blob_with_cream.shape
    assert not np.array_equal(no_footer, blue_blob_with_cream)
    assert not np.array_equal(with_footer, no_footer)
    gray_result = detector.analyze(plain_gray)
    assert annotate_frame(plain_gray, gray_result).shape == plain_gray.shape

def test_all_reference_images_still_detected():
    root = Path(__file__).resolve().parents[1]
    paths = discover_images(root / REFERENCE_DIR)
    assert len(paths) == 25
    detector = SnorlaxDetector(DetectorConfig())
    results = [detector.analyze_path(p) for p in paths]
    assert all(r is not None and r.detected for r in results)
    assert all(r.confidence >= 0.30 for r in results)
```

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_detector.py -v` → FAIL `ModuleNotFoundError: snorlax.detector`.

- [ ] **Step 3: Implement `snorlax/detector.py`**

Implement a single-pass `analyze` preserving the spec's math exactly:
- Compute HSV, blue mask (`inRange` + `MORPH_OPEN`/`MORPH_CLOSE`), cream mask (`inRange`), dilated blue mask (`dilate` iterations=2), external contours.
- No contours → `detected=False, confidence=0.0, message="No blue regions found", breakdown=None, bbox=None`, masks as computed, annotated via `annotate_frame`.
- For each contour score once: area gate `area_ratio < min_blob_area_ratio` → skip; `aspect_ratio = min(bw,bh)/max(bw,bh)`; `aspect_score = max(0, (aspect_ratio-0.30)/0.70)`; `fill_score = min(fill_ratio/0.70, 1.0)`; `circularity = 4π·area/perimeter²`, `circ_score = min(circularity/0.50, 1.0)`; cream center over central `max(int(bw*0.60),10) × max(int(bh*0.60),10)` box, `cream_score = min(cream_ratio/0.40, 1.0)`; blue border 3 px rectangle in blob bbox, `border_score = blue border pixels / border pixels`; weighted base score with weights; if `aspect_ratio < 0.35` multiply ×0.30 and record `"aspect ×0.3"`; if `cream_ratio < 0.15` multiply ×0.20 and record `"cream ×0.2"`. Pick best penalized candidate; if `blue_ratio > 0` and `metrics["area_ratio"] / blue_ratio < 0.30`, multiply ×0.80 and append `"scattered ×0.8"`.
- If contours exist but no candidate qualifies: `confidence=0.0`, message `"No Snorlax (best score: 0.0%)"`, `breakdown=None`, `bbox=None`.
- Otherwise `confidence = min(best_score, 1.0)`, `detected = best_score >= config.min_confidence`, message `"Snorlax Detected (confidence: …)"` or `"No Snorlax (best score: …)"`; build `ScoreBreakdown` with `total=confidence`, `base_score`, components, weights copy, metrics including `blue_ratio`, penalties tuple; `bbox` from best contour.
- `annotate_frame`: copy frame; top status bar (black fill + text `"SNORLAX DETECTED · {confidence:.1%}"` green or `"NO SNORLAX · BEST {confidence:.1%}"` red); if `bbox`, rectangle (green when detected else red) + score label; optional black bottom footer bar with white text when `footer` provided; return BGR ndarray. Keep helper functions small (`_create_blue_mask`, `_create_cream_mask`, `_score_candidate`) so files/functions stay within quality lines.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_detector.py -v` → all PASS (including 25/25 reference regression). Run: `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/detector.py tests/conftest.py tests/test_detector.py
```

---

### Task 4: `snorlax/evaluation.py` + `snorlax/runtime.py`

**Files:**
- Create: `snorlax/evaluation.py`, `snorlax/runtime.py`, `tests/test_evaluation.py`

**Interfaces:**
- Consumes: `config. DetectorConfig`, `config.folder_path`, `config.discover_images`, `detector.SnorlaxDetector`, `detector.ScoreBreakdown`.
- Produces:
  - `@dataclass(frozen=True) class ImageEvaluation`: `name: str`, `path: str`, `detected: bool`, `confidence: float`, `message: str`, `breakdown: ScoreBreakdown | None`, `elapsed_ms: float`.
  - `@dataclass(frozen=True) class EvaluationSummary`: `folder: str`, `config: DetectorConfig`, `rows: tuple[ImageEvaluation, ...]`, `skipped: tuple[str, ...]`, `elapsed_ms: float`; properties `total`, `detected_count`, `mean_confidence` (`float | None`), `min_confidence` (`float | None`).
  - `evaluate_paths(paths: Sequence[Path], config: DetectorConfig, *, folder: str = "", name_fn: Callable[[Path], str] | None = None) -> EvaluationSummary` (default name `path.name`; unreadable files appended to `skipped` with their display name; no printing; total elapsed measured with `time.perf_counter`).
  - `evaluate_folder(folder_key: str, config: DetectorConfig) -> EvaluationSummary` (uses `config.folder_path(folder_key)` + `config.discover_images(...)`, names like `"reference/ref_1.jpg"`).
  - `runtime.cached_evaluate_folder(folder_key: str, config: DetectorConfig) -> EvaluationSummary` decorated with `@st.cache_data(ttl="10m", max_entries=16, show_spinner=False)`, delegating to `evaluation.evaluate_folder`.

- [ ] **Step 1: Write failing tests (`tests/test_evaluation.py`)**

```python
import pytest
from snorlax import config, evaluation, runtime
from snorlax.detector import SnorlaxDetector

def test_evaluate_paths_counts_skips_and_stats(tmp_path, blue_blob_with_cream, plain_gray):
    import cv2
    a = tmp_path / "a.png"; cv2.imwrite(str(a), blue_blob_with_cream)
    b = tmp_path / "b.png"; cv2.imwrite(str(b), plain_gray)
    bad = tmp_path / "bad.jpg"; bad.write_bytes(b"nope")
    config_ = config.DetectorConfig()
    summary = evaluation.evaluate_paths([a, b, bad], config_, folder="reference")
    assert summary.total == 2 and summary.detected_count == 1
    assert [r.name for r in summary.rows] == ["a.png", "b.png"]
    assert summary.skipped == ("bad.jpg",)
    assert summary.mean_confidence == pytest.approx((summary.rows[0].confidence + summary.rows[1].confidence) / 2)
    assert summary.min_confidence == min(r.confidence for r in summary.rows)
    assert summary.config == config_ and summary.elapsed_ms >= 0

def test_evaluate_paths_empty_summary():
    summary = evaluation.evaluate_paths([], config.DetectorConfig())
    assert (summary.total, summary.detected_count) == (0, 0)
    assert summary.mean_confidence is None and summary.min_confidence is None

def test_evaluate_folder_uses_dataset_names(monkeypatch, tmp_path, blue_blob_with_cream):
    import cv2
    folder = tmp_path / "reference"; folder.mkdir()
    cv2.imwrite(str(folder / "ref_2.png"), blue_blob_with_cream)
    cv2.imwrite(str(folder / "ref_10.png"), blue_blob_with_cream)
    monkeypatch.setattr(config, "folder_path", lambda key: folder)
    summary = evaluation.evaluate_folder("reference", config.DetectorConfig())
    assert [r.name for r in summary.rows] == ["reference/ref_2.png", "reference/ref_10.png"]
    assert summary.detected_count == 2

def test_cached_evaluate_folder_caches(monkeypatch):
    runtime.cached_evaluate_folder.clear()
    calls = []
    def fake(folder_key, cfg):
        calls.append((folder_key, cfg))
        return evaluation.evaluate_paths([], cfg, folder=folder_key)
    monkeypatch.setattr(evaluation, "evaluate_folder", fake)
    cfg = config.DetectorConfig()
    first = runtime.cached_evaluate_folder("reference", cfg)
    second = runtime.cached_evaluate_folder("reference", cfg)
    assert first == second and len(calls) == 1
    runtime.cached_evaluate_folder("inference", cfg)
    assert len(calls) == 2
```

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_evaluation.py -v` → FAIL `ModuleNotFoundError: snorlax.evaluation`.

- [ ] **Step 3: Implement `snorlax/evaluation.py` and `snorlax/runtime.py`**

In `evaluation.py` import the config module (`from . import config as config_mod`) and call `config_mod.folder_path` / `config_mod.discover_images` at runtime so monkeypatching works. Iterate with a fresh `SnorlaxDetector(config)`; skip `None` results into `skipped`; compute properties over `rows`. In `runtime.py` import `from . import evaluation` and call `evaluation.evaluate_folder` inside the cached function.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_evaluation.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/evaluation.py snorlax/runtime.py tests/test_evaluation.py
```

---

### Task 5: Camera loop, CLI, and tuner refactor

**Files:**
- Create: `snorlax/camera.py`, `tests/test_camera.py`, `tests/test_cli.py`
- Modify: `main.py` (full refactor), `tune.py` (defaults shared + unused import removed)

**Interfaces:**
- Consumes: `config.DetectorConfig`, `config.discover_images`, `detector.SnorlaxDetector`, `detector.annotate_frame`, `evaluation.evaluate_paths`.
- Produces:
  - `snorlax.camera.CameraDetector(detector: SnorlaxDetector, camera_index: int = 0, frame_skip: int = 2)` with `start() -> None`, `_save_screenshot(frame: np.ndarray) -> None`, `_cleanup() -> None`.
  - `main.main(argv: Sequence[str] | None = None) -> int` (entrypoint `if __name__ == "__main__": raise SystemExit(main())`; exit codes: 0 success/detected, 1 not detected/unreadable/empty reference dir, 2 invalid `--min-confidence` config with stderr `Error: ...`).
  - `tune.BLUE_DEFAULTS = {"h_lower": 85, "h_upper": 135, "s_min": 50, "v_min": 60}` derived from `DetectorConfig()`; `tune.main() -> None`.

- [ ] **Step 1: Write failing tests (`tests/test_camera.py`, `tests/test_cli.py`)**

`tests/test_camera.py` (fake capture class with `isOpened() -> True`, `set(...)`, `read()` yields queued frames then `(False, None)`, `release()`; patch `snorlax.camera.cv2.VideoCapture`, `cv2.imshow`, `cv2.waitKey`, `cv2.imwrite`, `cv2.destroyAllWindows`):
- `test_camera_processes_every_nth_frame_and_quits`: 4 synthetic frames, `frame_skip=2`, stub detector whose `analyze` records call count and returns a simple `DetectionResult` (use real `SnorlaxDetector` on frames or a small stub with `analyze` returning a result built from `SnorlaxDetector().analyze(plain_gray)`); patch `waitKey` to return `ord('q')` on the 4th call; assert `analyze` called 2 times, `cap.released is True`, `imshow` called 4 times.
- `test_camera_screenshot_on_s`: patch `waitKey` to return `ord('s')` then `ord('q')` then... (1 frame read then fails; ensure at least 1 processed), patch `cv2.imwrite` to capture filename; assert filename matches `r"screenshot_\d{8}_\d{6}\.jpg"` and array shape equals frame shape.
- `test_camera_open_failure_exits`: `VideoCapture` returns object with `isOpened() False`; assert `pytest.raises(SystemExit)` with code 1 and message mentions "Could not open camera".
- `test_camera_mirrors_before_analysis`: stub detector records input frame; frame has bright pixel only on left; assert analyzed frame has it on right (mirror before analyze).

`tests/test_cli.py`:
- `test_cli_image_detected_exit_zero`: write `blue_blob_with_cream` PNG to tmp; `assert cli.main(["--image", str(path)]) == 0`; capsys stdout contains "Snorlax Detected".
- `test_cli_image_missing_exit_one`: `cli.main(["--image", "missing.jpg"]) == 1`; err contains "Could not load image".
- `test_cli_use_reference_summary`: tmp dir with two detected PNGs; `cli.main(["--use-reference", "--reference-dir", str(tmp)]) == 0`; stdout contains `"Summary: 2/2 images detected as Snorlax"`.
- `test_cli_use_reference_empty_exit_one`: empty tmp dir → 1; err contains "No images found".
- `test_cli_camera_delegates(monkeypatch)`: patch `main.CameraDetector` capture init kwargs + `start`; `cli.main(["--camera", "--camera-index", "1", "--frame-skip", "3"]) == 0`; assert kwargs `camera_index == 1`, `frame_skip == 3`, `start` called.
- `test_cli_invalid_confidence_exit_two`: `cli.main(["--min-confidence", "1.5"]) == 2`; err contains `"min_confidence"` (or "Error:").
- `test_tune_uses_detector_defaults`: `from tune import BLUE_DEFAULTS; assert BLUE_DEFAULTS == {"h_lower": 85, "h_upper": 135, "s_min": 50, "v_min": 60}`.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_camera.py tests/test_cli.py -v` → FAIL (modules/functions missing).

- [ ] **Step 3: Implement**

- `snorlax/camera.py`: `CameraDetector` preserves original behavior/messages ("Could not open camera", probe indices 0–4 on failure, header print, screenshot print) with these fixes: `frame_skip = max(1, frame_skip)`; read failure → stderr warning + `break` (no infinite loop); mirror frame first (`cv2.flip(frame, 1)`); analyze every Nth processed frame with `frame_index=0`-based check `frame_index % frame_skip == 0` (increment after check or use `(iterations - 1) % frame_skip == 0` so frames 0,2,… are analyzed; test expects 2 analyses for 4 frames at skip 2), reusing last result on skipped frames; FPS tracked with separate `fps_frames` counter and `last_time`, updated once per ≥1.0 s; display via `annotate_frame(frame, result, footer=f"FPS: {fps:.1f}")` on the current (mirrored) frame; keys `q` quit, `s` save `annotate`d display frame with `screenshot_%Y%m%d_%H%M%S.jpg`; cleanup in `finally` (release capture, `destroyAllWindows`, print `\nCamera closed.`).
- `main.py`: argparse flags as spec (`--image/-i`, `--reference-dir/-r` default `"data/reference"`, `--use-reference`, `--min-confidence` default 0.30, `--camera/-c`, `--camera-index` default 0, `--frame-skip` default 2). Build `DetectorConfig` catching `ValueError` → stderr `Error: {exc}` + return 2. Branches: camera (construct `CameraDetector(detector=..., camera_index=..., frame_skip=...).start()`, return 0); `--use-reference` (`discover_images(Path(args.reference_dir))`; empty → stderr + 1; print each row `f"{row.name}: {row.message}"` and skipped names, then `f"Summary: {detected_count}/{total} images detected as Snorlax"`, return 0); `--image` (`analyze_path`; None → stderr `f"Could not load image: {args.image}"` + 1; print message; return 0 if detected else 1); no args (first reference image in `--reference-dir`, print `No image specified. Testing with reference image: {name}`, same analyze/exit logic; empty → stderr `"No images found. Use --image or --use-reference"` + 1).
- `tune.py`: import `DetectorConfig`; derive `BLUE_DEFAULTS` from a default instance; use it for initial trackbar values and reset trackbar positions; remove unused `sys`; keep trackbars/mask preview/`q`/`r` behavior; final printed values label the matching config fields (`blue_hue_range`, `blue_sat_min`, `blue_val_min`).

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_camera.py tests/test_cli.py -v` → PASS. Run: `uv run ruff check main.py tune.py snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/camera.py tests/test_camera.py tests/test_cli.py main.py tune.py
```

---

### Task 6: `snorlax/session.py`

**Files:**
- Create: `snorlax/session.py`, `tests/test_session.py`

**Interfaces:**
- Consumes: `config.DetectorConfig`, `config.discover_images`, `config.REFERENCE_DIR`, `config.relative_name`.
- Produces:
  - Key constants: `MIN_CONFIDENCE`, `BLUE_HUE_RANGE`, `BLUE_SAT_MIN`, `BLUE_VAL_MIN`, `CREAM_SAT_MAX`, `CREAM_VAL_MIN`, `MIN_BLOB_AREA_RATIO`, `MORPH_KERNEL_SIZE`, `DETECT_SOURCE`, `DATASET_SELECTION`, `LAST_RESULT`, `BATCH_FOLDER`, `BATCH_RESULT`, `LIVE_SETTINGS`, `LIVE_CALLBACK`.
  - Source/folder labels: `SOURCE_UPLOAD = "Upload image"`, `SOURCE_CAMERA = "Camera snapshot"`, `SOURCE_DATASET = "Dataset image"`, `SOURCE_OPTIONS = (SOURCE_UPLOAD, SOURCE_CAMERA, SOURCE_DATASET)`, `FOLDER_REFERENCE = "Reference"`, `FOLDER_INFERENCE = "Inference"`, `FOLDER_OPTIONS = (FOLDER_REFERENCE, FOLDER_INFERENCE)`, `FOLDER_KEYS = {FOLDER_REFERENCE: "reference", FOLDER_INFERENCE: "inference"}`.
  - `default_state() -> dict[str, Any]`: 8 config defaults from `DetectorConfig()`, `DETECT_SOURCE: SOURCE_UPLOAD`, `DATASET_SELECTION: _default_selection()` (first `relative_name` of reference images or `None`), `LAST_RESULT: None`, `BATCH_FOLDER: FOLDER_REFERENCE`, `BATCH_RESULT: None`.
  - `init_state(state: MutableMapping[str, Any]) -> None`; `init_session_state() -> None`.
  - `config_from_state(state: Mapping[str, Any]) -> DetectorConfig` (normalizes inverted hue tuple by swapping; converts numeric types; passes through `DetectorConfig` validation).
  - `current_config() -> DetectorConfig`; `is_default_config(config: DetectorConfig) -> bool`.
  - `reset_settings(state: MutableMapping[str, Any] | None = None) -> None` (restores only the 8 config keys to defaults).
  - `set_dataset_selection(name: str, state: MutableMapping[str, Any] | None = None) -> None` (sets `DATASET_SELECTION` and `DETECT_SOURCE = SOURCE_DATASET`).
  - `class LiveSettings`: `__init__(self, config: DetectorConfig)`, `update(self, config: DetectorConfig) -> None`, `snapshot(self) -> DetectorConfig` using `threading.Lock`.
  - `get_live_holder() -> LiveSettings` (creates/stores once in `st.session_state[LIVE_SETTINGS]`, initialized from `current_config()`).

- [ ] **Step 1: Write failing tests (`tests/test_session.py`)**

```python
import threading
import pytest
from snorlax import config, session

def test_default_state_and_init_state(monkeypatch):
    monkeypatch.setattr(config, "discover_images", lambda folder: [config.REFERENCE_DIR / "ref_1.jpg"])
    state = session.default_state()
    assert state[session.MIN_CONFIDENCE] == 0.30
    assert state[session.BLUE_HUE_RANGE] == (85, 135)
    assert state[session.DETECT_SOURCE] == session.SOURCE_UPLOAD
    assert state[session.DATASET_SELECTION] == "reference/ref_1.jpg"
    assert state[session.BATCH_FOLDER] == session.FOLDER_REFERENCE
    target = {session.MIN_CONFIDENCE: 0.55}
    session.init_state(target)
    assert target[session.MIN_CONFIDENCE] == 0.55
    assert target[session.DETECT_SOURCE] == session.SOURCE_UPLOAD

def test_config_from_state_roundtrip_and_inverted_hue():
    state = session.default_state()
    assert session.config_from_state(state) == config.DetectorConfig()
    state[session.MIN_CONFIDENCE] = 0.6
    state[session.BLUE_HUE_RANGE] = (150, 100)
    cfg = session.config_from_state(state)
    assert cfg.min_confidence == 0.6 and cfg.blue_hue_range == (100, 150)
    assert session.is_default_config(config.DetectorConfig()) is True
    assert session.is_default_config(config.DetectorConfig(min_confidence=0.5)) is False

def test_reset_settings_only_touches_config_keys():
    state = session.default_state()
    state[session.MIN_CONFIDENCE] = 0.6; state[session.BLUE_HUE_RANGE] = (100, 150)
    state[session.LAST_RESULT] = "keep"; state[session.DETECT_SOURCE] = session.SOURCE_DATASET
    session.reset_settings(state)
    assert state[session.MIN_CONFIDENCE] == 0.30 and state[session.BLUE_HUE_RANGE] == (85, 135)
    assert state[session.LAST_RESULT] == "keep"
    assert state[session.DETECT_SOURCE] == session.SOURCE_DATASET

def test_set_dataset_selection_and_live_settings():
    state = {session.DETECT_SOURCE: session.SOURCE_UPLOAD, session.DATASET_SELECTION: None}
    session.set_dataset_selection("inference/inf_1.jpg", state)
    assert state[session.DATASET_SELECTION] == "inference/inf_1.jpg"
    assert state[session.DETECT_SOURCE] == session.SOURCE_DATASET
    holder = session.LiveSettings(config.DetectorConfig())
    assert holder.snapshot() == config.DetectorConfig()
    updated = config.DetectorConfig(min_confidence=0.5)
    holder.update(updated)
    assert holder.snapshot() == updated
    errors = []
    def worker():
        try:
            for i in range(200):
                holder.update(config.DetectorConfig(min_confidence=(i % 10) / 10))
                holder.snapshot()
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads: t.start()
    for t in threads: t.join()
    assert errors == []
```

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_session.py -v` → FAIL `ModuleNotFoundError: snorlax.session`.

- [ ] **Step 3: Implement `snorlax/session.py`**

Use `from . import config as config_mod` in `_default_selection()` / `set_dataset_selection` so monkeypatching works (`_default_selection` calls `config_mod.discover_images(config_mod.REFERENCE_DIR)` and returns `config_mod.relative_name(first)` or `None`). `config_from_state` reads all 8 keys, normalizes hue `(min(a,b), max(a,b))`, casts floats/ints, returns `DetectorConfig(...)`. `init_session_state` wraps `init_state(st.session_state)`. `get_live_holder` uses `st.session_state`.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_session.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/session.py tests/test_session.py
```

---

### Task 7: `snorlax/ui.py`

**Files:**
- Create: `snorlax/ui.py`, `tests/test_ui.py`

**Interfaces:**
- Consumes: `config` constants/`DetectorConfig`, `detector.ScoreBreakdown`, `imaging.mask_to_rgb`.
- Produces:
  - `format_confidence(value: float) -> str` (`"61.8%"`)
  - `format_elapsed_ms(ms: float) -> str` (`"42 ms"` under 1000 ms, `"1.45 s"` otherwise)
  - `format_delta(margin: float) -> str` (`"+31.8 pts"`, `"-12.0 pts"`, `"+0.0 pts"`)
  - `score_rows(breakdown: ScoreBreakdown) -> list[dict[str, Any]]` rows with columns `Component, Weight, Score, Weighted, Detail` in `WEIGHT_ORDER`; labels `Cream center, Aspect ratio, Fill ratio, Circularity, Blue border`; `Weighted == weight * score`; `Detail` shows the corresponding raw metric to 2 decimals (`cream ratio 0.42`, `aspect ratio 0.90`, `fill ratio 0.78`, `circularity 0.95`, `blue border 0.80`).
  - `scoring_table_rows() -> list[dict[str, Any]]` (5 rows: `Component, Weight, "Full score at", "What it checks"` built from `SCORING_WEIGHTS`/caps constants; weights match `SCORING_WEIGHTS`).
  - `penalty_lines() -> list[str]` (3 lines built from penalty constants; rendered forms like `"Aspect ratio < 0.35 → score ×0.3"`, `"Cream ratio < 0.15 → score ×0.2"`, `"Scattered blue (blob/blue ratio < 0.30) → score ×0.8"`).
  - `status_badge(detected: bool) -> None` (`st.badge` green `Detected` `:material/check_circle:` / red `Not detected` `:material/cancel:`).
  - `render_header_badges(config: DetectorConfig, counts: dict[str, int]) -> None` (horizontal container: `Threshold {min_confidence:.2f}` icon `:material/target:`; `{ref} reference · {inf} inference` icon `:material/photo_library:`; `Default HSV` green / `Custom HSV` orange icon `:material/tune:`, comparing to `DetectorConfig()`).
  - `render_score_breakdown(breakdown: ScoreBreakdown | None) -> None` (caption `"No qualifying blue blob found."` when None; else dataframe of `score_rows` with `Score` ProgressColumn min 0 max 1, Weight/Weighted NumberColumns, penalties caption `"Penalties applied: …"` or `"No penalties applied."`).
  - `render_masks(blue_mask: np.ndarray, cream_mask: np.ndarray) -> None` (2 columns with captions `Blue mask` / `Cream mask`, images via `imaging.mask_to_rgb(..., width="stretch")`).

- [ ] **Step 1: Write failing tests (`tests/test_ui.py`)**

```python
import pytest
from snorlax import config, ui
from snorlax.detector import ScoreBreakdown

def _breakdown():
    components = {"cream": 0.8, "aspect": 0.9, "fill": 0.7, "circularity": 0.6, "border": 0.5}
    metrics = {"cream_ratio": 0.42, "aspect_ratio": 0.90, "fill_ratio": 0.78, "circularity": 0.95,
               "border_score": 0.80, "area_ratio": 0.1, "blue_ratio": 0.12}
    base = sum(config.SCORING_WEIGHTS[k] * components[k] for k in components)
    return ScoreBreakdown(total=base, base_score=base, components=components,
                          weights=dict(config.SCORING_WEIGHTS), metrics=metrics, penalties=())

def test_format_helpers():
    assert ui.format_confidence(0.6182) == "61.8%"
    assert ui.format_elapsed_ms(42.4) == "42 ms"
    assert ui.format_elapsed_ms(1450) == "1.45 s"
    assert ui.format_delta(0.318) == "+31.8 pts"
    assert ui.format_delta(-0.12) == "-12.0 pts"
    assert ui.format_delta(0.0) == "+0.0 pts"

def test_score_rows_values_and_order():
    rows = ui.score_rows(_breakdown())
    assert [r["Component"] for r in rows] == ["Cream center", "Aspect ratio", "Fill ratio", "Circularity", "Blue border"]
    assert rows[0]["Weight"] == 0.30 and rows[0]["Score"] == 0.8
    assert rows[0]["Weighted"] == pytest.approx(0.24)
    assert "0.42" in rows[0]["Detail"] and "0.90" in rows[1]["Detail"]

def test_scoring_and_penalty_tables_match_constants():
    rows = ui.scoring_table_rows()
    assert len(rows) == 5
    assert [r["Weight"] for r in rows] == [config.SCORING_WEIGHTS[k] for k in ("cream", "aspect", "fill", "circularity", "border")]
    assert any("0.70" in str(r["Full score at"]) for r in rows)
    lines = ui.penalty_lines()
    assert len(lines) == 3
    assert any("0.35" in line and "0.3" in line for line in lines)
    assert any("0.15" in line and "0.2" in line for line in lines)
    assert any("0.30" in line and "0.8" in line for line in lines)
```

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_ui.py -v` → FAIL `ModuleNotFoundError: snorlax.ui`.

- [ ] **Step 3: Implement `snorlax/ui.py`**

Implement the pure helpers first, then thin Streamlit renderers using native widgets/badges only. No CSS. `render_score_breakdown` column config: verify ProgressColumn `format` in Streamlit 1.68 at implementation time (use `st.column_config.ProgressColumn("Score", min_value=0, max_value=1, format="percent")` if accepted, else `"%.0f%%"`-style that renders; the test only requires the dataframe to build without error in AppTest).

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_ui.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/ui.py tests/test_ui.py
```

---

### Task 8: Detect view (`snorlax/views/detect.py`)

**Files:**
- Create: `snorlax/views/__init__.py`, `snorlax/views/detect.py`, `tests/test_views_detect.py`

**Interfaces:**
- Consumes: `config`, `imaging`, `detector`, `session`, `ui`.
- Produces:
  - `@dataclass class DetectionPayload`: `source_label: str`, `config: DetectorConfig`, `detected: bool`, `confidence: float`, `message: str`, `breakdown: ScoreBreakdown | None`, `elapsed_ms: float`, `annotated_rgb: np.ndarray` (display-resized RGB), `blue_mask: np.ndarray` (display-resized), `cream_mask: np.ndarray`.
  - `build_payload(source_label: str, image_bgr: np.ndarray, config: DetectorConfig) -> DetectionPayload` (analyzes, converts annotated BGR→RGB, resizes annotated + masks to ≤1280 px via `imaging.resize_for_display`).
  - `load_upload_payload(data: bytes, filename: str, config: DetectorConfig) -> DetectionPayload | None` (`None` when `decode_image_bytes` returns None).
  - `render() -> None` implementing the spec's Detect page (two columns [5, 6], input card with segmented source + upload/camera/dataset widgets + previews, primary `Detect Snorlax` button, result card with annotated image, status/confidence/threshold badges, margin caption, stale caption when `payload.config != session.current_config()`, score breakdown and debug masks expanders).

- [ ] **Step 1: Write failing tests (`tests/test_views_detect.py`)**

Unit tests:
```python
def test_build_payload_display_resizes(blue_blob_with_cream):
    from snorlax import config
    from snorlax.views.detect import build_payload
    big = cv2.resize(blue_blob_with_cream, (2560, 1920))
    payload = build_payload("big", big, config.DetectorConfig())
    assert max(payload.annotated_rgb.shape[:2]) <= 1280
    assert max(payload.blue_mask.shape[:2]) <= 1280
    assert payload.annotated_rgb.shape[2] == 3
    assert payload.detected is True

def test_load_upload_payload_corrupt_returns_none():
    from snorlax import config
    from snorlax.views.detect import load_upload_payload
    assert load_upload_payload(b"not an image", "x.jpg", config.DetectorConfig()) is None
```

AppTest tests (`AppTest.from_string("from snorlax.views.detect import render\nrender()")`, seed `app.session_state` before `run()`):
- `test_detect_renders_empty_state`: default state seeded (or let `render()` init); run → no `app.exception`; button with label `"Detect Snorlax"` present; result empty caption present.
- `test_detect_runs_dataset_image`: seed `DETECT_SOURCE = "Dataset image"`, `DATASET_SELECTION = "reference/ref_1.jpg"`, other defaults via `session.default_state()`; run; click `Detect Snorlax` button (find by label) → run; assert no exception; `app.session_state[session.LAST_RESULT]` is `DetectionPayload` with `detected is True`, `breakdown is not None`, `source_label == "reference/ref_1.jpg"`.
- `test_detect_no_input_warns`: default source Upload image, no file; click Detect → run; assert warning contains `"Upload an image, take a snapshot, or pick a dataset image first."`; `LAST_RESULT` is None.
- `test_detect_stale_caption`: seed `LAST_RESULT = build_payload("x", blue_blob_with_cream, DetectorConfig())`, set `MIN_CONFIDENCE = 0.55`; run; assert no exception and rendered captions contain `"Settings changed since this result"` (inspect `app.caption` or markdown values; confirm AppTest element type for caption during implementation).

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_views_detect.py -v` → FAIL `ModuleNotFoundError: snorlax.views`.

- [ ] **Step 3: Implement `snorlax/views/__init__.py` and `snorlax/views/detect.py`**

Key behavior: call `session.init_state(st.session_state)` first; build `config = session.current_config()`. Source handling as spec: upload (`st.file_uploader("Upload a Snorlax image", type=["jpg", "jpeg", "png", "webp", "bmp"])`, decode via `imaging.decode_image_bytes`, error text `"Could not read this image. Try a JPG, PNG, WebP, or BMP file."`, preview + dimensions caption), camera (`st.camera_input("Take a snapshot")` + caption `"For continuous detection, open the Live camera page."`), dataset (`st.selectbox("Choose a dataset image", options, key=session.DATASET_SELECTION)` where options are all `reference/...` then `inference/...` display names; repair invalid/missing stored selection to `options[0]` before creating the widget; preview via `imaging.load_image_bgr` + resize + `st.image`; missing/invalid file → error). Dataset options built via `config.dataset_paths()` order reference then inference and `relative_name`. Button click stores `build_payload(...)` in `st.session_state[session.LAST_RESULT]`; warning when no input. Result card renders payload as specified (annotated image, caption `"{source_label} · analyzed in {elapsed}"`, badges row using `ui.status_badge` + `st.badge` confidence/threshold, margin caption using `ui.format_delta(payload.confidence - payload.config.min_confidence)`, stale caption, `st.expander("Score breakdown", icon=":material/analytics:")` → `ui.render_score_breakdown`, `st.expander("Debug masks", icon=":material/layers:")` → `ui.render_masks`).

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_views_detect.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/views/__init__.py snorlax/views/detect.py tests/test_views_detect.py
```

---

### Task 9: Live camera view (`snorlax/views/live.py`)

**Files:**
- Create: `snorlax/views/live.py`, `tests/test_live.py`

**Interfaces:**
- Consumes: `detector.SnorlaxDetector`, `session.LiveSettings`, `session.get_live_holder`, `streamlit_webrtc.webrtc_streamer`, `av.VideoFrame`.
- Produces:
  - `make_video_callback(holder: LiveSettings) -> Callable[[av.VideoFrame], av.VideoFrame]`: snapshots config, caches `SnorlaxDetector(config)` keyed by config equality, converts `frame.to_ndarray(format="bgr24")`, mirrors horizontally (`cv2.flip(image, 1)`), analyzes, returns `av.VideoFrame.from_ndarray(result.annotated_frame, format="bgr24")`; on any exception logs via `logging.getLogger(__name__).exception("Live frame processing failed")` and returns the original `frame`.
  - `render() -> None`: seeds session state, gets/updates holder, creates/caches stable callback in `st.session_state[session.LIVE_CALLBACK]`, renders subheader `"Live camera"`, instructions caption, security caption (`"Camera access requires localhost or HTTPS..."`), calls `webrtc_streamer(key="snorlax-live", video_frame_callback=callback, media_stream_constraints={"video": True, "audio": False}, async_processing=True)` (module-level imported name so tests monkeypatch `snorlax.views.live.webrtc_streamer`), and fallback caption mentioning `uv run python main.py --camera`.

- [ ] **Step 1: Write failing tests (`tests/test_live.py`)**

```python
import logging
import av
import cv2
import numpy as np
from snorlax import config, session
from snorlax.views import live

def _frame():
    arr = np.zeros((120, 160, 3), dtype=np.uint8)
    return av.VideoFrame.from_ndarray(arr, format="bgr24")

def test_callback_returns_annotated_video_frame():
    holder = session.LiveSettings(config.DetectorConfig())
    callback = live.make_video_callback(holder)
    out = callback(_frame())
    assert isinstance(out, av.VideoFrame)
    arr = out.to_ndarray(format="bgr24")
    assert arr.shape == (120, 160, 3)

def test_callback_rebuilds_detector_only_on_config_change(monkeypatch):
    created = []
    real = live.SnorlaxDetector
    def factory(cfg):
        created.append(cfg); return real(cfg)
    monkeypatch.setattr(live, "SnorlaxDetector", factory)
    holder = session.LiveSettings(config.DetectorConfig())
    cb = live.make_video_callback(holder)
    cb(_frame()); cb(_frame())
    assert len(created) == 1
    holder.update(config.DetectorConfig(min_confidence=0.5))
    cb(_frame())
    assert len(created) == 2 and created[-1].min_confidence == 0.5

def test_callback_failure_returns_original_frame_and_logs(monkeypatch, caplog):
    class Boom:
        def __init__(self, cfg): pass
        def analyze(self, image): raise RuntimeError("boom")
    monkeypatch.setattr(live, "SnorlaxDetector", Boom)
    holder = session.LiveSettings(config.DetectorConfig())
    cb = live.make_video_callback(holder)
    frame = _frame()
    with caplog.at_level(logging.ERROR):
        out = cb(frame)
    assert out is frame
    assert "Live frame processing failed" in caplog.text

def test_live_render_calls_streamer_with_expected_kwargs(monkeypatch):
    from streamlit.testing.v1 import AppTest
    calls = []
    monkeypatch.setattr(live, "webrtc_streamer", lambda **kwargs: calls.append(kwargs))
    app = AppTest.from_string("from snorlax.views.live import render\nrender()")
    app.run()
    assert not app.exception and len(calls) == 1
    assert calls[0]["key"] == "snorlax-live"
    assert calls[0]["media_stream_constraints"] == {"video": True, "audio": False}
    assert calls[0]["async_processing"] is True
    assert callable(calls[0]["video_frame_callback"])
    app.run()
    assert calls[1]["video_frame_callback"] is calls[0]["video_frame_callback"]
```

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_live.py -v` → FAIL `ModuleNotFoundError: snorlax.views.live`.

- [ ] **Step 3: Implement `snorlax/views/live.py`**

Top-level imports: `logging`, `cv2`, `av`, `streamlit as st`, `from streamlit_webrtc import webrtc_streamer`, `from .. import session`, `from ..detector import SnorlaxDetector`. In `render()` create holder via `session.get_live_holder()`, `holder.update(session.current_config())`, reuse cached callback from `st.session_state.get(session.LIVE_CALLBACK)` or create/store it. Note `av.VideoFrame` import works on Python 3.14 (verified). Do not call `st.*` inside the callback.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_live.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/views/live.py tests/test_live.py
```

---

### Task 10: Dataset view (`snorlax/views/dataset.py`)

**Files:**
- Create: `snorlax/views/dataset.py`, `tests/test_views_dataset.py`

**Interfaces:**
- Consumes: `config`, `evaluation.EvaluationSummary`/`ImageEvaluation`, `runtime.cached_evaluate_folder`, `session`, `ui`.
- Produces:
  - `rows_from_summary(summary: EvaluationSummary) -> list[dict[str, Any]]` rows with keys `Image, Detected, Confidence, Aspect, Fill, Circularity, Cream, Border, Area, Analysis ms` (ratio fields `None` when `breakdown is None`).
  - `render() -> None` implementing the spec's Dataset page: header, 4 metrics (`Reference images`, `Inference images`, `Threshold`, `Last evaluation`), batch evaluation section (segmented `Folder` key `BATCH_FOLDER` mapping via `FOLDER_KEYS`, primary `Run evaluation` icon `:material/play_arrow:` storing `runtime.cached_evaluate_folder(folder_key, config)` in `BATCH_RESULT`, disabled when no images, warning if clicked with none), stored-results view only when `stored.folder == folder_key` (otherwise caption `"No evaluation yet for this folder."`), stale badge/caption when `stored.config != config`, summary badges (`X/Y detected` green/orange, `Mean confidence`, `Min confidence`, `Elapsed`), skipped caption, results dataframe with column configs (`ProgressColumn` confidence 0–1, `NumberColumn` ratios `%.3f`, `%d` ms; `hide_index=True`, `width="stretch"`), inspect section with `selectbox("Inspect an image", names, key=session.DATASET_SELECTION)` (repair selection if not in names) and `Open in Detect` button setting `session.set_dataset_selection(name)` then `st.switch_page("app_pages/detect.py")` wrapped in try/except with caption fallback `"Image selected. Open the Detect page from the top navigation."`.

- [ ] **Step 1: Write failing tests (`tests/test_views_dataset.py`)**

Unit test `rows_from_summary`:
```python
def test_rows_from_summary_maps_breakdown_and_none():
    from snorlax import config, evaluation
    from snorlax.detector import SnorlaxDetector
    from snorlax.views.dataset import rows_from_summary
    detector = SnorlaxDetector(config.DetectorConfig())
    synthetic = SnorlaxDetector().analyze(blue_blob_with_cream)
    plain = SnorlaxDetector().analyze(plain_gray)
    summary = evaluation.EvaluationSummary(
        folder="reference", config=config.DetectorConfig(),
        rows=(
            evaluation.ImageEvaluation("a.png", "a.png", synthetic.detected, synthetic.confidence,
                                       synthetic.message, synthetic.breakdown, 5.0),
            evaluation.ImageEvaluation("b.png", "b.png", plain.detected, plain.confidence,
                                       plain.message, plain.breakdown, 5.0),
        ),
        skipped=(), elapsed_ms=10.0,
    )
    rows = rows_from_summary(summary)
    assert rows[0]["Image"] == "a.png" and rows[0]["Detected"] is True
    assert rows[0]["Cream"] == pytest.approx(synthetic.breakdown.metrics["cream_ratio"])
    assert rows[0]["Analysis ms"] == pytest.approx(5.0)
    assert rows[1]["Aspect"] is None and rows[1]["Border"] is None
```

AppTest tests via `AppTest.from_string("from snorlax.views.dataset import render\nrender()")` with seeded session state:
- `test_dataset_renders_inventory`: run; no exception; subheader `"Dataset"`; metrics include Reference images 25 and Inference images 2 (from real `data/`).
- `test_dataset_runs_evaluation_on_inference`: seed `BATCH_FOLDER = "Inference"`; run; click `"Run evaluation"`; run; assert `BATCH_RESULT` in session state is `EvaluationSummary` with `folder == "inference"`, `total == 2`, `detected_count == 2`; dataframe present; badges/captions contain `"2/2 detected"` (check element type during implementation).
- `test_dataset_stale_warning_after_settings_change`: build summary via `runtime.cached_evaluate_folder("inference", DetectorConfig())`; seed `BATCH_RESULT` and `BATCH_FOLDER = "Inference"` and `MIN_CONFIDENCE = 0.55`; run; assert no exception and rendered output mentions `"Settings changed"` (badge/caption/markdown lookup).
- `test_dataset_open_in_detect_handoff`: seed stored inference summary; run; click `"Open in Detect"`; run; assert `session_state[DETECT_SOURCE] == session.SOURCE_DATASET` and `session_state[DATASET_SELECTION]` is one of evaluated names.
- `test_dataset_empty_folder_shows_caption`: monkeypatch `snorlax.config.folder_path` to `lambda key: tmp_path` (empty dir); run; assert no exception and caption `"No images found in this folder."` present; Run evaluation button disabled.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_views_dataset.py -v` → FAIL `ModuleNotFoundError: snorlax.views.dataset`.

- [ ] **Step 3: Implement `snorlax/views/dataset.py`**

Import `from .. import config as config_mod, runtime, session, ui`; call `config_mod.folder_path`, `config_mod.discover_images` dynamically so tests monkeypatch `snorlax.config.folder_path`. Build rows using `breakdown.components`/`breakdown.metrics` per spec. Column config: `ProgressColumn("Confidence", min_value=0.0, max_value=1.0, ...)` (confirm accepted format in Streamlit 1.68; e.g. `format="percent"`), `NumberColumn` ratios `format="%.3f"`, `NumberColumn("Analysis ms", format="%.1f")`. Keep buttons/widths per spec.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_views_dataset.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/views/dataset.py tests/test_views_dataset.py
```

---

### Task 11: Workflow view (`snorlax/views/workflow.py`)

**Files:**
- Create: `snorlax/views/workflow.py`, `tests/test_views_workflow.py`

**Interfaces:**
- Consumes: `config.PARAMETER_INFO`, `config.DetectorConfig`, `session.current_config`, `ui`.
- Produces:
  - `PIPELINE_MERMAID: str` (valid Mermaid `flowchart TD` with nodes Input → HSV → Masks → Dilate → Contours → Area gate → Blob scoring → Penalties → Threshold decision → Annotated result, with detected/not-detected branch).
  - `PIPELINE_STEPS: list[dict[str, str]]` (columns Step, Purpose, Detail; 10 steps).
  - `CONFIDENCE_GUIDE: list[dict[str, str]]` (Range, Meaning; rows for `≥ 60%`, `50–60%`, `30–50%`, `10–30%`, `< 10%`).
  - `settings_rows(config: DetectorConfig) -> list[dict[str, str]]` (Parameter, Current, Default, Description for all 8 `PARAMETER_INFO` entries; hue formatted `"85–135"`, floats 2/3 decimals per parameter, kernel integer).
  - `render() -> None` implementing the spec's Workflow page: subheader `"How detection works"`, explanation, `st.mermaid_chart(PIPELINE_MERMAID, width="stretch")`, caption, subheaders `"Pipeline steps"`, `"Scoring model"` (dataframe from `ui.scoring_table_rows()` + `ui.penalty_lines()` bullets), `"Current detector settings"` (dataframe from `settings_rows`), `"Confidence guide"` (dataframe), `"Limitations"` bullets, horizontal `st.page_link`s to `app_pages/detect.py` and `app_pages/live.py`, source caption.

- [ ] **Step 1: Write failing tests (`tests/test_views_workflow.py`)**

```python
def test_settings_rows_reflect_current_config():
    from snorlax import config
    from snorlax.views.workflow import settings_rows
    rows = settings_rows(config.DetectorConfig(min_confidence=0.55))
    assert len(rows) == 8
    by_param = {r["Parameter"]: r for r in rows}
    assert len(by_param) == 8
    assert any("0.55" in r["Current"] for r in rows)
    assert any("85–135" in r["Current"] for r in rows)

def test_mermaid_and_catalog_content():
    from snorlax.views.workflow import PIPELINE_MERMAID, PIPELINE_STEPS, CONFIDENCE_GUIDE
    assert "flowchart TD" in PIPELINE_MERMAID and "Score" in PIPELINE_MERMAID
    assert len(PIPELINE_STEPS) == 10 and {"Step", "Purpose", "Detail"} <= set(PIPELINE_STEPS[0])
    assert len(CONFIDENCE_GUIDE) == 5
```
AppTest: run `AppTest.from_string("from snorlax.views.workflow import render\nrender()")`; assert no exception; subheaders include `"How detection works"`, `"Scoring model"`, `"Current detector settings"`; at least 4 dataframes present; page links/caption rendered.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_views_workflow.py -v` → FAIL `ModuleNotFoundError: snorlax.views.workflow`.

- [ ] **Step 3: Implement `snorlax/views/workflow.py`**

Populate the exact tables/strings per spec (confidence guide thresholds consistent with configurable default 0.30). `settings_rows` formats values via a small helper (tuple → `"lo–hi"` en-dash, float with up to 3 decimals stripped or fixed `f"{v:.2f}"`/`%.3f`, ints plain). `render()` calls `session.init_state(st.session_state)` first.

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_views_workflow.py -v` → PASS; `uv run ruff check snorlax tests` → clean.

- [ ] **Step 5: Stage**

```bash
git add snorlax/views/workflow.py tests/test_views_workflow.py
```

---

### Task 12: Streamlit shell, theme, page entrypoints, entrypoint smoke tests

**Files:**
- Create: `.streamlit/config.toml`, `streamlit_app.py`, `app_pages/detect.py`, `app_pages/live.py`, `app_pages/dataset.py`, `app_pages/workflow.py`, `tests/test_app_smoke.py`

**Interfaces:**
- Consumes: all `snorlax.views.*.render`, `snorlax.session`, `snorlax.ui`, `snorlax.config`.
- Produces: runnable `streamlit run streamlit_app.py` with top navigation (`Detect`, `Live camera`, `Dataset`, `Workflow`), sidebar settings (threshold slider + advanced popover + reset + dataset counts + workflow link), title/caption/badges, native light/dark theme.

- [ ] **Step 1: Write failing smoke tests (`tests/test_app_smoke.py`)**

Use `ROOT = Path(__file__).resolve().parents[1]`, `APP = ROOT / "streamlit_app.py"`, `AppTest.from_file(APP, default_timeout=60)`:
- `test_entrypoint_boots_with_title_and_navigation`: `app.run()`; no exception; `app.title[0].value == "Snorlax Recognition"`; sidebar slider label `"Confidence threshold"` exists.
- `test_detect_flow_via_entrypoint`: seed `app.session_state[session.DETECT_SOURCE] = session.SOURCE_DATASET`, `app.session_state[session.DATASET_SELECTION] = "reference/ref_1.jpg"`; run; click `"Detect Snorlax"`; run; assert no exception; `LAST_RESULT` payload detected True; dataframe (score breakdown) present.
- `test_all_pages_render_via_navigation`: monkeypatch `snorlax.views.live.webrtc_streamer` to a no-op recorder; run app; `app.switch_page("app_pages/live.py").run()` → no exception & subheader `"Live camera"`; `switch_page("app_pages/dataset.py").run()` → subheader `"Dataset"`; `switch_page("app_pages/workflow.py").run()` → subheader `"How detection works"`.
- `test_reset_settings_restores_defaults`: seed `MIN_CONFIDENCE = 0.55`; run; click `"Reset settings"` button (inside popover; if AppTest can't reach popover contents, seed via `app.session_state` and invoke button; verify popover widgets appear in `app` element tree — confirm during implementation); run; assert `app.session_state[session.MIN_CONFIDENCE] == 0.30`.
- `test_theme_config_has_light_and_dark`: parse `.streamlit/config.toml` with `tomllib`; assert `"light"` and `"dark"` under `theme`, light primary `#1E40AF`, dark background `#0B1220`.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/test_app_smoke.py -v` → FAIL (missing `streamlit_app.py` / config).

- [ ] **Step 3: Implement shell, entrypoints, and theme**

- `app_pages/*.py`: each 3 lines:
```python
from snorlax.views.detect import render

render()
```
(similar for live/dataset/workflow).
- `streamlit_app.py`: exact shell from spec Section 6.1 (page config, `session.init_session_state()`, sidebar slider keyed `session.MIN_CONFIDENCE` with bounds 0.05–0.95 step 0.05, advanced popover with all 7 remaining config widgets keyed to session constants and matching `PARAMETER_INFO` bounds/steps, caption, reset button calling `session.reset_settings()` + `st.toast` + `st.rerun()`, dataset counts caption, workflow `st.page_link`; title, caption, `ui.render_header_badges(current, counts)`; `st.navigation(pages, position="top")` + `page.run()`).
- `.streamlit/config.toml`: exact values from spec Section 6.2 (shared theme with font/heading/code Google Fonts + chart colors, `[theme.light]`, `[theme.dark]`, `[theme.light.sidebar]`, `[theme.dark.sidebar]`, `[server] maxUploadSize = 50`, `[browser] gatherUsageStats = false`).

- [ ] **Step 4: Run tests + lint**

Run: `uv run pytest tests/test_app_smoke.py -v` → PASS; `uv run ruff check .` → clean (note ruff excludes `.agents`, `reference_revamp_3`, but old `src/` still exists until Task 13 — if old code triggers lint, either fix by deleting in Task 13 first? Keep `src/` excluded temporarily? No: old src/detector.py unused imports? It has none flagged probably except maybe E501? We'll see; if old files fail ruff, remove them now as part of Task 13 ordering — acceptable to swap Task 13 cleanup before final ruff). Run `uv run ruff check snorlax app_pages streamlit_app.py tests main.py tune.py` for this task's gate.

- [ ] **Step 5: Stage**

```bash
git add .streamlit/config.toml streamlit_app.py app_pages/detect.py app_pages/live.py app_pages/dataset.py app_pages/workflow.py tests/test_app_smoke.py
```

---

### Task 13: Legacy cleanup, README rewrite, final gates

**Files:**
- Delete: `app.py`, `src/__init__.py`, `src/detector.py`, `src/camera.py`, `requirements.txt`, `src/__pycache__` leftovers (untracked ignored, not needed)
- Modify: `README.md` (full rewrite), `docs/superpowers/specs/2026-12-17-snorlax-streamlit-revamp-design.md` (only if small wording drift like dataset None-cell rendering needs alignment)

- [ ] **Step 1: Remove legacy files**

```bash
git rm -q app.py src/__init__.py src/detector.py src/camera.py requirements.txt
```
(If any path was already removed/moved, skip it.) Confirm `git status --short` shows these deleted staged and no unexpected paths.

- [ ] **Step 2: Rewrite `README.md` for Streamlit + Community Cloud**

Follow the spec's Sections 3, 13, 14: title/overview, how it works (blob-centric HSV, Mermaid diagram or text, scoring/confidence guide), features/pages table (Detect, Live camera, Dataset, Workflow), quick start (`uv sync`, `uv run streamlit run streamlit_app.py`, no credentials, Python 3.14), CLI usage (`--image`, `--use-reference`, `--camera`, `--camera-index`, `--frame-skip`, `--min-confidence`, exit codes, camera keys `q`/`s`), tuner (`uv run python tune.py`), testing/linting (`uv run pytest`, `uv run ruff check .`), project structure matching final layout, deployment on Streamlit Community Cloud (entry point `streamlit_app.py`, Python 3.14, `uv.lock`, no secrets; static detection fine; live camera needs HTTPS + WebRTC relay/TURN like Cloudflare Realtime TURN or Twilio env credentials supported by `streamlit-webrtc`), limitations, tech stack. Remove all Gradio/HF Spaces YAML frontmatter and references.

- [ ] **Step 3: Final gates**

Run:
```bash
uv run ruff check .
uv run pytest -q
```
Expected: ruff no errors; all tests pass.

Headless boot smoke:
```bash
uv run python -c "import subprocess, sys, time, urllib.request
p = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', 'streamlit_app.py', '--server.headless', 'true', '--server.port', '8501'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
try:
    for _ in range(40):
        try:
            body = urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=2).read().decode()
            if body.strip() == 'ok':
                print('HEALTH_OK'); break
        except Exception:
            time.sleep(0.5)
    else:
        raise SystemExit('Streamlit did not become healthy')
finally:
    p.terminate()
"
```
Expected: prints `HEALTH_OK` and exits 0.

Also grep for leftover legacy references in application code/docs:
```bash
rg -n "gradio|Gradio|huggingface|Hugging Face|app_file|sdk_version" --glob '!reference_revamp_3/**' --glob '!.agents/**' --glob '!other/**' --glob '!error/**' --glob '!docs/superpowers/**'
```
Expected: no matches (README has the intentional Community Cloud section and no Gradio/HF references; docs spec mentions migration only as history — if the grep hits spec docs intentionally, limit to app files).

- [ ] **Step 4: Stage final changes (no commit)**

```bash
git add README.md
```
Confirm `git status --short` contains only intended staged files; leave `reference_revamp_3/` and pre-existing user modifications untouched. Report to the user the summary, gate results, manual live checks they should run (browser theme/pages, real webcam Live start/stop + threshold change, CLI camera/tuner), and that changes are staged but uncommitted.

---

## Self-Review Checklist (completed by planner)

- Spec coverage: every spec section maps to a task (config/imaging/detector/evaluation/runtime → Tasks 1–4; camera/CLI/tuner → Task 5; session → Task 6; ui → Task 7; Detect/Live/Dataset/Workflow → Tasks 8–11; shell/theme/app_pages/smoke → Task 12; cleanup/README/deployment/gates → Task 13).
- Type consistency: `DetectorConfig`, `ScoreBreakdown`, `DetectionResult`, `EvaluationSummary`, `LiveSettings`, `DetectionPayload`, and session key names are defined once and reused verbatim.
- Review Focus: all six implied failure modes have owning-task tests (Tasks 1, 2, 3, 6, 8, 9).
- No TBD/vague steps; owner-commit constraint respected (stage-only steps throughout).
