#!/usr/bin/env python3
"""
normalize_links.py — 마크다운 링크 문법이 섞인 텍스트에서 순수 URL만 뽑아
한 줄에 하나씩 출력합니다.

이 스킬의 최대 실패 모드를 막기 위한 스크립트입니다. web_fetch로 README를 읽거나
문서 인덱스를 훑으면 링크가 `[가이드](docs/guide.md)` 같은 **마크다운 문법**과
**상대 경로**로 들어옵니다. 그대로 출력하면 NotebookLM(Gemini Notebook)에 붙여넣을 수
없습니다. 이 스크립트는 그 두 가지를 한 번에 정리합니다.

  1. 마크다운/HTML 링크 문법 해체  → `[문서](url)`, `<url>`, `<a href="url">`, `[id]: url`
  2. 상대 경로 → 절대 URL 변환 → GitHub 저장소든 일반 문서 사이트든 --base 기준으로 해석
  3. **원본 페이지 주소로 통일** — raw → blob, 문서 사이트의 `.md` 트윈 → 확장자 없는 페이지
  4. 최종 검증: 모든 줄이 `^https?://\\S+$` 인지 확인. 아니면 오류로 종료.

사용법:
    # 파이프로
    cat readme_dump.md | python normalize_links.py --base https://github.com/owner/repo

    # 파일로
    python normalize_links.py links.txt --base https://github.com/owner/repo --branch main

    # llms.txt 같은 .md 트윈 인덱스를 원본 페이지 주소로 되돌리기
    python normalize_links.py llms.txt

    # 이미 절대 URL만 있는 목록 정리 (base 불필요)
    python normalize_links.py messy.txt

    # 문서 확장자만 남기기
    python normalize_links.py dump.md --base https://github.com/o/r --only-docs

옵션:
    --base URL        상대 경로 해석 기준. GitHub 저장소 URL 또는 링크를 읽어 온 웹페이지 URL
    --same-site       --base와 같은 사이트(GitHub이면 같은 저장소)의 링크만 남김
    --branch NAME     기본값 main (--base가 /tree/<branch>를 포함하면 그쪽 우선)
    --format page|raw|keep   기본 page. NotebookLM이 받는 HTML 페이지 주소로 통일
    --only-docs       .md/.mdx/.rst/.txt 로 끝나는 URL만 남김
    --keep-anchors    URL 뒤 #fragment 유지 (기본은 제거 후 중복 병합)
    --allow-relative  base가 없어 절대화하지 못한 상대 경로를 조용히 버리지 않고 오류로 알림

의존성: 표준 라이브러리만 사용합니다.
"""

from __future__ import annotations

import argparse
import re
import sys
from urllib.parse import urljoin, urlsplit, urlunsplit

DOC_EXTS = (".md", ".mdx", ".rst", ".txt")

# 최종 산출물이 반드시 만족해야 하는 형태. 대괄호·괄호·꺾쇠·공백이 남아 있으면 실패로 봅니다.
BARE_URL_RE = re.compile(r"^https?://[^\s<>\[\]()\"'`]+$")

