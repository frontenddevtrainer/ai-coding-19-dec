#!/usr/bin/env bash
# Check that the gateway, the web app and the API answer after a deploy.
# Usage: smoke-test.sh <gateway-hostname>
# Set SMOKE_TEST_CURL_OPTIONS for extra curl options, for example --insecure for a self-signed certificate.
# Set SMOKE_TEST_ATTEMPTS and SMOKE_TEST_INTERVAL (seconds) to change the retry.
set -euo pipefail

hostname="$1"
# Word splitting is wanted here: the variable holds a list of options.
# shellcheck disable=SC2206
curl_options=(--silent --fail --max-time 10 ${SMOKE_TEST_CURL_OPTIONS:-})

# Default: 30 x 10 seconds. A new gateway needs some minutes to mark the backends as healthy.
attempts="${SMOKE_TEST_ATTEMPTS:-30}"
interval="${SMOKE_TEST_INTERVAL:-10}"

for attempt in $(seq 1 "$attempts"); do
  # Not a pipe into "grep -q": with pipefail the early exit of grep can fail curl.
  health="$(curl "${curl_options[@]}" "https://${hostname}/api/health" || true)"
  if [[ "$health" == *'"status":"ok"'* ]] \
    && curl "${curl_options[@]}" --output /dev/null "https://${hostname}/"; then
    echo "Smoke test passed (attempt ${attempt})."
    exit 0
  fi
  echo "Not ready yet (attempt ${attempt})."
  sleep "$interval"
done

echo "Smoke test failed: https://${hostname} did not answer correctly." >&2
exit 1
