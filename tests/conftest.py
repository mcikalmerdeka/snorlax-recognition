"""Shared synthetic image fixtures for hermetic detector tests."""

import cv2
import numpy as np
import pytest


@pytest.fixture
def blue_blob_with_cream() -> np.ndarray:
    frame = np.full((480, 640, 3), (40, 40, 40), dtype=np.uint8)
    cv2.circle(frame, (320, 240), 120, (180, 90, 45), -1)
    cv2.ellipse(frame, (320, 240), (55, 65), 0, 0, 360, (215, 235, 245), -1)
    return frame


@pytest.fixture
def blue_circle_no_cream() -> np.ndarray:
    frame = np.full((480, 640, 3), (40, 40, 40), dtype=np.uint8)
    cv2.circle(frame, (320, 240), 120, (180, 90, 45), -1)
    return frame


@pytest.fixture
def elongated_blue_rect() -> np.ndarray:
    frame = np.full((480, 640, 3), (40, 40, 40), dtype=np.uint8)
    cv2.rectangle(frame, (280, 80), (360, 400), (180, 90, 45), -1)
    return frame


@pytest.fixture
def plain_gray() -> np.ndarray:
    return np.full((480, 640, 3), (90, 90, 90), dtype=np.uint8)
