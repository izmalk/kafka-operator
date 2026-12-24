#!/bin/bash
# Inside kafka-tutorial-vm: re-add the opensearch-connect-integrator <-> kafka-connect
# relation, so kafka-connect fetches the plugin again (the first fetch raced the
# integrator's REST API on 2026-12-04 and was never retried). Logs to ~/fix-integrator.log.
set -u
exec > >(tee -a ~/fix-integrator.log) 2>&1
ts() { date -u +%H:%M:%S; }
app_msg() { juju status --format json | jq -r ".applications[\"$1\"][\"application-status\"] | \"\(.current): \(.message // \"\")\""; }

echo "$(ts) start: $(app_msg opensearch-connect-integrator)"
juju remove-relation opensearch-connect-integrator kafka-connect
until ! juju status --relations --format json | jq -e '.applications["kafka-connect"].relations["connect-client"] // [] | index("opensearch-connect-integrator")' >/dev/null; do
  sleep 10
done
echo "$(ts) relation removed"
sleep 30
juju integrate opensearch-connect-integrator kafka-connect
echo "$(ts) relation added"
for i in $(seq 1 60); do
  sleep 20
  s=$(app_msg opensearch-connect-integrator)
  echo "$(ts) $s"
  case "$s" in *RUNNING*) echo "$(ts) DONE"; exit 0 ;; esac
done
echo "$(ts) TIMEOUT"
exit 1
