#!/bin/bash
# Drive an asciinema recording in a detached 170x31 tmux session on my-ubuntu.
#   rec.sh start FILE.cast      start recording (host shell, then `multipass shell`)
#   rec.sh run 'CMD' [TIMEOUT]  paste CMD (bracketed paste, like a copy from the docs),
#                               press Enter, wait for the VM prompt (default 900 s)
#   rec.sh answer 'TEXT' 'WAIT_FOR' [TIMEOUT]  wait for WAIT_FOR on screen, type TEXT + Enter
#   rec.sh keys KEY...          send raw keys (e.g. C-c)
#   rec.sh screen               print the visible screen
#   rec.sh stop                 Ctrl+D out of the VM and the recording
set -u
S=rec
VM_PROMPT='ubuntu@kafka-tutorial-vm:~$'

last_line() { tmux capture-pane -p -t "$S" | sed '/^[[:space:]]*$/d' | tail -n 1; }

wait_for_prompt() {
  local timeout=${1:-900} start=$SECONDS stable=0
  while (( SECONDS - start < timeout )); do
    if [[ "$(last_line)" == "$VM_PROMPT"* && "$(last_line)" =~ \$[[:space:]]*$ ]]; then
      (( ++stable >= 2 )) && { echo "prompt after $((SECONDS - start)) s"; return 0; }
    else
      stable=0
    fi
    sleep 1
  done
  echo "TIMEOUT after ${timeout} s; screen:"; tmux capture-pane -p -t "$S" | tail -n 15
  return 1
}

case "$1" in
  start)
    cd ~/rec/222 || exit 1
    [[ -e "$2" ]] && { echo "$2 exists"; exit 1; }
    tmux new-session -d -s "$S" -x 170 -y 31 "TERM=xterm-256color asciinema rec -i 2 $2"
    sleep 3
    tmux send-keys -t "$S" -l 'multipass shell kafka-tutorial-vm'
    tmux send-keys -t "$S" Enter
    wait_for_prompt 60
    ;;
  send)
    # paste CMD and press Enter without waiting (for commands that ask for input)
    tmux set-buffer -b cmd -- "$2"
    tmux paste-buffer -p -d -b cmd -t "$S"
    sleep 0.7
    tmux send-keys -t "$S" Enter
    ;;
  runfile)
    # like run, but the command text comes from a file (multi-line commands)
    exec "$0" run "$(cat "$2")" "${3:-900}"
    ;;
  run)
    tmux set-buffer -b cmd -- "$2"
    tmux paste-buffer -p -d -b cmd -t "$S"
    sleep 0.7
    tmux send-keys -t "$S" Enter
    sleep 2
    wait_for_prompt "${3:-900}"
    ;;
  answer)
    start=$SECONDS
    until tmux capture-pane -p -t "$S" | grep -qF -- "$3"; do
      (( SECONDS - start > ${4:-120} )) && { echo "no '$3' on screen"; exit 1; }
      sleep 1
    done
    sleep 1
    tmux send-keys -t "$S" -l -- "$2"
    sleep 0.5
    tmux send-keys -t "$S" Enter
    sleep 2
    wait_for_prompt "${5:-900}"
    ;;
  keys)
    shift
    tmux send-keys -t "$S" "$@"
    ;;
  screen)
    tmux capture-pane -p -t "$S"
    ;;
  stop)
    tmux send-keys -t "$S" C-d
    sleep 3
    tmux send-keys -t "$S" C-d
    sleep 3
    tmux has-session -t "$S" 2>/dev/null && echo "session still running" || echo "recording stopped"
    ;;
esac
