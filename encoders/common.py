"""
common.py - shared helpers: font loading, text masks, video and audio I/O.

All encoders work on a coarse "cell grid" (e.g. 320x180 cells for 1280x720
with 4 px cells). Frames are generated at grid resolution and upscaled with
nearest-neighbour scaling by ffmpeg, so every cell stays a crisp square block.
Big blocks survive lossy compression (YouTube, Messenger, Discord) far better
than single pixels.
"""

import os
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

FONT_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/seguibl.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]


def load_font(size_px):
    """Return a bold TrueType font that supports Polish characters."""
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size_px)
    raise SystemExit("Nie znaleziono pogrubionej czcionki - dopisz ścieżkę do FONT_CANDIDATES w encoders/common.py.")


def split_screens(text):
    """Split a message into screens; '|' separates them."""
    screens = [s.strip() for s in text.split("|") if s.strip()]
    if not screens:
        raise SystemExit("Wiadomość jest pusta.")
    return screens


def text_mask(text, grid_w, grid_h, fill=0.8):
    """
    Render text centred in a (grid_h, grid_w) boolean mask.

    The text is drawn 8x larger and box-downsampled, so letter edges land
    cleanly on the cell grid. `fill` is the maximum share of the height used.
    """
    scale = 8
    w, h = grid_w * scale, grid_h * scale
    size = int(h * fill)
    font = load_font(size)
    while size > 8:
        box = font.getbbox(text)
        if box[2] - box[0] <= w * 0.92 and box[3] - box[1] <= h * fill:
            break
        size = int(size * 0.92)
        font = load_font(size)
    img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(img)
    box = draw.textbbox((0, 0), text, font=font)
    x = (w - (box[2] - box[0])) // 2 - box[0]
    y = (h - (box[3] - box[1])) // 2 - box[1]
    draw.text((x, y), text, fill=255, font=font)
    return np.asarray(img.resize((grid_w, grid_h), Image.BOX)) > 110


def text_strip(text, grid_h, pad=None, stretch=1.0):
    """
    Render one line of text into a boolean mask of fixed height and natural width
    (used where the text runs along the time axis: slit-scan, spectrogram).
    `stretch` < 1 makes the letters narrower, i.e. shorter in time.
    """
    scale = 8
    h = grid_h * scale
    font = load_font(int(h * 0.75))
    box = font.getbbox(text)
    pad = grid_h // 3 if pad is None else pad
    w = (box[2] - box[0]) + 2 * pad * scale
    img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(img)
    draw.text((pad * scale - box[0], (h - (box[3] - box[1])) // 2 - box[1]), text, fill=255, font=font)
    grid_w = max(1, int(w / scale * stretch))
    return np.asarray(img.resize((grid_w, grid_h), Image.BOX)) > 110


def random_cells(rng, shape):
    """Binary noise: each cell is 0 or 255 with equal probability."""
    return rng.integers(0, 2, shape, dtype=np.uint8) * 255


class VideoWriter:
    """Write grid-resolution grayscale frames to an H.264 MP4, upscaled with crisp blocks."""

    def __init__(self, path, grid_w, grid_h, width, height, fps, crf=16, audio=None):
        self.path = path
        params = ["-vf", f"scale={width}:{height}:flags=neighbor", "-crf", str(crf), "-preset", "veryfast"]
        if audio:
            params += ["-b:a", "192k", "-shortest"]
        self._gen = imageio_ffmpeg.write_frames(
            path, (grid_w, grid_h), pix_fmt_in="gray", pix_fmt_out="yuv420p", fps=fps,
            codec="libx264", quality=None, macro_block_size=1, output_params=params,
            audio_path=audio, audio_codec="aac" if audio else None,
        )
        self._gen.send(None)
        self.count = 0

    def send(self, frame):
        self._gen.send(np.ascontiguousarray(frame, dtype=np.uint8))
        self.count += 1

    def close(self):
        self._gen.close()


def read_video(path, grid=1):
    """
    Read a video as grayscale uint8 frames (generator). Returns (meta, frames).

    `grid` > 1 samples the centre pixel of every grid x grid block, which turns
    a block video back into its cell grid and ignores blurry block edges.
    """
    gen = imageio_ffmpeg.read_frames(path, pix_fmt="gray", bpp=1)
    meta = gen.__next__()
    w, h = meta["size"]

    def frames():
        off = grid // 2
        for raw in gen:
            f = np.frombuffer(raw, dtype=np.uint8).reshape(h, w)
            yield f[off::grid, off::grid] if grid > 1 else f

    return meta, frames()


def save_png(path, gray, scale=1):
    img = Image.fromarray(np.asarray(gray, dtype=np.uint8))
    if scale != 1:
        img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    img.save(path)
    return path


def normalize(arr):
    """Stretch any array to the full 0-255 range."""
    arr = np.asarray(arr, dtype=np.float32)
    lo, hi = float(arr.min()), float(arr.max())
    if hi - lo < 1e-9:
        return np.zeros(arr.shape, dtype=np.uint8)
    return ((arr - lo) / (hi - lo) * 255).astype(np.uint8)


def write_wav(path, samples, rate):
    """Write mono float samples (-1..1) as 16-bit PCM WAV."""
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def read_audio(path, rate):
    """Decode the audio of any file (WAV, MP3, MP4...) to mono float samples via ffmpeg."""
    import subprocess

    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", path, "-vn", "-ac", "1",
           "-ar", str(rate), "-f", "s16le", "-"]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype="<i2").astype(np.float32) / 32768.0
