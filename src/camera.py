"""
Live camera inference for Snorlax detection.

Captures webcam feed and runs real-time Snorlax detection
with visual overlay.
"""

import sys
import time

import cv2
import numpy as np

from src.detector import SnorlaxDetector


class CameraDetector:
    """Real-time Snorlax detection from webcam feed."""
    
    def __init__(
        self,
        detector: SnorlaxDetector,
        camera_index: int = 0,
        frame_skip: int = 2,
        display_scale: float = 1.0
    ):
        """
        Initialize camera detector.
        
        Args:
            detector: Configured SnorlaxDetector instance
            camera_index: OpenCV camera index (0 = default webcam)
            frame_skip: Process every Nth frame for performance (1 = every frame)
            display_scale: Scale factor for display window
        """
        self.detector = detector
        self.camera_index = camera_index
        self.frame_skip = max(1, frame_skip)
        self.display_scale = display_scale
        
        self.cap = None
        self.frame_count = 0
        self.fps = 0.0
        self.last_time = time.time()
    
    def start(self) -> None:
        """Start the live camera detection loop."""
        self.cap = cv2.VideoCapture(self.camera_index)
        
        if not self.cap.isOpened():
            print(f"Error: Could not open camera {self.camera_index}", file=sys.stderr)
            print("Available cameras:", file=sys.stderr)
            for i in range(5):
                test_cap = cv2.VideoCapture(i)
                if test_cap.isOpened():
                    print(f"  Camera {i}: available", file=sys.stderr)
                    test_cap.release()
            sys.exit(1)
        
        # Set camera properties for better quality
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
        """Main camera loop."""
        detection_result = (False, 0.0, "Initializing...")
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("Warning: Failed to read frame", file=sys.stderr)
                continue
            
            self.frame_count += 1
            
            # Calculate FPS
            current_time = time.time()
            if current_time - self.last_time >= 1.0:
                self.fps = self.frame_count / (current_time - self.last_time)
                self.frame_count = 0
                self.last_time = current_time
            
            # Process detection every N frames for performance
            if self.frame_count % self.frame_skip == 0:
                # Run color-based detection on BGR frame
                detection_result = self.detector._detect_frame(frame)
            
            # Mirror horizontally for natural feel (BEFORE drawing text)
            display_frame = cv2.flip(frame, 1)
            
            # Draw overlay on flipped frame so text is readable
            display_frame = self._draw_overlay(display_frame, detection_result)
            
            # Resize if needed
            if self.display_scale != 1.0:
                new_w = int(display_frame.shape[1] * self.display_scale)
                new_h = int(display_frame.shape[0] * self.display_scale)
                display_frame = cv2.resize(display_frame, (new_w, new_h))
            
            cv2.imshow("Snorlax Detection", display_frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                self._save_screenshot(frame)
    
    def _draw_overlay(
        self,
        frame: np.ndarray,
        detection_result: tuple
    ) -> np.ndarray:
        """
        Draw detection status overlay on frame.
        
        Args:
            frame: BGR image array
            detection_result: Tuple of (detected, confidence, message)
            
        Returns:
            Frame with overlay drawn
        """
        detected, confidence, message = detection_result
        h, w = frame.shape[:2]
        
        # Create overlay with border
        overlay = frame.copy()
        
        # Border color
        border_color = (0, 255, 0) if detected else (0, 0, 255)  # Green or red
        border_thickness = 8
        cv2.rectangle(
            overlay,
            (0, 0),
            (w, h),
            border_color,
            border_thickness
        )
        
        # Status background bar at top
        bar_height = 80
        cv2.rectangle(overlay, (0, 0), (w, bar_height), (0, 0, 0), -1)
        cv2.rectangle(overlay, (0, 0), (w, bar_height), border_color, 3)
        
        # Main status text
        status_text = "SNORLAX DETECTED" if detected else "NO SNORLAX"
        text_color = (0, 255, 0) if detected else (0, 0, 255)
        
        font = cv2.FONT_HERSHEY_DUPLEX
        font_scale = 1.2
        thickness = 2
        
        # Center the text
        text_size = cv2.getTextSize(status_text, font, font_scale, thickness)[0]
        text_x = (w - text_size[0]) // 2
        text_y = 50
        
        cv2.putText(
            overlay,
            status_text,
            (text_x, text_y),
            font,
            font_scale,
            text_color,
            thickness
        )
        
        # Confidence and details at bottom
        detail_text = f"Confidence: {confidence:.1%} | FPS: {self.fps:.1f}"
        
        cv2.rectangle(overlay, (0, h - 40), (w, h), (0, 0, 0), -1)
        
        detail_size = cv2.getTextSize(detail_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)[0]
        detail_x = (w - detail_size[0]) // 2
        cv2.putText(
            overlay,
            detail_text,
            (detail_x, h - 15),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            1
        )
        
        # Blend overlay with transparency
        alpha = 0.95
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        
        return frame
    
    def _save_screenshot(self, frame: np.ndarray) -> None:
        """Save current frame as screenshot."""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.jpg"
        cv2.imwrite(filename, frame)
        print(f"Screenshot saved: {filename}")
    
    def _cleanup(self) -> None:
        """Release camera and close windows."""
        if self.cap is not None:
            self.cap.release()
        cv2.destroyAllWindows()
        print("\nCamera closed.")
