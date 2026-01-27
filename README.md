# Staff ID Photo Booth

A fullscreen kiosk application for capturing staff ID photos with optional AI-powered background removal.

## Features

- Live webcam preview with head positioning guide
- Fullscreen kiosk mode for dedicated photo stations
- Optional AI background removal using BiRefNet-Portrait
- Shutter sound and flash feedback
- Custom filename entry for saved photos
- Standard 300x400px ID photo output

## Installation

### Requirements

- Python 3.8+
- Webcam

### Install Dependencies

```bash
# Core dependencies
pip install opencv-python pillow numpy pygame customtkinter

# Optional: For AI background removal
pip install torch torchvision transformers
```

## Usage

```bash
python id_photo_booth.py
```

The application launches in fullscreen mode.

### Controls

| Action | Input |
|--------|-------|
| Capture photo | Space, Enter, or click "Capture Photo" button |
| Exit application | Escape or click "Exit" button |

### Taking a Photo

1. Position yourself so your head fits within the blue outline guide
2. Press **Space**, **Enter**, or click the **Capture Photo** button
3. Review the captured photo in the preview dialog
4. Choose background option:
   - **No background removal** - keeps the original photo
   - **BiRefNet-Portrait** - AI removes the background (white background)
5. Enter a filename (staff name or ID number)
6. Click **Keep Photo** to save, or **Retake** for another attempt

### Output

Photos are saved to the `id_photos/` directory as JPEG files (95% quality) at 300x400 pixels.

## Configuration

To modify default settings, edit the constants at the top of the `IDPhotoBooth` class in `id_photo_booth.py`:

```python
OUTPUT_WIDTH = 300      # Final photo width (pixels)
OUTPUT_HEIGHT = 400     # Final photo height (pixels)
DISPLAY_WIDTH = 540     # Preview window width
DISPLAY_HEIGHT = 720    # Preview window height
```

## Troubleshooting

### Camera not detected
- Ensure webcam is connected and not in use by another application
- Try changing the camera index in `cv2.VideoCapture(0)` to `1` or `2`

### No shutter sound
- Ensure `shutter_sound.wav` exists in the same directory as the script
- Check that pygame is installed: `pip install pygame`

### Background removal not available
- Install PyTorch and Transformers: `pip install torch torchvision transformers`
- The BiRefNet model downloads automatically on first run (~400MB) and is cached in a `models/` directory next to the script

### Slow startup on first run
- First launch downloads the BiRefNet model (~400MB) which takes time depending on your internet connection
- Subsequent launches load from the local cache in the `models/` directory and are much faster

### Slow background removal
- BiRefNet runs on CPU, which may be slower than GPU
- First inference takes longer while the model warms up; subsequent captures are faster

## Files

| File | Description |
|------|-------------|
| `id_photo_booth.py` | Main application |
| `head_outline_720x540.png` | Head positioning overlay guide |
| `shutter_sound.wav` | Camera shutter audio feedback |
| `models/` | Cached BiRefNet model (created on first run) |
| `id_photos/` | Output directory for saved photos |

## License

MIT License
