"""
encoders - every hiding method lives in its own module with the same interface:

  NAME, HELP                 - CLI name and one-line description (Polish, shown to the user)
  add_encode_args(parser)    - method-specific options for `encode`
  encode(args)               - write the hidden message
  add_reveal_args(parser)    - method-specific options for `reveal`
  reveal(args)               - recover the message from a file
"""

from . import motion, spectrogram, slitscan, xorframes, subliminal

METHODS = {m.NAME: m for m in (motion, spectrogram, slitscan, xorframes, subliminal)}
