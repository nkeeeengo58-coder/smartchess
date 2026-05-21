#!/usr/bin/env bash
# check_pc_connection.sh - simple pre-start connectivity check to the PC
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PC_HOST="${PC_HOST:-192.168.11.41}"
PC_PORT="${PC_PORT:-8000}"
RETRIES="${RETRIES:-5}"
SLEEP_SEC="${SLEEP_SEC:-3}"

echo "[SmartChecker] Checking connectivity to PC $PC_HOST:$PC_PORT"
for i in $(seq 1 $RETRIES); do
    if command -v curl >/dev/null 2>&1; then
        if curl --connect-timeout 5 -sS "http://$PC_HOST:$PC_PORT/" >/dev/null 2>&1; then
            echo "[SmartChecker] PC reachable (attempt $i)"
            exit 0
        fi
    else
        # fallback: use nc if available
        if command -v nc >/dev/null 2>&1; then
            if nc -z -w5 "$PC_HOST" "$PC_PORT" >/dev/null 2>&1; then
                echo "[SmartChecker] PC reachable via nc (attempt $i)"
                exit 0
            fi
        fi
    fi
    echo "[SmartChecker] Attempt $i failed, retrying in $SLEEP_SEC seconds..."
    sleep "$SLEEP_SEC"
done

echo "[SmartChecker] Warning: PC $PC_HOST:$PC_PORT not reachable after $RETRIES attempts"
exit 1
