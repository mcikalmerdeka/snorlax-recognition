"""Tests for the single-pass Snorlax detector and annotation."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from snorlax.config import REFERENCE_DIR, DetectorConfig, discover_images
from snorlax.detector import SnorlaxDetector, annotate_frame


def test_blue_blob_with_cream_detected(blue_blob_with_cream):
    result = SnorlaxDetector().analyze(blue_blob_with_cream)
    assert result.detected is True
    assert result.confidence >= 0.30
    assert result.message == f"Snorlax Detected (confidence: {result.confidence:.1%})"
    breakdown = result.breakdown
    assert breakdown is not None and breakdown.total == result.confidence
    assert set(breakdown.components) == {"cream", "aspect", "fill", "circularity", "border"}
    assert breakdown.weights == {
        "cream": 0.30,
        "aspect": 0.25,
        "fill": 0.20,
        "circularity": 0.15,
        "border": 0.10,
    }
    assert breakdown.base_score == pytest.approx(
        sum(breakdown.weights[k] * breakdown.components[k] for k in breakdown.weights)
    )
    assert breakdown.metrics["blue_ratio"] > 0
    assert result.bbox is not None
    x, y, w, h = result.bbox
    assert 0 <= x < 640 and 0 <= y < 480 and x + w <= 640 and y + h <= 480
    assert result.blue_mask.shape == (480, 640)
    assert result.cream_mask.shape == (480, 640)
    assert result.blue_mask.dtype == np.uint8
    assert result.annotated_frame.shape == blue_blob_with_cream.shape
    assert not np.array_equal(result.annotated_frame, blue_blob_with_cream)
    assert result.elapsed_ms >= 0


def test_plain_gray_not_detected(plain_gray):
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


def test_elongated_and_no_cream_are_penalized(elongated_blue_rect, blue_circle_no_cream):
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


def test_threshold_flips_decision_with_same_confidence(blue_blob_with_cream):
    low = SnorlaxDetector(DetectorConfig(min_confidence=0.01)).analyze(blue_blob_with_cream)
    high = SnorlaxDetector(DetectorConfig(min_confidence=0.99)).analyze(blue_blob_with_cream)
    assert low.detected is True and high.detected is False
    assert low.confidence == high.confidence


def test_analyze_path_valid_and_missing(tmp_path, blue_blob_with_cream):
    path = tmp_path / "blob.png"
    cv2.imwrite(str(path), blue_blob_with_cream)
    assert SnorlaxDetector().analyze_path(path).detected is True
    assert SnorlaxDetector().analyze_path(tmp_path / "missing.png") is None


def test_annotate_frame_shape_and_footer(blue_blob_with_cream, plain_gray):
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
    results = [detector.analyze_path(path) for path in paths]
    assert all(r is not None and r.detected for r in results)
    assert all(r.confidence >= 0.30 for r in results)
