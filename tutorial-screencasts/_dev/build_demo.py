"""Build streamlined demo casts (stages 2-5) from the raw recordings.

Each plan step selects one recorded command segment and optionally overrides the
displayed command text. Every displayed command is checked against the tutorial
source (after mapping real values back to the docs' placeholders).
"""

import json
import re
from pathlib import Path

from castlib import ENTER, segments

from paths import BUILT, DOCS, RAW2

SRC = RAW2

MAX_GAP = 1.0
MAX_OUTPUT = 5.0
MARKER_DELAY = 0.5
PASTE_DELAY = 0.2
ENTER_DELAY = 0.3
END_STEPS = 3  # empty-prompt steps after the last command
# asciinema 2.4.0 only pauses on a marker that has an event after it, so the
# final hold marker is followed by an invisible no-op (show cursor).
NOOP = "\x1b[?25h"

# Real values -> docs placeholders, used only to verify commands against the docs.
TO_DOCS = [
    (r"-u relation-8 ", "-u <username> "),
    (r"-p UFaIZP3izjM9PBH4YdFzaCIc11ls2sjZ ", "-p <password> "),
    (r'-s "10\.6\.78\.103:9092,10\.6\.78\.188:9092,10\.6\.78\.54:9092"', '-s "<endpoints>"'),
    (r"telnet 10\.6\.78\.54 ", "telnet <IP address> "),
    (r"system-users=secret:nfhn945sv7fntt7e6470", "system-users=<secret-id>"),
]

# (segment index, note, command override)
PLANS = {
    "111": dict(
        out="stage-1.cast",
        doc="environment.md",
        title="1. Set up the environment",
        steps=[(n, "", None) for n in range(1, 10)],
    ),
    "222": dict(
        out="stage-2.cast",
        doc="deploy.md",
        title="2. Deploy Apache Kafka",
        steps=[
            (1, "", None),
            (3, "", None),
            (4, "", None),
            (5, "", None),
            (6, "replaces `watch juju status --color`", None),
            (7, "", None),
            (8, "", None),
            (9, "", None),
            (10, "", None),
            (11, "", None),
            (12, "", None),
            (13, "", None),
            (14, "", None),
        ],
    ),
    "333": dict(
        out="stage-3.cast",
        doc="integrate-with-client-applications.md",
        title="3. Integrate with client applications",
        steps=[
            (1, "", None),
            (2, "", None),
            (3, "wait check (`watch juju status --color`)", None),
            (4, "", None),
            (5, "", None),
            (8, "wait check (test app active/idle)", None),
            (9, "", None),
            (10, "", None),
            (11, "", None),
            (12, "", None),
            (14, "real credentials", None),
            (15, "real credentials", None),
            (16, "Ctrl+D shown as `exit`", "exit"),
            (17, "", None),
            (18, "", None),
            (19, "", None),
            (20, "", None),
            (21, "", None),
            (22, "", None),
            (23, "", None),
            (24, "", None),
        ],
    ),
    "444": dict(
        out="stage-4.cast",
        doc="manage-passwords.md",
        title="4. Manage passwords",
        steps=[
            (1, "", None),
            (2, "", None),
            (3, "", None),
            (6, "EDITED: secret ID", "juju config kafka system-users=secret:nfhn945sv7fntt7e6470"),
            (7, "", None),
            (9, "", None),
            (11, "retry after 'dying' error", None),
            (12, "", None),
            (13, "", None),
        ],
    ),
    "555": dict(
        out="stage-5.cast",
        doc="enable-encryption.md",
        title="5. Enable encryption",
        steps=[(n, "", None) for n in range(1, 18)],
    ),
}


def one_line(cmd, limit=100):
    flat = re.sub(r"\s*\\\n\s*", " ", cmd)
    flat = re.sub(r"\s+", " ", flat).strip()
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def to_docs(cmd):
    for pat, rep in TO_DOCS:
        cmd = re.sub(pat, rep, cmd)
    return cmd


def build(key, plan):
    header, segs = segments(SRC / f"{key}.cast")
    doc_text = (DOCS / plan["doc"]).read_text()
    out = []
    t = 0.0
    report = []
    for num, (idx, note, override) in enumerate(plan["steps"], 1):
        s = segs[idx]
        cmd = override or s["cmd"]
        in_docs = to_docs(cmd) in doc_text
        report.append((num, idx, cmd, note, in_docs))

        out.append([round(t, 6), "o", s["prompt"]])
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"{num}. {one_line(cmd)}"])
        t += PASTE_DELAY
        out.append([round(t, 6), "o", cmd.replace("\n", "\r\n")])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])

        stamps = [s["t_enter"]] + [ts for ts, _ in s["out"]] + [s["t_next"]]
        gaps = [max(0.0, min(b - a, MAX_GAP)) for a, b in zip(stamps, stamps[1:])]
        total = sum(gaps)
        scale = MAX_OUTPUT / total if total > MAX_OUTPUT else 1.0
        for gap, (_, data) in zip(gaps, s["out"]):
            t += gap * scale
            out.append([round(t, 6), "o", data])
        t += max(gaps[-1] * scale, 0.05)

    # Final prompt: the one that followed the last selected command.
    last = plan["steps"][-1][0]
    prompt = segs[last + 1]["prompt"]
    out.append([round(t, 6), "o", prompt])

    # End steps: each press shows one more empty prompt line, then playback
    # holds on a last marker instead of exiting to the host shell.
    stage = plan["title"].split(".")[0]
    for i in range(1, END_STEPS + 1):
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"End of stage {stage} ({i}/{END_STEPS})"])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])
        t += 0.05
        out.append([round(t, 6), "o", prompt])
    t += MARKER_DELAY
    out.append([round(t, 6), "m", f"End of stage {stage}"])
    t += 0.1
    out.append([round(t, 6), "o", NOOP])

    hdr = {k: v for k, v in header.items() if k != "timestamp"}
    hdr["title"] = f"Charmed Apache Kafka tutorial - {plan['title']}"
    dst = BUILT / plan["out"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w") as f:
        f.write(json.dumps(hdr) + "\n")
        for ev in out:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    print(f"## {key} -> {dst.name}: {len(plan['steps'])} markers, {t:.1f} s")
    for num, idx, cmd, note, in_docs in report:
        mark = "ok " if in_docs else "!! "
        print(f"  {mark}{num:2d} (seg #{idx}) {one_line(cmd, 90)}" + (f"  [{note}]" if note else ""))


if __name__ == "__main__":
    for key, plan in PLANS.items():
        build(key, plan)
