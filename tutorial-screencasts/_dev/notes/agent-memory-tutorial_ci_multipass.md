# Tutorial CI (spread + multipass) failure, 2026-11
- Workflow `.github/workflows/tutorial-tests.yaml` installs multipass from latest/stable (unpinned).
- Multipass 1.17 added availability zones; `multipass info --format csv` header became
  `Name,State,Zone,Zone available,Ipv4,...` -> `cut -d, -f3` yields `zone1`, not the IP.
  Spread then fails: `lookup zone1 ... server misbehaving`.
- Last good run 2026-10-01 used multipass 1.16.4; first fail 2026-11-01.
- Fix (local, spread.yaml allocate): `multipass info "$name" | awk '/^IPv4:/ {print $2}'`
  (user prefers one-liners, no python/jq, no dated/explanatory comments in spread.yaml).
- Remote test host `ssh my-ubuntu` (32 CPU/31G, KVM, multipass 1.17.2, no sudo, no curl,
  no python3-venv): spread in ~/go/bin (go 1.22 auto-downloads toolchain), tox in
  ~/.venvs/tox (made via virtualenv.pyz). User's own VM `kafka-tutorial-vm` must NOT be
  deleted -> remote checkout ~/kafka-tutorial-ci-test seds instance_name to
  kafka-tutorial-spread. Run in tmux session `tutorial-test`, log tutorial-run.log.
  Fix verified 2026-11-26: ADDRESS 10.189.154.121, spread connected, tasks started.
- Run 1 on my-ubuntu (2026-11-26): 4/8 failed. (a) Host root / had only 35G free vs 50G
  VM disk -> ENOSPC at 16:10 (multipassd warns "Reserving more disk space than available").
  Multipass storage is on / (sda3), /home has 720G; moving it needs user sudo.
  (b) 14:05-15:15 guest pegged 8 vCPUs, ~0 net/disk, juju unresponsive -> likely guest
  memory exhaustion: production profile = 6G heap x6 JVMs in 16G VM (user confirmed ~100% RAM).
  User wants docs to KEEP production as default. Fix (local, uncommitted): visible VM deploy
  blocks get `<!-- test:skip -->`, hidden `<!-- test:run -->` deploys with profile=testing;
  note in deploy.md (>36 GB RAM for production, testing for learning only); intro note
  updated; spread suite `debug-each` (free/df/dmesg/juju).
- Memory report (local, uncommitted): tests/tutorial/memory-monitor.sh (start|mark|stop|report|sample,
  10s, systemd-run unit, state /var/tmp/tutorial-memory), wired in suite prepare/prepare-each/
  restore/debug-each + backend discard cats report.txt before VM delete. User says "stages", not chapters.
- Run 2 (2026-11-26 21:22 UTC, commit eb38463, testing-profile hidden deploys + memory monitor):
  tmux `tutorial-test`, log ~/kafka-tutorial-ci-test/tutorial-run-2.log (ends with EXIT=N).
  Remote sync: `git checkout -- . && git pull --ff-only` then sed instance_name. User's VM is
  actually named `kafka-tutorial` (stopped, 9 snapshots) — never touch it. / had 71G free.
  Result: 7/8 pass, peak RAM 12.7 GiB/15.6 (rebalance stage), no OOM, 12G disk free.
  Fail: rebalance wait_idle after `juju add-unit kafka` timed out: opensearch-connect-integrator
  blocked "error communicating with Kafka Connect" (not in --allow-blocked). Rebalance actions never
  ran; on rev 273 they'd fail anyway (PR #620: roles not synced to peer-cluster + brokerid=103
  rejected; #621 stacked docs deploy kraft with controller,balancer up front).
