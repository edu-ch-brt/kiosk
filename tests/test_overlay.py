
import sys
import os
from unittest.mock import MagicMock
import unittest
from PIL import Image
import numpy as np

# Mock modules needed for import but not for test logic
sys.modules['cv2'] = MagicMock()
sys.modules['tkinter'] = MagicMock()
sys.modules['tkinter.messagebox'] = MagicMock()
sys.modules['customtkinter'] = MagicMock()
sys.modules['pygame'] = MagicMock()

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import IDPhotoBooth after mocking
from id_photo_booth import IDPhotoBooth

class TestOverlay(unittest.TestCase):
    def setUp(self):
        # Create instance bypassing __init__
        self.app = IDPhotoBooth.__new__(IDPhotoBooth)

        # Initialize required attributes
        self.app.head_outline = Image.new('RGBA', (540, 720), (0, 0, 0, 255))

        # Initialize cache attributes (mimicking what __init__ will do)
        self.app._cached_overlay = None
        self.app._cached_overlay_size = None

        # Constants needed if fallback logic is hit (though head_outline prevents it)
        self.app.ELLIPSE_WIDTH_RATIO = 0.6
        self.app.ELLIPSE_HEIGHT_RATIO = 0.8
        self.app.ELLIPSE_Y_OFFSET = 0.0

    def test_overlay_caching(self):
        """Test that overlay is cached after first use."""
        img = Image.new('RGB', (540, 720), (200, 200, 200))

        # First call
        res1 = self.app._add_guide_overlay(img)

        # Verify cache is populated
        self.assertIsNotNone(self.app._cached_overlay, "Cache should be populated")
        self.assertEqual(self.app._cached_overlay_size, (540, 720))

        # Capture cache object
        cached_overlay = self.app._cached_overlay

        # Second call
        res2 = self.app._add_guide_overlay(img)

        # Verify same cache object is present
        self.assertIs(self.app._cached_overlay, cached_overlay, "Cache should persist")

    def test_overlay_resize_caching(self):
        """Test that overlay is re-cached when size changes."""
        # Initial size
        img1 = Image.new('RGB', (540, 720), (200, 200, 200))
        self.app._add_guide_overlay(img1)
        cache1 = self.app._cached_overlay

        # Different size
        img2 = Image.new('RGB', (300, 400), (200, 200, 200))
        self.app._add_guide_overlay(img2)

        # Verify cache updated
        self.assertEqual(self.app._cached_overlay_size, (300, 400))
        self.assertIsNot(self.app._cached_overlay, cache1, "Cache should be updated for new size")

if __name__ == '__main__':
    unittest.main()
