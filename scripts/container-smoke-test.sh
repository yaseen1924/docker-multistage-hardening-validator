#!/usr/bin/env bash
set -euo pipefail

IMAGE_TAG="${1:-secure-fastapi:ci}"

echo "Verifying container executes as non-root UID..."
CONTAINER_UID="$(docker run --rm --entrypoint id "${IMAGE_TAG}" -u)"
if [[ "${CONTAINER_UID}" -eq 0 ]]; then
  echo "FAIL: container must not run as root (UID 0)" >&2
  exit 1
fi
echo "PASS: non-root UID ${CONTAINER_UID}"

CONTAINER_NAME="smoke-check-$$"
trap 'docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true' EXIT

docker run -d --rm --name "${CONTAINER_NAME}" --read-only --tmpfs /tmp -p 18080:8080 "${IMAGE_TAG}" >/dev/null

for _ in $(seq 1 15); do
  if curl -fsS http://127.0.0.1:18080/healthz >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

STATUS_JSON="$(curl -fsS http://127.0.0.1:18080/healthz)"
echo "Health endpoint response: ${STATUS_JSON}"

HEADERS="$(curl -fsS -D - -o /dev/null http://127.0.0.1:18080/api/v1/info)"
echo "${HEADERS}" | grep -qi "X-Content-Type-Options: nosniff"
echo "${HEADERS}" | grep -qi "X-Frame-Options: DENY"
echo "PASS: container smoke tests and security header verification succeeded."