- 2026-11-27: branch rebased onto #621 (vm-tutorial-fixes, on #620); PR #623 base retargeted.
  Hidden kraft deploy = roles=controller,balancer + profile=testing; OpenSearch now -n 2.
  Spread REJECTS `-abend` with `-debug` (fixed Makefile test-debug -> `-vv -debug`).
  `-reuse` keeps VM, state in `.spread-reuse.yaml`; cleanup `spread -discard` (implies reuse).
  Run 3: tmux `tutorial-test`, `script -f` log tutorial-run-3.log, `SPREAD="spread -reuse"`.
  Test still deploys Charmhub 4/stable rev 273 -> add/remove brokerid=103 expected `invalid brokerid`.
  When grepping spread logs for "error:", the MATCH() helper line false-matches; use "Error ".
- Fixed-charm runs: CI "Tests" run artifacts include `packed-charm-machine--platform-ubuntu@24.04-amd64`
  (zip -> machine/kafka_ubuntu@24.04-amd64.charm); `gh api .../actions/artifacts/<id>/zip`. No
  charmcraft/sudo on hosts, so use CI artifact. Put .charm in remote checkout (Spread ships it to
  /charmed-kafka) BUT juju snap can't read /charmed-kafka (confinement) -> `cp` to /root first.
  Remote-only (uncommitted) sed of the hidden deploys in docs/tutorial/deploy.md. Run 5 = PR #620
  charm (sha256 6bdcc1f8...), started 01:01 UTC 2026-11-27, log tutorial-run-5.log.
