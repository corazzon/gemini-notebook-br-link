---
name: gemini-notebook-br-link
description: GitHub 저장소나 문서 사이트에서 문서(.md 등) 링크만 뽑아 NotebookLM(현 Gemini Notebook / 제미나이 노트북)에 그대로 붙여넣을 수 있게 줄바꿈 하나로 구분된 순수 URL 목록을 만듭니다. 마크다운 링크 문법([제목](주소))이나 상대 경로가 아니라 https:// 로 시작하는 맨 URL만 출력하고, raw·.md 같은 원문 주소가 아니라 브라우저에서 보는 원본 HTML 페이지 주소로 줍니다. "저장소 문서 링크만 줄바꿈으로 정리", "이 repo 문서 링크 뽑아줘", "노트북LM에 넣게 URL만", "제미나이 노트북에 넣을 링크", "Gemini Notebook 소스 링크", "raw 링크 목록", "docs 링크 모아줘", "링크만 정리해줘", "link 목록 뽑아줘" 같은 요청이 나오면 반드시 이 스킬을 사용하세요. NotebookLM·노트북LM·노트북lm·Gemini Notebook·제미나이 노트북·지미나이 노트북은 모두 같은 제품을 가리키므로 어느 표기로 불러도 이 스킬을 적용합니다. 사용자가 그 이름을 아예 언급하지 않더라도, GitHub 저장소나 문서 사이트 URL을 던지면서 문서·링크·link·목록·정리를 요구하면 이 스킬을 적용하세요.
---

# Gemini Notebook / NotebookLM 링크 수집기 (br-link)

> 이름 표기: Google이 2026년 7월 NotebookLM을 **Gemini Notebook**으로 리브랜딩했습니다. 같은 제품이고
> 기존 링크는 자동 리다이렉트됩니다. 사용자가 "노트북LM", "제미나이 노트북", "Gemini Notebook" 중
> 무엇으로 부르든 동일하게 처리하고, 답변에서는 사용자가 쓴 표기를 그대로 따라 씁니다.

NotebookLM의 "웹사이트" 소스는 URL을 한 줄에 하나씩 붙여넣으면 여러 개를 한 번에 받습니다.
이 스킬의 산출물은 **그 입력창에 그대로 붙여넣을 수 있는 텍스트**입니다.

## 출력 규칙 (가장 중요 — 먼저 읽으세요)

산출물의 모든 줄은 `https://` 로 시작하는 **맨 URL 한 개**여야 합니다.
아래 형태가 한 줄이라도 섞이면 사용자가 손으로 고쳐야 하므로 산출물이 실패한 것입니다.

**금지 — 절대 이렇게 출력하지 마세요**

```
[README](https://raw.githubusercontent.com/owner/repo/main/README.md)   ← 마크다운 링크 문법
<https://raw.githubusercontent.com/owner/repo/main/README.md>           ← 오토링크 꺾쇠
- https://raw.githubusercontent.com/owner/repo/main/README.md           ← 불릿
1. https://raw.githubusercontent.com/owner/repo/main/README.md          ← 번호
docs/architecture.md                                                     ← 상대 경로
https://.../README.md  (프로젝트 개요)                                    ← 설명 주석
https://raw.githubusercontent.com/owner/repo/main/README.md              ← raw 원문 주소
https://learn.example.com/docs/quickstart.md                             ← .md 마크다운 트윈
```

**허용 — 이 형태만**

```
https://github.com/owner/repo/blob/main/README.md
https://learn.example.com/docs/quickstart
```

## 원본 페이지 주소 원칙

NotebookLM의 웹사이트 소스는 **HTML 페이지만** 수집합니다. `text/plain`이나 `text/markdown`으로
응답하는 주소를 넣으면 소스 목록이 전부 빨간 오류 상태가 되고, 사용자는 하나씩 지워야 합니다.
그래서 이 스킬의 기본 산출물은 사람이 브라우저에서 여는 **원본 페이지 주소**입니다.

