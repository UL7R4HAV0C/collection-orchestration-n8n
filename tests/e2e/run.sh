#!/usr/bin/env bash
# Isolated end-to-end suite for the n8n workflows.
#
#   tests/e2e/run.sh                 start the stack, run every test, remove the stack
#   tests/e2e/run.sh -k happy -x     extra arguments go to pytest
#   tests/e2e/run.sh up              start the stack and leave it running (for debugging)
#   tests/e2e/run.sh down            remove the stack
#   tests/e2e/run.sh smoke           only the stack checks (starts, imports, activates, fake works)
#   tests/e2e/run.sh noagent         only the tests that need a stack without FIELD_AGENT_PHONE
#
# A plain run (no extra arguments) is two passes, one stack at a time: every test with FIELD_AGENT_PHONE set,
# then a fresh stack with FIELD_AGENT_PHONE empty for the tests marked no_agent_env.
#
# Needs: docker with the compose plugin, python3 with pytest, openssl. Images used: postgres:16,
# n8nio/n8n:2.20.6, python:3.13-slim. Nothing leaves the machine: the stack has no internet route.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"
project="collections-e2e"
mode="test"
case "${1:-}" in
  up|down|smoke|noagent) mode="$1"; shift ;;
esac

dc() { docker compose -p "$project" -f "$here/docker-compose.yml" --env-file "$here/build/vars.env" "$@"; }

remove_stack() {
  if [ -f "$here/build/vars.env" ]; then
    dc down -v --remove-orphans --timeout 5 >/dev/null 2>&1 || true
  fi
  # a crashed earlier run may have left containers without a build dir
  for c in postgres n8n fake gate; do docker rm -f -v "collections-e2e-$c" >/dev/null 2>&1 || true; done
  docker network rm "${project}_internal" "${project}_edge" >/dev/null 2>&1 || true
}

if [ "$mode" = "down" ]; then remove_stack; echo "[e2e] removed"; exit 0; fi

command -v docker >/dev/null || { echo "docker not found" >&2; exit 2; }
python3 -c "import pytest" 2>/dev/null || { echo "pytest is missing: pip install pytest" >&2; exit 2; }

# Starts a fresh stack (the old one is removed first) and waits until n8n has activated every workflow.
# FIELD_AGENT_PHONE for the stack comes from E2E_FIELD_AGENT_PHONE (see prepare.py).
start_stack() {
  remove_stack
  # the values of an earlier pass were exported into this shell; docker compose would prefer them to the new file
  if [ -f "$here/build/vars.env" ]; then
    while IFS='=' read -r name _; do unset "$name"; done < <(grep -E '^[A-Za-z_][A-Za-z0-9_]*=' "$here/build/vars.env")
  fi
  python3 "$here/prepare.py"

  echo "[e2e] starting the stack (project $project)"
  dc up -d --quiet-pull 2>&1 | tail -n 20
  # Docker Desktop leaves the shell with a stale working directory after bind mounts are set up
  cd "$here"

  # shellcheck disable=SC1091
  set -a; . "$here/build/vars.env"; set +a
  echo "[e2e] waiting for n8n (first start runs migrations, imports and publishes the workflows)"
  local ready=""
  for _ in $(seq 1 240); do
    if docker exec collections-e2e-n8n test -f /tmp/boot-done 2>/dev/null \
       && curl -fsS "http://127.0.0.1:${E2E_N8N_PORT}/healthz" 2>/dev/null | grep -q ok; then ready=1; break; fi
    if [ "$(docker inspect -f '{{.State.Running}}' collections-e2e-n8n 2>/dev/null)" != "true" ]; then break; fi
    sleep 1
  done
  if [ -z "$ready" ]; then
    echo "[e2e] n8n did not become ready; its log:" >&2
    docker logs --tail 60 collections-e2e-n8n >&2 || true
    return 1
  fi

  # n8n activates the published workflows a little after it starts listening
  local want
  want=$(ls "$here"/../../n8n/workflows/*.json | wc -l)
  for _ in $(seq 1 60); do
    [ "$(docker logs collections-e2e-n8n 2>&1 | grep -c 'Activated workflow')" -ge "$want" ] && break
    sleep 1
  done
}

# run_pass <label> <pytest arguments...>: a fresh stack, then pytest against it. Returns pytest's exit code.
run_pass() {
  local label="$1"; shift
  echo "[e2e] pass: $label"
  start_stack || return 1
  local rc
  set +e
  python3 -m pytest "$@"
  rc=$?
  set -e
  if [ "$rc" -ne 0 ]; then
    mkdir -p "$here/build/logs"
    docker logs collections-e2e-n8n > "$here/build/logs/n8n-$label.log" 2>&1 || true
    docker logs collections-e2e-fake > "$here/build/logs/fake-$label.log" 2>&1 || true
    echo "[e2e] pass $label failed; n8n and fake logs are in tests/e2e/build/logs (removed with the next run)"
  fi
  return "$rc"
}

if [ "$mode" = "up" ]; then
  start_stack || exit 1
  echo "[e2e] stack is up: n8n http://127.0.0.1:${E2E_N8N_PORT}  fake control http://127.0.0.1:${E2E_FAKE_PORT}/__control/health"
  echo "[e2e] run the tests with: python3 -m pytest $here ; remove with: $here/run.sh down"
  exit 0
fi

trap 'echo "[e2e] removing the stack"; remove_stack' EXIT
rm -rf "$here/build/logs"

rc=0
case "$mode" in
  smoke)   run_pass smoke "$here/test_00_stack.py" "$@" || rc=$? ;;
  noagent) E2E_FIELD_AGENT_PHONE="" run_pass noagent "$here" -m no_agent_env "$@" || rc=$? ;;
  *)
    run_pass main "$here" "$@" || rc=$?
    if [ "$#" -eq 0 ]; then
      # the tests that need FIELD_AGENT_PHONE empty (rule 6: a missing staff number means no message)
      E2E_FIELD_AGENT_PHONE="" run_pass noagent "$here" -m no_agent_env || { r=$?; [ "$rc" -eq 0 ] && rc=$r; }
    fi ;;
esac
exit "$rc"
