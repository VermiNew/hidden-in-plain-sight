"""
slitscan.py - text hidden along the time axis of one secret column.

Encode:
  The text is rendered as a long strip. Frame t shows column t of that strip,
  but only in ONE secret vertical line of cells (the "slit"); every other cell
  is random noise that changes every frame. Watching the video you only see
  flickering static (and, if you look really closely, one restless line).

Reveal:
  Take the slit column from every frame and place those columns side by side:
  time becomes the X axis and the text appears. Without the key, the decoder
  tries every column and keeps the one that looks least like noise.
"""

import numpy as np

from .common import VideoWriter, normalize, random_cells, read_video, split_screens, text_strip

NAME = "slitscan"
HELP = "tekst rozłożony w czasie w jednej tajnej kolumnie"


def add_encode_args(p):
    p.add_argument("--cell", type=int, default=8, help="rozmiar kratki w px (domyślnie 8)")
    p.add_argument("--slit", type=int, default=None, help="numer tajnej kolumny (kratki); domyślnie losowy")
    p.add_argument("--stretch", type=float, default=0.5,
                   help="szerokość liter w czasie; mniej = krótszy film (domyślnie 0.5)")


def frames(text, grid_w, grid_h, slit, seed=None, stretch=0.5):
    rng = np.random.default_rng(seed)
    strip = text_strip("  ".join(split_screens(text)), grid_h, stretch=stretch)
    for t in range(strip.shape[1]):
        f = random_cells(rng, (grid_h, grid_w))
        f[:, slit] = strip[:, t].astype(np.uint8) * 255
        yield f


def encode(args):
    gw, gh = args.width // args.cell, args.height // args.cell
    rng = np.random.default_rng(args.seed)
    slit = args.slit if args.slit is not None else int(rng.integers(gw // 6, gw - gw // 6))
    if not 0 <= slit < gw:
        raise SystemExit(f"--slit musi być z zakresu 0..{gw - 1}")
    out = VideoWriter(args.out, gw, gh, args.width, args.height, args.fps)
    for f in frames(args.text, gw, gh, slit, args.seed, args.stretch):
        out.send(f)
    out.close()
    print(f"Gotowe: {args.out}  ({out.count / args.fps:.1f} s)")
    print(f"Klucz: kolumna {slit} (kratka {args.cell} px, czyli x ≈ {slit * args.cell + args.cell // 2} px)")


def add_reveal_args(p):
    p.add_argument("--cell", type=int, default=8, help="rozmiar kratki użyty przy kodowaniu (domyślnie 8)")
    p.add_argument("--slit", type=int, default=None, help="numer kolumny; bez tego dekoder szuka sam")
    p.add_argument("--stretch", type=float, default=0.5, help="wartość --stretch z kodowania, do poprawienia proporcji (domyślnie 0.5)")


def coherence(img):
    """Share of neighbouring cells with equal value: ~0.5 for noise, ~0.9+ for text."""
    return (np.mean(img[1:] == img[:-1]) + np.mean(img[:, 1:] == img[:, :-1])) / 2


def reveal(args):
    _, src = read_video(args.input, grid=args.cell)
    stack = np.stack([f > 127 for f in src])                  # (time, rows, cols)
    if args.slit is not None:
        slit = args.slit
    else:
        scores = [coherence(stack[:, :, x]) for x in range(stack.shape[2])]
        slit = int(np.argmax(scores))
        print(f"Znaleziona kolumna: {slit} (spójność {scores[slit]:.2f}, szum ≈ 0.50)")
    img = stack[:, :, slit].T                                  # rows x time
    out = args.out or args.input.rsplit(".", 1)[0] + "_slitscan.png"
    from PIL import Image
    pic = Image.fromarray(normalize(img))
    pic.resize((int(pic.width * 4 / args.stretch), pic.height * 4), Image.NEAREST).save(out)
    print(f"Odkryte: {out}")
