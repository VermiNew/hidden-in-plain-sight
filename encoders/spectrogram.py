"""
spectrogram.py - text drawn into the frequency spectrum of a sound.

Encode:
  The text is rendered as an image; time runs left to right, pitch bottom to
  top. Each image column becomes a short slice of sound that contains energy
  exactly at the frequencies where the letters are (random phases, overlap-add
  inverse STFT). To the ear it is just a hiss; in a spectrogram (Audacity,
  Sonic Visualiser, or `hips.py reveal spectrogram`) the words appear.

  The sound can be saved as WAV or put straight into a video as its audio
  track (--into), e.g. on top of a motion-text video.

Reveal:
  Compute the spectrogram and save it as an image.
"""

import os
import subprocess
import tempfile

import numpy as np
import imageio_ffmpeg

from .common import normalize, read_audio, split_screens, text_strip, write_wav

NAME = "spectrogram"
HELP = "tekst w spektrogramie dźwięku (do ucha: szum)"

RATE = 44100
N_FFT = 2048
HOP = 512


def add_encode_args(p):
    p.add_argument("--low-hz", type=float, default=1500, help="dolna krawędź napisu w Hz (domyślnie 1500)")
    p.add_argument("--high-hz", type=float, default=9000, help="górna krawędź napisu w Hz (domyślnie 9000; AAC/MP3 obcina wysokie tony)")
    p.add_argument("--column-ms", type=float, default=22, help="ile ms trwa jedna kolumna napisu (domyślnie 22)")
    p.add_argument("--volume", type=float, default=0.35, help="głośność 0-1 (domyślnie 0.35)")
    p.add_argument("--floor", type=float, default=0.12,
                   help="szum tła w całym paśmie, 0-1; maskuje przerwy między literami (domyślnie 0.12)")
    p.add_argument("--into", metavar="VIDEO", help="wstaw dźwięk jako ścieżkę audio tego filmu; wynik trafia do -o (.mp4)")


def synthesize(text, low_hz=1500, high_hz=9000, column_ms=22, volume=0.35, seed=None, rows=64, floor=0.12):
    """Return mono float samples whose spectrogram shows `text`."""
    rng = np.random.default_rng(seed)
    strip = text_strip("   ".join(split_screens(text)), rows)          # (rows, cols), row 0 = top
    n_bins = N_FFT // 2 + 1
    freqs = np.arange(n_bins) * RATE / N_FFT
    in_band = (freqs >= low_hz) & (freqs <= high_hz)
    # Map every bin inside the band to a strip row (top row = highest pitch).
    rel = (freqs - low_hz) / (high_hz - low_hz)
    row_of_bin = np.clip(((1 - rel) * rows).astype(int), 0, rows - 1)

    col_samples = column_ms / 1000 * RATE
    n_frames = int(strip.shape[1] * col_samples / HOP) + 4
    window = np.hanning(N_FFT).astype(np.float64)
    out = np.zeros(n_frames * HOP + N_FFT)
    norm = np.zeros_like(out)
    for t in range(n_frames):
        col = int(t * HOP / col_samples)
        mag = np.zeros(n_bins)
        if 0 <= col < strip.shape[1]:
            mag[in_band] = np.maximum(strip[row_of_bin[in_band], col], floor)
        spectrum = mag * np.exp(2j * np.pi * rng.random(n_bins))
        chunk = np.fft.irfft(spectrum, n=N_FFT) * window
        out[t * HOP:t * HOP + N_FFT] += chunk
        norm[t * HOP:t * HOP + N_FFT] += window ** 2
    out /= np.maximum(norm, 1e-3)
    # Soft fade in/out so the hiss does not click.
    fade = int(0.05 * RATE)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out / (np.max(np.abs(out)) + 1e-9) * volume


def encode(args):
    samples = synthesize(args.text, args.low_hz, args.high_hz, args.column_ms, args.volume, args.seed, floor=args.floor)
    if not args.into:
        out = args.out if args.out.lower().endswith(".wav") else args.out.rsplit(".", 1)[0] + ".wav"
        write_wav(out, samples, RATE)
        print(f"Gotowe: {out}  ({len(samples) / RATE:.1f} s)")
    else:
        tmp = os.path.join(tempfile.mkdtemp(), "audio.wav")
        write_wav(tmp, samples, RATE)
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", args.into, "-i", tmp,
               "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", args.out]
        subprocess.run(cmd, check=True)
        print(f"Gotowe: {args.out}  (obraz z {args.into} + napis w dźwięku)")
    print("Podpowiedź dla odbiorcy: otwórz dźwięk w Audacity i przełącz widok na spektrogram.")


def add_reveal_args(p):
    p.add_argument("--max-hz", type=float, default=12000, help="górna granica pokazanego pasma (domyślnie 12000)")


def spectrogram_image(samples, max_hz=12000):
    window = np.hanning(N_FFT)
    n = max(1, (len(samples) - N_FFT) // HOP)
    frames = np.stack([samples[i * HOP:i * HOP + N_FFT] * window for i in range(n)])
    mag = np.abs(np.fft.rfft(frames, axis=1)).T                 # (bins, time)
    top = int(max_hz / RATE * N_FFT)
    db = 20 * np.log10(mag[:top] + 1e-6)
    lo, hi = np.percentile(db, 5), np.percentile(db, 99.5)
    return normalize(np.clip(db, lo, hi))[::-1]                 # high pitch on top


def reveal(args):
    samples = read_audio(args.input, RATE)
    img = spectrogram_image(samples, args.max_hz)
    out = args.out or args.input.rsplit(".", 1)[0] + "_spectrogram.png"
    from PIL import Image
    Image.fromarray(img).resize((max(800, img.shape[1] * 2), 400), Image.BILINEAR).save(out)
    print(f"Odkryte: {out}")