- Run 5 result: deploy OK with PR #620 charm (CC metric topics created). Failed at
  integrate-with-client-applications assert `grep "Message published to topic=TOP-PICK"`:
  kafka-test-app edge rev 18-21 starts `python3 -m charms.kafka.v0.client` with SYSTEM python
  -> /tmp/*_producer.err `No module named 'kafka'`, .log empty, unit still "active". Fix =
  canonical/kafka-test-app PR #31 (user's, sys.executable); its CI unit job fails on runner
  Python 3.14 vs pyo3 (main fails too). PR #31 CI packed charm artifact exists (24.04 amd64).
  edge rev 17 (22.04) works but has no venv/bin/python -> breaks docs' $CHARM_DIR/venv/bin/python.
- Run 6 (09:18 UTC 2026-11-27): + kafka-test-app PR #31 charm (artifact 15077627653, sha ef009020...)
  via remote-only sed of both visible `juju deploy kafka-test-app --channel edge` lines
  (integrate-with-client-applications.md, enable-encryption.md) -> cp to /root + local deploy.
  Log tutorial-run-6.log. Remote checkout at 4e41017 (origin has f01e6bb8: docs/.gitignore only).
- Run 6 result: stages 1-5 PASS (test-app #31 fixed producer asserts). Failed use-kafka-connect ETL
  check: opensearch-connect-integrator UNASSIGNED, connector never created. Cause: integrator builds
  `connection.url = f"https://{endpoints}"` (canonical/template-connect-integrator examples/opensearch.py)
  -> with #621's `opensearch -n 2` endpoints "a:9200,b:9200" -> 2nd URL has no scheme -> Connect 400
  "Invalid value b:9200 for configuration connection.url". 1 unit worked (run 2). Filed
  canonical/template-connect-integrator#35 (bug + repro); untested fix idea posted as a comment.
- Commit a19329a7 (pushed): single OpenSearch unit + note on expected `blocked` replica status;
  hidden checks: retry until both integrators RUNNING (600s), opensearch status active OR
  blocked-replica assert, retry+assert >=6 hits after insert. jq filters validated in VM.
  Run 7 started 13:02 UTC, log tutorial-run-7.log; prep script ~/prep-run7.sh re-applies the
  host-only seds (VM name, #620 kafka charm, #31 test-app charm) after `git reset --hard`.
  Known risk: run 2 rebalance failed when opensearch-connect-integrator blocked after add-unit.
- Run 7 RESULT: 8/8 PASS, EXIT=0 (13:02-15:16). Gaps the test doesn't assert: (1) after
  `rebalance mode=remove dryrun=false brokerid=103` + 510s wait, broker 103 STILL had 66 partitions
  (docs say must be empty); end state OK because charm drains departing broker on remove-unit
  (broker.py reconcile_autobalance / storage-detaching wait). (2) encryption stage: 0 "Message
  published to topic=HOT-TOPIC" lines, DNS lookup failed for ":9093" (empty host). (3) RAM peak
  13.8 GiB (rebalance), 11.6 GiB (connect) vs docs "12 GB". VM kept by -reuse.
  Diag trick: write script locally, scp + `multipass transfer` into VM, run with `sudo -i bash`.
- Run 7 gaps ROOT-CAUSED (repro model `investigate` in test VM, 2026-11-27 18:00-18:36):
  (1) Rebalance: remove works (~1 min, 103 empty), but BalancerOperator._on_config_changed runs on
  update-status and emits `add` for ANY broker with 0 partitions -> 103 refilled at next
  update-status (~2-5 min). kraft leader stays `waiting: awaiting completion of rebalance task`
  until next update-status, so await-idle after the action ALWAYS crosses it -> assert there fails.
  remove-unit is still safe: storage-detaching blocks until charm drains broker. Docs line 19
  ("not automatically redistributed") is wrong with balancer running. Same code on main.
  (2) TLS: kafka-test-app uses tls_certificates_interface v1 (LIBPATCH 12); self-signed-certificates
  1/stable rejects CSR (`certificate_signing_requests.0.ca Field required`) -> no /tmp/ca.pem ->
  producer FileNotFoundError at start. Guard `tls == "enabled"` compares bool to str. Kafka 9093
  fine: s_client verify 0 on all brokers; with CA copied in, producer published 20/20.
  Empty-host `:9093` entries are harmless (leader publishes endpoints before peers write ip-<rel>).
- Filed canonical/kafka-test-app#32 (TLS cert exchange broken, label bug), body diff-verified.
  Minimal repro (no Kafka) confirmed edge rev 18 AND #31 build. Draft /tmp/issue-test-app-tls.md.
  Rebalance issue draft /tmp/issue-kafka-rebalance.md; clean repro log ~/tmp-inv/repro2-stream.txt.
- VERIFIED 2026-11-27 (juju 3.6.29, non-tty): `juju run` exits 0 even when the action FAILS
  ("Action id N failed: ..."). So tutorial `retry_until_success ... juju run ... rebalance` readiness
  retries pass on first try even if CC not ready (repro2: add then moved 0). Needs fixing in tests
  (e.g. check output for "failed"/use `--format json` status).
- Clean repro2 (model rebalance-repro): add failed (CC not ready) but broker 103 still got 22
  partitions at next update-status (auto-add of empty broker). repro3 = remove then poll, same model.
- repro3 (rebalance-repro, 19:57-20:10): remove moved 22 -> 103=0; update_status 19:59:57 on
  kraft/2 -> "Reblance event mode=add broker_id=103" 20:00:11 -> 103=22 by 20:00:58. Draft
  /tmp/issue-kafka-rebalance.md -> POSTED as canonical/kafka-operator#626 (label bug), diff-verified.
  Models still in VM: rebalance-repro (kafka x4, kraft x3); tls-repro destroyed.
- 2026-11-27 22:57 Run 8: PUBLISHED charms only, local commits e637833d..70ec8220 (RAM 16 GB,
  run_action helper, ch3/ch5 log checks hidden with MyST `%` comments, ch7 auto add/drain path).
  Host checkout on branch run8 from ~/tutorial-run8.bundle (prep ~/prep-run8.sh); local charms
  moved to ~/charms-backup. Log ~/kafka-tutorial-ci-test/tutorial-run-8.log, tmux tutorial-test.
  User wants LOW token use: report in chat only, no long polling.
- Post-mortem after model destroyed: controller container /var/log/juju/logsink.log keeps unit
  logs (INFO+) and audit.log has every juju CLI command with timestamps.
- Diagnose host after the fact: `sar -u ALL/-B/-n DEV -f /var/log/sysstat/sa26` (guest%, paging,
  tap traffic) + journal; write large outputs to ~/ (on /home), not /tmp on full root.
- spread buffers allocate-script output until it finishes; wait with
  `tail -f log | grep -m1 "Allocation results"` instead of sleep.
- Job logs: `gh run view --log` returned empty; `gh api repos/O/R/actions/jobs/<id>/logs` works.
- 2026-12-24 live stage 7/8 run on user's `kafka-tutorial-vm` (Dec deployment, juju 3.6.29 agents):
  snapshot `etl` = end of stage 6. opensearch-connect-integrator "Integrator not ready" = kafka-connect
  fetched plugin before integrator REST API was up (never retried); FIX: remove-relation, wait until
  gone (else "dying, not yet removed"), integrate again -> RUNNING in ~4 min.
  Recording: my-ubuntu ~/rec/tut/rec.sh (tmux 170x31 + `asciinema rec -i 2`, paste via
  `tmux paste-buffer -p` = bracketed paste, waits for VM prompt); VM ~/check.sh (status/p103/wait).
  add-unit: auto-add first fails (CC NPE: broker 103 not in capacity config), CC restarts, 103 got
  partitions ~11 min after add-unit.
  Root cause of stuck integrator = docs' "wait 10 s" (integrator collect-status: maintenance until
  plugin server healthy, then blocked "Integrator not ready to start"). Local commit 91b7c1b8: wait
  for `blocked`; OpenSearch 2/stable rev 435 msg "...shards are unassigned, consider scaling up your
  application." (assert regex accepts both); removal statuses; equal-scores rebalance sentence.
  remove-unit: 68 partitions held ~7 min, drained in ~1 min, unit `blocked` "needs KRaft controller"
  briefly, gone ~9 min. kraft leader `waiting: awaiting completion of rebalance task` is STALE (set
  after wait_for_task returns, cleared by next hook). Full rebalance 3 brokers: 0 moves, 100 -> 100.
  Integrator rev 18 shows "Task Status: TaskStatus.RUNNING" (enum format). Snapshot `rebalance` =
  end of stage 7. Demo builders /tmp/castana/build_live.py (777/888.cast) + build_stage6.py.
  Bash single-line paste redraw = `\r` + `\x1b[C`xN (not only `\x08`): cut there when parsing.
- Demo pipeline: `bash /tmp/castana/make_demos.sh` = build_demo.py + build_stage6.py + build_live.py
  -> built/ -> retime.py (one continuous 4 Dec run: per-stage shift, 60 s between stages; stage 7
  IP swap .33<->.34 restored; stage 6 op numbers 13/14, 15/16 + synthesized "Last login" line).
  Raw casts are REAL time (header timestamp + t matches juju status). Never retime demo/ in place.
  Leaders: multipass snapshots need a stopped VM -> Juju re-elects leaders per stage; retime.py pins
  kafka/0* + kraft/2* (stage 2's) and stage 7 `juju ssh kafka/leader` "Connection to 10.6.78.103 closed".
- OpenSearch rev 434-437 (2/stable since 2026-12-03) status text comes from
  canonical/opensearch-single-kernel-library v2.0.12 statuses.py; the charm's own docs still show
  the old "not assigned, please scale your application up" text.
- 2026-12-04: generic Spread parts of #623 split into PR #631 (izmalk:ci/spread-generic-fixes -> main,
  6 commits): IP fix, test-debug no -abend, memory-monitor.sh, collect-logs.sh via debug-each +
  Spread `artifacts: [logs]` (no trailing slash) + `-artifacts=.spread-artifacts`, CI tarball upload.
  Spread skips artifact fetch + restore under -abend. Dec 1 scheduled run failed on runner network
  (snap download/TLS), not zone1; Nov 1 run is the zone1 one. Fork PRs: no CI runs until approved.
