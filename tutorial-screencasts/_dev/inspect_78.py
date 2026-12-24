"""Inspect raw details of the tut-7/tut-8 segments used for stages 7 and 8."""

import json
import re

from castlib import segments

from paths import RAW1

BASE = str(RAW1)
_, s7 = segments(f"{BASE}/tut-7.cast")
_, s8 = segments(f"{BASE}/tut-8.cast")


def out(seg):
    return "".join(d for _, d in seg["out"])


def show(name, seg, head=400, tail=300):
    raw = out(seg)
    print(f"--- {name} kind={seg['kind']} input={seg['input_raw'][:160]!r}")
    print(f"    out {len(raw)} chars, {len(seg['out'])} events, t_enter={seg['t_enter']}, t_next={seg['t_next']}")
    print("    head:", repr(raw[:head]))
    if len(raw) > head:
        print("    tail:", repr(raw[-tail:]))


# Partitions on broker 103 in #25, and the hosts/rack IPs in the rebalance outputs.
p25 = re.findall(r'"partition": "([^"]+)"', out(s7[25]))
print("tut-7 #25 partitions on broker 103:", len(p25), p25[:3], "...")
for n in (22, 27, 28):
    raw = out(s7[n])
    print(f"tut-7 #{n}: IPs {sorted(set(re.findall(r'10[.-]60[.-]185[.-]\d+', raw)))}")
    print(f"    ^[[A count: {raw.count('^[[A')}, ESC count: {raw.count(chr(27))}")
    print("    summary:", re.findall(r"(numreplicamovements|ondemandbalancednessscore\w+|status): (\S+)", raw))

for n in (6, 8, 25, 27, 28):
    show(f"tut-7 #{n}", s7[n])
for n in (1, 3, 4, 5, 6, 8):
    show(f"tut-8 #{n}", s8[n], head=700, tail=200)

# Raw events of destroy-model and destroy-controller (progress dots, prompt, typed answer).
L = open(f"{BASE}/tut-8.cast").read().splitlines()
ev = [json.loads(line) for line in L[1:]]
for i, (t, k, d) in enumerate(ev):
    if s8[1]["t_enter"] - 0.01 <= t <= s8[5]["t_prompt"] + 0.01:
        print(f"ev{i:4d} {t:8.3f} {d[:150]!r}")
