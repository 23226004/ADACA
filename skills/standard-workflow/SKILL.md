---
name: standard-workflow
description: 회사 엔지니어링 표준(AI Harness Engineering Standard)이 적용된 프로젝트에서 작업할 때 따르는 절차. `.standard/project.yaml` 이 있는 프로젝트에서 기능 구현·수정·문서 작업을 시작할 때, 또는 어떤 문서를 갱신해야 하는지 판단할 때 사용한다.
---

# 표준 작업 절차

`${CLAUDE_PLUGIN_ROOT}/standard/manifest.yaml`에서 시작한다. `sections`의 다섯 경로를 진입점 디렉터리 기준으로 읽는다. 문서 키는 `sections.docs` 파일의 `types.<키>.path`로 해석한다. 기존 단일 파일에서는 `docs.types`를 읽는다. 충돌하면 표준 선언이 우선한다.

## 작업 시작

1. `project_context`를 읽는다. 프로젝트 규칙·현재 상태·용어집은 이 문서가 단일 원천이다. CLAUDE.md 는 포인터일 뿐이다.
2. `sh "${CLAUDE_PLUGIN_ROOT}/bin/py.sh" "${CLAUDE_PLUGIN_ROOT}/bin/autodocs" --root "$PWD" audit` 를 실행한다. `compliant` 가 아니면 먼저 그 문제를 사용자에게 알린다 (`new` → /std-init, `legacy` → /std-adopt).
3. 작업과 관련된 문서를 읽는다: `requirements`(무엇을), `architecture`(구조), 관련 `adr`.

## 단계별 원칙과 근거

[단계 정의](../../standard/sections/workflow.yaml)의 Align(PLAN) → Design(DESIGN) → Act(DO) → Check(CHECK) → Analyze(ANALYSIS)를 따른다. 재시도 조건(`review.retry`)은 대상 프로젝트에서 다음처럼 조회한다.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/bin/py.sh" "${CLAUDE_PLUGIN_ROOT}/bin/autodocs" --root "$PWD" workflow --tool claude --lang ko --context retry --json
```

새 추상화·의존성·절차를 제안하거나 과설계 검토 요청을 받으면 선택된 표준에서 지원하는 경우 `--context overengineering`을 사용한다. 필수 보호 조건을 포함한 같은 기준으로 단순한 대안을 비교한다. 유지·단순화·보류 판단과 근거, 재검토 조건을 남긴다. 작은 작업은 기존 요약에 기록하고 이전 판은 해당 판의 안내를 유지한다.

영어는 `--lang en`을 쓴다. 일반 작업은 `--context retry`를 빼고 해당 조건을 고른다. 선택된 버전의 `guide_root`에서 원칙 지도와 단계별 참조를 읽는다. 가이드가 없거나 CLI만 통과한 경우 업무 결과를 미확인으로 남긴다. 대상 프로젝트의 `docs/`에 단계·항목 ID·판단·근거·다음 조치를 기록한다. 수용 근거가 충분하고 P0·P1이 해소되었을 때만 `workflow.completion`에 따라 완료한다.

## 영향 범위 판단 — 어떤 문서를 갱신하는가

**변경 영향이 있는 문서만** 갱신한다. 모든 문서를 손대지 않는다. 문서별 `update_triggers`를 확인한다. 아래 표는 문서 키를 사용한다.

| 이런 변경이면 | 이 문서를 |
|---|---|
| 요구사항 추가·변경·삭제 | `requirements` (REQ-nnn) |
| 계층·모듈 책임·외부 연동·주요 데이터 흐름 변경 | `architecture` (Mermaid 포함) |
| Endpoint·Schema·인증·오류 응답 변경 | `api` — Markdown 에 중복 작성 금지 |
| Table·Column·Relation·Index 변경 | `database` (Mermaid ERD) |
| Framework 도입·DB 변경·인증 방식·구조 변경·핵심 통신 방식 | `adr` — 이유와 대안을 함께 |
| 타인 담당 기능·UI/UX·업무 프로세스·여러 모듈 영향·사전 합의 필요 | `proposal` 먼저, 구현은 합의 후 |
| 프로젝트 목적·주요 기능·실행 방법·기술 스택 | `readme` |
| Release·작업 현황·용어·공통 규칙 | `project_context` |
| PR Merge | `changelog` `[Unreleased]` |

갱신 대상이 아닌 것: 단순 클래스 추가, 작은 기능 구현, 변수명 변경, 작은 버그 수정.

## 구현

- 새 코드는 **L2(features)** 에서 시작한다. 프로젝트 고유 설정은 L3, 외부 시스템 접근은 L1, 공통 기반만 L0.
- 의존성은 위→아래만 (L3 → L2 → L1 → L0). L0 는 상위를 모른다. 위반은 `check` 의 C05 가 잡는다.
- 계층 디렉터리는 `.standard/project.yaml` 의 `layout_preset` 이 정한다 (`sections.structure` 파일의 `presets`).

## 작업 종료

1. 테스트를 실행한다.
2. 영향 받은 문서를 갱신했는지 위 표로 다시 확인한다. 코드와 문서는 같은 PR 에 들어간다.
3. `sh "${CLAUDE_PLUGIN_ROOT}/bin/py.sh" "${CLAUDE_PLUGIN_ROOT}/bin/autodocs" --root "$PWD" check` 를 실행해 통과시킨다. `--override` 는 사람이 사유를 적어 쓰는 탈출구이며 AI 가 스스로 쓰지 않는다.
4. `changelog`의 `[Unreleased]` 에 한 줄 추가한다.
