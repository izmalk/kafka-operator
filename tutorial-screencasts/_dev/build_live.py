"""Build stage-7.cast and stage-8.cast from the live test run of 2026-12-24.

Sources: 777.cast (stage 7) and 888.cast (stage 8), recorded on the same deployment
as stages 1-6 with tmux + asciinema at 170x31, every command pasted (bracketed paste)
exactly as in the tutorial. Nothing is mapped, rebuilt or synthesized: each step is a
recorded command with its own output. Steps are selected by recorded segment index.
"""

import json
import re
from pathlib import Path

import build_stage6 as s6
from castlib import ENTER, segments

from paths import BUILT, DOCS, RAW2

REC = RAW2

# Same timing and end as stages 1-6.
MAX_GAP, MAX_OUTPUT = 1.0, 5.0
MARKER_DELAY, PASTE_DELAY, ENTER_DELAY = 0.5, 0.2, 0.3
END_STEPS, NOOP = 3, "\x1b[?25h"

UNIT_IP = "10.6.78.103"  # kafka/0, used for <unit-ip>

# Filled in from the recordings: list of dicts with keys
#   idx: recorded segment; note; pause: (text, label) to pause after the line containing
#   text; answer: (prompt_text, typed) for an interactive prompt; cmd: shown command
#   for a Ctrl+D exit (recorded as an empty line).
FIRST_PARTITION_END = "}\x1b[0m\x1b[1;39m,"  # jq-coloured "}," closing the first partition
STAGES = {
    7: dict(src="777.cast", title="7. Rebalance and reassign partitions",
            doc="rebalance-partitions.md", steps=[
                dict(idx=2),
                dict(idx=3),
                dict(idx=4, note="inline: replaces `watch juju status --color`; kafka/3 active/idle"),
                dict(idx=5, pause=(FIRST_PARTITION_END, "paused at the first partition on broker 103"),
                     note="68 partitions on broker 103"),
                dict(idx=6),
                dict(idx=8, note="inline `juju status`: kafka/3 gone, kraft leader waiting"),
                dict(idx=9, note="no partitions listed"),
                dict(idx=10, note="dry run: nothing to move, 100.0 -> 100.0"),
                dict(idx=11),
            ]),
    8: dict(src="888.cast", title="8. Cleanup your environment",
            doc="cleanup.md", steps=[
                dict(idx=1),
                dict(idx=2),
                dict(idx=3, answer=("To continue, enter the name of the controller to be unregistered: ",
                                    "overlord"), note="interactive prompt"),
                dict(idx=4),
                dict(idx=5, note="no containers left, so `lxc delete` is not run"),
                dict(idx=6),
            ]),
}


def to_docs(cmd):
    return cmd.replace(f"{UNIT_IP}:19093", "<unit-ip>:19093")


# Readline redraws the pasted line after the highlighted first drawing: with backspaces,
# with cursor-up (multi-line), or with CR + cursor-forward over the prompt.
REDRAW = re.compile(r"\x08|\x1b\[A|\r\x1b\[C")


def recorded_cmd(seg):
    """The command as pasted (read from the first paste drawing, before any redraw)."""
    raw = seg["input_raw"]
    if "\n" in seg["cmd"] or "\x1b[200~" in raw or "\x1b[7m" in raw:
        m = REDRAW.search(raw)
        pasted = s6.norm(s6.pasted_text(raw[: m.start()] if m else raw))
        if pasted:
            return pasted
    return s6.norm(seg["cmd"])


def split_after(pieces, text):
    """Split output pieces right after the line containing `text`; return pieces, index."""
    full = "".join(d for _, d in pieces)
    cut = full.index("\r\n", full.index(text)) + 2
    out, pos, index = [], 0, None
    for ts, data in pieces:
        if pos < cut < pos + len(data):
            out += [(ts, data[: cut - pos]), (ts, data[cut - pos :])]
            index = len(out) - 2
        else:
            out.append((ts, data))
            if pos + len(data) == cut:
                index = len(out) - 1
        pos += len(data)
    return out, index


