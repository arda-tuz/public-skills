#!/usr/bin/env bash
# Starts and stops the application for the demonstration, always from the same prepared data, so that a
# rehearsal and the real run begin in the same state. Adapt the two functions to the project.
#
#   APP_TOKEN=<test value> demo.sh start     put the prepared data back, start, wait until ready
#   demo.sh stop                             stop, put the prepared data back
#
# The sign-in value is a test value made for the run and comes from the environment; it is not written here.
set -euo pipefail
PORT=8080
DATA=./demo-data
PREPARED=./demo-data-prepared.tgz

stop() {
  pkill -f "[q]ueue-simulator.jar" || true
  rm -rf "$DATA" && tar xzf "$PREPARED"
}

case "${1:-}" in
  start)
    : "${APP_TOKEN:?APP_TOKEN is not set}"
    stop
    APP_TOKEN="$APP_TOKEN" nohup java -jar queue-simulator.jar --data-dir="$DATA" --port="$PORT" > /dev/null 2>&1 &
    for i in $(seq 1 60); do
      case "$(curl -s -m 2 "http://localhost:$PORT/health" || true)" in *'"UP"'*) echo "ready after about $((i * 2)) s"; exit 0 ;; esac
      sleep 2
    done
    echo "not ready after 120 s" >&2; exit 1 ;;
  stop) stop; echo "stopped, prepared data restored" ;;
  *) echo "usage: demo.sh start|stop" >&2; exit 2 ;;
esac
