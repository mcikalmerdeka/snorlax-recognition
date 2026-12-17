"""Paths, detector configuration, scoring constants, and dataset discovery."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp", ".bmp"})

REFERENCE_DIR = Path("data/reference")
INFERENCE_DIR = Path("data/inference")
DATASET_DIRS: dict[str, Path] = {"reference": REFERENCE_DIR, "inference": INFERENCE_DIR}


@dataclass(frozen=True)
class DetectorConfig:
    """Immutable detector parameters; shared between UI, CLI, and tests."""

    min_confidence: float = 0.30
    blue_hue_range: tuple[int, int] = (85, 135)
    blue_sat_min: int = 50
    blue_val_min: int = 60
    cream_sat_max: int = 80
    cream_val_min: int = 140
    min_blob_area_ratio: float = 0.02
    morph_kernel_size: int = 5

    def __post_init__(self) -> None:
        if not 0.0 <= self.min_confidence <= 1.0:
            raise ValueError("min_confidence must be between 0.0 and 1.0")
        try:
            low, high = self.blue_hue_range
        except (TypeError, ValueError) as exc:
            raise ValueError("blue_hue_range must be a pair of hue bounds") from exc
        if not (0 <= low <= 179 and 0 <= high <= 179):
            raise ValueError("blue_hue_range endpoints must be between 0 and 179")
        if low > high:
            raise ValueError("blue_hue_range lower bound must be <= upper bound")
        for name in ("blue_sat_min", "blue_val_min", "cream_sat_max", "cream_val_min"):
            value = getattr(self, name)
            if not 0 <= value <= 255:
                raise ValueError(f"{name} must be between 0 and 255")
        if not 0.0 <= self.min_blob_area_ratio <= 1.0:
            raise ValueError("min_blob_area_ratio must be between 0.0 and 1.0")
        if self.morph_kernel_size < 1:
            raise ValueError("morph_kernel_size must be at least 1")


# Scoring model constants (reproduce the original detector math exactly).
SCORING_WEIGHTS: dict[str, float] = {
    "cream": 0.30,
    "aspect": 0.25,
    "fill": 0.20,
    "circularity": 0.15,
    "border": 0.10,
}
ASPECT_RAMP_START = 0.30
FILL_FULL_SCORE = 0.70
CIRCULARITY_FULL_SCORE = 0.50
CREAM_CENTER_FRACTION = 0.60
CREAM_FULL_SCORE = 0.40
BORDER_THICKNESS_PX = 3
ASPECT_PENALTY_THRESHOLD = 0.35
ASPECT_PENALTY_FACTOR = 0.30
CREAM_PENALTY_THRESHOLD = 0.15
CREAM_PENALTY_FACTOR = 0.20
SCATTERED_BLOB_RATIO = 0.30
SCATTERED_PENALTY_FACTOR = 0.80


@dataclass(frozen=True)
class ParameterInfo:
    """UI/help metadata for one DetectorConfig field."""

    key: str
    label: str
    default: Any
    min_value: float
    max_value: float
    step: float
    description: str
    advanced: bool


PARAMETER_INFO: tuple[ParameterInfo, ...] = (
    ParameterInfo(
        "min_confidence",
        "Confidence threshold",
        0.30,
        0.05,
        0.95,
        0.05,
        "Minimum blob score required to report a detection.",
        False,
    ),
    ParameterInfo(
        "blue_hue_range",
        "Blue hue range",
        (85, 135),
        0,
        179,
        1,
        "HSV hue range for the Snorlax body (OpenCV 0–179).",
        True,
    ),
    ParameterInfo(
        "blue_sat_min",
        "Blue saturation min",
        50,
        0,
        255,
        1,
        "Minimum saturation for blue; higher excludes gray-blue shadows.",
        True,
    ),
    ParameterInfo(
        "blue_val_min",
        "Blue value min",
        60,
        0,
        255,
        1,
        "Minimum brightness for blue; higher excludes dark clothing.",
        True,
    ),
    ParameterInfo(
        "cream_sat_max",
        "Cream saturation max",
        80,
        0,
        255,
        1,
        "Maximum saturation for the cream belly.",
        True,
    ),
    ParameterInfo(
        "cream_val_min",
        "Cream value min",
        140,
        0,
        255,
        1,
        "Minimum brightness for the cream belly.",
        True,
    ),
    ParameterInfo(
        "min_blob_area_ratio",
        "Minimum blob area",
        0.02,
        0.005,
        0.15,
        0.005,
        "Minimum blob area as a fraction of the image.",
        True,
    ),
    ParameterInfo(
        "morph_kernel_size",
        "Morphology kernel size",
        5,
        1,
        15,
        2,
        "Kernel size for mask cleanup and dilation (use odd values).",
        True,
    ),
)


def natural_sort_key(name: str) -> tuple[tuple[int, int | str], ...]:
    """Sort key comparing numeric runs as integers (ref_2 before ref_10)."""
    parts = re.split(r"(\d+)", name.casefold())
    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in parts if part)


def discover_images(folder: Path) -> list[Path]:
    """Return supported image files in a folder, naturally sorted."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    images = [
        path
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return sorted(images, key=lambda path: natural_sort_key(path.name))


def folder_path(folder_key: str) -> Path:
    """Resolve a dataset folder key ('reference' / 'inference') to its path."""
    if folder_key not in DATASET_DIRS:
        raise ValueError(f"Unknown dataset folder: {folder_key}")
    return DATASET_DIRS[folder_key]


def dataset_paths() -> dict[str, list[Path]]:
    """Return discovered images for every configured dataset folder."""
    return {key: discover_images(path) for key, path in DATASET_DIRS.items()}


def relative_name(path: Path) -> str:
    """Return a display/selection name like 'reference/ref_1.jpg'."""
    path = Path(path)
    return f"{path.parent.name}/{path.name}"


def resolve_dataset_name(name: str) -> Path:
    """Resolve a 'folder/file' dataset name safely to a path."""
    if "\\" in name:
        raise ValueError(f"Invalid dataset name: {name}")
    parts = name.split("/")
    if len(parts) != 2:
        raise ValueError(f"Invalid dataset name: {name}")
    folder, filename = parts
    if folder not in DATASET_DIRS or not filename or filename in {".", ".."} or ".." in filename:
        raise ValueError(f"Invalid dataset name: {name}")
    return DATASET_DIRS[folder] / filename
