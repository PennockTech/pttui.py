"""How a cell looks, and the SGR control function that changes it."""

from typing import NamedTuple

# None is the terminal's default, an int an entry in the 256-colour palette,
# and a tuple red, green and blue.
type Color = int | tuple[int, int, int] | None


class Style(NamedTuple):
    fg: Color = None
    bg: Color = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    blink: bool = False
    reverse: bool = False
    hidden: bool = False
    strike: bool = False


PLAIN = Style()

# Every value is a bool, so these are the fields that hold one.
_CHANGES: dict[int, dict[str, bool]] = {
    1: {"bold": True},
    2: {"dim": True},
    3: {"italic": True},
    4: {"underline": True},
    5: {"blink": True},
    6: {"blink": True},
    7: {"reverse": True},
    8: {"hidden": True},
    9: {"strike": True},
    21: {"underline": True},
    22: {"bold": False, "dim": False},
    23: {"italic": False},
    24: {"underline": False},
    25: {"blink": False},
    27: {"reverse": False},
    28: {"hidden": False},
    29: {"strike": False},
}
# 58 is the colour of the underline, which we don't keep but must step over.
_EXTENDED = (38, 48, 58)


def sgr(style: Style, params: list[list[int]]) -> Style:
    """Apply SGR parameters, each a list of its colon-separated parts."""
    i = 0
    while i < len(params):
        code, *parts = params[i]
        i += 1
        if code in _EXTENDED:
            if parts:
                color = _colon_color(parts)
            else:
                color, used = _semicolon_color(params[i : i + 4])
                i += used
            if color is None:
                pass
            elif code == 38:
                style = style._replace(fg=color)
            elif code == 48:
                style = style._replace(bg=color)
        elif code == 0:
            style = PLAIN
        elif code == 4 and parts:  # 4:0 is none, 4:3 curly, and so on
            style = style._replace(underline=parts[0] != 0)
        elif code in _CHANGES:
            style = style._replace(**_CHANGES[code])
        elif 30 <= code <= 37:
            style = style._replace(fg=code - 30)
        elif 40 <= code <= 47:
            style = style._replace(bg=code - 40)
        elif code == 39:
            style = style._replace(fg=None)
        elif code == 49:
            style = style._replace(bg=None)
        elif 90 <= code <= 97:
            style = style._replace(fg=code - 90 + 8)
        elif 100 <= code <= 107:
            style = style._replace(bg=code - 100 + 8)
    return style


def _semicolon_color(params: list[list[int]]) -> tuple[Color, int]:
    """Read `5;N` or `2;R;G;B`.  Returns the colour and how many parameters it took."""
    values = [p[0] for p in params]
    match values:
        case [5, n, *_]:
            return _palette(n), 2
        case [2, r, g, b]:
            return _rgb(r, g, b), 4
        case [2 | 5, *_]:
            return None, len(values)  # cut short: what is left isn't a style
    return None, min(1, len(values))


def _colon_color(parts: list[int]) -> Color:
    match parts:
        case [5, n, *_]:
            return _palette(n)
        case [2, r, g, b]:
            return _rgb(r, g, b)
        case [2, _colorspace, r, g, b, *_]:
            return _rgb(r, g, b)
    return None


def _palette(n: int) -> Color:
    return n if n < 256 else None


def _rgb(r: int, g: int, b: int) -> Color:
    return (r, g, b) if max(r, g, b) < 256 else None
