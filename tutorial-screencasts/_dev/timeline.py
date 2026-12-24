"""Compare cast time with wall-clock anchors (juju status timestamps) in the raw recordings."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from castlib import segments

from paths import RAW2 as REC
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07")
TS = re.compile(r"unsupported\s+(\d{2}):(\d{2}):(\d{2})Z")
ISO = re.compile(r"(20\d{2})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})")


def fmt(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%m-%d %H:%M:%S")


for name in ("111", "222", "333", "444", "555", "667", "777", "888"):
    path = REC / f"{name}.cast"
    header, segs = segments(path)
    start = header.get("timestamp")
    last = json.loads(path.read_text().splitlines()[-1])[0]
    print(f"== {name}.cast start {fmt(start)} UTC, cast length {last:.0f} s "
          f"(-> {fmt(start + last)}), idle_limit {header.get('idle_time_limit')}")
    for s in segs:
        if s["kind"] != "enter":
            continue
        out = ANSI.sub("", "".join(d for _, d in s["out"]))
        cmd = s["cmd"].split("\n")[0][:60]
        predicted = start + s["t_enter"]
        anchors = []
        m = TS.search(out)
        if m:
            day = datetime.fromtimestamp(predicted, timezone.utc)
            real = day.replace(hour=int(m[1]), minute=int(m[2]), second=int(m[3])).timestamp()
            anchors.append(f"status {m[1]}:{m[2]}:{m[3]} (wall-cast {real - predicted:+.0f} s)")
        m = ISO.search(out)
        if m and "show-secret" not in cmd:
            real = datetime(*map(int, m.groups()), tzinfo=timezone.utc).timestamp()
            anchors.append(f"log {m[4]}:{m[5]}:{m[6]} (wall-cast {real - predicted:+.0f} s)")
        print(f"   #{s['n']:<3d} t={s['t_enter']:8.1f} ~{fmt(predicted)}  {cmd:60s} {'; '.join(anchors)}")
