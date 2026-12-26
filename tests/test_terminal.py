"""What screens.py can't show: styles, modes, replies, sizes and limits."""

import pytest

from pttui import Cell, Cursor, Limits, Modes, Style, Terminal


def text(terminal: Terminal) -> list[str]:
    return [terminal.text(y).rstrip(" ") for y in range(terminal.rows)]


def fed(data: str, rows: int = 5, columns: int = 10) -> Terminal:
    terminal = Terminal(rows, columns)
    terminal.feed(data.encode())
    return terminal


@pytest.mark.parametrize(
    ("codes", "style"),
    [
        ("", Style()),
        ("1;2;3;4;5;7;8;9", Style(None, None, *[True] * 8)),
        ("6", Style(blink=True)),
        ("21", Style(underline=True)),
        ("1;2;3;4;5;7;8;9;22;23;24;25;27;28;29", Style()),
        ("1;31;0", Style()),
        ("1;31;", Style()),
        ("31;42", Style(fg=1, bg=2)),
        ("91;102", Style(fg=9, bg=10)),
        ("31;42;39;49", Style()),
        ("38;5;200;48;5;17;1", Style(fg=200, bg=17, bold=True)),
        ("38;2;1;2;3;48;2;4;5;6;1", Style(fg=(1, 2, 3), bg=(4, 5, 6), bold=True)),
        ("38:5:200;1", Style(fg=200, bold=True)),
        ("38:2:1:2:3;1", Style(fg=(1, 2, 3), bold=True)),
        ("48:2::1:2:3;1", Style(bg=(1, 2, 3), bold=True)),
        ("4:3", Style(underline=True)),
        ("4;4:0", Style()),
        ("58;5;4;1", Style(bold=True)),
        ("58:2::1:2:3;1", Style(bold=True)),
        # Not valid: ignored, without mistaking what follows for a style
        ("38;5;256;1", Style(bold=True)),
        ("38;2;1;2;256;1", Style(bold=True)),
        ("38;5", Style()),
        ("38;2;1;4", Style()),
        ("38", Style()),
        ("38;9;1", Style(bold=True)),
        ("38:5", Style()),
        ("38:9:1", Style()),
        ("99;1", Style(bold=True)),
    ],
)
def test_style(codes: str, style: Style) -> None:
    assert fed(f"\x1b[{codes}mx").row(0)[0] == Cell("x", style)


def test_erasing_keeps_only_the_background() -> None:
    for erase in (
        "\x1b[K",
        "\x1b[J",
        "\x1b[2J",
        "\x1b[X",
        "\x1b[@",
        "\x1b[P\x1b[9G",
        "\x1b[L",
        "\x1b[S\x1b[5H",
    ):
        terminal = fed(f"\x1b[1;4;31;44m{erase}")
        row, column = terminal.cursor[:2]
        assert terminal.row(row)[-1 if "P" in erase else column] == Cell(
            " ", Style(bg=4)
        ), erase


def test_scrolling_brings_in_the_background() -> None:
    assert fed("\x1b[44m\x1b[5H\n").row(4)[0] == Cell(" ", Style(bg=4))


def test_wide_character_is_two_cells() -> None:
    style = Style(fg=1)
    assert fed("\x1b[31m世").row(0)[:2] == (Cell("世", style), Cell("", style))


def test_wide_character_on_one_column() -> None:
    assert text(fed("世", 2, 1)) == ["\ufffd", ""]
    terminal = fed("世", 2, 2)
    terminal.resize(2, 1)
    terminal.feed(b"\x1b[b")
    assert text(terminal) == ["\ufffd", ""]


def test_modes() -> None:
    terminal = fed("\x1b[?1;5;1049;2004h\x1b[20h\x1b[?25l")
    assert terminal.modes == Modes(True, True, True, True, True)
    assert not terminal.cursor.visible
    terminal.feed(b"\x1b[?1;5;1049;2004l\x1b[20;99l\x1b[?25h")
    assert terminal.modes == Modes()
    assert terminal.cursor == Cursor(0, 0, True)


def test_resets() -> None:
    everything = "\x1b[?1;5;6;1049;2004h\x1b[4;20h\x1b[?7;25l\x1b[1;31m\x1b]0;t\a"
    assert fed(everything).title == "t"
    soft = fed(everything + "\x1b[!p")
    assert soft.modes == Modes(True, False, True, True, True)
    assert soft.cursor.visible and soft.title == "t"
    hard = fed(everything + "\x1bc")
    assert (hard.modes, hard.cursor, hard.title) == (Modes(), Cursor(0, 0, True), "")
    hard.feed(b"x")
    assert hard.row(0)[0] == Cell("x", Style())


