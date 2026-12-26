#!/usr/bin/env bash
# Read the error logs of the last N minutes from Log Analytics and write two raw files.
# Usage: collect-error-logs.sh <resource-group> <workspace-name> <minutes> <output-dir>
# Sirf padhta hai. Azure mein kuch change nahi karta.
set -euo pipefail

resource_group="$1"
workspace_name="$2"
minutes="$3"
output_dir="$4"

[[ "$minutes" =~ ^[0-9]+$ ]] || { echo "minutes must be a number" >&2; exit 2; }

workspace_id="$(az monitor log-analytics workspace show \
  --resource-group "$resource_group" --workspace-name "$workspace_name" \
  --query customerId --output tsv)"

mkdir -p "$output_dir"

# App ke JSON logs. Level ERROR ya CRITICAL wali lines hi chahiye.
az monitor log-analytics query --workspace "$workspace_id" --output json --analytics-query "
ContainerAppConsoleLogs_CL
| where TimeGenerated > ago(${minutes}m)
| where Log_s has '\"level\": \"ERROR\"' or Log_s has '\"level\": \"CRITICAL\"'
| project Time=TimeGenerated, App=ContainerAppName_s, Revision=RevisionName_s, Log=Log_s
| take 500" > "$output_dir/console.json"

# Platform ke events: probe fail, image pull fail, replica restart.
az monitor log-analytics query --workspace "$workspace_id" --output json --analytics-query "
ContainerAppSystemLogs_CL
| where TimeGenerated > ago(${minutes}m)
| where Type_s in ('Warning', 'Error')
| project Time=TimeGenerated, App=ContainerAppName_s, Revision=RevisionName_s, Type=Type_s, Reason=Reason_s, Log=Log_s
| take 500" > "$output_dir/system.json"
