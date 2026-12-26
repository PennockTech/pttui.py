"""What a character does to the grid."""

import enum
import unicodedata
from functools import lru_cache

from wcwidth import wcwidth


class Kind(enum.Enum):
    NARROW = 1
    WIDE = 2
    COMBINING = 3  # joins the character before it
    DROPPED = 4  # never reaches a cell


# These ask for the text or emoji form of the character before them.  Terminals
# disagree about whether the emoji form is wider, so a cell holding one could
# push the rest of its row out of line.
_VARIATION_SELECTORS = "\ufe0e\ufe0f"


# Terminals give these a cell, so leaving them out would shift the rest of the
# row, but as they are they could look like nothing at all.
SHOWN_AS = {"\u00ad": "-", "\u2028": " ", "\u2029": " "}
# Signs that enclose the digits after them, in Arabic, Syriac and Kaithi: one
# cell in xterm and tmux, none in VTE.
_ENCLOSING = "\u0600\u0601\u0602\u0603\u0604\u0605\u06dd\u070f\u0890\u0891\u08e2\U000110bd\U000110cd"
SHOWN_AS |= dict.fromkeys(_ENCLOSING, "\N{REPLACEMENT CHARACTER}")


@lru_cache(maxsize=4096)
def kind(char: str) -> Kind:
    """Classify one character."""
    if char in SHOWN_AS:
        return Kind.NARROW
    if char in _VARIATION_SELECTORS:
        return Kind.DROPPED
    # Format characters are invisible, and some reorder or hide the text around
    # them (bidi overrides, tags).  A joiner is one too: without it the parts
    # of a joined emoji stay apart, as wide as the grid says they are.
    if unicodedata.category(char) in ("Cc", "Cf", "Cs"):
        return Kind.DROPPED
    # A flag is two of these letters.  wcwidth versions disagree about them; VTE,
    # xterm and tmux give each letter one cell.
    if "\U0001f1e6" <= char <= "\U0001f1ff":
        return Kind.NARROW
    # Vowel signs with a width of their own, in Indic scripts.  wcwidth joins them
    # to the letter before, but those terminals and the C library don't.
    if unicodedata.category(char) == "Mc":
        return Kind.NARROW
    match wcwidth(char):
        case 0:
            return Kind.COMBINING
        case 2:
            return Kind.WIDE
    return Kind.NARROW
