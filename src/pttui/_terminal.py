"""The terminal: what each control function does to the screen.

Written from ECMA-48, the DEC VT220 and VT510 manuals and xterm's control
sequence document.  Functions we don't support are ignored whole.
"""

import codecs
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

from ._grid import Grid
from ._keys import encode_key, encode_paste
from ._parser import Parser
from ._style import PLAIN, Style, sgr
from ._width import SHOWN_AS, Kind, kind

_MAX_SIZE = 10_000
_TAB = 8
_ASCII_OR_NOT = re.compile(r"[ -~]+|[^ -~]+")

# DEC Special Graphics, which replaces the ASCII characters from _ to ~.
_GRAPHICS = str.maketrans(
    "_`abcdefghijklmnopqrstuvwxyz{|}~",
    " ◆▒␉␌␍␊°±␤␋┘┐┌└┼⎺⎻─⎼⎽├┤┴┬│≤≥π≠£·",
)


@dataclass(frozen=True)
class Limits:
    """How far the program can make each thing grow, in characters unless noted."""

    sequence: int = 256
    """One control sequence.  A longer one is ignored; a longer title is cut."""
    title: int = 256
    cell: int = 8
    """One cell: a character and its combining marks.  More marks are dropped."""
    replies: int = 4096
    """Octets waiting in `take_replies`.  A reply that doesn't fit is dropped."""


class Cell(NamedTuple):
    text: str
    """Empty in the second cell of a wide character."""
    style: Style


class Cursor(NamedTuple):
    row: int
    column: int
    visible: bool


class Modes(NamedTuple):
    """What the program has asked for that matters outside the grid."""

    alternate_screen: bool = False
    application_cursor: bool = False
    bracketed_paste: bool = False
    newline: bool = False
    """Enter sends CR LF, and a line feed also returns to the first column."""
    reverse_screen: bool = False
    """Swap the default colours of the whole screen."""


class _Saved(NamedTuple):
    """What DECSC saves."""

    x: int = 0
    y: int = 0
    wrap_next: bool = False
    style: Style = PLAIN
    graphics: tuple[bool, bool] = (False, False)
    shift: int = 0
    origin: bool = False


