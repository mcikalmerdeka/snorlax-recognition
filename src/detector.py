"""
Snorlax detector using HSV color analysis.

BLOB-CENTRIC approach: scores each blue object individually,
checking if it's round, filled, and has cream in the center.
Prevents false positives from scattered blue pixels.
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple


class SnorlaxDetector:
    """Detects Snorlax in images using HSV color + blob shape analysis."""
    
    def __init__(
        self,
        reference_dir: str,
        min_confidence: float = 0.35,
        blue_hue_range: Tuple[int, int] = (85, 135),
        blue_sat_min: int = 50,
        blue_val_min: int = 60,
        cream_sat_max: int = 80,
        cream_val_min: int = 140,
        min_blob_area_ratio: float = 0.02,
        morph_kernel_size: int = 5
    ):
        """
        Initialize the Snorlax detector.
        
        Args:
            reference_dir: Kept for API compatibility
            min_confidence: Minimum confidence (0-1) to trigger detection
            blue_hue_range: HSV hue range for blue body (OpenCV: 0-179)
            blue_sat_min: Minimum saturation for blue (higher = exclude dark/gray blues)
            blue_val_min: Minimum value for blue (higher = exclude dark shadows/clothing)
            cream_sat_max: Maximum saturation for cream/white belly
            cream_val_min: Minimum value for cream/white
            min_blob_area_ratio: Minimum blob area as fraction of image
            morph_kernel_size: Morphological kernel size
        """
        self.reference_dir = Path(reference_dir)
        self.min_confidence = min_confidence
        
        self.blue_hue_lower = blue_hue_range[0]
        self.blue_hue_upper = blue_hue_range[1]
        self.blue_sat_min = blue_sat_min
        self.blue_val_min = blue_val_min
        
        self.cream_sat_max = cream_sat_max
        self.cream_val_min = cream_val_min
        
        self.min_blob_area_ratio = min_blob_area_ratio
        self.morph_kernel = np.ones((morph_kernel_size, morph_kernel_size), np.uint8)
        
        if not self.reference_dir.exists():
            raise FileNotFoundError(f"Reference directory not found: {self.reference_dir}")
    
    def _create_blue_mask(self, hsv: np.ndarray) -> np.ndarray:
        """Create mask for blue Snorlax body regions."""
        lower_blue = np.array([self.blue_hue_lower, self.blue_sat_min, self.blue_val_min])
        upper_blue = np.array([self.blue_hue_upper, 255, 255])
        
        mask = cv2.inRange(hsv, lower_blue, upper_blue)
        
        # Clean up mask
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.morph_kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.morph_kernel)
        
        return mask
    
    def _create_cream_mask(self, hsv: np.ndarray) -> np.ndarray:
        """Create mask for cream/white belly regions."""
        lower_cream = np.array([0, 0, self.cream_val_min])
        upper_cream = np.array([179, self.cream_sat_max, 255])
        
        return cv2.inRange(hsv, lower_cream, upper_cream)
    
    def _score_blob(
        self,
        contour: np.ndarray,
        frame: np.ndarray,
        hsv: np.ndarray,
        blue_mask: np.ndarray,
        cream_mask: np.ndarray
    ) -> Tuple[float, dict]:
        """
        Score a single blue blob as potential Snorlax.
        
        Checks:
        - Size (large enough to be Snorlax, not noise)
        - Aspect ratio (roundish, not elongated like a shirt)
        - Fill ratio (solid filled shape, not sparse)
        - Cream center (cream belly inside the blob)
        - Blue border (blue surrounds the cream center)
        
        Returns:
            Tuple of (score, metrics_dict)
        """
        h, w = frame.shape[:2]
        frame_area = h * w
        
        # Area check
        area = cv2.contourArea(contour)
        area_ratio = area / frame_area
        
        if area_ratio < self.min_blob_area_ratio:
            return 0.0, {}
        
        # Bounding box
        x, y, bw, bh = cv2.boundingRect(contour)
        
        # ASPECT RATIO: Snorlax is roughly round/squarish (0.5 to 1.0)
        # A shirt would be ~0.2 (tall and narrow) or ~2.0 (wide and flat)
        aspect_ratio = min(bw, bh) / max(bw, bh) if max(bw, bh) > 0 else 0
        aspect_score = max(0, (aspect_ratio - 0.3) / 0.7)  # 0.3→0, 1.0→1.0
        
        # FILL RATIO: contour area / bounding box area
        # Snorlax is a solid blob (fill ~0.6-0.9)
        # Shirt sleeve might have low fill due to irregular shape
        bbox_area = bw * bh
        fill_ratio = area / bbox_area if bbox_area > 0 else 0
        fill_score = min(fill_ratio / 0.7, 1.0)  # 70% fill = full score
        
        # CIRCULARITY: 4π × area / perimeter² (circle = 1.0)
        perimeter = cv2.arcLength(contour, True)
        circularity = (4 * np.pi * area) / (perimeter ** 2) if perimeter > 0 else 0
        circ_score = min(circularity / 0.5, 1.0)  # 50% circularity = full score
        
        # CREAM CENTER CHECK: Look at center of blob, not frame center
        # This prevents "blue shirt + white wall" false positives
        cx = x + bw // 2
        cy = y + bh // 2
        cw = max(int(bw * 0.6), 10)  # 60% of blob width
        ch = max(int(bh * 0.6), 10)  # 60% of blob height
        
        x1 = max(0, cx - cw // 2)
        y1 = max(0, cy - ch // 2)
        x2 = min(w, cx + cw // 2)
        y2 = min(h, cy + ch // 2)
        
        blob_center_cream = cream_mask[y1:y2, x1:x2]
        center_area = (x2 - x1) * (y2 - y1)
        cream_pixels = cv2.countNonZero(blob_center_cream)
        cream_ratio = cream_pixels / center_area if center_area > 0 else 0
        cream_score = min(cream_ratio / 0.4, 1.0)  # 40% cream = full score
        
        # BLUE BORDER CHECK: Is the blob's border mostly blue?
        # Snorlax has blue arms/head around cream belly
        blob_blue = blue_mask[y:y+bh, x:x+bw]
        border_mask = np.zeros((bh, bw), dtype=np.uint8)
        cv2.rectangle(border_mask, (0, 0), (bw-1, bh-1), 255, 3)  # 3px border
        border_blue = cv2.bitwise_and(blob_blue, border_mask)
        border_pixels = cv2.countNonZero(border_mask)
        border_blue_pixels = cv2.countNonZero(border_blue)
        border_score = border_blue_pixels / border_pixels if border_pixels > 0 else 0
        
        # Combined weighted score
        # Weights prioritize: cream center > aspect ratio > fill > circularity > border
        score = (
            0.30 * cream_score +
            0.25 * aspect_score +
            0.20 * fill_score +
            0.15 * circ_score +
            0.10 * border_score
        )
        
        # Hard constraints
        if aspect_ratio < 0.35:  # Too elongated = not Snorlax
            score *= 0.3
        if cream_ratio < 0.15:  # No cream center = not Snorlax
            score *= 0.2
        
        metrics = {
            'area_ratio': area_ratio,
            'aspect_ratio': aspect_ratio,
            'fill_ratio': fill_ratio,
            'circularity': circularity,
            'cream_ratio': cream_ratio,
            'border_score': border_score,
            'bbox': (x, y, bw, bh),
            'contour': contour
        }
        
        return score, metrics
    
    def _detect_frame(self, frame: np.ndarray) -> Tuple[bool, float, str]:
        """
        Run detection on a single frame/image.
        
        BLOB-CENTRIC: Finds largest blue blob and scores it as Snorlax candidate.
        
        Args:
            frame: BGR image array
            
        Returns:
            Tuple of (detected, confidence, message)
        """
        h, w = frame.shape[:2]
        frame_area = h * w
        
        # Convert to HSV
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Create masks
        blue_mask = self._create_blue_mask(hsv)
        cream_mask = self._create_cream_mask(hsv)
        
        # Dilate to merge nearby blue pieces (e.g., hand breaking Snorlax into parts)
        dilated = cv2.dilate(blue_mask, self.morph_kernel, iterations=2)
        
        # Find blue blobs
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return False, 0.0, "No blue regions found"
        
        # Score each blob and find best candidate
        best_score = 0.0
        best_metrics = {}
        
        for contour in contours:
            score, metrics = self._score_blob(contour, frame, hsv, blue_mask, cream_mask)
            if score > best_score:
                best_score = score
                best_metrics = metrics
        
        # Also check: frame-wide blue shouldn't be too scattered
        # (prevents many tiny blue noise pixels from adding up)
        total_blue = cv2.countNonZero(blue_mask)
        blue_ratio = total_blue / frame_area
        
        # Penalize if blue is very scattered (low blob-to-blue ratio)
        if best_metrics:
            blob_area_ratio = best_metrics['area_ratio']
            if blob_area_ratio / blue_ratio < 0.3 if blue_ratio > 0 else True:
                # Blue is scattered, not a solid blob
                best_score *= 0.8
        
        # Determine detection
        detected = best_score >= self.min_confidence
        confidence = min(best_score, 1.0)
        
        if detected:
            msg = f"Snorlax Detected (confidence: {confidence:.1%})"
        else:
            msg = f"No Snorlax (best score: {best_score:.1%})"
        
        return detected, confidence, msg
    
    def detect(self, image_path: str) -> Tuple[bool, float, str]:
        """Detect if Snorlax is present in the given image."""
        img = cv2.imread(str(image_path))
        if img is None:
            return False, 0.0, f"Could not load image: {image_path}"
        
        return self._detect_frame(img)
    
    def detect_batch(self, image_paths: List[str]) -> List[Tuple[bool, float, str]]:
        """Detect Snorlax in multiple images."""
        results = []
        for path in image_paths:
            result = self.detect(path)
            results.append(result)
            print(f"\n{'=' * 50}")
            print(f"Image: {Path(path).name}")
            print(f"Result: {result[2]}")
            print('=' * 50)
        return results
    
    def get_debug_info(self, frame: np.ndarray) -> dict:
        """Get debug visualization data for a frame."""
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        blue_mask = self._create_blue_mask(hsv)
        cream_mask = self._create_cream_mask(hsv)
        
        detected, confidence, _ = self._detect_frame(frame)
        
        annotated = frame.copy()
        
        # Draw best blob if found
        dilated = cv2.dilate(blue_mask, self.morph_kernel, iterations=2)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        best_score = 0
        best_bbox = None
        for contour in contours:
            score, metrics = self._score_blob(contour, frame, hsv, blue_mask, cream_mask)
            if score > best_score:
                best_score = score
                best_bbox = metrics.get('bbox')
        
        if best_bbox:
            x, y, bw, bh = best_bbox
            cv2.rectangle(annotated, (x, y), (x+bw, y+bh), (0, 255, 0), 2)
            cv2.putText(annotated, f"{best_score:.1%}", (x, y-5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        status = "DETECTED" if detected else "NOT DETECTED"
        color = (0, 255, 0) if detected else (0, 0, 255)
        cv2.putText(annotated, f"{status}: {confidence:.1%}", (10, 40),
                   cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3)
        
        return {
            'blue_mask': blue_mask,
            'cream_mask': cream_mask,
            'annotated_frame': annotated,
            'detected': detected,
            'confidence': confidence
        }
