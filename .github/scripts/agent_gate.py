"""Agent 워크플로의 관문. Agent의 보고가 아니라 이슈, 정책, git의 사실로 판단한다.

워크플로는 PR 브랜치가 아니라 main의 이 파일을 실행한다.
"""
import argparse
import fnmatch
import json
import os
import pathlib
import re
import subprocess
import sys

PATH_PATTERN = re.compile(r"[A-Za-z0-9_.\-/]+(\*\*|\*)?")
NO_QUESTIONS = ("없음", "(없음)", "none", "n/a")
BACKEND_TOOLS = ["Bash(uv run --locked --directory backend pytest *)"]
FRONTEND_TOOLS = [
    "Bash(node --test frontend/tests/*)",
    "Bash(npm --prefix frontend exec -- tsc --noEmit -p frontend)",
    "Bash(npm --prefix frontend run lint)",
]
GIT_TOOLS = ["Bash(git add *)", "Bash(git commit *)", "Bash(git status *)", "Bash(git diff *)", "Bash(git log *)"]


class Stop(Exception):
    """자동으로 진행할 수 없어 사람에게 넘긴다."""


def read(path):
    return pathlib.Path(path).read_text(encoding="utf-8")


def load(path, default=None):
    try:
        return json.loads(read(path))
    except (OSError, json.JSONDecodeError):
        return default


