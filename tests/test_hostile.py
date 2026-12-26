"""Whatever a program sends, the terminal keeps its promises."""

import re
import time
import tracemalloc
import unicodedata

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from pttui import Limits, Terminal
from pttui._width import Kind, kind

from .hostile import FLOODS, HOSTILE, Hostile, Step

LIMITS = Limits(sequence=64, title=20, cell=4, replies=50)
REPLIES = re.compile(rb"(\x1b\[\?62;22c|\x1b\[0n|\x1b\[\d+;\d+R)*")
FLOOD = 65536


def check(terminal: Terminal) -> None:
    """What holds after any input at all."""
    limits = terminal._limits
    for y in range(terminal.rows):
        row = terminal.row(y)
        assert len(row) == terminal.columns
        after_wide = False
        for cell in row:
            assert (cell.text == "") == after_wide, f"half a wide character: {row}"
            assert len(cell.text) <= limits.cell
            assert not any(
                unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in cell.text
            )
            after_wide = cell.text != "" and kind(cell.text[0]) is Kind.WIDE
        assert not after_wide
    cursor = terminal.cursor
    assert 0 <= cursor.row < terminal.rows and 0 <= cursor.column < terminal.columns
    assert len(terminal.title) <= limits.title
    assert not any(
        unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in terminal.title
    )
    replies = terminal.take_replies()
    assert len(replies) <= limits.replies and REPLIES.fullmatch(replies)


def state(terminal: Terminal) -> object:
    rows = [terminal.row(y) for y in range(terminal.rows)]
    return rows, terminal.cursor, terminal.modes, terminal.title


def run(terminal: Terminal, steps: list[Step]) -> None:
    for step in steps:
        if isinstance(step, bytes):
            terminal.feed(step)
        else:
            terminal.resize(*step)
        check(terminal)


@pytest.mark.parametrize("case", HOSTILE, ids=lambda c: c.name)
def test_hostile(case: Hostile) -> None:
    terminal = Terminal(*case.size)
    run(terminal, case.steps)
    if case.want is not None:
        assert terminal.text(0).rstrip(" ") == case.want


@pytest.mark.parametrize(
    ("first", "unit"), [f[1:] for f in FLOODS], ids=[f[0] for f in FLOODS]
)
def test_flood(first: bytes, unit: bytes) -> None:
    terminal = Terminal(60, 200)
    terminal.feed(first)
    start = time.process_time()
    terminal.feed(unit * (FLOOD // len(unit)))
    # None takes over 0.4 s on the machine this was written on.  The limit only
    # has to tell that from work that grows with the screen or the input.
    assert time.process_time() - start < 3
    check(terminal)

    # Once the screen is full, more of the same must not take more memory.
    more = unit * (4096 // len(unit))
    tracemalloc.start()
    try:
        small = Terminal(24, 80)
        for data in (first, more, more):
            small.feed(data)
        before = tracemalloc.get_traced_memory()[0]
        small.feed(more)
        assert tracemalloc.get_traced_memory()[0] - before < 5_000
    finally:
        tracemalloc.stop()


# Random input: plain octets are nearly all text, so most of it is made of
# control functions with random parts.
_number = st.sampled_from(
    ["", "0", "1", "2", "3", "4", "5", "7", "9", "38", "48", "300", "9" * 70]
)
_mode = st.sampled_from(
    ["1", "5", "6", "7", "25", "47", "1047", "1048", "1049", "2004", "3"]
)
_csi = st.builds(
    "\x1b[{}{}{}{}".format,
    st.sampled_from(["", "", "", "?", ">"]),
    st.lists(_number, max_size=5).flatmap(
        lambda n: st.sampled_from([";", ":"]).map(lambda s: s.join(n))
    ),
    st.sampled_from(["", "", "", "", "!", " "]),
    st.characters(min_codepoint=0x40, max_codepoint=0x7E),
)
_private = st.builds("\x1b[?{}{}".format, _mode, st.sampled_from("hl"))
_escape = st.sampled_from(
    [
        "\x1b" + s
        for s in ["7", "8", "D", "E", "H", "M", "Z", "c", "#8", "(0", "(B", ")0", "\\"]
    ]
)
_string = st.builds(
    "{}{}{}".format,
    st.sampled_from(["\x1b]0;", "\x1b]2;", "\x1bP", "\x1b_", "\x9d0;"]),
    st.text(max_size=30),
    st.sampled_from(["\a", "\x1b\\", "\x9c", "", "\x18"]),
)
_text = st.text(
    st.sampled_from("ab ─┼é世界👩\u0301\u200d\ufe0f\u202e\u00ad\u0600\U0001f1ec"),
    max_size=12,
)
_control = st.characters(max_codepoint=0xA0)
_output = st.lists(
    st.one_of(_csi, _csi, _private, _escape, _string, _text, _text, _control).map(
        str.encode
    )
    | st.binary(max_size=6),
    max_size=40,
).map(b"".join)
_size = st.tuples(st.integers(1, 7), st.integers(1, 12))


@given(_size, st.lists(_output | _size, max_size=6))
@settings(max_examples=400, deadline=None)
def test_any_input_keeps_the_promises(size: tuple[int, int], steps: list[Step]) -> None:
    run(Terminal(*size, LIMITS), steps)


@given(_size, _output, st.lists(st.integers(1, 9), min_size=1, max_size=8))
@settings(max_examples=300, deadline=None)
def test_how_the_input_is_split_makes_no_difference(
    size: tuple[int, int], data: bytes, budgets: list[int]
) -> None:
    whole, split = Terminal(*size, LIMITS), Terminal(*size, LIMITS)
    assert whole.feed(data) == 0
    left, turn = split.feed(data, 0), 0
    assert left == len(data)
    while left:
        budget = budgets[turn % len(budgets)]
        turn += 1
        now = split.feed(b"", budget)
        assert now == max(0, left - budget)
        left = now
    assert state(split) == state(whole)
    assert split.take_replies() == whole.take_replies()


@given(
    _size,
    st.sampled_from(["", "\x1b[?7l", "\x1b[4h", "\x1b[4h\x1b[?7l"]),
    st.text("ab世", max_size=8),
    st.integers(1, 12),
    st.sampled_from("x世"),
    st.integers(1, 12),
)
@settings(max_examples=300, deadline=None)
def test_repeating_is_the_same_as_writing(
    size: tuple[int, int], modes: str, before: str, column: int, char: str, count: int
) -> None:
    count = min(count, size[1])  # where the engine stops
    start = f"{modes}{before}\x1b[{column}G{char}"
    repeated, written = Terminal(*size), Terminal(*size)
    repeated.feed(f"{start}\x1b[{count}b".encode())
    for octets in [start.encode(), *[char.encode()] * count]:
        written.feed(octets)
    assert state(repeated) == state(written)
