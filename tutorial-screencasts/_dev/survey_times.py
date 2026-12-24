"""List every time-like string on screen in the demos, with the step marker it belongs to."""

import json
import re
import sys
from pathlib import Path

from paths import DEMO as D
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")
PAT = re.compile(
    r"\b\d{1,2}:\d{2}:\d{2}\b"
    r"|\b20\d{2}-\d{2}-\d{2}\b"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b \s*\d"
    r"|\b1[67]\d{8}(?:\d{3})?\b"
    r"|\b\d+ (?:seconds?|minutes?|hours?|days?) ago\b"
)

stages = [int(a) for a in sys.argv[1:]] or range(1, 9)
for n in stages:
    lines = (D / f"stage-{n}.cast").read_text().splitlines()
    marker, buf = "(start)", ""
    hits = []
    for l in lines[1:]:
        t, kind, data = json.loads(l)
        if kind == "m":
            marker = data
            continue
        buf += data
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            plain = ANSI.sub("", line).replace("\r", "")
            for m in PAT.finditer(plain):
                hits.append((marker, m.group(0), plain.strip()[:150]))
    print(f"== stage {n}: {len(hits)} hits")
    for marker, hit, line in hits:
        print(f"   [{marker[:45]}] {hit!r:24s} | {line}")
