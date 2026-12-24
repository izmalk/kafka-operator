#!/bin/bash
# Inside kafka-tutorial-vm: finish re-adding the opensearch-connect-integrator <->
# kafka-connect relation (removal already requested). Logs to ~/fix-integrator.log.
set -u
exec > >(tee -a ~/fix-integrator.log) 2>&1
ts() { date -u +%H:%M:%S; }
app_msg() { juju status --format json 2>/dev/null | jq -r ".applications[\"$1\"][\"application-status\"] | \"\(.current): \(.message // \"\")\""; }
related() {
  juju status --relations --format json 2>/dev/null \
    | jq -e '.applications["kafka-connect"].relations["connect-client"] // []
             | map(.["related-application"]) | index("opensearch-connect-integrator")' >/dev/null
}

echo "$(ts) [run 2] waiting for the old relation to be gone"
while related; do sleep 10; done
echo "$(ts) relation gone"
sleep 20
until juju integrate opensearch-connect-integrator kafka-connect; do
  echo "$(ts) integrate failed, retrying in 15 s"
  sleep 15
done
echo "$(ts) relation added"
for i in $(seq 1 60); do
  sleep 20
  s=$(app_msg opensearch-connect-integrator)
  echo "$(ts) $s"
  case "$s" in *RUNNING*) echo "$(ts) DONE"; exit 0 ;; esac
done
echo "$(ts) TIMEOUT"
exit 1
