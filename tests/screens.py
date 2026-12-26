"""Programs' output and the screen it should give, as data.

Used twice: test_screens.py checks the engine against these, and
scripts/compare_terminals.py shows the same octets to real terminals, so an
expectation here is not only our own reading of the manuals.  Where a real
terminal disagrees and we mean it, docs/differences.md says why.

Every screen is 10 columns by 5 rows.
"""

from typing import NamedTuple

ROWS, COLUMNS = 5, 10


class Screen(NamedTuple):
    name: str
    data: bytes
    want: list[str]
    """The rows, without trailing spaces; blank rows at the end may be left out."""
    cursor: tuple[int, int]
    """Row and column, from 0."""


def screen(
    name: str, data: str | bytes, want: list[str], cursor: tuple[int, int]
) -> Screen:
    return Screen(name, data.encode() if isinstance(data, str) else data, want, cursor)


FILL = "\x1b[H" + "\r\n".join(["aaaa", "bbbb", "cccc", "dddd", "eeee"])

SCREENS = [
    # Writing and wrapping
    screen("text", "hello", ["hello"], (0, 5)),
    screen("line feed keeps the column", "ab\ncd", ["ab", "  cd"], (1, 4)),
    screen("vertical tab and form feed", "a\vb\fc", ["a", " b", "  c"], (2, 3)),
    screen("carriage return overwrites", "abc\rX", ["Xbc"], (0, 1)),
    screen("backspace moves only", "abc\b\bX", ["aXc"], (0, 2)),
    screen("backspace stops at the edge", "a\b\b\bX", ["X"], (0, 1)),
    screen("full row leaves the cursor on it", "0123456789", ["0123456789"], (0, 9)),
    screen("wrap", "0123456789ab", ["0123456789", "ab"], (1, 2)),
    screen("CR after a full row", "0123456789\rX", ["X123456789"], (0, 1)),
    screen(
        "LF after a full row", "0123456789\nX", ["0123456789", "         X"], (1, 9)
    ),
    screen("no autowrap", "\x1b[?7l0123456789abc", ["012345678c"], (0, 9)),
    screen(
        "autowrap off cancels a wrap", "0123456789\x1b[?7lX", ["012345678X"], (0, 9)
    ),
    screen(
        "scroll at the bottom",
        "1\r\n2\r\n3\r\n4\r\n5\r\n6",
        ["2", "3", "4", "5", "6"],
        (4, 1),
    ),
    screen("newline mode", "\x1b[20hab\ncd", ["ab", "cd"], (1, 2)),
    screen("insert mode", "abcdef\r\x1b[4hXY\x1b[4l\x1b[5GZ", ["XYabZdef"], (0, 5)),
    screen("insert mode at the edge", "0123456789\r\x1b[4hXY", ["XY01234567"], (0, 2)),
    screen("repeat", "ab\x1b[3b", ["abbbb"], (0, 5)),
    # Moving
    screen("cursor position", "\x1b[3;4HX", ["", "", "   X"], (2, 4)),
    screen("cursor position, HVP", "\x1b[3;4fX", ["", "", "   X"], (2, 4)),
    screen(
        "cursor position beyond", "\x1b[99;99HX", ["", "", "", "", "         X"], (4, 9)
    ),
    screen("up and down", "\x1b[3;3H\x1b[AX\x1b[2BY", ["", "  X", "", "   Y"], (3, 4)),
    screen("up and down stop", "\x1b[99AX\x1b[99BY", ["X", "", "", "", " Y"], (4, 2)),
    screen("left and right", "\x1b[5CX\x1b[3DY", ["   Y X"], (0, 4)),
    screen("left and right stop", "\x1b[99CX\x1b[99DY", ["Y        X"], (0, 1)),
    screen("next and previous line", "abc\x1b[2EX\x1b[FY", ["abc", "Y", "X"], (1, 1)),
    screen("column and row", "\x1b[4GX\x1b[3dY\x1b[2`Z", ["   X", "", " Z  Y"], (2, 2)),
    screen("relative column and row", "\x1b[2aX\x1b[2eY", ["  X", "", "   Y"], (2, 4)),
    screen("index and reverse index", "a\x1bDb\x1bMc", ["a c", " b"], (0, 3)),
    screen("next line", "abc\x1bEd", ["abc", "d"], (1, 1)),
    screen(
        "reverse index scrolls",
        FILL + "\x1b[H\x1bMX",
        ["X", "aaaa", "bbbb", "cccc", "dddd"],
        (0, 1),
    ),
    screen("save and restore", "ab\x1b7\x1b[3;3HX\x1b8Y", ["abY", "", "  X"], (0, 3)),
    screen(
        "save and restore, CSI", "ab\x1b[s\x1b[3;3HX\x1b[uY", ["abY", "", "  X"], (0, 3)
    ),
    screen("restore with nothing saved", "abc\x1b8X", ["Xbc"], (0, 1)),
    screen(
        "save keeps a pending wrap",
        "0123456789\x1b7\x1b[H\x1b8X",
        ["0123456789", "X"],
        (1, 1),
    ),
    # Tabs
    screen("tab", "a\tb", ["a       b"], (0, 9)),
    screen("tab stops at the edge", "a\t\t\tb", ["a        b"], (0, 9)),
    screen("set tab", "   \x1bH\r\tX", ["   X"], (0, 4)),
    screen("clear one tab", "   \x1bH\x1b[4G\x1b[g\r\tX", ["        X"], (0, 9)),
    screen("clear all tabs", "\x1b[3g\tX", ["         X"], (0, 9)),
    screen(
        "tabs forward and back",
        "\x1b[3GA\x1bH\x1b[H\x1b[2IX\x1b[2ZY",
        ["  AY    X"],
        (0, 4),
    ),
    screen("back tab stops at the edge", "abc\x1b[9ZX", ["Xbc"], (0, 1)),
    # Erasing
    screen("erase to the end of the line", "abcdef\x1b[3G\x1b[K", ["ab"], (0, 2)),
    screen(
        "erase to the start of the line", "abcdef\x1b[3G\x1b[1K", ["   def"], (0, 2)
    ),
    screen("erase the line", "abcdef\x1b[3G\x1b[2K", [], (0, 2)),
    screen("erase below", FILL + "\x1b[3;3H\x1b[J", ["aaaa", "bbbb", "cc"], (2, 2)),
    screen(
        "erase above",
        FILL + "\x1b[3;3H\x1b[1J",
        ["", "", "   c", "dddd", "eeee"],
        (2, 2),
    ),
    screen("erase the display", FILL + "\x1b[3;3H\x1b[2J", [], (2, 2)),
    screen("erase scrollback", "ab\x1b[3Jc", ["abc"], (0, 3)),
    screen("erase characters", "abcdef\x1b[2G\x1b[3X", ["a   ef"], (0, 1)),
    screen(
        "erase characters past the edge",
        "0123456789\x1b[9G\x1b[99X",
        ["01234567"],
        (0, 8),
    ),
    screen("erase after a full row", "0123456789\x1b[KX", ["012345678X"], (0, 9)),
    # Inserting and deleting
    screen("insert characters", "abcdef\x1b[3G\x1b[2@", ["ab  cdef"], (0, 2)),
    screen("insert characters, too many", "0123456789\x1b[3G\x1b[99@", ["01"], (0, 2)),
    screen("delete characters", "abcdef\x1b[3G\x1b[2P", ["abef"], (0, 2)),
    screen("delete characters, too many", "abcdef\x1b[3G\x1b[99P", ["ab"], (0, 2)),
    screen(
        "insert lines",
        FILL + "\x1b[2;3H\x1b[2L",
        ["aaaa", "", "", "bbbb", "cccc"],
        (1, 0),
    ),
    screen("delete lines", FILL + "\x1b[2;3H\x1b[2M", ["aaaa", "dddd", "eeee"], (1, 0)),
    screen("scroll up", FILL + "\x1b[2;3H\x1b[2S", ["cccc", "dddd", "eeee"], (1, 2)),
    screen(
        "scroll down",
        FILL + "\x1b[2;3H\x1b[2T",
        ["", "", "aaaa", "bbbb", "cccc"],
        (1, 2),
    ),
    # Margins
    screen(
        "margins scroll",
        FILL + "\x1b[2;4r\x1b[4;1H\nX",
        ["aaaa", "cccc", "dddd", "X", "eeee"],
        (3, 1),
    ),
    screen("margins go home", "\x1b[4;4H\x1b[2;4rX", ["X"], (0, 1)),
    screen(
        "margins, reverse",
        FILL + "\x1b[2;4r\x1b[2;1H\x1bM",
        ["aaaa", "", "bbbb", "cccc", "eeee"],
        (1, 0),
    ),
    screen(
        "margins, scroll up",
        FILL + "\x1b[2;4r\x1b[S",
        ["aaaa", "cccc", "dddd", "", "eeee"],
        (0, 0),
    ),
    screen(
        "margins, insert line",
        FILL + "\x1b[2;4r\x1b[3;1H\x1b[L",
        ["aaaa", "bbbb", "", "cccc", "eeee"],
        (2, 0),
    ),
    screen(
        "margins, insert line outside",
        FILL + "\x1b[2;4r\x1b[5;2H\x1b[L",
        ["aaaa", "bbbb", "cccc", "dddd", "eeee"],
        (4, 1),
    ),
    screen(
        "margins, delete line outside",
        FILL + "\x1b[2;4r\x1b[1;2H\x1b[M",
        ["aaaa", "bbbb", "cccc", "dddd", "eeee"],
        (0, 1),
    ),
    screen(
        "margins stop the cursor",
        "\x1b[2;4r\x1b[3;1H\x1b[9AX\x1b[9BY",
        ["", "X", "", " Y"],
        (3, 2),
    ),
    screen(
        "margins don't stop from outside",
        "\x1b[2;3r\x1b[5;1H\x1b[9AX\x1b[5;1H\x1b[9BY",
        ["", "X", "", "", "Y"],
        (4, 1),
    ),
    screen(
        "line feed below the margin",
        FILL + "\x1b[1;3r\x1b[5;1H\nX",
        ["aaaa", "bbbb", "cccc", "dddd", "Xeee"],
        (4, 1),
    ),
    screen("invalid margins", "\x1b[3;3H\x1b[4;2rX", ["", "", "  X"], (2, 3)),
    screen(
        "origin mode",
        "\x1b[2;4r\x1b[?6hX\x1b[9;1HY\x1b[2dZ\x1b[?6l",
        ["", "X", " Z", "Y"],
        (0, 0),
    ),
    # The alternate screen
    screen("alternate screen", "ab\x1b[?1049h\x1b[HX", ["X"], (0, 1)),
    screen(
        "alternate screen and back",
        "ab\x1b[?1049h\x1b[3;3HX\x1b[?1049lc",
        ["abc"],
        (0, 3),
    ),
    screen(
        "alternate screen starts clear",
        "\x1b[?1049hX\x1b[?1049l\x1b[?1049h",
        [],
        (0, 0),
    ),
    screen(
        "alternate screen, 47 keeps the cursor",
        "ab\x1b[?47hX\x1b[?47lY",
        ["ab Y"],
        (0, 4),
    ),
    screen(
        "alternate screen, 47 keeps the text",
        "a\x1b[?47hX\x1b[?47l\x1b[?47h",
        [" X"],
        (0, 2),
    ),
    screen(
        "alternate screen, 1047 clears",
        "a\x1b[?1047hX\x1b[?1047l\x1b[?1047h",
        [],
        (0, 2),
    ),
    screen(
        "save cursor, 1048",
        "ab\x1b[?1048h\x1b[3;3HX\x1b[?1048lY",
        ["abY", "", "  X"],
        (0, 3),
    ),
    # Resets
    screen("full reset", "abc\x1b[2;4r\x1b[?6h\x1bcX", ["X"], (0, 1)),
    screen("soft reset", "ab\x1b[2;3r\x1b[4h\x1b[?6h\x1b[!p\x1b[1;1HX", ["Xb"], (0, 1)),
    screen("alignment test", "ab\x1b#8", ["EEEEEEEEEE"] * 5, (0, 0)),
    # Broken or unknown sequences
    screen("control inside a sequence", "abc\x1b[\b2DX", ["Xbc"], (0, 1)),
    screen("CAN ends a sequence", "\x1b[3\x18mX", ["mX"], (0, 2)),
    screen("DEL is ignored", "a\x7fb", ["ab"], (0, 2)),
    screen("unknown sequences", "a\x1b[5zb\x1b[?999hc\x1b=d\x1b>e", ["abcde"], (0, 5)),
    screen(
        "strings are not text",
        "a\x1bPq#0\x1b\\b\x1b_x\x1b\\c\x1b^y\x1b\\d",
        ["abcd"],
        (0, 4),
    ),
    screen("string ended by CAN", "a\x1b]0;t\x18b", ["ab"], (0, 2)),
    screen(
        "unknown parameters",
        "a\tb\x1b[9g\x1b[9J\x1b[9K\x1b[9h\r\tX",
        ["a       X"],
        (0, 9),
    ),
    screen("old mouse tracking is not scrolling", "ab\x1b[1;1;1;1;1T", ["ab"], (0, 2)),
    screen("control characters in a string", "a\x1bPx\a\r\ny\x1b\\b", ["ab"], (0, 2)),
    screen("letter where a sequence should be", "a\x1béb", ["ab"], (0, 2)),
    screen(
        "alternate screen twice",
        "ab\x1b[?1049h\x1b[3;3HX\x1b[?1049hY\x1b[?1049lc",
        ["abc"],
        (0, 3),
    ),
    # Unicode: box drawing as UTF-8
    screen(
        "light box",
        "┌──┐\r\n│ab│\r\n├──┤\r\n└──┘",
        ["┌──┐", "│ab│", "├──┤", "└──┘"],
        (3, 4),
    ),
    screen("heavy box", "┏━┳━┓\r\n┃a┃b┃\r\n┗━┻━┛", ["┏━┳━┓", "┃a┃b┃", "┗━┻━┛"], (2, 5)),
    screen(
        "double box",
        "╔═╦═╗\r\n║a║b║\r\n╠═╬═╣\r\n╚═╩═╝",
        ["╔═╦═╗", "║a║b║", "╠═╬═╣", "╚═╩═╝"],
        (3, 5),
    ),
    screen(
        "rounded, dashed and diagonal",
        "╭╌╮┄┅\r\n╎╳╎╱╲\r\n╰╌╯┊┋",
        ["╭╌╮┄┅", "╎╳╎╱╲", "╰╌╯┊┋"],
        (2, 5),
    ),
    screen("box as wide as the screen", "┌────────┐│", ["┌────────┐", "│"], (1, 1)),
    screen("box drawing overwritten", "┌──┐\r\x1b[2C─X", ["┌──X"], (0, 4)),
    screen(
        "blocks and shades", "▁▂▃▄▅▆▇█\r\n░▒▓▌▐▀▄▖▟", ["▁▂▃▄▅▆▇█", "░▒▓▌▐▀▄▖▟"], (1, 9)
    ),
    screen(
        "braille and legacy blocks",
        "⠁⣿⡇\U0001fb00\U0001fb8f",
        ["⠁⣿⡇\U0001fb00\U0001fb8f"],
        (0, 5),
    ),
    # Box drawing as DEC Special Graphics
    screen(
        "DEC box",
        "\x1b(0lqwqk\r\nx\x1b(Ba\x1b(0x\x1b(Bb\x1b(0x\r\ntqnqu\r\nmqvqj\x1b(Bq",
        ["┌─┬─┐", "│a│b│", "├─┼─┤", "└─┴─┘q"],
        (3, 6),
    ),
    screen("DEC box through G1", "\x1b)0a\x0elqk\x0fb", ["a┌─┐b"], (0, 5)),
    screen("DEC scan lines", "\x1b(0opqrs", ["⎺⎻─⎼⎽"], (0, 5)),
    screen("DEC symbols", "\x1b(0`afgyz{|}~", ["◆▒°±≤≥π≠£·"], (0, 9)),
    screen(
        "DEC graphics leave capitals and digits", "\x1b(0AZ09 +", ["AZ09 +"], (0, 6)
    ),
    screen("DEC graphics, the last one first", "\x1b(0~ ~x", ["· ·│"], (0, 4)),
    screen("DEC graphics leave UTF-8", "\x1b(0é世q", ["é世─"], (0, 4)),
    screen("DEC graphics repeated", "\x1b(0q\x1b[4b", ["─────"], (0, 5)),
    screen(
        "DEC graphics saved with the cursor", "\x1b(0\x1b7\x1b(Bq\x1b8q", ["─"], (0, 1)
    ),
    screen("DEC graphics reset", "\x1b(0\x1bcq", ["q"], (0, 1)),
    screen("UK set", "\x1b(Ax", ["x"], (0, 1)),
    # Wide characters
    screen("wide", "世界", ["世界"], (0, 4)),
    screen("wide, Hangul and fullwidth", "한글Ａ！", ["한글Ａ！"], (0, 8)),
    screen("wide wraps whole", "012345678世", ["012345678", "世"], (1, 2)),
    screen("wide fills the row", "01234567世X", ["01234567世", "X"], (1, 1)),
    screen("wide, second half overwritten", "世界\x1b[2GX", [" X界"], (0, 2)),
    screen("wide, first half overwritten", "世界\rX", ["X 界"], (0, 1)),
    screen("wide over two halves", "世界\x1b[2G漢", [" 漢"], (0, 3)),
    screen("wide, erased half", "世界\x1b[2G\x1b[X", ["  界"], (0, 1)),
    screen("wide, erased from the second half", "世界\x1b[4G\x1b[K", ["世"], (0, 3)),
    screen("wide, erased to the first half", "世界\x1b[3G\x1b[1K", [], (0, 2)),
    screen("wide, insert in the middle", "世界\x1b[2G\x1b[@", ["   界"], (0, 1)),
    screen("wide, insert pushes half off", "01234567世\r\x1b[@", [" 01234567"], (0, 0)),
    screen("wide, delete half", "世界\x1b[2G\x1b[P", [" 界"], (0, 1)),
    screen("wide, delete two halves", "世界\x1b[2G\x1b[2P", [], (0, 1)),
    screen("wide in insert mode", "ab\r\x1b[4h世", ["世ab"], (0, 2)),
    screen("wide repeated", "世\x1b[2b", ["世世世"], (0, 6)),
    screen("wide without autowrap", "\x1b[?7l012345678世", ["01234567世"], (0, 9)),
    # Combining characters
    screen("combining", "e\u0301x", ["e\u0301x"], (0, 2)),
    screen("combining on wide", "か\u3099x", ["か\u3099x"], (0, 3)),
    screen(
        "combining on the last column",
        "012345678e\u0301x",
        ["012345678e\u0301", "x"],
        (1, 1),
    ),
    screen("combining on box drawing", "─\u0338│", ["─\u0338│"], (0, 2)),
    screen("combining after moving", "ab\x1b[2G\u0301", ["a\u0301b"], (0, 1)),
    screen("combining erased with its character", "e\u0301\rx", ["x"], (0, 1)),
    screen("combining with nothing before it", "\u0301x", ["x"], (0, 1)),
    screen("several combining", "a\u0301\u0323b", ["a\u0301\u0323b"], (0, 2)),
    screen("Devanagari", "नि\u094d", ["नि\u094d"], (0, 2)),
    screen("Thai", "ที่", ["ที่"], (0, 1)),
    # Other scripts
    screen("ambiguous width is narrow", "é±§°×…→α", ["é±§°×…→α"], (0, 8)),
    screen("Hebrew stays in order", "אבגx", ["אבגx"], (0, 4)),
    screen("Arabic stays in order", "سلام", ["سلام"], (0, 4)),
    screen("Greek and Cyrillic", "αβγ где", ["αβγ где"], (0, 7)),
    screen("Arabic number sign", "\u0600x\u06ddy", ["\ufffdx\ufffdy"], (0, 4)),
    screen(
        "Hangul syllable from parts",
        "\u1112\u1161\u11abx",
        ["\u1112\u1161\u11abx"],
        (0, 3),
    ),
    screen("private use", "\ue0b0x", ["\ue0b0x"], (0, 2)),
    screen("no-break space", "a\u00a0b", ["a\u00a0b"], (0, 3)),
    # Emoji
    screen("emoji", "😀x", ["😀x"], (0, 3)),
    screen("emoji wraps whole", "012345678😀", ["012345678", "😀"], (1, 2)),
    screen("emoji joined with ZWJ", "👩\u200d👧x", ["👩👧x"], (0, 5)),
    screen("emoji variation selector", "\u2764\ufe0fx", ["\u2764x"], (0, 2)),
    screen("text variation selector", "\u2764\ufe0ex", ["\u2764x"], (0, 2)),
    screen("emoji flag", "\U0001f1ec\U0001f1e7x", ["\U0001f1ec\U0001f1e7x"], (0, 3)),
    screen("emoji keycap", "1\ufe0f\u20e3x", ["1\u20e3x"], (0, 2)),
    # Invisible characters
    screen("bidi controls", "a\u202eb\u202cc\u2066d\u2069\u200fe", ["abcde"], (0, 5)),
    screen("zero-width characters", "a\u200bb\u200cc\u2060d\ufeffe", ["abcde"], (0, 5)),
    screen("tag characters", "a\U000e0041\U000e0042b", ["ab"], (0, 2)),
    screen("line and paragraph separators", "a\u2028b\u2029c", ["a b c"], (0, 5)),
    screen("soft hyphen", "a\u00adb", ["a-b"], (0, 3)),
    # C1 controls and broken UTF-8
    screen("C1 as UTF-8", "ab\u0085c\u009b1;5HX", ["ab  X", "c"], (0, 5)),
    screen("invalid octets", b"a\xffb\xfec", ["a\ufffdb\ufffdc"], (0, 5)),
    screen("lone continuation", b"a\x80b", ["a\ufffdb"], (0, 3)),
    screen("UTF-8 cut short by text", b"\xe4\xb8X", ["\ufffdX"], (0, 2)),
    screen("UTF-8 cut short by a sequence", b"\xe4\xb8\x1b[3GX", ["\ufffd X"], (0, 3)),
    screen("overlong and surrogate", b"\xc0\xaf\xed\xa0\x80", ["\ufffd" * 5], (0, 5)),
]
