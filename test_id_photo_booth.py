import sys
import unittest
from unittest.mock import MagicMock, patch
from PIL import Image

# Mock external dependencies before importing the module
sys.modules['customtkinter'] = MagicMock()
sys.modules['tkinter'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['pygame'] = MagicMock()

# Now import the class to test
from id_photo_booth import IDPhotoBooth

class TestIDPhotoBooth(unittest.TestCase):
    def setUp(self):
        # Setup specific mocks for __init__
        with patch('id_photo_booth.ctk.CTk') as mock_ctk:
             self.app = IDPhotoBooth()
             # Initialize cache manually if not present (for before optimization)
             if not hasattr(self.app, '_cached_overlay'):
                 self.app._cached_overlay = None
                 self.app._cached_overlay_size = None

    def test_add_guide_overlay_caching(self):
        # This test checks for the presence and reuse of the cached overlay.

        # Use a real image
        img = Image.new('RGB', (540, 720), (255, 255, 255))

        # First call - should create cache
        result1 = self.app._add_guide_overlay(img)

        # Assert cache is created
        self.assertTrue(hasattr(self.app, '_cached_overlay'), "Cache attribute missing")
        self.assertIsNotNone(self.app._cached_overlay, "Cache is None")
        self.assertEqual(self.app._cached_overlay_size, (540, 720), "Cache size incorrect")

        # Capture the cache object
        cached_overlay = self.app._cached_overlay

        # Second call with same size - should reuse cache
        result2 = self.app._add_guide_overlay(img)

        # Assert cache is reused (same object)
        self.assertIs(self.app._cached_overlay, cached_overlay, "Cache object changed (not reused)")

        # Third call with different size - should update cache
        img_small = Image.new('RGB', (270, 360), (255, 255, 255))
        result3 = self.app._add_guide_overlay(img_small)

        # Assert cache updated
        self.assertNotEqual(self.app._cached_overlay_size, (540, 720), "Cache size not updated")
        self.assertEqual(self.app._cached_overlay_size, (270, 360), "Cache size incorrect")
        self.assertIsNot(self.app._cached_overlay, cached_overlay, "Cache object not updated")

if __name__ == '__main__':
    unittest.main()
