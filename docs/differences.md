# Differences from real terminals

`task compare-terminals` shows every screen in `tests/screens.py` to xterm, VTE
(the engine of GNOME Terminal) and tmux.  This page explains each difference
that is left.  It was last run on 2026-12-26 with xterm 390, VTE 0.76 and tmux
3.4.

## Where we differ on purpose

- **Invisible characters are dropped**: joiners, bidi controls, tags,
  zero-width spaces.  They can hide or reorder text.  Real terminals keep them.
- **An emoji joined from several stays in parts**, each two cells wide, because
  the joiner is dropped.  VTE also gives the parts their own cells; tmux joins
  them.
- **Variation selectors are dropped**, because terminals disagree about whether
  the emoji form is wider.  An emoji may therefore appear in its text form.
- **A soft hyphen shows as a hyphen, and a line or paragraph separator as a
  space.**  Terminals give each of them a cell.
- **Arabic signs that enclose digits show as U+FFFD.**  xterm and tmux give
  them one cell and VTE none, so on some terminal the row would be out of line.
- **C1 controls sent as UTF-8 are obeyed**, as in VTE.  xterm and tmux don't.

## Where the terminals disagree with each other

| Case | We do as | Not as |
|---|---|---|
| Erasing after a full row | xterm: the next character replaces the last one | VTE, tmux: it wraps |
| Wide character in the last column, without autowrap | VTE: moves it one column left | xterm, tmux: leave it out |
| Combining character after the cursor has moved | VTE: joins the character to the left | xterm: joins the last one written |
| Newline mode, HPR and VPR | xterm | VTE, tmux: not supported |
| Overwriting half of a wide character | xterm, VTE: the other half becomes a space | tmux: may leave the half |

The UK character set (`ESC ( A`) is treated as ASCII.  xterm shows letters from
Latin-1 instead.

## Where the comparison itself falls short

- xterm prints `#` for U+FFFD when asked to print its screen, and its answer
  for the last screen is a mix of two.
- VTE's answer for rows with tabs counts the tabs as tabs.
- tmux's `capture-pane` returns DEC line drawing as the letters it was sent as,
  and tmux reports the cursor one column past a full row.
- tmux drops invalid UTF-8, leaves out several of the functions, and differs
  from the other two in a few more cases.  Those we don't list: where xterm and
  VTE agree, we follow them.

## Width

Widths come from `wcwidth`, except for two groups where all three terminals
agree on one cell and `wcwidth` may not: the letters that make up flags, and
the spacing vowel signs of Indic scripts.
