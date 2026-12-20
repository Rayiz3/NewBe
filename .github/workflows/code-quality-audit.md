---
# 이 파일을 고치면 gh aw compile을 실행하고 .lock.yml을 함께 커밋한다.
description: "매주 코드 품질을 점검해 개선 이슈를 제안한다"

on:
  schedule: weekly on monday around 9am   # UTC 기준. 한국 시간으로 18시 전후
  workflow_dispatch:

if: vars.AGENTS_PAUSED != 'true'

permissions:
  contents: read
  issues: read

engine: codex
model: gpt-6.1-sol

imports:
  - shared/discovery-rules.md

tools:
  github:
    toolsets: [repos, issues]

# Agent를 실행하기 전에 도구로 먼저 측정해 결과 파일만 넘긴다
steps:
  - name: Set up uv
    uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
    with:
      version: "0.11.5"
      enable-cache: false
  - name: Set up Node
    uses: actions/setup-node@v7
    with:
      node-version: 24
  - name: Run linters
    run: |
      out=/tmp/gh-aw/agent; mkdir -p "$out"
      uvx ruff@0.15.8 check backend/app --output-format=concise > "$out/ruff.txt" 2>&1 || true
      npm --prefix frontend ci > "$out/npm.txt" 2>&1
      npm --prefix frontend run lint > "$out/eslint.txt" 2>&1 || true
      wc -l "$out"/*.txt

safe-outputs:
  create-issue:
    title-prefix: "[quality] "
    labels: [agent-discovered, quality]
    max: 2
    deduplicate-by-title: 3

timeout-minutes: 20
max-turns: 40
max-ai-credits: 100   # 실행당 최대 $1
---

# 코드 품질 점검

`backend/app/`과 `frontend/`의 코드를 점검해, 고칠 가치가 있는 문제를 **최대 2개** 제안한다.

## 입력

- `/tmp/gh-aw/agent/ruff.txt`: 백엔드 린트 결과
- `/tmp/gh-aw/agent/eslint.txt`: 프론트엔드 린트 결과

## 우선순위

1. 예외를 삼키거나 잘못된 HTTP 상태 코드를 돌려주는 코드
2. 사용자 데이터를 다루면서 검증된 `user_id`로 제한하지 않은 쿼리. 악용할 수 있으면 공통 규칙의 비공개 항목으로 다룬다
3. 같은 로직이 두 곳 이상에 복사된 코드 (5줄 이상)
4. 한 함수가 너무 많은 일을 하는 경우 (40줄 이상이고 분기 깊이 3 이상)
5. 린트 결과 중 실제 버그가 될 수 있는 것

테스트 코드의 스타일, 이름이나 따옴표 같은 취향 차이는 제외한다. Context에 왜 지금 고칠 가치가 있는지 한 줄로 적는다.
