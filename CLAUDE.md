# CLAUDE.md - AI Assistant Guide for ID Photo Booth

## Project Overview

This is a **Staff ID Photo Booth Application** - a Python-based kiosk application for capturing staff ID photos. It uses a webcam to display a live preview with a head outline guide, captures photos on user input, and optionally removes the background using BiRefNet-Portrait AI model.

## Repository Structure

```
kiosk/
├── id_photo_booth.py      # Main application (single-file app)
├── head_outline_720x540.png  # Head outline overlay for photo positioning
├── shutter_sound.wav      # Audio feedback for photo capture
├── README.md              # User documentation
├── CLAUDE.md              # AI assistant guide (this file)
├── models/                # Cached BiRefNet model (created on first run, ~400MB; add this to .gitignore)
└── id_photos/             # Output directory (created at runtime; typically not committed)
```

## Technology Stack

- **Python 3.x** - Main language
- **customtkinter** - Modern themed tkinter UI
- **OpenCV (cv2)** - Webcam capture and image processing
- **Pillow (PIL)** - Image manipulation
- **pygame** - Audio playback for shutter sound
- **torch + transformers** - BiRefNet-Portrait model for background removal (optional)

## Key Application Features

1. **Live webcam preview** with head outline guide overlay
2. **Fullscreen kiosk mode** by default
3. **Two background options**:
   - No background removal (original photo)
   - BiRefNet-Portrait AI background removal (if available)
4. **300x400px output** - Standard ID card photo dimensions
5. **Custom filename** entry for saved photos

## Architecture

The application is a single-file design with one main class:

### `IDPhotoBooth` Class

- `__init__`: Initializes UI, camera, and loads BiRefNet model asynchronously
- `start_camera()`: Opens webcam and starts video loop
- `_update_video()`: Main video display loop (30 FPS target)
- `capture_photo()`: Triggers photo capture with flash/sound feedback
- `_process_capture()`: Background thread for image processing
- `_show_preview()`: Modal dialog for photo review and save options

## Configuration Constants

Located at the top of `IDPhotoBooth` class:

```python
OUTPUT_WIDTH = 300      # Final photo width
OUTPUT_HEIGHT = 400     # Final photo height
DISPLAY_WIDTH = 540     # Preview window width
DISPLAY_HEIGHT = 720    # Preview window height
```

## Development Guidelines

### Running the Application

```bash
# Basic requirements
pip install opencv-python pillow numpy pygame customtkinter

# Optional: For background removal
pip install torch torchvision transformers

# Run
python id_photo_booth.py
```

### Key Controls

- **Space/Enter**: Capture photo
- **Escape**: Exit application
- **Exit button**: Red button below capture button to exit
- **Mouse click**: Capture button in UI

### Important Implementation Notes

1. **BiRefNet Loading**: The model loads asynchronously after UI is ready to avoid blocking. Progress indicator shows during load. Runs on CPU only for broader compatibility. Model is cached locally in `./models/` directory after first download (~400MB).

2. **Thread Safety**: Photo processing runs in background thread; UI updates use `root.after()` for thread-safe callbacks.

3. **Aspect Ratio**: Camera feed is cropped to 3:4 portrait ratio to match output dimensions.

4. **Overlay System**: Head outline PNG is loaded and colorized (black to light blue) at runtime.

5. **trust_remote_code**: BiRefNet model requires `trust_remote_code=True` - see security note in code.

### Modifying Background Removal

Background removal is handled in `_process_capture()` method. The key section:

```python
# BiRefNet requires image dimensions divisible by 32
# Process at 288x384, then resize back to 300x400
```

To add a new background removal method:
1. Add availability check at module level
2. Process in `_process_capture()` creating a new version variable
3. Add to `versions` dict in `_show_preview()`
4. Add radio button option in the preview dialog

### Output

Photos are saved to `./id_photos/` directory with user-specified filenames as JPEG (95% quality).

## Testing

No automated tests currently. Manual testing checklist:

- [ ] Camera initializes correctly
- [ ] Head outline displays properly
- [ ] Flash and shutter sound work
- [ ] Photo captures in correct dimensions
- [ ] BiRefNet background removal works (if available)
- [ ] Preview dialog shows both options
- [ ] File saves with correct name
- [ ] Retake function works
- [ ] ESC exits cleanly
- [ ] Exit button works

## Common Issues

1. **Camera not found**: Check webcam connection, may need to change `cv2.VideoCapture(0)` index
2. **BiRefNet fails to load**: May require significant RAM for CPU inference; falls back to no-removal only
3. **Overlay not showing**: Ensure `head_outline_720x540.png` exists in same directory
4. **No sound**: Ensure `shutter_sound.wav` exists and pygame is installed
5. **Slow background removal**: BiRefNet runs on CPU; first inference may be slow while model warms up
