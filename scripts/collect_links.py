#!/usr/bin/env python3
"""
collect_links.py — GitHub 저장소에서 문서 파일 URL만 뽑아 줄바꿈 하나로 구분해 출력합니다.

NotebookLM의 "웹사이트" 소스 입력창에 그대로 붙여넣을 수 있는 텍스트가 산출물입니다.
번호, 불릿, 설명은 붙이지 않습니다. 요약 정보는 stderr로 나가므로 stdout만
파이프하면 순수 URL 목록만 남습니다.

기본 출력은 사람이 보는 HTML 페이지 주소(github.com/.../blob/...)입니다. NotebookLM은
text/plain·text/markdown 응답을 웹사이트 소스로 받지 못하고 전부 오류 처리하므로
raw.githubusercontent.com 주소를 기본값으로 쓰지 않습니다.

사용법:
    python collect_links.py https://github.com/owner/repo
    python collect_links.py https://github.com/owner/repo --path docs --format raw
    python collect_links.py https://github.com/owner/repo/tree/main/docs
    python collect_links.py https://github.com/owner/repo --ext md,mdx,rst --limit 50

인증(선택):
    GITHUB_TOKEN 환경변수를 설정하면 rate limit이 시간당 60회에서 5000회로 늘어납니다.
    익명 요청은 공용 IP에서 쉽게 소진됩니다.

의존성: 표준 라이브러리만 사용합니다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"

DEFAULT_EXTS = ["md", "mdx", "rst", "txt"]

# 산출물의 모든 줄이 만족해야 하는 형태. 마크다운 문법이 섞이면 여기서 걸립니다.
BARE_URL_RE = re.compile(r"^https?://[^\s<>\[\]()\"'`]+$")

# 경로에 이 조각이 들어가면 문서로 보지 않습니다.
EXCLUDE_DIR_PARTS = {
    "node_modules", "vendor", "dist", "build", "target",
    ".git", ".github", "__pycache__", "site-packages",
    "fixtures", "testdata", "test-data", "__snapshots__",
    "test", "tests", "__tests__", "e2e", "cypress", "eval-docs",
    "locale", "locales",
}

# 파일명이 이것과 정확히 일치하면 기본 제외 (--include-license로 되살림)
LICENSE_FILES = {
    "LICENSE.md", "LICENSE.txt", "LICENCE.md", "COPYING.md", "NOTICE.md",
    "CODE_OF_CONDUCT.md", "SECURITY.md", "SUPPORT.md", "GOVERNANCE.md",
    "PULL_REQUEST_TEMPLATE.md", "ISSUE_TEMPLATE.md", "AUTHORS.md",
}

# i18n 중복본: README.ko.md, README.zh-CN.md, index.ja.md ...
I18N_RE = re.compile(
    r"\.(ko|ja|zh|zh-cn|zh-tw|zh-hans|zh-hant|es|fr|de|pt|pt-br|ru|it|tr|vi|id|hi|ar|pl|nl|uk|th)\."
    r"(md|mdx|rst|txt)$",
    re.IGNORECASE,
)

# 정렬 우선순위: 낮을수록 앞. NotebookLM은 소스 순서가 읽기 순서가 됩니다.
ORDER_RULES = [
    (10, lambda p: p.lower() in ("readme.md", "readme.mdx", "readme.rst", "readme.txt")),
    (20, lambda p: re.search(r"(^|/)(install|installation|setup|getting[-_]?started|quickstart|quick[-_]start)",
                             p, re.IGNORECASE) is not None),
    (30, lambda p: re.search(r"(^|/)(docs?|guides?|tutorials?)/", p, re.IGNORECASE) is not None),
    (40, lambda p: re.search(r"(^|/)(reference|references|api|spec|syntax|schema)",
                             p, re.IGNORECASE) is not None),
    (60, lambda p: re.search(r"(^|/)(changelog|history|releases?|migration|upgrading|contributing)",
                             p, re.IGNORECASE) is not None),
]
DEFAULT_ORDER = 50  # 위 어디에도 안 걸리는 나머지 문서 (CLAUDE.md, SKILL.md 등)


def die(msg: str, code: int = 1) -> None:
    print(f"오류: {msg}", file=sys.stderr)
    sys.exit(code)


def api_get(url: str) -> dict:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "gemini-notebook-br-link",
    })
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 403 and "rate limit" in e.read().decode("utf-8", "ignore").lower():
            die("GitHub API rate limit에 걸렸습니다. GITHUB_TOKEN 환경변수를 설정하고 다시 시도하세요.")
        if e.code == 404:
            die(f"저장소나 브랜치를 찾을 수 없습니다: {url}")
        die(f"GitHub API 요청 실패 ({e.code}): {url}")
    except urllib.error.URLError as e:
        die(f"네트워크 오류: {e.reason}")
    return {}


def parse_repo_url(url: str) -> tuple[str, str, str | None, str | None]:
    """https://github.com/owner/repo[/tree/branch[/sub/path]] → (owner, repo, branch, subpath)"""
    m = re.match(
        r"^(?:https?://)?(?:www\.)?github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?"
        r"(?:/tree/([^/\s]+)((?:/[^\s]*)?))?/?$",
        url.strip(),
    )
    if not m:
        die(f"GitHub 저장소 URL 형식이 아닙니다: {url}")
    owner, repo, branch, sub = m.groups()
    subpath = sub.strip("/") if sub else None
    return owner, repo, branch, subpath


