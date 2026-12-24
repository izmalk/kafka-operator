# Tutorial screencasts: sources, demos and analysis

Everything used to make the demo screencasts of the Charmed Apache Kafka (VM) tutorial,
preserved on 24 Dec 2026 for later analysis. Made with GitHub Copilot in VS Code
(session `64f83b24`). This folder is not meant to be merged into the product repository.

## Contents

| Path | What |
|---|---|
| `demo/stage-1.cast` … `stage-8.cast` | Final demos, one per tutorial stage (asciicast v2, 170x31) |
| `raw/1/` | First recordings, 23–24 Nov 2026, one per stage (`tut-N.cast`, 163x41), on another deployment (`juju-54b26f`, `10.60.185.x`). `trimmed/` has trimmed copies and PNG frames made for MP4 renders |
| `raw/2/` | Second recordings on `kafka-tutorial-vm` (`juju-31f30c`, `10.6.78.x`, 170x31): `111`–`667.cast` on 4 Dec 2026 (stages 1–6), `777.cast` and `888.cast` on 24 Dec 2026 (live test run of stages 7 and 8) |
| `session/` | Zipped Copilot session log: full transcript with every message and tool call, debug log, large tool outputs. Local only (gitignored): it includes personal notes on other projects. To publish it: `git add -f session/*.zip` |
| `_dev/` | Scripts, intermediate files, analysis outputs and helpers (see below) |

Play a demo with `asciinema play -m demo/stage-1.cast` (asciinema 2.4): playback pauses at
every marker; press space to continue.

## Demo format

The same in all stages:

- Header 170x31, `idle_time_limit` 2 s, title `Charmed Apache Kafka tutorial - N. <stage>`.
- Each step: prompt, marker `N. <command>` (playback pauses), the command appears at once (as if
  pasted), then the recorded output, with gaps of at most 1 s and at most 5 s in total.
- Extra pause markers inside long outputs (for example `4. … paused at the first partition`).
- At the end, three `End of stage N (i/3)` markers with empty prompts, then `End of stage N`.

## How each stage was made

Commands and outputs are recorded unless listed here.

- **Stages 1–5** (`build_demo.py`, from `111`–`555.cast`, 4 Dec):
  - Stage 3: Ctrl+D is shown as `exit`.
  - Stage 4, step 4: the command shows `secret:nfhn945sv7fntt7e6470`, the ID printed by
    `juju add-secret` in the same recording. The recorded command used `d5nc29hlshbc45lnf07g`, an ID
    from an earlier attempt.
  - Stage 4, step 7: a retry after a "dying" error, as recorded.
- **Stage 6** (`build_stage6.py`, from `667.cast` plus `raw/1/tut-6.cast`):
  - Steps 1–26 come from `667.cast` (4 Dec). Step 8 is as recorded:
    `opensearch:certificates self-signed-certificates:certificates`, while the docs omit the second
    `:certificates`.
  - Step 27, the final `juju status`, is reconstructed: `667.cast` ended before the sink integrator
    was running. It is 667's last status plus the `opensearch-connect-integrator` rows. Its unit
    address (`10.6.78.102`) and the OpenSearch `blocked` message come from the 24 Dec live status.
  - Steps 28–35 ("Verify data transfer") come from `tut-6.cast` (23 Nov, other deployment), with
    addresses mapped to the 4 Dec ones. Steps 31–32 replay 667's `get-password` and login output.
- **Stages 7–8** (`build_live.py`, from `777.cast` and `888.cast`): the live run of 24 Dec, as
  recorded. Stage 7 leaves out the initial `juju status` and a duplicate `describe` run.
  `lxc delete` was not run in stage 8, because there were no containers left.
- **All stages** (`retime.py`): the demos look like one uninterrupted run on Fri 4 Dec 2026.
  - Each stage starts 60 s after the previous one ends. Within a stage, the recorded timing is
    kept: the recordings run in real time.
  - Every time on screen moves with its stage: `juju status` timestamps, `show-secret` dates, the
    test app's log lines and Kafka message timestamps, login banners, and the `snap remove lxd` date.
  - Stage 6's verification part is timed from the reconstructed status: recorded durations plus
    15 s per step. The OpenSearch `created_at` values match the two inserts in this timeline.
  - Stage 6: a `Last login:` line is added to the second `juju ssh postgresql/leader`, and the two
    actions not from 667 get operation/task numbers 13/14 and 15/16.
  - Stage 7: `opensearch/0` (`.34`) and `self-signed-certificates/0` (`.33`) get their 4 Dec
    addresses back. They swapped after a VM restart.
  - Leaders stay `kafka/0` and `kraft/2` in all stages, so stage 7's `juju ssh kafka/leader` closes
    `10.6.78.103`. Multipass can only snapshot a stopped VM, so every snapshot between stages made
    Juju elect leaders again.

Left as recorded: stage 7's operations 19 and 21, which skip 17–18; `kafka/1` `executing` right
after `add-unit`.

## Rebuild and check

