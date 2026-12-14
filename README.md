# autodocs

## 프로젝트 목적

AI 코딩 도구(Claude, Codex, Gemini)로 작업하는 모든 프로젝트가 **같은 구조·같은 문서·같은 절차**를 따르게 하는 엔진이다.
[`standard/manifest.yaml`](standard/manifest.yaml)과 여기서 참조하는 [다섯 영역](standard/sections/)을 단일 원천으로 두고, 신규 프로젝트는 표준대로 생성하고(`init`), 기존 프로젝트는 표준으로 옮기는 계획을 만들며(`adopt`), 작업 전후에 준수 여부를 판정한다(`audit` / `check`).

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

### CLI 로 (플러그인 없이, CI 등)

```bash
pip install git+https://github.com/23226004/ADACA.git                # 표준(standard/) 이 패키지에 동봉됨
autodocs --root /path/to/project check                                # PR 게이트: exit 1 이면 위반
sh ~/projects/autodocs/bin/py.sh ~/projects/autodocs/bin/autodocs --root . audit   # 설치 없이 체크아웃에서
pip install -e ".[dev]" && autodocs --root /path/to/project audit    # 개발 설치
autodocs --root /path/to/project init --name my-app --kind web --language python --api --db
pytest
```

### 프로젝트가 채택한 표준으로 검사하기

`init`과 `adopt`는 새 프로젝트 마커에 배포판(`standard_edition`), 버전(`standard_version`), SHA-256 지문(`standard_digest`)을 기록한다. 이후 네 명령은 마커가 지정한 표준을 사용한다. 이전 마커는 그대로 유지한다. 지문이 없는 마커는 최초 채택 당시의 파일 내용까지 확인할 수 없다.

요청한 버전이 없거나 지문이 다르면 CLI가 종료 코드 2로 멈춘다. 해당 버전의 원본 묶음을 복원하거나 `manifest.yaml`을 포함한 원본 디렉터리를 지정해 다시 검사한다.

```bash
autodocs --standard /path/to/original/standard --root /path/to/project check --json
```

여러 버전을 함께 제공하려면 [D-07의 색인 생성 및 전환 절차](standard/DECISIONS.md#d-07-표준-버전-관리)를 따른다.

## 문서 안내

| 문서 | 경로 | 용도 |
|---|---|---|
| **표준 진입점** | [manifest.yaml](standard/manifest.yaml) | 표준 버전, 프로필, 스캔 정책, 영역별 파일 경로 |
| 문서와 구조 | [docs](standard/sections/docs.yaml) · [structure](standard/sections/structure.yaml) | 문서별 경로·조건·제목과 프리셋별 계층 디렉터리 |
| 검사와 작업 절차 | [compliance](standard/sections/compliance.yaml) · [workflow](standard/sections/workflow.yaml) | 상태·검사 기준과 작업 순서 |
| 도구 연결 | [adapters](standard/sections/adapters.yaml) | 도구별 포인터와 제공 기능 |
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
