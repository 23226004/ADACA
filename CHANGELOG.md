# Changelog

형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/) 를 따르고, 버전은 SemVer 를 따른다.
갱신 시점: PR Merge(Unreleased 에 추가), Release(버전 헤딩으로 확정).

## [Unreleased]

### Fixed

- 엔진과 Claude 플러그인 0.7.1 후보에서 C12가 `cart-plan-2.md`처럼 단계 뒤에 회차가 붙은 복합 파일명과 첫 H1의 단계 불일치를 검출한다. 표준은 0.7.0을 유지한다.

### Changed

- 0.7.0 후보에서 선행 결정 기록 확인, 복합 단계의 재진입 표시를 한·영 표준과 두 어댑터에 연결했다. 요약 링크는 저장한 단계·회차·제목을 그대로 쓰고 보조 작업은 해당 단계에 묶는다. 입력을 요청할 때는 답을 받은 뒤 할 일도 안내한다. 0.6.0의 지문과 가이드는 그대로 보존했다.

- 0.6.0 후보에서 단계별 문서 제목과 요약 링크에 PLAN·DESIGN·DO·CHECK·ANALYSIS를 표시한다. C12가 단계 누락과 파일명·번역본 불일치를 검출한다. 기존 0.5.0 판의 규칙은 보존한다.

- 0.5.0 후보에서 공통 작업 문서 규칙과 C12를 추가했다. 두 어댑터가 저장 전 다음 순번을 조회하고, 저장 후 경로·날짜·중복을 검사한다. 표준 0.4.0의 원래 지문과 안내를 보존했다.

- 엔진과 Claude 플러그인 0.4.1 후보에서 `audit`·`check`의 JSON 옵션을 시작 안내와 연결했다. 일반 셸에서 플러그인 실행기로 저장하는 방법과 표준 위반 시 JSON 출력을 검증한다. 프로젝트 표준은 0.4.0을 유지한다.
- [ADR-005](docs/adr/ADR-005.md)를 채택했다. 검증한 최종 커밋과 채널별 공급 승인·확인을 연결하고, 안정 채널 승격 전 복원 조건을 정했다.
- [ADR-005](docs/adr/ADR-005.md)의 S4-05를 구현했다. 검증한 파생판만 한 번에 공개하고, 재시도와 동시 실행에서는 기존 결과가 완전히 일치할 때만 재사용한다.
- [ADR-005](docs/adr/ADR-005.md)의 S4-04를 구현했다. 휠과 플러그인의 갱신·재시도·신규 설치에서 삭제된 경로의 잔존과 파일·실행 권한·설정 차이를 검사한다.
- [ADR-005](docs/adr/ADR-005.md)의 S4-03을 구현했다. 채널별 승인과 실제 공급을 구분하고, 경합과 응답 유실 시 중복 시도를 차단한다.
- [ADR-005](docs/adr/ADR-005.md)의 S4-01·02를 구현했다. 과거 v2 기록을 외부 승인값과 Git 원본에서 읽고, 보존한 발행 파일을 빌드 없이 재검증한다.
- [ADR-004](docs/adr/ADR-004.md)에 따라 배포 입력과 설치 단위별 지문을 연결했다. 버전 재사용, 실행 모드, Python 설치 조건과 직전 공급 기록을 검증한다. 승인한 이전 커밋은 후보 밖에서 지정한다.

- [ADR-003](docs/adr/ADR-003.md)에 따라 패키지에 넣을 파일을 제한했다. 승인한 Git 커밋에서 소스 배포본을 격리 빌드하고 검증한 뒤 휠을 재빌드한다. 게시 전 두 파일의 해시와 검증 기록을 다시 대조한다.
- [ADR-002](docs/adr/ADR-002.md)에 따라 엔진과 Claude Code 플러그인을 0.2.0으로 올리고 마켓플레이스의 중복 버전을 제거했다. 직전 배포 기록을 기준으로 버전 재사용을 차단하고 기존 설치 갱신·재시도·신규 설치와 이전 프로젝트 복구를 검증한다. 기존 프로젝트의 표준은 그대로 유지한다.

### Added

