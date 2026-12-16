# 2026-12-10 · 05 · 단계별 설계 원칙 적용 가이드

한국어 · [English](applying-engineering-principles.en.md)

ADACA 검토용 초안 · 2026-12-10

공통 작업 프로세스의 다섯 단계에 원칙의 지도를 연결한다. 각 표에서 **작업 조건 → 적용 원칙 → 점검 질문 → 남길 근거**를 읽는다. 원칙 이름을 누르면 원칙 목록의 설명과 출처를 확인할 수 있다. [공통 작업 프로세스](engineering-workflow.md) · [원칙의 지도](software-engineering-principles-map.md)

사용자 흐름, 화면 구성 또는 시각 표현이 바뀌는 작업에는 디자인의 특화 점검 항목을 함께 고른다. [UI·UX 디자인 원칙과 작업 단계](ui-ux-design-principles.md)

1. 현재 단계에서 **모든 작업** 행을 먼저 확인하고, 해당하는 작업 조건을 함께 고른다. 예를 들어 주문 취소 변경은 사용자 상태 표시, 보호된 주문에 대한 인가, 데이터 쓰기, 재시도에 모두 해당할 수 있다.
2. 고른 원칙을 작업에서 확인할 결과로 바꾼다. 예를 들어 멱등성을 적용한다면 같은 취소 요청을 다시 보냈을 때 취소 이력이 하나인지 확인한다.
3. 기존 이슈나 PR에 `단계 / 적용 조건 / 원칙 / 확인 결과와 근거 / 다음 조치`를 남긴다. 확인할 수 없는 중요한 조건은 이유와 필요한 근거를 적는다.

## 과설계 점검

<a id="review.overengineering"></a>계층·의존성·설정·운영 절차를 추가하거나 유지할 때 더 단순한 대안과 같은 수용 기준으로 비교한다. 보안·복구·접근성 등 필수 조건을 보존한다. 근거가 부족하면 미확인으로 남긴다.

