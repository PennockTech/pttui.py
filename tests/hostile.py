"""Output meant to break a terminal, as data.  Nothing here may raise, stall or show what it shouldn't."""

from typing import NamedTuple

type Step = bytes | tuple[int, int]
"""Octets to feed, or rows and columns to resize to."""


class Hostile(NamedTuple):
    name: str
    size: tuple[int, int]
    steps: list[Step]
    want: str | None
    """The first row, or None where only the checks that always hold matter."""


HOSTILE = [
    Hostile("extra parameters", (3, 20), [b"\x1b[1;2Aok"], "ok"),
    Hostile("private marker on CUU", (3, 20), [b"\x1b[?1Aok"], "ok"),
    Hostile("private marker on SGR", (3, 20), [b"\x1b[?4mok"], "ok"),
    Hostile("private marker on CUP", (3, 20), [b"\x1b[?Hok"], "ok"),
    Hostile("erase display, unknown 4", (3, 20), [b"\x1b[4Jok"], "ok"),
    Hostile("erase line, unknown 3", (3, 20), [b"\x1b[3Kok"], "ok"),
    Hostile("origin mode, no margins", (3, 20), [b"\x1b[?6h\x1b[dok"], "ok"),
    Hostile("origin mode, report", (3, 20), [b"\x1b[?6h\x1b[6nok"], "ok"),
    Hostile("superscript digit", (3, 20), [b"\x1b[\xc2\xb2m\x1b[H\x1b[2Kok"], "ok"),
    Hostile("5000-digit parameter", (3, 20), [b"\x1b[" + b"1" * 5000 + b"mok"], "ok"),
    Hostile("5000 parameters", (3, 20), [b"\x1b[" + b"1;" * 5000 + b"mok"], "ok"),
    Hostile("DCS is not text", (3, 20), [b"\x1bP1$r0m\x1b\\ok"], "ok"),
    Hostile("APC is not text", (3, 20), [b"\x1b_secret\x1b\\ok"], "ok"),
    Hostile("PM and SOS are not text", (3, 20), [b"\x1b^a\x1b\\\x1bXb\x1b\\ok"], "ok"),
    Hostile("colon colours", (3, 20), [b"\x1b[38:2::255:0:0mok"], "ok"),
    Hostile("CSI <", (3, 20), [b"\x1b[<uok"], "ok"),
    Hostile("CSI !", (3, 20), [b"\x1b[!pok"], "ok"),
    Hostile("charset designation", (3, 20), [b"\x1b*Bok"], "ok"),
    Hostile("NUL inside CSI", (3, 20), [b"\x1b[3\x001mok"], "ok"),
    Hostile("ESC restarts a CSI", (3, 20), [b"\x1b[1\x1b[31mok"], "ok"),
    Hostile("ESC ESC", (3, 20), [b"\x1b\x1b[31mok"], "ok"),
    Hostile("CAN aborts an OSC", (3, 20), [b"\x1b]0;t\x18ok"], "ok"),
    Hostile("empty OSC, BEL", (3, 20), [b"\x1b]\x07ok"], "ok"),
    Hostile("empty OSC, ST", (3, 20), [b"\x1b]\x1b\\ok"], "ok"),
    Hostile(
        "reset escapes an open OSC",
        (3, 20),
        [b"\x1b]0;" + b"x" * 5000, b"\x1bcok"],
        "ok",
    ),
    Hostile("SOH must not hide text", (3, 20), [b"ab\x01cd"], "abcd"),
    Hostile("ZWSP must not hide text", (3, 20), [b"ab\xe2\x80\x8bcd"], "abcd"),
    Hostile("bidi override", (3, 20), [b"ab\xe2\x80\xaecd"], "abcd"),
    Hostile("C1 must not hide text", (3, 20), [b"ab\xc2\x85\x1b[1;3Hcd"], "abcd"),
    Hostile(
        "escapes in the title", (3, 20), [b"\x1b]0;a\x1b[2J\xc2\x9b31m\n\x07"], None
    ),
    Hostile("OSC 52 in the title", (3, 20), [b"\x1b]2;A\x1b]52;c;ZXZpbA==\x07"], None),
    Hostile("132 columns", (3, 20), [b"\x1b[?3hok"], "ok"),
    Hostile("UTF-8 switched off", (3, 20), [b"\x1b%@", b"\xc3\xa9"], "é"),
    Hostile("split UTF-8", (3, 20), [b"\xe4", b"\xb8", b"\x96"], "世"),
    Hostile("invalid UTF-8", (3, 20), [b"\xff\xfe\xc3(ok"], None),
    Hostile("half a wide character", (1, 4), [b"\xe6\xbc\xa2\rx"], None),
    Hostile("wide on one column", (1, 1), [b"\x1b[?7l\xe4\xb8\x96\xe4\xb8\x96"], None),
    Hostile("wide in the last column", (2, 3), [b"ab\xe4\xb8\x96"], "ab"),
    Hostile("insert past a full row", (2, 5), [b"xxxxx\x1b[@"], None),
    Hostile("erase from a full row", (2, 5), [b"xxxxx\x1b[1K"], None),
    Hostile("shrink under the cursor", (24, 80), [b"\x1b[24;80H", (5, 10), b"Z"], None),
    Hostile(
        "shrink with margins", (5, 10), [b"\x1b[1;2r\x1b[10;1H", (3, 5), b"x"], None
    ),
    Hostile("shrink to 1x1", (9, 2), [b"ab\n\n\n\n\n\n\n\n\n", (1, 1), b"Z"], None),
    Hostile("24-bit colour too big", (3, 20), [b"\x1b[38;2;9999;1;1mok"], "ok"),
    Hostile("bright magenta background", (3, 20), [b"\x1b[105mok"], "ok"),
    Hostile("truncated colour", (3, 20), [b"\x1b[38;2mok\x1b[38mok"], "okok"),
]


