"""A terminal without a window: a program's output goes in, a bounded screen comes out."""

from ._style import Color, Style
from ._terminal import Cell, Cursor, Limits, Modes, Terminal

__all__ = ["Cell", "Color", "Cursor", "Limits", "Modes", "Style", "Terminal"]