Needs [uv](https://docs.astral.sh/uv/) (the scripts run with `uvx --with pyte python`).

```shell
cd tutorial-screencasts/_dev
bash make_demos.sh   # rebuilds ../demo byte for byte from ../raw and docs-snapshot/
uvx --with pyte python check_pauses.py ../demo/stage-*.cast      # markers, pauses, last screen
uvx --with pyte python screens_at.py ../demo/stage-7.cast "4. …"  # screen at a marker
uvx --with pyte python report.py ../raw/2/777.cast               # every recorded segment
python3 survey.py                                                 # unit -> IP across stages
```

The builders check every displayed command against the tutorial pages in `_dev/docs-snapshot/`
(`tutorial-test-debug` at the commit in `COMMIT`) and log `ok` or `!!` per step in
`_dev/analysis/logs-build_*.txt`. Stage 6 also takes its multi-line commands from there, so the
demos depend on that snapshot. `TUTORIAL_DOCS=<dir>` checks against other pages, but rewrites
`demo/`.

## `_dev/`

| Path | What |
|---|---|
| `make_demos.sh`, `paths.py`, `castlib.py` | Pipeline, locations, and the recording parser (splits a cast into prompt, command and output segments) |
| `build_demo.py`, `build_stage6.py`, `build_live.py`, `retime.py` | Builders (output to `built/`) and the final retiming (output to `../demo/`) |
| `check_pauses.py`, `screens_at.py`, `verify.py`, `report.py`, `analyze.py`, `survey.py`, `survey_times2.py`, `timeline.py` | Checks and analysis |
| `build_stage78.py`, `verify78.py`, `inspect_*.py`, `diff_status.py`, `survey_times.py` | Superseded or one-off: stages 7–8 first restored from the November recordings, before the live run |
| `preserve.sh` | Copied these files here (absolute paths of the original machine) |
| `built/` | Builder outputs, before `retime.py` |
| `analysis/` | Segment dumps of every recording (`full-*.txt`), per-stage transcripts, surveys, build logs, checksums |
| `history/` | Earlier demo versions, replaced during the session |
| `docs-snapshot/` | Tutorial pages the commands were checked against; `pr623/`: pages of the PR 623 preview used first |
| `remote/` | Helpers on the test host: `rec.sh` (tmux 170x31 + `asciinema rec -i 2`, pastes commands with `tmux paste-buffer -p`, which is a bracketed paste), `check.sh`, integrator fix scripts |
| `vm/` | Files from the VM's home: `wrm.log` (broker removal timeline), `w103.log` (partitions on broker 103 after `add-unit`), `fix-integrator.log`, shell history |
| `notes/` | The agent's memory notes on the tutorial test runs |

## Environment

- **Host and VM:** test host `my-ubuntu` with Multipass 1.17; VM `kafka-tutorial-vm`: 8 CPUs,
  16 GiB, 50 GiB, Ubuntu 24.04.
- **Juju:** Juju 3.6.29 on LXD, controller `overlord`, model `tutorial`.
- **Charms:**
  - `kafka` 4/stable rev 273 (`kraft` with roles `controller,balancer`)
  - `kafka-connect` 4/edge rev 60
  - `opensearch` 2/stable rev 435
  - `postgresql` 14/stable rev 1217
  - `self-signed-certificates` 1/stable rev 727
  - `data-integrator` latest/stable rev 418
  - connect integrators latest/edge rev 18
- **VM snapshots:**
  - On 4 Dec: `empty`, `env`, `deploy`, `integrate`, `psw`, `tls`.
  - `snapshot7`, on 23 Dec.
  - `etl`, taken on 24 Dec: end of stage 6 as recorded on 4 Dec.
  - `rebalance`: end of stage 7, taken on 24 Dec.

## Tutorial findings

From the live run of stages 7–8. The tutorial changes they led to are in commit `91b7c1b8` on
`tutorial-test-debug`.

- **Stuck integrator:** the OpenSearch integrator got stuck because Kafka Connect downloads its
  plugin only once, at integration time. The docs' "wait 10 seconds" is too short. Now: wait until
  the integrator unit is `blocked` with "Integrator not ready to start".
- **OpenSearch message:** OpenSearch 2/stable (rev 434–437, from
  `opensearch-single-kernel-library` v2.0.12) says "1 or more 'replica' shards are unassigned,
  consider scaling up your application." The old text was "not assigned, please scale your
  application up."
- **Adding a broker:** the first automatic rebalances failed, because Cruise Control had no
  capacity entry for broker 103 yet. They succeeded after about 11 minutes.
- **Removing a broker:** took about 9 minutes. The unit was briefly `blocked` ("needs to be
  related with a KRaft controller"). The `kraft` leader kept a stale `waiting` status.
- **Full rebalance:** nothing to move, score 100.0 → 100.0.

## Not included

- MP4 renders of the November recordings (`1/video/`, 380 MB, files up to 79 MB): too big for Git
  without LFS.
- `2 (Copy)/` and `2_backup/`: manual copies of `raw/2` with older demos.
- The test host's own shell history.

All passwords, keys and secret IDs in these files belong to throwaway tutorial deployments that
have been destroyed.
