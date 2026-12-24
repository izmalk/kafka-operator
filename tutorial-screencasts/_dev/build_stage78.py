"""Build stage-7.cast and stage-8.cast from the November recordings tut-7/tut-8.

Mapped to the December deployment of stages 1-6 (prompts, IP addresses), the same
way stage 6 mapped tut-6.cast. Decisions (user unavailable, see report):
  * the "Removing old brokers" section was never recorded: left out;
  * `juju config kraft roles` was never recorded: synthesized (value is certain);
  * the `juju status` after `add-unit` is rebuilt from stage 6's final status;
  * the full-rebalance pair uses the run that matches the docs (`--wait=10m`).
"""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import build_stage6 as s6
from castlib import ENTER, segments

from paths import DEV, DOCS, RAW1

# Superseded by build_live.py (live 24 Dec run). Writes to a scratch folder, never demo/.
OLD = RAW1
DEMO = DEV / "superseded-out"

# Same timing and end as stages 1-6.
MAX_GAP, MAX_OUTPUT = 1.0, 5.0
MARKER_DELAY, PASTE_DELAY, ENTER_DELAY = 0.5, 0.2, 0.3
END_STEPS, NOOP = 3, "\x1b[?25h"

SEGS = {"tut7": segments(OLD / "tut-7.cast")[1], "tut8": segments(OLD / "tut-8.cast")[1]}

# November -> December addresses, per unit (from both deployments' juju status).
KAFKA3_IP = "10.6.78.143"  # kafka/3 never existed in December: free address, same last octet
NOV_TO_DEC = {
    "10.60.185.178": "10.6.78.103",  # kafka/0, broker 100
    "10.60.185.128": "10.6.78.54",  # kafka/1, broker 101
    "10.60.185.62": "10.6.78.188",  # kafka/2, broker 102
    "10.60.185.143": KAFKA3_IP,  # kafka/3, broker 103
}
FOREIGN = ["10.60.185.", "10-60-185-", "54b26f", "kafka-tutorial:", "kafka-tutorial ", "2026-11-", "Nov 2"]
# Stage 6 final status time + stage 6 verify section (assumed 30 min) + add-unit to
# active (14 min 9 s in tut-7: 23:55:34Z -> 00:09:43Z).
STATUS_AFTER_FINAL = timedelta(minutes=30) + timedelta(minutes=14, seconds=9)


IP_RE = r"10([.-])60(?:\1)185(?:\1)(\d+)(?!\d)"


def map_ips(text):
    def repl(m):
        dec = NOV_TO_DEC[f"10.60.185.{m.group(2)}"]  # KeyError: unmapped address
        return dec.replace(".", m.group(1))

    return re.sub(IP_RE, repl, text)


def map_pieces(pieces):
    """Map IPs in output pieces, first merging pieces whose boundary splits an address."""
    full = "".join(d for _, d in pieces)
    spans = [m.span() for m in re.finditer(IP_RE, full)]
    merged, pos = [], 0
    for ts, data in pieces:
        if merged and any(a < pos < b for a, b in spans):
            merged[-1] = (merged[-1][0], merged[-1][1] + data)
        else:
            merged.append((ts, data))
        pos += len(data)
    return [(ts, map_ips(d)) for ts, d in merged]


def fit_snap_progress(data, width=170):
    """snap pads progress lines to the terminal width (171 in tut-8): drop the extra space."""
    out = []
    for part in data.split("\r"):
        m = re.fullmatch(r"(.*\S)( +)(\S)", part)
        if m and len(part) == width + 1:
            part = m.group(1) + m.group(2)[1:] + m.group(3)
        out.append(part)
    return "\r".join(out)


def natural_key(host):
    return [int(p) for p in host.split("-")]


def reorder_hosts(text):
    """Sort `hosts:` entries like Juju's YAML output does (digit runs compared as numbers)."""
    head = "  hosts:\r\n"
    start = text.index(head) + len(head)
    end = text.index("summary:\r\n", start)
    parts = [p for p in re.split(r"(?m)^(?=    [0-9-]+:\r$)", text[start:end]) if p]
    assert len(parts) == 4 and all(p.startswith("    10-") for p in parts), parts
    parts.sort(key=lambda p: natural_key(p.split(":", 1)[0].strip()))
    return text[:start] + "".join(parts) + text[end:]


def merge_span(pieces, a, b):
    """Merge the pieces that overlap [a, b) of the concatenated output into one."""
    out, pos = [], 0
    for ts, data in pieces:
        lo, hi, pos = pos, pos + len(data), pos + len(data)
        if hi > a and lo < b and out and out[-1][2]:
            out[-1][1] += data
        else:
            out.append([ts, data, hi > a and lo < b])
    return [(ts, data) for ts, data, _ in out]


