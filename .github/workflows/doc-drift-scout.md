---
# 이 파일을 고치면 gh aw compile을 실행하고 .lock.yml을 함께 커밋한다.
description: "매주 문서와 실제 API가 어긋난 곳을 찾아 이슈를 제안한다"

on:
  schedule: weekly on friday around 9am   # UTC 기준. 한국 시간으로 18시 전후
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
  - name: Export OpenAPI spec
    run: |
      out=/tmp/gh-aw/agent; mkdir -p "$out"
      uv run --locked --directory backend python -c "import json; from app.main import app; print(json.dumps(app.openapi(), ensure_ascii=False, indent=2))" \
        > "$out/openapi.json" 2> "$out/openapi-error.txt" || true
      ls -la "$out"

safe-outputs:
  create-issue:
    title-prefix: "[doc-drift] "
    labels: [agent-discovered, doc-drift]
    max: 2
    deduplicate-by-title: 3

timeout-minutes: 20
max-turns: 40
max-ai-credits: 100   # 실행당 최대 $1
---

# 문서 불일치 탐색

문서의 설명과 코드의 실제 동작이 다른 곳을 찾아 이슈를 **최대 2개** 제안한다.

## 입력

- `/tmp/gh-aw/agent/openapi.json`: 앱이 실제로 노출하는 API. 비어 있으면 `openapi-error.txt`에 이유가 있다
- 문서: `docs/`와 `backend/docs/`의 `.md`. `docs/legal/`은 제외한다
- 코드: `backend/app/`, 그리고 API를 부르는 `frontend/systems/`

## 비교할 것

1. 한쪽에만 있는 엔드포인트
2. 요청 필드의 이름, 타입, 범위, 기본값
3. 응답 상태 코드와 필드
4. 정렬 순서, 페이지 크기 같은 동작 규칙
5. 프론트엔드가 기대하는 요청·응답과 실제 API

## 어느 쪽을 고칠지

- `backend/docs/scraps.md`는 스크랩 API의 기준이다. 코드가 다르면 코드를 고치는 이슈로 만든다.
- 그 밖의 설명 문서가 코드와 다르면 문서를 고치는 이슈로 만든다.
- 어느 쪽이 맞는지 알 수 없으면 Open Questions에 질문을 적는다. 사람이 답하기 전에는 구현하지 않는다.

Context에 문서와 코드의 파일:줄을 나란히 적는다.
