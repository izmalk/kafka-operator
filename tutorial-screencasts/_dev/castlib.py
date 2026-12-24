"""Shared helpers: parse an asciicast v2 file into prompt-delimited command segments.

Works on a flattened character stream, so prompts split across events or glued
to the previous event (after ^C, errors, or inside SSH sessions) are found too.
"""

import json
import re

import pyte

# A fresh prompt always starts with bracketed-paste-on; readline redraws of the
# current line (e.g. after a multi-line paste) repeat the title but not that.
PROMPT_RE = re.compile(
    r"\x1b\[\?2004h\x1b\]0;([^\x07]*)\x07\x1b\[01;32m[^\x1b]*\x1b\[00m:\x1b\[01;34m[^\x1b]*\x1b\[00m\$ "
)
ENTER = "\r\n\x1b[?2004l\r"
CTRL_D = "\x1b[?2004l\r\r\n"  # bash on Ctrl+D at an empty prompt


def load(path):
    lines = open(path).read().splitlines()
    header = json.loads(lines[0])
    events = [json.loads(line) for line in lines[1:]]
    return header, events


class Stream:
    """Concatenated output with a position -> timestamp map."""

    def __init__(self, events):
        self.text = ""
        self.starts = []  # (pos, time)
        for t, kind, data in events:
            if kind != "o":
                continue
            self.starts.append((len(self.text), t))
            self.text += data

    def time_at(self, pos):
        lo, hi = 0, len(self.starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.starts[mid][0] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return self.starts[lo][1]

    def pieces(self, a, b):
        """Return [(time, text)] for stream[a:b], split on original event boundaries."""
        out = []
        for i, (pos, t) in enumerate(self.starts):
            end = self.starts[i + 1][0] if i + 1 < len(self.starts) else len(self.text)
            lo, hi = max(a, pos), min(b, end)
            if lo < hi:
                out.append((t, self.text[lo:hi]))
        return out


def render(text, width=170, height=800):
    screen = pyte.Screen(width, height)
    pyte.Stream(screen).feed(text)
    rows = [r.rstrip() for r in screen.display]
    while rows and not rows[-1]:
        rows.pop()
    return rows, screen.cursor


def command_text(prompt, inp, width):
    rows, cur = render(prompt + inp, width)
    _, pcur = render(prompt, width)
    lines = rows[pcur.y : cur.y + 1]
    if not lines:
        return ""
    lines[0] = lines[0][pcur.x :]
    out = ""
    for i, line in enumerate(lines):
        out += line + ("" if len(rows[pcur.y + i]) >= width else "\n")
    return out.rstrip("\n")


def segments(path):
    header, events = load(path)
    width = header["width"]
    st = Stream(events)
    prompts = list(PROMPT_RE.finditer(st.text))
    segs = []
    for n, m in enumerate(prompts):
        body_start = m.end()
        body_end = prompts[n + 1].start() if n + 1 < len(prompts) else len(st.text)
        body = st.text[body_start:body_end]
        k = body.find(ENTER)
        kind = "enter"
        if k < 0:
            k = body.find(CTRL_D)
            kind = "ctrl-d" if k >= 0 else "none"
            sep = CTRL_D
        else:
            sep = ENTER
        if k < 0:
            inp, out_a = body, body_end
        else:
            inp, out_a = body[:k], body_start + k + len(sep)
        segs.append(
            dict(
                n=n,
                title=m.group(1),
                prompt=m.group(0),
                t_prompt=st.time_at(m.start()),
                input_raw=inp,
                cmd=command_text(m.group(0), inp, width),
                kind=kind,
                t_enter=st.time_at(body_start + k) if k >= 0 else None,
                out=st.pieces(out_a, body_end),
                t_next=st.time_at(body_end) if body_end < len(st.text) else st.starts[-1][1],
            )
        )
    return header, segs
