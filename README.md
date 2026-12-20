# gemini-notebook-br-link

문서 사이트, GitHub 저장소, 블로그·위키 목차 페이지에서 문서 링크만 뽑아 [Gemini Notebook](https://notebook.google.com/)(구 NotebookLM)에 붙여넣을 URL 목록을 만드는 에이전트 스킬입니다.

[Agent Skills](https://agentskills.io) 오픈 표준 형식(`SKILL.md` + `scripts/`)으로 작성했습니다. Claude, Claude Code, OpenAI Codex, GitHub Copilot, Cursor 등 이 형식을 지원하는 도구라면 어디서나 씁니다. 에이전트 없이 스크립트만 실행해도 됩니다.

## 동작 방식

[Gemini Notebook](https://notebook.google.com/)에 웹페이지를 소스로 추가할 때는 URL 입력창에 주소를 넣습니다. 주소를 한 줄에 하나씩 넣으면 여러 페이지를 한 번에 추가할 수 있습니다. 문서가 수십 페이지로 나뉜 사이트도 목록만 있으면 한 번에 넣습니다.

이 스킬은 그 목록을 만듭니다. 페이지 주소 하나를 주면 그 페이지 안에 있는 링크를 모아 정리합니다.

입력:

```
https://docs.example.com/guide/ 문서 링크 정리해줘
```

출력:

```
https://docs.example.com/guide/quickstart
https://docs.example.com/guide/concepts
https://docs.example.com/guide/api-reference
```

출력을 복사해 [Gemini Notebook](https://notebook.google.com/)의 소스 추가 → 웹사이트 입력창에 붙여넣으면 페이지 3개가 각각 소스로 등록됩니다.

## 페이지 내 링크 추출

에이전트에게 "이 사이트 문서 링크 모아줘"라고 하면 주소를 추측해 만들어 내는 경우가 많습니다. 경로를 지어내면 404가 나고, 외부 링크가 섞이면 노트북에 엉뚱한 소스가 들어갑니다.

이 스킬은 주소를 만들지 않습니다. 사용자가 준 페이지를 실제로 읽고, 그 안에 있는 링크만 씁니다.

1. 사용자가 준 페이지를 읽습니다. `llms.txt`, 사이드바 목차, 문서 인덱스가 있으면 그쪽을 우선 읽습니다.
2. 링크를 추출합니다. 상대 경로는 그 페이지 기준 절대 URL로 바꿉니다.
3. 다른 사이트로 나가는 링크(소셜, 광고, 외부 참고)는 뺍니다.
4. 붙여넣을 수 있는 형태로 정리합니다.

결과가 부족하면 목차 페이지를 한두 개 더 읽어 합칩니다. 사이트 전체를 크롤링하지는 않습니다.

GitHub 저장소는 API로 파일 목록을 직접 받아 더 정확하게 처리합니다.

## 붙여넣기 형식 정리

[Gemini Notebook](https://notebook.google.com/) 입력창은 URL만 받습니다. 아래 형태가 섞이면 등록되지 않거나 오류가 납니다.

| 섞여 나오는 형태 | 붙여넣은 결과 |
| --- | --- |
| `[설치 가이드](docs/install.md)` 같은 마크다운 문법 | URL로 인식 안 됨 |
| `1.`, `-` 같은 번호·불릿, 설명 문구 | URL로 인식 안 됨 |
| `docs/install.md` 같은 상대 경로 | URL로 인식 안 됨 |
| `raw.githubusercontent.com/...`, 문서 사이트 `.md` 주소 | 소스는 추가되나 오류로 표시됨 |

웹사이트 소스는 HTML 페이지만 수집합니다. `text/plain`, `text/markdown`으로 응답하는 주소는 등록 직후 오류가 납니다. 그래서 브라우저에서 여는 원본 페이지 주소로 바꿔 출력합니다.

| 오류 나는 주소 | 변환 결과 |
| --- | --- |
| `raw.githubusercontent.com/o/r/main/README.md` | `github.com/o/r/blob/main/README.md` |
| `learn.example.com/docs/quickstart.md` | `learn.example.com/docs/quickstart` |
| `.../llms.txt` | 링크 수집용으로만 쓰고 목록에서 제외 |

GitHub `blob` 주소는 `.md`를 떼면 404가 납니다. 문서 사이트 `.md` 주소는 `.md`를 떼야 원본 페이지가 됩니다. 스크립트가 둘을 구분해 처리합니다.

## 구성

```
gemini-notebook-br-link/
├── SKILL.md                  # 에이전트용 지침: 트리거, 출력 규칙, 작업 순서
└── scripts/
    ├── collect_links.py      # GitHub 저장소: 트리 API로 문서 목록 수집
    └── normalize_links.py    # 일반 웹페이지: 읽어 온 텍스트에서 링크 추출·정규화
```

두 스크립트는 파이썬 표준 라이브러리만 씁니다. 특정 에이전트에 의존하지 않습니다.

## 설치

저장소 폴더를 사용하는 도구의 스킬 디렉터리에 넣습니다. 폴더 이름은 `SKILL.md`의 `name`과 같은 `gemini-notebook-br-link`로 둡니다.

| 도구 | 스킬 위치 |
| --- | --- |
| Claude Code | `~/.claude/skills/` 또는 프로젝트의 `.claude/skills/` |
| OpenAI Codex | `~/.codex/skills/` |
| GitHub Copilot | 프로젝트의 `.github/skills/` |
| 그 밖의 도구 | 각 도구 문서의 스킬 경로 |

```bash
git clone https://github.com/corazzon/gemini-notebook-br-link.git ~/.claude/skills/gemini-notebook-br-link
```

경로는 도구 버전에 따라 바뀔 수 있으니 해당 도구 문서를 확인합니다.

[skills CLI](https://www.npmjs.com/package/skills)를 쓰면 여러 에이전트에 한 번에 설치합니다.

```bash
npx skills add corazzon/gemini-notebook-br-link
```

Claude 앱(claude.ai)은 폴더를 zip으로 묶어 스킬로 업로드합니다. `SKILL.md`는 zip 최상위나 폴더 한 단계 안에 있어야 합니다.

```bash
zip -r gemini-notebook-br-link.zip gemini-notebook-br-link -x '*/.git/*'
```

## 사용 예

스킬을 설치한 에이전트에 페이지나 저장소 URL과 함께 요청합니다. "노트북LM", "제미나이 노트북", "Gemini Notebook" 어느 표기로 불러도 동작합니다. 제품 이름 없이 "이 사이트 문서 링크만 뽑아줘"라고 해도 됩니다.

```
이 문서 사이트 링크만 줄바꿈으로 정리해줘 — https://docs.example.com/guide/
이 저장소 문서 링크만 뽑아줘 — https://github.com/anthropics/anthropic-sdk-python
```

저장소 예시의 출력은 다음과 같습니다.

```
https://github.com/anthropics/anthropic-sdk-python/blob/main/README.md
https://github.com/anthropics/anthropic-sdk-python/blob/main/api.md
https://github.com/anthropics/anthropic-sdk-python/blob/main/CONTRIBUTING.md
```

목록 뒤에 개수와 제외 항목(LICENSE, 번역본, 테스트 픽스처 등)을 적습니다. 제외 항목을 알아야 필요할 때 다시 넣을 수 있습니다.

## 스크립트 직접 실행

에이전트 없이 터미널에서 실행합니다. URL은 stdout, 요약은 stderr로 나갑니다. 리다이렉트하면 파일에는 URL만 남습니다.

### collect_links.py — GitHub 저장소

```bash
python scripts/collect_links.py https://github.com/owner/repo > links.txt
python scripts/collect_links.py https://github.com/owner/repo/tree/main/docs
python scripts/collect_links.py https://github.com/owner/repo --path docs --limit 50
```

| 옵션 | 설명 |
| --- | --- |
| `--format page\|raw\|both` | 기본 `page`. `raw`는 원문 마크다운이 필요할 때만 씀 ([Gemini Notebook](https://notebook.google.com/) 소스로는 실패) |
| `--path docs` | 하위 경로만 수집 |
| `--branch develop` | 브랜치 지정. 생략 시 API로 기본 브랜치 조회 |
| `--ext md,mdx,rst` | 수집 확장자. 기본 `md,mdx,rst,txt` |
| `--limit 50` | 정렬 후 상위 N개만 |
| `--min-size 100` | 이 바이트 미만 파일 제외 |
| `--include-license` | LICENSE, CODE_OF_CONDUCT, SECURITY 등 포함 |
| `--keep-i18n` | `README.ko.md` 같은 번역본 포함 |

`node_modules`, `vendor`, `dist`, `tests`, `fixtures`, `.github` 디렉터리는 건너뜁니다.

인증 없이 공개 저장소를 읽습니다. GitHub API 호출 한도에 걸리면 잠시 뒤 다시 실행하거나, README를 읽어 `normalize_links.py`로 정리합니다.

### normalize_links.py — 일반 웹페이지

에이전트가 읽어 온 페이지 텍스트(마크다운이나 HTML)를 넣습니다. `--base`에는 그 페이지 주소를 줍니다.

```bash
cat fetched.md | python scripts/normalize_links.py --base https://docs.example.com/guide/ --same-site
```

입력:

```
- [Quickstart](/guide/quickstart.md)
- [Concepts](concepts)
[GitHub](https://github.com/example/sdk)
<a href="https://twitter.com/example">X</a>
https://docs.example.com/guide/api-reference.md
```

출력:

```
https://docs.example.com/guide/quickstart
https://docs.example.com/guide/concepts
https://docs.example.com/guide/api-reference
```

GitHub과 트위터 링크는 다른 사이트라 빠졌습니다. 상대 경로는 절대 URL로, `.md` 주소는 원본 페이지 주소로 바뀌었습니다.

GitHub 저장소 README를 넣을 때는 `--base`에 저장소 주소를 줍니다. 상대 경로가 `github.com/.../blob/...` 주소로 바뀝니다.

```bash
cat README.md | python scripts/normalize_links.py --base https://github.com/owner/repo --same-site --only-docs
```

처리 내용:

- 마크다운 링크·이미지·참조 정의, `<a href>`, 꺾쇠 오토링크 해체
- 상대 경로를 `--base` 기준 절대 URL로 변환
- `--same-site`를 주면 다른 사이트 링크 제외
- raw 주소와 `.md` 주소를 원본 페이지 주소로 변환
- 앵커, 중복, 끝 구두점 제거
- 모든 줄이 `^https?://\S+$`인지 검사. 어긋나면 출력 없이 오류 종료

| 옵션 | 설명 |
| --- | --- |
| `--base URL` | 상대 경로 기준. 읽어 온 페이지 주소나 GitHub 저장소 주소 |
| `--same-site` | `--base`와 같은 사이트 링크만 남김. GitHub이면 같은 저장소만 |
| `--branch NAME` | 기본 `main`. `--base`에 `/tree/<branch>`가 있으면 그 값 사용 |
| `--format page\|raw\|keep` | 기본 `page` |
| `--only-docs` | 문서 확장자 URL만 남김 |
| `--keep-anchors` | `#fragment` 유지 |
| `--allow-relative` | 절대화 실패한 상대 경로를 오류로 처리 |

## 정렬 순서

[Gemini Notebook](https://notebook.google.com/)은 소스 순서가 읽는 순서입니다. GitHub 저장소 수집 결과는 아래 순서로 정렬합니다. 일반 웹페이지는 페이지 안 링크 순서를 유지합니다.

1. README·개요
2. 설치·시작 가이드
3. `docs/`, `guides/` 하위 문서
4. 레퍼런스·API·스키마
5. 기타 문서 (`SKILL.md`, `CLAUDE.md` 등)
6. CHANGELOG, CONTRIBUTING, 마이그레이션 문서

같은 순위에서는 얕은 경로, 디렉터리 README, 알파벳 순입니다.

## 소스 개수 한도

노트북당 소스는 기본 50개까지입니다. 50개를 넘으면 목록을 임의로 자르지 않습니다. 상위 50개와 초과분을 나눠 보여주거나 주제별 노트북 분리를 제안합니다. 스크립트도 50개 초과 시 stderr로 경고합니다.

## 한계

- GitHub `blob` 페이지에는 헤더, 사이드바 같은 UI 텍스트가 섞입니다. 이게 문제면 저장소를 zip으로 받아 파일로 업로드합니다.
- 트리 API 응답이 잘리는 큰 저장소는 `--path`로 범위를 좁힙니다.
- 비공개 저장소 `blob` 주소나 로그인이 필요한 페이지는 [Gemini Notebook](https://notebook.google.com/)이 열지 못합니다.
- 자바스크립트로만 목차를 그리는 사이트는 링크를 못 읽을 수 있습니다. 이때는 `llms.txt`나 사이트맵 주소를 줍니다.