def save(path, data):
    pathlib.Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def git(*args):
    done = subprocess.run(["git", "-c", "core.quotepath=false", *args], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def lines(text):
    return [line for line in text.splitlines() if line]


# ---------- 정책과 범위 ----------
def policy_list(policy, key):
    found = re.search(rf"^{key}:[^\n]*\n((?:[ \t]+-[^\n]*(?:\n|\Z))+)", policy, re.M)
    items = [re.sub(r"\s+#.*$", "", item).strip().strip("\"'") for item in re.findall(r"-\s+([^\n]+)", found.group(1))] if found else []
    if not items:
        raise RuntimeError(f"정책 파일에 {key}가 없다")
    return items


def under(path, root):
    root = root.rstrip("/")
    return path == root or path.startswith(root + "/")


def denied(path, deny):
    return any(under(path, d) or fnmatch.fnmatchcase(path, d) for d in deny)


def in_scope(path, globs, deny):
    return any(fnmatch.fnmatchcase(path, g) for g in globs) and not denied(path, deny)


def section(body, name):
    found = re.search(rf"^#+\s*\**\s*{re.escape(name)}\s*\**\s*$(.*?)(?=^#+\s|\Z)", body, re.M | re.S | re.I)
    return found.group(1) if found else None


def parse_scope(body, policy):
    allow, deny = policy_list(policy, "allowed_edit_roots"), policy_list(policy, "denied_edit_paths")
    line = next((l for l in (section(body, "Scope") or "").splitlines() if re.search(r"in scope", l, re.I)), "")
    paths = re.findall(r"`([^`]+)`", line)
    if not paths:
        raise Stop("Scope의 In scope 줄에서 백틱으로 감싼 경로를 찾지 못했다")
    globs = []
    for path in paths:
        # 이 값은 Claude 권한 규칙에 들어간다. 괄호나 쉼표를 허용하면 권한을 끼워 넣을 수 있다
        if not PATH_PATTERN.fullmatch(path) or ".." in path or path.startswith(("/", "./")):
            raise Stop(f"허용할 수 없는 경로 형식이다: {path[:100]}")
        glob = path + "**" if path.endswith("/") else path
        if "*" not in glob and pathlib.Path(glob).is_dir():
            glob += "/**"
        base = re.split(r"/?\*", glob)[0]
        if not any(under(base, root) for root in allow):
            raise Stop(f"허용 경로 밖이다: {path}")
        if denied(base, deny):
            raise Stop(f"금지 경로다: {path}")
        globs.append(glob)
    return globs, deny


def check_issue(body):
    for name in ("Acceptance Criteria", "Scope", "Verification", "Open Questions"):
        if section(body, name) is None:
            raise Stop(f"이슈에 {name} 절이 없다")
    questions = [l.strip(" -*\t") for l in section(body, "Open Questions").splitlines()]
    questions = [q for q in questions if q and q.lower() not in NO_QUESTIONS]
    if questions:
        raise Stop("답하지 않은 Open Questions가 있다: " + " / ".join(questions)[:300])


def tool_rules(globs, deny, root=""):
    backend = any(under(g, "backend/app") or under(g, "backend/tests") for g in globs)
    frontend = any(under(g, "frontend") for g in globs)
    # 상대 경로 규칙은 Claude의 현재 폴더를 기준으로 맞춘다. cd backend 뒤에는 backend/backend/...로 풀려
    # 허용한 파일도 쓸 수 없게 된다. 저장소 경로를 받으면 //로 시작하는 절대 경로로 고정한다
    at = f"/{root.rstrip('/')}/" if root else ""
    allowed = [f"Edit({at}{g})" for g in globs] + (BACKEND_TOOLS if backend else []) + (FRONTEND_TOOLS if frontend else []) + GIT_TOOLS
    # 이번 범위 안에 있는 금지 경로만 넣는다. 나머지는 허용 목록에 없어 이미 고칠 수 없다
    inside = [d for d in deny if any(fnmatch.fnmatchcase(d, g) for g in globs)]
    blocked = [rule for d in inside for rule in (f"Edit({at}{d})", f"Edit({at}{d}/**)")]
    return {"edit": globs, "allowed": ",".join(allowed), "disallowed": ",".join(blocked), "backend": backend, "frontend": frontend}


# ---------- 구현 ----------
def claude_report(path):
    raw = load(path, {}) or {}
    out = raw.get("structured_output") or {}
    cost = raw.get("total_cost_usd") or 0
    failure = raw.get("subtype") if raw.get("subtype") not in (None, "success") else None
    return out, cost, failure


def change_problems(base, globs, deny, skip=()):
    problems = []
    dirty = git("status", "--porcelain")
    if dirty:
        problems.append("커밋하지 않은 변경이 있다: " + dirty[:200])
    # 이름을 바꾼 파일은 옛 경로도 본다
    touched = lines(git("diff", "--name-only", "--no-renames", base, "HEAD"))
    outside = [f for f in touched if f not in skip and not in_scope(f, globs, deny)]
    if outside:
        problems.append("수정 범위 밖의 파일을 바꿨다: " + ", ".join(outside)[:500])
    return problems, touched


def implement_result(claude, scope, deny, base):
    out, cost, failure = claude_report(claude)
    reasons = []
    if failure:
        reasons.append(f"Claude가 끝내지 못했다({failure})")
    if out.get("status") != "completed":
        reasons.append(f"Claude 보고가 {out.get('status') or '없음'}이다")
    if int(git("rev-list", "--count", f"{base}..HEAD")) < 1:
        reasons.append("새 커밋이 없다")
    reasons += change_problems(base, scope["edit"], deny)[0]
    summary = (out.get("summary") or "")[:1500]
    if reasons:
        return {"status": "stopped", "reason": "; ".join(reasons) + (f"\n\nClaude 요약: {summary}" if summary else ""), "cost_usd": cost}
    return {"status": "ready_to_push", "reason": "", "cost_usd": cost}


# ---------- 수리 ----------
def repair_items(review, globs, deny, base):
    """넘길 항목을 고른다. 범위 밖 변경은 Claude에게 맡기지 않고 main 상태로 되돌릴 목록에 넣는다."""
    items, revert = [], []
    changed = lines(git("diff", "--name-only", "--no-renames", base, "HEAD"))
    for f in [f for f in review.get("findings", []) if f.get("severity") in ("critical", "high")]:
        path = f.get("file")
        if path in changed and not in_scope(path, globs, deny):
            revert.append(path)
            continue
        items.append({"id": f"F{len(items) + 1}", "kind": "finding",
                      **{k: f.get(k) for k in ("severity", "rule", "file", "line", "description", "suggestion")}})
    for a in [a for a in review.get("acceptance_criteria", []) if a.get("status") == "unmet"]:
        items.append({"id": f"A{len(items) + 1}", "kind": "unmet_acceptance_criterion",
                      "criterion": a.get("criterion"), "evidence": a.get("evidence")})
    return items, sorted(set(revert))


def revert_files(paths, base, issue):
    for path in paths:
        exists = subprocess.run(["git", "cat-file", "-e", f"{base}:{path}"], capture_output=True).returncode == 0
        if exists:
            git("checkout", base, "--", path)
        else:
            git("rm", "-q", "--", path)
    if paths:
        git("commit", "-q", "-m", f"{issue}: 수정 범위 밖 변경 되돌림")


def repair_result(claude, items, scope, deny, start, reverted, ran):
    out, cost, failure = claude_report(claude) if ran else ({}, 0, None)
    answers = out.get("responses") or []
    answered = {a.get("id") for a in answers}
    fixed = [a["id"] for a in answers if a.get("action") == "fixed"]
    disputed = [a["id"] for a in answers if a.get("action") == "disputed"]
    commits = int(git("rev-list", "--count", f"{start}..HEAD"))
    reasons = []
    if ran:
        if failure:
            reasons.append(f"Claude가 끝내지 못했다({failure})")
        if out.get("status") != "completed":
            reasons.append(f"Claude 보고가 {out.get('status') or '없음'}이다")
        missing = [i["id"] for i in items if i["id"] not in answered]
        if missing:
            reasons.append("답하지 않은 항목이 있다: " + ", ".join(missing))
        if fixed and commits <= (1 if reverted else 0):
            reasons.append("고쳤다고 했지만 새 커밋이 없다")
    elif not reverted:
        reasons.append("고칠 항목을 찾지 못했다. 리뷰 결과나 CI 로그를 받지 못했을 수 있다")
    reasons += change_problems(start, scope["edit"], deny, reverted)[0]
    summary = (out.get("summary") or "")[:1500]
    note = f"\n\nClaude 요약: {summary}" if summary else ""
    if reasons:
        return {"status": "stopped", "reason": "; ".join(reasons) + note, "cost_usd": cost}
    if commits < 1:
        why = f"지적을 모두 반박했다: {', '.join(disputed)}" if disputed else "고칠 것이 없다고 판단했다"
        return {"status": "paused", "reason": why + note, "cost_usd": cost}
    return {"status": "ready_to_push", "reason": "", "cost_usd": cost}


# ---------- 리뷰 ----------
def final_verdict(review):
    rank = {"APPROVE": 0, "NEEDS_HUMAN": 1, "CHANGES_REQUESTED": 2}
    findings, criteria = review["findings"], review["acceptance_criteria"]
    blocking = sum(f["severity"] in ("critical", "high") for f in findings)
    unmet = sum(a["status"] == "unmet" for a in criteria)
    unsure = sum(f["severity"] == "medium" for f in findings) + sum(a["status"] == "unknown" for a in criteria)
    if not criteria:
        computed = "NEEDS_HUMAN"
    elif blocking + unmet:
        computed = "CHANGES_REQUESTED"
    else:
        computed = "NEEDS_HUMAN" if unsure else "APPROVE"
    # 리뷰어의 판정과 계산이 다르면 더 엄격한 쪽을 쓴다
    verdict = max(review["verdict"], computed, key=rank.__getitem__)
    return {"verdict": verdict, "blocking": blocking, "unmet": unmet}


def review_comment(review, verdict, sha, issue):
    cell = lambda text: str(text).replace("\n", " ").replace("|", "\\|")
    out = [f"## Codex 리뷰: {verdict}", "", f"커밋 `{sha[:7]}`, 이슈 {issue}", "", review["summary"], "",
           "| Acceptance Criteria | 판정 | 근거 |", "|---|---|---|"]
    out += [f"| {cell(a['criterion'])} | {a['status']} | {cell(a['evidence'])} |" for a in review["acceptance_criteria"]]
    if review["findings"]:
        out += ["", "### 지적"]
    for f in review["findings"]:
        where = f["file"] + (f":{f['line']}" if f["line"] else "")
        out += [f"- **[{f['severity']}]** (규칙 {f['rule']}) `{where}` {f['description']}", f"  - 제안: {f['suggestion']}"]
    return "\n".join(out) + "\n"


# ---------- 명령 ----------
def output(**values):
    target = os.environ.get("GITHUB_OUTPUT")
    text = "".join(f"{k}={str(v).lower() if isinstance(v, bool) else v}\n" for k, v in values.items())
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text, end="")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["scope", "implement", "repair-prepare", "repair", "review", "guard"])
    p.add_argument("--dir", type=pathlib.Path, help="이슈, 정책, 결과 파일이 있는 작업 폴더")
    p.add_argument("--policy", default=None)
    p.add_argument("--base")
    p.add_argument("--issue")
    p.add_argument("--sha", default="")
    p.add_argument("--files")
    p.add_argument("--root", default="", help="저장소 절대 경로. 수정 규칙을 이 경로에 고정한다")
    a = p.parse_args(argv)
    d = a.dir
    policy = read(a.policy or d / "policy.yaml") if a.command != "review" else ""

    if a.command == "scope":
        body = read(d / "issue.md")
        try:
            check_issue(body)
            globs, deny = parse_scope(body, policy)
        except Stop as stop:
            save(d / "result.json", {"status": "stopped", "reason": str(stop), "cost_usd": 0})
            print(f"::warning::{stop}")
            return output(ok=False)
        rules = tool_rules(globs, deny, a.root)
        save(d / "scope.json", rules)
        print("수정 허용 경로:", ", ".join(globs))
        return output(ok=True, backend=rules["backend"], frontend=rules["frontend"])

    if a.command == "guard":
        hits = [f for f in lines(read(a.files)) if denied(f, policy_list(policy, "denied_edit_paths"))]
        for f in hits:
            print(f"::error::Agent PR이 금지 경로를 바꿨다: {f}")
        return sys.exit(1) if hits else print("금지 경로 변경 없음")

    if a.command == "review":
        review = load(d / "codex.json")
        result = final_verdict(review)
        (d / "comment.md").write_text(review_comment(review, result["verdict"], a.sha, a.issue), encoding="utf-8")
        save(d / "review-result.json", {**review, "codex_verdict": review["verdict"], **result, "reviewed_commit": a.sha})
        save(d / "result.json", {"status": "reviewed", "reason": "", **result, "summary": review["summary"][:500]})
        return output(verdict=result["verdict"])

    deny, scope = policy_list(policy, "denied_edit_paths"), load(d / "scope.json")
    if a.command == "implement":
        result = implement_result(d / "claude.json", scope, deny, a.base)
    elif a.command == "repair-prepare":
        review = load(d / "review-result.json", {}) or {}
        merge_base = git("merge-base", "origin/main", "HEAD")
        items, revert = repair_items(review, scope["edit"], deny, merge_base)
        revert_files(revert, merge_base, a.issue)
        save(d / "items.json", items)
        save(d / "reverted.json", revert)
        return output(needed=bool(items) or (d / "ci-failure.log").exists())
    else:
        result = repair_result(d / "claude.json", load(d / "items.json", []), scope, deny, a.base,
                               load(d / "reverted.json", []), (d / "claude.json").exists())
    save(d / "result.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    output(status=result["status"])


if __name__ == "__main__":
    main()