class Terminal:
    """Turns a program's output into the screen it describes.

    The output is untrusted: no input raises, and memory and the work for each
    octet stay bounded.  Not thread-safe.  Positions count from 0.
    """

    def __init__(
        self, rows: int = 24, columns: int = 80, limits: Limits = Limits()
    ) -> None:
        _check_size(rows, columns)
        self._rows, self._columns, self._limits = rows, columns, limits
        self._pending = bytearray()
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._parser = Parser(self, limits.sequence)
        self._replies = bytearray()
        self._reset()

    def _reset(self) -> None:
        self._title = ""
        self._main = self._grid = Grid(self._rows, self._columns)
        self._alternate: Grid | None = None
        self._modes = Modes()
        self._tabs = [x % _TAB == 0 for x in range(self._columns)]
        self._last = ""  # what REP repeats
        self._saved: dict[
            bool, _Saved
        ] = {}  # by whether the screen is the alternate one
        self._soft_reset()
        self._restore_cursor()

    def _soft_reset(self) -> None:
        self._modes = self._modes._replace(application_cursor=False)
        self._visible = True
        self._insert = False
        self._autowrap = True
        self._origin = False
        self._top, self._bottom = 0, self._rows  # the bottom margin is exclusive
        self._style = PLAIN
        self._graphics = (False, False)  # whether G0 and G1 hold DEC Special Graphics
        self._shift = 0
        self._saved.pop(self._modes.alternate_screen, None)

    # For the owner of the terminal

    def feed(self, data: bytes, budget: int | None = None) -> int:
        """Process output, at most `budget` octets of it, and keep the rest.

        Returns how many octets are left.  Until that is 0, call `feed(b"",
        budget)` when there is time and read no more from the program.
        """
        self._pending += data
        count = len(self._pending) if budget is None else max(0, budget)
        now = bytes(self._pending[:count])
        del self._pending[:count]
        self._parser.feed(self._decoder.decode(now))
        return len(self._pending)

    def resize(self, rows: int, columns: int) -> None:
        """Change the size.  Lines are cut or padded, not rewrapped."""
        _check_size(rows, columns)
        gone = self._grid.resize(rows, columns, self._y)
        for other in (self._main, self._alternate):
            if other and other is not self._grid:
                other.resize(
                    rows,
                    columns,
                    self._saved_cursor(not self._modes.alternate_screen).y,
                )
        self._tabs = [
            self._tabs[x] if x < self._columns else x % _TAB == 0
            for x in range(columns)
        ]
        self._rows, self._columns = rows, columns
        self._top, self._bottom = 0, rows
        self._go(self._x, self._y - gone)

    def take_replies(self) -> bytes:
        """The answers to the program's queries, to be written to it.  Clears them."""
        replies = bytes(self._replies)
        self._replies.clear()
        return replies

    @property
    def rows(self) -> int:
        return self._rows

    @property
    def columns(self) -> int:
        return self._columns

    def row(self, y: int) -> tuple[Cell, ...]:
        line = self._grid.lines[y]
        return tuple(map(Cell, line.text, line.styles))

    def text(self, y: int) -> str:
        """The characters of one row, without styles."""
        return "".join(self._grid.lines[y].text)

    @property
    def cursor(self) -> Cursor:
        return Cursor(self._y, self._x, self._visible)

    @property
    def modes(self) -> Modes:
        return self._modes

    @property
    def title(self) -> str:
        return self._title

    def encode_key(
        self, key: str, *, shift: bool = False, alt: bool = False, ctrl: bool = False
    ) -> bytes:
        """The octets to send for a key: one character, or a name such as "up" or "f1"."""
        return encode_key(
            key,
            shift=shift,
            alt=alt,
            ctrl=ctrl,
            application_cursor=self._modes.application_cursor,
            newline=self._modes.newline,
        )

    def encode_paste(self, text: str) -> bytes:
        return encode_paste(text, bracketed=self._modes.bracketed_paste)

    # From the parser

    def on_text(self, text: str) -> None:
        for match in _ASCII_OR_NOT.finditer(text):
            run = match[0]
            if run.isascii():
                if self._graphics[self._shift]:
                    run = run.translate(_GRAPHICS)
                self._put(run)
                self._last = run[-1]
            else:
                for char in run:
                    self._put_other(char)

    def on_control(self, char: str) -> None:
        if action := _CONTROLS.get(char):
            action(self)

    def on_escape(self, sequence: str) -> None:
        if action := _ESCAPES.get(sequence):
            action(self)

    def on_csi(self, function: str, params: list[list[int]]) -> None:
        if action := _CSI.get(function):
            action(self, params)

    def on_osc(self, payload: str) -> None:
        command, _, text = payload.partition(";")
        if command in ("0", "2"):
            text = "".join(
                SHOWN_AS.get(char, char)
                for char in text
                if kind(char) is not Kind.DROPPED
            )
            self._title = text[: self._limits.title]

    # Text

    def _put(self, text: str, width: int = 1) -> None:
        """Write characters that each take `width` cells."""
        if width > self._columns:
            text, width = "\N{REPLACEMENT CHARACTER}" * len(text), 1
        at = 0
        while at < len(text):
            self._wrap()
            if self._x + width > self._columns:
                if self._autowrap:
                    self._wrap_next = True
                    self._wrap()
                else:
                    self._x -= 1
            run = text[at : at + (self._columns - self._x) // width]
            at += len(run)
            if not self._autowrap:
                at = max(
                    at, len(text) - 1
                )  # the rest all land in one place: skip to the last
            if self._insert:
                self._grid.insert(self._y, self._x, len(run) * width, self._blank)
            self._grid.put(self._y, self._x, run, self._style, width)
            self._x += len(run) * width
            if self._x == self._columns:
                # The cursor stays on the last column until there is more to write.
                self._x -= 1
                self._wrap_next = self._autowrap

    def _put_other(self, char: str) -> None:
        match kind(char):
            case Kind.NARROW:
                char = SHOWN_AS.get(char, char)
                self._put(char)
            case Kind.WIDE:
                self._put(char, 2)
            case Kind.COMBINING:
                x = self._x if self._wrap_next else self._x - 1
                if x >= 0:
                    self._grid.combine(self._y, x, char, self._limits.cell)
                return
            case _:
                return
        self._last = char

    def _wrap(self) -> None:
        if self._wrap_next:
            self._x, self._wrap_next = 0, False
            self._index()

    @property
    def _blank(self) -> Style:
        """What erasing leaves behind: only the background colour."""
        return Style(bg=self._style.bg)

    # Moving the cursor

    def _go(self, x: int, y: int) -> None:
        self._x = max(0, min(x, self._columns - 1))
        self._y = max(0, min(y, self._rows - 1))
        self._wrap_next = False

    def _go_row(self, x: int, row: int) -> None:
        """Go to a row given by the program, which counts from the margin in origin mode."""
        if self._origin:
            self._go(x, min(self._top + row, self._bottom - 1))
        else:
            self._go(x, row)

    def _up(self, count: int) -> None:
        limit = self._top if self._y >= self._top else 0
        self._go(self._x, max(limit, self._y - count))

    def _down(self, count: int) -> None:
        limit = self._bottom if self._y < self._bottom else self._rows
        self._go(self._x, min(limit - 1, self._y + count))

    def _carriage_return(self) -> None:
        self._go(0, self._y)

    def _backspace(self) -> None:
        self._go(self._x - 1, self._y)

    def _index(self) -> None:
        """Move down, scrolling at the bottom margin."""
        if self._y == self._bottom - 1:
            self._grid.scroll_up(self._top, self._bottom, 1, self._blank)
            self._wrap_next = False
        else:
            self._go(self._x, self._y + 1)

    def _reverse_index(self) -> None:
        if self._y == self._top:
            self._grid.scroll_down(self._top, self._bottom, 1, self._blank)
            self._wrap_next = False
        else:
            self._go(self._x, self._y - 1)

    def _next_line(self) -> None:
        self._index()
        self._carriage_return()

    def _line_feed(self) -> None:
        self._index()
        if self._modes.newline:
            self._carriage_return()

    def _tab(self, count: int = 1) -> None:
        for x in range(self._x + 1, self._columns):
            if self._tabs[x]:
                count -= 1
                if not count:
                    return self._go(x, self._y)
        self._go(self._columns - 1, self._y)

    def _back_tab(self, count: int) -> None:
        for x in range(self._x - 1, 0, -1):
            if self._tabs[x]:
                count -= 1
                if not count:
                    return self._go(x, self._y)
        self._carriage_return()

    def _set_tab(self) -> None:
        self._tabs[self._x] = True

    def _clear_tabs(self, params: list[list[int]]) -> None:
        if params[0][0] == 0:
            self._tabs[self._x] = False
        elif params[0][0] == 3:
            self._tabs = [False] * self._columns

    def _set_margins(self, params: list[list[int]]) -> None:
        top, bottom = _number(params), min(_number(params, 1, self._rows), self._rows)
        if top < bottom:
            self._top, self._bottom = top - 1, bottom
            self._go_row(0, 0)

    def _save_cursor(self) -> None:
        self._saved[self._modes.alternate_screen] = _Saved(
            self._x,
            self._y,
            self._wrap_next,
            self._style,
            self._graphics,
            self._shift,
            self._origin,
        )

    def _saved_cursor(self, alternate: bool) -> _Saved:
        return self._saved.get(alternate, _Saved())

    def _restore_cursor(self) -> None:
        saved = self._saved_cursor(self._modes.alternate_screen)
        self._style, self._graphics, self._shift = (
            saved.style,
            saved.graphics,
            saved.shift,
        )
        self._origin = saved.origin
        self._go(saved.x, saved.y)
        # The screen may have changed size since.
        self._wrap_next = saved.wrap_next and self._x == self._columns - 1

    # Erasing and moving text

    def _erase_line(self, params: list[list[int]]) -> None:
        match params[0][0]:
            case 0:
                self._erase(self._x, self._columns)
            case 1:
                self._erase(0, self._x + 1)
            case 2:
                self._grid.fill(self._y, self._y + 1, self._blank)
        self._wrap_next = False

    def _erase_display(self, params: list[list[int]]) -> None:
        match params[0][0]:
            case 0:
                self._erase(self._x, self._columns)
                self._grid.fill(self._y + 1, self._rows, self._blank)
            case 1:
                self._grid.fill(0, self._y, self._blank)
                self._erase(0, self._x + 1)
            case 2:
                self._grid.fill(0, self._rows, self._blank)
        self._wrap_next = False

    def _erase(self, start: int, end: int) -> None:
        end = min(end, self._columns)
        self._grid.put(self._y, start, " " * (end - start), self._blank)

    def _erase_characters(self, params: list[list[int]]) -> None:
        self._erase(self._x, self._x + _number(params))
        self._wrap_next = False

    def _insert_characters(self, params: list[list[int]]) -> None:
        self._grid.insert(self._y, self._x, _number(params), self._blank)
        self._wrap_next = False

    def _delete_characters(self, params: list[list[int]]) -> None:
        self._grid.delete(self._y, self._x, _number(params), self._blank)
        self._wrap_next = False

    def _insert_lines(self, params: list[list[int]]) -> None:
        if self._top <= self._y < self._bottom:
            self._grid.scroll_down(self._y, self._bottom, _number(params), self._blank)
            self._carriage_return()

    def _delete_lines(self, params: list[list[int]]) -> None:
        if self._top <= self._y < self._bottom:
            self._grid.scroll_up(self._y, self._bottom, _number(params), self._blank)
            self._carriage_return()

    def _scroll_up(self, params: list[list[int]]) -> None:
        self._grid.scroll_up(self._top, self._bottom, _number(params), self._blank)

    def _scroll_down(self, params: list[list[int]]) -> None:
        if len(params) == 1:  # with more, it is an old way to track the mouse
            self._grid.scroll_down(
                self._top, self._bottom, _number(params), self._blank
            )

    def _repeat(self, params: list[list[int]]) -> None:
        # At most a row: the count costs the program nothing, but costs us.
        count = min(_number(params), self._columns)
        wide = self._last and kind(self._last) is Kind.WIDE
        self._put(self._last * count, 2 if wide else 1)

    def _alignment_test(self) -> None:
        self._top, self._bottom = 0, self._rows
        self._grid.fill(0, self._rows, PLAIN, "E")
        self._go(0, 0)

    # Modes

    def _set_ansi_modes(self, params: list[list[int]], on: bool) -> None:
        for param in params:
            if param[0] == 4:
                self._insert = on
            elif param[0] == 20:
                self._modes = self._modes._replace(newline=on)

    def _set_private_modes(self, params: list[list[int]], on: bool) -> None:
        for param in params:
            match param[0]:
                case 1:
                    self._modes = self._modes._replace(application_cursor=on)
                case 5:
                    self._modes = self._modes._replace(reverse_screen=on)
                case 6:
                    self._origin = on
                    self._go_row(0, 0)
                case 7:
                    self._autowrap = on
                    self._wrap_next = False
                case 25:
                    self._visible = on
                case 47 | 1047:
                    if not on and param[0] == 1047 and self._modes.alternate_screen:
                        self._grid.fill(0, self._rows, self._blank)
                    self._use_alternate(on)
                case 1048:
                    self._save_cursor() if on else self._restore_cursor()
                case 1049 if on:
                    if not self._modes.alternate_screen:
                        self._save_cursor()
                        self._use_alternate(True)
                        self._grid.fill(0, self._rows, self._blank)
                case 1049:
                    self._use_alternate(False)
                    self._restore_cursor()
                case 2004:
                    self._modes = self._modes._replace(bracketed_paste=on)

    def _use_alternate(self, on: bool) -> None:
        if on and not self._alternate:
            self._alternate = Grid(self._rows, self._columns)
        self._grid = self._alternate if on and self._alternate else self._main
        self._modes = self._modes._replace(alternate_screen=on)

    def _designate(self, slot: int, graphics: bool) -> None:
        g0, g1 = self._graphics
        self._graphics = (g0, graphics) if slot else (graphics, g1)

    def _shift_to(self, slot: int) -> None:
        self._shift = slot

    # Queries

    def _reply(self, reply: str) -> None:
        if len(self._replies) + len(reply) <= self._limits.replies:
            self._replies += reply.encode()

    def _device_attributes(self) -> None:
        self._reply("\x1b[?62;22c")  # a VT220 with colour

    def _status_report(self, params: list[list[int]]) -> None:
        if params[0][0] == 5:
            self._reply("\x1b[0n")
        elif params[0][0] == 6:
            row = self._y - self._top if self._origin else self._y
            self._reply(f"\x1b[{max(0, row) + 1};{self._x + 1}R")


def _check_size(rows: int, columns: int) -> None:
    if not (1 <= rows <= _MAX_SIZE and 1 <= columns <= _MAX_SIZE):
        raise ValueError(f"a terminal can't have {rows} rows and {columns} columns")


def _number(params: list[list[int]], index: int = 0, default: int = 1) -> int:
    """A count or a position, where 0 and nothing both mean the default."""
    return (params[index][0] if index < len(params) else 0) or default


type _Params = list[list[int]]

_CONTROLS: dict[str, Callable[[Terminal], None]] = {
    "\b": Terminal._backspace,
    "\t": Terminal._tab,
    "\n": Terminal._line_feed,
    "\v": Terminal._line_feed,
    "\f": Terminal._line_feed,
    "\r": Terminal._carriage_return,
    "\x0e": lambda t: t._shift_to(1),
    "\x0f": lambda t: t._shift_to(0),
}

_ESCAPES: dict[str, Callable[[Terminal], None]] = {
    "7": Terminal._save_cursor,
    "8": Terminal._restore_cursor,
    "D": Terminal._index,
    "E": Terminal._next_line,
    "H": Terminal._set_tab,
    "M": Terminal._reverse_index,
    "Z": Terminal._device_attributes,
    "c": Terminal._reset,
    "#8": Terminal._alignment_test,
    "(0": lambda t: t._designate(0, True),
    "(A": lambda t: t._designate(0, False),
    "(B": lambda t: t._designate(0, False),
    ")0": lambda t: t._designate(1, True),
    ")A": lambda t: t._designate(1, False),
    ")B": lambda t: t._designate(1, False),
}

_CSI: dict[str, Callable[[Terminal, _Params], None]] = {
    "@": Terminal._insert_characters,
    "A": lambda t, p: t._up(_number(p)),
    "B": lambda t, p: t._down(_number(p)),
    "C": lambda t, p: t._go(t._x + _number(p), t._y),
    "D": lambda t, p: t._go(t._x - _number(p), t._y),
    "E": lambda t, p: (t._down(_number(p)), t._carriage_return())[0],
    "F": lambda t, p: (t._up(_number(p)), t._carriage_return())[0],
    "G": lambda t, p: t._go(_number(p) - 1, t._y),
    "H": lambda t, p: t._go_row(_number(p, 1) - 1, _number(p) - 1),
    "I": lambda t, p: t._tab(_number(p)),
    "J": Terminal._erase_display,
    "K": Terminal._erase_line,
    "L": Terminal._insert_lines,
    "M": Terminal._delete_lines,
    "P": Terminal._delete_characters,
    "S": Terminal._scroll_up,
    "T": Terminal._scroll_down,
    "X": Terminal._erase_characters,
    "Z": lambda t, p: t._back_tab(_number(p)),
    "`": lambda t, p: t._go(_number(p) - 1, t._y),
    "a": lambda t, p: t._go(t._x + _number(p), t._y),
    "b": Terminal._repeat,
    "c": lambda t, p: None if p[0][0] else t._device_attributes(),
    "d": lambda t, p: t._go_row(t._x, _number(p) - 1),
    "e": lambda t, p: t._down(_number(p)),
    "f": lambda t, p: t._go_row(_number(p, 1) - 1, _number(p) - 1),
    "g": Terminal._clear_tabs,
    "h": lambda t, p: t._set_ansi_modes(p, True),
    "l": lambda t, p: t._set_ansi_modes(p, False),
    "m": lambda t, p: setattr(t, "_style", sgr(t._style, p)),
    "n": Terminal._status_report,
    "r": Terminal._set_margins,
    "s": lambda t, p: t._save_cursor(),
    "u": lambda t, p: t._restore_cursor(),
    "!p": lambda t, p: t._soft_reset(),
    "?h": lambda t, p: t._set_private_modes(p, True),
    "?l": lambda t, p: t._set_private_modes(p, False),
}
