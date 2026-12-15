# 2026-12-10 · 02 · 프로그램 설계와 개발 원칙 목록

한국어 · [English](software-engineering-principles-catalog.en.md)

ADACA 검토용 초판 · 2026-12-10

설계와 구현에서 시작해 프로그램의 검증·배포·운영까지, 반복해서 내리는 판단의 기준을 모았다. 원칙 수집 범위는 IEEE SWEBOK과 ACM·IEEE-CS·AAAI CS2023을 참조했다. 표의 설명은 팀에서 적용할 때 무엇을 판단하는지에 맞춰 풀어 썼다. 원칙 간 관계와 구현 사례는 지도를 참조한다. [IEEE SWEBOK v4.0a](https://ieeecs-media.computer.org/media/education/swebok/swebok-v4.pdf) · [CS2023 최종보고서](https://csed.acm.org/final-report/) · [원칙의 지도](software-engineering-principles-map.md)

<a id="principle.requirements"></a>
## 문제와 요구사항

| 원칙 | 판단 기준 |
|---|---|
| 해결할 문제부터 정의 | 작업 전 어떤 사용자의 어떤 문제가 해결되어야 하는지 확인한다. |
| 업무 언어의 일관성 | 같은 업무 개념을 문서, 구현, 사용자 표현에서 어떻게 부를지 분명히 한다. |
| 요구사항의 검증 가능성 | 기대하는 결과를 관찰 가능한 시나리오와 수용 기준으로 적는다. |
| 품질 속성과 제약의 명시 | 지연, 접근성, 신뢰성처럼 판단에 영향을 주는 조건을 필요한 수준과 측정 상황으로 구체화한다. |
| 가정과 정보의 불확실성 표시 | 아직 확인되지 않은 조건과 그 조건이 틀릴 때 영향을 받는 결정을 기록한다. |
| 구현에 필요한 범위 정의 | 시작 상태, 시스템의 책임, 완료되었을 때 보장하는 것을 명시한다. |
| 상충하는 목표의 조정 | 서로 다른 요구를 동시에 충족하기 어려울 때 우선순위와 선택의 이유를 남긴다. |
| 요구사항과 증거의 추적 | 중요한 요구가 설계와 구현 어디에 반영되었고 어떤 사례에서 검증되는지 연결한다. |

근거 · [IEEE SWEBOK의 소프트웨어 요구사항과 모델](https://ieeecs-media.computer.org/media/education/swebok/swebok-v4.pdf) · [ADACA 요구사항 템플릿](../../standard/templates/requirements.md)

<a id="principle.boundaries"></a>
## 모듈과 변경 경계

| 원칙 | 판단 기준 |
|---|---|
| <a id="principle.soc"></a>관심사의 분리(SoC) | 목적이나 변경 이유가 다른 문제를 따로 다룰 수 있게 경계를 잡는다. |
| 추상화(Abstraction) | 호출자가 결정에 필요한 개념과 계약을 접하게 하고 구현 세부사항을 별도로 다룬다. |
| 모듈화(Modularity) | 관련된 코드와 데이터를 경계가 있는 단위로 두어 작업과 검증의 영향을 제한한다. |
| 정보 은닉(Information Hiding) | 바뀌기 쉬운 설계 결정을 모듈 안에 두고 다른 모듈이 그 결정에 직접 의존하는 범위를 줄인다. |
| 캡슐화(Encapsulation) | 상태와 이를 다루는 연산을 묶고 허용된 연산을 통해 상태를 보호한다. |
| 높은 응집도(High Cohesion) | 하나의 목적을 함께 달성하는 책임을 가까이 둔다. |
| 낮은 결합도(Low Coupling) | 다른 단위의 내부 구조·실행 순서·구체 구현을 알아야 하는 정도를 줄인다. |
| 명시적 의존성(Explicit Dependencies) | 모듈이 필요로 하는 자원과 협력 객체를 진입점이나 계약에서 식별할 수 있게 한다. |
| 순환 의존 제한(Acyclic Dependencies) | 독립적으로 바꿀 목표가 있는 모듈들이 서로를 순환 참조하는지 확인한다. |

근거 · [Dijkstra의 관심사의 분리](https://www.cs.utexas.edu/~EWD/transcriptions/EWD04xx/EWD447.html) · [Parnas의 모듈 분해 기준](https://doi.org/10.1145/361598.361623) · [IEEE SWEBOK의 소프트웨어 설계](https://www.computer.org/education/bodies-of-knowledge/software-engineering)

<a id="principle.simplicity"></a>
## 단순성과 변경 비용

| 원칙 | 판단 기준 |
|---|---|
| 단순성(KISS) | 현재 요구와 오류 처리를 충족하는 구조 중 설명하고 검증하기 쉬운 선택을 우선한다. |
| 필요가 생긴 뒤 확장(YAGNI) | 확인된 요구가 생겼을 때 변형과 확장 지점을 추가한다. |
| 지식의 중복 방지(DRY) | 같은 업무 사실이나 규칙을 여러 곳에서 따로 갱신해야 하는 상황을 줄인다. |
| 국소적 추론(Local Reasoning) | 한 단위의 동작을 판단할 때 필요한 관련 상태와 영향을 가까운 코드와 계약에서 알 수 있게 한다. |
| 최소 지식 법칙(Law of Demeter) | 객체가 협력 객체의 내부 객체 구조까지 연쇄적으로 탐색하는 의존성을 줄인다. |
| 정책과 메커니즘의 분리 | 무엇을 허용하거나 선택할지 정하는 정책을 그 결정을 실행하는 수단과 따로 바꿀 수 있게 한다. |
| 관찰 가능한 동작을 유지하는 리팩터링 | 내부 구조를 바꾸는 동안 실제 호출자가 기대하는 동작을 회귀 검증한다. |

근거 · [Fowler의 YAGNI](https://martinfowler.com/bliki/Yagni.html) · [The Pragmatic Programmer의 DRY](https://pragprog.com/titles/tpp20/the-pragmatic-programmer-20th-anniversary-edition/) · [Northeastern의 Law of Demeter](https://www2.ccs.neu.edu/research/demeter/demeter-method/LawOfDemeter/general-formulation.html) · [Fowler의 리팩터링 정의](https://martinfowler.com/books/refactoring.html) · [Saltzer·Schroeder의 설계 원칙](https://web.mit.edu/saltzer/www/publications/protection/Basic.html)

<a id="principle.contracts"></a>
## 책임과 인터페이스 계약

| 원칙 | 판단 기준 |
|---|---|
| 단일 책임 원칙(SRP) | 서로 다른 이해관계자의 요구로 독립적으로 바뀌는 책임을 식별하고 하나의 단위에 모이는 이유를 검토한다. |
| 개방-폐쇄 원칙(OCP) | 실제 변형이 반복되는 곳에서는 안정적인 계약을 통해 동작을 추가할 수 있는지 검토한다. |
| 리스코프 치환 원칙(LSP) | 구현을 대체해도 기존 호출자가 의존한 입력 조건과 결과 보장이 성립하도록 한다. |
| 인터페이스 분리 원칙(ISP) | 호출자가 사용하지 않는 기능에 의존해야 하는 인터페이스를 줄인다. |
| 의존성 역전 원칙(DIP) | 상위 정책을 구체 구현에 묶는 의존을 계약으로 바꾸고 정책과 구현 양쪽이 그 계약을 따르게 한다. |
| 상속보다 합성 우선 | 동작을 재사용할 때 구성 요소를 조합해 바꿀 수 있는지 검토하고, 상속 시 대체 가능성을 확인한다. |
| 계약에 의한 설계(Design by Contract) | 사전조건, 사후조건, 항상 유지할 불변조건으로 책임을 표현한다. |
| 공개 계약의 호환성 | 이미 공개된 인터페이스를 바꿀 때 기존 사용자가 기대하는 의미와 전환 경로를 확인한다. |
| 최소 공개 인터페이스 | 경계 밖에서 필요로 하는 동작을 안정된 진입점으로 제공하고 내부 동작의 변경 여지를 남긴다. |

근거 · [Robert C. Martin의 SOLID](https://blog.cleancoder.com/uncle-bob/2020/10/18/Solid-Relevance.html) · [Liskov·Wing의 행동적 서브타이핑](https://www.cs.cmu.edu/~wing/publications/LiskovWing94.pdf) · [Meyer의 Design by Contract](https://se.inf.ethz.ch/~meyer/publications/computer/contract.pdf) · [Semantic Versioning의 공개 API 호환성](https://semver.org/)

<a id="principle.state"></a>
## 계산과 상태의 표현

| 원칙 | 판단 기준 |
|---|---|
| 순수 계산(Purity) | 업무 판단을 같은 입력에서 같은 결과를 내고 외부 상태를 바꾸지 않는 계산으로 표현할 수 있는지 본다. |
| 참조 투명성(Referential Transparency) | 표현식을 그 값으로 바꾸어도 프로그램의 관찰 가능한 의미가 달라지지 않게 한다. |
| 효과의 분리 | I/O, 시각, 난수, 외부 상태 변경을 계산 코드에서 식별하고 필요한 경계에서 실행한다. |
| 불변성(Immutability) | 공유할 값이 생성 후 바뀌어야 하는지 확인하고, 독립적인 값의 교체로 표현할 수 있는 부분을 찾는다. |
| 상태를 타입으로 표현 | 지원하는 상태와 전이를 드러내고 유효하지 않은 조합을 표현할 수 있는 범위를 줄인다. |
| 오류를 결과의 일부로 표현 | 예상 가능한 실패를 호출자가 판단할 수 있는 반환값, 오류 타입 또는 문서화된 예외로 드러낸다. |
| 입력 범위와 종료 보장 | 지원하는 입력에서 계산이 종료하는지, 전체를 다룰 수 없을 때 제한이나 실패 조건은 무엇인지 밝힌다. |
| 명시적 불변조건 | 계산 전후에 유지되어야 하는 성질을 적고 정상 입력과 경계값에서 확인한다. |
| 수치 오차와 표현 한계 | 단위, 정밀도, 반올림 기준, 오버플로를 고려해 계산 결과의 허용 범위를 정한다. |
| 자원 수명의 명확화 | 파일·메모리·연결 등을 누가 소유하고 성공·실패 시 언제 해제하는지 정한다. |

근거 · [Haskell 언어 보고서](https://www.haskell.org/onlinereport/haskell2010/) · [ACM·IEEE-CS·AAAI CS2023 프로그래밍 언어와 알고리즘](https://csed.acm.org/final-report/) · [Rust의 소유권 설명](https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html) · [Goldberg의 부동소수점 해설](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html)

<a id="principle.data"></a>
## 데이터와 일관성

| 원칙 | 판단 기준 |
|---|---|
| 원본과 갱신 책임 명시 | 한 사실이 여러 곳에 나타날 때 기준 데이터와 수정할 수 있는 주체를 정한다. |
| 데이터 불변조건의 강제 | 모든 쓰기 경로에서 유지해야 하는 유일성·범위·필수값을 지킬 수 있는 경계를 선택한다. |
| 참조 무결성 | 다른 레코드를 참조하는 값이 유효한 대상과 연결되고 대상 변경 시 정의한 정책을 따르게 한다. |
| 정규화와 의도적 중복 | 구조적 중복이 수정 불일치를 일으키는지 먼저 확인하고, 중복이 필요한 경우 동기화 책임을 정한다. |
| 원자적 변경(Atomicity) | 함께 성공해야 하는 변경을 전부 반영하거나 전부 취소할 수 있는 작업 경계를 정한다. |
| 동시 변경 격리(Isolation) | 함께 실행되는 쓰기와 읽기에 허용할 현상을 정한다. |
| 지속성이 보장되는 시점(Durability) | 성공이 보고된 시점과 장애 후 남아야 할 데이터를 명시한다. |
| 저장 형식의 점진적 변경 | 구버전 데이터·호출자가 공존하는 동안 읽기·쓰기 호환성과 전환 순서를 검증한다. |
| 데이터 출처와 변경 추적 | 중요한 값이 어떤 입력과 변환에서 나왔고 누가 바꿨는지 재현할 근거를 남긴다. |

근거 · [PostgreSQL 제약 조건](https://www.postgresql.org/docs/current/ddl-constraints.html) · [PostgreSQL 트랜잭션](https://www.postgresql.org/docs/current/tutorial-transactions.html) · [PostgreSQL 트랜잭션 격리](https://www.postgresql.org/docs/current/transaction-iso.html) · [Codd의 관계형 데이터 모델](https://doi.org/10.1145/362384.362685) · [W3C PROV 개요](https://www.w3.org/TR/prov-overview/)

<a id="principle.concurrency"></a>
## 동시성과 분산 처리

| 원칙 | 판단 기준 |
|---|---|
| 공유 가변 상태 최소화 | 동시 실행 단위 사이에서 가변 상태를 공유할 때 소유권과 동기화 방식을 명시한다. |
| 경쟁 조건 방지 | 확인과 변경 사이에 다른 작업이 끼어들 수 있는지 검토하고 필요한 범위를 원자화한다. |
| 교착 방지 | 여러 잠금을 잡아야 할 때 획득 순서를 정하거나 순환 대기를 피할 구조를 택한다. |
| 작업 수명의 구조화 | 시작한 작업의 완료, 취소, 실패를 관찰하고 정리할 주체를 정한다. |
| 실행 순서의 명시 | 메시지가 늦게, 순서가 바뀌어, 또는 중복되어 도착했을 때 허용 조건을 정한다. |
| <a id="principle.idempotency"></a>멱등성(Idempotency) | 같은 요청이 되풀이되어도 약속한 효과가 중복되지 않도록 요청이나 작업의 식별 기준을 둔다. |
| 전달 보장의 명시 | 유실, 중복, 재처리 가능성이 어느 경계에서 성립하는지 생산자와 소비자 양쪽의 계약에 적는다. |
| 일관성 모델의 명시 | 복제된 상태가 언제까지 달라질 수 있고, 읽기에 어떤 최신성이나 순서를 보장하는지 정한다. |
| 네트워크 분할 시 보장 선택 | 연결이 끊긴 구간에서 일관성을 요구하는 작업과 응답을 계속해야 하는 작업의 동작을 정의한다. |

근거 · [Go 메모리 모델](https://go.dev/ref/mem) · [PostgreSQL 잠금과 교착](https://www.postgresql.org/docs/current/explicit-locking.html) · [JEP 505의 구조적 동시성 설명](https://openjdk.org/jeps/505) · [AWS의 멱등 API와 재시도](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) · [Gilbert·Lynch의 분산 시스템 제약](https://doi.org/10.1145/564585.564601)

<a id="principle.recovery"></a>
## 실패와 복구

| 원칙 | 판단 기준 |
|---|---|
| 실패 범위 격리 | 일부 작업의 실패가 관계없는 요청, 사용자 또는 자원까지 멈추게 하는 경로를 줄인다. |
| 유한한 대기 시간 | 외부 의존 대기와 전체 작업에 시간 한도를 두고, 한도가 지나면 누가 정리하는지 정한다. |
| 제한된 재시도 | 다시 시도할 수 있는 실패를 구분하고 횟수나 전체 시간을 제한한다. |
| 재시도 부하 분산 | 여러 호출자가 동시에 다시 몰리지 않도록 재시도 간격과 분산을 정한다. |
| 역압력(Backpressure) | 소비자가 처리할 수 있는 속도와 용량을 생산자 쪽에 전달해 미처리 작업이 감당할 범위를 넘지 않게 한다. |
| 과부하 시 점진적 성능 저하 | 모든 기능에 부하가 번지기 전에 유지할 핵심 동작과 줄일 부가 동작을 정한다. |
| 부분 완료의 복구 | 중간 결과가 남는 경우 작업을 재개하거나 보상하거나 사람에게 넘길 기준을 정한다. |
| 복구의 검증 | 백업·복구 절차로 실제로 되돌릴 수 있는 시점과 소요 시간을 재현해 확인한다. |

근거 · [AWS의 타임아웃·재시도·백오프](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) · [Google SRE의 과부하 대응](https://sre.google/sre-book/handling-overload/) · [Google SRE의 데이터 무결성과 복구](https://sre.google/sre-book/data-integrity/)

<a id="principle.security"></a>
## 신뢰와 보안

| 원칙 | 판단 기준 |
|---|---|
| 보호 메커니즘의 단순성 | 보호 결정이 이해하고 검토할 수 있는 구조인지 확인한다. |
| 안전한 기본값(Fail-safe Defaults) | 명시적으로 허용한 조건에서 접근을 열고, 판단 근거가 없을 때의 기본 동작을 안전하게 둔다. |
| 접근마다 권한 확인(Complete Mediation) | 보호되는 작업에 우회 진입점이 있어도 동일한 권한 정책을 적용한다. |
| 설계 공개 가능성(Open Design) | 보호가 설계의 비밀에 의존하는 정도를 줄이고 비밀 값의 관리에 집중한다. |
| 권한의 분리(Separation of Privilege) | 특히 민감한 동작에서 필요한 독립 조건이나 승인 주체를 검토한다. |
| 최소 권한(Least Privilege) | 사용자, 프로세스, 작업에 필요한 자원과 동작만 허용한다. |
| 공유 보호 수단 최소화 | 사용자 간 의도하지 않은 정보 흐름을 만들 수 있는 공용 메커니즘과 상태를 줄인다. |
| 사용 가능한 보안(Psychological Acceptability) | 정상적인 보호 절차를 이해하고 따르기 쉽게 설계한다. |
| 신뢰 경계에서 입력 검증 | 외부 데이터의 형식·범위·업무 의미를 처리 경계에서 확인한다. |
| 출력 맥락에 맞는 안전한 표현 | 데이터를 HTML, 질의, 명령 등에서 해석되는 문법과 구분해 전달한다. |
| 비밀의 안전한 수명 관리 | 자격 증명의 발급, 보관, 사용 범위, 교체, 폐기와 기록 범위를 정한다. |
| 개인정보와 보관의 최소화 | 목적에 필요한 필드와 보존 기간을 정하고 처리 단계마다 추가 수집을 검토한다. |
| 여러 보호 수단의 독립성(Defense in Depth) | 한 보호 수단이 실패했을 때 다른 방어가 같은 전제에 묶여 함께 무너지지 않는지 확인한다. |
| 의존성과 빌드의 출처 확인 | 배포하는 구성 요소의 버전·출처·무결성을 추적하고 취약점에 대응할 수 있게 한다. |

근거 · [Saltzer·Schroeder의 보호 설계 원전](https://web.mit.edu/saltzer/www/publications/protection/Basic.html) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) · [W3C 개인정보 보호 원칙](https://www.w3.org/TR/privacy-principles/)

<a id="principle.interaction"></a>
## 사람과의 상호작용

| 원칙 | 판단 기준 |
|---|---|
| 시스템 상태의 가시성 | 처리 중인 일과 성공·실패의 결과를 적절한 때에 알린다. |
| 사용자의 용어와 작업 흐름 반영 | 화면이나 메시지에서 사용자가 실제 업무에서 쓰는 표현과 순서를 사용한다. |
| 사용자 제어와 되돌리기 | 잘못 시작한 동작을 중지·취소하고 가능한 범위에서 되돌릴 수 있게 한다. |
| 일관성과 관례 | 의미가 같은 기능의 이름과 동작을 일관되게 하고 사용 환경의 익숙한 규칙을 활용한다. |
| 오류 예방 | 잘못된 입력이나 상태를 가능한 일찍 알아채고 영향이 큰 동작의 결과를 미리 알린다. |
| 기억보다 알아보기 | 선택에 필요한 의미와 상태를 드러내 이전 화면의 정보를 외워 둘 부담을 줄인다. |
| 숙련도에 따른 효율 | 처음 사용하는 사람의 경로를 유지하면서 반복 작업자가 더 적은 단계로 수행할 수 있게 한다. |
| 필요한 정보 위주의 구성 | 사용자의 판단과 행동에 필요한 정보를 우선해 볼 수 있게 한다. |
| 오류 이해와 회복 안내 | 오류의 의미와 사용자가 할 수 있는 다음 행동을 알려준다. |
| 맥락에 맞는 도움 | 필요한 시점에 해당 작업을 끝낼 수 있는 도움을 제공한다. |
| 인식 가능성(Perceivable) | 콘텐츠와 상태를 사용 가능한 감각과 보조 기술로 인식할 수 있게 한다. |
| 조작 가능성(Operable) | 키보드 등 지원하는 입력 방식으로 탐색하고 기능을 수행할 수 있게 한다. |
| 이해 가능성(Understandable) | 의미와 조작 결과를 예측할 수 있게 표현한다. |
| 견고성(Robust) | 의미와 상태를 사용자 에이전트와 보조 기술이 안정적으로 해석할 수 있게 전달한다. |
| 지역과 언어의 분리 | 표시 언어, 날짜·수치 표현, 시간대 등 지역 특성의 적용 위치를 명시한다. |

근거 · [Nielsen의 사용성 휴리스틱](https://www.nngroup.com/articles/ten-usability-heuristics/) · [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [W3C 국제화 소개](https://www.w3.org/International/questions/qa-i18n)

<a id="principle.performance"></a>
## 성능과 자원

| 원칙 | 판단 기준 |
|---|---|
| 측정에 근거한 최적화 | 사용자에게 중요한 경로의 병목을 측정하고 변경 전후를 같은 조건에서 비교한다. |
| 시간·공간 복잡도 고려 | 예상 입력 규모에서 계산량, 메모리, I/O 증가가 감당 가능한지 판단한다. |
| 지연 분포 확인 | 평균과 함께 느린 요청의 비율과 지연을 확인해 체감 문제를 파악한다. |
| 자원 상한 설정 | 큰 입력, 과도한 병렬성, 커지는 대기열이 메모리·연결·비용을 점유하는 범위를 제한한다. |
| 지역성 활용 | 함께 쓰는 데이터가 가까이 있고 반복 접근의 전송 비용을 줄일 수 있는지 검토한다. |
| 캐시의 신선도 정의 | 캐시 키, 원본, 무효화 조건, 오래된 값을 허용하는 시간을 정한다. |
| 비용 대비 효과 | 평가하는 처리량, 비용, 응답 시간, 정확도 중 무엇을 개선하고 어떤 손실을 감수하는지 적는다. |

근거 · [ACM·IEEE-CS·AAAI CS2023 알고리즘과 시스템](https://csed.acm.org/final-report/) · [Google SRE 모니터링과 지연](https://sre.google/sre-book/monitoring-distributed-systems/) · [AWS의 캐시 설계 검토](https://aws.amazon.com/builders-library/caching-challenges-and-strategies/)

<a id="principle.verification"></a>
## 정확성의 검증

| 원칙 | 판단 기준 |
|---|---|
| 테스트가 제공하는 증거의 한계 | 검증한 조건의 결과를 근거로 사용하고, 실행하지 않은 입력과 상태까지 통과했다고 가정하는 범위를 줄인다. |
| 위험에 따른 검증 우선순위 | 가능한 조합이 많으면 오류의 영향과 가능성에 따라 먼저 확인할 경로를 정한다. |
| 이른 검증 | 기대 동작과 모호한 요구를 구현 전에 검토하고 수정 비용이 작을 때 피드백을 얻는다. |
| 결함 집중 고려 | 결함과 변경이 몰린 경계를 조사해 검증 자원을 추가할 곳을 판단한다. |
| 테스트의 갱신 | 같은 검사만 반복할 때 놓치기 쉬운 새 경계와 운영 조건을 확인해 검증 범위를 갱신한다. |
| 맥락에 맞는 검증 수준 | 이용자 영향, 복구 가능성, 비용에 맞춰 코드 검토·테스트·실행 관찰을 조합한다. |
| 업무 가치까지 확인 | 요구에 맞게 구현했는지와 그 요구가 실제 문제를 해결하는지를 확인한다. |
| 재현 가능한 검증 | 입력, 설정, 시간, 외부 의존 등 결과를 좌우하는 조건을 식별할 수 있게 한다. |
| 경계와 실패 검증 | 정상값과 함께 경계값, 지원하지 않는 상태, 권한 거부, 외부 실패를 확인한다. |
| 계약과 통합의 검증 | 단위 동작과 별도로 연결된 구성 요소가 실제 진입점에서 계약을 지키는지 확인한다. |
| 회귀 검증 | 중요 동작이나 수정한 결함을 다시 바꿀 때 문제를 잡을 수 있는 작은 재현 사례를 둔다. |
| 결과를 판정할 근거 분리 | 예상 결과를 구현과 같은 계산 과정에만 의존하지 않고 요구·사례·검증 가능한 속성에서 정한다. |

근거 · [ISTQB Foundation Level 실러버스](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf) · [IEEE SWEBOK의 소프트웨어 시험과 품질](https://ieeecs-media.computer.org/media/education/swebok/swebok-v4.pdf)

<a id="principle.delivery"></a>
## 배포와 운영

| 원칙 | 판단 기준 |
|---|---|
| 작은 변경으로 피드백 받기 | 변경을 설명하고 검증하고 되돌릴 수 있는 단위로 줄인다. |
| 설정과 코드의 분리 | 환경마다 달라지는 설정의 출처를 명시하고 환경을 바꿔 동일 코드가 동작하는지 확인한다. |
| 재현 가능한 빌드와 실행 | 소스, 의존성, 설정, 산출물의 연결을 추적하고 같은 조건을 다시 구성할 수 있게 한다. |
| 변경을 점진적으로 노출 | 새 버전의 영향 범위를 제한한 상태에서 결과를 확인하고 확대할 기준을 둔다. |
| 가역성과 복구 경로 | 코드와 데이터 변경을 되돌리거나 전진 수정하는 조건과 절차를 배포 전에 확인한다. |
| 관찰 가능성(Observability) | 실제 사용자 증상과 내부 요청·작업을 연결할 수 있는 지표와 기록을 남긴다. |
| 서비스 수준 목표(SLO) | 사용자에게 의미 있는 신뢰성 목표와 변경·운영 의사결정에 쓸 지표를 정한다. |
| 조치 가능한 알림 | 알아야 할 증상, 영향 범위, 확인과 대응을 시작할 위치를 연결한다. |
| 반복 운영 작업의 자동화 | 자주 되풀이되는 수작업 중 검증 가능한 절차를 재현 가능한 형태로 만든다. |
| 변경 의도와 계약의 기록 | 중요한 변경의 이유와 영향을 추적하고 바뀐 계약·구조의 문서를 구현과 함께 갱신한다. |

근거 · [Google Engineering Practices의 작은 변경](https://google.github.io/eng-practices/review/developer/small-cls.html) · [The Twelve-Factor App](https://12factor.net/) · [Google SRE 모니터링](https://sre.google/sre-book/monitoring-distributed-systems/) · [Google SRE Workbook의 카나리 배포](https://sre.google/workbook/canarying-releases/) · [ADACA 매니페스트](../../standard/manifest.yaml)

<a id="principle.models"></a>
## 모델과 AI가 참여하는 프로그램

| 원칙 | 판단 기준 |
|---|---|
| 문제와 평가 기준의 선행 정의 | 어떤 결과가 사용자에게 가치 있는지 정하고 간단한 기준선과 비교한다. |
| 학습과 평가의 독립성 | 모델 선택에 이미 사용한 사례가 독립 평가에 섞여 성능을 부풀릴 수 있는지 확인한다. |
| 대표성 있는 평가와 영향 확인 | 실제 사용 조건을 반영하는 사례와 오류의 영향이 다른 집단이나 상황을 확인한다. |
| 근거 추적과 불확실성 표시 | 출력의 근거와 모델·설정의 출처를 확인하고, 근거가 부족할 때 어떤 형태로 답할지 정한다. |
| 예측과 실행 권한 분리 | 모델이 제안한 결과를 검증하고 외부 변경을 실행할 권한과 경계를 프로그램에서 다룬다. |
| 실질적인 인간의 개입 | 영향이 큰 판단에 대해 사용자가 검토·수정·중지·이의 제기할 경로를 둔다. |
| 운영 조건과 품질 변화 감시 | 학습·평가 때와 실제 입력의 차이가 성능을 바꾸는지 배포 뒤 확인한다. |
| 품질을 구성 요소와 전체 흐름에서 확인 | 모델 출력과 함께 검색, 입력 변환, 실행, 오류 전달을 포함한 최종 결과를 검증한다. |
| 안전한 실패 처리 | 지원하는 조건을 벗어났을 때 작업의 범위를 줄이거나 확인 가능한 대체 경로로 넘긴다. |

근거 · [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework) · [Google Rules of ML](https://developers.google.com/machine-learning/rules-of-ml) · [Microsoft 인간–AI 상호작용 가이드](https://www.microsoft.com/en-us/research/project/guidelines-for-human-ai-interaction/)
