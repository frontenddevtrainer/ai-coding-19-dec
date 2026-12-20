#!/usr/bin/env bash
# Group raw error rows into a short, safe report. Output is JSON on stdout.
# Usage: group-error-logs.sh <console.json> <system.json>
#
# Allowlist: sirf pehle se tay fields bahar jaate hain, aur har field ek pattern se check hota hai.
# Jo pattern se match nahi karta, woh drop ya "[unrecognised]" ho jaata hai.
# Isse log text mein aaya personal data ya instruction agent tak nahi pahunchta.
set -euo pipefail

console_file="$1"
system_file="$2"

# Pehle rows ko normal form mein laao. Har row ka "key" fingerprint ka source hai.
normalised="$(jq -c --slurpfile system "$system_file" '
  def safe($pattern; $max): (. // "") | tostring | if test($pattern) then .[0:$max] else "[unrecognised]" end;
  def frames: [ (.traceback // "") | split("\n")[] | sub("^\\s+"; "")
                | select(test("^File \"[^\"]{1,150}\", line [0-9]+, in [A-Za-z0-9_<>.]{1,60}$")) ] | .[-8:];

  ( .[] | . as $row | ($row.Log | fromjson? // empty) as $entry
    | select($entry | type == "object")
    | select(($entry.level // "") | IN("ERROR", "CRITICAL"))
    | ($entry.exception_type | safe("^[A-Za-z0-9_.]{1,80}$"; 80)) as $exception
    | ($entry.event | safe("^[a-z0-9_.:-]{1,80}$"; 80)) as $event
    | ($entry | frames) as $frames
    | { kind: "app", app: ($row.App | safe("^[a-z0-9-]{1,60}$"; 60)),
        event: $event, exception_type: $exception, frames: $frames,
        time: $row.Time,
        key: ["app", $row.App, $event, $exception, ($frames | last // "")] | join("|") } ),
  ( $system[0][]
    | { kind: "system", app: (.App | safe("^[a-z0-9-]{1,60}$"; 60)),
        revision: (.Revision | safe("^[a-z0-9-]{1,80}$"; 80)),
        type: (.Type | safe("^(Warning|Error)$"; 10)),
        reason: (.Reason | safe("^[A-Za-z0-9_]{1,60}$"; 60)),
        message: ((.Log // "") | tostring | gsub("[^ ]*@[^ ]*"; "[removed]") | .[0:200]),
        time: .Time,
        key: ["system", .App, .Reason, .Type] | join("|") } )
' "$console_file")"

if [[ -z "$normalised" ]]; then
  echo '{"groups":[]}'
  exit 0
fi

# Har key ke liye 8 characters ka fingerprint (sha256).
with_fingerprint=""
while IFS= read -r line; do
  key="$(jq -r '.key' <<<"$line")"
  fingerprint="$(printf '%s' "$key" | shasum -a 256 | cut -c1-8)"
  with_fingerprint+="$(jq -c --arg fp "$fingerprint" 'del(.key) + {fingerprint: $fp}' <<<"$line")"$'\n'
done <<<"$normalised"

jq -s '
  { groups: ( group_by(.fingerprint)
      | map( . as $rows | $rows[0]
             + { count: ($rows | length),
                 first: ($rows | map(.time) | min),
                 last: ($rows | map(.time) | max) }
             | del(.time) )
      | sort_by(-.count) ) }
' <<<"$with_fingerprint"
