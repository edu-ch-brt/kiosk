#!/usr/bin/env python3
"""
Staff ID Photo Booth Application

A webcam-based photo booth for capturing staff ID photos.
Displays a head outline guide, captures photos on button press,
optionally removes background using BiRefNet-Portrait, and saves as 300x400px JPG.

Requirements:
    pip install opencv-python pillow numpy pygame customtkinter

Optional (for background removal):
    pip install torch torchvision transformers

Usage:
    python id_photo_booth.py

Controls:
    - Space or Enter: Capture photo
    - Escape: Exit application
    - Click "Capture Photo" button
"""

import cv2
import numpy as np
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from datetime import datetime
from pathlib import Path
import threading
import io
import re
import traceback

# Try to import pygame for audio feedback
try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False
    print("Warning: pygame not installed. Shutter sound will be disabled.")
    print("Install with: pip install pygame")

# Try to import BiRefNet-Portrait for background removal
try:
    import torch
    from transformers import AutoModelForImageSegmentation
    BIREFNET_AVAILABLE = True
except ImportError:
    BIREFNET_AVAILABLE = False
    print("Note: BiRefNet-Portrait not available. Background removal will be disabled.")
    print("Install with: pip install torch torchvision transformers")


class IDPhotoBooth:
    """Main application class for the ID Photo Booth."""

    # Output image dimensions for ID card
    OUTPUT_WIDTH = 300
    OUTPUT_HEIGHT = 400

    # Display dimensions (portrait mode, 3:4 aspect ratio)
    DISPLAY_WIDTH = 540
    DISPLAY_HEIGHT = 720

    def __init__(self):
        """Initialize the photo booth application."""
        # Set customtkinter theme
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("Staff ID Photo Booth")

        # Configure for portrait display
        self.root.geometry(f"{self.DISPLAY_WIDTH}x{self.DISPLAY_HEIGHT}")

        # Enable fullscreen mode for kiosk deployment
        self.root.attributes('-fullscreen', True)

        # State variables
        self.camera = None
        self.running = False
        self.current_frame = None
        self.processing = False

        # Load the head outline overlay
        self.head_outline = self._load_head_outline()

        # Caching for the guide overlay (improves frame processing time by ~10x, from ~24ms to ~2.4ms)
        self._cached_overlay = None
        self._cached_overlay_key = None

        # Initialize audio feedback
        self.shutter_sound = None
        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.init()
                sound_path = Path(__file__).parent / "shutter_sound.wav"
                if sound_path.exists():
                    self.shutter_sound = pygame.mixer.Sound(str(sound_path))
            except Exception as e:
                print(f"Warning: Could not load shutter sound: {e}")

        # Initialize BiRefNet model asynchronously to avoid blocking UI
        self.birefnet_model = None
        self.birefnet_loading = False

        # Output directory for photos
        self.output_dir = Path("id_photos")
        self.output_dir.mkdir(exist_ok=True)

        # Model cache directory (stores downloaded BiRefNet model locally)
        self.model_cache_dir = Path(__file__).parent / "models"
        self.model_cache_dir.mkdir(exist_ok=True)

        # Setup UI
        self._setup_ui()

        # Bind keyboard shortcuts
        self.root.bind('<space>', lambda e: self.capture_photo())
        self.root.bind('<Return>', lambda e: self.capture_photo())
        self.root.bind('<Escape>', lambda e: self.quit_app())

    def _load_head_outline(self):
        """Load and prepare the head outline overlay image."""
        # Check for exact-size outline first (540x720)
        exact_size_path = Path(__file__).parent / "head_outline_720x540.png"
        if exact_size_path.exists():
            img = Image.open(exact_size_path).convert('RGBA')
            return img
        # No outline provided
        return None

    def _setup_ui(self):
        """Setup the user interface."""
        # Main container
        self.main_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # Title
        title_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        title_frame.pack(fill=tk.X, pady=(20, 10))

        title_label = ctk.CTkLabel(
            title_frame,
            text="STAFF ID PHOTO",
            font=('Helvetica Neue', 28, 'bold')
        )
        title_label.pack()

        subtitle_label = ctk.CTkLabel(
            title_frame,
            text="Position your head within the outline",
            font=('Helvetica Neue', 14),
            text_color='#888899'
        )
        subtitle_label.pack(pady=(5, 0))

        # Video display area - takes up most of the screen
        self.video_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color='#0d0d1a',
            border_width=2,
            border_color='#3d3d5c'
        )
        self.video_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # Canvas for video display (keep as tk.Canvas - customtkinter doesn't replace Canvas)
        self.canvas = tk.Canvas(
            self.video_frame,
            bg='#0d0d1a',
            highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Status and controls at bottom
        controls_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        controls_frame.pack(fill=tk.X, pady=(10, 30))

        # Status label
        self.status_var = tk.StringVar(value="Initializing camera...")
        self.status_label = ctk.CTkLabel(
            controls_frame,
            textvariable=self.status_var,
            font=('Helvetica Neue', 12),
            text_color='#66cc99'
        )
        self.status_label.pack(pady=(0, 10))

        # BiRefNet loading progress indicator (hidden by default)
        self.loading_frame = ctk.CTkFrame(controls_frame, fg_color="transparent")

        self.progress_bar = ctk.CTkProgressBar(
            self.loading_frame,
            width=300,
            height=10,
            mode="indeterminate"
        )
        self.progress_bar.pack(pady=(0, 5))

        self.loading_text = ctk.CTkLabel(
            self.loading_frame,
            text="Calculating all the hard stuff now so taking photos is fast.",
            font=('Helvetica Neue', 10),
            text_color='#888899'
        )
        self.loading_text.pack()

        # Capture button - large and prominent
        self.capture_btn = ctk.CTkButton(
            controls_frame,
            text="📷  CAPTURE PHOTO",
            font=('Helvetica Neue', 18, 'bold'),
            fg_color='#4a6fa5',
            hover_color='#5a8fc5',
            height=60,
            width=300,
            corner_radius=10,
            command=self.capture_photo
        )
        self.capture_btn.pack(pady=10)

        # Exit button
        self.exit_btn = ctk.CTkButton(
            controls_frame,
            text="Exit",
            font=('Helvetica Neue', 12),
            fg_color='#cc4444',
            hover_color='#dd5555',
            height=35,
            width=100,
            corner_radius=8,
            command=self.quit_app
        )
        self.exit_btn.pack(pady=(10, 0))

        # Instructions
        instructions = ctk.CTkLabel(
            controls_frame,
            text="Press SPACE or ENTER to capture • ESC to exit",
            font=('Helvetica Neue', 10),
            text_color='#555566'
        )
        instructions.pack(pady=(10, 0))

        # Processing overlay (hidden by default)
        self.processing_label = ctk.CTkLabel(
            self.main_frame,
            text="Processing...",
            font=('Helvetica Neue', 24, 'bold')
        )

    def _load_birefnet_async(self):
        """Load BiRefNet model asynchronously in background thread."""
        if not BIREFNET_AVAILABLE or self.birefnet_loading:
            return

        self.birefnet_loading = True

        # Show progress indicator
        self.loading_frame.pack(pady=(0, 15))
        self.progress_bar.start()

        def load_model():
            """Background thread function to load BiRefNet model."""
            try:
                print("Loading BiRefNet-Portrait model in background...")

                # Safely update status
                try:
                    self.root.after(0, lambda: self.status_var.set("🔄 Loading AI model..."))
                except (tk.TclError, RuntimeError):
                    return

                # NOTE: BiRefNet requires custom model code from the Hugging Face hub.
                # Setting trust_remote_code=True allows that code to be executed when
                # loading the model, but it also enables arbitrary code execution from
                # the remote repository. Only use this with trusted and vetted model
                # sources, and be aware of the associated security risk.
                #
                # The model is cached locally in ./models/ for faster subsequent loads.
                # low_cpu_mem_usage=False and device_map settings prevent "meta tensor"
                # errors on some systems.

                # Force CPU device to prevent meta tensor issues during model init
                if hasattr(torch, 'set_default_device'):
                    torch.set_default_device('cpu')

                model = AutoModelForImageSegmentation.from_pretrained(
                    "ZhengPeng7/BiRefNet",
                    trust_remote_code=True,
                    cache_dir=self.model_cache_dir,
                    low_cpu_mem_usage=False,
                    device_map=None
                )
                model.eval()
                # Run on CPU only
                model = model.to("cpu")

                # Update on main thread
                def update_model():
                    try:
                        self.birefnet_model = model
                        self.birefnet_loading = False
                        print("✓ BiRefNet-Portrait model loaded successfully")

                        # Hide progress indicator
                        self.progress_bar.stop()
                        self.loading_frame.pack_forget()

                        if not self.processing:
                            self.status_var.set("Ready - Position yourself in the outline")
                    except (tk.TclError, RuntimeError, AttributeError) as e:
                        print(f"Could not update UI after model load: {e}")

                try:
                    self.root.after(0, update_model)
                except (tk.TclError, RuntimeError):
                    pass

            except Exception as e:
                print(f"✗ Warning: Could not load BiRefNet model")
                print(f"Error type: {type(e).__name__}")
                print(f"Error message: {e}")
                print("Full traceback:")
                traceback.print_exc()

                def update_error():
                    try:
                        self.birefnet_model = None
                        self.birefnet_loading = False

                        # Hide progress indicator
                        self.progress_bar.stop()
                        self.loading_frame.pack_forget()

                        if not self.processing:
                            self.status_var.set("Ready - Position yourself in the outline")
                    except (tk.TclError, RuntimeError, AttributeError):
                        pass

                try:
                    self.root.after(0, update_error)
                except (tk.TclError, RuntimeError):
                    pass

        # Start loading in background thread
        thread = threading.Thread(target=load_model, daemon=True)
        thread.start()

    def start_camera(self):
        """Initialize and start the webcam."""
        # Try to open webcam
        self.camera = cv2.VideoCapture(0)

        if not self.camera.isOpened():
            messagebox.showerror(
                "Camera Error",
                "Could not open webcam. Please check connection."
            )
            return False

        # Configure camera for best quality
        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 540)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.camera.set(cv2.CAP_PROP_FPS, 30)

        self.running = True
        self.status_var.set("Ready - Position yourself in the outline")

        # Start video update loop
        self._update_video()

        # Load BiRefNet model asynchronously after UI is ready
        self.root.after(500, self._load_birefnet_async)

        return True

    def _update_video(self):
        """Update the video display with the current camera frame."""
        if not self.running:
            return

        # Check if root window still exists
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return

        ret, frame = self.camera.read()
        if ret:
            # Mirror the frame horizontally for natural movement
            frame = cv2.flip(frame, 1)

            # Crop frame to 3:4 aspect ratio (portrait)
            frame_h, frame_w = frame.shape[:2]
            target_aspect = 3 / 4  # width / height
            current_aspect = frame_w / frame_h

            if current_aspect > target_aspect:
                # Frame is too wide, crop width
                new_width = int(frame_h * target_aspect)
                x_offset = (frame_w - new_width) // 2
                frame = frame[:, x_offset:x_offset + new_width]
            else:
                # Frame is too tall, crop height
                new_height = int(frame_w / target_aspect)
                y_offset = (frame_h - new_height) // 2
                frame = frame[y_offset:y_offset + new_height, :]

            # Store cropped frame for capture
            self.current_frame = frame.copy()

            # Convert to RGB for display
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Get canvas dimensions
            self.canvas.update_idletasks()
            canvas_width = self.canvas.winfo_width()
            canvas_height = self.canvas.winfo_height()

            if canvas_width > 1 and canvas_height > 1:
                # Calculate scaling to fit canvas while maintaining 3:4 aspect ratio
                frame_h, frame_w = frame_rgb.shape[:2]
                scale = min(canvas_width / frame_w, canvas_height / frame_h)

                new_width = int(frame_w * scale)
                new_height = int(frame_h * scale)

                # Resize frame
                frame_resized = cv2.resize(
                    frame_rgb,
                    (new_width, new_height),
                    interpolation=cv2.INTER_LINEAR
                )

                # Convert to PIL Image
                pil_image = Image.fromarray(frame_resized)

                # Add the guide overlay
                pil_image = self._add_guide_overlay(pil_image)

                # Convert to PhotoImage
                self.photo = ImageTk.PhotoImage(pil_image)

                # Center on canvas
                x_offset = (canvas_width - new_width) // 2
                y_offset = (canvas_height - new_height) // 2

                self.canvas.delete("all")
                self.canvas.create_image(
                    x_offset, y_offset,
                    anchor=tk.NW,
                    image=self.photo
                )

        # Schedule next update (30 FPS target)
        if self.running:
            self.root.after(33, self._update_video)

    def _add_guide_overlay(self, image):
        """Add the head outline guide to the image."""
        img_width, img_height = image.size

        # Create cache key based on dimensions and object identity
        cache_key = (img_width, img_height, id(self.head_outline))

        if self._cached_overlay_key != cache_key:
            # Need to regenerate the overlay
            overlay = Image.new('RGBA', (img_width, img_height), (0, 0, 0, 0))

            if self.head_outline is not None:
                # Scale outline to match display area exactly (edge-to-edge)
                outline_orig_w, outline_orig_h = self.head_outline.size

                # Check if we need to scale the outline to match the current display size
                if img_width != outline_orig_w or img_height != outline_orig_h:
                    # Scale outline proportionally to match the display
                    scaled_outline = self.head_outline.resize(
                        (img_width, img_height),
                        Image.Resampling.LANCZOS
                    )
                else:
                    # Use at original size
                    scaled_outline = self.head_outline

                outline_array = np.array(scaled_outline)

                if outline_array.shape[2] == 4:
                    # Find pixels that have content (non-transparent and dark)
                    alpha_mask = outline_array[:, :, 3] > 50
                    # Check for dark pixels (the black outline)
                    dark_mask = (outline_array[:, :, 0] < 100) & (outline_array[:, :, 1] < 100) & (outline_array[:, :, 2] < 100)
                    mask = alpha_mask & dark_mask

                    # Convert black to light blue
                    outline_array[mask, 0] = 100  # R
                    outline_array[mask, 1] = 180  # G
                    outline_array[mask, 2] = 255  # B
                    outline_array[mask, 3] = 200  # Semi-transparent

                    # Make white/light areas transparent
                    light_mask = alpha_mask & ~dark_mask
                    outline_array[light_mask, 3] = 0

                final_outline = Image.fromarray(outline_array.astype(np.uint8))

                # Position at (0, 0) for edge-to-edge display
                overlay.paste(final_outline, (0, 0), final_outline)
                self._cached_overlay = overlay
            else:
                # Draw a simple ellipse if no outline image provided
                from PIL import ImageDraw
                draw = ImageDraw.Draw(overlay)

                # Use fallback ratios if defined, otherwise defaults
                width_ratio = getattr(self, 'ELLIPSE_WIDTH_RATIO', 0.6)
                height_ratio = getattr(self, 'ELLIPSE_HEIGHT_RATIO', 0.7)
                y_offset = getattr(self, 'ELLIPSE_Y_OFFSET', -0.05)

                # Calculate ellipse dimensions for 3:4 aspect
                ellipse_width = int(img_width * width_ratio)
                ellipse_height = int(img_height * height_ratio)

                # Center position with vertical offset
                center_x = img_width // 2
                center_y = int(img_height // 2 + img_height * y_offset)

                # Ellipse bounding box
                x1 = center_x - ellipse_width // 2
                y1 = center_y - ellipse_height // 2
                x2 = center_x + ellipse_width // 2
                y2 = center_y + ellipse_height // 2

                # Draw dashed ellipse
                outline_color = (100, 180, 255, 200)  # Light blue, semi-transparent
                draw.ellipse([x1, y1, x2, y2], outline=outline_color, width=3)
                self._cached_overlay = overlay

            self._cached_overlay_key = cache_key

        # Composite overlay onto image using paste instead of alpha_composite for ~10x speedup
        # paste() operations on Image objects modify the object in place. Use copy() so we don't
        # modify the cached image when applying it, keeping it side-effect free.
        if image.mode != 'RGBA':
            result = image.copy()
            result.paste(self._cached_overlay, (0, 0), self._cached_overlay)
            return result
        else:
            result = Image.alpha_composite(image, self._cached_overlay)
            return result.convert('RGB')

    def _show_flash(self):
        """Show a brief white flash effect on the canvas."""
        # Create a white rectangle covering the entire canvas
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        flash_id = self.canvas.create_rectangle(
            0, 0, canvas_width, canvas_height,
            fill='white',
            outline=''
        )

        # Remove the flash after 150ms
        self.root.after(150, lambda: self.canvas.delete(flash_id))

    def _play_shutter_sound(self):
        """Play the shutter sound effect if available."""
        if self.shutter_sound is not None:
            try:
                self.shutter_sound.play()
            except Exception as e:
                print(f"Error playing shutter sound: {e}")

    def capture_photo(self):
        """Capture and process the current frame."""
        if self.processing or self.current_frame is None:
            return

        # Show visual and audio feedback
        self._show_flash()
        self._play_shutter_sound()

        self.processing = True
        self.status_var.set("📸 Capturing and processing...")
        self.capture_btn.configure(state=tk.DISABLED)

        # Process in background thread
        thread = threading.Thread(target=self._process_capture)
        thread.start()

    def _process_capture(self):
        """Process the captured image (runs in background thread)."""
        try:
            # Get the current frame (already cropped to 3:4 aspect ratio)
            if self.current_frame is None:
                raise ValueError("No frame available")
            frame = self.current_frame.copy()

            # Convert BGR to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(frame_rgb)

            # Resize to final output dimensions for all versions
            resized_image = pil_image.resize(
                (self.OUTPUT_WIDTH, self.OUTPUT_HEIGHT),
                Image.Resampling.LANCZOS
            )

            # Version 1: No background removal
            self.root.after(0, lambda: self.status_var.set("🎨 Processing versions..."))
            version_no_removal = resized_image.convert('RGB')

            # Version 2: BiRefNet-Portrait background removal
            version_birefnet = None
            if self.birefnet_model is not None:
                try:
                    self.root.after(0, lambda: self.status_var.set("🎨 Processing with BiRefNet..."))

                    # BiRefNet requires image dimensions divisible by 32
                    # Resize to compatible dimensions, process, then resize back
                    # For 3:4 aspect ratio, use 288x384 (9x32 and 12x32)
                    birefnet_width = 288
                    birefnet_height = 384

                    input_image = resized_image.resize(
                        (birefnet_width, birefnet_height),
                        Image.Resampling.LANCZOS
                    ).convert('RGB')

                    input_tensor = torch.from_numpy(np.array(input_image)).permute(2, 0, 1).unsqueeze(0).float() / 255.0
                    input_tensor = input_tensor.to('cpu')

                    # Generate mask (CPU only)
                    with torch.no_grad():
                        model_output = self.birefnet_model(input_tensor)

                        # Normalize model output to a tensor and validate shape
                        # Expected common formats:
                        #   - Tensor of shape (B, C, H, W) or (B, H, W) with B=batch size
                        #   - Tuple of tensors
                        if isinstance(model_output, (list, tuple)):
                            if not model_output:
                                raise ValueError("BiRefNet returned an empty output sequence")
                            model_output = model_output[0]

                        if not torch.is_tensor(model_output):
                            raise TypeError(f"Unexpected BiRefNet output type: {type(model_output)}")

                        if model_output.dim() == 4:
                            # (B, C, H, W) or (B, 1, H, W)
                            if model_output.size(0) < 1:
                                raise ValueError("BiRefNet output has zero batch size")
                            mask_tensor = model_output[0]
                            # If there is a channel dimension, take the first channel
                            if mask_tensor.dim() == 3 and mask_tensor.size(0) >= 1:
                                mask_tensor = mask_tensor[0]
                        elif model_output.dim() == 3:
                            # (C, H, W) or (B, H, W) with B folded into C
                            mask_tensor = model_output[0]
                        elif model_output.dim() == 2:
                            # (H, W)
                            mask_tensor = model_output
                        else:
                            raise ValueError(f"Unexpected BiRefNet output shape: {tuple(model_output.shape)}")

                        mask = (mask_tensor > 0.5).cpu().numpy().astype(np.uint8) * 255

                    # Apply mask at BiRefNet processing size
                    mask_image = Image.fromarray(mask).convert('L')
                    result_image = Image.new('RGBA', input_image.size)
                    result_image.paste(input_image, mask=mask_image)

                    # Create white background
                    white_bg = Image.new('RGBA', result_image.size, (255, 255, 255, 255))
                    composited = Image.alpha_composite(white_bg, result_image)

                    # Resize back to final output dimensions (300x400)
                    version_birefnet = composited.resize(
                        (self.OUTPUT_WIDTH, self.OUTPUT_HEIGHT),
                        Image.Resampling.LANCZOS
                    ).convert('RGB')

                except Exception as e:
                    print(f"BiRefNet processing failed: {e}")
                    version_birefnet = None

            # Generate temporary filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            temp_filename = self.output_dir / f"temp_{timestamp}.jpg"

            # Save default version (no removal)
            default_version = version_no_removal
            default_version.save(temp_filename, 'JPEG', quality=95)

            # Update UI on main thread with all versions
            self.root.after(0, lambda: self._capture_complete(
                str(temp_filename),
                version_no_removal,
                version_birefnet
            ))

        except Exception as e:
            self.root.after(0, lambda: self._capture_error(str(e)))

    def _capture_complete(self, filename, version_no_removal, version_birefnet):
        """Handle successful capture completion."""
        self.processing = False
        self.capture_btn.configure(state=tk.NORMAL)
        self.status_var.set("✅ Photo captured - Choose background option")

        # Show preview dialog with versions
        self._show_preview(filename, version_no_removal, version_birefnet)

    def _capture_error(self, error_msg):
        """Handle capture error."""
        self.processing = False
        self.capture_btn.configure(state=tk.NORMAL)
        self.status_var.set(f"❌ Error: {error_msg}")
        messagebox.showerror("Capture Error", f"Failed to process photo:\n{error_msg}")

    def _show_preview(self, filename, version_no_removal, version_birefnet):
        """Show a preview of the captured photo with background removal options."""
        preview_window = ctk.CTkToplevel(self.root)
        preview_window.title("Photo Preview")

        # Position dialog centered on screen
        dialog_width = 420
        dialog_height = 720
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - dialog_width) // 2
        y = (screen_height - dialog_height) // 2
        preview_window.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")

        # Make sure dialog appears on top of fullscreen window
        preview_window.transient(self.root)
        preview_window.attributes('-topmost', True)
        preview_window.grab_set()  # Make it modal

        # Handle window close to clean up temp file
        def on_window_close():
            """Clean up temp file when window is closed directly."""
            try:
                Path(filename).unlink()
                self.status_var.set("Photo discarded")
            except Exception as e:
                print(f"Warning: Could not delete temp file on window close: {e}")
            preview_window.destroy()

        preview_window.protocol("WM_DELETE_WINDOW", on_window_close)

        # Store available versions
        versions = {
            'no_removal': version_no_removal,
            'birefnet': version_birefnet
        }

        # Title
        ctk.CTkLabel(
            preview_window,
            text="Photo Captured!",
            font=('Helvetica Neue', 16, 'bold')
        ).pack(pady=(20, 10))

        # Image label
        img_label = ctk.CTkLabel(preview_window, text="")
        img_label.pack(pady=10)

        # Background removal options - default to birefnet if available
        bg_option_var = tk.StringVar(value='birefnet' if version_birefnet else 'no_removal')

        def update_preview():
            """Update preview image based on selected option."""
            option = bg_option_var.get()
            selected_version = versions.get(option)

            if selected_version is None:
                return

            # Scale for preview using CTkImage for HighDPI support
            preview_img = selected_version.resize((300, 400), Image.Resampling.LANCZOS)
            ctk_image = ctk.CTkImage(light_image=preview_img, dark_image=preview_img, size=(300, 400))

            img_label.configure(image=ctk_image)
            img_label.image = ctk_image  # Keep reference

        # Background removal options frame
        options_frame = ctk.CTkFrame(preview_window, fg_color="#2b2b2b")
        options_frame.pack(pady=(10, 5), padx=20, fill=tk.X)

        # Frame title
        ctk.CTkLabel(
            options_frame,
            text="Background Removal",
            font=('Helvetica Neue', 11, 'bold')
        ).pack(pady=(10, 5))

        # Radio button 1: No removal
        ctk.CTkRadioButton(
            options_frame,
            text="No background removal (original)",
            variable=bg_option_var,
            value='no_removal',
            font=('Helvetica Neue', 10),
            command=update_preview
        ).pack(anchor=tk.W, padx=10, pady=2)

        # Radio button 2: BiRefNet
        birefnet_text = "BiRefNet-Portrait (AI background removal)" if version_birefnet else "BiRefNet-Portrait (not available)"
        birefnet_radio = ctk.CTkRadioButton(
            options_frame,
            text=birefnet_text,
            variable=bg_option_var,
            value='birefnet',
            font=('Helvetica Neue', 10),
            text_color='#ffffff' if version_birefnet else '#666677',
            command=update_preview
        )
        birefnet_radio.pack(anchor=tk.W, padx=10, pady=2)
        if not version_birefnet:
            birefnet_radio.configure(state=tk.DISABLED)

        # Initial preview
        update_preview()

        # Filename entry section
        filename_frame = ctk.CTkFrame(preview_window, fg_color="transparent")
        filename_frame.pack(pady=(10, 5))

        ctk.CTkLabel(
            filename_frame,
            text="Save as:",
            font=('Helvetica Neue', 11)
        ).pack(side=tk.LEFT, padx=(0, 5))

        filename_var = tk.StringVar(value="")
        filename_entry = ctk.CTkEntry(
            filename_frame,
            textvariable=filename_var,
            font=('Helvetica Neue', 11),
            width=200,
            height=35
        )
        filename_entry.pack(side=tk.LEFT)
        filename_entry.focus_set()

        ctk.CTkLabel(
            filename_frame,
            text=".jpg",
            font=('Helvetica Neue', 11),
            text_color='#888899'
        ).pack(side=tk.LEFT, padx=(2, 0))

        # Help text
        ctk.CTkLabel(
            preview_window,
            text="Enter staff name or ID number",
            font=('Helvetica Neue', 9),
            text_color='#666677'
        ).pack(pady=(2, 10))

        # Button container
        button_frame = ctk.CTkFrame(preview_window, fg_color="transparent")
        button_frame.pack(pady=10)

        # Retake button
        def retake_photo():
            """Delete the temp photo and close preview to allow retake."""
            try:
                Path(filename).unlink()
                self.status_var.set("Photo discarded - Ready for retake")
                preview_window.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to delete photo:\n{e}")

        # Keep photo button
        def keep_photo():
            """Save the selected version with user-specified filename."""
            entered_name = filename_var.get().strip()

            if not entered_name:
                messagebox.showerror(
                    "Filename Required",
                    "Please enter a filename before saving."
                )
                filename_entry.focus_set()
                return

            # Sanitize filename
            safe_name = re.sub(r'[<>:"/\\|?*]', '', entered_name)
            safe_name = safe_name.strip()

            if not safe_name:
                messagebox.showerror(
                    "Invalid Filename",
                    "Filename contains only invalid characters."
                )
                filename_entry.focus_set()
                return

            try:
                # Get selected version
                option = bg_option_var.get()
                selected_version = versions.get(option)

                if selected_version is None:
                    messagebox.showerror("Error", "Selected version not available.")
                    return

                # Create new filename path
                new_filename = self.output_dir / f"{safe_name}.jpg"

                # Check if file already exists
                if new_filename.exists():
                    response = messagebox.askyesno(
                        "File Exists",
                        f"A file named '{safe_name}.jpg' already exists.\n\nOverwrite?"
                    )
                    if not response:
                        filename_entry.focus_set()
                        return

                # Save selected version
                selected_version.save(new_filename, 'JPEG', quality=95)

                # Delete temp file (non-critical - don't fail the whole operation if this fails)
                try:
                    Path(filename).unlink()
                except Exception as cleanup_error:
                    print(f"Warning: Could not delete temp file: {cleanup_error}")

                self.status_var.set(f"✅ Saved as: {safe_name}.jpg")
                preview_window.destroy()

            except Exception as e:
                messagebox.showerror("Save Error", f"Failed to save photo:\n{e}")

        ctk.CTkButton(
            button_frame,
            text="🔄 Retake",
            font=('Helvetica Neue', 12),
            fg_color='#cc6644',
            hover_color='#dd7755',
            width=120,
            height=40,
            corner_radius=8,
            command=retake_photo
        ).pack(side=tk.LEFT, padx=5)

        ctk.CTkButton(
            button_frame,
            text="✓ Keep Photo",
            font=('Helvetica Neue', 12),
            fg_color='#4a6fa5',
            hover_color='#5a8fc5',
            width=140,
            height=40,
            corner_radius=8,
            command=keep_photo
        ).pack(side=tk.LEFT, padx=5)

        # Bind Enter key to keep photo
        filename_entry.bind('<Return>', lambda e: keep_photo())

    def quit_app(self):
        """Clean up and exit the application."""
        print("Shutting down application...")
        self.running = False

        # Stop progress bar if it's running
        try:
            if hasattr(self, 'progress_bar'):
                self.progress_bar.stop()
        except Exception as e:
            print(f"Note: Could not stop progress bar: {e}")

        # Release camera
        if self.camera is not None:
            try:
                self.camera.release()
                print("Camera released")
            except Exception as e:
                print(f"Note: Could not release camera: {e}")

        # Give a moment for any pending callbacks to complete
        try:
            self.root.update()
        except:
            pass

        # Quit and destroy window
        try:
            self.root.quit()
            print("Application quit successful")
        except Exception as e:
            print(f"Note: Could not quit cleanly: {e}")

        try:
            self.root.destroy()
            print("Window destroyed")
        except Exception as e:
            print(f"Note: Could not destroy window: {e}")

    def run(self):
        """Start the application."""
        if self.start_camera():
            self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
            self.root.mainloop()
        else:
            self.root.destroy()


def main():
    """Main entry point."""
    print("=" * 50)
    print("Staff ID Photo Booth")
    print("=" * 50)
    print()
    print("Starting application...")
    print("Controls:")
    print("  - SPACE or ENTER: Capture photo")
    print("  - ESC: Exit")
    print()

    app = IDPhotoBooth()
    app.run()


if __name__ == "__main__":
    main()