def default_branch(owner: str, repo: str) -> str:
    data = api_get(f"{API}/repos/{owner}/{repo}")
    # main이라 단정하지 않습니다. master, trunk, develop인 저장소가 흔합니다.
    return data.get("default_branch") or "main"


def fetch_tree(owner: str, repo: str, branch: str) -> list[dict]:
    data = api_get(f"{API}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1")
    if data.get("truncated"):
        print("경고: 저장소가 커서 파일 목록이 잘렸습니다. --path로 범위를 좁히세요.", file=sys.stderr)
    return [n for n in data.get("tree", []) if n.get("type") == "blob"]


def is_doc(path: str, exts: list[str]) -> bool:
    return any(path.lower().endswith("." + e.lower().lstrip(".")) for e in exts)


def excluded(path: str, include_license: bool, keep_i18n: bool) -> str | None:
    """제외 사유를 반환합니다. 통과하면 None."""
    parts = path.split("/")
    for part in parts[:-1]:
        if part in EXCLUDE_DIR_PARTS:
            return f"{part}/ 하위"
    name = parts[-1]
    if not include_license and (name.upper() in {f.upper() for f in LICENSE_FILES}
                                or name.upper() in {"LICENSE", "LICENCE", "COPYING", "NOTICE"}):
        return "라이선스·부수 문서"
    if not keep_i18n and I18N_RE.search(name):
        return "번역본"
    return None


def sort_key(path: str) -> tuple[int, int, int, str]:
    # 같은 순위 안에서는 얕은 경로 → 디렉터리별 README → 알파벳 순.
    readme_first = 0 if path.rsplit("/", 1)[-1].lower().startswith("readme") else 1
    for rank, rule in ORDER_RULES:
        if rule(path):
            return (rank, path.count("/"), readme_first, path.lower())
    return (DEFAULT_ORDER, path.count("/"), readme_first, path.lower())


def build_urls(owner: str, repo: str, branch: str, path: str, fmt: str) -> list[str]:
    raw = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
    page = f"https://github.com/{owner}/{repo}/blob/{branch}/{path}"
    if fmt == "raw":
        return [raw]
    if fmt in ("page", "blob"):
        return [page]
    return [page, raw]


