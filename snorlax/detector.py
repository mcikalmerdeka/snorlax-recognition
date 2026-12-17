"""Single-pass blob-centric HSV Snorlax detector and annotation helpers."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .config import (
    ASPECT_PENALTY_FACTOR,
    ASPECT_PENALTY_THRESHOLD,
    ASPECT_RAMP_START,
    BORDER_THICKNESS_PX,
    CIRCULARITY_FULL_SCORE,
    CREAM_CENTER_FRACTION,
    CREAM_FULL_SCORE,
    CREAM_PENALTY_FACTOR,
    CREAM_PENALTY_THRESHOLD,
    FILL_FULL_SCORE,
    SCATTERED_BLOB_RATIO,
    SCATTERED_PENALTY_FACTOR,
    SCORING_WEIGHTS,
    DetectorConfig,
)
from .imaging import load_image_bgr

WEIGHT_ORDER = ("cream", "aspect", "fill", "circularity", "border")


@dataclass(frozen=True)
class ScoreBreakdown:
    """Per-component scores, raw ratios, and penalties for the best blob."""

    total: float
    base_score: float
    components: dict[str, float]
    weights: dict[str, float]
    metrics: dict[str, float]
    penalties: tuple[str, ...]


@dataclass
class DetectionResult:
    """Structured result of analyzing one frame."""

    detected: bool
    confidence: float
    message: str
    breakdown: ScoreBreakdown | None
    bbox: tuple[int, int, int, int] | None
    blue_mask: np.ndarray
    cream_mask: np.ndarray
    annotated_frame: np.ndarray
    elapsed_ms: float


@dataclass
class _BlobCandidate:
    score: float
    components: dict[str, float]
    metrics: dict[str, float]
    penalties: list[str]
    bbox: tuple[int, int, int, int]


class SnorlaxDetector:
    """Detects Snorlax candidates with HSV color + blob shape analysis."""

    def __init__(self, config: DetectorConfig | None = None) -> None:
        self.config = config or DetectorConfig()
        size = self.config.morph_kernel_size
        self._kernel = np.ones((size, size), np.uint8)

    def _create_blue_mask(self, hsv: np.ndarray) -> np.ndarray:
        lower = np.array(
            [self.config.blue_hue_range[0], self.config.blue_sat_min, self.config.blue_val_min]
        )
        upper = np.array([self.config.blue_hue_range[1], 255, 255])
        mask = cv2.inRange(hsv, lower, upper)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self._kernel)
        return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self._kernel)

    def _create_cream_mask(self, hsv: np.ndarray) -> np.ndarray:
        lower = np.array([0, 0, self.config.cream_val_min])
        upper = np.array([179, self.config.cream_sat_max, 255])
        return cv2.inRange(hsv, lower, upper)

    def _score_blob(
        self,
        contour: np.ndarray,
        frame_shape: tuple[int, int],
        blue_mask: np.ndarray,
        cream_mask: np.ndarray,
    ) -> _BlobCandidate | None:
        height, width = frame_shape
        frame_area = height * width
        area = cv2.contourArea(contour)
        area_ratio = area / frame_area if frame_area else 0.0
        if area_ratio < self.config.min_blob_area_ratio:
            return None

        x, y, bw, bh = cv2.boundingRect(contour)
        max_side = max(bw, bh)
        aspect_ratio = min(bw, bh) / max_side if max_side > 0 else 0.0
        aspect_score = max(0.0, (aspect_ratio - ASPECT_RAMP_START) / (1.0 - ASPECT_RAMP_START))

        bbox_area = bw * bh
        fill_ratio = area / bbox_area if bbox_area > 0 else 0.0
        fill_score = min(fill_ratio / FILL_FULL_SCORE, 1.0)

        perimeter = cv2.arcLength(contour, True)
        circularity = (4.0 * np.pi * area) / (perimeter**2) if perimeter > 0 else 0.0
        circ_score = min(circularity / CIRCULARITY_FULL_SCORE, 1.0)

        cream_ratio, cream_score = self._cream_center_score(
            x, y, bw, bh, width, height, cream_mask
        )
        border_score = self._blue_border_score(x, y, bw, bh, blue_mask)

        components = {
            "cream": cream_score,
            "aspect": aspect_score,
            "fill": fill_score,
            "circularity": circ_score,
            "border": border_score,
        }
        score = sum(SCORING_WEIGHTS[key] * components[key] for key in WEIGHT_ORDER)
        penalties: list[str] = []
        if aspect_ratio < ASPECT_PENALTY_THRESHOLD:
            score *= ASPECT_PENALTY_FACTOR
            penalties.append(f"aspect ×{ASPECT_PENALTY_FACTOR:.1f}")
        if cream_ratio < CREAM_PENALTY_THRESHOLD:
            score *= CREAM_PENALTY_FACTOR
            penalties.append(f"cream ×{CREAM_PENALTY_FACTOR:.1f}")

        metrics = {
            "area_ratio": area_ratio,
            "aspect_ratio": aspect_ratio,
            "fill_ratio": fill_ratio,
            "circularity": circularity,
            "cream_ratio": cream_ratio,
            "border_score": border_score,
        }
        return _BlobCandidate(score, components, metrics, penalties, (x, y, bw, bh))

    @staticmethod
    def _cream_center_score(
        x: int,
        y: int,
        bw: int,
        bh: int,
        width: int,
        height: int,
        cream_mask: np.ndarray,
    ) -> tuple[float, float]:
        center_x = x + bw // 2
        center_y = y + bh // 2
        cw = max(int(bw * CREAM_CENTER_FRACTION), 10)
        ch = max(int(bh * CREAM_CENTER_FRACTION), 10)
        x1, y1 = max(0, center_x - cw // 2), max(0, center_y - ch // 2)
        x2, y2 = min(width, center_x + cw // 2), min(height, center_y + ch // 2)
        center_area = (x2 - x1) * (y2 - y1)
        cream_pixels = cv2.countNonZero(cream_mask[y1:y2, x1:x2])
        cream_ratio = cream_pixels / center_area if center_area > 0 else 0.0
        return cream_ratio, min(cream_ratio / CREAM_FULL_SCORE, 1.0)

    @staticmethod
    def _blue_border_score(x: int, y: int, bw: int, bh: int, blue_mask: np.ndarray) -> float:
        blob_blue = blue_mask[y : y + bh, x : x + bw]
        border_mask = np.zeros((bh, bw), dtype=np.uint8)
        cv2.rectangle(border_mask, (0, 0), (bw - 1, bh - 1), 255, BORDER_THICKNESS_PX)
        border_blue = cv2.bitwise_and(blob_blue, border_mask)
        border_pixels = cv2.countNonZero(border_mask)
        if border_pixels <= 0:
            return 0.0
        return cv2.countNonZero(border_blue) / border_pixels

    def analyze(self, frame_bgr: np.ndarray) -> DetectionResult:
        """Analyze one BGR frame in a single pass and annotate it."""
        started = time.perf_counter()
        height, width = frame_bgr.shape[:2]
        frame_area = height * width
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        blue_mask = self._create_blue_mask(hsv)
        cream_mask = self._create_cream_mask(hsv)
        dilated = cv2.dilate(blue_mask, self._kernel, iterations=2)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        blue_ratio = cv2.countNonZero(blue_mask) / frame_area if frame_area else 0.0

        if not contours:
            result = DetectionResult(
                detected=False,
                confidence=0.0,
                message="No blue regions found",
                breakdown=None,
                bbox=None,
                blue_mask=blue_mask,
                cream_mask=cream_mask,
                annotated_frame=frame_bgr.copy(),
                elapsed_ms=0.0,
            )
            return self._finalize(frame_bgr, result, started)

        best: _BlobCandidate | None = None
        for contour in contours:
            candidate = self._score_blob(contour, (height, width), blue_mask, cream_mask)
            if candidate is not None and (best is None or candidate.score > best.score):
                best = candidate

        if best is None:
            result = DetectionResult(
                detected=False,
                confidence=0.0,
                message="No Snorlax (best score: 0.0%)",
                breakdown=None,
                bbox=None,
                blue_mask=blue_mask,
                cream_mask=cream_mask,
                annotated_frame=frame_bgr.copy(),
                elapsed_ms=0.0,
            )
            return self._finalize(frame_bgr, result, started)

        if blue_ratio > 0 and best.metrics["area_ratio"] / blue_ratio < SCATTERED_BLOB_RATIO:
            best.score *= SCATTERED_PENALTY_FACTOR
            best.penalties.append(f"scattered ×{SCATTERED_PENALTY_FACTOR:.1f}")

        confidence = min(best.score, 1.0)
        detected = best.score >= self.config.min_confidence
        if detected:
            message = f"Snorlax Detected (confidence: {confidence:.1%})"
        else:
            message = f"No Snorlax (best score: {best.score:.1%})"
        base_score = sum(SCORING_WEIGHTS[key] * best.components[key] for key in WEIGHT_ORDER)
        breakdown = ScoreBreakdown(
            total=confidence,
            base_score=base_score,
            components=dict(best.components),
            weights=dict(SCORING_WEIGHTS),
            metrics={**best.metrics, "blue_ratio": blue_ratio},
            penalties=tuple(best.penalties),
        )
        result = DetectionResult(
            detected=detected,
            confidence=confidence,
            message=message,
            breakdown=breakdown,
            bbox=best.bbox,
            blue_mask=blue_mask,
            cream_mask=cream_mask,
            annotated_frame=frame_bgr.copy(),
            elapsed_ms=0.0,
        )
        return self._finalize(frame_bgr, result, started)

    @staticmethod
    def _finalize(
        frame_bgr: np.ndarray, result: DetectionResult, started: float
    ) -> DetectionResult:
        result.annotated_frame = annotate_frame(frame_bgr, result)
        result.elapsed_ms = (time.perf_counter() - started) * 1000.0
        return result

    def analyze_path(self, path: str | Path) -> DetectionResult | None:
        """Analyze an image file from disk; None when it cannot be read."""
        image = load_image_bgr(path)
        if image is None:
            return None
        return self.analyze(image)


def annotate_frame(
    frame_bgr: np.ndarray, result: DetectionResult, footer: str | None = None
) -> np.ndarray:
    """Draw the status bar, bounding box, and optional footer on a copy of the frame."""
    annotated = frame_bgr.copy()
    height, width = annotated.shape[:2]
    color = (0, 200, 0) if result.detected else (0, 0, 220)
    if result.detected:
        status = f"SNORLAX DETECTED | {result.confidence:.1%}"
    else:
        status = f"NO SNORLAX | BEST {result.confidence:.1%}"

    bar_height = max(36, min(56, height // 10))
    cv2.rectangle(annotated, (0, 0), (width, bar_height), (0, 0, 0), -1)
    font_scale = max(0.5, min(0.9, width / 800.0))
    cv2.putText(
        annotated,
        status,
        (12, max(24, bar_height - 12)),
        cv2.FONT_HERSHEY_SIMPLEX,
        font_scale,
        color,
        2,
        cv2.LINE_AA,
    )

    if result.bbox is not None:
        x, y, bw, bh = result.bbox
        cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 2)
        cv2.putText(
            annotated,
            f"{result.confidence:.1%}",
            (x, max(bar_height + 18, y - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2,
            cv2.LINE_AA,
        )

    if footer:
        footer_height = min(30, max(18, height // 12))
        cv2.rectangle(
            annotated, (0, height - footer_height), (width, height), (0, 0, 0), -1
        )
        cv2.putText(
            annotated,
            footer,
            (12, height - max(8, footer_height // 3)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
    return annotated
