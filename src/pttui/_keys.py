"""What a terminal sends for keys and pastes, in xterm's default encoding."""

import re

_CURSOR = {"up": "A", "down": "B", "right": "C", "left": "D", "home": "H", "end": "F"}
_FUNCTION = {"f1": "P", "f2": "Q", "f3": "R", "f4": "S"}
_TILDE = {"insert": 2, "delete": 3, "pageup": 5, "pagedown": 6}
_TILDE |= {
    "f5": 15,
    "f6": 17,
    "f7": 18,
    "f8": 19,
    "f9": 20,
    "f10": 21,
    "f11": 23,
    "f12": 24,
}
_NAMED = {"tab": "\t", "escape": "\x1b", "backspace": "\x7f"}
_UNPASTEABLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def encode_key(
    key: str,
    *,
    shift: bool,
    alt: bool,
    ctrl: bool,
    application_cursor: bool,
    newline: bool,
) -> bytes:
    modifier = 1 + shift + 2 * alt + 4 * ctrl
    if letter := _CURSOR.get(key) or _FUNCTION.get(key):
        if modifier > 1:
            sequence = f"\x1b[1;{modifier}{letter}"
        elif key in _FUNCTION or application_cursor:
            sequence = f"\x1bO{letter}"
        else:
            sequence = f"\x1b[{letter}"
        return sequence.encode()
    if number := _TILDE.get(key):
        return (
            f"\x1b[{number};{modifier}~" if modifier > 1 else f"\x1b[{number}~"
        ).encode()
    if key == "tab" and shift:
        text = "\x1b[Z"
    elif key == "backspace" and ctrl:
        text = "\b"
    elif key == "enter":
        text = "\r\n" if newline else "\r"
    elif key in _NAMED:
        text = _NAMED[key]
    elif len(key) == 1:
        text = _control(key) if ctrl else key
    else:
        raise ValueError(f"no such key: {key!r}")
    return ("\x1b" + text if alt else text).encode(errors="replace")


def _control(char: str) -> str:
    if char == "?":
        return "\x7f"
    if char == " " or "@" <= char <= "~":
        return chr(ord(char) & 0x1F)
    return char  # a combination that has no code


def encode_paste(text: str, *, bracketed: bool) -> bytes:
    """Without control characters, so that pasted text can't end the paste or press keys."""
    text = text.replace("\r\n", "\r").replace("\n", "\r")
    text = _UNPASTEABLE.sub("", text)
    return (f"\x1b[200~{text}\x1b[201~" if bracketed else text).encode(errors="replace")
