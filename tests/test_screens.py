import pytest

from pttui import Terminal

from .screens import COLUMNS, ROWS, SCREENS, Screen


@pytest.mark.parametrize("screen", SCREENS, ids=lambda s: s.name)
def test_screen(screen: Screen) -> None:
    terminal = Terminal(ROWS, COLUMNS)
    terminal.feed(screen.data)
    rows = [terminal.text(y).rstrip(" ") for y in range(ROWS)]
    assert rows == screen.want + [""] * (ROWS - len(screen.want))
    assert terminal.cursor[:2] == screen.cursor
