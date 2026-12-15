# 2026-12-10 · 03 · 원칙의 지도

한국어 · [English](software-engineering-principles-map.en.md)

ADACA 검토용 초판 · 2026-12-10

근본 원칙이 어떤 세부 원칙으로 구체화되고, 작업에서 어떤 구조나 기법으로 구현되는지 보여준다. [프로그램 설계와 개발 원칙 목록](software-engineering-principles-catalog.md)의 각 항목에서 정의와 근거를 확인할 수 있다. 연결선은 **설계에서 함께 쓰이는 관계**를 나타낸다. 하나의 구조가 여러 원칙을 구현할 수 있고, 하나의 원칙을 여러 구조에서 적용할 수 있다.

작업 조건에 따라 단계별로 적용할 원칙을 고르고 확인 근거를 남긴다. [공통 작업 프로세스](engineering-workflow.md) · [단계별 설계 원칙 적용 가이드](applying-engineering-principles.md)

화면과 상호작용을 설계하는 작업에서는 사용자 과업, 위계, 시각 언어, 레이어, 접근성의 원칙을 함께 살펴본다. [UI·UX 디자인 원칙과 작업 단계](ui-ux-design-principles.md)

## 전체 지도

```mermaid
flowchart LR
    P[프로그램의 원칙]
    P --> D[변경을 이해하고 제한한다]
    P --> C[계산과 상태를 올바르게 유지한다]
    P --> R[실패와 자원 사용을 제어한다]
    P --> H[사람과 보호 대상을 고려한다]
    P --> V[동작을 검증하고 운영 중에 확인한다]

    D --> D0[문제와 요구사항]
    D --> D1[모듈과 변경 경계]
    D --> D2[단순성과 변경 비용]
    D --> D3[책임과 인터페이스 계약]
    C --> C1[계산과 상태의 표현]
    C --> C2[데이터와 일관성]
    C --> C3[동시성과 분산 처리]
    R --> R1[실패와 복구]
    R --> R2[성능과 자원]
    H --> H1[신뢰와 보안]
    H --> H2[사람과의 상호작용]
    V --> V1[정확성의 검증]
    V --> V2[배포와 운영]
    V --> V3[모델과 AI가 참여하는 프로그램]
```

아래 표에서 각 갈래의 대표 연결을 확인할 수 있다. 구현 예는 적용할 수 있는 선택지다. 한 서비스 안에서 화면, 배치, 서버, 플러그인처럼 다른 방식으로 실행되는 코드에 같은 원칙을 적용할 수 있다.

