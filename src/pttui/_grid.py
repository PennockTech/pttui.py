"""The cells of one screen.

Clearing and scrolling are the cheapest things to ask of a terminal, a few
octets each, so they must not cost a visit to every cell.  Blank rows are
therefore one shared line, copied when something is first written to it.
"""

from ._style import PLAIN, Style


class Line:
    """One row.  A wide character is followed by a cell with no text."""

    __slots__ = ("text", "styles", "shared")

    def __init__(
        self, text: list[str], styles: list[Style], shared: bool = False
    ) -> None:
        self.text = text
        self.styles = styles
        self.shared = shared

    def mend(self, x: int) -> None:
        """Blank the wide character that a cut just before column x would split."""
        if 0 < x < len(self.text) and not self.text[x]:
            self.text[x - 1] = self.text[x] = " "


class Grid:
    def __init__(self, rows: int, columns: int) -> None:
        self.columns = columns
        self._uniform: tuple[str, Style, Line] | None = None
        self.lines = [self._line(" ", PLAIN)] * rows

    def _line(self, char: str, style: Style) -> Line:
        """A shared line of one repeated character."""
        if self._uniform and self._uniform[:2] == (char, style):
            return self._uniform[2]
        line = Line([char] * self.columns, [style] * self.columns, shared=True)
        self._uniform = (char, style, line)
        return line

    def _own(self, y: int) -> Line:
        line = self.lines[y]
        if line.shared:
            line = self.lines[y] = Line(line.text.copy(), line.styles.copy())
        return line

    # Whole rows, from top up to but not including bottom

    def fill(self, top: int, bottom: int, style: Style, char: str = " ") -> None:
        self.lines[top:bottom] = [self._line(char, style)] * (bottom - top)

    def scroll_up(self, top: int, bottom: int, count: int, style: Style) -> None:
        count = min(count, bottom - top)
        self.lines[top:bottom] = (
            self.lines[top + count : bottom] + [self._line(" ", style)] * count
        )

    def scroll_down(self, top: int, bottom: int, count: int, style: Style) -> None:
        count = min(count, bottom - top)
        self.lines[top:bottom] = [self._line(" ", style)] * count + self.lines[
            top : bottom - count
        ]

    # Parts of a row, which the caller keeps inside it

    def put(self, y: int, x: int, text: str, style: Style, width: int = 1) -> None:
        """Write characters that each take `width` cells."""
        line, count = self._own(y), len(text) * width
        line.mend(x)
        line.mend(x + count)
        if width == 2:
            cells = [""] * count
            cells[::2] = text
            line.text[x : x + count] = cells
        else:
            line.text[x : x + count] = text
        line.styles[x : x + count] = [style] * count

    def combine(self, y: int, x: int, char: str, limit: int) -> None:
        """Join a combining character to the one at column x."""
        line = self._own(y)
        if not line.text[x]:
            x -= 1
        if len(line.text[x]) < limit:
            line.text[x] += char

    def insert(self, y: int, x: int, count: int, style: Style) -> None:
        line, count = self._own(y), min(count, self.columns - x)
        keep = self.columns - count
        line.mend(x)
        line.mend(keep)
        line.text[x:] = [" "] * count + line.text[x:keep]
        line.styles[x:] = [style] * count + line.styles[x:keep]

    def delete(self, y: int, x: int, count: int, style: Style) -> None:
        line, count = self._own(y), min(count, self.columns - x)
        line.mend(x)
        line.mend(x + count)
        line.text[x:] = line.text[x + count :] + [" "] * count
        line.styles[x:] = line.styles[x + count :] + [style] * count

    # Size

    def resize(self, rows: int, columns: int, cursor_y: int) -> int:
        """Change the size, without rewrapping.  Returns how many rows left at the top.

        Rows below the cursor go first, then rows from the top, so that the
        cursor's own row always stays.
        """
        gone = max(0, cursor_y + 1 - rows)
        self.lines = self.lines[gone : gone + rows]
        if columns != self.columns:
            self.columns, self._uniform = columns, None
            for y in range(len(self.lines)):
                line = self._own(y)
                line.mend(columns)
                more = max(0, columns - len(line.text))
                line.text = line.text[:columns] + [" "] * more
                line.styles = line.styles[:columns] + [PLAIN] * more
        self.lines += [self._line(" ", PLAIN)] * (rows - len(self.lines))
        return gone
