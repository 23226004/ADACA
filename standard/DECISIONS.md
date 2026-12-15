# manifest.yaml 확정을 위한 결정 목록

`standard/manifest.yaml` 에서 `[D-xx]` 로 표시된 항목이다. 각 항목은 현재 manifest 에 **권장안이 임시로 들어가 있으며**, 결정되면 manifest 값을 확정하고 주석을 제거한다.

결정이 엔진(init/audit)의 동작을 직접 바꾸는 순서대로 배열했다. D-01 ~ D-05 가 결정되면 엔진 구현을 시작할 수 있다.

**2026-12-15 현황** · D-01~D-05의 기본 결정, D-07의 버전 선택과 D-10의 완료·재검토 기준을 구현했다. D-02의 프리셋 범위, D-06, D-08~D-09와 조직별 승인 기준은 검토 중이다.

---

## D-01. 4계층 디렉터리 이름 — ✅ 확정: `foundation / platform / features / customization` (2026-09-14)

두 초안이 서로 다른 이름을 쓴다.

| 계층 | 제안서 예시 | Project Structure Standard | 권장 |
|---|---|---|---|
| L0 | `Core` | `foundation` | `foundation` |
| L1 | `Platform` | `platform` | `platform` |
| L2 | `Modules` | `features` | `features` |
| L3 | `Project` | `customization` | `customization` |

권장 근거: 소문자 단수/복수 혼용 없이 역할을 그대로 드러내고, `Project` 는 최상위 개념과 이름이 충돌한다. `Core` 는 "핵심 비즈니스"로 오해될 여지가 있다.

