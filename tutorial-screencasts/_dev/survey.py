"""Survey the demo casts: unit -> IP per stage, and every date/time shown on screen."""

import json
import re
from collections import defaultdict
from pathlib import Path

from paths import DEMO as D
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")

UNIT_ROW = re.compile(r"^([a-z0-9-]+/\d+)\*?\s+\S+\s+\S+\s+(\d+)\s+(10\.6\.78\.\d+)")
MACHINE_ROW = re.compile(r"^(\d+)\s+(started|pending|down)\s+(10\.6\.78\.\d+)\s+(\S+)")
TIME_PATTERNS = [
    ("juju-ts", re.compile(r"unsupported\s+(\d{2}:\d{2}:\d{2}Z)")),
    ("iso", re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?")),
    ("date", re.compile(r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) +\d+ [\d:]+ (?:\w+ )?\d{4}")),
    ("logtime", re.compile(r"^unit-[a-z0-9-]+: (\d{2}:\d{2}:\d{2})")),
    ("since", re.compile(r"[Ss]ince [^\n]{0,40}")),
]


def text_of(path):
    lines = path.read_text().splitlines()
    return "".join(json.loads(l)[2] for l in lines[1:] if json.loads(l)[1] == "o")


def main():
    unit_ips = defaultdict(lambda: defaultdict(set))
    machine_ips = defaultdict(lambda: defaultdict(set))
    all_ips = defaultdict(set)
    for n in range(1, 9):
        raw = text_of(D / f"stage-{n}.cast")
        plain = ANSI.sub("", raw).replace("\r\n", "\n").replace("\r", "\n")
        for ip in set(re.findall(r"10\.\d+\.\d+\.\d+", plain)):
            all_ips[ip].add(n)
        times = defaultdict(list)
        for line in plain.split("\n"):
            m = UNIT_ROW.match(line)
            if m:
                unit_ips[m.group(1)][m.group(3)].add(n)
            m = MACHINE_ROW.match(line)
            if m:
                machine_ips[m.group(1)][m.group(3)].add(n)
            for name, pat in TIME_PATTERNS:
                for t in pat.findall(line):
                    times[name].append(t if isinstance(t, str) else t[0])
        print(f"== stage {n}")
        for name, vals in times.items():
            uniq = list(dict.fromkeys(vals))
            print(f"   {name:8s} {len(vals):3d}x  {uniq[:12]}{' …' if len(uniq) > 12 else ''}")

    print("\n== units with more than one IP")
    for unit, ips in sorted(unit_ips.items()):
        if len(ips) > 1:
            print(f"   {unit}: {dict((ip, sorted(s)) for ip, s in ips.items())}")
    print("== machines with more than one IP")
    for mach, ips in sorted(machine_ips.items(), key=lambda kv: int(kv[0])):
        if len(ips) > 1:
            print(f"   {mach}: {dict((ip, sorted(s)) for ip, s in ips.items())}")
    print("== unit -> IP (all stages)")
    for unit, ips in sorted(unit_ips.items()):
        print(f"   {unit:36s} {', '.join(f'{ip} {sorted(s)}' for ip, s in ips.items())}")
    print("== all 10.x addresses on screen")
    for ip, s in sorted(all_ips.items()):
        print(f"   {ip:16s} {sorted(s)}")


if __name__ == "__main__":
    main()
