# ADACA

**Align, Design, Act, Check, Analyze**

## 프로젝트 목적

`autodocs`는 AI 코딩 도구(Claude, Codex, Gemini)로 작업하는 모든 프로젝트가 **같은 구조·같은 문서·같은 절차**를 따르게 하는 엔진이다.
사람이 만든 표준(`standard/manifest.yaml`)을 단일 원천으로 두고, 신규 프로젝트는 표준대로 생성하고(`init`), 기존 프로젝트는 표준으로 옮기는 계획을 만들며(`adopt`), 작업 전후에 준수 여부를 판정한다(`audit` / `check`).

## 공통 작업 프로세스 / Common Engineering Workflow

| ADACA | 단계 / Stage | 한국어 | English |
|---|---|---|---|
| **A** · Align | PLAN | 해결할 문제와 작업 범위, 수용 기준을 정한다. | Agree on the problem, scope, and acceptance criteria. |
| **D** · Design | DESIGN | 작업에 맞는 원칙을 골라 책임, 동작, 검증 방법을 정한다. | Choose the applicable principles and define responsibilities, behavior, and how to verify the design. |
| **A** · Act | DO | 설계를 구현하고 영향을 받는 문서를 갱신한다. | Implement the design and update affected documentation. |
| **C** · Check | CHECK | 실제 결과를 수용 기준과 대조하고 근거를 남긴다. | Compare observed results with the acceptance criteria and record the evidence. |
| **A** · Analyze | ANALYSIS | 결과의 원인과 영향을 살펴보고 완료할지 어느 단계로 돌아갈지 정한다. | Review causes and impact, then decide whether to close the work or revisit a stage. |

단계별 완료 기준과 점검표 / Stage criteria and checklists · [한국어](docs/guides/engineering-workflow.md) · [English](docs/guides/engineering-workflow.en.md)

## 주요 기능

- `autodocs audit` — 프로젝트를 한 번 스캔해 `new / legacy / partial / compliant` 상태와 위반 목록을 출력
- `autodocs init` — 표준 디렉터리·계층·필수 문서·AI 포인터 파일(CLAUDE.md 등) 생성. 기존 파일은 절대 덮어쓰지 않음
- `autodocs adopt` — 기존 프로젝트에 마커·문서를 만들고, 소스 파일의 계층 배치 계획(PROP-000)을 생성
- `autodocs check` — `audit` 와 같으나 error 가 있으면 exit 1 (PR 게이트·hook 용). `--override <사유>` 는 긴급 탈출구
- 종료 코드: 0 통과 · 1 위반 · 2 엔진/사용 오류
- 검사 항목(C01~C11)과 문서 종류·갱신 규칙은 코드가 아니라 manifest 에 선언되어 있다

## 기술 스택

- Python 3.10+ (표준 라이브러리 + PyYAML)
- 배포: hatchling (`standard/` 는 빌드 시에만 패키지에 복사 — 원본은 저장소 루트 한 곳)

## 실행 방법

### 설치 (Claude Code 플러그인)

이 저장소가 곧 플러그인이자 marketplace 다 (`.claude-plugin/plugin.json` + `marketplace.json`). 전제: Claude Code CLI, Python 3.10+, (Windows) Git Bash.

```bash
# macOS / Linux / Git Bash — 한 줄 설치
curl -fsSL https://raw.githubusercontent.com/23226004/ADACA/main/install.sh | sh
```
```powershell
# Windows PowerShell
irm https://raw.githubusercontent.com/23226004/ADACA/main/install.ps1 | iex
```

스크립트가 하는 일은 두 명령뿐이다 (직접 실행해도 된다):

```bash
claude plugin marketplace add 23226004/ADACA
claude plugin install autodocs@adaca
```

팀 프로젝트에 자동 설치되게 하려면 그 프로젝트의 `.claude/settings.json` 에 다음을 넣는다. 폴더를 신뢰한 팀원에게 자동으로 설치된다.

```json
{
  "extraKnownMarketplaces": { "adaca": { "source": { "source": "github", "repo": "23226004/ADACA" } } },
  "enabledPlugins": { "autodocs@adaca": true }
}
```

업데이트는 `claude plugin marketplace update adaca && claude plugin update autodocs@adaca`. 새 버전을 배포할 때는 `plugin.json` 과 `marketplace.json` 의 `version` 을 올려야 기존 사용자에게 반영된다.

개발 중에는 설치 없이 로드한다:

```bash
claude --plugin-dir ~/projects/autodocs        # 세션 한정 로드
claude plugin validate ~/projects/autodocs      # plugin + marketplace 구조 검증
sh install.sh --dev ~/projects/autodocs         # 로컬 체크아웃을 marketplace 로 등록해 설치
```

