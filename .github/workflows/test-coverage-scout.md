---
# 이 파일을 고치면 gh aw compile을 실행하고 .lock.yml을 함께 커밋한다.
description: "매주 테스트 커버리지를 측정해 테스트 추가 이슈를 제안한다"

on:
  schedule: weekly on wednesday around 9am   # UTC 기준. 한국 시간으로 18시 전후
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
  - name: Measure coverage
    run: |
      out=/tmp/gh-aw/agent; mkdir -p "$out"
      uv run --locked --directory backend --with pytest-cov==7.1.0 pytest -q --cov=app --cov-branch \
        --cov-report=term-missing:skip-covered --cov-report=json:"$out/coverage.json" > "$out/coverage.txt" 2>&1 || true
      tail -n 30 "$out/coverage.txt"

safe-outputs:
  create-issue:
    title-prefix: "[coverage] "
    labels: [agent-discovered, coverage]
    max: 2
    deduplicate-by-title: 3

timeout-minutes: 20
max-turns: 40
max-ai-credits: 100   # 실행당 최대 $1
---

# 테스트 커버리지 탐색

백엔드에서 **테스트가 없어 위험한 동작**을 찾아 테스트 추가 이슈를 **최대 2개** 제안한다.

## 입력

- `/tmp/gh-aw/agent/coverage.txt`: 파일별 커버리지와 실행되지 않은 줄
- `/tmp/gh-aw/agent/coverage.json`: 같은 내용의 JSON
- 테스트가 실패했다면 그 실패는 CI가 맡는다. 이슈로 만들지 않는다.

## 고르는 기준

1. 숫자보다 실행되지 않은 줄이 하는 일을 본다. 오류 처리, 경계값, 상태 전이, 사용자 데이터 제한이 우선이다.
2. `backend/tests/`의 기존 방식으로 추가할 수 있는 것을 고른다. 실제 네트워크나 외부 API를 부르는 테스트는 제안하지 않는다.
3. 테스트만 추가하면 되는 것을 고른다. 앱 코드도 고쳐야 하면 이유를 Context에 적고 Scope에 그 파일을 넣는다.

Context에 대상 파일의 커버리지, 실행되지 않은 줄 번호, 그 줄이 하는 일을 적는다. Acceptance Criteria는 "`backend/tests/test_x.py`에 ○○를 확인하는 테스트가 있다"처럼 변경만 읽고 판단할 수 있게 쓴다.
