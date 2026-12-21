# 아키텍처 설계서 — autodocs

> 갱신 시점: 계층·모듈 책임·데이터 흐름 변경. 단순 함수 추가는 갱신 대상이 아니다.

## 시스템 구성도

```mermaid
flowchart LR
    Human[사람: 표준 정의]
    Manifest[(standard/manifest.yaml)]
    Sections[(standard/sections/)]
    Templates[(standard/templates)]
    CLI[cli.py]
    F[features\ninit · adopt · audit · report]
    Checks[features/checks\nC01~C12 레지스트리]
    P[platform\nfs.scan · yaml_io · standard · imports]
    F0[foundation\nSnapshot · Finding · Profile · State]
    Proj[(대상 프로젝트)]
    Adapter[앱 어댑터\nClaude plugin / AGENTS.md / GEMINI.md]

    Human --> Manifest
    Manifest --> Sections
    Human --> Templates
    Adapter --> CLI
    CLI --> F
    F --> Checks
    F --> P
    Checks --> P
    F --> F0
    Checks --> F0
    P --> F0
    P --> Manifest
    P --> Templates
    P <--> Proj
```

## 컴포넌트 책임

| 컴포넌트 | 계층 | 책임 |
|---|---|---|
| `foundation/types.py` | L0 | Snapshot, Finding, Diagnostic, Profile, StandardRef, ProjectLayout, Context, Report, State, Severity |
| `foundation/errors.py` | L0 | 엔진 예외 (CLI 가 exit 2 로 매핑) |
| `platform/fs.py` | L1 | `scan(root)` — os.walk 한 번으로 Snapshot 생성. 파일 쓰기 (`write_text` 는 덮어쓰지 않음) |
| `platform/standard.py` | L1 | 표준 탐색 및 단일·분리 형식 정규화. 명시한 위치가 잘못되면 중단한다 |
| `platform/versions.py` | L1 | 배포판·버전 색인 조회, 마커 위치와 실제 식별자 대조, SHA-256 지문 계산 |
| `platform/yaml_io.py`, `platform/manifest_schema.py` | L1 | 표준 YAML 중복 키 검사, 자료형·조건식·참조 검증. 문서 조건 문법은 layout과 공유한다 |
| `foundation/paths.py` | L0 | `norm_rel`(상대 경로 정규형), `safe_path`(심링크 목적지가 root 안일 때만 허용) |
| `platform/imports.py` | L1 | 소스에서 import 문자열 추출 (Python ast, TS/C# 정규식) |
| `features/layout.py` | L2 | 표준과 프로필에서 명령당 한 번 `ProjectLayout`을 계산한다 |
| `features/project.py` | L2 | 명령마다 마커를 한 번 읽고 선택한 표준, 지문, 프로필과 입력 오류를 묶는다 |
| `features/profile.py` | L2 | 선택한 스키마로 프로필 검증, 신규 마커 직렬화 |
| `features/state.py` | L2 | 마커·코드·error 유무 → 4상태 판정 |
| `features/checks/` | L2 | `bind`가 선언과 실제 검사 함수를 연결하고 대상 형식을 검증한다. `run_all`은 선언 순서대로 실행해 규칙 위반에 심각도를 적용한다. `structure.Resolver`가 import를 계층에 매핑한다 |
| `features/render.py` | L2 | 문서 위치 기준 상대 링크와 포인터 본문 생성, 미치환 변수와 필수 제목 검사 |
| `features/release.py` | L2 | 색인 생성과 배포 검사에서 검사 등록, 지문, 전체 템플릿과 가이드 연결을 검증한다 |
| `features/init.py` | L2 | 모든 출력 경로를 사전 점검한 뒤 디렉터리·문서·포인터·도입 계획·마커 생성 |
| `features/adopt.py` | L2 | init + 미분류 소스 목록을 PROP-000 계획서로 |
| `features/audit.py` | L2 | 표준·프로필 선택 → scan → checks → judge |
| `features/report.py` | L2 | text / json 렌더링 |
| `cli.py` | 진입점 | argparse. 판단 없음 |
| `bin/autodocs` | 어댑터 | 설치 없는 런처. 저장소의 src/·standard/ 를 고정 사용 |
| `hooks/_common.py` + 3 스크립트 | 어댑터 | Claude Code 훅. in-process 로 audit 호출, fail-open, 출력 상한 |
| `commands/`, `skills/` | 어댑터 | 모델에게 주는 절차 텍스트. 규칙 본문 없이 manifest·project-context 를 가리킴 |

## 데이터 흐름

```mermaid
sequenceDiagram
    participant A as 어댑터/사람
    participant C as cli
    participant S as platform.standard
    participant P as features.project
    participant V as platform.versions
    participant FS as platform.fs
    participant K as features.checks
    participant J as features.state

    A->>C: autodocs --root P audit
    C->>S: locate + read_entry
    C->>P: load(entry, root)
    P->>P: 마커 1회 읽기
    P->>V: resolve(edition, version, digest)
    V-->>P: 선택한 manifest와 StandardRef
    P-->>C: Project (표준, 프로필, 입력 오류)
    C->>K: bind(manifest)
    K-->>C: 실행할 검사 목록
    C->>FS: scan(P) — 디스크 1회
    FS-->>C: Snapshot
    C->>K: run_all(Context, bound)
    K->>K: resolve(manifest, profile) → ProjectLayout
    K-->>C: [Finding]
    C->>J: judge(marker?, code?, errors?)
    J-->>C: State
    C-->>A: Report (text|json), audit exit 0
```

### 표준 파일과 경로의 소유권

[진입점](../../standard/manifest.yaml)의 `schema_version: 2`는 파일 형식이다. `standard.version`은 규칙 묶음의 버전이다. `project_profile`과 `scan`을 진입점에 두고 `sections`의 경로를 표준 루트 기준으로 한 번씩 읽는다. 각 파일에는 해당 영역의 본문을 직접 쓴다.

| 영역 | 규칙을 바꾸는 위치 | 적용 대상 |
|---|---|---|
| [docs](../../standard/sections/docs.yaml) | `types`의 경로·조건·제목·템플릿·색인 설명 | 문서 생성, 상대 링크, C01·C02·C06~C08·C10, C11의 컨텍스트 경로, C12의 문서 루트 |
| [structure](../../standard/sections/structure.yaml) | `presets.*.layer_dirs`, 계층 책임과 의존성, 별도 디렉터리와 비문서 파일 | 계층 생성, 도입 계획, C03~C05 |
| [compliance](../../standard/sections/compliance.yaml) | 마커, 도입 계획 경로, 상태, 검사 선언 | 프로필 선택, 검사 연결과 결과 판정 |
| [workflow](../../standard/sections/workflow.yaml) | 단계, 작업 문서·요약, 동작 ID, 조건별 가이드와 완료 기준 | [가이드 색인](../../src/autodocs/platform/guides.py), [단계 조회](../../src/autodocs/features/workflow.py), 두 도구의 스킬 |
| [adapters](../../standard/sections/adapters.yaml) | 도구별 포인터 경로와 제공 기능 | 포인터 생성, C11, 플러그인 계약 검사 |

`schema_version`이 없는 기존 단일 파일도 같은 여덟 키와 템플릿 루트 `_dir`로 읽는다. 원본 경로는 진단용으로 따로 보관한다. 문서와 `top_level`의 경로·필수 여부가 같거나 `layers[].dir`가 generic 프리셋의 해당 경로와 같으면 이전 중복을 합친다. 충돌은 양쪽 선언을 표시해 거부한다. 형식 2에서는 중복을 허용하지 않는다.

### 빌드 전 표준 검증

[색인 생성기](../../tools/build_standard_index.py)와 [배포 검사](../../tools/verify_release.py)는 기본판과 각 보관본에 [같은 검증 함수](../../src/autodocs/features/release.py)를 적용한다. 검사 함수를 등록한 뒤 지문 계산에 쓴 바이트로 포인터와 모든 문서를 메모리에서 렌더링한다. 필수 제목은 문서 생성 및 C06과 같은 규칙으로 판정한다. 프로젝트를 만들거나 파일을 쓰지 않는다.

색인 생성·배포·실행은 [버전 모듈](../../src/autodocs/platform/versions.py)에서 행 형식, 상대 경로, 기본판을 포함한 배포판·버전 쌍의 유일성을 검사한다. 배포 검사는 저장된 색인의 모든 행을 실제 보관본의 식별자·마커 경로·SHA-256 지문과 대조한다. 실행 시에는 요청한 판만 연다. [빌드 훅](../../hatch_build.py)은 휠과 소스 배포본을 쓰기 전에 배포 검사를 실행한다.

### 이전 표준 지원과 자체 마커

`standard.supported_versions`는 이 배포판이 계속 지원할 이전 버전과 원본 지문을 선언한다. `versions/index.yaml`은 실제 보관 위치와 그곳에서 계산한 지문을 기록한다. 색인 생성과 배포 검사는 선언한 모든 원본이 색인에 그대로 있는지 확인한다. 기본판 지문에는 매니페스트의 지원 선언이 포함된다. 색인과 보관 파일 자체는 별도 검증한다. 프로젝트가 이전 판을 요청하면 해당 판의 실제 지문을 색인, 지원 선언과 프로젝트 마커에 있는 각각의 지문과 대조한다.

프로젝트의 `check`는 그 프로젝트가 채택한 판을 검사한다. 배포 검사는 저장소 자체 마커가 현재 기본판의 배포판·버전·지문과 일치하는지도 확인한다. 파생판 후보를 준비할 때는 해당 저장소의 프로필을 유지하고 후보에서 계산한 세 값만 반영한다. 원본의 지원 목록과 보관본은 복제하지 않는다.

### 단계별 근거와 배포판 검증

1. `workflow` 명령은 대상 프로젝트가 채택한 표준을 선택한다. PLAN의 읽을 문서는 해당 버전의 `docs.types`에서 찾는다. 동작 ID는 허용 목록으로 확인하고 안내에만 쓴다.
   `workflow.work_documents`는 문서 루트 아래의 기본 폴더와 제목 형식, 한·영 안내를 제공한다. [작업 문서 모듈](../../src/autodocs/features/work_documents.py)이 같은 규칙으로 C12와 현재 날짜의 다음 번호를 계산한다. 작업 문서 제목에 STAGE를 선언한 표준에서는 선택한 단계로 제목 앞부분과 기본 파일명을 만들고 저장 후 첫 H1과 파일명, 번역본의 단계를 대조한다. SessionStart는 검사에 사용한 스냅샷을 재사용한다. 단계 조회 시 번호를 다시 계산하며 저장 뒤 중복을 확인한다. 파일 생성 시점이나 번호를 별도 저장하지 않는다.
   선행 기록이 필요한 경우 스킬을 사용하는 작업자가 선택한 판의 지시에 따라 저장·확인 후 종속 편집을 진행한다. C12는 파일 상태를 검사한다. 실행 순서와 응답은 실제 작업 기록으로 별도 검증한다. 요약의 단계 흐름은 파일 수와 독립적이며, CLI의 `next`는 결과를 알기 전의 안내다.
   `workflow.work_summary`는 한·영 출력 지시와 적용·생략·문서·다음 행을 정의한다. CLI는 요청한 언어로, 새 프로젝트 컨텍스트와 Claude의 SessionStart는 첫 질문 전에 두 언어로 전달한다. 포인터의 항목 이름도 같은 선언에서 생성한다. 스킬은 응답 언어 하나를 선택한다. Stop 훅은 기존 검사 결과 알림에만 사용한다.
2. [단계별 가이드](../guides/applying-engineering-principles.md)의 조건·질문·근거에 [지도](../guides/software-engineering-principles-map.md)의 갈래와 [목록](../guides/software-engineering-principles-catalog.md)의 정의를 연결한다. `retry`를 고르면 `review.retry.design`이 `map.soc`와 `map.retry`를 거쳐 `principle.soc`와 `principle.idempotency`를 가리킨다. 업무 증거 판정은 담당자가 맡는다.
3. 소스와 플러그인은 `docs/guides/`, 휠은 `autodocs/guides/`, 이전 표준은 자체 `guides/`에서 읽는다. [휠 빌드](../../hatch_build.py)는 한·영 ID와 연결을 확인한 뒤 언어별 `ID → 파일#앵커` 색인을 생성한다. 실행 시 색인과 실제 항목을 대조한다. 잘못된 고정 지문은 버전 선택에서 차단한다. 버전 선택에 성공했어도 가이드가 없으면 해당 검토는 미확인이다.
4. [파생판 준비](../../tools/prepare_edition.py)는 원본 식별자와 지문을 기록하고 전용 UI 가이드 및 그 참조를 제외한다. 소프트웨어 DESIGN은 유지한다. [배포 검증](../../tools/verify_release.py)은 배포판마다 선언·스킬·명령·훅·설치 자료를 대조한다. `--upstream`은 [검토 입력](../../tools/edition_inputs.py)과 최종 Git 커밋을 받아 공통 파일의 경로·역할·모드·내용을, `--wheel`은 휠 내부 파일과 색인을 비교한다. 단독 빌드 검사는 다른 저장소 없이 실행한다. 원본 대조에는 두 저장소와 외부 SQLite 이력이 필요하다.

5. 배포판 식별자와 Claude 마켓플레이스 이름을 대조하고 README의 현재 표준 표기를 검사한다. 파생판 준비 시 대상의 설치 예시·복구 안내·이력을 유지한다. [버전 처리](../../tools/edition_versions.py)는 원본의 엔진 버전 두 곳과 대상의 플러그인 버전, README와 컨텍스트의 현재 안내만 갱신한다. 실제 지문은 변경된 바이트와 모드로 계산한다. 원본 대조 시 버전 색인의 배포판이 후보와 같은지 확인한다. 저장소별 버전 이력과 [ADR-001](../adr/ADR-001.md)에 따라 복구할 원본을 선택한다.

### 파생판의 공통 도구 검증

[ADR-007](../adr/ADR-007.md)에 따라 검토한 도구 체크아웃이 [배포 선택기](../../tools/release_files.py)의 `BUILD` 중 `tools/` 경로와 [저장소 전용 도구](../../tools/prepare_edition.py)의 `REPOSITORY_TOOLS`를 합친다. 고정 원본에 `REVIEW_HELPERS` 두 파일이 모두 있으면 포함하고 하나만 있으면 거부한다. `tools/release-baseline.json`은 대상의 직전 공급 이력에서 생성해 따로 검증한다.

Git에서 원래 경로를 확인한 뒤 원본과 대상 기준을 격리 추출한다. 원본의 도구 집합이 허용 경로와 정확히 일치하고 기존 대상 경로를 모두 유지할 수 있을 때만 선택한 파일을 복사한다. 임시 결과와 최종 커밋을 검사할 때는 각각 기대 경로를 다시 산출하고 실제 파일을 독립적으로 열거한다. [회귀 검사](../../tests/contract/test_edition_tools.py)는 누락과 추가, 역할·실행 모드·내용 차이 및 승인 전후의 신규 경로를 검증한다. 단독 패키지 검사는 저장소 전용 파일을 다루지 않는다.

### 설치 버전과 기존 설치 검증

엔진은 `pyproject.toml`의 `project.version`을 사용한다. 소스·플러그인의 `__version__`은 이 값을 읽고, 설치한 휠은 설치 메타데이터에서 읽는다. 플러그인 버전은 `.claude-plugin/plugin.json`에만 선언한다. [배포 검사](../../tools/verify_release.py)는 잠금 파일과 각 설치 단위의 버전을 대조하고, 지정한 휠과 소스 배포본의 파일명·메타데이터를 검사한다.

[ADR-004](../adr/ADR-004.md)에 따라 [파일 선택기](../../tools/release_files.py)는 입력별로 엔진 전용, 엔진과 플러그인 공통, 직전 공급 기록의 역할을 지정한다. [버전 검사](../../tools/artifact_versions.py)는 이 목록의 경로·Git 모드·원본 SHA-256과 설치 단위별 필드를 정렬된 v2 입력으로 비교한다. 기록 파일의 내용도 완성본 검사에 포함한다. 표준 채택 지문은 별도로 유지한다.

Git 없는 빌드는 내장 기록과 후보 입력의 일치만 확인한다. [후보 생성](../../tools/release_candidate.py), [설치 갱신](../../tools/check_upgrade.py)과 파생판 준비는 기존 공급이 있으면 각 채널의 직전 공급 커밋을 외부에서 받는다. [공급 기록 판독기](../../tools/supply_history.py)는 승인된 원본 해시를 먼저 확인한다. 기록된 경로만 Git에서 읽어 역할·모드·내용과 설치 설정으로 당시 지문을 검증한다. 현재 선택기는 후보에만 적용한다. 목록 도입 전 무표기 0.1.0은 고정 계산법을 유지한다.

[원본 재검증](../../README.md#supply-history)은 승인된 커밋·기록 해시로 원본 목록과 패키지 두 개, 체크섬 파일을 읽는다. 재빌드하거나 결과를 교체하지 않는다.

[ADR-005](../adr/ADR-005.md)의 [승인 담당 도구](../../tools/manage_supply.py)는 배포판별 외부 SQLite 파일에 채널별 승인과 공급 사건을 추가한다. 검증한 후보와 직전 승인 식별자를 묶고 쓰기 트랜잭션에서 비교한다. 공급 시도 한 건만 권한을 받는다. 확인되지 않은 시도는 자동으로 만료되지 않는다. 응답 유실 시 관찰한 발행 파일 해시나 마켓 커밋으로 확인한다. 실제 미공급의 근거와 접근 권한은 운영 담당이 확인해야 한다.

[이력 판독기](../../tools/supply_ledger.py)는 한 트랜잭션에서 두 단위의 마지막 확인 상태를 읽고 승인 순번·선행 관계·상태 전이를 대조한다. 손상된 원본 기록은 같은 승인 해시의 별도 사본만 허용한다. 저장소 밖의 이력 자체는 신뢰 기준이므로 운영자는 전체 파일이 오래된 사본으로 교체되지 않도록 관리해야 한다. 오프라인 JSON 사본은 이력 추가나 공급 권한 부여에 쓸 수 없다.

[최초 엔진](../../README.md#first-engine)은 검증한 플러그인 기준과 미발행 결정 원본·해시 한 건을 외부 원장에 함께 저장한다. 같은 파일시스템에 만든 임시 DB를 닫고 대조한 뒤 기존 경로를 덮어쓰지 않는 하드 링크로 공개한다. 내장 기록의 미발행 표시는 이전 엔진의 버전 비교만 생략한다. 후보 생성에는 원장과 독립적으로 확인한 결정 해시가 필요하다. 같은 공동 기록의 플러그인 공급을 먼저 확인하고 엔진 승인에 그 ID를 묶는다. 첫 엔진 이벤트는 `approved`다. 실제 파일과 체크섬을 확인할 때까지 `delivered`에는 플러그인만 남는다. 파생판 검토 입력과 설치 검사는 같은 초기 결정을 조회한다. `checkpoint`는 결정 해시, 승인 본문, 전체 이벤트와 변경 방지 트리거를 한 트랜잭션에서 읽어 지문을 계산한다. `verify-restore`는 별도로 보관한 지문과 복원 사본을 대조한다.

[파생판 준비](../../tools/prepare_edition.py)는 대상 저장소의 승인 이력을 읽고 출력과 같은 부모에 실행별 비공개 작업 폴더를 만든다. 대상에서 루트 Markdown과 공통 가이드를 제외한 고유 문서, 마커, 자체 지원 이력과 보관본을 가져온다. Codex 스킬의 조회 구간만 원본에 맞춘다. `ref/`는 최종 Git 대조에서만 검사한다. 임시 트리와 기존 결과를 각각 읽은 뒤 공개·재사용 직전에 기본 브랜치와 직전 공급 이력을 다시 확인한다. [출력 처리](../../tools/atomic_output.py)는 macOS의 `renamex_np(RENAME_EXCL)`, Linux의 `renameat2(RENAME_NOREPLACE)`, Windows의 기존 경로 교체를 금지하는 이름 변경을 사용한다. 지원하지 않는 환경에서는 중단한다.

기존 이름과 충돌하면 새로 검증한 후보와 기존 트리에서 루트와 빈 디렉터리까지 포함한 경로·종류·권한, 일반 파일의 SHA-256을 대조한다. 이 비교에 원본 표준 지문, 배포판·저장소, 두 공급 커밋, 플러그인 버전이 포함된다. 링크와 특수 파일은 거부한다. 정리는 해당 실행의 임시 폴더로 한정한다. 이 보장은 신뢰하는 로컬 출력 부모 안의 단일 결과에 적용한다. 전원 장애 후 저장 내구성과 외부 채널의 동시 발행은 별도로 다룬다.

[두 범위 설치 검사](../../tools/check_upgrade.py)는 같은 프로세스에 고정한 커밋·공급 이력·출발점에서만 휠 결과를 공유한다. 휠 두 개의 해시와 실행 환경을 확인하고 사용자·프로젝트 플러그인은 독립 프로필로 대조한다. 환경 비교가 불가능하거나 달라지면 프로젝트 범위에서 휠 검사를 다시 한다. 승인 변경·파일 불일치·설치 실패는 전체 실패다. `--release-record`를 지정하면 후보와 기록의 커밋·트리·목록·지문, 보관 휠과 설치 휠의 해시까지 일치해야 한다.

설치 스크립트와 런처의 Python 하한·오류 문구, 문서, Git 실행 모드를 확인한다. 임시 설치에서 등록 대역을 이용한 설치 조건과 Git 마켓의 실제 플러그인 갱신을 구분한다. 직접 실행과 셸 경유 실행, 신규 설치·기존 설치 갱신·재시도 및 기존 프로젝트 복구를 비교한다.

[설치 경로 검사](../../tools/install_paths.py)는 실행 전에 이전 설치와 후보의 기대값을 따로 만든다. 플러그인은 공급이 확인된 이전 입력과 후보 입력의 합집합에서 Git에 남은 파일, 사라진 파일을 구분한다. 전체 Git 마켓 캐시에서 선택 목록만 빠진 이전 파일은 후보 Git의 바이트와 실행 권한이 유지되어야 한다. 설치 설정 세 필드도 대조한다. 휠은 두 압축본의 검증된 일반 파일과 설치 후 패키지 소유 목록을 사용한다. 설치기가 갱신한 RECORD는 행을 읽고 그 안의 외부 경로를 따라가지 않는다.

구형 0.1.0은 승인한 Git 원본의 실행 경로 집합을 검토해 고정했다. 휠 원본은 `src/autodocs`와 `standard`, 플러그인은 여기에 `bin`, `hooks`, `skills`, `commands`, `docs/guides`, `adapters/codex`, `.claude-plugin/plugin.json`을 더한다. 경로를 정렬해 줄마다 LF를 붙여 UTF-8로 인코딩한 SHA-256을 대조한다. 검증되지 않은 집합은 중단한다. v2는 과거 승인 목록을 사용한다. [버전 건너뛰기](../../README.md#installation-paths)는 원장에서 실제 공급을 확인한 더 이른 출발점을 별도로 조회한다. 최신 승인과의 버전 대조는 유지한다.

설치 검사에서 불일치가 발견되면 해당 설치를 실행하지 않고 경로와 시점을 남긴다. 캐시 삭제나 자동 수리는 수행하지 않는다. 같은 버전에 변경을 덮어쓰지 않고, 수정한 상위 버전의 첫 갱신부터 다시 검증한다.

[배포 회귀 테스트](../../tests/contract/release_versions.py)는 엔진과 플러그인의 현재 버전에서 각각 다음 패치를 계산한다. 구형 공급을 재현할 때만 두 버전을 0.1.0으로 고정한다. 잠금 파일에서는 `autodocs` 항목만 바꾸고 변경 결과를 다시 읽는다. [플러그인 회귀 테스트](../../tests/contract/test_install_paths.py)는 마켓과 설치본의 버전이 같아도 `bin/py.sh`의 이전 내용이 남으면 사용자·프로젝트 범위 모두에서 갱신과 재시도를 각각 실패로 기록한다. 신규 설치가 성공해도 앞선 실패는 유지한다.

### 배포 입력과 최종 파일 검증

1. [경로 선택](../../tools/release_files.py)은 엔진·빌드 도구의 명시적 경로와 해당 배포판의 표준·보관본·어댑터 선언을 결합한다. [빌드 훅](../../hatch_build.py)은 두 형식의 자동 수집을 끄고 선택한 개별 파일만 넣는다.
2. [후보 생성](../../tools/release_candidate.py)은 전체 커밋 SHA로 고정한 Git 트리에서 경로·모드·바이트를 읽는다. 원본 대조용 폴더와 빌드용 복사본을 분리한다. [완성본 검사](../../tools/package_checks.py)는 원본에서 생성한 메타데이터와 파일 목록을 대조한다. 통과한 소스 배포본의 검증된 바이트만 새 폴더에 기록하고 Git 없이 휠을 만든다.
3. 휠의 엔진, 표준, 가이드와 색인, 설치 진입점, 메타데이터, `RECORD`가 일치해야 두 산출물과 검증 기록을 새 경로에 함께 내놓는다. 게시 직전에는 동일한 고정 입력으로 다시 빌드해 두 SHA-256과 검증 기록을 대조한다. 실패한 후보는 게시하지 않는다. [ADR-003](../adr/ADR-003.md)

### 버전 선택과 검증

CLI와 훅은 같은 [프로젝트 로더](../../src/autodocs/features/project.py)를 호출한다. 기본판에서 진입점과 마커 위치를 먼저 파악한다. 마커가 가리키는 배포판·버전을 선택한 후 그 묶음의 파일을 검증한다. 선택하지 않은 기본판의 문서, 템플릿, 스캔 정책, 프로필 기본값은 기존 프로젝트의 결과에 영향을 주지 않는다. 생성기는 지문 계산에 사용한 템플릿 바이트로 렌더링한다.

[버전 선택과 복구](../../standard/DECISIONS.md#d-07-표준-버전-관리)에 실패하면 대상 트리 스캔과 쓰기 전에 중단한다. 마커 자체의 읽기·구문·프로필 오류는 `C00`과 `partial`로 보고한다. 이 경우 추측한 프로필로 검사를 실행하지 않는다. 훅은 세션을 차단하지 않고 오류를 알린다.

### 표준 검증과 프로젝트 판정

1. `standard.read_entry`와 `Entry.complete`가 표준 전용 YAML 로더로 같은 매핑에 반복된 키를 거부한다. 조건식은 프로젝트 마커가 없어도 프로필 스키마와 대조한다. 프로젝트 마커와 OpenAPI는 기존 YAML 로더를 사용한다.
2. `audit`과 `check`는 `audit.execute`에서, `init`과 `adopt`는 각 진입점에서 `checks.bind`를 호출한다. 미등록 함수나 지원하지 않는 `applies_to`는 프로젝트 탐색·생성 전에 표준 오류로 종료한다. 훅은 기존처럼 실패를 세션 차단으로 전환하지 않는다.
3. `init`과 `adopt`는 기존 마커의 선택을 우선한다. `$document_index`와 컨텍스트 본문은 비활성 조건부 문서를 제외한다. 포인터와 C11은 같은 프로젝트 루트 기준 경로를 사용한다. 도입 계획까지 먼저 준비하고 C06과 같은 제목 규칙, 미치환 변수, 심볼릭 링크와 출력 경로 충돌을 확인한다. 모든 검사를 통과한 뒤 새 파일만 쓰며 마커를 마지막에 만든다. 디스크 오류가 생기면 생성·유지·실패 경로를 보고한다. 이미 쓴 파일은 남으므로 재실행 후 `check`로 확인한다.
4. `run_all`이 규칙 위반에 선언한 심각도를 적용한다. `Diagnostic`은 분석 한계와 권고에 지정한 수준을 보존한다. 입력 오류는 별도 오류로 보고한다. JSON 필드와 상태 판정 방식은 유지한다.

## 설계 원칙

- **SSOT**: 규칙은 manifest 에만. 코드는 manifest 를 해석할 뿐 규칙을 갖지 않는다.
- **O(n)**: 파일 시스템은 명령당 한 번 스캔. 파일 내용은 필요한 check 만, 파일당 한 번 읽는다.
- **엔진은 판단하지 않는다**: 결정론적 생성·검증만. 분류·작성은 AI/사람 (adopt 계획서, 템플릿의 TODO).
- **비파괴**: init/adopt 는 기존 파일을 덮어쓰지 않는다.
- **하향 의존만**: L0 는 표준 라이브러리만, L1 은 L0 만, L2 는 L1·L0. C05 가 자기 자신에게도 적용된다.

## 계층 매핑

- L0: `src/autodocs/foundation/`
- L1: `src/autodocs/platform/`
- L2: `src/autodocs/features/`
- L3: `src/autodocs/customization/` (현재 비어 있음)

---
표준: AI Harness Engineering Standard v0.7.0
