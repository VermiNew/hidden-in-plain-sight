"""
xorframes.py - visual cryptography in time: two noise frames that XOR into text.

Encode:
  The whole video is TV static: every frame is fresh random noise. For each
  screen of the message, two frames A and B far apart are linked: B = A XOR
  letters. Each of them alone is perfect noise (a one-time pad), so nothing
  can be seen, paused or screenshotted. Only the two together show the text.

Reveal:
  With the key (frame numbers) just XOR the two frames. Without the key the
  decoder tries every pair of frames and keeps those whose XOR is not noise.
  Tip for doing it by hand: export the two frames (VLC, ffmpeg) and put them
  as layers in GIMP/Photoshop with blend mode "Difference".
"""

import numpy as np

from .common import VideoWriter, normalize, random_cells, read_video, save_png, split_screens, text_mask

NAME = "xorframes"
HELP = "dwie klatki szumu, które nałożone (XOR) dają tekst"


def add_encode_args(p):
    p.add_argument("--cell", type=int, default=8, help="rozmiar kratki w px (domyślnie 8)")
    p.add_argument("--seconds", type=float, default=None, help="długość filmu; domyślnie 3 s na każdy ekran")


def plan(n_screens, n_frames, rng):
    """Choose 2*n_screens distinct frames and pair them up."""
    picked = rng.choice(n_frames, size=2 * n_screens, replace=False)
    pairs = [tuple(sorted(picked[i:i + 2])) for i in range(0, len(picked), 2)]
    return sorted((int(a), int(b)) for a, b in pairs)


def frames(text, grid_w, grid_h, n_frames, seed=None):
    """Return (list of frames, pairs)."""
    rng = np.random.default_rng(seed)
    masks = [text_mask(s, grid_w, grid_h, fill=0.6) for s in split_screens(text)]
    if 2 * len(masks) > n_frames:
        raise SystemExit("Za krótki film na tyle ekranów - zwiększ --seconds.")
    out = [random_cells(rng, (grid_h, grid_w)) for _ in range(n_frames)]
    pairs = plan(len(masks), n_frames, rng)
    for (a, b), m in zip(pairs, masks):
        out[b] = out[a] ^ (m.astype(np.uint8) * 255)
    return out, pairs


def encode(args):
    gw, gh = args.width // args.cell, args.height // args.cell
    screens = split_screens(args.text)
    seconds = args.seconds or 3.0 * len(screens)
    fr, pairs = frames(args.text, gw, gh, int(seconds * args.fps), args.seed)
    out = VideoWriter(args.out, gw, gh, args.width, args.height, args.fps)
    for f in fr:
        out.send(f)
    out.close()
    print(f"Gotowe: {args.out}  ({out.count / args.fps:.1f} s)")
    print("Klucz (numery klatek od 0): " + ", ".join(f"{a}+{b}" for a, b in pairs))


def add_reveal_args(p):
    p.add_argument("--cell", type=int, default=8, help="rozmiar kratki użyty przy kodowaniu (domyślnie 8)")
    p.add_argument("--pair", type=int, nargs=2, action="append", metavar=("A", "B"),
                   help="para klatek z klucza; można podać kilka razy. Bez tego dekoder szuka sam")
    p.add_argument("--threshold", type=float, default=0.65, help="próg spójności przy szukaniu (szum ≈ 0.50)")


def reveal(args):
    _, src = read_video(args.input, grid=args.cell)
    stack = np.stack([f > 127 for f in src])                  # (frames, rows, cols)
    if args.pair:
        found = [(a, b, 1.0) for a, b in args.pair]
    else:
        found = []
        n = len(stack)
        for a in range(n - 1):
            x = stack[a] ^ stack[a + 1:]                      # XOR with every later frame
            score = (np.mean(x[:, 1:] == x[:, :-1], axis=(1, 2)) + np.mean(x[:, :, 1:] == x[:, :, :-1], axis=(1, 2))) / 2
            for k in np.nonzero(score > args.threshold)[0]:
                found.append((a, a + 1 + int(k), float(score[k])))
        if not found:
            raise SystemExit("Nie znalazłem żadnej pary - spróbuj innego --cell albo niższego --threshold.")
    base = args.out or args.input.rsplit(".", 1)[0] + "_xor"
    base = base.rsplit(".", 1)[0]
    for i, (a, b, s) in enumerate(found, 1):
        img = stack[a] ^ stack[b]
        if img.mean() > 0.5:
            img = ~img                                        # letters bright, background dark
        path = save_png(f"{base}_{i}.png", normalize(img), scale=args.cell)
        print(f"Para {a}+{b} (spójność {s:.2f}) -> {path}")
