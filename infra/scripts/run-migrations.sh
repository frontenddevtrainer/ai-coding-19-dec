#!/usr/bin/env bash
# Run the migration job with a new image and wait for the result.
# Usage: run-migrations.sh <resource-group> <job-name> <image>
# Set MIGRATION_POLL_ATTEMPTS and MIGRATION_POLL_INTERVAL (seconds) to change the wait.
set -euo pipefail

resource_group="$1"
job_name="$2"
image="$3"

az containerapp job update \
  --name "$job_name" --resource-group "$resource_group" --image "$image" --output none

execution="$(az containerapp job start \
  --name "$job_name" --resource-group "$resource_group" --query name --output tsv)"
echo "Started migration execution: ${execution}"

# Default: 60 x 10 seconds. The job has its own timeout of 600 seconds.
attempts="${MIGRATION_POLL_ATTEMPTS:-60}"
interval="${MIGRATION_POLL_INTERVAL:-10}"

for _ in $(seq 1 "$attempts"); do
  status="$(az containerapp job execution show \
    --name "$job_name" --resource-group "$resource_group" \
    --job-execution-name "$execution" --query properties.status --output tsv)"
  case "$status" in
    Succeeded)
      echo "Migrations finished."
      exit 0
      ;;
    Failed | Stopped | Degraded)
      echo "Migration execution ended with status: ${status}" >&2
      exit 1
      ;;
  esac
  sleep "$interval"
done

echo "Migration execution did not finish in time." >&2
exit 1