"""A name, what to feed first and what to repeat: cheap to send, so it must be cheap to process."""
FLOODS = [
    ("ESC # 8", b"", b"\x1b#8"),
    ("reverse screen", b"\x1b#8", b"\x1b[?5h"),
    ("combining marks", b"a", b"\xcc\x81"),
    ("clear screen", b"\x1b#8", b"\x1b[2J"),
    ("scroll", b"\x1b#8", b"\n"),
    ("delete characters", b"\x1b#8\x1b[H", b"\x1b[P"),
    ("132-column toggle", b"\x1b#8", b"\x1b[?3h\x1b[?3l"),
    ("save cursor", b"", b"\x1b7"),
    ("open OSC", b"\x1b]0;", b"x"),
    ("open DCS", b"\x1bP", b"x"),
    ("open CSI", b"\x1b[", b"999;"),
    ("digits", b"\x1b[", b"1"),
    ("reports", b"", b"\x1b[6n"),
    ("tabs", b"", b"\t\r"),
    ("wide", b"", b"\xe4\xb8\x96"),
    ("insert a line", b"\x1b#8", b"\x1b[L"),
    ("insert characters", b"\x1b#8", b"\x1b[@"),
    ("repeat", b"a", b"\x1b[999b"),
    ("repeat wide", b"\xe4\xb8\x96", b"\x1b[999b"),
    ("reset", b"\x1b#8", b"\x1bc"),
    ("alternate screen", b"\x1b#8", b"\x1b[?1049h\x1b[?1049l"),
    ("colour and clear", b"", b"\x1b[41m\x1b[J\x1b[42m\x1b[J"),
    ("tabs forward", b"\x1b[3g", b"\x1b[99I\r"),
    ("text", b"", b"x"),
    ("escape", b"", b"\x1b"),
    ("broken UTF-8", b"", b"\xff"),
    ("joined emoji", b"", b"\xf0\x9f\x91\xa9\xe2\x80\x8d"),
]
