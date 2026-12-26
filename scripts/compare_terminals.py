#!/usr/bin/env python3
"""Show tests/screens.py to real terminals and report where they differ from it.

usage: compare_terminals.py [xterm] [tmux] [vte]      (default: all three)

Needs the terminals, and Xvfb for xterm and VTE.  VTE also needs its Python
bindings (Debian: gir1.2-vte-2.91), which belong to the system's Python: set
VTE_PYTHON if that is not /usr/bin/python3.  docs/differences.md lists the
differences we know of.

It runs itself again inside each terminal.  That copy shows one screen at a
time, asks where the cursor is, which also tells it that the terminal has
caught up, and takes a picture of the text.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import termios
import time
import tty
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve()
ROWS, COLUMNS = 5, 10
# Our own table would hide a mistake in it, so this is terminfo's acsc string.
GRAPHICS = str.maketrans("lqkxmjtnuvw", "┌─┐│└┘├┼┤┴┬")
REPORT = re.compile(rb"\x1b\[(\d+);(\d+)R")


# Inside the terminal


def show_all(kind: str, work: Path) -> None:
    results = {}
    old = termios.tcgetattr(0)
    tty.setraw(0)
    try:
        for name, data in json.loads((work / "screens.json").read_text()).items():
            # CAN ends whatever the last one left open.  A full reset doesn't clear
            # the alternate screen.
            clear = b"\x18\x1bc\x1b[?47h\x1b[2J\x1b[?47l\x1bc"
            os.write(1, clear + data.encode("latin-1") + b"\x18\x1b[6n")
            seen = b""
            while not (report := REPORT.search(seen)):
                seen += os.read(0, 100)
            cursor = [int(n) - 1 for n in report.groups()]
            rows = PICTURE[kind](work, cursor[0])
            results[name] = [
                [unicodedata.normalize("NFD", row.rstrip(" ")) for row in rows],
                cursor,
            ]
    finally:
        termios.tcsetattr(0, termios.TCSANOW, old)
        (work / "results.json").write_text(json.dumps(results))


def wait_for(path: Path, rows: int = 0) -> str:
    end = time.monotonic() + 5
    while time.monotonic() < end:
        if (
            path.exists()
            and (text := path.read_text(errors="replace")).count("\n") >= rows
        ):
            path.unlink()
            return text
        time.sleep(0.005)
    raise TimeoutError(path)


def picture_tmux(_work: Path, _y: int) -> list[str]:
    out = subprocess.run(
        ["tmux", "capture-pane", "-p", "-N"], capture_output=True, check=True
    )
    return out.stdout.decode().split("\n")[:ROWS]


def picture_xterm(work: Path, _y: int) -> list[str]:
    # Media Copy: print the screen, all of it and not only the scrolling region.
    os.write(1, b"\x1b[?19h\x1b[i")
    text = wait_for(work / "picture", ROWS)
    # Line drawing is printed in the character set it came in.
    text = re.sub(
        r"\x1b\(0(.*?)\x1b\(B", lambda m: m[1].translate(GRAPHICS), text, flags=re.S
    )
    text = re.sub(r"\x1b\[[0-9;]*m|\x1b[()*+].|\x1b#.|[\x0e\x0f]", "", text)
    return re.split(r"\r*\n", text)[:ROWS]


def picture_vte(work: Path, y: int) -> list[str]:
    (work / "wanted.new").write_text(str(y))
    (work / "wanted.new").rename(work / "wanted")
    rows = json.loads(wait_for(work / "picture"))
    return rows


PICTURE = {"tmux": picture_tmux, "xterm": picture_xterm, "vte": picture_vte}


# The VTE window


def vte_window(work: Path) -> None:
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Vte", "2.91")
    from gi.repository import GLib, Gtk, Vte

    window, terminal = Gtk.Window(), Vte.Terminal()
    terminal.set_size(COLUMNS, ROWS)
    terminal.set_scrollback_lines(0)
    window.add(terminal)
    terminal.connect("child-exited", lambda *_: Gtk.main_quit())
    argv = [sys.executable, str(HERE), "--show", "vte", str(work)]
    flags = GLib.SpawnFlags.DEFAULT
    terminal.spawn_async(
        Vte.PtyFlags.DEFAULT, None, argv, None, flags, None, None, -1, None, None
    )

    def poll() -> bool:
        if (work / "wanted").exists():
            y = int((work / "wanted").read_text())
            (work / "wanted").unlink()
            # VTE counts rows from the first it ever showed, so find our row 0.
            top = terminal.get_cursor_position().row - y
            rows = []
            for y in range(top, top + ROWS):
                got = terminal.get_text_range_format(Vte.Format.TEXT, y, 0, y, COLUMNS)
                # It remembers tabs as tabs.
                rows.append((got[0] or "").rstrip("\n").expandtabs(8))
            (work / "picture.new").write_text(json.dumps(rows))
            (work / "picture.new").rename(work / "picture")
        return True

    GLib.timeout_add(2, poll)
    window.show_all()
    Gtk.main()


# Outside


def command(kind: str, work: Path) -> list[str]:
    show = [sys.executable, str(HERE), "--show", kind, str(work)]
    size = ["-x", str(COLUMNS), "-y", str(ROWS)]
    match kind:
        case "tmux":
            conf = work / "tmux.conf"
            conf.write_text("set -g status off\n")
            tmux = ["tmux", "-u", "-S", str(work / "socket"), "-f", str(conf)]
            return [
                "script",
                "-qec",
                " ".join([*tmux, "new-session", *size, *show]),
                "/dev/null",
            ]
        case "xterm":
            printer = work / "printer"
            printer.write_text(
                f"#!/bin/sh\ncat >{work}/part && mv {work}/part {work}/picture\n"
            )
            printer.chmod(0o755)
            options = {
                "printerCommand": printer,
                "printerAutoClose": "true",
                "printAttributes": 1,
                "allowWindowOps": "false",
                "saveLines": 0,
            }
            xrm = [a for k, v in options.items() for a in ("-xrm", f"XTerm*{k}: {v}")]
            size = ["-geometry", f"{COLUMNS}x{ROWS}"]
            return ["xvfb-run", "-a", "xterm", "-u8", *size, *xrm, "-e", *show]
        case "vte":
            python = os.environ.get("VTE_PYTHON", "/usr/bin/python3")
            return ["xvfb-run", "-a", python, str(HERE), "--vte-window", str(work)]
    raise SystemExit(f"unknown terminal: {kind}")


def ask(kind: str, screens: dict[str, str]) -> dict[str, list]:
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        (work / "screens.json").write_text(json.dumps(screens))
        env = os.environ | {"LC_ALL": "C.UTF-8", "TERM": "xterm-256color"}
        env.pop("TMUX", None)
        stty = f"stty rows {ROWS} cols {COLUMNS}; " if kind == "tmux" else ""
        argv = command(kind, work)
        if stty:
            argv[2] = stty + argv[2]
        run = subprocess.run(
            argv,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            check=False,
        )
        if not (work / "results.json").exists():
            raise SystemExit(f"{kind} gave no results: {run.stderr.decode()[-2000:]}")
        return json.loads((work / "results.json").read_text())


def main() -> None:
    sys.path.insert(0, str(HERE.parent.parent))
    from tests.screens import SCREENS

    kinds = sys.argv[1:] or ["xterm", "tmux", "vte"]
    screens = {s.name: s.data.decode("latin-1") for s in SCREENS}
    for kind in kinds:
        if not shutil.which(kind) and kind != "vte":
            print(f"{kind}: not installed")
            continue
        got, same = ask(kind, screens), 0
        for s in SCREENS:
            rows = [unicodedata.normalize("NFD", row) for row in s.want]
            want = [rows + [""] * (ROWS - len(rows)), list(s.cursor)]
            if s.name not in got:
                print(f"{kind}: {s.name}: no answer")
            elif got[s.name] == want:
                same += 1
            else:
                print(f"{kind}: {s.name}: {got[s.name]}, not {want}")
        print(f"{kind}: {same} of {len(SCREENS)} the same")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["--show", kind, work]:
            show_all(kind, Path(work))
        case ["--vte-window", work]:
            vte_window(Path(work))
        case _:
            main()
