# 수정 범위

자동 실행에서 고칠 수 있는 파일은 **이슈의 In scope이면서, 허용 경로 안에 있고, 금지 경로가 아닌** 파일이다. 세 조건을 모두 만족해야 한다.

워크플로는 같은 목록을 [실행 정책](../agents/policies/execution.yaml)에서 읽는다. 경로를 바꿀 때 두 파일을 함께 고친다.

## 허용 경로

- `backend/app/`
- `backend/tests/`
- `backend/docs/`
- `frontend/app/`
- `frontend/components/`
- `frontend/constants/`
- `frontend/systems/`
- `frontend/tests/`
- `docs/`

## 금지 경로

허용 경로 안에 있거나 이슈에 적혀 있어도 고치지 않는다.

| 이유 | 경로 |
|---|---|
| Agent 규칙과 자동화 | `.github/`, `agents/`, `rules/`, `AGENTS.md`, `CLAUDE.md` |
| 의존성 | `backend/pyproject.toml`, `backend/uv.lock`, `backend/requirements.txt`, `frontend/package.json`, `frontend/package-lock.json` |
| 배포와 빌드 | `backend/Dockerfile`, `backend/fly.toml`, `frontend/app.json`, `frontend/eas.json`, `frontend/plugins/` |
| DB | `supabase/` |
| 인증과 계정 | `backend/app/core/auth.py`, `backend/app/routes/account.py`, `frontend/systems/account.tsx` |
| 법적 문서 | `docs/legal/`, `frontend/constants/legal.ts`, `frontend/resources/privacy-policy.json` |

이 파일을 고쳐야 해결된다면 고치지 말고, 파일과 이유를 적어 멈춘다.

## 대화형 작업

사용자가 요청하면 위 경로도 고칠 수 있다. 다음은 그때도 지킨다.

- 요청에 없는 금지 경로를 고쳐야 하면 먼저 알린다.
- 이미 적용했을 수 있는 마이그레이션 파일은 고치지 않고 새 파일을 추가한다.
- 개인정보처리방침은 `docs/legal/newbe-privacy-policy-draft.txt`를 고친 뒤 `npm --prefix frontend run sync:privacy-policy`로 앱에 반영한다. 생성된 JSON을 직접 고치지 않는다.
- 작업 시작 전부터 있던 커밋되지 않은 변경은 사용자의 것이다. 되돌리거나 함께 커밋하지 않는다.
