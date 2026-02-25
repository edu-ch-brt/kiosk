
import sys
import unittest
from unittest.mock import MagicMock, patch
from PIL import Image
import numpy as np

# Mock UI and hardware dependencies
sys.modules['tkinter'] = MagicMock()
sys.modules['customtkinter'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['pygame'] = MagicMock()

# Mock specific attributes that might be accessed
sys.modules['tkinter'].StringVar.return_value = MagicMock()

# Now import the application
# We need to make sure we can import it even if dependencies are missing in the environment
# But since we mocked them in sys.modules, it should be fine.
import id_photo_booth
from id_photo_booth import IDPhotoBooth

class TestIDPhotoBooth(unittest.TestCase):
    def setUp(self):
        # Patch the _load_head_outline method to avoid file I/O and return a predictable image
        self.patcher = patch.object(IDPhotoBooth, '_load_head_outline')
        self.mock_load_outline = self.patcher.start()

        # Create a dummy outline image (540x720)
        self.outline_img = Image.new('RGBA', (540, 720), (0, 0, 0, 0))
        self.mock_load_outline.return_value = self.outline_img

        # Instantiate the app with mocked UI
        # We need to mock ctk.CTk() and other calls in __init__
        with patch('customtkinter.CTk'), \
             patch('customtkinter.CTkFrame'), \
             patch('customtkinter.CTkLabel'), \
             patch('customtkinter.CTkButton'), \
             patch('customtkinter.CTkProgressBar'), \
             patch('tkinter.Canvas'):
            self.app = IDPhotoBooth()

    def tearDown(self):
        self.patcher.stop()

    def test_add_guide_overlay_caching(self):
        # Test that _add_guide_overlay produces the correct output
        # and (after optimization) uses caching.

        # Create a test frame
        frame = Image.new('RGB', (540, 720), (100, 100, 100))

        # First call
        result1 = self.app._add_guide_overlay(frame)

        # Verify result is an image
        self.assertIsInstance(result1, Image.Image)
        self.assertEqual(result1.size, (540, 720))

        # Second call with same size should be consistent
        result2 = self.app._add_guide_overlay(frame)
        self.assertEqual(result1.tobytes(), result2.tobytes())

        # If caching is implemented, we might want to check if internal cache is populated.
        # But for now, we just ensure it works.
        if hasattr(self.app, '_cached_overlay'):
             self.assertIsNotNone(self.app._cached_overlay)
             self.assertEqual(self.app._cached_overlay_size, (540, 720))

    def test_add_guide_overlay_resize(self):
        # Test that resizing the input frame updates the overlay

        # Initial call (540x720)
        frame1 = Image.new('RGB', (540, 720), (100, 100, 100))
        self.app._add_guide_overlay(frame1)

        if hasattr(self.app, '_cached_overlay_size'):
             self.assertEqual(self.app._cached_overlay_size, (540, 720))

        # Resize frame (e.g. window resize)
        frame2 = Image.new('RGB', (270, 360), (100, 100, 100))
        result2 = self.app._add_guide_overlay(frame2)

        self.assertEqual(result2.size, (270, 360))

        if hasattr(self.app, '_cached_overlay_size'):
             self.assertEqual(self.app._cached_overlay_size, (270, 360))

if __name__ == '__main__':
    unittest.main()