def main() -> None:
    ap = argparse.ArgumentParser(
        description="GitHub 저장소의 문서 링크만 줄바꿈으로 구분해 출력합니다 (NotebookLM 입력용).",
    )
    ap.add_argument("repo_url", help="예: https://github.com/owner/repo")
    ap.add_argument("--format", choices=["page", "blob", "raw", "both"], default="page",
                    help="URL 형식 (기본 page — NotebookLM이 받는 HTML 페이지 주소. "
                         "raw는 text/plain이라 소스 추가에 실패합니다)")
    ap.add_argument("--path", default=None, help="이 하위 경로만 수집 (예: docs)")
    ap.add_argument("--branch", default=None, help="브랜치 지정 (기본: 저장소 기본 브랜치)")
    ap.add_argument("--ext", default=",".join(DEFAULT_EXTS),
                    help=f"확장자 (기본 {','.join(DEFAULT_EXTS)})")
    ap.add_argument("--limit", type=int, default=None, help="상위 N개만")
    ap.add_argument("--min-size", type=int, default=100,
                    help="이 바이트 미만의 껍데기 파일 제외 (기본 100)")
    ap.add_argument("--include-license", action="store_true",
                    help="LICENSE·CODE_OF_CONDUCT 같은 부수 문서 포함")
    ap.add_argument("--keep-i18n", action="store_true",
                    help="README.ko.md 같은 번역본도 포함")
    args = ap.parse_args()

    owner, repo, url_branch, url_subpath = parse_repo_url(args.repo_url)
    branch = args.branch or url_branch or default_branch(owner, repo)
    subpath = (args.path or url_subpath or "").strip("/")

    exts = [e.strip() for e in args.ext.split(",") if e.strip()]
    nodes = fetch_tree(owner, repo, branch)

    kept: list[tuple[str, int]] = []
    dropped: dict[str, int] = {}

    for node in nodes:
        path = node["path"]
        if subpath and not path.startswith(subpath + "/") and path != subpath:
            continue
        if not is_doc(path, exts):
            continue
        reason = excluded(path, args.include_license, args.keep_i18n)
        if reason:
            dropped[reason] = dropped.get(reason, 0) + 1
            continue
        size = node.get("size", 0)
        if size and size < args.min_size:
            dropped["내용 없는 껍데기 파일"] = dropped.get("내용 없는 껍데기 파일", 0) + 1
            continue
        kept.append((path, size))

    kept.sort(key=lambda item: sort_key(item[0]))

    if args.limit and len(kept) > args.limit:
        dropped[f"--limit {args.limit} 초과분"] = len(kept) - args.limit
        kept = kept[: args.limit]

    if not kept:
        print("문서 파일을 찾지 못했습니다. --path나 --ext를 확인하세요.", file=sys.stderr)
        sys.exit(2)

    # 출력 직전 검증 — 대괄호·괄호·공백이 섞인 줄은 절대 내보내지 않습니다.
    # (마크다운 링크 문법이 산출물에 새어 들어가는 것을 막는 마지막 방어선입니다.)
    urls = [u for path, _ in kept for u in build_urls(owner, repo, branch, path, args.format)]
    bad = [u for u in urls if not BARE_URL_RE.match(u)]
    if bad:
        die(f"순수 URL이 아닌 항목이 있어 출력을 중단합니다: {bad[0]}")

    for url in urls:
        print(url)

    # 요약은 stderr로 — stdout은 붙여넣기용 순수 URL만 유지합니다.
    total_bytes = sum(s for _, s in kept)
    print(f"\n총 {len(kept)}개 문서 (브랜치 {branch}, 약 {total_bytes // 1024}KB).", file=sys.stderr)
    if dropped:
        detail = ", ".join(f"{k} {v}개" for k, v in sorted(dropped.items()))
        print(f"제외: {detail}", file=sys.stderr)
    if args.format in ("raw", "both"):
        print("주의: raw URL은 text/plain으로 응답해 NotebookLM 소스 추가가 실패할 수 있습니다. "
              "사용자에게 넘길 목록은 --format page 를 쓰세요.", file=sys.stderr)
    if len(kept) > 50:
        print("주의: NotebookLM은 노트북당 소스 50개가 한도입니다. --limit 50으로 나누거나 "
              "주제별로 노트북을 분리하세요.", file=sys.stderr)


if __name__ == "__main__":
    main()