실세션 검증(Claude Code 2.1.270, `tests/contract/live-run.json`): `${CLAUDE_PLUGIN_ROOT}` 치환, SessionStart 주입, PostToolUse 조언, Stop 1회 알림 모두 확인됨. hooks.json 을 바꾸면 freshness 테스트가 재검증을 요구한다.

세션이 시작되면 SessionStart 훅이 `audit` 를 돌려 상태(new/legacy/partial/compliant)와 다음 행동을 컨텍스트로 주입한다.
그 뒤 `/std-init`(신규), `/std-adopt`(기존), `/std-audit`, `/std-check` 를 쓴다. 작업 절차는 `standard-workflow` 스킬이 안내한다.
`docs/**/*.md` 를 쓰면 PostToolUse 훅이 그 문서의 형식 문제만 조언하고(차단 없음), 턴이 끝날 때 Stop 훅이 error 가 남아 있으면 세션당 한 번 알린다.

### Codex에서 사용

ADACA 프로젝트에서는 새 채팅을 열고 평소처럼 요청하면 프로젝트 컨텍스트를 통해 ADACA 작업 방식이 적용된다. [ADACA 기본 작업 방식](docs/context/project-context.md#adaca-기본-작업-방식)

다른 프로젝트에서 사용할 때는 ADACA 체크아웃 루트에서 사용자 스킬 폴더에 연결한다. 이 스킬은 ADACA의 원칙과 점검 기준을 읽고, 채팅에서 연 프로젝트를 기준으로 작업한다. [스킬 원본](adapters/codex/adaca-workflow/SKILL.md) · [Codex 스킬 검색 경로](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

```bash
mkdir -p "$HOME/.agents/skills"
ln -s "$(pwd -P)/adapters/codex/adaca-workflow" "$HOME/.agents/skills/adaca-workflow"
```

새 채팅에서 `$adaca-workflow`를 선택하고 작업과 범위를 지정한다. 예를 들어 `$adaca-workflow 모바일 지도에서 선택한 위치 상세 화면을 검토해 주세요. PLAN과 DESIGN만 작성해 주세요.`로 시작할 수 있다.

### CLI 로 (플러그인 없이, CI 등)

```bash
pip install git+https://github.com/23226004/ADACA.git                # 표준(standard/) 이 패키지에 동봉됨
autodocs --root /path/to/project check                                # PR 게이트: exit 1 이면 위반
sh ~/projects/autodocs/bin/py.sh ~/projects/autodocs/bin/autodocs --root . audit   # 설치 없이 체크아웃에서
pip install -e ".[dev]" && autodocs --root /path/to/project audit    # 개발 설치
autodocs --root /path/to/project init --name my-app --kind web --language python --api --db
pytest
```

이 저장소의 로컬 개발 환경은 `uv sync --locked --extra dev`로 준비할 수 있다. 준비한 뒤에는 `.venv/bin/autodocs audit`과 `.venv/bin/autodocs check`를 사용할 수 있다.

## 문서 안내

| 문서 | 경로 | 용도 |
|---|---|---|
| **표준 (SSOT)** | `standard/manifest.yaml` | 문서 종류·구조·계층·검사 규칙 선언 |
| 공통 작업 프로세스 초안 | [한국어](docs/guides/engineering-workflow.md) · [English](docs/guides/engineering-workflow.en.md) | 다섯 단계의 판단 기준, 점검표, 문서 저장 규칙 |
| UI·UX 디자인 원칙 | [한국어](docs/guides/ui-ux-design-principles.md) · [English](docs/guides/ui-ux-design-principles.en.md) | 디자인 원칙 지도와 단계별 점검 기준 |
| 표준 결정 목록 | `standard/DECISIONS.md` | 확정/미확정 결정 항목 |
| 문서 템플릿 | `standard/templates/` | init 이 생성하는 문서의 원본 |
| Claude 플러그인 | `.claude-plugin/`, `commands/`, `skills/`, `hooks/`, `bin/` | 엔진 위의 얇은 어댑터. 규칙 본문 없음 |
| bkit 참조 노트 | `ref/bkit-reference-notes.md` | 어댑터 설계에서 가져온 것/가져오지 않은 것 |
| 근거 문서 | `ref/` | 표준의 사람용 설명서(초안) |
| 프로젝트 컨텍스트 | `docs/context/project-context.md` | AI·신규 참여자가 먼저 읽는 문서 |
| 아키텍처 | `docs/architecture/architecture.md` | 엔진의 4계층 구조 |
| 요구사항 | `docs/requirements/requirements.md` | 엔진이 만족해야 하는 요구 |
| 변경 이력 | `CHANGELOG.md` | 버전별 변경 |

이 프로젝트는 자신이 정의한 AI Harness Engineering Standard v0.1.0 을 스스로 따른다 (`.standard/project.yaml`, `autodocs audit` → compliant).