결정 필요: 위 권장안 채택 여부. 대소문자 규칙(C# 은 PascalCase 관례)은 D-02 프리셋에서 흡수 가능.

## D-02. 언어·프레임워크별 레이아웃 프리셋 — ✅ 확정 (2026-09-14): import 해석은 preset `import_roots` 기준 + 실제 존재하는 경로만 계층으로 인정. Python 기본 preset 은 `python-package`, `generic` 은 비Python 용(Python 에 쓰면 경고). 프레임워크 진입점은 `entry_dirs` 로 선언해 L2 진입점으로 취급

프레임워크가 구조를 강제하는 경우(SvelteKit `src/routes`, .NET 솔루션의 프로젝트 분리, Python 패키지 `src/{pkg}/`) 4계층을 어디에 두는지 정해야 한다. manifest 의 `structure.presets` 에 초안 4개(generic, python-package, dotnet-solution, sveltekit)를 넣었다.

결정 필요:
1. 1차 버전에서 지원할 프리셋 범위 (사내 주력 스택 기준. CAD Add-on = .NET, 웹 = Svelte + FastAPI 로 추정)
2. 프레임워크 강제 디렉터리(`src/routes` 등)를 "L2 의 얇은 진입점"으로 취급하는 원칙에 동의하는지

## D-03. 필수 / 조건부 / 선택 문서 구분 — ✅ 확정: 표 그대로, Requirements 는 required (2026-09-14)

문서 표준은 9종을 나열하지만 필수 여부를 명시하지 않는다. manifest 초안의 구분:

| 구분 | 문서 | 판정 기준 |
|---|---|---|
| required | README, Project Context, Requirements, Architecture, CHANGELOG | 항상 |
| conditional | API(OpenAPI) | `has_api == true` |
| conditional | Database | `has_database == true` |
| optional | Proposal, ADR, Release Note | AI 판단 또는 사람 요청 |

결정 필요: 이 구분에 동의하는지. 특히 **Requirements 를 required 로 둘지** — 작은 도구성 프로젝트에도 요구사항 명세서를 강제할지가 실무 부담을 좌우한다.

## D-04. Project Context 문서 신설 — ✅ 확정: `docs/context/project-context.md` required, 앱별 파일은 포인터 (2026-09-14)

제안서의 5축에는 Project Context 가 있으나 문서 표준 9종에는 대응 문서가 없다. manifest 는 `docs/context/project-context.md` 를 required 로 신설했고, `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` 는 이 문서를 가리키는 **포인터**로만 쓰도록 했다.

근거: 세 앱마다 규칙 본문을 따로 두면 반드시 어긋난다. 규칙은 한 곳, 어댑터 파일은 "여기를 읽어라" 한 줄.

결정 필요:
1. 신설 동의 여부와 경로 (`docs/context/project-context.md` vs 루트 `PROJECT_CONTEXT.md`)
2. README 와의 역할 분리 — README 는 사람용 진입점, Project Context 는 AI 용 작업 컨텍스트(현재 상태·작업 현황·용어집 포함)로 나누는 안

## D-05. 준수 마커와 상태 판정 — ✅ 확정: `.standard/project.yaml`, 4상태 (2026-09-14)

엔진이 신규/기존을 구분하려면 결정론적 신호가 필요하다. 초안은 `.standard/project.yaml` (프로젝트 프로필 + pin 된 표준 버전)을 마커로 쓰고, 4가지 상태를 둔다.

| 상태 | 조건 | 어댑터 동작 |
|---|---|---|
| new | 마커 없음, 코드 없음 | `init` |
| legacy | 마커 없음, 코드 있음 | `adopt` (AI 리팩토링 + 엔진 검증) |
| partial | 마커 있음, 위반 있음 | 위반 목록 기준 수정 |
| compliant | 마커 있음, 위반 없음 | 정상 작업 |

결정 필요: 마커 위치·이름, "코드 있음"의 판정 기준(예: `src/` 존재 또는 소스 파일 N개 이상).

## D-06. 문서 언어와 식별자 규칙

초안 예시는 본문 한국어 + 식별자·헤딩 키워드 영문(`REQ-001`, `Status`, `Added`)이다. manifest 는 이를 그대로 반영했다.

결정 필요: 이 혼용 원칙 확정 여부, ID 자릿수(`001` 3자리로 충분한지).

## D-07. 표준 버전 관리

**2026-12-15 · 표준 0.2.0** — [ADR-001 한국어](../docs/adr/ADR-001.md) · [English](../docs/adr/ADR-001.en.md)에 버전 변경 기준과 이전 묶음의 지원 범위를 기록했다. 아래 절차는 현재 구현을 설명한다.

**2026-12-14 · AC-04 구현** — 같은 엔진과 프로젝트 파일에서 기본판이 바뀌어도 채택한 규칙을 적용한다. 배포 때 이미 사용한 배포판·버전 조합에 다른 내용을 넣지 않는다. 파일 형식 번호는 `schema_version`, 규칙 묶음의 식별자는 `standard.edition`과 `standard.version`이다.

### 버전 선택

1. 엔진은 기본판의 `compliance.marker.path`에서 마커를 한 번 읽는다. 마커가 없으면 기본판을 사용한다. 판별 가능한 모든 지원 버전은 같은 마커 경로를 유지한다.
2. 채택한 배포판과 버전이 기본판과 다르면 `versions/index.yaml`에서 정확히 일치하는 항목을 찾는다. 색인의 `path`는 기본 표준 루트 기준의 상대 경로다. 마커의 값을 경로로 사용하거나 온라인으로 검색하지 않는다.
3. 신규 마커에는 `standard_edition`, `standard_version`, `standard_digest`를 함께 쓴다. 예전 마커에서 배포판을 생략했다면 기본판의 배포판을 쓰고, 버전은 정확히 일치시킨다. 처음부터 지문이 없었다면 채택 당시의 내용까지 증명할 수 없다. 마커는 자동 갱신하지 않는다.

### 배포용 색인 생성

단계 가이드를 사용하는 버전을 보관할 때 해당 버전의 `docs/guides/`도 이전 표준 디렉터리의 `guides/`로 복사한다. 소스·휠에서 선언한 외부 가이드는 모두 `guides/<파일명>`으로 지문에 포함한다. `python -m tools.verify_release .`은 색인에 등록된 이전 버전의 가이드와 지문도 확인한다.

원본의 `standard.supported_versions`는 PR #5의 0.1.0 지문을 고정한다. 실제 입력은 `standard/versions/0.1.0/`의 진입점, 영역 파일, 템플릿과 당시 가이드다. 지문을 보존하도록 Git에서 원본 파일의 줄바꿈을 LF로 고정한다. 아래 명령은 원본 체크아웃에서 실행한다. 지원하는 이전 버전이 없는 배포판은 색인을 생략할 수 있다.

```bash
PYTHONPATH=src python tools/build_standard_index.py --standard standard versions/0.1.0 > standard/versions/index.yaml.new &&
  mv standard/versions/index.yaml.new standard/versions/index.yaml
```

여러 디렉터리는 공백으로 구분해 모두 넘긴다. 지원 선언과 다른 지문을 가진 묶음이나 누락된 판은 색인을 다시 만들어도 차단한다. 지원 종료는 대상과 대체 경로, 복구 자료를 명시한 별도 결정이 필요하다. [색인 생성기](../tools/build_standard_index.py)는 중복 식별자, 마커 위치 차이와 실행할 수 없는 검사를 거부한다. 생성한 `versions` 목록의 항목은 `edition`, `version`, `path`, `digest`를 갖는다. 엔진은 선택한 디렉터리의 실제 식별자와 지문을 대조한다.

지문은 진입점, 참조한 영역 파일과 템플릿, 표준 루트의 `guides/` 및 `docs/guides/`에 동봉한 Markdown 파일의 원본 바이트를 대상으로 한다. 각 파일의 상대 경로를 정렬한 뒤 UTF-8 경로, NUL 한 바이트, 파일의 SHA-256 해시 32바이트를 순서대로 이어 SHA-256을 계산한다. 결과는 소문자 16진수 64자리다. 색인, 이전 버전 트리, 별도 지문 파일은 제외한다. 지문은 내용 변화를 감지한다. 배포자의 신원을 증명하려면 별도 서명이 필요하다.

### 복구와 수동 전환

- 누락·지문 불일치·미지원 형식은 판정 전에 종료 2로 멈춘다. `--override`로 건너뛸 수 없다. 원본 묶음과 색인을 복원하거나 `autodocs --standard /path/to/original/standard --root /path/to/project check --json`으로 확인한다.
- 버전 전환은 프로젝트 복사본에서 새 표준과 신규 마커를 함께 시험한다. 이전 마커의 프로필을 보존하고 `check --json`과 파일 차이를 검토한 뒤 반영한다. 되돌릴 때는 이전 표준과 마커, 전환 중 수정한 파일을 함께 복원한다.

#### 원본 0.1.0 복구

1. 프로젝트의 `.standard/project.yaml`과 [ADR-001 원본 지문](../docs/adr/ADR-001.md#첫-전환의-지원-범위)을 비교한다. PR #5의 지문이면 기본 설치에 동봉된 0.1.0을 그대로 사용한다. PR #4의 지문이면 아래처럼 해당 Git 커밋이 있는 원본 체크아웃에서 별도 디렉터리에 추출한다. 같은 번호의 다른 묶음으로 지문을 바꾸지 않는다.
2. 배포판이나 지문이 없는 이전 마커는 최초 커밋과 원본 파일을 확인한다. 출처가 불명확하면 전환을 보류한다. 검사 통과만으로 과거 내용을 입증할 수 없다.

```bash
recovery=$(mktemp -d)
git archive 05951d584404bbff48a1250dc047cc51246bbf13 standard | tar -xf - -C "$recovery"
autodocs --standard "$recovery/standard" --root /path/to/project check --json
```

#### 복사본에서 0.2.0으로 전환

1. 원래 표준·가이드와 프로젝트 전체를 보존한다. 원본의 `check --json` 결과와 마커를 기록하고 복사본에서만 시험한다.
2. `python -m tools.verify_release .`으로 대상 체크아웃의 배포판·버전·지문을 확인한다. 복사본의 프로필과 확장 필드를 유지하고 마커 세 필드만 해당 결과로 맞춘다. 저장소 자체의 이름·언어·프리셋을 사용자 프로젝트에 복사하지 않는다.
3. README, 프로젝트 컨텍스트, 요구사항, 아키텍처와 DB 문서가 있으면 **현재 표준** 표기만 검토한다. CHANGELOG의 초기 이력, OpenAPI의 `info.version`, 사용자 메모는 보존한다. `check`는 본문에 남은 옛 버전 표기를 판정하지 않는다.
4. 대상 설치로 복사본에서 `autodocs check --json`과 `autodocs workflow --tool codex --lang ko --json`을 실행한다. `edition`, `version`, `guide_root`, 파일 차이와 판정을 확인한 뒤 반영한다. 복구 시 보관한 원본을 사용해 마커와 수정 문서를 함께 되돌리고, 경로·파일 바이트와 이전 판정을 비교한다.

## D-08. Release Note 위치

`docs/releases/v1.0.0.md` 파일로 둘지, GitHub Releases 를 원본으로 삼고 파일은 생성물로 볼지. GitHub Workflow 축이 정해지면 자연히 결정된다.

## D-09. `config/`, `tools/`, `.github/` 필수 여부

구조 표준에는 있으나 역할 정의가 없다. 초안은 optional. `.github/` 는 GitHub Workflow 축(브랜치 전략, PR 템플릿) 확정 후 required 로 올리는 것을 권장.

## D-10. Definition of Done

**2026-12-15 · AC-05 구현** — [공통 프로세스](../docs/guides/engineering-workflow.md#workflow.completion)가 완료 판단을 정의한다. 테스트·문서 검사와 영향 받은 문서 갱신을 확인하고, 수용 기준을 뒷받침할 근거가 충분하며 미해결 P0·P1이 없을 때 완료한다. PR에는 해당 검증 근거와 남은 위험을 적는다. 리뷰 승인 수는 별도로 정한다.

작업 기록에 단계·항목 ID·판단·근거·다음 조치를 남긴다. 판단은 통과·수정 필요·미확인·해당 없음으로 구분한다. `workflow` 조회는 실행 결과를 추론하지 않는다. 근거 부족은 CHECK, 구현 불일치는 DO, 계약 누락은 DESIGN, 범위 변경은 PLAN으로 연결한다.

---

## 범위 밖으로 둔 것 (1차 버전)

- 모노레포 / 다중 패키지 프로젝트
- GitHub Workflow 축 상세 (브랜치 전략, 커밋 컨벤션, PR 템플릿) — 별도 문서로 작성 예정
- Gemini 확장 구현 (현재는 포인터만 제공)