| 넣으면 안 되는 주소 | 응답 타입 | 대신 쓸 원본 페이지 주소 |
| --- | --- | --- |
| `raw.githubusercontent.com/o/r/main/README.md` | text/plain | `github.com/o/r/blob/main/README.md` |
| `learn.example.com/docs/quickstart.md` | text/markdown | `learn.example.com/docs/quickstart` |
| `.../llms.txt`, `.../llms-full.txt` | text/plain | (수집 대상이 아니라 **인덱스 소스**로만 사용) |

`llms.txt`나 문서 사이트의 `.md` 트윈은 **링크를 찾는 재료**로는 최고입니다. 거기서 목록을 뽑되,
사용자에게 건네는 최종 목록에서는 `.md`를 떼고 원본 경로로 되돌립니다. `normalize_links.py`가
기본값(`--format page`)으로 이 변환을 수행합니다.

예외는 사용자가 "raw로 달라", "원문 마크다운으로 달라"고 명시적으로 요구할 때뿐입니다.
그때는 `--format raw`를 쓰되, NotebookLM 소스 추가에는 실패한다는 점을 한 줄로 알려줍니다.

GitHub `blob` 주소는 확장자를 떼면 404가 나므로 `.md`를 그대로 둡니다. 반대로 문서 사이트의
`.md` 트윈은 확장자를 떼야 원본 페이지가 됩니다. 이 차이를 스크립트가 자동으로 구분합니다.

### 마크다운 문법이 새어 들어오는 지점

이 오류는 거의 항상 다음 두 경로에서 발생합니다. 해당 상황이면 **반드시**
`scripts/normalize_links.py`를 거치세요. 눈으로 지우지 마세요.

1. **`web_fetch`로 README나 문서 인덱스를 읽었을 때** — 반환값이 마크다운이라
   링크가 `[가이드](docs/guide.md)` 형태로 들어옵니다. 그대로 옮겨 적으면 그대로 깨집니다.
2. **문서 안의 상대 경로** — `docs/guide.md`, `./references/api.md`는 URL이 아닙니다.
   저장소·브랜치를 붙여 절대 URL로 바꿔야 합니다.

### 출력 전 자가 검증 (건너뛰지 마세요)

코드블록을 쓰기 직전, 모든 줄을 이 기준으로 확인합니다.

- [ ] 줄마다 `http://` 또는 `https://` 로 시작하는가
- [ ] `[`, `]`, `(`, `)`, `<`, `>`, 백틱, 공백이 줄 안에 없는가
- [ ] 불릿·번호·설명·빈 줄이 없는가
- [ ] 상대 경로가 남아 있지 않은가
- [ ] `raw.githubusercontent.com` 주소나 문서 사이트의 `.md` 주소가 섞이지 않았는가

한 줄이라도 걸리면 출력하지 말고 `normalize_links.py`로 다시 통과시킵니다.

## 작업 순서

### 1. 대상과 브랜치 확인

입력은 보통 `https://github.com/{owner}/{repo}` 형태입니다. 서브디렉터리 URL(`/tree/main/docs`)이 오면
그 경로 하위만 수집합니다. 브랜치를 모르면 기본 브랜치를 API로 조회합니다 (`main`이라 단정하지 않습니다).

### 2. 파일 목록 수집

번들된 스크립트가 가장 빠르고 정확합니다. 트리 API 한 번으로 저장소 전체 파일을 가져오고,
출력 직전에 순수 URL 검증까지 통과시킵니다.

```bash
python scripts/collect_links.py https://github.com/owner/repo
```

주요 옵션:
- `--format page|raw|both` — 기본값 `page` (github.com/.../blob/... 페이지 주소).
  `raw`는 사용자가 원문을 명시적으로 요구할 때만.
- `--path docs` — 특정 하위 경로만
- `--branch develop` — 브랜치 지정 (미지정 시 기본 브랜치를 API로 조회)
- `--include-license` — LICENSE·CODE_OF_CONDUCT 같은 부수 문서 포함
- `--keep-i18n` — `README.ko.md` 같은 번역본도 포함
- `--ext md,mdx,rst` — 확장자 지정
- `--limit 50` — 상위 N개만
- `--min-size 100` — 이 바이트 미만의 껍데기 파일 제외

