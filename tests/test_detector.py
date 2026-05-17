"""
Tests for the Snorlax detector.
"""

import unittest
from pathlib import Path

from src.detector import SnorlaxDetector


class TestSnorlaxDetector(unittest.TestCase):
    """Test cases for SnorlaxDetector."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test fixtures."""
        cls.reference_dir = "data/reference"
        cls.detector = SnorlaxDetector(reference_dir=cls.reference_dir)
    
    def test_detector_initialization(self):
        """Test that detector initializes correctly."""
        self.assertEqual(self.detector.reference_dir, Path(self.reference_dir))
        self.assertIsInstance(self.detector.min_confidence, float)
    
    def test_detect_reference_image(self):
        """Test detection on a known reference image."""
        reference_dir = Path(self.reference_dir)
        image_files = [
            f for f in reference_dir.iterdir()
            if f.is_file() and f.suffix.lower() in {'.jpg', '.jpeg', '.png'}
        ]
        
        self.assertTrue(len(image_files) > 0, "No reference images found")
        
        # Test on first reference image - should detect Snorlax
        test_image = str(image_files[0])
        detected, confidence, message = self.detector.detect(test_image)
        
        self.assertTrue(detected, f"Should detect Snorlax in reference image: {message}")
        self.assertGreater(confidence, 0)
        self.assertIn("Snorlax Detected", message)
    
    def test_detect_invalid_image(self):
        """Test detection with invalid image path."""
        detected, confidence, message = self.detector.detect("nonexistent.jpg")
        
        self.assertFalse(detected)
        self.assertEqual(confidence, 0.0)
        self.assertIn("Could not load", message)
    
    def test_batch_detection(self):
        """Test batch detection on multiple images."""
        reference_dir = Path(self.reference_dir)
        image_files = [
            str(f) for f in reference_dir.iterdir()
            if f.is_file() and f.suffix.lower() in {'.jpg', '.jpeg', '.png'}
        ][:3]  # Test on up to 3 images
        
        if len(image_files) > 0:
            results = self.detector.detect_batch(image_files)
            
            self.assertEqual(len(results), len(image_files))
            
            # Most reference images should be detected as Snorlax
            detected_count = sum(1 for r in results if r[0])
            self.assertGreater(detected_count, 0, "Should detect Snorlax in at least one reference image")


if __name__ == "__main__":
    unittest.main()
