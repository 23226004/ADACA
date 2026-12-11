# 2026-12-10 · 05 · 단계별 설계 원칙 적용 가이드

한국어 · [English](applying-engineering-principles.en.md)

ADACA 검토용 초안 · 2026-12-10

공통 작업 프로세스의 다섯 단계에 원칙의 지도를 연결한다. 각 표에서 **작업 조건 → 적용 원칙 → 점검 질문 → 남길 근거**를 읽는다. 원칙 이름을 누르면 원칙 목록의 설명과 출처를 확인할 수 있다. [공통 작업 프로세스](engineering-workflow.md) · [원칙의 지도](software-engineering-principles-map.md)

사용자 흐름, 화면 구성 또는 시각 표현이 바뀌는 작업에는 디자인의 특화 점검 항목을 함께 고른다. [UI·UX 디자인 원칙과 작업 단계](ui-ux-design-principles.md)

1. 현재 단계에서 **모든 작업** 행을 먼저 확인하고, 해당하는 작업 조건을 함께 고른다. 예를 들어 주문 취소 변경은 사용자 상태 표시, 보호된 주문에 대한 인가, 데이터 쓰기, 재시도에 모두 해당할 수 있다.
2. 고른 원칙을 작업에서 확인할 결과로 바꾼다. 예를 들어 멱등성을 적용한다면 같은 취소 요청을 다시 보냈을 때 취소 이력이 하나인지 확인한다.
3. 기존 이슈나 PR에 `단계 / 적용 조건 / 원칙 / 확인 결과와 근거 / 다음 조치`를 남긴다. 확인할 수 없는 중요한 조건은 이유와 필요한 근거를 적는다.

## PLAN

