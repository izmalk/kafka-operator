#!/usr/bin/env python3
"""Segment an asciicast v2 recording into shell prompts, inputs and outputs.

Usage: uvx --with pyte python analyze.py FILE.cast [--full]
"""

import json
import re
import sys

import pyte

PROMPT_RE = re.compile(r"\x1b\[\?2004h\x1b\]0;([^\x07]*)\x07")
ENTER = "\r\n\x1b[?2004l\r"


def render(text, width=170, height=400):
    screen = pyte.Screen(width, height)
    stream = pyte.Stream(screen)
    stream.feed(text)
    rows = [r.rstrip() for r in screen.display]
    while rows and not rows[-1]:
        rows.pop()
    return rows, screen.cursor


def load(path):
    lines = open(path).read().splitlines()
    header = json.loads(lines[0])
    events = [json.loads(line) for line in lines[1:]]
    return header, events


def segments(events, width):
    """Yield dicts: prompt title, prompt text, input text, enter time, output events."""
    # Flatten to a char stream with timestamps so prompts split mid-event work.
    idx = [i for i, (_, _, d) in enumerate(events) if PROMPT_RE.search(d)]
    segs = []
    for n, start in enumerate(idx):
        end = idx[n + 1] if n + 1 < len(idx) else len(events)
        t0, _, d0 = events[start]
        m = PROMPT_RE.search(d0)
        before = d0[: m.start()]
        prompt_text = d0[m.start():]
        rest = events[start + 1 : end]
        # Input: all chunks until the one containing ENTER.
        enter_i = next((i for i, (_, _, d) in enumerate(rest) if ENTER in d), None)
        if enter_i is None:
            inp = "".join(d for _, _, d in rest)
            segs.append(dict(t=t0, title=m.group(1), prompt=prompt_text, pre=before,
                             input_raw=inp, enter=None, output=[], t_end=events[end][0] if end < len(events) else rest[-1][0] if rest else t0,
                             i0=start, i1=end))
            continue
        head, _, tail = rest[enter_i][2].partition(ENTER)
        inp = "".join(d for _, _, d in rest[:enter_i]) + head
        out = ([(rest[enter_i][0], tail)] if tail else []) + [(t, d) for t, _, d in rest[enter_i + 1 :]]
        segs.append(dict(t=t0, title=m.group(1), prompt=prompt_text, pre=before,
                         input_raw=inp, enter=rest[enter_i][0], output=out,
                         t_end=events[end][0] if end < len(events) else (out[-1][0] if out else rest[enter_i][0]),
                         i0=start, i1=end))
    return segs


def command_text(prompt, inp, width):
    rows, cur = render(prompt + inp, width)
    prompt_rows, pcur = render(prompt, width)
    plen = pcur.x
    lines = rows[pcur.y : cur.y + 1] if rows else []
    if not lines:
        return ""
    lines[0] = lines[0][plen:]
    out = ""
    for i, line in enumerate(lines):
        full = len(rows[pcur.y + i]) >= width
        out += line + ("" if full else "\n")
    return out.rstrip("\n")


def main():
    path = sys.argv[1]
    full = "--full" in sys.argv
    header, events = load(path)
    width = header["width"]
    segs = segments(events, width)
    for n, s in enumerate(segs):
        cmd = command_text(s["prompt"], s["input_raw"], width)
        dur = (s["t_end"] - s["enter"]) if s["enter"] else 0
        flags = []
        if "\x7f" in s["input_raw"] or "\x08\x1b[K" in s["input_raw"]:
            flags.append("BS")
        if "\x1b[7m" in s["input_raw"]:
            flags.append("PASTE")
        if s["enter"] is None:
            flags.append("NO-ENTER")
        if "^C" in s["input_raw"]:
            flags.append("^C-in")
        outtxt = "".join(d for _, d in s["output"])
        if "^C" in outtxt:
            flags.append("^C-out")
        if "\x1b[?1049h" in outtxt:
            flags.append("ALTSCREEN")
        print(f"=== #{n} ev{s['i0']}-{s['i1']} t={s['t']:.1f} [{s['title']}] dur={dur:.1f}s {' '.join(flags)}")
        print(f"$ {cmd}")
        if full or True:
            rows, _ = render(outtxt, width, 600)
            if not full and len(rows) > 14:
                rows = rows[:6] + [f"   ... ({len(rows) - 12} rows) ..."] + rows[-6:]
            for r in rows:
                print("  | " + r)


if __name__ == "__main__":
    main()
