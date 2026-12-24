"""Independent checks of the stage 7 and 8 transformations."""

import collections
import difflib
import re

import build_stage6 as s6
import build_stage78 as b

plain = s6.plain

# 1. Rebuilt status: diff against stage 6's final status, and column alignment.
base = [plain(x) for x in s6.rebuild_final_status().split("\r\n")]
new = [plain(x) for x in b.rebuild_status_after_add_unit().split("\r\n")]
print("----- stage 7 status vs stage 6 final status -----")
for line in difflib.unified_diff(base, new, "stage6-final", "stage7", lineterm="", n=0):
    print(line[:170])
for header in ("App ", "Unit ", "Machine "):
    h = next(i for i, x in enumerate(new) if x.startswith(header))
    cols = [m.start() for m in re.finditer(r"(?<=  )\S", new[h])]
    rows = []
    for x in new[h + 1 :]:
        if not x:
            break
        rows.append(x)
    bad = [r for r in rows if any(c < len(r) and r[c - 1] != " " for c in cols)]
    print(f"{header.strip():8s} table: {len(rows)} rows, misaligned: {bad or 'none'}")

# 2. Cruise Control results: same lines as recorded once IPs are mapped back, hosts sorted.
DEC_TO_NOV = {v: k for k, v in b.NOV_TO_DEC.items()}
for idx in (27, 28):
    seg = b.SEGS["tut7"][idx]
    st = next(x for x in b.STAGES[7]["steps"] if x.get("idx") == idx)
    shown = "".join(d for _, d in b.step_output(0, st, seg)[0])
    raw = "".join(d for _, d in seg["out"])
    back = shown
    for dec, nov in DEC_TO_NOV.items():
        back = back.replace(dec, nov).replace(dec.replace(".", "-"), nov.replace(".", "-"))
    same = collections.Counter(back.split("\r\n")) == collections.Counter(raw.split("\r\n"))
    hosts = re.findall(r"(?m)^    (10-[0-9-]+):\r$", shown)
    print(f"tut7#{idx}: lines identical after reverse mapping: {same}; hosts order: {hosts}; "
          f"sorted: {hosts == sorted(hosts, key=b.natural_key)}; len {len(raw)} -> {len(shown)}")

# 3. Log-dirs: displayed command vs docs block, and the screen text at the pause.
seg = b.SEGS["tut7"][25]
cmd = b.map_ips(s6.norm(s6.pasted_text(seg["input_raw"])))
docs = (b.DOCS / "rebalance-partitions.md").read_text()
block = re.search(r"```shell\n(juju ssh kafka/leader sudo -i charmed-kafka.log-dirs.*?)\n```", docs, re.S).group(1)
print("log-dirs command == docs (with <unit-ip>):", cmd.replace("10.6.78.103", "<unit-ip>") == block)
pieces, _, _, pauses = b.step_output(4, b.STAGES[7]["steps"][3], seg)
(i, label), = pauses.items()
print(f"pause [{label}] after:", repr(plain("".join(d for _, d in pieces[: i + 1]))[-160:]))
print("partitions shown in total:", len(re.findall(r'"partition"', plain("".join(d for _, d in pieces)))))

# 4. destroy-controller: prompt, pause, answer.
seg = b.SEGS["tut8"][4]
pieces, _, _, pauses = b.step_output(3, b.STAGES[8]["steps"][2], seg)
(i, label), = pauses.items()
print(f"pause [{label}] after:", repr(pieces[i][1][-70:]), "| next:", repr(pieces[i + 1][1]))
print("destroy-controller text unchanged:",
      "".join(d for _, d in pieces) == "".join(d for _, d in seg["out"]))