def emit(out, t, pieces, t_enter, t_next, pauses):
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


def build(stage, spec):
    header, segs = segments(REC / spec["src"])
    assert header["width"] == 170 and header["height"] == 31, header
    doc_text = (DOCS / spec["doc"]).read_text()
    vm_prompt = next(s["prompt"] for s in segs if s["title"] == "ubuntu@kafka-tutorial-vm: ~")
    out, report, t = [], [], 0.0
    for num, st in enumerate(spec["steps"], 1):
        s = segs[st["idx"]]
        assert s["title"] == "ubuntu@kafka-tutorial-vm: ~", (num, s["title"])
        if s["kind"] == "ctrl-d":
            cmd, recorded = st["cmd"], st["cmd"]
        else:
            cmd = recorded = recorded_cmd(s)
        in_docs = s6.norm(to_docs(cmd)) in s6.norm(doc_text)
        report.append((num, st, cmd, in_docs))

        out.append([round(t, 6), "o", s["prompt"]])
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"{num}. {s6.one_line(cmd)}"])
        t += PASTE_DELAY
        out.append([round(t, 6), "o", cmd.replace("\n", "\r\n")])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])

        pieces, pauses = list(s["out"]), {}
        if "pause" in st:
            text, label = st["pause"]
            pieces, i = split_after(pieces, text)
            pauses[i] = f"{num}. … {label}"
        if "answer" in st:
            prompt_text, typed = st["answer"]
            full = "".join(d for _, d in pieces)
            a = full.index(prompt_text) + len(prompt_text)
            b = full.index(typed, a) + len(typed)
            assert full[a:b].strip() == typed, repr(full[a:b])
            merged, pos = [], 0
            for ts, data in pieces:  # merge the echoed answer into one piece
                lo, hi = pos, pos + len(data)
                pos = hi
                parts = [(ts, data[: max(0, a - lo)]), (ts, data[max(0, a - lo) : max(0, b - lo)]),
                         (ts, data[max(0, b - lo) :])] if lo < b and hi > a else [(ts, data)]
                merged += [p for p in parts if p[1]]
            pieces, pos, first = [], 0, None
            for ts, data in merged:
                if a <= pos < b:
                    if first is None:
                        first = len(pieces)
                        pieces.append((ts, data))
                    else:
                        pieces[first] = (pieces[first][0], pieces[first][1] + data)
                else:
                    pieces.append((ts, data))
                pos += len(data)
            pauses[first - 1] = f"{num}. … answer the prompt: {typed}"
        t = emit(out, t, pieces, s["t_enter"], s["t_next"], pauses)

    out.append([round(t, 6), "o", vm_prompt])
    for i in range(1, END_STEPS + 1):
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"End of stage {stage} ({i}/{END_STEPS})"])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])
        t += 0.05
        out.append([round(t, 6), "o", vm_prompt])
    t += MARKER_DELAY
    out.append([round(t, 6), "m", f"End of stage {stage}"])
    t += 0.1
    out.append([round(t, 6), "o", NOOP])

    hdr = {k: v for k, v in header.items() if k != "timestamp"}
    hdr["title"] = f"Charmed Apache Kafka tutorial - {spec['title']}"
    dst = BUILT / f"stage-{stage}.cast"
    with dst.open("w") as f:
        f.write(json.dumps(hdr) + "\n")
        for ev in out:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    print(f"## {dst.name}: {len(spec['steps'])} steps, {sum(e[1] == 'm' for e in out)} markers, {t:.1f} s")
    for num, st, cmd, in_docs in report:
        note = f"  [{st['note']}]" if "note" in st else ""
        print(f"  {'ok ' if in_docs else '!! '}{num:2d} #{st['idx']:<3d} {s6.one_line(cmd, 85)}{note}")


if __name__ == "__main__":
    for stage, spec in STAGES.items():
        if spec["steps"]:
            build(stage, spec)
