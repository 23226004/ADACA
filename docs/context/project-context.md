# 프로젝트 컨텍스트 — autodocs

> AI 도구와 신규 참여자가 작업 전에 가장 먼저 읽는 문서. **현재 상태**만 적는다. 과거 이력은 ADR·CHANGELOG·Git 에서 찾는다.

## 프로젝트 요약

회사 엔지니어링 표준(문서·구조·워크플로우)을 AI 코딩 도구가 실제로 따르게 만드는 도구.
세 층으로 나뉜다: (1) `standard/` — 도구 중립 표준 데이터(SSOT), (2) `src/autodocs/` — 결정론적 Python 엔진, (3) 앱별 얇은 어댑터(Claude 플러그인과 Codex 스킬).
판단이 필요 없는 일(구조 생성, 검사)은 엔진이, 판단이 필요한 일(기존 코드의 계층 분류, 문서 내용 작성)은 AI가 한다.

## 현재 상태

- 단계: 개발. 엔진 0.7.0과 Claude Code 플러그인 0.7.0은 독립 채널로 공급한다. 플러그인은 기본 브랜치, 엔진은 발행처의 파일과 확인된 원장 이력을 기준으로 한다. 과거 0.1.0 실세션 기록과 이번 격리 설치 검증을 구분한다.
- [ADR-002](../adr/ADR-002.md)에 따라 엔진은 `pyproject.toml`의 `project.version`, 플러그인은 `.claude-plugin/plugin.json`의 `version`에서 관리한다. 설치 변경은 각 저장소의 직전 배포 기록과 비교한다.
- [ADR-003](../adr/ADR-003.md)에 따라 배포 경로는 [파일 선택 규칙](../../tools/release_files.py)에서 관리한다. 게시 전에는 [고정 커밋 빌드와 재검증](../../README.md)을 모두 통과해야 한다. 작업 폴더를 기준으로 한 검사는 개발용이다.
- [ADR-004](../adr/ADR-004.md)에 따라 동일한 입력 목록에서 엔진과 플러그인의 v2 지문을 계산한다. 승인된 직전 공급 커밋을 채널별 외부 이력에서 확인한다. 기존 발행 파일은 교체하지 않는다.
- [ADR-005](../adr/ADR-005.md)를 채택했다. CHECK 6차에서 S4-01~05를 검증하고 P1 S4를 해소했다. 후보 검사는 [채널별 외부 승인 이력](../../README.md#supply-history)을 읽기 전용으로 사용한다. 실제 공급이 확인된 단위만 다음 기준으로 올린다. [설치 검사](../../tools/install_paths.py)는 갱신·재시도·신규 설치를 각각 후보와 대조한다. [파생판 생성](../../tools/prepare_edition.py)은 검증이 끝난 결과만 원자적으로 공개하며 기존 결과를 보존한다. 저장소별 통합 PR에서 최종 커밋을 검증한다. 승인 원장 복원과 별도 승격 승인을 확인하기 전에는 공급 경로인 `main`을 변경하지 않는다.
- [엔진 최초 발행](../../README.md#first-engine)은 기존 플러그인과 미발행 결정 원본을 함께 확인한다. 원장에는 확인된 채널만 공급으로 기록한다. 같은 공동 기록의 플러그인 공급을 확인한 뒤 첫 엔진을 승인한다. 미확정 시도는 대사 전까지 재실행하지 않는다. 최초 설치·재설치에는 보관 휠을 사용한다. 복원 사본은 독립 보관한 원장 지문과 대조한다.
- [ADR-006](../adr/ADR-006.md)의 파생판 생성과 최종 커밋 검사는 [같은 외부 검토 입력](../../README.md#edition-inputs)과 대상의 읽기 전용 SQLite 공급 이력을 사용한다. 원본과 대상의 표준, 엔진과 플러그인 목표를 별도로 대조한다. 대상 고유 문서와 보관본을 보존하고 최종 커밋에서 원본 자료도 대조한다. [설치 검사](../../README.md#installation-paths)는 `--scope both`로 두 범위를 검사하며 동일 실행·동일 조건의 휠 결과만 공유한다. 공급 전에는 `--release-record`로 발행할 휠까지 대조한다.
- [ADR-007](../adr/ADR-007.md)에 따라 공통 도구는 검토한 [선택 규칙](../../tools/prepare_edition.py)에 등록한다. 생성 전 원본의 미등록 경로와 대상의 파일 유실을 차단하고 임시 결과와 최종 후보를 각각 대조한다. 후보 커밋 검사는 `tools.verify_release --upstream`을 사용한다.
- 표준 버전: 0.7.0 (형식 2). 자체 마커는 기본판의 배포판·버전·지문에 고정한다. 기존 프로젝트는 [ADR-001](../adr/ADR-001.md)과 [D-07 복구 절차](../../standard/DECISIONS.md#복구와-수동-전환)에 따라 수동 전환한다.

## 기술 스택

- Python 3.10+, PyYAML, pytest, hatchling
- 외부 서비스 연동 없음. 네트워크 사용 없음.

## 아키텍처 요약

계층 구조 (상세: `docs/architecture/architecture.md`)

- L0 foundation: `src/autodocs/foundation/` — 타입(계약)·예외·경로 정책(norm_rel/safe_path). 표준 라이브러리만.
- L1 platform: `src/autodocs/platform/` — 파일 시스템 스캔, YAML, 표준 탐색·버전 선택·지문 대조·manifest 스키마 검증, import 추출
- L2 features: `src/autodocs/features/` — project·layout·profile·state·checks·init·adopt·audit·report
- L3 customization: `src/autodocs/customization/` — 비어 있음 (변형은 manifest 데이터로 표현)
- 진입점: `src/autodocs/cli.py` — argparse 디스패처, 판단 로직 없음
- 어댑터(Claude): `.claude-plugin/plugin.json`(최소 키) · `bin/autodocs`(설치 없는 런처) · `commands/std-*.md` 4개 · `skills/standard-workflow/SKILL.md` · `hooks/{session_start,post_write,stop}.py` + `hooks.json`. 규칙 본문은 담지 않고 manifest 와 project-context 를 가리킨다
- 어댑터(Codex): [`$adaca-workflow`](../../adapters/codex/adaca-workflow/SKILL.md)가 ADACA의 공통 작업 프로세스와 원칙 문서를 현재 작업 프로젝트에 적용하도록 안내한다.

의존성은 위→아래(L3 → L0)만 허용. `autodocs check` 의 C05 가 이 저장소 자신에게도 적용된다.

## ADACA 기본 작업 방식

이 저장소에서 작업하는 Codex 세션은 일반 요청에도 [ADACA 워크플로 스킬](../../adapters/codex/adaca-workflow/SKILL.md)을 기본으로 읽고 적용한다. 작업 조건에 맞는 단계와 근거를 고른다. 작은 수정은 요청 범위 확인, 수정, 변경 비교로 짧게 진행한다.

파일로 작성하는 작업 문서는 [작업 문서 저장 위치와 제목](../guides/engineering-workflow.md#작업-문서-저장-위치와-제목)을 따른다.

### 작업 요약

일반 질문과 도구 없는 답변도 결과를 먼저 적고 구분선 뒤에 **📊 ADACA 작업 요약** 또는 **📊 ADACA Work Summary**를 응답 언어로 한 번만 붙인다. [공통 표준](../../standard/sections/workflow.yaml)의 `workflow.work_summary`와 [한글 가이드](../guides/engineering-workflow.md#workflow.summary)를 따른다. 실제 적용 내용, 관련된 생략 사유, 작성·갱신한 문서 링크, 필요한 다음 행동을 해당하는 행에만 적는다. JSON 전용 등 엄격한 출력 형식을 지킨다. 보조 테스트와 사후 기록은 해당 단계에 포함한다. 사용자 입력이 필요하면 다음 단계, 요청할 내용과 답을 받은 뒤 할 일을 한 행에 쓴다.

### 작업 문서

[workflow.work_documents] `docs/tasks/<task>/<stage>.md`가 기본이며 기존 파일명 규칙은 유지한다. 작업 전에 선택한 판의 선행 기록 조건을 확인한다. 저장 직전에 `.venv/bin/autodocs workflow --tool codex --lang ko --stage PLAN --json`에서 PLAN을 해당 단계로 바꿔 `work_documents.next_title_prefix`를 확인한다. 첫 줄은 `# YYYY-MM-DD · NN · 단계 · 제목`으로 쓴다. 단계는 PLAN, DESIGN, DO, CHECK, ANALYSIS 중 하나다. 요약 링크에는 `work_summary.documents`에 따라 저장한 첫 H1에서 `# 날짜 · 순번 · `만 빼고 회차와 제목 전체를 그대로 옮긴다. 수정·번역은 원래 번호와 단계를 유지한다. 저장한 경로와 제목을 확인하고 C12를 포함해 검사한다.

### 실행과 검증

로컬 개발 가상환경이 있으면 `.venv/bin/autodocs audit`과 `.venv/bin/autodocs check`로 검사한다. 설치된 `autodocs` 명령도 사용할 수 있다.

검사 결과를 JSON으로 저장할 때는 `.venv/bin/autodocs check --json > check-result.json`을 사용한다. Claude 시작 훅은 [CLI](../../src/autodocs/cli.py)와 명령·옵션 이름을 공유하며 플러그인 설치 경로에 맞는 실행 예시를 전달한다.

`autodocs workflow --tool codex --lang ko --context retry --json`으로 단계·원칙·근거를 조회한다. 일반 작업에서는 `--context retry`를 생략한다. 새 계층·의존성·절차의 도입을 검토할 때는 `--context overengineering`으로 단순한 대안과 비교하고 판단 근거를 기록한다. [단계별 가이드](../guides/applying-engineering-principles.md)와 [지도](../guides/software-engineering-principles-map.md)의 항목 ID는 한·영 양쪽에 유지한다.

배포 전에는 `python -m tools.verify_release .`으로 기본판과 보관본의 템플릿, 버전 색인, 가이드와 설치 자료를 검증한다. 휠과 소스 배포본도 빌드 시작 시 [같은 검사](../architecture/architecture.md#빌드-전-표준-검증)를 실행한다.

## 공통 규칙

- **manifest 가 규칙의 원천이다.** 검사 항목·문서 종류·계층 이름을 코드에 하드코딩하지 않는다. 새 check 는 manifest 에 선언 + `features/checks/` 레지스트리에 등록, 둘 중 하나만 하면 테스트가 실패한다.
- 파일 시스템은 명령당 **한 번만** 걷는다 (`platform.fs.scan` → `Snapshot`). check 는 Snapshot 만 본다.
- 훅은 **Guide, don't block**: 차단은 `check`(PR 게이트)에서만. 훅은 fail-open(어떤 예외도 exit 0), 출력 6,000자 상한, Stop 알림은 세션당 1회. hooks.json 의 timeout 은 초 단위이며 `tests/contract/test_hooks_json.py` 가 계약을 고정한다.
- `init` 은 기존 파일·마커를 절대 덮어쓰지 않는다. 엔진이 읽거나 쓰는 모든 경로는 `foundation.safe_path` 를 거친다 (manifest 값도 신뢰하지 않음). 심링크는 목적지가 root 안일 때만 허용.
- **대상 프로젝트의 입력은 엔진을 죽이지 않는다.** 잘못된 project.yaml, 권한 없는 파일, 심링크 루프, FIFO 는 finding 이 되지 exit 2 가 되지 않는다. exit 2 는 manifest·CLI·표준 위치 같은 엔진 쪽 문제에만.
- 엔진은 판단하지 않는다. "이 파일이 어느 계층인가" 같은 판단은 계획서(PROP-000)로 AI/사람에게 넘긴다.
- 코드와 문서는 같은 PR 에서 함께 변경한다. 작업 종료 전 `PYTHONPATH=src python -m autodocs check` 와 `pytest` 통과.

## 용어집

| 용어 | 정의 |
|---|---|
| manifest | [진입점](../../standard/manifest.yaml)이 [다섯 영역](../../standard/sections/)을 연결한다. 엔진은 기존 단일 파일도 같은 구조로 읽는다. |
| ProjectLayout | 표준과 프로필에서 결정한 문서·계층·포인터·마커 경로. 생성과 검사가 같은 계산 규칙을 사용한다. |
| 마커 | `.standard/project.yaml`. 프로필과 채택 버전을 보관한다. 신규 마커는 배포판과 SHA-256 지문을 포함한다. |
| StandardRef | 한 명령에서 선택한 배포판·버전·지문. [D-07](../../standard/DECISIONS.md#d-07-표준-버전-관리)의 복구 절차를 따른다. |
| 상태 | new(마커·코드 없음) / legacy(마커 없음, 코드 있음) / partial(마커 있음, 위반) / compliant |
| check | manifest `compliance.checks` 의 한 항목 (C01~C12). Snapshot 을 받아 Finding 목록을 돌려주는 순수 함수 |
| preset | 언어·프레임워크별 계층 디렉터리 배치와 import 해석 규칙 (`structure.presets`: layer_dirs, import_roots, aliases, entry_dirs) |
| 포인터 파일 | CLAUDE.md / AGENTS.md / GEMINI.md. 규칙 본문 없이 project-context 를 가리키기만 함 |
| adopt | 기존 프로젝트에 마커·문서·계층 디렉터리를 만들고 계층 배치 계획서를 내는 명령 |

## 현재 작업 현황

| 항목 | 상태 | 비고 |
|---|---|---|
| 엔진 골격 (init/adopt/audit/check, C01~C12) | 완료 | [표준 실행 전 검증과 심각도 적용](../requirements/requirements.md#req-005-표준을-코드에-하드코딩하지-않음) · [CLI 회귀 테스트](../../tests/unit/test_standard_execution.py) |
| PROP-001 리뷰 수정 1~5단계 + 재검증 4회 | 완료 | `docs/proposals/PROP-001-engine-review.md` |
| 문서 템플릿 11종 | 완료 | `standard/templates/` |
| Claude Code 플러그인 (commands 4·skill 1·hooks 3) | 제공 | 기존 세션 기록은 `tests/contract/live-run.json`에 있다. 단계 조회는 [계약 테스트](../../tests/contract/test_workflow_release.py)로 확인한다. hooks.json 변경 시 재검증한다. |
| Codex 어댑터 | 스킬 제공 | `AGENTS.md` 포인터와 `$adaca-workflow` 사용자 스킬. 새 CLI 세션에서 명시 호출과 ADACA 요청 기반 선택 확인 |
| Gemini 어댑터 | 다음 | 같은 manifest 위에 GEMINI.md+extension |
| 표준 결정 D-02, D-06, D-08~D-10 | 일부 열림 | D-10의 완료·재검토 기준을 구현했다. 조직별 승인 기준은 열려 있다. |

---
표준: AI Harness Engineering Standard v0.7.0
