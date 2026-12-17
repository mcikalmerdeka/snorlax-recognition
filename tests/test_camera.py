"""Tests for the local OpenCV camera loop (no physical camera needed)."""

import re

import cv2
import numpy as np
import pytest

from snorlax.camera import CameraDetector
from snorlax.detector import SnorlaxDetector


class FakeCapture:
    def __init__(self, frames, opened=True):
        self._frames = list(frames)
        self.opened = opened
        self.released = False
        self.properties = {}

    def isOpened(self):
        return self.opened

    def set(self, prop, value):
        self.properties[prop] = value
        return True

    def read(self):
        if self._frames:
            return True, self._frames.pop(0)
        return False, None

    def release(self):
        self.released = True


class StubDetector:
    def __init__(self):
        self.calls = []
        self._result = SnorlaxDetector().analyze(np.zeros((120, 160, 3), dtype=np.uint8))

    def analyze(self, frame):
        self.calls.append(frame.copy())
        return self._result


def test_camera_processes_every_nth_frame_and_quits(monkeypatch):
    frames = [np.full((120, 160, 3), 40, dtype=np.uint8) for _ in range(4)]
    cap = FakeCapture(frames)
    monkeypatch.setattr(cv2, "VideoCapture", lambda index=0: cap)
    keys = iter([-1, -1, -1, ord("q")])
    monkeypatch.setattr(cv2, "waitKey", lambda delay: next(keys, ord("q")))
    shown = []
    monkeypatch.setattr(cv2, "imshow", lambda title, frame: shown.append(frame))
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)
    detector = StubDetector()

    CameraDetector(detector=detector, frame_skip=2).start()

    assert len(detector.calls) == 2
    assert len(shown) == 4
    assert cap.released is True
    assert all(frame.shape == (120, 160, 3) for frame in shown)


def test_camera_mirrors_before_analysis(monkeypatch):
    frame = np.full((120, 160, 3), 40, dtype=np.uint8)
    frame[40:80, 10:40] = (180, 90, 45)
    cap = FakeCapture([frame])
    monkeypatch.setattr(cv2, "VideoCapture", lambda index=0: cap)
    monkeypatch.setattr(cv2, "waitKey", lambda delay: ord("q"))
    monkeypatch.setattr(cv2, "imshow", lambda title, frame: None)
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)
    detector = StubDetector()

    CameraDetector(detector=detector).start()

    assert len(detector.calls) == 1
    assert np.array_equal(detector.calls[0], cv2.flip(frame, 1))


def test_camera_screenshot_on_s(monkeypatch):
    frame = np.full((120, 160, 3), 40, dtype=np.uint8)
    cap = FakeCapture([frame])
    monkeypatch.setattr(cv2, "VideoCapture", lambda index=0: cap)
    monkeypatch.setattr(cv2, "waitKey", lambda delay: ord("s"))
    monkeypatch.setattr(cv2, "imshow", lambda title, frame: None)
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)
    saved = []
    monkeypatch.setattr(cv2, "imwrite", lambda name, image: saved.append((name, image)))

    CameraDetector(detector=SnorlaxDetector()).start()

    assert len(saved) == 1
    name, image = saved[0]
    assert re.fullmatch(r"screenshot_\d{8}_\d{6}\.jpg", name)
    assert image.shape == (120, 160, 3)


def test_camera_open_failure_exits(monkeypatch, capsys):
    monkeypatch.setattr(cv2, "VideoCapture", lambda index=0: FakeCapture([], opened=False))
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)

    with pytest.raises(SystemExit) as exc:
        CameraDetector(detector=SnorlaxDetector()).start()

    assert exc.value.code == 1
    assert "Could not open camera" in capsys.readouterr().err
