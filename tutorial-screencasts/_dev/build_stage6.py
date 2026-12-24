"""Build stage-6.cast (Use Kafka Connect for ETL) from 667.cast + ../1/tut-6.cast.

667.cast is the main source (same deployment as stages 1-5). The "Verify data
transfer" part exists only in tut-6.cast (another deployment), so those steps are
spliced in with 667's prompts and 667's real IP addresses. Every displayed
command is verified against the tutorial source, and every multi-line command
is also checked against what was actually pasted in the recording.
"""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from castlib import ENTER, segments

from paths import BUILT, DOCS, RAW1, RAW2

SRC = {
    "667": RAW2 / "667.cast",
    "tut6": RAW1 / "tut-6.cast",
}
DST = BUILT / "stage-6.cast"
DOC = DOCS / "use-kafka-connect.md"

# Same timing as stages 1-5.
MAX_GAP = 1.0
MAX_OUTPUT = 5.0
MARKER_DELAY = 0.5
PASTE_DELAY = 0.2
ENTER_DELAY = 0.3
END_STEPS = 3
NOOP = "\x1b[?25h"

# tut-6 identifiers -> 667 identifiers (real values from 667's juju status).
TUT6_IPS = {
    "10.60.185.169": "10.6.78.34",  # opensearch/0
    "10.60.185.61": "10.6.78.10",  # postgresql/0
}
FOREIGN = ["10.60.185.", "54b26f", "kafka-tutorial:", "kafka-tutorial ", "Nov 23"]

# Recorded values -> docs placeholders (verification only).
TO_DOCS = [
    ("admin:z1MgTGSTLdksqPDe5VdROg4ll9l4AfHD", "admin:<admin-password>"),
]

DOC_TEXT = DOC.read_text()


def doc_block(start):
    """Return the shell/bash code block in the docs whose text starts with `start`."""
    for m in re.finditer(r"^```(?:shell|bash)\n(.*?)^```", DOC_TEXT, flags=re.S | re.M):
        if m.group(1).startswith(start):
            return m.group(1).rstrip("\n")
    raise KeyError(start)


def doc_part(block_start, part_end):
    """Leading part of a docs code block, up to and including the line `part_end`."""
    block = doc_block(block_start)
    lines = block.split("\n")
    return "\n".join(lines[: lines.index(part_end) + 1])


SYSCTL = doc_part("sudo tee -a /etc/sysctl.conf", "EOT")
CLOUDINIT = doc_part("cat <<EOF > $HOME/cloudinit-userdata.yaml", "EOF")
POPULATE = doc_block("cat <<EOF > ~/populate.sql")
DEPLOYS = doc_block("juju deploy kafka-connect --channel edge")

# Steps: (source, segment, options). Options:
#   cmd: displayed command (default: rendered from the recording)
#   label: marker label (default: command on one line)
#   out: (source, segment) to take the output from (replay)
#   pause: text in the output after whose line playback pauses (extra marker)
#   note: report note
STEPS = [
    ("667", 1, {}),
    ("667", 2, dict(cmd=SYSCTL, label="sudo tee -a /etc/sysctl.conf > /dev/null <<EOT … EOT")),
    ("667", 3, {}),
    ("667", 4, dict(cmd=CLOUDINIT, label="cat <<EOF > $HOME/cloudinit-userdata.yaml … EOF")),
    ("667", 5, {}),
    ("667", 6, dict(cmd=DEPLOYS, label="juju deploy kafka-connect, postgresql, opensearch")),
    ("667", 8, dict(note="inline: Kafka Connect and OpenSearch blocked")),
    ("667", 10, dict(docs="juju integrate opensearch:certificates self-signed-certificates",
                     note="as recorded; docs omit the second `:certificates`")),
    ("667", 11, {}),
    ("667", 12, {}),
    ("667", 13, dict(note="inline: replaces `watch juju status --color`")),
    ("667", 14, dict(cmd=POPULATE, label="cat <<EOF > ~/populate.sql … EOF")),
    ("667", 15, {}),
    ("667", 16, {}),
    ("667", 17, {}),
    ("667", 18, {}),
    ("667", 19, {}),
    ("667", 20, {}),
    ("667", 22, dict(cmd="exit", note="inline: Ctrl+D shown as `exit`")),
    ("667", 23, {}),
    ("667", 24, {}),
    ("667", 25, {}),
    ("667", 27, dict(note="inline: postgresql-connect-integrator RUNNING")),
    ("667", 28, {}),
    ("667", 29, {}),
    ("667", 30, {}),
    ("667", 27, dict(raw_out=True, note="RECONSTRUCTED: 667#27 + sink integrator rows")),
    ("tut6", 31, dict(note="from tut-6")),
    ("tut6", 32, dict(note="from tut-6, IP -> 667")),
    ("tut6", 34, dict(pause='"hits" : [', note="from tut-6")),
    ("667", 16, dict(note="REPLAYED: 667's first get-password output")),
    ("667", 17, dict(note="REPLAYED: 667's first login banner")),
    ("tut6", 37, dict(note="from tut-6")),
    ("tut6", 38, dict(cmd="exit", note="inline: from tut-6, Ctrl+D shown as `exit`, IP -> 667")),
    ("tut6", 39, dict(pause='"hits" : [', note="from tut-6")),
]