현황과 성공 기준을 먼저 기록한다. 이후 단계에서 사용할 비교 기준이다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| 모든 작업 | [해결할 문제부터 정의 · 요구사항의 검증 가능성](software-engineering-principles-catalog.md#문제와-요구사항) | 누구의 어떤 문제가 해결되는가? 정상과 경계 사례에서 어떤 결과를 관찰하면 완료로 볼 수 있는가? | 작업 범위와 수용 기준 |
| 기존 동작 또는 공개 계약을 변경 | [공개 계약의 호환성](software-engineering-principles-catalog.md#책임과-인터페이스-계약) | 누가 현재 동작에 의존하며, 그대로 보장해야 하는 조건은 무엇인가? | 기존 호출자, 계약, 현재 동작의 확인 결과 |
| 화면 또는 사용자 흐름을 변경 | [사용자의 용어와 작업 흐름 반영](software-engineering-principles-catalog.md#사람과의-상호작용) | 사용자가 어디서 어려움을 겪으며 어떤 상태와 다음 행동을 알아야 하는가? | 변경 전 사용 흐름과 대표 시나리오 |
| 보호된 데이터·작업을 다룸 | [최소 권한 · 개인정보와 보관의 최소화](software-engineering-principles-catalog.md#신뢰와-보안) | 누가 어떤 대상에 어떤 작업을 할 수 있어야 하는가? 처리하거나 보관할 데이터는 무엇인가? | 사용자·대상·작업별 권한 조건, 필요한 데이터 범위 |
| 저장 상태나 집계 기준을 변경 | [원본과 갱신 책임 명시 · 데이터 출처와 변경 추적](software-engineering-principles-catalog.md#데이터와-일관성) | 기준 데이터와 갱신 주체는 누구인가? 전환 후에도 유지해야 할 상태나 총계는 무엇인가? | 기준 데이터, 변경 전 표본·집계, 보존할 조건 |
| 외부 호출이나 비동기 작업을 추가 | [유한한 대기 시간 · 실패 범위 격리](software-engineering-principles-catalog.md#실패와-복구) | 상대 시스템이 늦거나 작업이 중단되면 사용자와 저장 상태에 어떤 영향이 있는가? | 외부 의존 목록, 실패 시 허용 범위 |
| 성능·비용·배포가 목적 | [측정에 근거한 최적화](software-engineering-principles-catalog.md#성능과-자원) · [서비스 수준 목표](software-engineering-principles-catalog.md#배포와-운영) | 어떤 입력과 환경에서 무엇을 개선하고, 어떤 저하까지 허용하는가? | 현재 지표와 측정 조건, 목표와 허용 범위 |
| 분석·실험·모델 품질을 평가 | [가정과 정보의 불확실성 표시](software-engineering-principles-catalog.md#문제와-요구사항) · [문제와 평가 기준의 선행 정의](software-engineering-principles-catalog.md#모델과-ai가-참여하는-프로그램) | 대상과 분모, 비교 기준, 평가 지표가 명확한가? 편향·교란이나 실험의 검정력을 사전에 검토했는가? | 데이터 범위와 기준선, 비교·평가 계획 |

## DESIGN

책임과 의존성, 상태와 신뢰 경계, 데이터와 실패 대응 순으로 설계를 검토한다. 적용한 원칙마다 구현 전에 확인할 사례까지 정한다. [DESIGN 점검 순서](engineering-workflow.md#design)

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| 모든 작업 | [단순성 · 필요가 생긴 뒤 확장](software-engineering-principles-catalog.md#단순성과-변경-비용) | 어떤 구조가 현재 수용 기준과 실패 처리를 충족하는가? 기존 패턴을 쓸 수 있는가? | 채택한 설계와 판단 이유 |
| 기능과 모듈 책임 또는 공개 계약을 변경 | [관심사의 분리 · 정보 은닉](software-engineering-principles-catalog.md#모듈과-변경-경계) · [최소 공개 인터페이스 · 의존성 역전 원칙](software-engineering-principles-catalog.md#책임과-인터페이스-계약) | 함께 바뀌는 코드를 모았는가? UI, 업무 판단, 외부 연동의 경계와 공개 진입점이 명확한가? | 책임과 의존 방향, 공개 계약, 필요한 경우 FSD·어댑터 선택 이유 |
| 화면이나 입력에 여러 상태가 생김 | [상태를 타입으로 표현](software-engineering-principles-catalog.md#계산과-상태의-표현) · [시스템 상태의 가시성](software-engineering-principles-catalog.md#사람과의-상호작용) | 시작·대기·성공·실패·취소 중 가능한 상태와 전이가 무엇인가? 사용자에게 각 상태를 어떻게 알리는가? | 상태 전이와 화면·CLI 등의 표시 기준 |
| 외부 입력을 처리하거나 보호된 동작을 설계 | [신뢰 경계에서 입력 검증 · 접근마다 권한 확인 · 안전한 기본값](software-engineering-principles-catalog.md#신뢰와-보안) | 어떤 경계에서 입력을 검증하고, 실제 데이터나 동작을 기준으로 누가 권한을 판정하는가? | 입력 제약, 권한 검사 위치, 허용·거부 시나리오 |
| 여러 쓰기 또는 스키마 변경이 관련됨 | [데이터 불변조건의 강제 · 원자적 변경 · 저장 형식의 점진적 변경](software-engineering-principles-catalog.md#데이터와-일관성) | 함께 성공해야 하는 변경은 무엇인가? 전환 중 구버전과 신버전은 어떤 데이터를 읽고 쓸 수 있는가? | 트랜잭션·전환 범위, 실패 및 복구 시나리오 |
| 외부 시스템이나 분산 작업을 연결 | [멱등성 · 전달 보장의 명시](software-engineering-principles-catalog.md#동시성과-분산-처리) · [제한된 재시도 · 부분 완료의 복구](software-engineering-principles-catalog.md#실패와-복구) | 응답 유실, 중복 실행, 순서 변경, 일부 성공 시 최종 상태는 무엇이어야 하는가? | 재시도·중복·시간 한도·복구 정책과 확인 사례 |
| 처리량·비용·가용성이 민감함 | [자원 상한 설정 · 캐시의 신선도 정의](software-engineering-principles-catalog.md#성능과-자원) · [변경을 점진적으로 노출](software-engineering-principles-catalog.md#배포와-운영) | 대기열과 병렬성의 상한, 오래된 값의 허용 범위, 배포 확대·복구 조건은 무엇인가? | 성능·자원 예산과 배포·복구 기준 |
| 분석·실험·모델 출력을 결과나 실행으로 연결 | [재현 가능한 검증](software-engineering-principles-catalog.md#정확성의-검증) · [학습과 평가의 독립성 · 예측과 실행 권한 분리](software-engineering-principles-catalog.md#모델과-ai가-참여하는-프로그램) | 데이터 분할과 비교 조건을 어떻게 고정하는가? 모델이 외부 상태에 영향을 준다면 어디서 결과를 검증하고 실행 권한을 확인하는가? | 비교 설계, 데이터 분할, 모델 평가와 실행 경계 |
| 구현을 시작하기 전에 변경 경로를 점검 | [높은 응집도 · 순환 의존 제한](software-engineering-principles-catalog.md#모듈과-변경-경계) · [지식의 중복 방지](software-engineering-principles-catalog.md#단순성과-변경-비용) | 순환 의존, 파생 상태 중복, 책임이 몰린 코드 중 이번 작업의 정확성이나 변경 비용에 직접 영향을 주는 것은 무엇인가? | 코드 스멜 목록과 이번 작업의 처리 범위 |

## DO

변경하면서 설계 결정이 실제 코드에 들어간 위치를 확인한다. 중요한 설계가 바뀌면 이유와 영향을 DESIGN에 반영한다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| 모든 작업 | [작은 변경으로 피드백 받기 · 변경 의도와 계약의 기록](software-engineering-principles-catalog.md#배포와-운영) | 변경 단위가 하나의 목적을 갖는가? 영향받은 코드·계약·문서를 함께 수정했는가? | 변경 내역, 영향받은 문서, 단위별 실행 결과 |
| 업무 규칙 또는 내부 구조를 수정 | [순수 계산 · 명시적 불변조건](software-engineering-principles-catalog.md#계산과-상태의-표현) · [관찰 가능한 동작을 유지하는 리팩터링](software-engineering-principles-catalog.md#단순성과-변경-비용) | 업무 판단을 독립적으로 검증할 수 있는가? 리팩터링 범위에서 기존 동작은 보존되는가? | 규칙의 테스트 또는 변경 전후 동일 결과 |
| 사용자 조작과 상태 표시를 구현 | [시스템 상태의 가시성 · 조작 가능성](software-engineering-principles-catalog.md#사람과의-상호작용) | 로딩·빈 결과·실패에서 필요한 안내와 조작이 가능한가? 파생된 상태를 중복해서 저장하고 있지 않은가? | 상태별 화면 또는 명령 실행 결과 |
| 권한과 입력을 처리 | [신뢰 경계에서 입력 검증 · 접근마다 권한 확인](software-engineering-principles-catalog.md#신뢰와-보안) | 실제 처리 경계에서 잘못된 입력과 권한 없는 동작을 거부하는가? 오류와 기록에 불필요한 민감 정보가 들어가는가? | 처리 경계의 코드와 검증 결과 |
| 데이터 갱신이나 집계를 구현 | [원자적 변경 · 참조 무결성](software-engineering-principles-catalog.md#데이터와-일관성) | 중간 실패 시 반쪽짜리 변경이 남는가? 조인이나 중복 처리 뒤에도 행 수와 총계가 기준과 일치하는가? | 트랜잭션·제약 코드, 실패·집계 표본 |
| 비동기·반복·외부 호출을 구현 | [경쟁 조건 방지 · 멱등성](software-engineering-principles-catalog.md#동시성과-분산-처리) · [제한된 재시도](software-engineering-principles-catalog.md#실패와-복구) | 늦은 응답이 최신 상태를 덮어쓰는가? 반복 호출로 효과가 중복되거나 재시도가 계속되는가? | 중복·역순 응답·시간 한도 확인 결과 |
| 성능을 조정하거나 운영 신호를 변경 | [측정에 근거한 최적화](software-engineering-principles-catalog.md#성능과-자원) · [관찰 가능성](software-engineering-principles-catalog.md#배포와-운영) | N+1, 워터폴, 불필요한 렌더링 중 실제 병목이 무엇인가? 실행 결과를 로그나 지표로 추적할 수 있는가? | 같은 조건에서의 전후 측정과 관련 운영 신호 |
| 분석·실험·AI 파이프라인을 구현 | [재현 가능한 검증](software-engineering-principles-catalog.md#정확성의-검증) · [학습과 평가의 독립성](software-engineering-principles-catalog.md#모델과-ai가-참여하는-프로그램) | 입력 버전과 실행 조건을 재현할 수 있는가? 평가에 사용할 데이터가 학습·선택 과정에 섞이는가? | 실행 설정과 데이터 경계 확인 결과 |

## CHECK

PLAN의 수용 기준과 DESIGN의 보장을 실제 진입점에서 검증한다. 실행한 조건과 미확인 항목을 근거에 함께 남긴다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| 모든 작업 | [요구사항과 증거의 추적](software-engineering-principles-catalog.md#문제와-요구사항) · [경계와 실패 검증 · 회귀 검증](software-engineering-principles-catalog.md#정확성의-검증) | 수용 기준마다 정상·경계·실패 중 필요한 동작이 관찰됐는가? 기존 핵심 흐름과 프로젝트 표준은 충족하는가? | 기준별 실행 결과, 회귀 결과, `autodocs check` |
| 모듈 또는 공개 계약을 변경 | [공개 계약의 호환성](software-engineering-principles-catalog.md#책임과-인터페이스-계약) · [계약과 통합의 검증](software-engineering-principles-catalog.md#정확성의-검증) | 기존 호출자의 입력·응답·오류 의미가 보존되는가? 모듈이 정한 방향과 공개 경계를 지키는가? | 실제 호출 경로의 계약 테스트, 적용한 의존성 검사 |
| 화면 및 사용자 상태를 변경 | [시스템 상태의 가시성 · 인식 가능성 · 조작 가능성](software-engineering-principles-catalog.md#사람과의-상호작용) | 긴 내용, 느린 로딩, 실패 상황에서 상태를 읽고 기능을 조작할 수 있는가? | 해당 화면·기기·입력 방식의 확인 결과 |
| 신뢰 경계 또는 접근 권한을 변경 | [안전한 기본값 · 접근마다 권한 확인](software-engineering-principles-catalog.md#신뢰와-보안) | 최소 권한 사용자의 정상 동작과, 허용되지 않은 대상 및 잘못된 입력에 대한 거부를 모두 확인했는가? | 허용·거부 조건별 검증 결과 |
| 다중 쓰기·집계·마이그레이션이 포함됨 | [데이터 불변조건의 강제 · 원자적 변경](software-engineering-principles-catalog.md#데이터와-일관성) · [복구의 검증](software-engineering-principles-catalog.md#실패와-복구) | 도중 실패나 재실행 후에도 저장 상태와 집계가 예상대로인가? 전환 중 읽기·쓰기와 복구를 확인했는가? | 전후 데이터 대조, 실패 후 상태, 전환·복구 결과 |
| 비동기·재시도·부분 실패가 가능 | [멱등성](software-engineering-principles-catalog.md#동시성과-분산-처리) · [실패 범위 격리 · 유한한 대기 시간](software-engineering-principles-catalog.md#실패와-복구) | 지연·중복·순서 뒤바뀜에서 최종 상태가 유지되는가? 일부 실패가 전체로 번지는가? | 조건과 실행 순서를 남긴 결과, 최종 상태 |
| 성능 또는 배포 영향이 있음 | [지연 분포 확인 · 자원 상한 설정](software-engineering-principles-catalog.md#성능과-자원) · [가역성과 복구 경로](software-engineering-principles-catalog.md#배포와-운영) | PLAN과 같은 조건에서 목표를 충족하는가? 지연·부하가 제한을 넘으면 운영자가 멈추거나 되돌릴 수 있는가? | 전후 지표와 측정 조건, 배포·복구 확인 결과 |
| 실험 결과 또는 모델 출력을 평가 | [결과를 판정할 근거 분리](software-engineering-principles-catalog.md#정확성의-검증) · [대표성 있는 평가와 영향 확인 · 품질을 구성 요소와 전체 흐름에서 확인](software-engineering-principles-catalog.md#모델과-ai가-참여하는-프로그램) | 독립적인 기준으로 효과와 실패 사례를 검증했는가? 실험의 다중 비교나 모델의 실제 사용 조건도 고려했는가? | 표본·비교 방법·평가 결과와 영향이 큰 오류 사례 |

## ANALYSIS

CHECK 결과를 해석해 완료할지, 어느 단계로 돌아갈지 결정한다. 판단에는 재현 가능한 근거와 아직 설명되지 않은 영향을 함께 적는다.

| 작업 조건 | 적용 원칙 | 무엇을 점검하는가 | 남길 근거 |
|---|---|---|---|
| 모든 작업 | [업무 가치까지 확인](software-engineering-principles-catalog.md#정확성의-검증) · [변경 의도와 계약의 기록](software-engineering-principles-catalog.md#배포와-운영) | 수용 기준과 P0·P1 해결 여부를 확인했는가? 결과가 사용자 문제를 해결했는가? | 완료 또는 재작업 결정, 확인 범위와 근거 |
| 목표·범위·측정 기준이 불명확하거나 달라짐 | [가정과 정보의 불확실성 표시 · 상충하는 목표의 조정](software-engineering-principles-catalog.md#문제와-요구사항) | 원래 목표와 기준으로 결과를 판단할 수 있는가? | 영향받은 기준과 수정 근거를 남기고 **PLAN**으로 복귀 |
| 책임·계약·상태 설계에서 문제가 확인됨 | [관심사의 분리](software-engineering-principles-catalog.md#모듈과-변경-경계) · [계약에 의한 설계](software-engineering-principles-catalog.md#책임과-인터페이스-계약) | 기존 설계가 확인된 상황에서도 약속한 결과를 보장하는가? | 변경할 경계나 계약, 재현 사례를 남기고 **DESIGN**으로 복귀 |
| 합의한 설계와 구현의 동작이 다름 | [회귀 검증](software-engineering-principles-catalog.md#정확성의-검증) | 어느 실행 경로에서 설계와 달라졌고 어떤 테스트로 다시 확인하는가? | 관찰된 차이와 재현 조건을 남기고 **DO**로 복귀 |
| 측정이나 검증 근거가 부족함 | [테스트가 제공하는 증거의 한계 · 재현 가능한 검증](software-engineering-principles-catalog.md#정확성의-검증) · [지연 분포 확인](software-engineering-principles-catalog.md#성능과-자원) | 표본이나 조건이 비교 가능한가? 결과 차이를 작업 변경으로 설명할 근거와 불확실성이 무엇인가? | 부족한 관측·테스트 조건을 기록하고 **CHECK**로 복귀 |
| 운영·보안·데이터·모델 문제가 반복됨 | [관찰 가능성 · 변경 의도와 계약의 기록](software-engineering-principles-catalog.md#배포와-운영) · [운영 조건과 품질 변화 감시](software-engineering-principles-catalog.md#모델과-ai가-참여하는-프로그램) | 어느 조건에서 반복되며 다음 작업에서는 어떤 단계의 검증으로 줄일 수 있는가? | 적용 조건과 확인 방법을 갖춘 프로젝트 규칙 또는 공통 표준 변경안 |

## 적용 예시 · 응답 지연 후 주문 취소 재시도

사용자가 취소 응답을 기다리다가 다시 요청할 수 있는 기능을 가정한다. 화면 상태, 보호된 주문에 대한 인가, 함께 반영할 데이터, 반복 요청의 네 조건을 고른다.

| 단계 | 적용 기록의 예 |
|---|---|
| PLAN | 권한 있는 사용자가 취소 가능한 주문을 취소할 수 있어야 한다. 같은 의도의 요청을 다시 보내도 취소 이력은 하나여야 하고, 화면에서 처리 중과 실패를 구분해야 한다. |
| DESIGN | SoC로 화면 표시와 취소 판단의 책임을 나눈다. 주문별 인가를 정하고, 같은 DB의 주문 상태와 취소 이력은 한 트랜잭션으로 처리한다. 반복 요청을 판별할 기준과 화면 상태 전이를 정한다. |
| DO | 인가, 트랜잭션, 중복 처리, 화면 상태가 각각 정의한 경계에서 구현되는지 확인한다. 변경 코드와 반복 요청·쓰기 실패·화면 상태의 실행 근거를 연결한다. |
| CHECK | 권한 없는 요청에서 주문이 바뀌지 않는지, 응답 유실 뒤 다시 요청해도 이력이 하나인지, 이력 쓰기 실패 시 원래 상태를 유지하는지, 화면에서 처리 결과를 알 수 있는지 확인한다. |
| ANALYSIS | 중복 요청에서 이력이 늘어난다면 원인이 정책 누락이면 DESIGN으로, 정해진 정책과 구현이 다르면 DO로 돌아간다. 발생 조건을 확인할 근거가 부족하면 CHECK를 보강한다. |