단계별 질문 · [PLAN](#review.overengineering.plan) · [DESIGN](#review.overengineering.design) · [DO](#review.overengineering.do) · [CHECK](#review.overengineering.check) · [ANALYSIS](#review.overengineering.analysis)

<a id="review.plan"></a>
## PLAN

현황과 성공 기준을 먼저 기록한다. 이후 단계에서 사용할 비교 기준이다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| <a id="review.plan.all"></a>모든 작업 | [해결할 문제부터 정의 · 요구사항의 검증 가능성](software-engineering-principles-catalog.md#principle.requirements) | 누구의 어떤 문제가 해결되는가? 정상과 경계 사례에서 어떤 결과를 관찰하면 완료로 볼 수 있는가? | 작업 범위와 수용 기준 |
| <a id="review.plan.overengineering"></a><a id="review.overengineering.plan"></a>예상 요구를 범위에 추가할 때 | [단순성 · YAGNI](software-engineering-principles-catalog.md#principle.simplicity) | 누가 지금 이 기능을 쓰는가? 빼면 어떤 요구나 위험 대응이 충족되지 않는가? | 현재 요구와 확인된 위험을 적고 가정에만 의존하는 기능은 보류한다. |
| <a id="review.plan.contracts"></a>기존 동작 또는 공개 계약을 변경 | [공개 계약의 호환성](software-engineering-principles-catalog.md#principle.contracts) | 누가 현재 동작에 의존하며, 그대로 보장해야 하는 조건은 무엇인가? | 기존 호출자, 계약, 현재 동작의 확인 결과 |
| <a id="review.plan.flow"></a>화면 또는 사용자 흐름을 변경 | [사용자의 용어와 작업 흐름 반영](software-engineering-principles-catalog.md#principle.interaction) | 사용자가 어디서 어려움을 겪으며 어떤 상태와 다음 행동을 알아야 하는가? | 변경 전 사용 흐름과 대표 시나리오 |
| <a id="review.plan.access"></a>보호된 데이터·작업을 다룸 | [최소 권한 · 개인정보와 보관의 최소화](software-engineering-principles-catalog.md#principle.security) | 누가 어떤 대상에 어떤 작업을 할 수 있어야 하는가? 처리하거나 보관할 데이터는 무엇인가? | 사용자·대상·작업별 권한 조건, 필요한 데이터 범위 |
| <a id="review.plan.data"></a>저장 상태나 집계 기준을 변경 | [원본과 갱신 책임 명시 · 데이터 출처와 변경 추적](software-engineering-principles-catalog.md#principle.data) | 기준 데이터와 갱신 주체는 누구인가? 전환 후에도 유지해야 할 상태나 총계는 무엇인가? | 기준 데이터, 변경 전 표본·집계, 보존할 조건 |
| <a id="review.plan.external"></a>외부 호출이나 비동기 작업을 추가 | [유한한 대기 시간 · 실패 범위 격리](software-engineering-principles-catalog.md#principle.recovery) | 상대 시스템이 늦거나 작업이 중단되면 사용자와 저장 상태에 어떤 영향이 있는가? | 외부 의존 목록, 실패 시 허용 범위 |
| <a id="review.plan.operations"></a>성능·비용·배포가 목적 | [측정에 근거한 최적화](software-engineering-principles-catalog.md#principle.performance) · [서비스 수준 목표](software-engineering-principles-catalog.md#principle.delivery) | 어떤 입력과 환경에서 무엇을 개선하고, 어떤 저하까지 허용하는가? | 현재 지표와 측정 조건, 목표와 허용 범위 |
| <a id="review.plan.measurement"></a>분석·실험·모델 품질을 평가 | [가정과 정보의 불확실성 표시](software-engineering-principles-catalog.md#principle.requirements) · [문제와 평가 기준의 선행 정의](software-engineering-principles-catalog.md#principle.models) | 모집단, 분모, 비교 기준, 평가 지표가 명확한가? 분석·실험에서는 포함·제외 기준과 이탈·미응답·결측의 처리 방법을 정하고, 생존자 편향과 표본 선택 편향을 검토했는가? | 데이터 범위와 기준선, 비교·평가 계획, 해당하는 경우 포함·제외 기준과 누락 데이터 처리 계획 |
| <a id="review.plan.confounding"></a>분석·실험에서 인과효과를 평가 | [가정과 정보의 불확실성 표시](software-engineering-principles-catalog.md#principle.requirements) | 주요 교란 요인을 파악하고 통제 방법을 정했는가? | 주요 교란 요인과 통제 계획 |
| <a id="review.plan.samples"></a>실험에서 표본 수 산정이 필요 | [문제와 평가 기준의 선행 정의](software-engineering-principles-catalog.md#principle.models) | 최소탐지효과(MDE)와 목표 검정력에 필요한 그룹별 표본 수를 산정했는가? | 최소탐지효과, 목표 검정력, 그룹별 필요 표본 수 |

<a id="review.design"></a>
## DESIGN

책임과 의존성, 상태와 신뢰 경계, 데이터와 실패 대응 순으로 설계를 검토한다. 적용한 원칙마다 구현 전에 확인할 사례까지 정한다. [DESIGN 점검 순서](engineering-workflow.md#design)

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| <a id="review.design.all"></a>모든 작업 | [단순성 · 필요가 생긴 뒤 확장](software-engineering-principles-catalog.md#principle.simplicity) | 어떤 구조가 현재 수용 기준과 실패 처리를 충족하는가? 기존 패턴을 쓸 수 있는가? | 채택한 설계와 판단 이유 |
| <a id="review.design.overengineering"></a><a id="review.overengineering.design"></a>새 계층·서비스·의존성을 도입할 때 | [단순성 · YAGNI](software-engineering-principles-catalog.md#principle.simplicity) | 기존 구조로 같은 요구를 충족할 수 있는가? 추가한 경계가 격리하는 실패는 무엇인가? | 가장 단순한 대안과 구현·운영 비용을 비교하고 추가 구조가 필요한 이유를 남긴다. |
| <a id="review.design.boundaries"></a>기능과 모듈 책임 또는 공개 계약을 변경 | [관심사의 분리 · 정보 은닉](software-engineering-principles-catalog.md#principle.boundaries) · [최소 공개 인터페이스 · 의존성 역전 원칙](software-engineering-principles-catalog.md#principle.contracts) | 함께 바뀌는 코드를 모았는가? UI, 업무 판단, 외부 연동의 경계와 공개 진입점이 명확한가? | 책임과 의존 방향, 공개 계약, 필요한 경우 FSD·어댑터 선택 이유 |
| <a id="review.design.state"></a>화면이나 입력에 여러 상태가 생김 | [상태를 타입으로 표현](software-engineering-principles-catalog.md#principle.state) · [시스템 상태의 가시성](software-engineering-principles-catalog.md#principle.interaction) | 시작·대기·성공·실패·취소 중 가능한 상태와 전이가 무엇인가? 사용자에게 각 상태를 어떻게 알리는가? | 상태 전이와 화면·CLI 등의 표시 기준 |
| <a id="review.design.input"></a>외부 입력을 처리하거나 보호된 동작을 설계 | [신뢰 경계에서 입력 검증 · 접근마다 권한 확인 · 안전한 기본값](software-engineering-principles-catalog.md#principle.security) | 어떤 경계에서 입력을 검증하고, 실제 데이터나 동작을 기준으로 누가 권한을 판정하는가? | 입력 제약, 권한 검사 위치, 허용·거부 시나리오 |
| <a id="review.design.limits"></a>인증이나 비용이 큰 작업에서 반복 요청을 제한해야 함 | [자원 상한 설정](software-engineering-principles-catalog.md#principle.performance) | 사용자·계정·IP 등 무엇을 기준으로 어느 시간 구간에 몇 건을 허용하는가? 한도를 넘으면 어떤 응답을 반환하는가? | 적용 경로, 제한 단위·시간 구간·허용량, 초과 응답, 한도 경계 검증 시나리오 |
| <a id="review.design.writes"></a>여러 쓰기 또는 스키마 변경이 관련됨 | [데이터 불변조건의 강제 · 원자적 변경 · 저장 형식의 점진적 변경](software-engineering-principles-catalog.md#principle.data) | 함께 성공해야 하는 변경은 무엇인가? 전환 중 구버전과 신버전은 어떤 데이터를 읽고 쓸 수 있는가? | 트랜잭션·전환 범위, 실패 및 복구 시나리오 |
| <a id="review.design.queries"></a>목록의 조회·필터·정렬·페이지네이션을 변경 | [측정에 근거한 최적화](software-engineering-principles-catalog.md#principle.performance) | 주요 필터와 정렬을 지원할 인덱스가 필요한가? 결과의 순서를 어떻게 고정하며, 오프셋과 커서 중 어느 방식이 작업에 맞는가? 페이지를 넘기는 사이 데이터가 바뀌면 중복·누락을 어떻게 확인하는가? | 대표 쿼리와 정렬 기준, 인덱스와 페이지네이션 선택 근거, 데이터 변경 시 중복·누락 검증 시나리오 |
| <a id="review.design.external"></a>외부 시스템이나 분산 작업을 연결 | [멱등성 · 전달 보장의 명시](software-engineering-principles-catalog.md#principle.concurrency) · [제한된 재시도 · 부분 완료의 복구](software-engineering-principles-catalog.md#principle.recovery) | 응답 유실, 중복 실행, 순서 변경, 일부 성공 시 최종 상태는 무엇이어야 하는가? | 재시도·중복·시간 한도·복구 정책과 확인 사례 |
| <a id="review.design.capacity"></a>처리량·비용·가용성이 민감함 | [자원 상한 설정 · 캐시의 신선도 정의](software-engineering-principles-catalog.md#principle.performance) · [변경을 점진적으로 노출](software-engineering-principles-catalog.md#principle.delivery) | 대기열과 병렬성의 상한, 오래된 값의 허용 범위, 배포 확대·복구 조건은 무엇인가? | 성능·자원 예산과 배포·복구 기준 |
| <a id="review.design.measurement"></a>분석·실험·모델 출력을 결과나 실행으로 연결 | [재현 가능한 검증](software-engineering-principles-catalog.md#principle.verification) · [학습과 평가의 독립성 · 예측과 실행 권한 분리](software-engineering-principles-catalog.md#principle.models) | 데이터 분할과 비교 조건을 어떻게 고정하는가? 모델이 외부 상태에 영향을 준다면 어디서 결과를 검증하고 실행 권한을 확인하는가? | 비교 설계, 데이터 분할, 모델 평가와 실행 경계 |
| <a id="review.design.paths"></a>구현을 시작하기 전에 변경 경로를 점검 | [높은 응집도 · 순환 의존 제한](software-engineering-principles-catalog.md#principle.boundaries) · [지식의 중복 방지](software-engineering-principles-catalog.md#principle.simplicity) | 순환 의존, 파생 상태 중복, 책임이 몰린 코드 중 이번 작업의 정확성이나 변경 비용에 직접 영향을 주는 것은 무엇인가? | 코드 스멜 목록과 이번 작업의 처리 범위 |

<a id="review.do"></a>
## DO

변경하면서 설계 결정이 실제 코드에 들어간 위치를 확인한다. 중요한 설계가 바뀌면 이유와 영향을 DESIGN에 반영한다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| <a id="review.do.all"></a>모든 작업 | [작은 변경으로 피드백 받기 · 변경 의도와 계약의 기록](software-engineering-principles-catalog.md#principle.delivery) | 변경 단위가 하나의 목적을 갖는가? 영향받은 코드·계약·문서를 함께 수정했는가? | 변경 내역, 영향받은 문서, 단위별 실행 결과 |
| <a id="review.do.overengineering"></a><a id="review.overengineering.do"></a>범용 인터페이스·옵션·중복 경로를 만들 때 | [단순성 · YAGNI](software-engineering-principles-catalog.md#principle.simplicity) | 현재 호출자나 계약이 이 확장을 쓰는가? 기존 코드와 책임이 겹치는가? | 실제 사용처와 계약을 확인하고 불필요한 분기나 의존성을 제거한 차이를 남긴다. |
| <a id="review.do.logic"></a>업무 규칙 또는 내부 구조를 수정 | [순수 계산 · 명시적 불변조건](software-engineering-principles-catalog.md#principle.state) · [관찰 가능한 동작을 유지하는 리팩터링](software-engineering-principles-catalog.md#principle.simplicity) | 업무 판단을 독립적으로 검증할 수 있는가? 리팩터링 범위에서 기존 동작은 보존되는가? | 규칙의 테스트 또는 변경 전후 동일 결과 |
| <a id="review.do.interaction"></a>사용자 조작과 상태 표시를 구현 | [시스템 상태의 가시성 · 조작 가능성](software-engineering-principles-catalog.md#principle.interaction) | 로딩·빈 결과·실패에서 필요한 안내와 조작이 가능한가? 파생된 상태를 중복해서 저장하고 있지 않은가? | 상태별 화면 또는 명령 실행 결과 |
| <a id="review.do.events"></a>연속 입력이나 고빈도 이벤트가 호출·처리를 유발 | [자원 상한 설정](software-engineering-principles-catalog.md#principle.performance) | 입력이 멈춘 뒤 한 번 실행하는 디바운스와 정해진 간격으로 실행 횟수를 제한하는 스로틀 중 어느 쪽이 과업에 맞는가? 마지막 입력을 반영해야 하는 경우 누락되지 않는가? | 대표 입력 순서, 방식의 선택 근거, 실행 시점과 횟수, 필요한 경우 최종 입력 반영 결과 |
| <a id="review.do.access"></a>권한과 입력을 처리 | [신뢰 경계에서 입력 검증 · 접근마다 권한 확인](software-engineering-principles-catalog.md#principle.security) | 실제 처리 경계에서 잘못된 입력과 권한 없는 동작을 거부하는가? 오류와 기록에 불필요한 민감 정보가 들어가는가? | 처리 경계의 코드와 검증 결과 |
| <a id="review.do.data"></a>데이터 갱신이나 집계를 구현 | [원자적 변경 · 참조 무결성](software-engineering-principles-catalog.md#principle.data) | 중간 실패 시 반쪽짜리 변경이 남는가? 조인 증폭(Join Fan-out)으로 의도한 집계 단위가 달라지거나 총계가 왜곡되는가? 중복 처리 뒤에도 행 수와 총계가 기준과 일치하는가? | 트랜잭션·제약 코드, 실패·집계 표본, 조인이 있는 경우 전후 행 수·키별 중복 건수·합계를 기대값과 대조한 결과 |
| <a id="review.do.async"></a>비동기·반복·외부 호출을 구현 | [경쟁 조건 방지 · 멱등성](software-engineering-principles-catalog.md#principle.concurrency) · [제한된 재시도](software-engineering-principles-catalog.md#principle.recovery) | 늦은 응답이 최신 상태를 덮어쓰는가? 반복 호출로 효과가 중복되거나 재시도가 계속되는가? | 중복·역순 응답·시간 한도 확인 결과 |
| <a id="review.do.performance"></a>성능을 조정하거나 운영 신호를 변경 | [측정에 근거한 최적화](software-engineering-principles-catalog.md#principle.performance) · [관찰 가능성](software-engineering-principles-catalog.md#principle.delivery) | N+1, 워터폴, 불필요한 렌더링 중 실제 병목이 무엇인가? 실행 결과를 로그나 지표로 추적할 수 있는가? | 같은 조건에서의 전후 측정과 관련 운영 신호 |
| <a id="review.do.vectorization"></a>측정 결과 반복 데이터 연산이 병목이라 벡터화를 적용 | [측정에 근거한 최적화](software-engineering-principles-catalog.md#principle.performance) | 같은 입력에서 벡터화 전후 결과가 일치하거나 허용 오차 안에 드는가? 실행 시간과 메모리 사용량은 어떻게 바뀌었는가? | 비교에 사용한 입력과 실행 조건, 전후 결과 대조 및 실행 시간·메모리 측정값 |
| <a id="review.do.analysis"></a>분석·실험·AI 파이프라인을 구현 | [재현 가능한 검증](software-engineering-principles-catalog.md#principle.verification) · [학습과 평가의 독립성](software-engineering-principles-catalog.md#principle.models) | 입력 버전과 실행 조건을 재현할 수 있는가? 모델 학습·평가의 데이터 누수(Data Leakage)를 확인한다. 데이터를 분할한 뒤 학습이 필요한 전처리를 학습 데이터에만 적합했는가? 최종 평가 데이터와 예측 시점 이후 정보가 학습·모델 선택 과정에서 제외되는가? | 실행 설정, 데이터 분할 기준과 전처리 적합 순서·대상, 최종 평가 데이터와 예측 시점 이후 정보의 유입 여부를 확인한 결과 |

<a id="review.check"></a>
## CHECK

PLAN의 수용 기준과 DESIGN의 보장을 실제 진입점에서 검증한다. 실행한 조건과 미확인 항목을 근거에 함께 남긴다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| <a id="review.check.all"></a>모든 작업 | [요구사항과 증거의 추적](software-engineering-principles-catalog.md#principle.requirements) · [경계와 실패 검증 · 회귀 검증](software-engineering-principles-catalog.md#principle.verification) | 수용 기준마다 정상·경계·실패 중 필요한 동작이 관찰됐는가? 기존 핵심 흐름과 프로젝트 표준은 충족하는가? | 기준별 실행 결과, 회귀 결과, `autodocs check` |
| <a id="review.check.overengineering"></a><a id="review.overengineering.check"></a>구조를 단순화하거나 유지할 때 | [단순성 · YAGNI](software-engineering-principles-catalog.md#principle.simplicity) | 같은 입력으로 더 단순한 대안도 정상·실패 조건을 만족하는가? 보안·복구·접근성 보장이 유지되는가? | 동일 조건의 시험 결과와 깨지는 보장을 기록한다. 검증하지 못한 효과는 미확인으로 둔다. |
| <a id="review.check.contracts"></a>모듈 또는 공개 계약을 변경 | [공개 계약의 호환성](software-engineering-principles-catalog.md#principle.contracts) · [계약과 통합의 검증](software-engineering-principles-catalog.md#principle.verification) | 기존 호출자의 입력·응답·오류 의미가 보존되는가? 모듈이 정한 방향과 공개 경계를 지키는가? | 실제 호출 경로의 계약 테스트, 적용한 의존성 검사 |
| <a id="review.check.docs"></a>문서로 안내하는 실행 절차·설정·공개 계약을 변경 | [변경 의도와 계약의 기록 · 재현 가능한 빌드와 실행](software-engineering-principles-catalog.md#principle.delivery) | README 절차나 API 예제를 문서대로 실행하면 기대한 결과가 나오는가? 변경된 설정 키·기본값과 입력·응답·오류 예시가 실제 동작과 일치하는가? | 확인한 문서 경로와 절, 검증한 버전·환경, 실행 명령 또는 요청과 관찰 결과, 발견한 불일치와 수정 결과 |
| <a id="review.check.states"></a>화면 및 사용자 상태를 변경 | [시스템 상태의 가시성 · 인식 가능성 · 조작 가능성](software-engineering-principles-catalog.md#principle.interaction) | 긴 내용, 느린 로딩, 실패 상황에서 상태를 읽고 기능을 조작할 수 있는가? | 해당 화면·기기·입력 방식의 확인 결과 |
| <a id="review.check.layout"></a>이미지·웹 폰트·비동기 콘텐츠의 로딩 방식이나 자리표시자를 변경 | [조작 가능성](software-engineering-principles-catalog.md#principle.interaction) · [측정에 근거한 최적화](software-engineering-principles-catalog.md#principle.performance) | 느린 네트워크에서 첫 표시부터 로딩 완료까지 재현했을 때 텍스트나 조작 대상이 예기치 않게 이동하는가? 이동이 읽기나 조작을 방해하는가? | 브라우저·화면 폭·네트워크 조건, 이동한 요소와 시점이 담긴 브라우저 성능 기록, 측정한 경우 구간과 누적 레이아웃 이동(CLS) 값 |
| <a id="review.check.access"></a>신뢰 경계 또는 접근 권한을 변경 | [안전한 기본값 · 접근마다 권한 확인](software-engineering-principles-catalog.md#principle.security) | 최소 권한 사용자의 정상 동작과, 허용되지 않은 대상 및 잘못된 입력에 대한 거부를 모두 확인했는가? | 허용·거부 조건별 검증 결과 |
| <a id="review.check.data"></a>다중 쓰기·집계·마이그레이션이 포함됨 | [데이터 불변조건의 강제 · 원자적 변경](software-engineering-principles-catalog.md#principle.data) · [복구의 검증](software-engineering-principles-catalog.md#principle.recovery) | 도중 실패나 재실행 후에도 저장 상태와 집계가 예상대로인가? 전환 중 읽기·쓰기와 복구를 확인했는가? | 전후 데이터 대조, 실패 후 상태, 전환·복구 결과 |
| <a id="review.check.retries"></a>비동기·재시도·부분 실패가 가능 | [멱등성](software-engineering-principles-catalog.md#principle.concurrency) · [실패 범위 격리 · 유한한 대기 시간](software-engineering-principles-catalog.md#principle.recovery) | 지연·중복·순서 뒤바뀜에서 최종 상태가 유지되는가? 일부 실패가 전체로 번지는가? | 조건과 실행 순서를 남긴 결과, 최종 상태 |
| <a id="review.check.cleanup"></a>화면·요청·작업이 사용하는 리스너·타이머·구독·연결의 생성이나 종료를 변경 | [자원 상한 설정](software-engineering-principles-catalog.md#principle.performance) | 해당하는 종료 경로(정상 종료·취소·실패)에서 해제할 자원이 정리되는가? 같은 흐름을 반복한 뒤 남은 자원이 예상 범위에 머무는가? | 재현 순서와 반복 횟수, 종료 후 예상 범위, 경로별 전후 자원 수 또는 프로파일 기록 |
| <a id="review.check.logs"></a>운영에서 추적할 요청·백그라운드 작업의 로그나 처리 경로를 변경 | [관찰 가능성](software-engineering-principles-catalog.md#principle.delivery) | 대표 성공·실패를 재현했을 때 요청 ID나 작업 ID로 관련 로그를 연결할 수 있는가? 구조화된 필드에서 처리 결과, 실패 시 오류 분류, 필요한 경우 처리 시간을 확인할 수 있는가? | 재현 절차, 요청·작업과 로그를 대조한 결과, 민감값을 가린 구조화 로그 예시 |
| <a id="review.check.performance"></a>성능 또는 배포 영향이 있음 | [지연 분포 확인 · 자원 상한 설정](software-engineering-principles-catalog.md#principle.performance) · [가역성과 복구 경로](software-engineering-principles-catalog.md#principle.delivery) | PLAN과 같은 조건에서 목표를 충족하는가? 지연·부하가 제한을 넘으면 운영자가 멈추거나 되돌릴 수 있는가? | 전후 지표와 측정 조건, 배포·복구 확인 결과 |
| <a id="review.check.analysis"></a>실험 결과 또는 모델 출력을 평가 | [결과를 판정할 근거 분리](software-engineering-principles-catalog.md#principle.verification) · [대표성 있는 평가와 영향 확인 · 품질을 구성 요소와 전체 흐름에서 확인](software-engineering-principles-catalog.md#principle.models) | 독립적인 기준으로 효과와 실패 사례를 검증했는가? 실험의 다중 비교나 모델의 실제 사용 조건도 고려했는가? | 표본·비교 방법·평가 결과와 영향이 큰 오류 사례 |

<a id="review.analysis"></a>
## ANALYSIS

CHECK 결과를 해석해 완료할지, 어느 단계로 돌아갈지 결정한다. 판단에는 재현 가능한 근거와 아직 설명되지 않은 영향을 함께 적는다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| <a id="review.analysis.all"></a>모든 작업 | [업무 가치까지 확인](software-engineering-principles-catalog.md#principle.verification) · [변경 의도와 계약의 기록](software-engineering-principles-catalog.md#principle.delivery) | 수용 기준과 P0·P1 해결 여부를 확인했는가? 결과가 사용자 문제를 해결했는가? | 완료 또는 재작업 결정, 확인 범위와 근거 |
| <a id="review.analysis.overengineering"></a><a id="review.overengineering.analysis"></a>복잡성의 유지 여부를 결정할 때 | [단순성 · YAGNI](software-engineering-principles-catalog.md#principle.simplicity) | 현재 얻는 이점이 유지 비용을 정당화하는가? 어떤 변화가 재검토를 촉발하는가? | 유지·단순화·보류 중 하나와 근거, 재검토 조건을 남긴다. 근거가 부족하면 CHECK로 돌아간다. |
| <a id="review.analysis.scope"></a>목표·범위·측정 기준이 불명확하거나 달라짐 | [가정과 정보의 불확실성 표시 · 상충하는 목표의 조정](software-engineering-principles-catalog.md#principle.requirements) | 원래 목표와 기준으로 결과를 판단할 수 있는가? | 영향받은 기준과 수정 근거를 남기고 **PLAN**으로 복귀 |
| <a id="review.analysis.design"></a>책임·계약·상태 설계에서 문제가 확인됨 | [관심사의 분리](software-engineering-principles-catalog.md#principle.boundaries) · [계약에 의한 설계](software-engineering-principles-catalog.md#principle.contracts) | 기존 설계가 확인된 상황에서도 약속한 결과를 보장하는가? | 변경할 경계나 계약, 재현 사례를 남기고 **DESIGN**으로 복귀 |
| <a id="review.analysis.implementation"></a>합의한 설계와 구현의 동작이 다름 | [회귀 검증](software-engineering-principles-catalog.md#principle.verification) | 어느 실행 경로에서 설계와 달라졌고 어떤 테스트로 다시 확인하는가? | 관찰된 차이와 재현 조건을 남기고 **DO**로 복귀 |
| <a id="review.analysis.evidence"></a>측정이나 검증 근거가 부족함 | [테스트가 제공하는 증거의 한계 · 재현 가능한 검증](software-engineering-principles-catalog.md#principle.verification) · [지연 분포 확인](software-engineering-principles-catalog.md#principle.performance) | 표본이나 조건이 비교 가능한가? 결과 차이를 작업 변경으로 설명할 근거와 불확실성이 무엇인가? | 부족한 관측·테스트 조건을 기록하고 **CHECK**로 복귀 |
| <a id="review.analysis.recurrence"></a>운영·보안·데이터·모델 문제가 반복됨 | [관찰 가능성 · 변경 의도와 계약의 기록](software-engineering-principles-catalog.md#principle.delivery) · [운영 조건과 품질 변화 감시](software-engineering-principles-catalog.md#principle.models) | 어느 조건에서 반복되며 다음 작업에서는 어떤 단계의 검증으로 줄일 수 있는가? | 적용 조건과 확인 방법을 갖춘 프로젝트 규칙 또는 공통 표준 변경안 |

## 주문 취소 재시도

<a id="review.retry"></a>취소 응답이 유실돼 같은 요청을 다시 보낼 수 있다. 한 주문에 취소와 환불이 각각 한 번만 반영되어야 한다.

원칙 지도에서 적용 경로 확인 · [SoC](software-engineering-principles-map.md#map.soc) · [멱등성](software-engineering-principles-map.md#map.retry)

| 단계 | 근거와 인계 |
|---|---|
| <a id="review.retry.plan"></a>PLAN | 취소 가능한 주문과 인가 거부 사례를 준비한다. 응답 유실 후 다시 요청해도 취소 1건·환불 1건이라는 수용 기준을 정한다. |
| <a id="review.retry.design"></a>DESIGN | 인가·주문 상태·결제 효과의 책임을 나눈다. 요청 식별자, 상태와 이력의 트랜잭션, 재요청 응답, 결제사 확인이 늦을 때의 대사 방법을 정한다. |
| <a id="review.retry.do"></a>DO | 변경 코드와 OpenAPI 계약을 반복 요청·이력 쓰기 실패·결제 응답 유실 테스트에 연결한다. 화면의 진행·실패 상태도 확인한다. |
| <a id="review.retry.check"></a>CHECK | 요청 순서, 최종 주문 상태, 결제 원장에 기록된 환불 횟수를 남긴다. C02·C08을 포함한 CLI 검사만 통과했다면 실제 환불은 미확인이다. |
| <a id="review.retry.analysis"></a>ANALYSIS | 근거가 부족하면 CHECK, 구현이 다르면 DO, 계약이 빠졌으면 DESIGN, 목표가 바뀌었으면 PLAN으로 돌아간다. 근거가 충분하고 미해결 P0·P1이 없을 때 완료한다. |
