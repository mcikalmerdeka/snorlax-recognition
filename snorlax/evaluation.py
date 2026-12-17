"""Pure folder evaluation over the Snorlax detector."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from . import config as config_mod
from .config import DetectorConfig
from .detector import ScoreBreakdown, SnorlaxDetector


@dataclass(frozen=True)
class ImageEvaluation:
    """Summary of analyzing one image file."""

    name: str
    path: str
    detected: bool
    confidence: float
    message: str
    breakdown: ScoreBreakdown | None
    elapsed_ms: float


@dataclass(frozen=True)
class EvaluationSummary:
    """Results of evaluating a list of images with one config."""

    folder: str
    config: DetectorConfig
    rows: tuple[ImageEvaluation, ...]
    skipped: tuple[str, ...]
    elapsed_ms: float

    @property
    def total(self) -> int:
        return len(self.rows)

    @property
    def detected_count(self) -> int:
        return sum(1 for row in self.rows if row.detected)

    @property
    def mean_confidence(self) -> float | None:
        if not self.rows:
            return None
        return sum(row.confidence for row in self.rows) / len(self.rows)

    @property
    def min_confidence(self) -> float | None:
        if not self.rows:
            return None
        return min(row.confidence for row in self.rows)


def evaluate_paths(
    paths: Sequence[Path],
    config: DetectorConfig,
    *,
    folder: str = "",
    name_fn: Callable[[Path], str] | None = None,
) -> EvaluationSummary:
    """Evaluate image files with the given config; unreadable files are skipped."""
    display_name = name_fn or (lambda path: path.name)
    detector = SnorlaxDetector(config)
    started = time.perf_counter()
    rows: list[ImageEvaluation] = []
    skipped: list[str] = []
    for raw_path in paths:
        path = Path(raw_path)
        result = detector.analyze_path(path)
        if result is None:
            skipped.append(display_name(path))
            continue
        rows.append(
            ImageEvaluation(
                name=display_name(path),
                path=str(path),
                detected=result.detected,
                confidence=result.confidence,
                message=result.message,
                breakdown=result.breakdown,
                elapsed_ms=result.elapsed_ms,
            )
        )
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return EvaluationSummary(
        folder=folder,
        config=config,
        rows=tuple(rows),
        skipped=tuple(skipped),
        elapsed_ms=elapsed_ms,
    )


def evaluate_folder(folder_key: str, config: DetectorConfig) -> EvaluationSummary:
    """Evaluate all images in a configured dataset folder."""
    folder = config_mod.folder_path(folder_key)
    paths = config_mod.discover_images(folder)
    return evaluate_paths(
        paths,
        config,
        folder=folder_key,
        name_fn=lambda path: f"{folder_key}/{path.name}",
    )