URL 목록은 stdout, 개수·제외 사유 요약은 stderr로 나갑니다. `... > links.txt`로 리다이렉트하면
파일에는 URL만 남습니다.

인증 없이 익명 API로 공개 저장소를 읽습니다. 호출 한도 오류가 나면 사용자에게 토큰 설정을 요구하지
말고 2-B 방식(README를 읽어 `normalize_links.py`로 정리)으로 전환합니다.

### 2-B. 일반 웹사이트이거나 API를 쓸 수 없을 때

GitHub이 아닌 문서 사이트, 블로그, 위키, 강의 자료 페이지도 대상입니다. 핵심은 **링크를 추측하지 않고
사용자가 준 페이지 안에 실제로 있는 링크만 쓰는 것**입니다. 순서는 이렇습니다.

1. 사용자가 준 페이지를 `web_fetch`로 읽습니다. `/llms.txt`, 사이드바 목차, 문서 인덱스 페이지가
   있으면 그쪽이 링크가 가장 잘 모여 있습니다.
2. 읽은 텍스트를 `normalize_links.py`에 넣고 `--base <읽은 페이지 URL> --same-site`를 줍니다.
   상대 경로는 그 페이지 기준으로 절대 URL이 되고, 다른 사이트로 나가는 링크(소셜, 광고, 외부 참고)는 빠집니다.
3. 결과가 너무 적으면 목차 페이지 한두 개를 더 읽어 합칩니다. 사이트 전체를 크롤링하지는 않습니다.

```bash
python scripts/normalize_links.py fetched.md --base https://docs.example.com/guide/ --same-site
```

GitHub 저장소인데 bash가 없거나 API가 막혔을 때도 같은 방식으로 README를 읽습니다.
이때 얻은 텍스트는 **마크다운 링크 문법과 상대 경로 덩어리**입니다. 손으로 옮겨 적지 말고
`normalize_links.py`에 그대로 넣으세요.

```bash
# web_fetch 결과를 파일로 저장한 뒤
python scripts/normalize_links.py fetched.md \
  --base https://github.com/owner/repo --branch main --only-docs
```

이 스크립트가 하는 일:
- `[제목](url)`, `![alt](url)`, `<url>`, `<a href="url">`, `[id]: url` 문법을 모두 해체
- `docs/guide.md`, `./api.md` 같은 상대 경로를 `--base` 기준 절대 URL로 변환
- `--same-site`를 주면 다른 사이트로 나가는 링크 제외
- **원본 페이지 주소로 통일** — raw → blob, 문서 사이트 `.md` 트윈 → 확장자 없는 페이지
- `#앵커` 제거, 중복 제거(등장 순서 유지)
- 불릿·번호·백틱·문장 끝 구두점 제거
- 마지막에 모든 줄이 `^https?://\S+$` 인지 검증하고, 아니면 오류로 중단

주요 옵션: `--base`(GitHub 저장소 또는 읽어 온 페이지 URL), `--same-site`(같은 사이트·같은 저장소 링크만),
`--branch`, `--format page|raw|keep`, `--only-docs`, `--keep-anchors`,
`--allow-relative`(절대화 실패를 경고가 아니라 오류로 처리).

bash 자체를 못 쓰는 환경이라면 위 변환을 머릿속에서 직접 수행하되, 위의 자가 검증 체크리스트를
줄 단위로 반드시 통과시킵니다. README 본문이 참조하는 하위 문서(`references/`, `SKILL.md` 등)까지
훑어야 루트 파일만 나열하는 누락이 안 생깁니다.

### 3. 선별

**포함**: `.md`, `.mdx`, `.rst`, `.txt` 문서. 루트 문서(README·INSTALL·CONTRIBUTING·CHANGELOG),
`docs/`·`references/`·`guides/` 하위 문서, 스킬/에이전트 정의 문서.

**제외**: 이미지·바이너리, `node_modules`·`vendor`·`dist`, 테스트 픽스처, 워크플로 YAML,
i18n 중복본(`README.ko.md` 등 — 사용자가 한국어판을 원하면 반대로 그쪽만), 100자 미만의 껍데기 파일.
LICENSE는 기본 제외하되 사용자가 "전부"라고 하면 포함합니다.

