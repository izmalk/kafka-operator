"""Show raw lines of the 667 and tut-6 status outputs that a rebuilt final status needs."""

import re

from castlib import segments

from paths import RAW1, RAW2

s667 = segments(f"{RAW2}/667.cast")[1]
stut = segments(f"{RAW1}/tut-6.cast")[1]

for name, seg in (("667#27", s667[27]), ("tut6#27", stut[27])):
    raw = "".join(d for _, d in seg["out"])
    print(f"===== {name}: {len(raw)} chars, {raw.count(chr(13) + chr(10))} CRLF")
    for line in raw.split("\r\n"):
        plain = re.sub(r"\x1b\[[0-9;]*m", "", line)
        if re.match(r"(Model|tutorial|App |Unit |Machine |opensearch|postgresql-connect|kafka-connect |1[234] )", plain):
            print(repr(line))

# Every 10.6.78.x address seen in any stage recording.
seen = set()
for n in ("111", "222", "333", "444", "555", "667"):
    seen |= set(re.findall(r"10\.6\.78\.(\d+)", open(f"{RAW2}/{n}.cast").read()))
print("used last octets:", sorted(map(int, seen)))
