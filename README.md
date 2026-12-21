# ADACA

**Align, Design, Act, Check, Analyze**

## 프로젝트 목적

`autodocs`는 AI 코딩 도구(Claude, Codex, Gemini)로 작업하는 모든 프로젝트가 **같은 구조·같은 문서·같은 절차**를 따르게 하는 엔진이다.
[`standard/manifest.yaml`](standard/manifest.yaml)과 여기서 참조하는 [다섯 영역](standard/sections/)을 단일 원천으로 두고, 신규 프로젝트는 표준대로 생성하고(`init`), 기존 프로젝트는 표준으로 옮기는 계획을 만들며(`adopt`), 작업 전후에 준수 여부를 판정한다(`audit` / `check`).

## 공통 작업 프로세스 / Common Engineering Workflow

| ADACA | 단계 / Stage | 한국어 | English |
|---|---|---|---|
| **A** · Align | PLAN | 해결할 문제와 작업 범위, 수용 기준을 정한다. | Agree on the problem, scope, and acceptance criteria. |
| **D** · Design | DESIGN | 작업에 맞는 원칙을 골라 책임, 동작, 검증 방법을 정한다. | Choose the applicable principles and define responsibilities, behavior, and how to verify the design. |
| **A** · Act | DO | 설계를 구현하고 영향을 받는 문서를 갱신한다. | Implement the design and update affected documentation. |
| **C** · Check | CHECK | 실제 결과를 수용 기준과 대조하고 근거를 남긴다. | Compare observed results with the acceptance criteria and record the evidence. |
| **A** · Analyze | ANALYSIS | 결과의 원인과 영향을 살펴보고 완료할지 어느 단계로 돌아갈지 정한다. | Review causes and impact, then decide whether to close the work or revisit a stage. |

단계별 완료 기준과 점검표 / Stage criteria and checklists · [한국어](docs/guides/engineering-workflow.md) · [English](docs/guides/engineering-workflow.en.md)

