"""Print the 170x31 player screen at chosen pause markers (label prefixes)."""

import json
import sys

import pyte

path, wanted = sys.argv[1], sys.argv[2:]
lines = open(path).read().splitlines()
header = json.loads(lines[0])
screen = pyte.Screen(header["width"], header["height"])
stream = pyte.Stream(screen)
for line in lines[1:]:
    t, kind, data = json.loads(line)
    if kind == "o":
        stream.feed(data)
    elif any(data.startswith(w) for w in wanted):
        print(f"===== screen at marker [{data}] =====")
        for row in screen.display:
            print("|" + row.rstrip()[:150])
