"""Splits terminal output into text and control functions (ECMA-48).

Any input is valid here.  A sequence that is malformed or too long is dropped
whole, and nothing collected ever grows beyond the limit.
"""

import enum
import re
from typing import Protocol

MAX_PARAMETER = 65535


class Handler(Protocol):
    def on_text(self, text: str) -> None: ...
    def on_control(self, char: str) -> None: ...
    def on_escape(self, sequence: str) -> None: ...
    def on_csi(self, function: str, params: list[list[int]]) -> None: ...
    def on_osc(self, payload: str) -> None: ...


class _State(enum.Enum):
    TEXT = enum.auto()
    ESCAPE = enum.auto()
    CSI = enum.auto()
    OSC = enum.auto()
    IGNORED_STRING = enum.auto()  # DCS, SOS, PM, APC


# What each state takes in one go.  Everything else is a control character or
# ends the sequence.
_PRINTABLE = re.compile(r"[^\x00-\x1f\x7f-\x9f]+")
_RUNS = {
    _State.TEXT: _PRINTABLE,
    _State.ESCAPE: re.compile(r"[ -/]+"),
    # Not every character here is allowed in a CSI sequence, let alone in this
    # order: _CSI decides once the sequence is complete.
    _State.CSI: re.compile(r"[ -?\xa0-\U0010ffff]+"),
    _State.OSC: _PRINTABLE,
    _State.IGNORED_STRING: _PRINTABLE,
}
_CSI = re.compile(r"([<=>?]?)([0-9:;]*)([ -/]*)")
_STRINGS = {
    "[": _State.CSI,
    "]": _State.OSC,
    "P": _State.IGNORED_STRING,
    "X": _State.IGNORED_STRING,
    "^": _State.IGNORED_STRING,
    "_": _State.IGNORED_STRING,
}


class Parser:
    def __init__(self, handler: Handler, limit: int) -> None:
        self._handler = handler
        self._limit = limit
        self._state = _State.TEXT
        self._collected = ""
        # An OSC that an ESC has interrupted: complete if a backslash follows.
        self._osc: str | None = None

    def feed(self, text: str) -> None:
        at = 0
        while at < len(text):
            if run := _RUNS[self._state].match(text, at):
                at = run.end()
                self._run(run[0])
            else:
                self._char(text[at])
                at += 1

    def _run(self, run: str) -> None:
        if self._state is _State.TEXT:
            self._handler.on_text(run)
        elif self._state is not _State.IGNORED_STRING:
            # One over the limit is how a sequence that was too long is known.
            room = self._limit + 1 - len(self._collected)
            self._collected += run[:room]

    def _char(self, char: str) -> None:
        code = ord(char)
        if char == "\x1b":
            self._osc = self._collected if self._state is _State.OSC else None
            self._start(_State.ESCAPE)
        elif char in "\x18\x1a":  # CAN, SUB
            self._start(_State.TEXT)
        elif 0x80 <= code < 0xA0:  # C1, the same as ESC and this character less 0x40
            self._osc = self._collected if self._state is _State.OSC else None
            self._collected = ""
            self._escape(chr(code - 0x40))
        elif code < 0x20:
            self._c0(char)
        elif char == "\x7f":
            pass
        elif self._state is _State.ESCAPE:
            self._escape(char)
        else:  # only a CSI's final character is left
            self._csi(char)

    def _start(self, state: _State) -> None:
        self._state = state
        self._collected = ""

    def _c0(self, char: str) -> None:
        if self._state is _State.OSC:
            if char == "\a":
                self._handler.on_osc(self._collected)
                self._start(_State.TEXT)
        elif self._state is not _State.IGNORED_STRING:
            # Also in the middle of a sequence, which then carries on.
            self._handler.on_control(char)

    def _escape(self, final: str) -> None:
        sequence = self._collected + final
        osc, self._osc = self._osc, None
        self._start(_STRINGS.get(sequence, _State.TEXT))
        if self._state is not _State.TEXT:
            return
        if sequence == "\\":  # ST
            if osc is not None:
                self._handler.on_osc(osc)
        elif len(sequence) <= self._limit:
            self._handler.on_escape(sequence)

    def _csi(self, final: str) -> None:
        collected = self._collected
        self._start(_State.TEXT)
        if len(collected) > self._limit or not (parts := _CSI.fullmatch(collected)):
            return
        prefix, params, intermediates = parts.groups()
        self._handler.on_csi(prefix + intermediates + final, _params(params))


def _params(text: str) -> list[list[int]]:
    """Parse `38:5:1;4` to [[38, 5, 1], [4]].  A missing number is 0, as ECMA-48's default."""
    return [
        [min(int(part or 0), MAX_PARAMETER) for part in param.split(":")]
        for param in text.split(";")
    ]
