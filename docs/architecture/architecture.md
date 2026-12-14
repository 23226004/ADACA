# 아키텍처 설계서 — autodocs

> 갱신 시점: 계층·모듈 책임·데이터 흐름 변경. 단순 함수 추가는 갱신 대상이 아니다.

## 시스템 구성도

```mermaid
flowchart LR
    Human[사람: 표준 정의]
    Manifest[(standard/manifest.yaml\nSSOT)]
    Templates[(standard/templates)]
    CLI[cli.py]
    F[features\ninit · adopt · audit · report]
    Checks[features/checks\nC01~C11 레지스트리]
    P[platform\nfs.scan · yaml_io · standard · imports]
    F0[foundation\nSnapshot · Finding · Profile · State]
    Proj[(대상 프로젝트)]
    Adapter[앱 어댑터\nClaude plugin / AGENTS.md / GEMINI.md]

    Human --> Manifest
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
| `foundation/types.py` | L0 | Snapshot, Finding, Diagnostic, Profile, Context, Report, State, Severity |
| `foundation/errors.py` | L0 | 엔진 예외 (CLI 가 exit 2 로 매핑) |
| `platform/fs.py` | L1 | `scan(root)` — os.walk 한 번으로 Snapshot 생성. 파일 쓰기 (`write_text` 는 덮어쓰지 않음) |
| `platform/standard.py` | L1 | manifest 위치 탐색(--standard/env 는 폴백 없음 → 소스 체크아웃 → 패키지 동봉본)과 로드 |
| `platform/yaml_io.py`, `platform/manifest_schema.py` | L1 | 표준 YAML 중복 키 검사, 자료형·조건식·참조 검증. 문서 조건 문법은 layout과 공유한다 |
| `foundation/paths.py` | L0 | `norm_rel`(상대 경로 정규형), `safe_path`(심링크 목적지가 root 안일 때만 허용) |
| `platform/imports.py` | L1 | 소스에서 import 문자열 추출 (Python ast, TS/C# 정규식) |
| `features/layout.py` | L2 | manifest + profile → 이 프로젝트에 요구되는 구체 경로 (문서, 디렉터리, 계층) |
| `features/profile.py` | L2 | `.standard/project.yaml` 읽기·검증·쓰기 |
| `features/state.py` | L2 | 마커·코드·error 유무 → 4상태 판정 |
| `features/checks/` | L2 | `bind`가 선언과 실제 검사 함수를 연결하고 대상 형식을 검증한다. `run_all`은 선언 순서대로 실행해 규칙 위반에 심각도를 적용한다. `structure.Resolver`가 import를 계층에 매핑한다 |
| `features/init.py` | L2 | 디렉터리·문서·포인터·마커 생성 |
| `features/adopt.py` | L2 | init + 미분류 소스 목록을 PROP-000 계획서로 |
| `features/audit.py` | L2 | scan → profile → checks → judge |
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
    participant FS as platform.fs
    participant K as features.checks
    participant J as features.state

    A->>C: autodocs --root P audit
    C->>S: locate + load_manifest
    C->>K: bind(manifest)
    K-->>C: 실행할 검사 목록
    C->>FS: scan(P) — 디스크 1회
    FS-->>C: Snapshot
    C->>K: run_all(Context, bound)
    K-->>C: [Finding]
    C->>J: judge(marker?, code?, errors?)
    J-->>C: State
    C-->>A: Report (text|json), audit exit 0
```

### 표준 검증과 프로젝트 판정

1. `standard.load_manifest`가 표준 전용 YAML 로더로 같은 매핑에 반복된 키를 거부한다. 조건식은 프로젝트 마커가 없어도 프로필 스키마와 대조한다. 프로젝트 마커와 OpenAPI는 기존 YAML 로더를 사용한다.
2. `audit`과 `check`는 `audit.run`에서, `init`과 `adopt`는 각 진입점에서 `checks.bind`를 호출한다. 미등록 함수나 지원하지 않는 `applies_to`는 프로젝트 탐색·생성 전에 표준 오류로 종료한다. 훅은 기존처럼 실패를 세션 차단으로 전환하지 않는다.
3. `init`과 `adopt`는 검증 후 `init.create_files`로 생성 절차를 공유한다. 경로 사전 검사에서 심볼릭 링크 순환과 대소문자만 다른 대상 이름을 확인한다.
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
표준: AI Harness Engineering Standard v0.1.0