표준 0.7.0에서 Codex와 Claude는 간단한 질문에도 [작업 요약](docs/guides/engineering-workflow.md#workflow.summary)을 한 번 붙이도록 안내받는다. [공통 선언](standard/sections/workflow.yaml)의 `work_summary`에서 응답 언어와 해당 항목을 선택한다. JSON 전용 등 출력 제약은 유지한다. `init`과 `adopt`는 기존 포인터나 문서를 덮어쓰지 않는다. 기존 프로젝트를 명시적으로 전환할 때는 새로 생성한 사본과 비교해 포인터의 요약 링크와 프로젝트 컨텍스트의 요약 절을 함께 반영한다.

결정 근거를 먼저 남기거나 별도 설계 문서에 따라 구현하는 경우, 그 기록을 확인한 뒤 변경한다. 실패할 때만 고쳐서 재검증했다면 적용 행은 `CHECK → DO → CHECK`다. 기록은 한 문서로 합칠 수 있다. 수정에 딸린 테스트는 DO에 포함한다. 사용자 입력이 필요하면 다음 단계, 필요한 선택이나 자료와 답을 받은 뒤 할 일을 한 행에 적는다.

작업 문서를 저장하기 직전에 프로젝트 루트에서 `autodocs workflow --tool claude --lang ko --stage PLAN --json` 또는 `--tool codex`로 조회한다. [저장 규칙](docs/guides/engineering-workflow.md#workflow.documents)의 기본 위치는 `docs/tasks/<task>/<stage>.md`이다. 실제 단계로 조회해 `work_documents.next_title_prefix` 뒤에 제목을 붙인다. 예를 들어 `# 2026-12-16 · 04 · PLAN · 검사 결과 보존 계획`이면 요약의 링크 표시명은 `PLAN · 검사 결과 보존 계획`이다. 저장한 첫 H1에서 날짜와 순번까지만 빼고 회차와 제목은 그대로 옮긴다. C12는 경로, 날짜, 일일 순번, 단계 누락과 파일명 불일치를 검사한다. 예를 들어 작업 폴더의 `cart-plan-2.md`와 `cart-plan-2.en.md`는 모두 H1에 PLAN을 쓴다. 이전 표준은 원래 규칙을 따른다.

Verify any required decision record before the dependent edit. When a failed check triggers a fix and another check, report `CHECK → DO → CHECK` even for one combined record. Keep supporting tests with DO. If you need input, name the next stage, ask for the choice or material and explain what you will do with it in the same row.

Before saving a task document, select its stage with `autodocs workflow --tool codex --lang en --stage PLAN --json` or use `--tool claude`. Append the title to `work_documents.next_title_prefix`. [C12](docs/guides/engineering-workflow.en.md#workflow.documents) checks the location, date, daily number and stage against the filename. For example, both `cart-plan-2.md` and `cart-plan-2.en.md` in a task folder need PLAN in the H1. For each summary link, copy the stage, round and full title from the saved H1. Remove only `# date · number · `. Earlier pins retain their previous checks.

Standard 0.7.0 supplies the same [work summary](docs/guides/engineering-workflow.en.md#workflow.summary) to Codex and Claude, including for short questions. Use one summary in the reply language and respect strict output formats. During an explicit upgrade, compare with a fresh project and merge the summary link and context section into existing files. Existing pins stay in effect.

역할 대신 작업 조건을 고른다. 주문 취소를 재시도할 때 DESIGN에서는 관심사의 분리와 멱등성을 검토한다. CHECK에서는 요청 순서, 최종 주문 상태, 결제 원장의 환불 횟수를 확인한다. CLI 검사만 통과했다면 환불은 **미확인**이다.

Choose conditions by task. For cancellation retries, review separation of concerns and idempotency in DESIGN. In CHECK, inspect the request trace, final order state and refund count in the payment ledger. A passing CLI check alone leaves the refund **unverified**.

```bash
autodocs workflow --tool codex --lang ko --stage DESIGN
autodocs workflow --tool claude --lang en --context retry --stage CHECK --json
```

`--context`를 생략하면 해당 단계의 적용 조건과 점검 질문을 조회한다. `--stage`를 생략하면 다섯 단계를 모두 보여 준다. `--tool`은 해당 어댑터의 안내를 선택한다. 조회 중 모델이나 셸 동작을 실행하지 않는다. `--json`의 `references`는 선택한 버전의 `guide_root` 기준이다.

### 과설계 점검 / Overengineering review

```bash
autodocs workflow --tool codex --lang ko --context overengineering --stage DESIGN
autodocs workflow --tool claude --lang en --context overengineering --json
```

표준 0.3.0부터 일반 단계 조회에도 과설계 점검이 포함된다. 새 계층이나 의존성이 필요한 이유를 더 단순한 대안과 비교하고 **유지·단순화·보류** 중 하나와 근거를 기록한다. 예를 들어 파일 형식이 하나인 내보내기 기능은 두 번째 형식이 확정될 때까지 플러그인 등록기를 보류할 수 있다. 필수 권한 검사와 복구 절차는 유지한다. 근거가 부족하면 CHECK로 돌아간다.

Starting with standard 0.3.0, general stage guidance also includes this review. Compare a proposed layer or dependency with a simpler option. Record **keep, simplify or defer** and why. An export with one format can defer a plugin registry until a second format is required. Retain required access checks and recovery steps. Return to CHECK if evidence is missing.

[단계별 질문](docs/guides/applying-engineering-principles.md#review.overengineering) · [Stage questions](docs/guides/applying-engineering-principles.en.md#review.overengineering)

## 주요 기능

- `autodocs audit` — 프로젝트를 한 번 스캔해 `new / legacy / partial / compliant` 상태와 위반 목록을 출력
- `autodocs init` — 표준 디렉터리·계층·필수 문서·AI 포인터 파일(CLAUDE.md 등) 생성. 기존 파일은 절대 덮어쓰지 않음
- `autodocs adopt` — 기존 프로젝트에 마커·문서를 만들고, 소스 파일의 계층 배치 계획(PROP-000)을 생성
- `autodocs check` — `audit` 와 같으나 error 가 있으면 exit 1 (PR 게이트·hook 용). `--override <사유>` 는 긴급 탈출구
- 종료 코드: 0 통과 · 1 위반 · 2 엔진/사용 오류
- 검사 항목(C01~C12)과 문서 종류·갱신 규칙은 코드가 아니라 manifest 에 선언되어 있다

### 검사 결과를 JSON으로 저장하기 / Save the report as JSON

프로젝트 루트에서 실행한다. 기본 출력은 텍스트다. `check`와 `audit`은 모두 `--json`을 지원한다. Claude 시작 안내에는 CLI 명령과 플러그인 전용 실행 예시가 함께 들어간다.

```sh
autodocs check --json > check-result.json
python3 -m json.tool check-result.json
```

같은 이름의 파일은 덮어쓴다. 표준 위반이 있으면 `check`는 JSON을 출력하고 종료 코드 1을 반환한다. 종료 코드 2는 실행 오류이므로 파일을 검사 결과로 사용하지 않는다.

Run from the project root. Both `check` and `audit` default to text and support `--json`. Redirection replaces an existing file. A failed compliance check still produces JSON and exits with code 1. Exit code 2 indicates an execution error, so discard the output.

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

업데이트는 `claude plugin marketplace update adaca && claude plugin update autodocs@adaca`.

개발 중에는 설치 없이 로드한다:

```bash
claude --plugin-dir ~/projects/autodocs        # 세션 한정 로드
claude plugin validate ~/projects/autodocs      # plugin + marketplace 구조 검증
sh install.sh --dev ~/projects/autodocs         # 로컬 체크아웃을 marketplace 로 등록해 설치
```

이전 실세션 검증(Claude Code 2.1.270)에서 `${CLAUDE_PLUGIN_ROOT}` 치환, SessionStart 주입, PostToolUse 조언, Stop 1회 알림 모두 확인됨. hooks.json 을 바꾸면 freshness 테스트가 재검증을 요구한다.

세션이 시작되면 SessionStart 훅이 `audit` 를 돌려 상태(new/legacy/partial/compliant)와 다음 행동을 컨텍스트로 주입한다.
그 뒤 `/std-init`(신규), `/std-adopt`(기존), `/std-audit`, `/std-check` 를 쓴다. 작업 절차는 `standard-workflow` 스킬이 안내한다.
Markdown 파일을 작성하거나 수정하면 PostToolUse 훅이 그 문서의 형식 문제만 조언하고(차단 없음), 턴이 끝날 때 Stop 훅이 error 가 남아 있으면 세션당 한 번 알린다.

### Codex에서 사용

ADACA 프로젝트에서는 새 채팅을 열고 평소처럼 요청하면 프로젝트 컨텍스트를 통해 ADACA 작업 방식이 적용된다. [ADACA 기본 작업 방식](docs/context/project-context.md#adaca-기본-작업-방식)

다른 프로젝트에서 사용할 때는 ADACA 체크아웃 루트에서 사용자 스킬 폴더에 연결한다. 이 스킬은 ADACA의 원칙과 점검 기준을 읽고, 채팅에서 연 프로젝트를 기준으로 작업한다. [스킬 원본](adapters/codex/adaca-workflow/SKILL.md) · [Codex 스킬 검색 경로](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

```bash
mkdir -p "$HOME/.agents/skills"
ln -s "$(pwd -P)/adapters/codex/adaca-workflow" "$HOME/.agents/skills/adaca-workflow"
```

새 채팅에서 `$adaca-workflow`를 선택하고 작업과 범위를 지정한다. 예를 들어 `$adaca-workflow 모바일 지도에서 선택한 위치 상세 화면을 검토해 주세요. PLAN과 DESIGN만 작성해 주세요.`로 시작할 수 있다.

<!-- artifact-upgrade -->
### 설치 갱신 / Upgrading an installation

엔진 **0.7.1**과 Claude Code 플러그인 **0.7.1**이며 표준은 **0.7.0**이다. 플러그인은 기본 브랜치, 엔진 파일은 별도 발행 이력에서 공급 여부를 확인한다. 현재 설치한 마켓플레이스에서 위 갱신 명령을 실행한다. 프로젝트 범위 설치는 두 번째 명령에 `--scope project`를 붙인다. `claude plugin list --json`에서 설치 경로·버전·범위를 확인하고 새 세션에서 사용한다. 각 저장소의 엔진 릴리스에서 해시를 확인한 휠을 배포판별 가상환경에 `python -m pip install --upgrade <wheel>`로 설치한다. 릴리스 전에는 아래 개발 설치를 사용한다.

Update the marketplace and plugin in their original scope. Check the default branch for plugin availability and the separate release history for engine artifacts. Check the installed version and path, then open a new session. Use a separate virtual environment and a verified wheel from the same repository for each edition. Keep existing project pins. [한국어](docs/adr/ADR-002.md) · [English](docs/adr/ADR-002.en.md)

엔진 버전은 `pyproject.toml`의 `project.version`, 플러그인 버전은 `.claude-plugin/plugin.json`의 `version` 한 곳에서 관리한다. `uv lock`으로 자체 패키지 항목을 맞춘다. 마켓 항목에 버전을 중복 선언하지 않는다. 검토한 체크아웃에서 `uv sync --locked --extra dev`로 개발 환경을 준비하고 활성화한다. Git, Claude Code, pip와 uv에 캐시된 PyYAML이 필요하다.

릴리스 담당자는 **후보와 독립된 공급 기록**에서 승인된 직전 엔진·플러그인 커밋의 전체 SHA를 각각 확인해 `PREVIOUS`, `PREVIOUS_PLUGIN`에 설정한다. 아래 갱신 예시는 두 채널 모두 공급된 경우에만 사용한다. 엔진을 처음 발행한다면 [최초 발행 절차](#first-engine)를 따른다. 두 채널이 같아도 각각 확인한다. 현재 후보의 `tools/release-baseline.json`에서 값을 복사하면 기록의 최신성을 검증할 수 없다.

Use the engine version in `pyproject.toml` and the plugin version in `.claude-plugin/plugin.json`. Keep the lockfile synchronized. In the trusted checkout, activate the locked development environment with Git, Claude Code, pip and PyYAML cached by uv. Set `PREVIOUS` and `PREVIOUS_PLUGIN` to independently approved full commit IDs of the last engine and plugin supplies. The upgrade examples require prior delivery on both channels. For an unpublished engine, follow the [first publication procedure](#first-engine). Check both channels even if they match. The embedded receipt cannot establish freshness.

```sh
: "${PREVIOUS:?approved prior engine commit required}"
: "${PREVIOUS_PLUGIN:?approved prior plugin commit required}"
python -m tools.artifact_versions . "$PREVIOUS" --plugin-ref "$PREVIOUS_PLUGIN"
python -m tools.verify_release .
python -m tools.check_upgrade --previous "$PREVIOUS" --previous-plugin "$PREVIOUS_PLUGIN" --scope both
```

공급 이력이 바뀌면 첫 명령의 출력을 검토해 `tools/release-baseline.json`을 갱신하고 커밋한 후 검증한다. 이전 기록은 원본과 함께 보존한다. `--installer-python <절대경로>`를 반복하면 여러 Python에서 등록 대역을 사용해 설치 조건을 확인한다. 지원 인터프리터에는 PyYAML이 필요하다. 실제 플러그인 갱신 검사는 별도의 격리된 로컬 Git 마켓에서 실행한다.

When supply history changes, review the generated receipt, update and commit `tools/release-baseline.json` before testing, and retain the original records. Repeat `--installer-python <absolute-path>` to exercise the shell installer using a registration stub. Supported interpreters need PyYAML. Real plugin upgrades use a separate local Git marketplace.

<a id="installation-paths"></a>
#### 설치 경로 확인 / Checking installed paths

[설치 검사](tools/check_upgrade.py)는 격리된 설치에서 갱신 직후(`upgrade`), 한 번 더 갱신한 직후(`retry`), 별도 신규 설치(`fresh`)를 각각 후보와 대조한다. 경로별 누락·잔존·내용·실행 권한과 플러그인의 설치 설정을 확인한다. 휠은 설치된 패키지의 소유 경로도 확인한다. 삭제한 모듈이 남으면 승격을 멈춘다. 캐시를 지워 시험을 통과시키지 말고 변경된 단위의 버전을 올린 후보로 다시 검증한다.

The [upgrade check](tools/check_upgrade.py) compares each upgrade, retry and fresh installation against the candidate. It checks missing or stale paths, contents, executable modes, plugin settings and wheel package ownership. If a deleted module remains, hold promotion. Preserve the cache evidence and retest a higher version of the affected unit.

검증한 후보의 파일 선택 규칙이 있는 체크아웃에서 실행한다. 버전을 건너뛰는 경우에도 `PREVIOUS`와 `PREVIOUS_PLUGIN`은 최신 공급 커밋을 유지한다. 아래 선택 인수에는 동일한 [승인 원장](#supply-history)에서 해당 단위의 공급이 확인된 더 이른 커밋의 전체 SHA를 지정한다. 한쪽만 건너뛰면 다른 쪽의 `--from-*`은 생략한다. 사용자·프로젝트 범위를 모두 확인한다.

Run in the trusted checkout containing the candidate selection rules. For a skip upgrade, keep both latest delivery references unchanged. Set each optional starting SHA to an earlier confirmed delivery in the same [ledger](#supply-history). Omit the corresponding `--from-*` for a unit starting at its latest delivery. Run both scopes.

```sh
COMMIT=$(git rev-parse --verify HEAD)
python -m tools.check_upgrade --candidate "$COMMIT" --scope both \
  --previous "$PREVIOUS" --previous-plugin "$PREVIOUS_PLUGIN" \
  --supply-approvals "$APPROVALS" --from-engine "$START_ENGINE" \
  --from-plugin "$START_PLUGIN"
```

`--scope both`는 같은 실행에서 사용자·프로젝트 설치를 별도 프로필로 검사한다. 조건이 같으면 휠의 갱신·재시도·신규 설치 결과만 공유한다. 환경이 달라지거나 비교 근거가 부족하면 휠 검사를 반복한다. 공급 이력이나 파일 해시가 바뀌면 중단한다. `--scope user` 또는 `--scope project` 단독 실행은 매번 자체 검사를 수행한다. 앞의 예시는 로컬 진단용이다. 공급 전에는 아래 절차로 실제 배포 파일까지 확인한다.

Use `--scope both` to test separate user and project profiles in one invocation. Only wheel results can be shared. Environment drift or missing comparison evidence triggers a repeat. Delivery drift or a hash mismatch stops the run. Standalone scopes never share results. The examples above are local diagnostics. For release coverage, use the command below with the built record.

#### 배포 후보 만들기와 재검증 / Building and rechecking a release candidate

승인한 HEAD에서 새 출력 경로를 사용한다. 공동 공급은 빌드 직후 같은 커밋과 `release.json`을 지정해 두 설치 범위를 한 번에 검사한다. `record=local-only` 결과는 발행 휠 검증 근거로 쓰지 않는다.

Confirm the approved HEAD and use a new output directory. For joint delivery, check both scopes against that commit and `release.json` immediately after building. A `record=local-only` run covers local wheels only.

```sh
REPOSITORY=https://github.com/23226004/ADACA
EDITION=adaca
COMMIT=$(git rev-parse --verify HEAD)
OUTPUT="$PWD/dist/$EDITION-$COMMIT"
python -m tools.release_candidate --previous "$PREVIOUS" --previous-plugin "$PREVIOUS_PLUGIN" --commit "$COMMIT" --repository "$REPOSITORY" --edition "$EDITION" --output "$OUTPUT"
python -m tools.check_upgrade --scope both --candidate "$COMMIT" \
  --previous "$PREVIOUS" --previous-plugin "$PREVIOUS_PLUGIN" \
  --release-record "$OUTPUT/release.json" || exit 1
# 게시 직전에 같은 환경에서 실행 / Run again immediately before publication
python -m tools.release_candidate --previous "$PREVIOUS" --previous-plugin "$PREVIOUS_PLUGIN" --commit "$COMMIT" --repository "$REPOSITORY" --edition "$EDITION" --output "$OUTPUT" --recheck
```

승인한 Git 파일로 소스 배포본을 만들고 검증한 뒤 Git 없는 폴더에서 휠을 재빌드한다. 두 파일과 `release.json`, `SHA256SUMS`를 함께 보관한다. 재검증이 실패하면 게시를 중단한다. `python -m tools.verify_release . --sdist <sdist> --wheel <wheel>`은 작업 폴더와 대조하는 개발용 검사다. [배포 기준](docs/adr/ADR-003.md)

The tool checks the source archive against selected Git blobs before rebuilding the wheel without Git. Keep both artifacts, `release.json` and `SHA256SUMS` together. Local `verify_release` compares against the working tree. Publication requires a successful pinned `--recheck`. Neither command publishes files. [Release policy](docs/adr/ADR-003.en.md)

[ADR-004](docs/adr/ADR-004.md)의 v2 지문은 경로, Git 실행 모드, SHA-256과 설치 단위별 설정을 비교한다. 직전 공급 기록은 별도로 확인한다. 기본 검사는 두 채널을 대상으로 한다. 엔진만 공급할 때는 갱신·후보·재검증 명령에 `--channel engine`을 사용한다. 플러그인만 공급할 때는 `check_upgrade --channel plugin`으로 두 범위를 검증하고 기존 엔진 파일을 보존한다. 플러그인 검증만으로 새 엔진 파일을 만들지 않는다.

같은 버전을 다시 발행하지 않는다. 공급 기록만 갱신했다면 기존 출력 폴더를 지정하고 `--recheck --original-record-sha256 <최초-release.json의-승인된-SHA256>`으로 원본을 확인한다. 구형 기록은 당시 계산법으로 먼저 검증한다. 같은 입력으로 재구성할 수 없으면 검증한 원본을 사용하거나 상위 버전으로 전환한다. 누락·불일치·미지원 형식이면 승격을 멈춘다.

[ADR-004](docs/adr/ADR-004.en.md) defines v2 over paths, Git modes, SHA-256 and unit-specific settings. Check the receipt separately. Both channels are checked by default. For engine-only supply pass `--channel engine` to upgrade, candidate and recheck. For plugin-only supply use `check_upgrade --channel plugin` for both scopes and retain the released engine artifacts.

Keep published files immutable. After a receipt-only refresh point to the original output and use `--recheck --original-record-sha256 <approved-original-release.json-hash>`. Verify legacy receipts with their historical algorithm. If inputs cannot be reconstructed, reuse a verified original or advance the version. Stop promotion for missing, mismatching or unsupported records.

<a id="supply-history"></a>
#### 과거 공급본 확인 / Verifying a previous delivery

위 예시는 목록 도입 전 0.1.0에서 처음 전환할 때 사용한다. 직전 공급본이 v2이면 `tools.artifact_versions`, `tools.check_upgrade`, `tools.release_candidate`(후보 생성과 재검사)에 `--supply-approvals "$APPROVALS"`를 추가한다. 승인 담당이 관리하는 저장소 밖의 최신 SQLite 이력 파일을 읽기 전용으로 연다. 아래 디렉터리 형식은 오프라인 대조에만 사용한다. 원본 기록이나 승인이 빠지면 작업을 중단한다.

The commands above cover the initial transition from unmarked 0.1.0. For each v2 delivery, add `--supply-approvals "$APPROVALS"` to receipt generation, upgrade checks, candidate build and recheck, and edition preparation. Use the current SQLite ledger outside the input repositories in read-only mode. The directory format below is for offline comparisons only. Stop if evidence is missing.

| 파일 / File | 승인 담당이 제공하는 값 / Required inputs |
|---|---|
| `engine.json`, `plugin.json` | 해당 v2 단위별 / Per v2 unit · `unit` (engine or plugin), `state` (delivered), `repository` (HTTPS), `edition`, `version`, `commit`, `tree`, `record_format` (release.json or plugin-release.json), `record_sha256`, `fingerprint` (format v2, sha256), `fields` |
| `records/<record_sha256>.json` | 공급 당시 기록 원본 바이트 / Unmodified record bytes. Engine fields are `{}`. Plugin fields capture `version`, `requires-python` and `dependencies` from the original pyproject.toml. |

보존한 최초 엔진 원본만 검증할 때는 아래 명령을 사용한다. `PUBLISHED`는 최초 커밋 전체 SHA, `ORIGINAL`은 네 파일을 보존한 폴더다. `APPROVED_SHA256`은 외부에서 승인한 최초 `release.json`의 해시다. 후보가 제공한 값으로 승인하지 않는다.

For a read-only check without rebuilding, use the original full commit, the directory containing all four files and the independently approved hash of the original `release.json`. The operator verifies approval freshness and access controls. [ADR-005](docs/adr/ADR-005.md) · [English](docs/adr/ADR-005.en.md)

`main`을 갱신하면 Claude Code 마켓에 반영된다. [승격 조건](docs/adr/ADR-005.md#5-최종-통합과-안정-채널-승격)에 따라 최종 커밋을 먼저 검증하고 채널별 승인을 확인한다. 중간 PR의 개별 병합은 피한다.

Updating `main` exposes the plugin to Claude Code. Follow the [promotion conditions](docs/adr/ADR-005.en.md#5-final-integration-and-stable-promotion) to verify the final commit and check channel approvals before a single update.

```sh
python -m tools.release_candidate --verify-original --commit "$PUBLISHED" \
  --repository "$REPOSITORY" --edition "$EDITION" --output "$ORIGINAL" \
  --original-record-sha256 "$APPROVED_SHA256"
```

#### 채널 승인과 실제 공급 확인 / Channel approvals and delivery confirmation

[승인 도구](tools/manage_supply.py)는 외부로 파일을 보내지 않는다. 배포판마다 저장소 밖의 전용 디렉터리에 하나의 SQLite 파일을 둔다. 승인 담당만 쓰고 후보 검증 환경에는 읽기 권한만 준다. `APPROVALS`는 이 파일의 절대경로다. 두 채널에서 무표기 0.1.0의 직전 공급을 각각 확인한 경우에만 아래 명령으로 초기화한다. 이후에는 항상 같은 파일을 사용한다.

The [operator tool](tools/manage_supply.py) never publishes files. Use a single SQLite file in a private directory per edition outside the checkout. Only the release operator writes to it. Give candidate verifiers read access. Set `APPROVALS` to its absolute path. Use this initialization only after independently confirming unmarked 0.1.0 deliveries on both channels. Keep using the same authoritative file.

```sh
python -m tools.manage_supply --ledger "$APPROVALS" init \
  --previous "$PREVIOUS" --previous-plugin "$PREVIOUS_PLUGIN"
python -m tools.manage_supply --ledger "$APPROVALS" status
```

1. `status`의 `delivered`에서 대상 단위의 `approval_id`를 검증 전에 `PREVIOUS_ID`로 고정한다. `pending`은 공급을 확인하기 전까지 기준에 포함하지 않는다. 동시 공급도 엔진과 플러그인에 각각 승인한다.
2. 엔진 또는 동시 공급은 검증한 네 파일 중 `release.json`을 사용한다. 플러그인 단독 공급은 아래 첫 명령으로 별도 기록을 만든다. 기록을 검토한 후 원본 파일과 독립적으로 확인한 해시를 `RECORD`와 `RECORD_SHA256`에 넣는다.
3. `approve`가 반환한 `approval_id`와 실행별 고유한 `ATTEMPT`로 권한을 요청한다. `begin`의 종료 코드가 0이고 `granted`가 참일 때만 그 실행이 외부 공급을 한 번 시도한다. 중복 요청은 종료 코드 3이다.

Capture the unit's delivered approval ID before verification. Pending entries never advance the baseline. Approve each unit independently, even for a joint delivery. Use the verified engine bundle's `release.json` or create a separate plugin record with the first command below. Verify the original hash independently. Use the returned approval ID and a unique attempt ID. Only exit code 0 with `granted=true` authorizes one external attempt. Replays exit with code 3.

```sh
# 플러그인 단독 공급에만 사용 / Only for a plugin-only delivery
python -m tools.manage_supply --ledger "$APPROVALS" plugin-record \
  --commit "$COMMIT" --output "$ARCHIVE/plugin-release.json"

# UNIT=engine or UNIT=plugin
python -m tools.manage_supply --ledger "$APPROVALS" approve --unit "$UNIT" \
  --previous-id "$PREVIOUS_ID" --record "$RECORD" --record-sha256 "$RECORD_SHA256"
python -m tools.manage_supply --ledger "$APPROVALS" begin \
  --approval-id "$APPROVAL_ID" --attempt "$ATTEMPT"
```

이후 명령에도 같은 `--approval-id`와 `--attempt`를 사용한다. 응답 유실 시 재발행을 멈춘다. 아래 확인값은 실제 공급처에서 독립적으로 확보한다. 원본 기록을 별도로 보존한다. 이력에 저장한 기록이 손상되면 이력 파일 옆의 `records/<record_sha256>.json`을 같은 승인 해시로 검증한다.

Keep the same approval and attempt IDs for the actions below. Stop on lost responses. Obtain observations from the actual destination. Retain independent originals. If the stored record is damaged, the reader checks the sibling `records/<record_sha256>.json` against the same approved digest.

| 명령 / Action | 확인할 근거와 효과 / Evidence and result |
|---|---|
| `uncertain` | 응답 유실, 재공급 잠금 유지 / Lost response, keep the attempt blocked. |
| `confirm --artifacts "$OBSERVED_DIR"` | 발행처에서 가져온 소스·휠 해시 일치 시 엔진만 갱신 / Advance only the engine after both observed hashes match. |
| `confirm --market-commit "$OBSERVED_SHA"` | 실제 마켓 커밋 일치 시 플러그인만 갱신 / Advance only the plugin after matching the observed commit. |
| `not-delivered --reference "$EXTERNAL_AUDIT_ID"` | 담당자가 외부 미공급을 확인한 경우에만 근거를 남기고 새 시도 ID로 재개 / Operator attestation of confirmed absence permits a new attempt ID. A timeout is insufficient. |

<a id="first-engine"></a>
#### 기존 플러그인과 엔진 최초 발행 / First engine publication with an existing plugin

기존 마켓 플러그인이 무표기 0.1.0이고 담당자가 **엔진 미발행을 확인**한 배포판에만 사용한다. 조회 결과가 비었거나 원장을 잃어버렸다면 중단하고 이력을 대조한다. 담당자가 권한과 조사 범위를 확인하고 저장소 밖에 결정 원본을 보존한다. `FIRST_ENGINE`은 독립적으로 확인한 원본 바이트의 SHA-256이다.

Use this path only for a verified unmarked 0.1.0 plugin and an explicit finding that the engine has never shipped. Stop and reconcile missing or conflicting history, including a lost ledger. Check the reviewer's authority and the scope of the search. Keep the decision outside the checkout and independently verify its exact byte digest (`FIRST_ENGINE`).

- `DECISION`은 UTF-8 JSON 파일이다. / `DECISION` is a UTF-8 JSON file.
- 필수 문자열 / Required strings — `repository`, `edition`, `unit` (`engine`), `decision` (`unpublished`), `reviewer`, `reviewed_at` (시간대 포함 ISO 8601 / ISO 8601 with offset), `scope`.
- `references`는 근거 식별자 문자열을 하나 이상 담는 배열이다. 중복 키나 다른 필드는 허용하지 않는다. / Include one or more nonempty evidence IDs in `references`. Duplicate keys and extra fields are rejected.

```sh
python -m tools.manage_supply --ledger "$APPROVALS" init \
  --first-engine "$FIRST_ENGINE" --previous-plugin "$PREVIOUS_PLUGIN" < "$DECISION"
python -m tools.manage_supply --ledger "$APPROVALS" status
```

`engine_start`는 초기 판단이다. 현재 공급은 `delivered`, 미확정 작업은 `pending`으로 확인한다. 초기에는 플러그인만 공급된 상태다. 그 ID를 `PREVIOUS_ID`로 고정한다. 후보의 `tools/release-baseline.json`에는 `repository`, `edition`, `"engine":{"state":"unpublished"}`와 직전 `plugin`의 `commit`·`version`·`format`·`sha256`만 넣는다. 결정 원본과 확인자 정보는 넣지 않는다.

`engine_start` records the initial finding. Read `delivered` for current deliveries and `pending` for unfinished work. Pin the initial plugin's approval ID as `PREVIOUS_ID`. The candidate receipt contains only the repository, edition, explicit unpublished engine marker and the four prior plugin fields above. Keep reviewer details and evidence out of the package.

```sh
python -m tools.release_candidate --commit "$COMMIT" --repository "$REPOSITORY" \
  --edition "$EDITION" --output "$OUTPUT" --supply-approvals "$APPROVALS" \
  --first-engine "$FIRST_ENGINE" --previous-plugin "$PREVIOUS_PLUGIN"
python -m tools.check_upgrade --candidate "$COMMIT" --scope both \
  --first-engine "$FIRST_ENGINE" --previous-plugin "$PREVIOUS_PLUGIN" \
  --supply-approvals "$APPROVALS" --release-record "$OUTPUT/release.json"
```

최초 엔진에는 `--from-engine`을 지정하지 않는다. 보관 휠을 빈 환경에 설치하고 강제 재설치한 뒤 별도 신규 설치와 비교한다. 이전 프로젝트는 구형 플러그인으로 만들고 원래 표준으로 복구할 때 파일이 유지되는지 확인한다. 두 범위의 플러그인 갱신·재시도·신규 설치도 검사한다.

Omit `--from-engine` for a first publication. Install the retained wheel, force a reinstall and compare both with a second clean environment. Check an existing project created by the old plugin against its original standard without changing its files. Test plugin upgrade, retry and fresh install in both scopes.

1. 플러그인 승인 전에 같은 명령에 `--recheck`를 추가해 확인한다. 공동 `release.json`과 검토한 해시를 고정한다. 기존 `approve --unit plugin` 명령에서 `--previous-id`를 유지하고 `--first-engine "$FIRST_ENGINE"`을 추가한다.
2. `begin`과 실제 마켓 커밋의 `confirm`이 끝나면 **같은 기록**으로 `approve --unit engine`을 요청한다. 이때만 `--previous-id`를 `--first-engine "$FIRST_ENGINE"`으로 대체한다.
3. 엔진에 별도 `begin`을 사용한다. 발행처의 소스·휠·`SHA256SUMS`를 모두 대조한 `confirm`만 엔진 공급을 확정한다. 응답 유실 시 위 재시도 절차를 따른다. 이후에는 확인된 두 공급 ID를 사용한다.

Before plugin approval, repeat the build command with `--recheck`. Pin the joint `release.json` and its reviewed hash. Add `--first-engine "$FIRST_ENGINE"` to the plugin approval and keep its previous ID. After a granted attempt and market confirmation, approve the engine using the **same record** and replace `--previous-id` with `--first-engine "$FIRST_ENGINE"`. Request a separate grant. Confirm the observed source archive, wheel and `SHA256SUMS` together. Apply the retry rules above on a lost response. Future approvals use the actual delivery IDs.

**독립 복원 / Independent restoration**

승인·시도·확인 후마다 `checkpoint`의 `state_sha256`을 별도 권한으로 보존한다. SQLite 백업과 결정 원본, 승인한 네 파일을 별도 위치에 보관한다. 원장과 후보에 접근할 수 없는 환경에서 사본을 복원하고 독립 보관한 지문을 입력한다. 승인 ID와 미확정 시도를 실제 공급처와 대조한 뒤에만 재개한다.

After each approval, attempt or confirmation, retain `state_sha256` under separate access controls. Back up SQLite, the decision and the four original files. Restore without access to the primary or candidate, then compare against the independently kept digest. Reconcile IDs and outstanding attempts with the real channel before resuming.

```sh
python -m tools.manage_supply --ledger "$APPROVALS" checkpoint
python -m tools.manage_supply --ledger "$RESTORED" verify-restore --state-sha256 "$STATE_SHA256"
```

#### 파생판 생성과 재시도 / Preparing and retrying a derived edition

검토한 도구 체크아웃에서 `tools.prepare_edition`을 실행한다. 파생판은 구형 직전 기록에도 외부 SQLite 승인 이력과 [검토 입력](#edition-inputs)이 필요하다. 두 저장소와 승인 자료 밖에 있는 로컬 출력 경로를 지정한다. 검증이 끝나면 기존 경로를 교체하지 않는 이름 변경으로 한 번만 공개한다. 이 기능을 지원하지 않는 파일시스템에서는 중단한다.

| 결과 / Result | 다음 행동 / Next action |
|---|---|
| `PASS created` | 검증된 새 결과를 사용한다. Use the new validated tree. |
| `PASS reused` | 기존 결과를 그대로 사용한다. The existing tree matched a freshly validated candidate, including history, file contents and modes. |
| 충돌 / Conflict | 기존 경로를 보존하고 입력을 확인한 뒤 새 경로를 지정한다. Preserve the existing result, review inputs and choose a new path. |
| 중단·응답 유실 / Interrupted or response lost | 같은 입력과 최종 경로로 다시 실행한다. Retry with the same inputs and destination. |

대상의 루트 Markdown 문서, `docs/`의 고유 문서와 가이드 부속 파일, `standard/DECISIONS.md`, `.standard/`, `standard/versions/`와 지원 지문은 대상 기준 커밋에서 유지한다. 공통 가이드, 현재 버전 표기, Codex 스킬 조회 구간은 검토 규칙을 따른다. `ref/`는 생성 폴더에 넣지 않는다. 최종 커밋에서 기존 자료의 경로·내용·실행 권한을 대조하므로 대상 디렉터리를 통째로 교체하지 않는다.

Keep the target's root Markdown files, local documents, guide assets, `standard/DECISIONS.md`, project marker, archived standards and support pins. The shared guides, current version slots and Codex lookup block follow the reviewed rules. Leave `ref/` in the destination repository. Final verification checks paths, bytes and executable bits including those references. Apply only reviewed changes.

강제 종료 뒤 남은 `.autodocs-edition-*`는 최종 결과로 사용하지 않는다. 소유자와 실행 종료를 확인하기 전에는 정리하지 않는다.

Run from a reviewed tool checkout with a local destination outside both repositories and the approval store. Supply the [reviewed inputs](#edition-inputs) and external SQLite history even for legacy deliveries. Publication requires an atomic rename that cannot overwrite an existing path. Leave abandoned staging folders alone until their owner and termination are confirmed.

<!-- /artifact-upgrade -->

### CLI 로 (플러그인 없이, CI 등)

```bash
python -m pip install --upgrade .                                    # 이 체크아웃에서 설치
autodocs --root /path/to/project check                                # PR 게이트: exit 1 이면 위반
sh ~/projects/autodocs/bin/py.sh ~/projects/autodocs/bin/autodocs --root . audit   # 설치 없이 체크아웃에서
pip install -e ".[dev]" && autodocs --root /path/to/project audit    # 개발 설치
autodocs --root /path/to/project init --name my-app --kind web --language python --api --db
pytest
```

이 저장소의 로컬 개발 환경은 `uv sync --locked --extra dev`로 준비할 수 있다. 준비한 뒤에는 `.venv/bin/autodocs audit`과 `.venv/bin/autodocs check`를 사용할 수 있다.

### 배포 파일 검증

체크아웃 루트에서 실행한다. 휠은 엔진·표준·한영 가이드와 색인을 제공한다. Claude Code 플러그인과 Codex 스킬은 위 설치 절차를 사용한다. Gemini는 포인터만 지원한다.

```bash
python -m tools.verify_release .
uv build
python -m tools.verify_release . --wheel dist/autodocs-0.7.1-py3-none-any.whl --sdist dist/autodocs-0.7.1.tar.gz
```

`verify_release`와 휠·소스 배포본 빌드는 같은 사전 검사를 실행한다. 기본판과 `standard/versions/index.yaml`에 등록된 이전 판의 문서 템플릿을 모두 렌더링한다. 조건부·선택 문서도 포함한다. 필수 제목이나 포인터의 `$context_path`가 빠지면 오류에 표시된 판과 템플릿을 확인한다.

이전 판을 동봉할 때는 [색인 생성기](tools/build_standard_index.py)로 보관본 경로를 지정한다. 원본에서는 `python -m tools.build_standard_index versions/0.1.0 versions/0.2.0 versions/0.3.0 versions/0.4.0 versions/0.5.0 versions/0.6.0`로 출력한 내용을 검토한 뒤 `standard/versions/index.yaml`에 저장한다. 기본판을 포함해 같은 `(edition, version)`을 두 번 등록할 수 없다. 중복은 해당 행을 정리하고, 지문이 다르면 원래 묶음을 복원한 뒤 다시 검사한다.

<a id="edition-inputs"></a>
### 파생판 생성과 최종 커밋 검증 / Reviewed edition inputs

[ADR-006](docs/adr/ADR-006.md)에 따라 생성과 검증에 **같은 외부 검토 JSON**을 표준 입력으로 전달한다. 기존 `--edition`, `--previous-ref`, `--previous-plugin-ref`, `--plugin-version`은 이 입력으로 대체한다. 검토자가 `SOURCE`와 `TARGET`의 `origin`을 확인하고 대상의 `origin/main`을 두 실행 전에 각각 갱신한다. 명령은 로컬 Git 객체만 읽는다. 도구 체크아웃과 비교 원본은 다른 커밋이어도 된다.

Pass **the same externally reviewed JSON** on stdin twice. Use a trusted tool checkout and refresh the destination's `origin/main` before each run. The commands read local commits only. Keep the source pin, destination base and confirmed deliveries independent of the final candidate. [ADR-006 in English](docs/adr/ADR-006.en.md)

| JSON 객체 / Object | 필수 키 / Required keys | 근거 / Evidence |
|---|---|---|
| `source` | `repository`, `commit`, `edition`, `version`, `digest` | 검토한 원본의 표준 / Pinned upstream standard |
| `target` | `repository`, `edition`, `base_sha`, `main_sha` | 대상 설정·문서 기준과 검토한 기본 브랜치 / Target base and reviewed main |
| `goals` | `standard`, `digest`, `engine`, `plugin`, `channel` | 대상 표준 버전·지문과 독립 목표 / Target standard version and digest, independent versions and `both`, `engine` or `plugin` |
| `prior.engine`, `prior.plugin` | `commit`, `version`, `format`, `sha256`, `approval_id`, `record_sha256` | SQLite의 채널별 최신 공급 확인. `fingerprint`의 두 키를 펼친다 / Latest delivered heads with flattened fingerprint fields. Use JSON `null` for `record_sha256` only with `v1` |

최초 발행은 `prior.engine`만 `{"state":"unpublished","evidence_sha256":"<64 hex>"}`로 바꾼다. `prior.plugin`은 기존 공급값을 유지하고 `goals.channel`은 `both`로 정한다. 해시는 내장 기록에서 제외한다.

For a first engine, use the unpublished object above for `prior.engine`, retain the full prior plugin delivery and require `goals.channel` to be `both`. Keep the evidence digest out of the embedded receipt.

저장소는 `https://github.com/OWNER/REPO`, 커밋은 소문자 40자리, 지문·승인 ID는 소문자 64자리, 버전은 `major.minor.patch`로 작성한다. `REVIEW`는 후보 밖에서 검토한 원문, `APPROVALS`는 읽기 전용으로 여는 외부 SQLite 파일이다. [입력 계약](tools/edition_inputs.py) · [실행 예제를 포함한 테스트](tests/contract/test_edition_inputs.py)

Use canonical GitHub HTTPS URLs without `.git`, full lowercase 40-digit commit IDs, 64-digit digests and approval IDs, and three-part versions. Set `REVIEW` to the external record and `APPROVALS` to the SQLite ledger. Apply only the reviewed output changes to the destination base. Preserve local files absent from the output. Pin `CANDIDATE` to the full final commit before the second command.

```bash
python -m tools.prepare_edition "$TARGET" "$OUT" --source "$SOURCE" \
  --review-input - --supply-approvals "$APPROVALS" < "$REVIEW"

# Review and commit the allowed changes in TARGET, then set CANDIDATE.
python -m tools.verify_release "$TARGET" --upstream "$SOURCE" --candidate "$CANDIDATE" \
  --review-input - --supply-approvals "$APPROVALS" < "$REVIEW"
```

대상 기준에 허용된 변경만 반영하고 출력에 없는 고유 파일은 유지한다. `CANDIDATE`에는 그 결과를 검토한 최종 커밋을 지정한다. 엔진과 플러그인의 목표가 다르면 두 버전이 따로 표기된 안내를 대상 기준에 먼저 준비한다. 표준 변경은 별도로 이관한다. 두 명령의 `review` 해시와 도구 커밋을 대조한다. `-dirty`가 붙은 실행은 개발용이다.

Compare the reported review hashes and tool commits. Treat dirty tool checkouts as development runs. Separate engine and plugin goals require distinct version slots in the destination instructions. Run standalone package checks separately. A successful comparison does not authorize delivery.

### 프로젝트가 채택한 표준으로 검사하기

`init`과 `adopt`는 새 프로젝트 마커에 배포판(`standard_edition`), 버전(`standard_version`), SHA-256 지문(`standard_digest`)을 기록한다. 이후 `init`, `adopt`, `audit`, `check`, `workflow`와 훅은 마커가 지정한 표준을 사용한다. 이전 마커는 그대로 유지한다. 지문이 없는 마커는 최초 채택 당시의 파일 내용까지 확인할 수 없다.

요청한 버전이 없거나 지문이 다르면 CLI가 종료 코드 2로 멈춘다. 해당 버전의 원본 묶음을 복원하거나 `manifest.yaml`을 포함한 원본 디렉터리를 지정해 다시 검사한다.

```bash
autodocs --standard /path/to/original/standard --root /path/to/project check --json
```

새 프로젝트는 표준 **0.7.0**을 사용한다. 원본 배포판에서는 0.6.0, 0.5.0, 0.4.0, 0.3.0, 0.2.0과 PR #5의 0.1.0 및 각 판의 한·영 가이드를 함께 제공한다. PR #4의 0.1.0은 지문이 달라 원본을 따로 지정해야 한다. 기존 마커는 자동 전환하지 않는다.

- [D-07 복구와 수동 전환](standard/DECISIONS.md#복구와-수동-전환)에서 원본 확보, 복사본 검증과 되돌리기 절차를 확인할 수 있다.
- [ADR-001 한국어](docs/adr/ADR-001.md) · [English](docs/adr/ADR-001.en.md)에 배포판별 지원 범위와 두 원본 지문을 기록했다. 엔진·휠·플러그인 버전은 독립적으로 관리한다.

## 문서 안내

| 문서 | 경로 | 용도 |
|---|---|---|
| **표준 진입점** | [manifest.yaml](standard/manifest.yaml) | 표준 버전, 프로필, 스캔 정책, 영역별 파일 경로 |
| 문서와 구조 | [docs](standard/sections/docs.yaml) · [structure](standard/sections/structure.yaml) | 문서별 경로·조건·제목과 프리셋별 계층 디렉터리 |
| 검사와 작업 절차 | [compliance](standard/sections/compliance.yaml) · [workflow](standard/sections/workflow.yaml) | 상태·검사 기준과 작업 순서 |
| 도구 연결 | [adapters](standard/sections/adapters.yaml) | 도구별 포인터와 제공 기능 |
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

이 프로젝트는 자신이 정의한 AI Harness Engineering Standard v0.7.0 을 스스로 따른다 (`.standard/project.yaml`, `autodocs audit` → compliant).

## 영감을 받은 곳 / Inspiration

ADACA는 여러 프로젝트에서 반복해서 마주친 두 가지 질문에서 출발했다. **이번 변경에는 어떤 원칙을 적용할까? 의도대로 동작하는지 어떻게 확인할까?**

ADACA grew out of two questions that kept coming up across projects. **Which principles apply to this change? How can we verify that it works as intended?**

| 참고 자료 / Source | ADACA에 반영한 점 | How it shaped ADACA |
|---|---|---|
| [bkit for Claude Code](https://github.com/ww-w-ai/bkit-claude-code) · [참조 노트](ref/bkit-reference-notes.md) | 세션을 시작할 때 프로젝트 상태와 다음 행동을 안내하고, 훅 설정이 실제로 동작하는지 테스트한다. | At session start, the plugin reports project status and suggests a next step. Tests verify hook behavior. |
| AI Harness Engineering · [문서 표준](ref/AI_Harness_Engineering_Documentation_Standard.md) · [구조 표준](ref/AI_Harness_Engineering_Project_Structure_Standard.md) | 프로젝트의 계층과 문서 규칙을 하나의 매니페스트에 정의하고, 코드 변경의 영향을 받는 문서를 함께 갱신한다. | One manifest defines project layers and documentation rules. Teams update affected documents alongside the code. |
| 바이브코딩 용어집 · [단계별 점검표](https://github.com/23226004/ADACA/blob/7a805eaaf66f378405ee95311a020875dd5ffd12/docs/guides/engineering-workflow.md) | DESIGN에서 코드 스멜을 미리 찾고, CHECK에서 반복해 발견한 문제는 ANALYSIS에서 다음 작업의 점검 기준으로 남긴다. | The glossary inspired checks for code smells during DESIGN. In ANALYSIS, recurring CHECK findings become checks for future work. |
| IEEE SWEBOK · CS2023 · [원칙 목록과 출처](https://github.com/23226004/ADACA/blob/7a805eaaf66f378405ee95311a020875dd5ffd12/docs/guides/software-engineering-principles-catalog.md) | 두 자료로 원칙의 수집 범위를 정하고, 관심사의 분리 같은 공통 원칙을 모듈 경계와 구현 사례에 연결했다. | These references shaped the scope of the catalog. The map connects principles such as separation of concerns to module boundaries and implementation examples. |
| UI·UX 사례와 실험 · [디자인 가이드](https://github.com/23226004/ADACA/blob/7a805eaaf66f378405ee95311a020875dd5ffd12/docs/guides/ui-ux-design-principles.md) | 같은 콘텐츠로 시안을 비교하고, 긴 문구나 느린 로딩에서도 사용자가 과업을 끝낼 수 있는지 확인한다. | Teams compare designs with the same content and check whether users can complete the task with long text or slow loading. |
