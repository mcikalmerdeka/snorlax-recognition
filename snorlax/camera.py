"""Local OpenCV live camera loop for the Snorlax CLI."""

from __future__ import annotations

import sys
import time

import cv2
import numpy as np

from .detector import DetectionResult, SnorlaxDetector, annotate_frame


class CameraDetector:
    """Real-time Snorlax detection from a local webcam feed."""

    def __init__(
        self, detector: SnorlaxDetector, camera_index: int = 0, frame_skip: int = 2
    ) -> None:
        self.detector = detector
        self.camera_index = camera_index
        self.frame_skip = max(1, frame_skip)
        self.cap = None
        self.fps = 0.0

    def start(self) -> None:
        """Open the camera and run the live detection loop until quit."""
        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            print(f"Error: Could not open camera {self.camera_index}", file=sys.stderr)
            print("Available cameras:", file=sys.stderr)
            for index in range(5):
                probe = cv2.VideoCapture(index)
                if probe.isOpened():
                    print(f"  Camera {index}: available", file=sys.stderr)
                    probe.release()
            sys.exit(1)

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        print("=" * 50)
        print("Live Snorlax Detection")
        print("=" * 50)
        print("Press 'q' to quit, 's' to screenshot")
        print("-" * 50)

        try:
            self._run_loop()
        finally:
            self._cleanup()

    def _run_loop(self) -> None:
        result: DetectionResult | None = None
        frame_index = 0
        fps_frames = 0
        last_time = time.time()

        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("Warning: Failed to read frame", file=sys.stderr)
                break

            # Mirror before analysis so the bounding box aligns with the display.
            frame = cv2.flip(frame, 1)
            fps_frames += 1
            now = time.time()
            if now - last_time >= 1.0:
                self.fps = fps_frames / (now - last_time)
                fps_frames = 0
                last_time = now

            if frame_index % self.frame_skip == 0 or result is None:
                result = self.detector.analyze(frame)
            frame_index += 1

            display = annotate_frame(frame, result, footer=f"FPS: {self.fps:.1f}")
            cv2.imshow("Snorlax Detection", display)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("s"):
                self._save_screenshot(display)

    def _save_screenshot(self, frame: np.ndarray) -> None:
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.jpg"
        cv2.imwrite(filename, frame)
        print(f"Screenshot saved: {filename}")

    def _cleanup(self) -> None:
        if self.cap is not None:
            self.cap.release()
        cv2.destroyAllWindows()
        print("\nCamera closed.")