| 원칙의 갈래 | 근본 원칙 또는 설계 목표 | 세부 원칙 | 구조·기법의 예 |
|---|---|---|---|
| <a id="map.requirements"></a>[문제와 요구사항](software-engineering-principles-catalog.md#principle.requirements) | 사용자 문제와 기대 결과를 명확히 한다 | 요구사항 검증 가능성, 가정의 명시, 요구와 증거의 추적 | 업무 시나리오와 수용 기준, 응답 시간 목표 |
| <a id="map.boundaries"></a>[모듈과 변경 경계](software-engineering-principles-catalog.md#principle.boundaries) | 관심사의 분리 | 변경 이유가 다른 책임 분리, 관련 책임의 응집, 정보 은닉 | FSD, 기능별 모듈, 포트와 어댑터 |
| <a id="map.simplicity"></a>[단순성과 변경 비용](software-engineering-principles-catalog.md#principle.simplicity) | 현재 요구에 맞는 단순성 | YAGNI, 지식의 중복 방지, 국소적 추론 | 현재 쓰이는 포맷만 처리하고, 공통 업무 규칙은 한곳에서 관리 |
| <a id="map.contracts"></a>[책임과 인터페이스 계약](software-engineering-principles-catalog.md#principle.contracts) | 구현이 바뀌어도 호출자의 약속을 지킨다 | 계약에 의한 설계, 치환 가능성, 인터페이스 분리 | 작은 공개 인터페이스, 구현별 공통 계약 테스트 |
| <a id="map.state"></a>[계산과 상태의 표현](software-engineering-principles-catalog.md#principle.state) | 계산의 입력·출력과 효과를 드러낸다 | 순수 계산, 불변성, 유효한 상태의 표현 | 순수한 요금 계산 함수와 별도의 저장 단계 |
| <a id="map.data"></a>[데이터와 일관성](software-engineering-principles-catalog.md#principle.data) | 업무상 항상 참이어야 하는 조건을 유지한다 | 원본과 갱신 책임, 참조 무결성, 원자적 변경 | DB 제약, 트랜잭션 |
| <a id="map.concurrency"></a>[동시성과 분산 처리](software-engineering-principles-catalog.md#principle.concurrency) | 반복·동시 실행에서도 약속한 결과를 보장한다 | 경쟁 조건 방지, 멱등성, 처리 순서의 명시 | 버전을 조건으로 갱신, 요청 식별자에 따른 중복 처리 방지 |
| <a id="map.recovery"></a>[실패와 복구](software-engineering-principles-catalog.md#principle.recovery) | 실패의 영향 범위를 제한하고 회복할 수 있게 한다 | 대기 시간 제한, 제한된 재시도, 부분 완료 복구 | 호출 기한, 실패 지점부터 재개할 수 있는 작업 상태 |
| <a id="map.security"></a>[신뢰와 보안](software-engineering-principles-catalog.md#principle.security) | 정해진 사용자만 필요한 자원에 접근한다 | 최소 권한, 안전한 기본값, 접근마다 권한 확인 | 명시적 권한 규칙, 보호되는 진입점에서 같은 정책 검사 |
| <a id="map.interaction"></a>[사람과의 상호작용](software-engineering-principles-catalog.md#principle.interaction) | 사용자가 작업을 이해하고 제어할 수 있게 한다 | 상태 가시성, 오류 회복, 조작 가능성 | 진행·실패 상태 표시, 재개 선택지, 키보드 조작 |
| <a id="map.performance"></a>[성능과 자원](software-engineering-principles-catalog.md#principle.performance) | 필요한 성능을 감당할 수 있는 비용으로 제공한다 | 측정에 근거한 최적화, 자원 상한, 캐시 신선도 | 입력 규모별 지연 측정, 대기열 상한, 갱신 조건을 둔 캐시 |
| <a id="map.verification"></a>[정확성의 검증](software-engineering-principles-catalog.md#principle.verification) | 요구 동작의 성립을 증거로 확인한다 | 경계·실패 검증, 재현 가능성, 위험 기반 우선순위 | 회귀 사례, 실제 진입점에서의 통합 테스트 |
| <a id="map.delivery"></a>[배포와 운영](software-engineering-principles-catalog.md#principle.delivery) | 변경한 결과를 관찰하고 문제 시 회복할 수 있게 한다 | 점진 노출, 가역성, 관찰 가능성 | 제한된 대상에 먼저 배포하고 지표 확인 후 확대 |
| <a id="map.models"></a>[모델과 AI가 참여하는 프로그램](software-engineering-principles-catalog.md#principle.models) | 불확실한 출력을 검증하고 그 영향을 제어한다 | 학습과 평가의 독립성, 예측과 실행 권한 분리, 사람의 개입 | 독립 평가 세트, 모델 제안 검증, 중요한 실행의 검토 경로 |

## 관심사의 분리에서 내려가기

실선은 하위 설계 판단으로 이어지는 관계를 뜻한다. 점선은 세부 원칙을 구현하는 구조의 예를 뜻한다.

```mermaid
flowchart LR
    SOC[관심사의 분리 SoC]
    HID[정보 은닉]

    SOC --> SRP[변경 이유가 다른 책임을 분리한다]
    SOC --> FUN[기능별로 관련 책임을 모으고 경계를 둔다]
    SOC --> TECH[업무 규칙과 외부 기술을 분리한다]
    HID --> API[안정된 인터페이스를 공개한다]

    SRP -.-> FSD[FSD의 계층과 세그먼트]
    FUN -.-> FSD2[FSD의 기능·업무 슬라이스]
    FUN -.-> MOD[업무 기능별 모듈]
    SRP -.-> LAY[요청 처리·업무 로직·저장 접근 계층]
    TECH -.-> HEX[포트와 어댑터]
    API -.-> FSD2
    API -.-> HEX
```

- **FSD를 채택한 화면 기능**에서는 슬라이스로 기능·업무의 응집도를 높이고, `ui`·`model`·`api` 세그먼트로 역할을 표현한다. 슬라이스의 공개 API로 외부 사용 경계를 둔다. [FSD 소개](https://feature-sliced.design/docs/get-started/overview) · [FSD 공개 API](https://feature-sliced.design/docs/reference/public-api)
- **요청을 처리하는 서버나 배치**에서는 입력 처리, 업무 판단, 저장·외부 연동의 책임을 나눌 수 있다. 포트와 어댑터를 채택하면 HTTP, CLI, DB 같은 외부 기술을 애플리케이션의 경계에 연결하고 업무 동작을 독립적으로 테스트할 수 있다. [Cockburn의 Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture)
- **ADACA가 사용하는 4계층 구조**에서는 업무 기능을 `features`에, 파일·외부 시스템 연동을 `platform`에 두고 의존 방향을 검사한다. 이때 디렉터리 배치가 실제 책임과 맞는지는 코드 검토로 확인한다. [ADACA 매니페스트](../../standard/manifest.yaml)

## 한 작업에서 갈래가 만나는 예

주문 취소 기능의 화면에서 요청을 보낸 뒤 서버 응답이 늦으면 사용자가 다시 시도할 수 있다. 한 요청을 처리하는 흐름에 다음 원칙이 함께 적용된다.

| 작업의 일부 | 원칙을 따라가는 경로 | 확인할 결과 |
|---|---|---|
| <a id="map.soc"></a>요청의 해석과 취소 판단 | [관심사의 분리](software-engineering-principles-catalog.md#principle.soc) → 기술 처리와 업무 규칙 분리 → 독립적인 취소 유스케이스 | 화면과 배치에서 호출해도 같은 주문 상태에 같은 취소 판단을 한다. |
| 취소 권한 판단 | 신뢰와 보안 → 접근마다 권한 확인 → 취소 유스케이스 진입 시 권한 검사 | 다른 사용자의 주문을 취소할 수 없다. |
| 주문 상태와 변경 이력 기록 | 데이터 무결성 → 원자적 변경 → 두 쓰기를 하나의 트랜잭션으로 처리 | 이력 기록에 실패했을 때 주문 취소도 반영되지 않는다. |
| <a id="map.retry"></a>응답 지연으로 사용자가 재시도 | 동시성과 분산 처리 → [멱등성](software-engineering-principles-catalog.md#principle.idempotency) → 같은 취소 요청을 식별해 처리 | 요청이 반복되어도 취소 이력이 중복 기록되지 않는다. |
| 화면에서 처리 결과 확인 | 사용자의 이해와 제어 → 상태 가시성 → 처리 중·완료·실패 표시 | 지연과 오류 상황에서도 사용자가 현재 상태와 다음에 할 일을 알 수 있다. |

주문 상태와 이력이 같은 저장소에 있다는 가정 아래 트랜잭션을 선택했다. 여러 시스템이 각각 상태를 소유한다면 부분 완료를 어떻게 확인하고 복구할지 정해야 한다. 같은 원칙에 연결되는 구현 구조는 이처럼 작업 조건에 따라 달라진다.

[ADACA에 적용하는 제안서](../proposals/PROP-003-engineering-principles-by-context.md)
