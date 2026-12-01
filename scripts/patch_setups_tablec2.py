#!/usr/bin/env python3
"""Table C status: replace the bare "New" chip with "Just added on <date>" and a plain-language tooltip. Changes only that chip."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
old = "c._new ? chipTd('New', 'b2', 'Added in the latest rebuild')"
new = ("c._new ? chipTd('Just added on ' + dTxt(c._since), 'b2', 'This stock joined the list in the latest daily update: it was not in the list "
       "the day before and now meets every condition of at least one setup. From the next update it shows “Listed since” this date.')")
assert s.count(old) == 1, "not found or already patched"
s = s.replace(old, new)
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