- 표준·엔진·Claude 플러그인 0.4.0 후보에 [한·영 작업 요약](docs/guides/engineering-workflow.md#workflow.summary)을 추가했다. Codex와 Claude의 첫 질문, 일반·단계별 조회, 문서 링크 지시와 0.3.0 고정 프로젝트 호환성을 검사한다.
- Claude Code 플러그인 어댑터: `.claude-plugin/plugin.json`, `bin/autodocs` 런처, `/std-init` `/std-adopt` `/std-audit` `/std-check`, `standard-workflow` 스킬, SessionStart(audit 주입)·PostToolUse(docs 문서 조언)·Stop(세션당 1회 알림) 훅. hooks.json 계약 테스트와 훅 subprocess 테스트, 실세션 검증 증거(`tests/contract/live-run.json`)와 freshness 테스트 24건
- 표준 SSOT `standard/manifest.yaml` v0.1.0 — 문서 10종, 4계층, 검사 C01~C11, 4상태
- 결정 목록 `standard/DECISIONS.md` (D-01·03·04·05 확정)
- 문서 템플릿 11종 `standard/templates/`
- 엔진 `src/autodocs/` — `audit` / `check` / `init` / `adopt`
- 단위 테스트 14개 (생명주기, 의존성 방향, manifest-코드 정합)
- 저장소 자체에 표준 적용 (dogfooding)

### Changed

- 0.6.0 후보에서 단계별 문서 제목과 요약 링크에 PLAN·DESIGN·DO·CHECK·ANALYSIS를 표시한다. C12가 단계 누락과 파일명·번역본 불일치를 검출한다. 기존 0.5.0 판의 규칙은 보존한다.

- 0.5.0 후보에서 공통 작업 문서 규칙과 C12를 추가했다. 두 어댑터가 저장 전 다음 순번을 조회하고, 저장 후 경로·날짜·중복을 검사한다. 표준 0.4.0의 원래 지문과 안내를 보존했다.

- (3~5단계) 남은 정책 상수 전부 manifest 로: `scan`(skip_dirs, source_ext→language, keep_file, index_files), preset `import_roots/aliases/entry_dirs/languages/default_for/discouraged_for`, `compliance.{states.*.next, adopt_plan, input_error_id, pointer_max_lines, override_log}`, `docs.{pointer_template, section_heading_depth}`, openapi `must_have`. `dependency_rules.allowed` 와 `checks[].applies_to` 를 실제로 읽음
- C05 리졸버 재작성: preset `import_roots` 기준 해석 + Snapshot 에 존재하는 경로만 계층 인정 (stdlib/npm 이름 충돌 제거), ImportFrom names, TS side-effect/dynamic/type/`export * from`, 주석 제거, `.js→.ts` ESM 관례, C# alias/global/한 줄 다중 using, 파싱 실패·미지원 언어는 INFO, 파일당 목적지 계층별 1건
- D-02 확정: `--preset` 기본값은 언어별 `default_for` (Python → python-package). Python+generic 은 경고
- manifest 로드 시 구조·enum·참조·값 타입 검증 (`platform/manifest_schema.py`) → 오류를 ManifestInvalid 하나로
- 대소문자만 다른 기존 파일/디렉터리는 init/adopt 에서 명시적 오류 (macOS/Windows 대비)
- 엔진이 쓰거나 읽는 모든 상대 경로는 `norm_rel` / `fs.safe_path` 를 거친다 — 절대경로·`..`·심볼릭 링크·null byte 거부 (PROP-001 A)
- `.standard/project.yaml` 은 init/adopt 재실행 시 절대 덮어쓰지 않음
- "코드 있음" 판정 규칙을 manifest `compliance.code_detection` 으로 이동 (빈 src/, tests/ 만 있는 경우는 new)
- `--standard` / `AUTODOCS_STANDARD_DIR` 가 틀리면 폴백 없이 오류
- `check --override <사유>`: 위반이 있어도 exit 0, 사유를 출력에 남김 (긴급 탈출구)
- 종료 코드 확정: 0 통과 · 1 위반 · 2 엔진/사용 오류 (모든 예외 포함)
- `Snapshot.read` 캐시 — 파일당 디스크 읽기 1회
- 출력 아이콘을 ASCII 로 (cp949 콘솔 대응)

### Fixed

- `adopt --no-adapters` 가 무시되던 문제
- 잘못된 `project.yaml` / `openapi.yaml` (타입·YAML 문법) 이 트레이스백 대신 finding(C00/C08) 으로 보고됨
- 알 수 없는 `layout_preset`, 비ASCII 프로젝트 이름이 조용히 폴백되던 문제 → ProfileInvalid
- `adopt` 계획서의 미분류 목록에서 tests/·docs/·tools/ 제외
- C01·C03 이 README/CHANGELOG 누락을 이중 보고하던 문제
- `%%{init}` 지시어가 앞에 오면 mermaid 블록을 못 찾던 문제
- `has_file("/x")` 와 `read("/x")` 의 정규화 불일치
- (재검증 2·3차) 비ASCII 프로젝트명 generic preset 거부, root 내부 심링크 거부와 반쪽 초기화, 읽기 경로 심링크 미검사, `$HOME` 잔존 변수 오탐, `--override` 무흔적, code_detection 기본값 이중화, 심링크 루프 크래시, FIFO 블록, 권한 오류 크래시, C00 중복, `AUTODOCS_STRICT=0` 오해석, 섹션 헤딩 과잉 엄격