def split_at(pieces, cut):
    """Split the piece containing offset `cut`; return pieces and index of the first half."""
    out, pos = [], 0
    for ts, data in pieces:
        if pos < cut < pos + len(data):
            out += [(ts, data[: cut - pos]), (ts, data[cut - pos :])]
            index = len(out) - 2
        else:
            out.append((ts, data))
        pos += len(data)
    return out, index


def rebuild_status_after_add_unit():
    """Stage 6's final status (as shown in stage-6.cast) plus kafka/3 on machine 15."""
    lines = s6.rebuild_final_status().split("\r\n")
    plain = s6.plain

    def find(prefix):
        hits = [i for i, line in enumerate(lines) if plain(line).startswith(prefix)]
        assert len(hits) == 1, (prefix, hits)
        return hits[0]

    i = find("tutorial  overlord")
    old_ts = plain(lines[i]).split()[-1]
    new_ts = (datetime.strptime(old_ts, "%H:%M:%SZ") + STATUS_AFTER_FINAL).strftime("%H:%M:%SZ")
    lines[i] = s6.replace_once(lines[i], old_ts, new_ts)

    a = find("kafka ")
    lines[a] = s6.replace_once(lines[a], "\x1b[0m3  kafka ", "\x1b[0m4  kafka ")

    unit = lines[find("kafka/1 ")].replace("kafka/1 ", "kafka/3 ")
    unit = s6.replace_once(unit, "\x1b[0m1        \x1b[36m10.6.78.54      ",
                           f"\x1b[0m15       \x1b[36m{KAFKA3_IP}     ")
    lines.insert(find("kafka/2") + 1, unit)

    m = find("14 ")
    machine = s6.replace_once(lines[m], "14       ", "15       ")
    machine = s6.replace_once(machine, "10.6.78.102", KAFKA3_IP)
    machine = s6.replace_once(machine, "juju-31f30c-14", "juju-31f30c-15")
    lines.insert(m + 1, machine)
    print(f"   stage 7 status: {old_ts} + {STATUS_AFTER_FINAL} = {new_ts}")
    return "\r\n".join(lines)


# Steps: src/idx = recorded segment; cmd = displayed command (default: as recorded);
# synth = output text for a step never recorded; status = rebuilt status;
# yaml = Cruise Control result (map IPs, reorder hosts); pause/answer = extra marker.
STAGES = {
    7: dict(
        title="7. Rebalance and reassign partitions",
        doc="rebalance-partitions.md",
        to_docs=[(f"{NOV_TO_DEC['10.60.185.178']}:19093", "<unit-ip>:19093")],
        steps=[
            dict(cmd="juju config kraft roles", synth="controller,balancer\r\n",
                 note="SYNTHESIZED: never recorded; value from the stage 2 deploy"),
            dict(src="tut7", idx=6),
            dict(src="tut7", idx=8, status=True,
                 note="REBUILT: stage 6 final status + kafka/3; replaces `watch juju status --color`"),
            dict(src="tut7", idx=25, pause="first partition",
                 note="IP -> Dec kafka/0; recorded after the manual full rebalance"),
            dict(src="tut7", idx=27, yaml=True, note="IPs -> Dec"),
            dict(src="tut7", idx=28, yaml=True, note="IPs -> Dec"),
        ],
    ),
    8: dict(
        title="8. Cleanup your environment",
        doc="cleanup.md",
        to_docs=[],
        steps=[
            dict(src="tut8", idx=1),
            dict(src="tut8", idx=3),
            dict(src="tut8", idx=4, answer="overlord"),
            dict(src="tut8", idx=5, fit=True),
            dict(src="tut8", idx=6),
            dict(src="tut8", idx=8, fit=True),
        ],
    ),
}


def emit(out, t, pieces, t_enter, t_next, pauses):
    """Append output pieces with stage 1-6 timing; `pauses` maps piece index -> marker."""
    stamps = [t_enter] + [ts for ts, _ in pieces] + [t_next]
    gaps = [max(0.0, min(b - a, MAX_GAP)) for a, b in zip(stamps, stamps[1:])]
    total = sum(gaps)
    scale = MAX_OUTPUT / total if total > MAX_OUTPUT else 1.0
    after_pause = False
    for i, (gap, (_, data)) in enumerate(zip(gaps, pieces)):
        t += PASTE_DELAY if after_pause else gap * scale
        out.append([round(t, 6), "o", data])
        after_pause = i in pauses
        if after_pause:
            t += MARKER_DELAY
            out.append([round(t, 6), "m", pauses[i]])
    return t + (PASTE_DELAY if after_pause else max(gaps[-1] * scale, 0.05))


