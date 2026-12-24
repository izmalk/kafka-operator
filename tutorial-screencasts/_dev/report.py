"""Print every segment of a cast with its full rendered output."""

import sys

from castlib import render, segments

header, segs = segments(sys.argv[1])
for s in segs:
    out = "".join(d for _, d in s["out"])
    dur = (s["t_next"] - s["t_enter"]) if s["t_enter"] else 0
    flags = [s["kind"]]
    if "\x08\x1b[K" in s["input_raw"] or "\x1b[1P" in s["input_raw"]:
        flags.append("EDITED")
    if "^C" in s["input_raw"] + out:
        flags.append("^C")
    print(f"=== #{s['n']} t={s['t_prompt']:.1f} [{s['title']}] dur={dur:.1f}s {' '.join(flags)}")
    print("$ " + s["cmd"].replace("\n", "\n  "))
    rows, _ = render(out, header["width"], 2000)
    for r in rows:
        print("  | " + r)
