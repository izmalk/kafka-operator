"""Make the eight demo casts look like one continuous run on 4 Dec 2026.

Reads the builder outputs from built/ and writes the final casts to the demo folder.

- Times: every stage keeps its own recorded timing (all recordings are real time, so
  the waits between commands are real). Only the breaks between stages are removed:
  each stage starts GAP after the previous one ends. Stages 7 and 8 (recorded on
  24 Dec) move to 4 Dec. Every date/time shown on screen is shifted with its stage:
  juju status timestamps, ISO timestamps, test-app log lines, epoch timestamps in
  Kafka messages and OpenSearch documents, and the login banner.
- Stage 6's verification part comes from the November deployment (tut-6) and has no
  4 Dec times: it is timed from the reconstructed final status on, with each step
  taking its recorded duration plus THINK. The OpenSearch documents' `created_at`
  values become the times of the two INSERTs in this timeline.
- Stage 6: the replayed second `juju ssh postgresql/leader` gets the `Last login:`
  line a real second login prints (same format as tut-6's second login), and the
  two `juju run` actions not from 667 get the next operation/task numbers.
- Stage 7: opensearch/0 and self-signed-certificates/0 swapped addresses after the
  VM restart on 24 Dec; their 4 Dec addresses are restored.
- Leaders: every snapshot needs a stopped VM, so Juju re-elected leaders between
  stages. An uninterrupted run keeps the leaders first elected in stage 2 (kafka/0,
  kraft/2), so the `*` mark stays on them, and `juju ssh kafka/leader` closes the
  connection to kafka/0's address.
"""

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import build_demo
import build_live
import build_stage6
from castlib import segments

from paths import BUILT, DEMO, RAW1, RAW2
GAP = 60  # s between the end of one stage and the first command of the next
THINK = 15  # s between steps of stage 6's verification part
MAX_STEP = 60  # cap on a tut-6 step's recorded duration
UTC = timezone.utc
CREATED_AT_5 = 1795467005049  # tut-6: the 5 rows from populate.sql
CREATED_AT_6 = 1795473289425  # tut-6: the row inserted in "Verify data transfer"
BRIDGE = "10.6.78.1"  # lxdbr0 address of the 4 Dec deployment (Juju ssh source)
SWAP_7 = {"10.6.78.33": "10.6.78.34", "10.6.78.34": "10.6.78.33"}
LEADERS = {"kafka": "0", "kraft": "2"}  # first elected (stage 2, 222#3/#6)
KAFKA_LEADER_IP = "10.6.78.103"  # kafka/0
UNIT_ROW = re.compile(r"(?<=\n)(kafka|kraft)/(\d)([* ])")


def fix_leaders(text):
    """Put the juju status leader mark on LEADERS only (same text length)."""
    moved = []

    def sub(m):
        app, num, mark = m.groups()
        new = "*" if LEADERS[app] == num else " "
        if new != mark:
            moved.append(f"{app}/{num}{'+' if new == '*' else '-'}")
        return f"{app}/{num}{new}"

    return UNIT_ROW.sub(sub, text), moved


def dt(epoch):
    return datetime.fromtimestamp(epoch, UTC)


class Rec:
    """A raw recording: segment wall-clock times (cast time + header timestamp)."""

    def __init__(self, path):
        self.header, self.segs = segments(path)
        self.t0 = self.header["timestamp"]

    def enter(self, i):
        return self.t0 + self.segs[i]["t_enter"]

    def end(self, i):
        return self.t0 + self.segs[i]["t_next"]

    def out_time(self, i, text):
        for t, d in self.segs[i]["out"]:
            if text in d:
                return self.t0 + t
        raise KeyError(text)


R = {k: Rec(RAW2 / f"{k}.cast") for k in ("111", "222", "333", "444", "555", "667", "777", "888")}
R["tut6"] = Rec(RAW1 / "tut-6.cast")


def plan_steps(key):
    return [idx for idx, _, _ in build_demo.PLANS[key]["steps"]]