### 4. 정렬

NotebookLM은 소스 순서가 곧 사용자의 읽기 순서가 됩니다. 다음 순서로 정렬합니다.

1. README / 개요 문서
2. 설치·시작 가이드
3. 핵심 개념·아키텍처 문서
4. 레퍼런스·API·분류 체계
5. 기여·릴리스·부수 문서

### 5. 출력

URL만 담긴 코드블록 하나. 한 줄에 하나. 빈 줄·주석·번호 없음.

```
https://github.com/owner/repo/blob/main/README.md
https://github.com/owner/repo/blob/main/INSTALL.md
https://github.com/owner/repo/blob/main/docs/architecture.md
```

코드블록은 반드시 언어 표시 없는 평문 코드블록입니다. 마크다운 렌더러가 URL을 클릭 링크로
바꿔버리면 사용자가 복사했을 때 문법이 따라붙습니다. 코드블록 밖에는 URL을 쓰지 마세요.

코드블록 **뒤에** 한두 줄로 개수와 판단 근거를 덧붙입니다. 예: "총 13개. `docs/i18n/` 번역본 6개와
테스트 픽스처는 제외했습니다." 사용자가 다르게 판단할 여지가 있는 제외 항목은 반드시 언급합니다.

## URL 형식 판단

- **page** (기본): GitHub은 `github.com/{owner}/{repo}/blob/{branch}/{path}`,
  문서 사이트는 확장자 없는 원본 경로. NotebookLM이 HTML로 정상 수집하는 유일한 형식입니다.
- **raw**: `raw.githubusercontent.com/...`. 사용자가 원문 마크다운을 직접 쓰려고 요청할 때만.
  NotebookLM 소스로는 실패하므로 그 점을 함께 알립니다.

렌더링된 GitHub 페이지에는 헤더·사이드바 같은 UI 텍스트가 일부 섞이지만, 소스 자체가 등록되지
않는 것보다 낫습니다. 그 잡음이 문제라면 raw 대신 저장소를 zip으로 받아 파일 업로드로 넣는 쪽을
제안하세요.

## 개수 한도

NotebookLM은 노트북당 소스 50개(상위 플랜은 그 이상)가 한도입니다. 문서가 50개를 넘으면:

1. 위 정렬 기준으로 상위 50개를 첫 번째 코드블록에
2. 나머지를 "한도 초과분" 두 번째 코드블록에
3. 또는 주제별로 노트북을 나누자고 제안 (예: 코어 문서 / 레퍼런스 / 릴리스 노트)

임의로 잘라내고 조용히 넘어가지 마세요. 무엇이 잘렸는지 사용자가 알아야 합니다.

## 예시

**입력**: "이 저장소 문서 링크만 줄바꿈으로 정리 — https://github.com/anthropics/anthropic-sdk-python"

**출력**:
```
https://github.com/anthropics/anthropic-sdk-python/blob/main/README.md
https://github.com/anthropics/anthropic-sdk-python/blob/main/api.md
https://github.com/anthropics/anthropic-sdk-python/blob/main/CONTRIBUTING.md
```
총 3개. `examples/` 하위 스크립트와 LICENSE는 제외했습니다.

**입력**: "docs 폴더만"
→ `--path docs`로 수집 (기본값이 이미 페이지 주소).

**입력**: (문서 사이트에 `llms.txt` 인덱스가 있는 경우)
`llms.txt`를 받아 링크를 뽑되, `https://learn.example.com/docs/quickstart.md` 를 그대로 주지 말고
`normalize_links.py`를 거쳐 `https://learn.example.com/docs/quickstart` 로 바꿔 출력합니다.
`.md` 주소를 넣으면 NotebookLM에서 소스가 전부 오류로 뜹니다.

**입력**: (API가 막혀 `web_fetch`로 README만 읽은 상황)
README에서 `- [설치 가이드](docs/install.md)` 를 얻었다면, 그대로 옮기지 말고
`normalize_links.py --base <repo url>` 을 거쳐
`https://github.com/owner/repo/blob/main/docs/install.md` 로 바꿔 출력합니다.
