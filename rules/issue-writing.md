# 이슈 작성

이슈 본문은 구현 Agent와 리뷰 Agent가 함께 보는 작업 계약서다. 본문에 없는 요구는 전달되지 않는다.

## 쓰기 전에

- 같은 문제를 다룬 열린 이슈가 있는지 확인한다. 있으면 새로 만들지 않는다.
- 한 PR로 끝낼 수 있는 크기로 나눈다. 수정 파일 1~3개가 적당하다.
- 공개 저장소의 작업이므로 비밀값, 개인정보, 공개 전 취약점의 재현 방법을 적지 않는다.

## 형식

제목은 무엇이 문제인지 한국어 한 줄로 쓴다. 본문의 제목은 아래 철자와 순서를 그대로 쓴다.

```markdown
## Context
무엇이 문제인지. 근거 파일과 줄 번호, 재현 방법이나 측정값

## Expected Behavior
고친 뒤의 동작

## Acceptance Criteria
- [ ] 코드 변경만 읽고 참·거짓을 판단할 수 있는 문장

## Scope
- In scope: `backend/app/pipelines/agents/collector.py`, `backend/tests/test_collector.py`
- Out of scope: 건드리면 안 되는 곳

## Constraints
지켜야 할 조건. 없으면 (없음)

## Verification
`uv run --locked --directory backend pytest -q tests/test_collector.py`

## Open Questions
(없음)
```

## 항목별 규칙

**Acceptance Criteria**
- 2~4개로 쓴다.
- "테스트가 통과한다"처럼 실행해야 알 수 있는 조건은 Verification에 적는다.
- "더 좋게", "적절히"처럼 판정할 수 없는 표현을 쓰지 않는다.

**Scope**
- `In scope:` 한 줄에 모든 경로를 백틱으로 감싸 적는다. 워크플로가 이 줄을 읽어 수정 권한을 정한다.
- 이 줄의 백틱에는 경로만 넣는다.
- 폴더는 끝에 `/`를 붙인다. 필요한 파일만 좁게 적는다.
- [수정 범위](scope.md)의 허용 경로 안에서만 적는다.

**Constraints**
- 기존 테스트를 고쳐야 하면 `기존 테스트 수정 허용: 파일, 테스트 이름, 이유`를 적는다. 적지 않으면 Agent는 기존 테스트를 고칠 수 없다.

**Verification**
- [검증](verification.md)에 있는 명령을 쓴다.

**Open Questions**
- 사람의 결정이 꼭 필요할 때만 적는다. 내용이 있으면 자동 구현이 시작하지 않는다.
- 질문이 없으면 `(없음)`만 적는다.

## 라벨

| 라벨 | 뜻 |
|---|---|
| `agent` | 자동 구현 대상. Todo에 있으면 시작된다 |
| `human` | 사람이 직접 맡는다. `agent`와 함께 있어도 자동 구현을 시작하지 않는다 |
| `agent-discovered` | 탐색 Agent가 만든 GitHub 이슈 |

## 탐색 Agent

- 코드를 고치지 않고 이슈만 제안한다.
- 파일과 줄 번호로 근거를 댈 수 있는 문제만 올린다. 한 번에 최대 2개다.
- 새 의존성이 필요하거나 금지 경로를 고쳐야 하는 문제는 제안하지 않는다.
- 올릴 문제가 없으면 만들지 않고 이유를 남긴다.
