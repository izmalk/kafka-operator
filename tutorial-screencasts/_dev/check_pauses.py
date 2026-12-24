"""Simulate `asciinema play -m` (2.4.0) pausing and show the screen at each pause."""

import json
import sys

import pyte

for path in sys.argv[1:]:
    lines = open(path).read().splitlines()
    header = json.loads(lines[0])
    events = [json.loads(line) for line in lines[1:]]
    assert [e[0] for e in events] == sorted(e[0] for e in events), "timestamps not monotonic"
    screen = pyte.Screen(header["width"], header["height"])
    stream = pyte.Stream(screen)
    pauses = []
    for i, (t, kind, data) in enumerate(events):
        if kind == "o":
            stream.feed(data)
        # 2.4.0 pauses on a marker only if another event follows it.
        elif kind == "m" and i + 1 < len(events):
            pauses.append((data, [r.rstrip() for r in screen.display]))
    markers = sum(1 for e in events if e[1] == "m")
    name = path.rsplit("/", 1)[-1]
    print(f"{name}: {markers} markers, {len(pauses)} pauses, {events[-1][0]:.1f} s")
    label, rows = pauses[-1]
    while rows and not rows[-1]:
        rows.pop()
    print(f"  screen at last pause [{label}]:")
    for r in rows[-6:]:
        print("    " + r[:100])
