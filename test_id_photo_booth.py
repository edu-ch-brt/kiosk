
import unittest
from unittest.mock import MagicMock, patch
import sys
import numpy as np
from PIL import Image

# Mock modules that might require display or hardware
sys.modules['customtkinter'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['pygame'] = MagicMock()
sys.modules['tkinter'] = MagicMock()

# Now import the class.
from id_photo_booth import IDPhotoBooth

class TestIDPhotoBooth(unittest.TestCase):
    def setUp(self):
        # Initialize the booth with mocked dependencies
        # Need to patch CTk since it's instantiated in __init__
        with patch('id_photo_booth.ctk.CTk'):
             self.booth = IDPhotoBooth()

        # Ensure head_outline is set (mocked) to test the main path
        self.booth.head_outline = Image.new('RGBA', (540, 720), (0, 0, 0, 255))

        # Clear cache to start fresh
        self.booth._cached_overlay = None
        self.booth._cached_overlay_size = None

    def test_overlay_caching(self):
        """Test that overlay is cached after the first call."""
        width, height = 540, 720
        test_image = Image.new('RGB', (width, height), (100, 100, 100))

        # Verify cache is empty initially
        self.assertIsNone(self.booth._cached_overlay)
        self.assertIsNone(self.booth._cached_overlay_size)

        # First call
        result1 = self.booth._add_guide_overlay(test_image)

        # Verify cache is populated
        self.assertIsNotNone(self.booth._cached_overlay)
        self.assertEqual(self.booth._cached_overlay_size, (width, height))

        # Store the cached overlay object
        cached_overlay = self.booth._cached_overlay

        # Second call with same size
        result2 = self.booth._add_guide_overlay(test_image)

        # Verify it used the same object (cache hit)
        self.assertIs(self.booth._cached_overlay, cached_overlay)

        # Verify results are visually identical (sanity check)
        self.assertEqual(result1.size, result2.size)
        self.assertTrue(np.array_equal(np.array(result1), np.array(result2)))

    def test_cache_invalidation_on_resize(self):
        """Test that cache is updated when image size changes."""
        # Initial size
        width1, height1 = 540, 720
        img1 = Image.new('RGB', (width1, height1), (100, 100, 100))
        self.booth._add_guide_overlay(img1)

        cache1 = self.booth._cached_overlay
        self.assertEqual(self.booth._cached_overlay_size, (width1, height1))

        # New size
        width2, height2 = 300, 400
        img2 = Image.new('RGB', (width2, height2), (100, 100, 100))
        self.booth._add_guide_overlay(img2)

        # Verify cache updated
        self.assertNotEqual(self.booth._cached_overlay_size, (width1, height1))
        self.assertEqual(self.booth._cached_overlay_size, (width2, height2))
        self.assertIsNot(self.booth._cached_overlay, cache1)

    def test_fallback_path(self):
        """Test the fallback path when head_outline is None."""
        self.booth.head_outline = None
        self.booth._cached_overlay = None # Reset cache

        width, height = 540, 720
        img = Image.new('RGB', (width, height), (100, 100, 100))

        # Should not raise AttributeError for missing constants
        result = self.booth._add_guide_overlay(img)
        self.assertIsNotNone(result)
        self.assertIsNotNone(self.booth._cached_overlay)

if __name__ == '__main__':
    unittest.main()