def one_line(cmd, limit=100):
    flat = re.sub(r"\s*\\\n\s*", " ", cmd)
    flat = re.sub(r"\s+", " ", flat).strip()
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def norm(text):
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))


def to_docs(cmd):
    for old, new in TO_DOCS:
        cmd = cmd.replace(old, new)
    return cmd


def pasted_text(raw):
    """Text of a bracketed paste as first drawn, before readline redraws it."""
    cut = min([i for i in (raw.find("\x1b[A"), raw.find("\x08")) if i >= 0] or [len(raw)])
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw[:cut]).replace("\x00", "").replace("\x07", "")
    # Readline draws each buffer newline as "\r\n\r" (an empty line as "\r\n\r\n\r").
    text = text.replace("\r\n", "\n").replace("\n\r", "\n")
    # It drew the last heredoc line ("EOF") after a bare CR at the bottom of the 31-row
    # screen. The shell still saw a newline: the prompt came straight back and psql
    # loaded all 5 rows.
    text = re.sub(r"\r(?=[^\x1b\r\n])", "\n", text)
    return text.replace("\r", "")


SEGS = {key: segments(path) for key, path in SRC.items()}
HEADER = SEGS["667"][0]
VM_PROMPT = SEGS["667"][1][1]["prompt"]
UNIT_PROMPT = SEGS["667"][1][18]["prompt"]
PROMPTS = {"ubuntu@kafka-tutorial-vm: ~": VM_PROMPT, "ubuntu@kafka-tutorial: ~": VM_PROMPT,
           "ubuntu@juju-31f30c-11: ~": UNIT_PROMPT, "ubuntu@juju-54b26f-11: ~": UNIT_PROMPT}


def fix_output(data):
    for old, new in TUT6_IPS.items():
        data = data.replace(old, new)
    return data


# The opensearch-connect-integrator unit's address is not in 667: its machine (14) was
# created after 667 stopped. Taken from the live `juju status` of the same deployment
# recorded in 777.cast (2026-12-24, after a VM restart that swapped machines 8 and 12's
# addresses, so likely but not certainly the address it had on 4 Dec).
SINK_IP = "10.6.78.102"
SINK_WAIT = timedelta(minutes=10)  # integrate -> both tasks RUNNING (assumed)


def plain(line):
    return re.sub(r"\x1b\[[0-9;]*m", "", line)


def replace_once(text, old, new):
    assert text.count(old) == 1, (old, text)
    return text.replace(old, new)