# ---- timeline ------------------------------------------------------------------
def timeline():
    """Per stage: (real start, real end, offset s); plus stage 6 tail times."""
    stages, prev_end = {}, None
    for n, key in enumerate(("111", "222", "333", "444", "555"), 1):
        steps = plan_steps(key)
        start, end = R[key].enter(steps[0]), R[key].end(steps[-1])
        offset = 0 if prev_end is None else round(prev_end + GAP - start)
        stages[n] = dict(src=key, start=start, end=end, offset=offset)
        prev_end = end + offset

    # Stage 6: 667 part real; then the reconstructed status; then the tut-6 part.
    r = R["667"]
    start6 = r.enter(1)
    offset6 = round(prev_end + GAP - start6)
    final_status = r.enter(30) + build_stage6.SINK_WAIT.total_seconds()  # real-time scale
    tail, t = [], final_status
    for src, idx, opt in build_stage6.STEPS[26:]:
        if opt.get("raw_out"):
            dur = 2.0
        else:
            seg = R[src].segs[idx]
            dur = min(seg["t_next"] - seg["t_enter"], MAX_STEP)
        tail.append(dict(src=src, idx=idx, enter=t, dur=dur))
        t += dur + THINK
    end6 = tail[-1]["enter"] + tail[-1]["dur"]
    stages[6] = dict(src="667", start=start6, end=end6, offset=offset6, tail=tail)
    prev_end = end6 + offset6

    for n, key in ((7, "777"), (8, "888")):
        steps = [s["idx"] for s in build_live.STAGES[n]["steps"]]
        start, end = R[key].enter(steps[0]), R[key].end(steps[-1])
        offset = round(prev_end + GAP - start)
        stages[n] = dict(src=key, start=start, end=end, offset=offset)
        prev_end = end + offset
    return stages


# ---- text rewriting ------------------------------------------------------------
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
TIME_RE = re.compile(
    r"(?P<iso>(?<![\d.])20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ)"
    r"|(?P<log>(?<![\d.])20\d\d-\d\d-\d\d \d\d:\d\d:\d\d(?=,\d{3}))"
    r"|(?P<asc>(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (?:%s) [ \d]\d \d\d:\d\d:\d\d(?: UTC)? 20\d\d)"
    r"|(?P<hms>(?<![\d:T])\d\d:\d\d:\d\dZ)"
    r"|(?P<ms>(?<![\d.])1[67]\d{11}(?![\d.]))"
    r"|(?P<sec>(?<![\d.])1[67]\d{8}(?=\.\d+|[^\d.]))" % "|".join(MONTHS)
)


def asctime(d, with_utc):
    s = f"{d:%a} {d:%b} {d.day:2d} {d:%H:%M:%S}"
    return f"{s} UTC {d.year}" if with_utc else f"{s} {d.year}"


