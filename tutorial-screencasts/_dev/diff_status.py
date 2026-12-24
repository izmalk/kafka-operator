"""Diff the rebuilt final status against its 667 source; show it as rendered."""

import difflib
import re

import build_stage6 as b

src = "".join(d for _, d in b.SEGS["667"][1][27]["out"])
new = b.rebuild_final_status()
plain = lambda s: [re.sub(r"\x1b\[[0-9;]*m", "", l) for l in s.split("\r\n")]
print("----- diff vs 667#27 (plain text) -----")
for line in difflib.unified_diff(plain(src), plain(new), "667#27", "rebuilt", lineterm="", n=0):
    print(line[:175])
print("----- rebuilt status -----")
for line in plain(new):
    print(line[:175])
# Column alignment: every App row's Status starts at the header's Status column.
rows = plain(new)
h = next(i for i, l in enumerate(rows) if l.startswith("App "))
u = next(i for i, l in enumerate(rows) if l.startswith("Unit "))
col = rows[h].index("Status")
bad = [r for r in rows[h + 1 : u - 1] if r and not re.match(r"[a-z]+$", r[col : col + 7].strip())]
print("app rows misaligned:", bad or "none")