# 1) ![alt](url "title") / [text](url "title")  — 마크다운 인라인 링크와 이미지
MD_INLINE_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s<>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
# 2) [id]: url "title"  — 마크다운 참조 정의
MD_REFDEF_RE = re.compile(r"^\s*\[[^\]]+\]:\s*<?([^\s<>]+)>?", re.MULTILINE)
# 3) <a href="url">  — HTML 링크
HTML_HREF_RE = re.compile(r"""<a\s[^>]*href\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
# 4) <https://...>  — 오토링크
# </a> 같은 HTML 닫는 태그는 경로로 보지 않습니다.
AUTOLINK_RE = re.compile(r"<(?!/\w+>)((?:https?://|/|\./|\.\./)[^\s<>]+)>")
# 5) 남은 텍스트에서 맨 URL
BARE_IN_TEXT_RE = re.compile(r"https?://[^\s<>\[\]()\"'`]+")

# 줄 앞머리 장식: "- ", "* ", "1. ", "> ", "+ "
LIST_PREFIX_RE = re.compile(r"^\s*(?:[-*+>]\s+|\d+[.)]\s+)")

SKIP_SCHEMES = ("mailto:", "javascript:", "tel:", "data:")


def die(msg: str, code: int = 1) -> None:
    print(f"오류: {msg}", file=sys.stderr)
    sys.exit(code)


def parse_base(base: str, branch_opt: str | None) -> tuple[str, str | None] | None:
    """--base 를 상대 경로 해석 기준으로 바꿉니다.

    GitHub 저장소: https://github.com/owner/repo[/tree/branch[/sub]] → (raw_root, "owner/repo")
    일반 웹사이트: 링크를 읽어 온 페이지 URL 그대로 → (page_url, None)
    """
    if not base:
        return None
    base = base.strip()
    m = re.match(
        r"^(?:https?://)?(?:www\.)?github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?"
        r"(?:/(?:tree|blob)/([^/\s]+)(?:/[^\s]*)?)?/?$",
        base,
    )
    if m:
        owner, repo, url_branch = m.groups()
        branch = branch_opt or url_branch or "main"
        return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/", f"{owner}/{repo}"
    if not base.startswith(("http://", "https://")):
        die(f"--base 는 http(s):// 로 시작하는 URL이어야 합니다: {base}")
    return base, None


def same_site(url: str, base: str, repo: str | None) -> bool:
    """url 이 --base 와 같은 사이트인지 판정합니다. GitHub이면 같은 저장소만 인정합니다."""
    if repo:
        return bool(re.match(
            rf"^https://(?:github\.com|raw\.githubusercontent\.com)/{re.escape(repo)}/", url))
    host = lambda u: urlsplit(u).netloc.lower().removeprefix("www.")
    return host(url) == host(base)


def strip_trailing_junk(url: str) -> str:
    """문장 끝 구두점과 닫는 괄호가 URL에 붙어 오는 경우를 잘라냅니다."""
    url = url.strip().strip("`\"'")
    while url and url[-1] in ".,;:!?":
        url = url[:-1]
    # 여는 괄호보다 닫는 괄호가 많으면 초과분 제거
    while url.endswith(")") and url.count(")") > url.count("("):
        url = url[:-1]
    while url.endswith(">"):
        url = url[:-1]
    return url


def extract_candidates(text: str) -> list[str]:
    """마크다운·HTML 문법을 해체해 링크 후보를 등장 순서대로 모읍니다."""
    found: list[str] = []
    seen_spans: list[tuple[int, int]] = []

    def take(pattern: re.Pattern[str]) -> None:
        for m in pattern.finditer(text):
            found.append((m.start(), m.group(1)))
            seen_spans.append((m.start(), m.end()))

    found = []  # (position, url)
    for pattern in (MD_INLINE_RE, MD_REFDEF_RE, HTML_HREF_RE, AUTOLINK_RE):
        for m in pattern.finditer(text):
            found.append((m.start(), m.group(1)))
            seen_spans.append((m.start(), m.end()))

    # 위 문법에 잡히지 않은 영역에서만 맨 URL을 줍습니다 (같은 링크 중복 수집 방지).
    for m in BARE_IN_TEXT_RE.finditer(text):
        if any(s <= m.start() < e for s, e in seen_spans):
            continue
        found.append((m.start(), m.group(0)))

    # 마크다운 문법이 전혀 없는 순수 목록(줄마다 경로 하나)도 처리합니다.
    for line in text.splitlines():
        stripped = LIST_PREFIX_RE.sub("", line).strip().strip("`")
        if not stripped or "://" in stripped:
            continue
        if stripped.startswith(("/", "./", "../")) or re.match(r"^[\w.\-]+(/[\w.\-]+)*\.\w+$", stripped):
            found.append((text.find(line), stripped))

    found.sort(key=lambda item: item[0])
    return [u for _, u in found]


def to_format(url: str, fmt: str) -> str:
    """NotebookLM이 실제로 받아들이는 주소로 통일합니다.

    NotebookLM(Gemini Notebook)의 웹사이트 소스는 HTML 페이지만 수집합니다.
    text/plain(raw.githubusercontent.com)이나 text/markdown(.md 트윈)으로 응답하는
    주소를 넣으면 소스 목록이 전부 빨간 오류 상태가 됩니다. 기본값 page는 그 두 가지를
    사람이 브라우저에서 보는 원본 페이지 주소로 되돌립니다.
    """
    if fmt == "keep":
        return url

    m_raw = re.match(r"^https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$", url)
    m_blob = re.match(r"^https://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", url)

    if fmt == "raw":
        if m_blob:
            o, r, b, p = m_blob.groups()
            return f"https://raw.githubusercontent.com/{o}/{r}/{b}/{p}"
        return url

    # fmt == "page"
    if m_raw:
        o, r, b, p = m_raw.groups()
        return f"https://github.com/{o}/{r}/blob/{b}/{p}"
    if m_blob:
        return url  # 이미 GitHub 페이지 주소. .md 를 떼면 404가 납니다.

    # GitHub 외 문서 사이트: `.md` 트윈은 확장자를 떼면 원본 페이지가 됩니다.
    # 예) learn.chatgpt.com/docs/quickstart.md → learn.chatgpt.com/docs/quickstart
    return re.sub(r"\.(md|mdx)(?=$|\?|#)", "", url)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="마크다운 링크 문법이 섞인 텍스트에서 순수 URL만 한 줄에 하나씩 출력합니다.",
    )
    ap.add_argument("infile", nargs="?", help="입력 파일 (생략 시 stdin)")
    ap.add_argument("--base", default=None,
                    help="상대 경로 기준 URL (GitHub 저장소 또는 링크를 읽어 온 웹페이지)")
    ap.add_argument("--same-site", action="store_true",
                    help="--base 와 같은 사이트(GitHub이면 같은 저장소) 링크만 남김")
    ap.add_argument("--branch", default=None, help="브랜치 (기본 main)")
    ap.add_argument("--format", choices=["page", "raw", "keep"], default="page",
                    help="URL 형식 통일 (기본 page — HTML 페이지 주소. "
                         "raw/.md 주소는 NotebookLM이 소스로 받지 못합니다)")
    ap.add_argument("--only-docs", action="store_true",
                    help=f"{'/'.join(DOC_EXTS)} 로 끝나는 URL만 남김")
    ap.add_argument("--keep-anchors", action="store_true", help="#fragment 유지")
    ap.add_argument("--allow-relative", action="store_true",
                    help="절대화 못 한 상대 경로를 오류로 알림 (기본은 stderr 경고 후 제외)")
    args = ap.parse_args()

    text = open(args.infile, encoding="utf-8").read() if args.infile else sys.stdin.read()
    if not text.strip():
        die("입력이 비어 있습니다.")

    roots = parse_base(args.base, args.branch) if args.base else None
    # GitHub은 raw 루트로 붙인 뒤 to_format이 페이지 주소로 바꿉니다.
    # 일반 웹사이트는 링크를 읽어 온 페이지 URL 기준으로 해석합니다.
    base_root, base_repo = roots if roots else (None, None)
    if args.same_site and not base_root:
        die("--same-site 는 --base 와 함께 써야 합니다.")
    skipped_external = 0

    out: list[str] = []
    seen: set[str] = set()
    unresolved: list[str] = []
    skipped_anchor = 0

    for cand in extract_candidates(text):
        url = strip_trailing_junk(cand)
        if not url or url.startswith("#"):
            skipped_anchor += 1
            continue
        if url.lower().startswith(SKIP_SCHEMES):
            continue

        if not url.startswith(("http://", "https://")):
            if not base_root:
                unresolved.append(url)
                continue
            if base_repo:
                url = urljoin(base_root, url.lstrip("./").lstrip("/") if url.startswith(("./", "/")) else url)
            else:
                url = urljoin(base_root, url)

        if args.same_site and not same_site(url, base_root, base_repo):
            skipped_external += 1
            continue

        # 확장자 판정은 쿼리·앵커를 뗀 경로 기준 (형식 변환 전에 해야 .md 가 남아 있습니다)
        if args.only_docs and not urlsplit(url).path.lower().endswith(DOC_EXTS):
            continue

        url = to_format(url, args.format)

        if not args.keep_anchors:
            parts = urlsplit(url)
            url = urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))

        if url in seen:
            continue
        seen.add(url)
        out.append(url)

    if not out:
        die("URL을 하나도 추출하지 못했습니다. 입력을 확인하세요.", 2)

    # 최종 검증 — 마크다운 잔재가 한 줄이라도 남으면 여기서 걸립니다.
    bad = [u for u in out if not BARE_URL_RE.match(u)]
    if bad:
        for u in bad[:5]:
            print(f"검증 실패(마크다운 잔재 의심): {u}", file=sys.stderr)
        die(f"{len(bad)}개 줄이 순수 URL 형식이 아닙니다. 붙여넣기용으로 쓰면 안 됩니다.", 3)

    for url in out:
        print(url)

    print(f"\n총 {len(out)}개 URL.", file=sys.stderr)
    if skipped_external:
        print(f"외부 사이트 링크 {skipped_external}개 제외 (--same-site).", file=sys.stderr)
    if unresolved:
        head = ", ".join(unresolved[:3])
        msg = (f"상대 경로 {len(unresolved)}개를 절대 URL로 바꾸지 못했습니다 (예: {head}). "
               f"--base 로 저장소나 페이지 URL을 넘기세요.")
        if args.allow_relative:
            die(msg, 4)
        print(f"경고: {msg}", file=sys.stderr)
    if args.format == "raw":
        print("주의: raw 주소는 text/plain이라 NotebookLM 소스 추가가 실패합니다. "
              "사용자에게 넘길 목록은 기본값(page)을 쓰세요.", file=sys.stderr)
    if len(out) > 50:
        print("주의: NotebookLM은 노트북당 소스 50개가 한도입니다. 나눠서 넣으세요.", file=sys.stderr)


if __name__ == "__main__":
    main()
