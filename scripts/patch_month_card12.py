#!/usr/bin/env python3
"""Signal card (8 Dec 2026): the long explanation under the three boxes is folded into a collapsible section ("How this forecast is made
and checked"), closed by default. It keeps its open or closed state while the card redraws (the live prices redraw it every minute).
Running it again changes nothing.
"""
import sys

PATH = "index.html"

EDITS = [
    ("""    const note = document.createElement('p'); note.className = 'hs-note'; note.textContent = parts.join(' ');
    box.replaceChildren(grid, note); box.hidden = false;
""",
     """    const note = document.createElement('p'); note.className = 'hs-note'; note.textContent = parts.join(' ');
    // the explanation, folded away until opened; it stays open (closed) when the card redraws
    const how = document.createElement('details'); how.className = 'scr-how fc-how'; how.open = !!MFC.howOpen;
    const hs = document.createElement('summary'); hs.textContent = 'How this forecast is made and checked';
    how.append(hs, note);
    how.addEventListener('toggle', () => { MFC.howOpen = how.open; });
    box.replaceChildren(grid, how); box.hidden = false;
"""),
    ("""  .mix-fc .fc-two { gap: 6px; align-content: start; }
""",
     """  .mix-fc .fc-two { gap: 6px; align-content: start; }
  .mix-fc .fc-how { margin-top: 10px; }
  .mix-fc .fc-how summary { color: var(--color-fg-muted); }
  .mix-fc .fc-how .hs-note { margin-top: 6px; }
"""),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new in EDITS:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit("month card 12: expected one %r, found %d" % (old[:90], s.count(old)))
        s = s.replace(old, new)
    open(PATH, "w", encoding="utf-8").write(s)
    print("month card: explanation in a collapsible section")


if __name__ == "__main__":
    main()
