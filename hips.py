"""
hips.py - command line entry point for hidden-in-plain-sight.

  python hips.py list
  python hips.py encode <method> "MESSAGE|NEXT SCREEN" -o out.mp4
  python hips.py reveal <method> out.mp4

Proudly cooperated with Claude.
"""

import argparse
import sys

from encoders import METHODS


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hips", description="Ukrywanie wiadomości w filmach i dźwięku.")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="pokaż dostępne metody")

    enc = sub.add_parser("encode", help="ukryj wiadomość")
    enc_sub = enc.add_subparsers(dest="method", required=True)
    for name, m in METHODS.items():
        p = enc_sub.add_parser(name, help=m.HELP, description=m.HELP)
        p.add_argument("text", help='wiadomość; "|" dzieli ją na kolejne ekrany')
        p.add_argument("-o", "--out", default="secret.mp4", help="plik wynikowy (domyślnie secret.mp4)")
        p.add_argument("--width", type=int, default=1280)
        p.add_argument("--height", type=int, default=720)
        p.add_argument("--fps", type=int, default=30)
        p.add_argument("--seed", type=int, default=None, help="ziarno losowania (ten sam seed = ten sam film)")
        m.add_encode_args(p)
        p.set_defaults(func=m.encode)

    rev = sub.add_parser("reveal", help="odkryj wiadomość z pliku")
    rev_sub = rev.add_subparsers(dest="method", required=True)
    for name, m in METHODS.items():
        p = rev_sub.add_parser(name, help=m.HELP, description=m.HELP)
        p.add_argument("input", help="plik do odczytania")
        p.add_argument("-o", "--out", default=None, help="plik wynikowy (domyślnie obok pliku wejściowego)")
        m.add_reveal_args(p)
        p.set_defaults(func=m.reveal)

    args = ap.parse_args(argv)
    if args.command == "list":
        for name, m in METHODS.items():
            print(f"  {name:<12} {m.HELP}")
        return 0
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
