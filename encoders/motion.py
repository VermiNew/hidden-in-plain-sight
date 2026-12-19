"""
motion.py - text visible only while the video plays ("motion-defined text").

Encode:
  Two independent layers of binary noise scroll in opposite directions.
  Cells inside the letters come from the layer moving UP, all other cells from
  the layer moving DOWN. Every single frame is statistically pure noise, so a
  screenshot or a paused frame contains no trace of the text. While the video
  plays, the visual system groups the cells that move together and the letters
  pop out.

Reveal:
  For each pair of consecutive frames, check which cells match the previous
  frame shifted one cell up versus one cell down. Averaged over a few frames
  this gives a clean picture of the letters.
"""

import numpy as np

from .common import VideoWriter, normalize, random_cells, read_video, save_png, split_screens, text_mask

NAME = "motion"
HELP = "tekst widoczny tylko w ruchu (stopklatka = sam szum)"


def add_encode_args(p):
    p.add_argument("--cell", type=int, default=4, help="rozmiar kropki szumu w px (domyślnie 4; większa lepiej znosi kompresję)")
    p.add_argument("--screen-seconds", type=float, default=2.5, help="ile sekund trwa jeden ekran (domyślnie 2.5)")
    p.add_argument("--gap-seconds", type=float, default=0.8, help="sam szum między ekranami (domyślnie 0.8)")
    p.add_argument("--refresh", type=float, default=0.03,
                   help="ułamek kropek losowanych od nowa w każdej klatce - utrudnia odczyt narzędziami (domyślnie 0.03)")


def frames(text, grid_w, grid_h, fps, screen_seconds=2.5, gap_seconds=0.8, refresh=0.03, seed=None):
    """Yield grid-resolution frames."""
    rng = np.random.default_rng(seed)
    masks = [text_mask(s, grid_w, grid_h, fill=0.6) for s in split_screens(text)]
    empty = np.zeros((grid_h, grid_w), dtype=bool)
    gap, show = int(gap_seconds * fps), int(screen_seconds * fps)
    timeline = []
    for m in masks:
        timeline += [empty] * gap + [m] * show
    timeline += [empty] * gap

    up = random_cells(rng, (grid_h, grid_w))
    down = random_cells(rng, (grid_h, grid_w))
    for mask in timeline:
        up = np.roll(up, -1, axis=0)
        down = np.roll(down, 1, axis=0)
        if refresh > 0:
            for layer in (up, down):
                hit = rng.random(layer.shape) < refresh
                layer[hit] = random_cells(rng, int(hit.sum()))
        yield np.where(mask, up, down)


def encode(args):
    gw, gh = args.width // args.cell, args.height // args.cell
    out = VideoWriter(args.out, gw, gh, args.width, args.height, args.fps)
    for f in frames(args.text, gw, gh, args.fps, args.screen_seconds, args.gap_seconds, args.refresh, args.seed):
        out.send(f)
    out.close()
    print(f"Gotowe: {args.out}  ({out.count / args.fps:.1f} s)")
    print("Podpowiedź dla odbiorcy: nie zatrzymuj filmu - po prostu patrz.")


def add_reveal_args(p):
    p.add_argument("--cell", type=int, default=4, help="rozmiar kropki użyty przy kodowaniu (domyślnie 4)")
    p.add_argument("--window", type=int, default=6, help="ile par klatek uśredniać (domyślnie 6)")


def reveal_frames(frame_iter, window=6):
    """Turn block-sampled frames into 'motion maps' (letters bright); yields (map, window_is_full)."""
    prev = None
    history = []
    for f in frame_iter:
        cur = f > 127
        if prev is not None:
            moved_up = np.roll(prev, -1, axis=0) == cur
            moved_down = np.roll(prev, 1, axis=0) == cur
            history.append(moved_up.astype(np.int8) - moved_down.astype(np.int8))
            history = history[-window:]
            yield np.mean(history, axis=0), len(history) == window
        prev = cur


def reveal(args):
    meta, src = read_video(args.input, grid=args.cell)
    w, h = meta["size"]
    gw, gh = w // args.cell, h // args.cell
    out_video = args.out or args.input.rsplit(".", 1)[0] + "_reveal.mp4"
    out = VideoWriter(out_video, gw, gh, w, h, meta["fps"])
    best, best_score = None, -1.0
    for m, full in reveal_frames(src, args.window):
        img = np.clip((m + 1) * 127.5, 0, 255).astype(np.uint8)
        out.send(img[:gh, :gw])
        score = float(np.std(m))
        if full and score > best_score:
            best, best_score = m, score
    out.close()
    png = out_video.rsplit(".", 1)[0] + ".png"
    save_png(png, normalize(best), scale=args.cell)
    print(f"Odkryte: {out_video} (cały film) i {png} (najwyraźniejsza klatka)")
