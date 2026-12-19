"""
make_previews.py - regenerate the images and GIFs in docs/previews/ used by README.md.

Every preview goes through the real pipeline: encode to MP4/WAV, then reveal
from that compressed file, so the previews also prove each method survives
H.264/AAC compression.

  python tools/make_previews.py
"""

import os
import shutil
import sys
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


import hips  # noqa: E402
from encoders import motion, slitscan, subliminal, xorframes  # noqa: E402

OUT = os.path.join(ROOT, "docs", "previews")


def frames_to_gif(frames, gif, scale, fps):
    """Save exact two-colour grid frames as a GIF (tiny and artefact-free)."""
    imgs = [Image.fromarray(f).resize((f.shape[1] * scale, f.shape[0] * scale), Image.NEAREST).convert("1")
            for f in frames]
    imgs[0].save(gif, save_all=True, append_images=imgs[1:], duration=round(1000 / fps), loop=0, optimize=False)


def fit(path, width):
    img = Image.open(path).convert("L")
    img.resize((width, round(img.height * width / img.width)), Image.LANCZOS).save(path)


def side_by_side(images, path, gap=8):
    h = max(i.height for i in images)
    sheet = Image.new("L", (sum(i.width for i in images) + gap * (len(images) - 1), h), 60)
    x = 0
    for i in images:
        sheet.paste(i, (x, 0))
        x += i.width + gap
    sheet.save(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp()
    t = lambda name: os.path.join(tmp, name)  # noqa: E731
    o = lambda name: os.path.join(OUT, name)  # noqa: E731
    small = ["--width", "384", "--height", "216", "--seed", "7"]

    # motion: what the viewer sees (GIF) + what the decoder recovers (PNG)
    hips.main(["encode", "motion", "SIEMA|TO JEST|UKRYTE", "-o", t("motion.mp4"), "--cell", "3",
               "--fps", "25", "--screen-seconds", "2", "--gap-seconds", "0.5"] + small)
    frames_to_gif(list(motion.frames("SIEMA", 96, 54, 25, 2.5, 0.4, seed=7)), o("motion.gif"), 4, 25)
    hips.main(["reveal", "motion", t("motion.mp4"), "--cell", "3", "-o", t("motion_reveal.mp4")])
    shutil.copy(t("motion_reveal.png"), o("motion_reveal.png"))
    fit(o("motion_reveal.png"), 384)

    # spectrogram: hidden in the audio track of a video, revealed from the MP4
    hips.main(["encode", "spectrogram", "TAJNE HASŁO", "--into", t("motion.mp4"), "-o", t("spec.mp4"), "--seed", "7"])
    hips.main(["reveal", "spectrogram", t("spec.mp4"), "-o", o("spectrogram.png")])
    fit(o("spectrogram.png"), 640)

    # slitscan
    hips.main(["encode", "slitscan", "ZAJRZYJ W SZCZELINĘ", "-o", t("slit.mp4"), "--cell", "6", "--slit", "40"] + small)
    frames_to_gif(list(slitscan.frames("ZAJRZYJ W SZCZELINĘ", 64, 36, 40, seed=7))[:75], o("slitscan.gif"), 6, 25)
    hips.main(["reveal", "slitscan", t("slit.mp4"), "--cell", "6", "-o", o("slitscan_reveal.png")])
    fit(o("slitscan_reveal.png"), 640)

    # xorframes: frame A | frame B | A XOR B
    fr, pairs = xorframes.frames("XOR", 64, 36, 60, seed=7)
    a, b = pairs[0]
    big = lambda arr: Image.fromarray(arr).resize((256, 144), Image.NEAREST)  # noqa: E731
    side_by_side([big(fr[a]), big(fr[b]), big(fr[a] ^ fr[b])], o("xorframes.png"))

    # subliminal: GIF with the single flash frame, plus the frame the decoder found
    hips.main(["encode", "subliminal", "MIGNĘŁO?", "-o", t("sub.mp4"), "--cell", "2", "--seconds", "2"] + small)
    sub_frames, _ = subliminal.frames("MIGNĘŁO?", 96, 54, 40, seed=7)
    frames_to_gif(sub_frames, o("subliminal.gif"), 4, 20)
    hips.main(["reveal", "subliminal", t("sub.mp4"), "--cell", "2", "-o", t("sub.png")])
    found = sorted(f for f in os.listdir(tmp) if f.startswith("sub_") and f.endswith(".png"))
    shutil.copy(os.path.join(tmp, found[0]), o("subliminal_reveal.png"))
    fit(o("subliminal_reveal.png"), 384)

    shutil.rmtree(tmp, ignore_errors=True)
    for f in sorted(os.listdir(OUT)):
        print(f"  {f:<24} {os.path.getsize(os.path.join(OUT, f)) / 1024:7.0f} KB")


if __name__ == "__main__":
    main()
