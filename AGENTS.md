# AGENTS.md

`pttui` turns the output of an untrusted program into the screen a terminal
would show.  Python 3.12+, src layout (`src/pttui/`), managed by `uv`.

## Done means

All of these pass, always through `uv run` (`task check` runs them):

```sh
uv sync   # once per environment
uv run ruff check
uv run ruff format --check
uv run ty check
uv run coverage run -m pytest && uv run coverage report    # under 100% fails
```

A change to what a control function or a character does is also compared with
real terminals: `task compare-terminals`.

## Rules that must hold

1. **No input raises, and everything is bounded.**  A program can choose every
   octet.  Whatever it can grow has a limit in `Limits`, and the work for one
   octet never depends on the size of the screen times the size of a parameter.
   `tests/hostile.py` holds the known attacks: add yours.
2. **Never read or copy `pyte`.**  It is LGPL and this is not.  The same goes
   for any other emulator's source.  Work from ECMA-48, the DEC manuals and
   xterm's control sequence document, and watch what real terminals do.
3. **No control or format character reaches a cell or the title.**
4. **The engine does no I/O**, starts no threads and imports nothing but the
   standard library and `wcwidth`.  The screen that will join it later is to be
   an optional extra, and the engine must not import that.
5. **Unknown and malformed sequences are ignored whole**, without showing any
   part of them.
6. **How the input is split makes no difference.**
7. **Replies have fixed forms.**  Never echo anything the program sent.
8. **Never change the version or create a tag**, and never skip hooks or
   signing.

## Where things are

| File | Holds |
|---|---|
| `_parser.py` | octets already decoded, split into text and control functions |
| `_terminal.py` | what each control function does; the public class |
| `_grid.py` | the cells, and moving them cheaply |
| `_width.py` | how many cells a character takes, and which are dropped |
| `_style.py`, `_keys.py` | SGR; keys and pastes |
| `tests/screens.py` | output and the screen it should give, also shown to real terminals |

## Conventions

- Work on a feature branch.  Commit subjects are
  [Conventional Commits](https://www.conventionalcommits.org/), and the release
  version is computed from them.  Messages are for people: explain why.
- Say "octets" or "characters", never "bytes".
- Count rows and columns from 0, except in the sequences themselves.
- Comments say why, not what.
- This repository uses SHA-256 object IDs, so `actions/checkout` must be v7 or
  newer, and some tools can't read it yet.
