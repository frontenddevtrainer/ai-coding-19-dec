#!/usr/bin/env bash
# Model ke JSON findings se GitHub "create a review" API ka payload banata hai.
# Usage: build-review.sh <findings.json> <changes.diff> <head-sha> <model>
set -euo pipefail

findings_file="$1"
diff_file="$2"
head_sha="$3"
model="$4"

# GitHub sirf diff hunk ke andar ki lines par comment leta hai. Ek bhi galat line
# poora review reject karwa deti hai, isliye baaki findings summary mein jaati hain.
hunks="$(awk '
  /^\+\+\+ / { path = substr($0, 7); sub(/\t$/, "", path) }
  /^@@ / {
    split(substr($3, 2), range, ",")
    count = (range[2] == "") ? 1 : range[2]
    if (count > 0) printf "%s\t%d\t%d\n", path, range[1], range[1] + count - 1
  }
' "$diff_file")"

jq --arg hunks "$hunks" --arg head_sha "$head_sha" --arg model "$model" '
  ($hunks | split("\n") | map(select(. != "") | split("\t")
    | {path: .[0], start: (.[1] | tonumber), end: (.[2] | tonumber)})) as $ranges
  | def is_in_diff: . as $finding
      | any($ranges[]; .path == $finding.path and .start <= $finding.line and $finding.line <= .end);
    def text: "**\(.severity)**\(if .rule then " (\(.rule))" else "" end): \(.problem)\n\nSuggested fix: \(.fix)";
    (.findings | map(select(is_in_diff))) as $inline
  | (.findings | map(select(is_in_diff | not))) as $general
  | {
      commit_id: $head_sha,
      event: "COMMENT",
      body: (
        "## Summary\n\(.summary)\n\n"
        + (if .findings == [] then "No findings.\n\n"
           else "Findings: \(.findings | length). Comments on lines: \($inline | length).\n\n" end)
        + (if $general == [] then ""
           else "## Findings outside the diff\n"
             + ($general | map("- `\(.path):\(.line)` \(text | gsub("\n\n"; " "))\n") | add) + "\n" end)
        + "---\n_Automatic review by \($model). It does not replace a human review._"
      ),
      comments: ($inline | map({path, line, side: "RIGHT", body: text}))
    }
' "$findings_file"