@pytest.mark.parametrize(
    ("octets", "title"),
    [
        ("\x1b]0;one\a", "one"),
        ("\x1b]2;one; two\x1b\\", "one; two"),
        ("\x1b]2;one\u009c", "one"),
        ("\x1b]1;icon\a", ""),
        ("\x1b]52;c;ZXZpbA==\a", ""),
        ("\x1b]2;a\x1b[2J\a", ""),
        ("\x1b]2;a\n\x07", "a"),
        ("\x1b]2;a\u202eb\u200b\u00adc\a", "ab-c"),
        ("\x1b]2;世界 é─\a", "世界 é─"),
        ("\x1b]2;one\a\x1b]2;\a", ""),
    ],
)
def test_title(octets: str, title: str) -> None:
    assert fed(octets).title == title


def test_replies() -> None:
    terminal = fed("\x1b[c\x1b[0c\x1bZ\x1b[5n\x1b[3;4H\x1b[6n\x1b[7n\x1b[1c")
    assert terminal.take_replies() == b"\x1b[?62;22c" * 3 + b"\x1b[0n\x1b[3;4R"
    assert terminal.take_replies() == b""


def test_position_report_in_origin_mode() -> None:
    assert fed("\x1b[2;4r\x1b[?6h\x1b[2;3H\x1b[6n").take_replies() == b"\x1b[2;3R"


def test_limits() -> None:
    limits = Limits(sequence=10, title=5, cell=3, replies=10)
    terminal = Terminal(2, 20, limits)
    terminal.feed("\x1b]0;1234567890\ae\u0301\u0302\u0303\u0304".encode())
    assert terminal.title == "12345"
    assert terminal.row(0)[0].text == "e\u0301\u0302"
    terminal.feed(b"\x1b[5n\x1b[5n\x1b[5n")
    assert terminal.take_replies() == b"\x1b[0n\x1b[0n"
    terminal.feed(b"\x1b[000000004Ga\x1b[00000000004Gb\x1b" + b" " * 11 + b"Fc")
    assert terminal.text(0).rstrip() == "e\u0301\u0302  abc"


@pytest.mark.parametrize("size", [(0, 80), (24, 0), (-1, 5), (24, 10_001)])
def test_impossible_size(size: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match="a terminal can't have"):
        Terminal(*size)
    with pytest.raises(ValueError, match="a terminal can't have"):
        Terminal().resize(*size)


def test_resize_wider_and_taller() -> None:
    terminal = fed("\x1b[44mabc", 2, 4)
    terminal.resize(3, 20)
    assert (terminal.rows, terminal.columns) == (3, 20)
    assert text(terminal) == ["abc", "", ""]
    assert terminal.row(0)[10] == Cell(" ", Style())
    terminal.feed(b"\r\t\tx")  # there are tab stops in the new part
    assert terminal.cursor.column == 17


def test_resize_keeps_the_tab_stops_set() -> None:
    terminal = fed("\x1b[3g   \x1bH", 1, 6)
    terminal.resize(1, 20)
    terminal.feed(b"\r\tx\ty")
    assert text(terminal) == ["   x    y"]


def test_resize_narrower_cuts_and_keeps_wide_characters_whole() -> None:
    terminal = fed("ab世cd")
    terminal.resize(5, 3)
    assert text(terminal)[0] == "ab"
    assert terminal.cursor[:2] == (0, 2)


def test_resize_shorter_drops_rows_below_the_cursor_first() -> None:
    terminal = fed("1\r\n2\r\n3\r\n4\r\n5\x1b[3;1H")
    terminal.resize(4, 10)
    assert text(terminal) == ["1", "2", "3", "4"]
    terminal.resize(2, 10)
    assert text(terminal) == ["2", "3"]
    assert terminal.cursor[:2] == (1, 0)


def test_resize_forgets_the_margins() -> None:
    terminal = fed("1\r\n2\r\n3\x1b[1;2r")
    terminal.resize(3, 10)
    terminal.feed(b"\x1b[3;1H\n4")
    assert text(terminal) == ["2", "3", "4"]


def test_resize_of_the_screen_not_shown() -> None:
    terminal = fed("1\r\n2\r\n3\x1b[?1049hfull")
    terminal.resize(2, 4)
    terminal.feed(b"\x1b[?1049lx")
    assert text(terminal) == ["2", "3x"]
    terminal.feed(b"\x1b[?47h")
    assert len(terminal.row(0)) == 4


def test_restoring_a_cursor_from_a_bigger_screen() -> None:
    terminal = fed("\x1b[5;10Hx\x1b7")
    terminal.resize(2, 4)
    terminal.feed(b"\x1b8")
    assert terminal.cursor[:2] == (1, 3)


def test_feed_with_a_budget() -> None:
    terminal = Terminal(1, 10)
    assert terminal.feed(b"abc", 2) == 1
    assert text(terminal) == ["ab"]
    assert terminal.feed(b"de", 2) == 1
    assert text(terminal) == ["abcd"]
    assert terminal.feed(b"", -1) == 1
    assert terminal.feed(b"") == 0
    assert text(terminal) == ["abcde"]


def test_default_size() -> None:
    assert (Terminal().rows, Terminal().columns) == (24, 80)