def step_output(num, st, s):
    """Output pieces, recorded segment timing, and pause markers of one step."""
    if "synth" in st or st.get("status"):
        text = st["synth"] if "synth" in st else rebuild_status_after_add_unit()
        return [(0.0, text)], 0.0 - 0.2, 0.05, {}

    pieces, pauses = map_pieces(s["out"]), {}
    if st.get("fit"):
        pieces = [(ts, fit_snap_progress(d)) for ts, d in pieces]
    full = "".join(d for _, d in pieces)
    wide = [p for p in re.split(r"[\r\n]+", re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", full)) if len(p) > 170]
    assert not wide, (num, len(wide), wide[0][:40])
    if st.get("yaml"):
        a = full.index("  hosts:\r\n")
        pieces = merge_span(pieces, a, full.index("summary:\r\n", a) + 10)
        pieces = [(ts, reorder_hosts(d) if "  hosts:\r\n" in d else d) for ts, d in pieces]
    if st.get("pause"):
        first = full.index('"isFuture"')
        cut = full.index("\r\n", full.index("\r\n", first) + 2) + 2  # after the closing "},"
        pieces, i = split_at(pieces, cut)
        pauses[i] = f"{num}. … paused at the first partition on broker 103"
    if st.get("answer"):
        echo = [i for i, (_, d) in enumerate(pieces) if len(d) <= 2 and d.isalpha()]
        assert "".join(pieces[i][1] for i in echo) == st["answer"], echo
        assert pieces[echo[0] - 1][1].endswith("unregistered: ")
        pieces = pieces[: echo[0]] + [(pieces[echo[-1]][0], st["answer"])] + pieces[echo[-1] + 1 :]
        pauses[echo[0] - 1] = f"{num}. … answer the prompt: {st['answer']}"
    return pieces, s["t_enter"], s["t_next"], pauses


def build(stage, spec):
    doc_text = (DOCS / spec["doc"]).read_text()
    out, report, t = [], [], 0.0
    for num, st in enumerate(spec["steps"], 1):
        s = SEGS[st["src"]][st["idx"]] if "src" in st else None
        if "cmd" in st:
            cmd, recorded = st["cmd"], None
        elif "\n" in s["cmd"]:
            cmd = map_ips(s6.norm(s6.pasted_text(s["input_raw"])))
            recorded = map_ips(s6.norm(s["cmd"]))
        else:
            cmd = recorded = map_ips(s["cmd"])
        docs_cmd = cmd
        for old, new in spec["to_docs"]:
            docs_cmd = docs_cmd.replace(old, new)
        in_docs = s6.norm(docs_cmd) in s6.norm(doc_text)
        report.append((num, st, cmd, in_docs, recorded is None or s6.norm(recorded) == s6.norm(cmd)))

        out.append([round(t, 6), "o", s6.VM_PROMPT])
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"{num}. {s6.one_line(cmd)}"])
        t += PASTE_DELAY
        out.append([round(t, 6), "o", cmd.replace("\n", "\r\n")])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])
        pieces, t_enter, t_next, pauses = step_output(num, st, s)
        t = emit(out, t, pieces, t_enter, t_next, pauses)

    out.append([round(t, 6), "o", s6.VM_PROMPT])
    for i in range(1, END_STEPS + 1):
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"End of stage {stage} ({i}/{END_STEPS})"])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])
        t += 0.05
        out.append([round(t, 6), "o", s6.VM_PROMPT])
    t += MARKER_DELAY
    out.append([round(t, 6), "m", f"End of stage {stage}"])
    t += 0.1
    out.append([round(t, 6), "o", NOOP])

    text = "".join(d for _, k, d in out if k == "o")
    leftovers = {f: re.findall(rf".{{0,30}}{re.escape(f)}.{{0,30}}", text) for f in FOREIGN if f in text}
    hdr = {k: v for k, v in s6.HEADER.items() if k != "timestamp"}
    hdr["title"] = f"Charmed Apache Kafka tutorial - {spec['title']}"
    DEMO.mkdir(exist_ok=True)
    dst = DEMO / f"stage-{stage}.cast"
    with dst.open("w") as f:
        f.write(json.dumps(hdr) + "\n")
        for ev in out:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    print(f"## {dst.name}: {len(spec['steps'])} steps, {sum(e[1] == 'm' for e in out)} markers, {t:.1f} s")
    print(f"   foreign identifiers left: {leftovers or 'none'}")
    for num, st, cmd, in_docs, matches in report:
        src = f"{st['src']}#{st['idx']}" if "src" in st else "synth"
        flag = ("ok " if in_docs else "!! ") + ("" if matches else "[≠ recording] ")
        note = f"  [{st['note']}]" if "note" in st else ""
        print(f"  {flag}{num:2d} {src:<8} {s6.one_line(cmd, 80)}{note}")


if __name__ == "__main__":
    for stage, spec in STAGES.items():
        build(stage, spec)
