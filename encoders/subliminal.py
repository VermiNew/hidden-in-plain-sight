"""
subliminal.py - the message flashes for a single frame inside TV static.

Encode:
  Seconds of random static; for each screen of the message, exactly one frame
  has the letters "printed" into the static (cells inside the letters are
  mostly white). At normal speed it is a barely noticeable flicker; stepping
  through the video frame by frame (VLC: key E) shows the text.

Reveal:
  Find the frames whose static is not uniform and save them, lightly blurred
  and contrast-stretched, so the letters read easily.
"""

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .common import VideoWriter, random_cells, read_video, split_screens, text_mask

NAME = "subliminal"
HELP = "tekst w jednej klatce ukrytej w szumie"


def add_encode_args(p):
    p.add_argument("--cell", type=int, default=4, help="rozmiar kropki szumu w px (domyślnie 4)")
    p.add_argument("--seconds", type=float, default=None, help="długość filmu; domyślnie 3 s na każdy ekran")
    p.add_argument("--density", type=float, default=0.9, help="udział białych kropek w literach, 0.5-1 (domyślnie 0.9)")


def frames(text, grid_w, grid_h, n_frames, density=0.9, seed=None):
    """Return (list of frames, indices of the message frames)."""
    rng = np.random.default_rng(seed)
    masks = [text_mask(s, grid_w, grid_h, fill=0.7) for s in split_screens(text)]
    # Spread the message frames evenly, with a little random jitter.
    slot = n_frames // len(masks)
    if slot < 4:
        raise SystemExit("Za krótki film na tyle ekranów - zwiększ --seconds.")
    hits = [i * slot + int(rng.integers(slot // 4, slot - slot // 4)) for i in range(len(masks))]
    out = []
    for t in range(n_frames):
        f = random_cells(rng, (grid_h, grid_w))
        if t in hits:
            m = masks[hits.index(t)]
            white = rng.random((grid_h, grid_w)) < density
            f = np.where(m, white.astype(np.uint8) * 255, f)
        out.append(f)
    return out, hits


def encode(args):
    gw, gh = args.width // args.cell, args.height // args.cell
    seconds = args.seconds or 3.0 * len(split_screens(args.text))
    fr, hits = frames(args.text, gw, gh, int(seconds * args.fps), args.density, args.seed)
    out = VideoWriter(args.out, gw, gh, args.width, args.height, args.fps)
    for f in fr:
        out.send(f)
    out.close()
    print(f"Gotowe: {args.out}  ({out.count / args.fps:.1f} s)")
    print("Klucz (numery klatek od 0): " + ", ".join(map(str, hits)))
    print("Podpowiedź dla odbiorcy: oglądaj klatka po klatce (VLC: klawisz E).")


def add_reveal_args(p):
    p.add_argument("--cell", type=int, default=4, help="rozmiar kropki użyty przy kodowaniu (domyślnie 4)")
    p.add_argument("--factor", type=float, default=1.2,
                   help="ile razy klatka musi odstawać od typowej, żeby uznać ją za ukrytą (domyślnie 1.2)")


def blockiness(b, k=4):
    """Variance of k x k block averages: low for uniform static, high where letters are printed."""
    h, w = (b.shape[0] // k) * k, (b.shape[1] // k) * k
    blocks = b[:h, :w].reshape(h // k, k, w // k, k).mean(axis=(1, 3))
    return float(blocks.var())


def reveal(args):
    _, src = read_video(args.input, grid=args.cell)
    frames_ = list(src)
    scores = np.array([blockiness(f > 127) for f in frames_])
    typical = float(np.median(scores))
    base = (args.out or args.input.rsplit(".", 1)[0] + "_frame").rsplit(".", 1)[0]
    hits = np.nonzero(scores > typical * args.factor)[0]
    for t in hits:
        img = Image.fromarray(frames_[t]).filter(ImageFilter.GaussianBlur(1.2))
        img = ImageOps.autocontrast(img, cutoff=3)
        img = img.resize((img.width * args.cell, img.height * args.cell), Image.BICUBIC)
        path = f"{base}_{t}.png"
        img.save(path)
        print(f"Klatka {t} ({scores[t] / typical:.1f}x ponad normę) -> {path}")
    if len(hits) == 0:
        print("Nie znalazłem klatki z tekstem - spróbuj niższego --factor.")