def shift_times(text, offset, day, special_ms=None):
    """Shift every time on screen by `offset` s; `day` is the recording's date (UTC)."""
    lo, hi = day.timestamp(), (day + timedelta(days=1)).timestamp()
    counts = {}

    def sub(m):
        kind = m.lastgroup
        v = m.group(0)
        if kind == "iso":
            d = datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            new = (d + timedelta(seconds=offset)).strftime("%Y-%m-%dT%H:%M:%SZ")
        elif kind == "log":
            d = datetime.strptime(v, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
            new = (d + timedelta(seconds=offset)).strftime("%Y-%m-%d %H:%M:%S")
        elif kind == "asc":
            with_utc = " UTC " in v
            d = datetime.strptime(" ".join(v.replace(" UTC", "").split()), "%a %b %d %H:%M:%S %Y")
            new = asctime(d.replace(tzinfo=UTC) + timedelta(seconds=offset), with_utc)
        elif kind == "hms":
            d = datetime.strptime(f"{day:%Y-%m-%d} {v}", "%Y-%m-%d %H:%M:%SZ").replace(tzinfo=UTC)
            new = (d + timedelta(seconds=offset)).strftime("%H:%M:%SZ")
        elif kind == "ms":
            n = int(v)
            if special_ms and n in special_ms:
                new = str(special_ms[n])
            elif lo <= n / 1000 < hi:
                new = str(n + offset * 1000)
            else:
                return v
        else:  # sec
            n = int(v)
            if not lo <= n < hi:
                return v
            new = str(n + offset)
        assert len(new) == len(v), (v, new)
        counts[kind] = counts.get(kind, 0) + 1
        return new

    return TIME_RE.sub(sub, text), counts


def load(path):
    lines = path.read_text().splitlines()
    return json.loads(lines[0]), [json.loads(l) for l in lines[1:]]


def save(path, header, events):
    with path.open("w") as f:
        f.write(json.dumps(header) + "\n")
        for ev in events:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def stream(events):
    """Concatenated output text, plus the stream position of each marker."""
    text, marks = "", []
    for t, kind, data in events:
        if kind == "o":
            text += data
        elif kind == "m":
            marks.append((len(text), data))
    return text, marks


def resplit(events, text):
    """Put same-length rewritten text back into the original output events."""
    pos, out = 0, []
    for t, kind, data in events:
        if kind == "o":
            out.append([t, kind, text[pos : pos + len(data)]])
            pos += len(data)
        else:
            out.append([t, kind, data])
    assert pos == len(text)
    return out


def step_range(marks, prefix, text_len):
    hits = [i for i, (_, label) in enumerate(marks) if label.startswith(prefix)]
    assert len(hits) == 1, (prefix, hits)
    i = hits[0]
    end = marks[i + 1][0] if i + 1 < len(marks) else text_len
    return marks[i][0], end


def replace_in(text, rng, old, new, count):
    a, b = rng
    part = text[a:b]
    assert part.count(old) == count, (old, part.count(old))
    return text[:a] + part.replace(old, new) + text[b:]


def main():
    stages = timeline()
    print("stage  shown from         to                 shift")
    for n, s in stages.items():
        a, b = dt(s["start"] + s["offset"]), dt(s["end"] + s["offset"])
        print(f"  {n}    {a:%d %b %H:%M:%S}    {b:%d %b %H:%M:%S}    {s['offset'] / 60:+9.1f} min")

    for n, s in stages.items():
        header, events = load(BUILT / f"stage-{n}.cast")
        text, marks = stream(events)
        day = dt(s["start"]).replace(hour=0, minute=0, second=0, microsecond=0)
        special = None
        off = s["offset"]

        if n == 6:
            by_step = {27 + i: t for i, t in enumerate(s["tail"])}
            # created_at of the 5 populate.sql rows: 667's INSERT (keep tut-6's ms part).
            insert5 = int(R["667"].out_time(19, "INSERT 0 5"))
            # 6th row: tut-6's insert happened this long after its psql command started.
            t6 = R["tut6"]
            lag6 = CREATED_AT_6 / 1000 - t6.enter(37)
            insert6 = by_step[33]["enter"] + lag6
            special = {
                CREATED_AT_5: (insert5 + off) * 1000 + CREATED_AT_5 % 1000,
                CREATED_AT_6: int((insert6 + off) * 1000),
            }
            # Operation/task numbers continue from 667's last action (11/12).
            num = "\x1b[36m{}\x1b[0m"  # juju colours the numbers
            for step, (op, task), (new_op, new_task) in (("28. ", (50, 51), (13, 14)),
                                                         ("31. ", (11, 12), (15, 16))):
                rng = step_range(marks, step, len(text))
                text = replace_in(text, rng, "operation " + num.format(op), "operation " + num.format(new_op), 1)
                text = replace_in(text, rng, "task " + num.format(task), "task " + num.format(new_task), 2)
        if n == 7:
            text = re.sub(r"10\.6\.78\.3[34](?!\d)", lambda m: SWAP_7[m.group(0)], text)

        text, moved = fix_leaders(text)
        text, counts = shift_times(text, off, day, special)
        events = resplit(events, text)

        # `juju ssh kafka/leader` prints the leader's address when it disconnects.
        closed = 0
        for ev in events:
            if ev[1] == "o":
                ev[2], k = re.subn(r"Connection to 10\.6\.78\.(?:54|188) closed",
                                   f"Connection to {KAFKA_LEADER_IP} closed", ev[2])
                closed += k
        assert closed == (2 if n == 7 else 0), (n, closed)

        if n == 6:
            # Second login: real sshd prints the previous login (667's first one).
            first_login = dt(int(R["667"].enter(17)) + 1 + off)
            line = f"Last login: {asctime(first_login, False)} from {BRIDGE}\r\r\n"
            _, marks2 = stream(events)
            a, b = step_range(marks2, "32. ", 10**9)
            anchor = "*** System restart required ***\r\n"
            pos, done = 0, False
            for ev in events:
                if ev[1] != "o":
                    continue
                start, pos = pos, pos + len(ev[2])
                if not done and a <= start < b and anchor in ev[2]:
                    ev[2] = ev[2].replace(anchor, anchor + line, 1)
                    done = True
            assert done

        save(DEMO / f"stage-{n}.cast", header, events)
        moved_summary = sorted(set(moved), key=moved.index)
        print(f"  stage-{n}.cast: shifted {counts}; leader marks moved {len(moved)}x "
              f"{moved_summary}; ssh host fixed {closed}x")


if __name__ == "__main__":
    main()
