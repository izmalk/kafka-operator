"""Check a demo cast: timestamps, markers, and the rendered transcript."""

import json
import sys

import pyte

path = sys.argv[1]
lines = open(path).read().splitlines()
header = json.loads(lines[0])
events = [json.loads(line) for line in lines[1:]]
times = [e[0] for e in events]
assert times == sorted(times), "timestamps not monotonic"
markers = [e for e in events if e[1] == "m"]
screen = pyte.Screen(header["width"], 4000)
stream = pyte.Stream(screen)
for t, kind, data in events:
    if kind == "o":
        stream.feed(data)
rows = [r.rstrip() for r in screen.display]
while rows and not rows[-1]:
    rows.pop()
print(f"{path}: {len(events)} events, {times[-1]:.1f} s, {len(markers)} markers, {len(rows)} rows")
gaps = [m2[0] - m1[0] for m1, m2 in zip(markers, markers[1:])] + [times[-1] - markers[-1][0]]
print("step durations:", [round(g, 1) for g in gaps])
with open(path + ".txt", "w") as f:
    f.write("\n".join(rows) + "\n")
