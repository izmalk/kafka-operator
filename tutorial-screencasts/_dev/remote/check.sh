#!/bin/bash
# Out-of-band (not recorded) state check, run inside kafka-tutorial-vm.
#   check.sh status      compact app/unit status
#   check.sh p103        number of partitions on broker 103
#   check.sh mem         free memory
case "$1" in
  status)
    date -u +%H:%M:%S
    juju status --format json 2>/dev/null | jq -r '
      .applications | to_entries[] |
      "\(.key) [\(.value["application-status"].current): \(.value["application-status"].message // "")]",
      (.value.units // {} | to_entries[] |
       "   \(.key) \(.value["workload-status"].current)/\(.value["juju-status"].current) \(.value["workload-status"].message // "")")'
    ;;
  p103)
    juju ssh kafka/leader sudo -i charmed-kafka.log-dirs --describe \
      --bootstrap-server 10.6.78.103:19093 \
      --command-config '$CONF/client.properties' 2>/dev/null \
      | sed -n '/^{/p' \
      | jq '[.brokers[] | select(.broker == 103) | .logDirs[].partitions[]] | length'
    ;;
  mem)
    free -h | head -2
    ;;
  wait103)
    # poll partitions on broker 103 every 60 s until > 0, max $2 s; log kraft leader events
    start=$SECONDS
    while :; do
      n=$("$0" p103)
      echo "$(date -u +%H:%M:%S) +$((SECONDS - start))s p103=${n:-?}"
      [[ "${n:-0}" =~ ^[0-9]+$ ]] && (( n > 0 )) && { echo DONE; exit 0; }
      (( SECONDS - start > ${2:-2400} )) && { echo TIMEOUT; exit 1; }
      sleep 60
    done
    ;;
  wait)
    # wait until JQ_CONDITION (on `juju status --format json`) is true, max $3 s
    start=$SECONDS
    until juju status --format json 2>/dev/null | jq -e "$2" >/dev/null; do
      (( SECONDS - start > ${3:-1200} )) && { echo "TIMEOUT after $((SECONDS - start)) s"; exit 1; }
      sleep 15
    done
    echo "condition met after $((SECONDS - start)) s"
    ;;
esac