def rebuild_final_status():
    """667's last status (#27) plus what the sink integrator adds, in 667's own format.

    Changes: timestamp; opensearch app `blocked` with the replica message (rev 435 text,
    from the live end-of-stage-6 status, 777#1); new app/unit/machine rows copied from the
    postgresql-connect-integrator rows (same name length, same revision 18); Status
    column widened for "blocked".
    """
    live_casts = ("777.cast", "888.cast")  # 24 Dec live run: SINK_IP is the sink unit there
    used = set()
    for path in RAW2.glob("*.cast"):
        if path.name not in live_casts:
            used |= set(re.findall(r"10\.6\.78\.\d+", path.read_text()))
    assert SINK_IP not in used, SINK_IP

    s27, s30 = SEGS["667"][1][27], SEGS["667"][1][30]
    lines = "".join(d for _, d in s27["out"]).split("\r\n")
    live = segments(RAW2 / "777.cast")[1][1]
    assert live["cmd"] == "juju status", live["cmd"]
    live_out = plain("".join(d for _, d in live["out"]))
    replica = re.search(r"1 or more 'replica' shards are [^\r\n]*", live_out).group(0)
    assert replica == ("1 or more 'replica' shards are unassigned, consider scaling up your "
                       "application."), repr(replica)
    sink_row = [x for x in live_out.split("\n") if x.startswith("opensearch-connect-integrator/0*")]
    assert len(sink_row) == 1 and f" 14 " in sink_row[0] and SINK_IP in sink_row[0], sink_row

    def find(prefix):
        hits = [i for i, line in enumerate(lines) if plain(line).startswith(prefix)]
        assert len(hits) == 1, (prefix, hits)
        return hits[0]

    # Timestamp: cast time never exceeds wall time (recording can be paused), so the
    # last integrate ran at least this long after #27.
    i = find("tutorial  overlord")
    old_ts = plain(lines[i]).split()[-1]
    base = datetime.strptime(old_ts, "%H:%M:%SZ")
    integrated = base + timedelta(seconds=s30["t_enter"] - s27["t_enter"])
    new_ts = (integrated + SINK_WAIT).strftime("%H:%M:%SZ")
    lines[i] = replace_once(lines[i], old_ts, new_ts)

    # App table: widen the Status column by one for "blocked".
    h, u = find("App "), find("Unit ")
    lines[h] = replace_once(lines[h], "\x1b[1;39mStatus  \x1b[0m", "\x1b[1;39mStatus   \x1b[0m")
    for j in range(h + 1, u - 1):
        lines[j], n = re.subn(r"(\x1b\[3\dm[a-z]+ +)(\x1b\[0m)", r"\1 \2", lines[j], count=1)
        assert n == 1, lines[j]
    o = find("opensearch ")
    lines[o] = replace_once(lines[o], "\x1b[32mactive       \x1b[0m", "\x1b[31mblocked      \x1b[0m")
    lines[o] = replace_once(lines[o], "\x1b[37m\x1b[0m", f"\x1b[37m{replica}\x1b[0m")
    p = find("postgresql-connect-integrator ")
    lines.insert(o + 1, lines[p].replace("postgresql-connect-integrator", "opensearch-connect-integrator"))

    # Unit table: new unit before opensearch/0* (juju sorts "-" before "/").
    p = find("postgresql-connect-integrator/0*")
    unit = lines[p].replace("postgresql-connect-integrator", "opensearch-connect-integrator")
    unit = replace_once(unit, "13       \x1b[36m10.6.78.123", f"14       \x1b[36m{SINK_IP}")
    lines.insert(find("opensearch/0*"), unit)

    # Machine table: machine 14 after 13 (Juju never reuses machine numbers).
    m = find("13 ")
    machine = replace_once(lines[m], "13       ", "14       ")
    machine = replace_once(machine, "10.6.78.123", SINK_IP)
    machine = replace_once(machine, "juju-31f30c-13", "juju-31f30c-14")
    lines.insert(m + 1, machine)

    print(f"   final status: {old_ts} + {s30['t_enter'] - s27['t_enter']:.0f} s (cast) "
          f"= integrate >= {integrated:%H:%M:%S}Z, shown as {new_ts}")
    return "\r\n".join(lines)


