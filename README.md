# pttui

[![PyPI](https://img.shields.io/pypi/v/pttui)](https://pypi.org/project/pttui/)
[![CI](https://github.com/PennockTech/pttui.py/actions/workflows/ci.yaml/badge.svg)](https://github.com/PennockTech/pttui.py/actions/workflows/ci.yaml)

A terminal without a window.  The output of a program goes in, and the
screen that a terminal would show comes out, as a grid of cells.  It is for
programs that show another program's output inside their own, such as a tab or
a pane.

- **The program is not trusted.**  No output raises an exception, uses more
  than a bounded amount of memory, or makes the terminal stall.  Nothing in a
  cell or the title can control the terminal you draw them on.
- **No I/O.**  You own the pseudo-terminal, the threads and the drawing.
- **Typed, pure Python**, with one dependency, `wcwidth`.

This is an early version, and the interface may still change.  The plan is for
the split-screen interface of
[mcp-test-driver](https://github.com/PennockTech/mcp-test-driver) to move here
too, as an optional extra.

## Use

```python
from pttui import Terminal

terminal = Terminal(rows=24, columns=80)
terminal.feed(b"\x1b[1;32mhello\x1b[0m \xe4\xb8\x96")

terminal.text(0).rstrip()  # 'hello 世'
terminal.row(0)[0]  # Cell(text='h', style=Style(fg=2, bg=None, bold=True, ...))
terminal.cursor  # Cursor(row=0, column=8, visible=True)
terminal.modes.alternate_screen, terminal.title

terminal.encode_key("up", ctrl=True)  # the octets to send for a key
terminal.encode_paste("some text")  # and for a paste
terminal.take_replies()  # answers to the program's queries: send these too
terminal.resize(rows=40, columns=120)  # tell the pseudo-terminal as well
```

To keep a flood of output from freezing your interface, give `feed` a budget.
It returns how many octets are still waiting:

```python
left = terminal.feed(os.read(fd, 65536), budget=4096)
while left:
    ...  # draw, handle keys
    left = terminal.feed(b"", budget=4096)
```

Don't read more from the program until `left` is 0.  The program then waits,
as it would for a slow terminal.

A row has exactly one `Cell` for each column.  A wide character is in the
first of its two cells, and the second has no text.  Take positions from the
cells rather than measuring the text: width functions disagree about a few
characters.

## What it supports

What programs commonly send to `xterm-256color`: cursor movement, erasing,
inserting and deleting, scrolling margins, tabs, colours and styles, the
alternate screen, DEC line drawing, titles, and wide and combining characters.
[docs/differences.md](docs/differences.md) lists where it differs from real
terminals.  Not yet supported: the mouse, scrollback, hyperlinks, left and
right margins, and rewrapping on a resize.

## Develop

[AGENTS.md](AGENTS.md) has the rules and [docs/releasing.md](docs/releasing.md)
the release steps.  `task check` runs everything a change must pass.
