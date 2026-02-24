
import sys
import unittest
from unittest.mock import MagicMock
from PIL import Image
import numpy as np

# Mock modules before import
sys.modules['customtkinter'] = MagicMock()
sys.modules['tkinter'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['pygame'] = MagicMock()
sys.modules['pygame.mixer'] = MagicMock()

# Import the module under test
import id_photo_booth
from id_photo_booth import IDPhotoBooth

class TestIDPhotoBooth(unittest.TestCase):
    def setUp(self):
        # Create instance without calling __init__ (avoids UI setup)
        self.app = IDPhotoBooth.__new__(IDPhotoBooth)

        # Manually initialize attributes needed for tests
        # Create a dummy head outline to avoid file dependency
        self.app.head_outline = Image.new('RGBA', (100, 100))

        # Initialize cache attributes (mimicking what we will add to __init__)
        self.app._cached_overlay = None
        self.app._cached_overlay_size = None

    def test_caching_mechanism(self):
        """Test that the overlay is cached and reused."""
        test_img = Image.new('RGB', (100, 100))

        # 1. First call - should populate cache
        # Note: If the method is not yet updated, this will run but not populate cache
        result1 = self.app._add_guide_overlay(test_img)

        # Verify result is an image
        self.assertIsInstance(result1, Image.Image)

        # Verify cache is populated (This assertion expects the optimization to be implemented)
        if hasattr(self.app, '_cached_overlay') and self.app._cached_overlay is not None:
            cache1 = self.app._cached_overlay
            self.assertEqual(self.app._cached_overlay_size, (100, 100))

            # 2. Second call with same size - should return result using same cache object
            result2 = self.app._add_guide_overlay(test_img)
            self.assertIs(self.app._cached_overlay, cache1)

            # 3. Third call with different size - should update cache
            test_img2 = Image.new('RGB', (200, 200))
            result3 = self.app._add_guide_overlay(test_img2)

            self.assertIsNot(self.app._cached_overlay, cache1)
            self.assertEqual(self.app._cached_overlay_size, (200, 200))
        else:
            # If we are running this test before implementation, we can fail or skip.
            # Failing is better to confirm we need the fix.
            self.fail("Cache was not populated. Optimization not implemented?")

    def test_missing_constants_fallback(self):
        """Test that fallback (no head outline) works without crashing."""
        self.app.head_outline = None

        # If constants are missing, this will raise AttributeError
        try:
            self.app._add_guide_overlay(Image.new('RGB', (100, 100)))
        except AttributeError as e:
            self.fail(f"Crashed due to missing attribute: {e}")

if __name__ == '__main__':
    unittest.main()
