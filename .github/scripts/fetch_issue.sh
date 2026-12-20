#!/usr/bin/env bash
# Linear 이슈 본문을 파일로 받는다. 사용: fetch_issue.sh NB-12 <출력 파일>
set -euo pipefail
response=$(mktemp)
jq -n --arg id "$1" '{query: "query($id: String!) { issue(id: $id) { identifier title description } }", variables: {id: $id}}' \
  | curl -sSf --retry 3 https://api.linear.app/graphql \
      -H "Content-Type: application/json" -H "Authorization: $LINEAR_API_KEY" --data @- > "$response"
jq -e '.data.issue.description' "$response" > /dev/null \
  || { echo "::error::Linear에서 $1 본문을 가져오지 못했다: $(jq -c '.errors[0].message // "이슈 없음"' "$response")"; exit 1; }
jq -r '.data.issue | "# \(.identifier) \(.title)\n\n\(.description)"' "$response" > "$2"
