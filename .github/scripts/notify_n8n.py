"""Actions의 결과를 서명해 n8n에 보낸다.

알림만 별도 job에서 보낸다. n8n이 꺼져 있어 실패하면 watchdog이 이 job만 다시 실행하므로 Agent 비용이 다시 들지 않는다.
"""
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request

ATTEMPTS, DELAY = 5, 20


def payload(env):
    try:
        result = json.loads(env.get("RESULT") or "")
    except json.JSONDecodeError:
        result = {"status": env["FALLBACK_STATUS"], "reason": "워크플로가 결과를 남기지 못하고 끝났다"}
    if result.get("status") == "ready_to_push":   # push나 PR 생성에서 실패하면 이 상태로 남는다
        result.update(status="failed", reason="검사는 통과했지만 push나 PR 생성에 실패했다")
    body = {"reason": "", "cost_usd": 0, "pr_number": 0, "pr_url": "", "round": 0, **result}
    for name in ("pr_number", "round"):
        if env.get(name.upper()):
            body[name] = int(env[name.upper()])
    for name in ("pr_node_id", "head_sha"):
        if env.get(name.upper()):
            body[name] = env[name.upper()]
    body.update(kind=env["KIND"], issue_id=env["ISSUE_ID"], repo=env["GITHUB_REPOSITORY"], gh_run_id=env["GITHUB_RUN_ID"],
                run_url=f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']}")
    return body


def send(url, secret, body):
    data = json.dumps({**body, "sent_at": int(time.time() * 1000)}, ensure_ascii=False).encode()
    signature = hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()
    request = urllib.request.Request(url, data, {"Content-Type": "application/json", "X-Callback-Signature": signature,
                                                 "ngrok-skip-browser-warning": "1", "User-Agent": "newbe-actions"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.status


def main():
    env = os.environ
    body = payload(env)
    print(json.dumps(body, ensure_ascii=False, indent=2))
    url, secret = env.get("N8N_CALLBACK_URL"), env.get("N8N_CALLBACK_SECRET")
    if not url or not secret:
        sys.exit("::error::N8N_CALLBACK_URL 또는 N8N_CALLBACK_SECRET이 없다")
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return print("전송 완료:", send(url, secret, body))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            # 주소가 로그에 남지 않게 종류만 적는다
            print(f"전송 실패 {attempt}/{ATTEMPTS}: {getattr(error, 'code', type(error).__name__)}")
            if attempt < ATTEMPTS:
                time.sleep(DELAY)
    sys.exit("::error::n8n에 결과를 보내지 못했다. n8n이 켜지면 watchdog이 이 job을 다시 실행한다")


if __name__ == "__main__":
    main()