def main():
    out, report, t = [], [], 0.0
    for num, (src, idx, opt) in enumerate(STEPS, 1):
        s = SEGS[src][1][idx]
        cmd = opt.get("cmd") or s["cmd"]
        prompt = PROMPTS[s["title"]]

        # Verify against the docs, and against the recording for overrides.
        in_docs = norm(to_docs(opt.get("docs", cmd))) in norm(DOC_TEXT)
        recorded = "exit" if s["kind"] == "ctrl-d" else norm(s["cmd"])
        if "cmd" in opt and s["kind"] != "ctrl-d":
            recorded = norm(pasted_text(s["input_raw"]))
        matches_rec = norm(to_docs(cmd)) == norm(to_docs(recorded)) or cmd == "exit"
        report.append((num, src, idx, cmd, opt, in_docs, matches_rec))

        out.append([round(t, 6), "o", prompt])
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"{num}. {opt.get('label') or one_line(cmd)}"])
        t += PASTE_DELAY
        out.append([round(t, 6), "o", cmd.replace("\n", "\r\n")])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])

        if opt.get("raw_out"):
            pieces, gaps = [(0.0, rebuild_final_status())], [0.2, 0.05]
        else:
            o_src, o_idx = opt.get("out", (src, idx))
            so = SEGS[o_src][1][o_idx]
            pieces = [(ts, fix_output(d)) for ts, d in so["out"]]
            stamps = [so["t_enter"]] + [ts for ts, _ in pieces] + [so["t_next"]]
            gaps = [max(0.0, min(b - a, MAX_GAP)) for a, b in zip(stamps, stamps[1:])]
        total = sum(gaps)
        scale = MAX_OUTPUT / total if total > MAX_OUTPUT else 1.0
        pause = opt.get("pause")
        for gap, (_, data) in zip(gaps, pieces):
            t += gap * scale
            if pause and pause in data:
                cut = data.index("\n", data.index(pause)) + 1
                out.append([round(t, 6), "o", data[:cut]])
                value = re.search(r'"value" : (\d+)', "".join(d for _, d in pieces)).group(1)
                t += MARKER_DELAY
                out.append([round(t, 6), "m", f"{num}. … paused at hits.total.value = {value}"])
                t += 0.1
                data, pause = data[cut:], None
            if data:
                out.append([round(t, 6), "o", data])
        assert pause is None, f"pause text not found in step {num}"
        t += max(gaps[-1] * scale, 0.05)

    out.append([round(t, 6), "o", VM_PROMPT])
    for i in range(1, END_STEPS + 1):
        t += MARKER_DELAY
        out.append([round(t, 6), "m", f"End of stage 6 ({i}/{END_STEPS})"])
        t += ENTER_DELAY
        out.append([round(t, 6), "o", ENTER])
        t += 0.05
        out.append([round(t, 6), "o", VM_PROMPT])
    t += MARKER_DELAY
    out.append([round(t, 6), "m", "End of stage 6"])
    t += 0.1
    out.append([round(t, 6), "o", NOOP])

    text = "".join(d for _, k, d in out if k == "o")
    leftovers = [f for f in FOREIGN if f in text]

    hdr = {k: v for k, v in HEADER.items() if k != "timestamp"}
    hdr["title"] = "Charmed Apache Kafka tutorial - 6. Use Kafka Connect for ETL"
    with DST.open("w") as f:
        f.write(json.dumps(hdr) + "\n")
        for ev in out:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    print(f"## stage-6.cast: {len(STEPS)} steps, {sum(1 for e in out if e[1] == 'm')} markers, {t:.1f} s")
    print(f"   foreign identifiers left: {leftovers or 'none'}")
    for num, src, idx, cmd, opt, in_docs, matches_rec in report:
        flag = ("ok " if in_docs else "!! ") + ("" if matches_rec else "[≠ recording] ")
        note = f"  [{opt['note']}]" if "note" in opt else ""
        print(f"  {flag}{num:2d} {src}#{idx:<3d} {opt.get('label') or one_line(cmd, 80)}{note}")


if __name__ == "__main__":
    main()
