# 검증

## 명령

저장소 루트에서 아래 형식 그대로 실행한다. `cd`나 `&&`로 이어 붙이지 않는다.

| 대상 | 명령 |
|---|---|
| 백엔드 전체 테스트 | `uv run --locked --directory backend pytest -q` |
| 백엔드 일부 테스트 | `uv run --locked --directory backend pytest -q tests/test_scraps.py` |
| 프론트 전체 테스트 | `node --test frontend/tests/*.test.cjs` |
| 프론트 일부 테스트 | `node --test frontend/tests/scrap-status.test.cjs` |
| 프론트 타입 검사 | `npm --prefix frontend exec -- tsc --noEmit -p frontend` |
| 프론트 lint | `npm --prefix frontend run lint` |

백엔드 테스트 경로는 `backend` 기준이다.

## 커밋 전에 실행할 것

| 바꾼 곳 | 실행할 것 |
|---|---|
| `backend/` | 백엔드 전체 테스트 |
| `frontend/` | 프론트 전체 테스트, 타입 검사, lint |
| 문서만 | 없음. 문서에 적은 명령을 바꿨다면 그 명령을 실행 |

이슈에 Verification이 있으면 그 명령도 실행한다.

## 테스트 작성

- 네트워크, 실제 DB, 실제 Claude API를 호출하지 않는다. 가짜 응답을 쓴다.
- 오늘 날짜에 따라 결과가 바뀌지 않게 시각을 고정한다.
- 자동 실행은 기존 테스트의 기대값을 바꾸거나 테스트를 삭제·skip하지 않는다. 이슈의 Constraints가 파일과 테스트 이름을 적어 허용한 경우만 예외다.
- 대화형에서 기존 테스트를 고치면 이유를 보고한다.

## 실패했을 때

- 내 변경 때문이면 고친다.
- 변경 전부터 실패했거나 환경 문제라면 테스트를 우회하지 말고, 명령과 오류를 보고한다.
- 실패를 감추려고 lint 규칙, 타입 검사, CI 설정을 완화하지 않는다.

## 자동으로 확인할 수 없는 것

화면 모양, 기기 동작, 실제 로그인, 실제 뉴스 수집, DB 적용 결과는 위 명령으로 확인되지 않는다. 관련 변경이면 확인하지 못했다고 보고에 적는다.
