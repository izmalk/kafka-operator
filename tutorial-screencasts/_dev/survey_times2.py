"""List every time-like string on screen in the demos, grouped by the step marker."""

import json
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

from paths import DEMO as D
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")
PAT = re.compile(
    r"(?<![\d.])20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?"
    r"|(?<![\d:])\d{1,2}:\d{2}:\d{2}(?![\d:])Z?"
    r"|\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) +\d+"
    r"|(?<!\d)1[67]\d{8}(?:\d{3})?(?!\d)"
    r"|\b\d+ (?:seconds?|minutes?|hours?|days?) ago\b"
)


def epoch(v):
    s = int(v) / (1000 if len(v) == 13 else 1)
    return datetime.fromtimestamp(s, timezone.utc).strftime("%m-%d %H:%M:%S")


stages = [int(a) for a in sys.argv[1:]] or range(1, 9)
for n in stages:
    lines = (D / f"stage-{n}.cast").read_text().splitlines()
    marker, buf = "(start)", ""
    groups = OrderedDict()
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
                v = m.group(0)
                kind_ = "epoch" if v.isdigit() else "time"
                g = groups.setdefault((marker, kind_), [])
                g.append((v, plain.strip()[:110]))
    print(f"== stage {n}")
    for (marker, kind_), vals in groups.items():
        first, last = vals[0], vals[-1]
        extra = f"  ({epoch(first[0])} .. {epoch(last[0])} UTC)" if kind_ == "epoch" else ""
        print(f"   [{marker[:50]}] {len(vals)}x {first[0]!r} .. {last[0]!r}{extra}")
        print(f"        e.g. {first[1]}")
