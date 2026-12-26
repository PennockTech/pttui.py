import pytest

from pttui import Terminal


@pytest.mark.parametrize(
    ("key", "modifiers", "octets"),
    [
        ("a", "", b"a"),
        ("é", "", b"\xc3\xa9"),
        ("a", "alt", b"\x1ba"),
        ("a", "ctrl", b"\x01"),
        ("A", "ctrl shift", b"\x01"),
        ("a", "ctrl alt", b"\x1b\x01"),
        ("[", "ctrl", b"\x1b"),
        (" ", "ctrl", b"\0"),
        ("?", "ctrl", b"\x7f"),
        ("1", "ctrl", b"1"),
        ("é", "ctrl", b"\xc3\xa9"),
        ("\udc80", "", b"?"),
        ("enter", "", b"\r"),
        ("tab", "", b"\t"),
        ("tab", "shift", b"\x1b[Z"),
        ("escape", "", b"\x1b"),
        ("backspace", "", b"\x7f"),
        ("backspace", "ctrl", b"\b"),
        ("backspace", "alt", b"\x1b\x7f"),
        ("up", "", b"\x1b[A"),
        ("end", "", b"\x1b[F"),
        ("left", "ctrl", b"\x1b[1;5D"),
        ("right", "shift alt", b"\x1b[1;4C"),
        ("f1", "", b"\x1bOP"),
        ("f4", "shift", b"\x1b[1;2S"),
        ("f5", "", b"\x1b[15~"),
        ("f12", "ctrl", b"\x1b[24;5~"),
        ("delete", "", b"\x1b[3~"),
        ("pageup", "alt", b"\x1b[5;3~"),
    ],
)
def test_key(key: str, modifiers: str, octets: bytes) -> None:
    on = modifiers.split()
    got = Terminal().encode_key(
        key, shift="shift" in on, alt="alt" in on, ctrl="ctrl" in on
    )
    assert got == octets


def test_keys_follow_the_modes() -> None:
    terminal = Terminal()
    terminal.feed(b"\x1b[?1h\x1b[20h")
    assert terminal.encode_key("up") == b"\x1bOA"
    assert terminal.encode_key("up", ctrl=True) == b"\x1b[1;5A"
    assert terminal.encode_key("enter") == b"\r\n"


@pytest.mark.parametrize("key", ["", "hyper", "ab"])
def test_unknown_key(key: str) -> None:
    with pytest.raises(ValueError, match="no such key"):
        Terminal().encode_key(key)


def test_paste() -> None:
    terminal = Terminal()
    assert terminal.encode_paste("a\tb\nc\r\nd\re é") == b"a\tb\rc\rd\re \xc3\xa9"
    terminal.feed(b"\x1b[?2004h")
    assert terminal.encode_paste("ab") == b"\x1b[200~ab\x1b[201~"


def test_paste_cannot_end_itself() -> None:
    terminal = Terminal()
    terminal.feed(b"\x1b[?2004h")
    got = terminal.encode_paste("a\x1b[201~\x03rm\u009b201~\udc80")
    assert got == b"\x1b[200~a[201~rm201~?\x1b[201~"
