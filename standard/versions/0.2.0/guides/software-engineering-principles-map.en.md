# 2026-12-10 · 03 · Map of Software Engineering Principles

[한국어](software-engineering-principles-map.md) · English

First edition for ADACA review · 2026-12-10

This map traces foundational principles to more specific rules and shows how structures or techniques can put them into practice. The connections represent design relationships. A structure can implement several principles, and a principle can guide several structures. Definitions and sources are in the catalog. [Software Engineering Principles Catalog](software-engineering-principles-catalog.en.md)

Select principles from this map based on the work conditions at each stage and record the evidence that verifies them. [Common Engineering Workflow](engineering-workflow.en.md) · [Applying Engineering Principles by Stage](applying-engineering-principles.en.md)

For work on screens and interactions, also consider principles for user tasks, information hierarchy, visual language, layers, and accessibility. [UI and UX Design Principles by Work Stage](ui-ux-design-principles.en.md)

## Overview

```mermaid
flowchart LR
    P[Software engineering principles]
    P --> D[Understand and contain change]
    P --> C[Keep computation and state correct]
    P --> R[Control failures and resource use]
    P --> H[Serve users and protect assets]
    P --> V[Verify behavior and observe it in operation]

    D --> D0[Problems and requirements]
    D --> D1[Modules and change boundaries]
    D --> D2[Simplicity and cost of change]
    D --> D3[Responsibilities and interface contracts]
    C --> C1[Computation and state representation]
    C --> C2[Data and consistency]
    C --> C3[Concurrency and distributed processing]
    R --> R1[Failure and recovery]
    R --> R2[Performance and resources]
    H --> H1[Trust and security]
    H --> H2[Human interaction]
    V --> V1[Verification of correctness]
    V --> V2[Deployment and operations]
    V --> V3[Model and AI systems]
```

Each branch shows a representative path from a principle or design goal to more specific decisions and possible implementations. In one service, the same principles can apply to UI code, batch jobs, servers, and plugins.

| Branch | Foundational principle or design goal | Specific principles | Example structures or techniques |
|---|---|---|---|
| <a id="map.requirements"></a>[Problems and requirements](software-engineering-principles-catalog.en.md#principle.requirements) | Clarify the user's problem and intended outcome | Verifiable requirements, explicit assumptions, requirements traceability | Business scenarios and acceptance criteria, response-time targets |
| <a id="map.boundaries"></a>[Modules and change boundaries](software-engineering-principles-catalog.en.md#principle.boundaries) | Separation of concerns | Separate responsibilities that change for different reasons, keep related responsibilities cohesive, hide implementation details | FSD, feature modules, ports and adapters |
| <a id="map.simplicity"></a>[Simplicity and cost of change](software-engineering-principles-catalog.en.md#principle.simplicity) | Keep the design as simple as current needs allow | YAGNI, avoid duplicating knowledge, local reasoning | Support the formats currently in use and maintain shared business rules in one place |
| <a id="map.contracts"></a>[Responsibilities and interface contracts](software-engineering-principles-catalog.en.md#principle.contracts) | Keep promises to callers as implementations change | Design by Contract, substitutability, interface segregation | Small public interfaces, shared contract tests across implementations |
| <a id="map.state"></a>[Computation and state representation](software-engineering-principles-catalog.en.md#principle.state) | Make inputs, outputs, and effects explicit | Purity, immutability, representation of valid states | A pure price-calculation function and a separate persistence step |
| <a id="map.data"></a>[Data and consistency](software-engineering-principles-catalog.en.md#principle.data) | Maintain the conditions that must always hold for the business | Authoritative data and write ownership, referential integrity, atomicity | Database constraints and transactions |
| <a id="map.concurrency"></a>[Concurrency and distributed processing](software-engineering-principles-catalog.en.md#principle.concurrency) | Preserve promised outcomes during repeated or concurrent execution | Race prevention, idempotency, explicit execution order | Update conditional on a version, deduplication by request identifier |
| <a id="map.recovery"></a>[Failure and recovery](software-engineering-principles-catalog.en.md#principle.recovery) | Contain failures and make recovery possible | Bounded wait times, bounded retries, recovery from partial completion | Call deadlines, job state that allows resuming from the point of failure |
| <a id="map.security"></a>[Trust and security](software-engineering-principles-catalog.en.md#principle.security) | Give authorized users access to the resources they need | Least privilege, fail-safe defaults, complete mediation | Explicit authorization rules and consistent checks at protected entry points |
| <a id="map.interaction"></a>[Human interaction](software-engineering-principles-catalog.en.md#principle.interaction) | Help users understand and control their work | Status visibility, error recovery, operability | Progress and failure indicators, a resume option, keyboard interaction |
| <a id="map.performance"></a>[Performance and resources](software-engineering-principles-catalog.en.md#principle.performance) | Meet performance needs at an affordable cost | Measurement-driven optimization, resource bounds, cache freshness | Latency measurements at different input sizes, queue limits, cache invalidation policies |
| <a id="map.verification"></a>[Verification of correctness](software-engineering-principles-catalog.en.md#principle.verification) | Verify required behavior with evidence | Boundary and failure checks, reproducibility, risk-based verification | Regression cases, integration tests through real entry points |
| <a id="map.delivery"></a>[Deployment and operations](software-engineering-principles-catalog.en.md#principle.delivery) | Observe the results of changes and recover when problems occur | Progressive rollout, reversibility, observability | Release to a limited audience and expand once the metrics support it |
| <a id="map.models"></a>[Model and AI systems](software-engineering-principles-catalog.en.md#principle.models) | Verify uncertain outputs and control their impact | Independent training and evaluation, separate prediction from authority to act, human intervention | Independent evaluation sets, validation of model proposals, review paths for significant actions |

## From separation of concerns to implementation

Solid lines lead to more specific design decisions. Dotted lines indicate example structures that implement those decisions.

```mermaid
flowchart LR
    SOC[Separation of Concerns SoC]
    HID[Information hiding]

    SOC --> SRP[Separate responsibilities with different reasons to change]
    SOC --> FUN[Group related responsibilities by feature and define boundaries]
    SOC --> TECH[Separate business rules from external technologies]
    HID --> API[Expose stable interfaces]

    SRP -.-> FSD[FSD layers and segments]
    FUN -.-> FSD2[FSD feature and domain slices]
    FUN -.-> MOD[Modules organized by business feature]
    SRP -.-> LAY[Request handling, business logic, and data access layers]
    TECH -.-> HEX[Ports and adapters]
    API -.-> FSD2
    API -.-> HEX
```

- **UI features that adopt Feature-Sliced Design (FSD)** use slices to keep related feature or domain code together. Segments such as `ui`, `model`, and `api` express different responsibilities. The slice's public API defines how other slices use it. [FSD overview](https://feature-sliced.design/docs/get-started/overview) · [FSD public API](https://feature-sliced.design/docs/reference/public-api)
- **Servers and batch jobs** can separate input handling, business decisions, and interaction with storage or external systems. Ports and adapters connect technologies such as HTTP, CLI, and databases at the application's boundary and make business behavior independently testable. [Cockburn's Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture)
- **ADACA's four-layer structure** puts business features in `features` and file or external system integration in `platform`. The engine checks dependency direction, and code review checks whether the directory structure matches the actual responsibilities. [ADACA manifest](../../standard/manifest.yaml)

## Where several branches meet in one task

A user may retry an order cancellation when the server takes too long to respond. A single cancellation request involves several principles.

| Part of the task | Path through the principles | Expected result |
|---|---|---|
| <a id="map.soc"></a>Interpret the request and decide whether cancellation is allowed | [Separation of concerns](software-engineering-principles-catalog.en.md#principle.soc) → separate technical handling from business rules → independent cancellation use case | The UI and batch jobs reach the same cancellation decision for the same order state. |
| Authorize the cancellation | Trust and security → complete mediation → check authorization when entering the cancellation use case | A user is prevented from canceling another user's order. |
| Save the order status and record the change | Data integrity → atomicity → write both records in one transaction | The order stays in its previous state if writing the change history fails. |
| <a id="map.retry"></a>Handle a retry after a delayed response | Concurrency and distributed processing → [idempotency](software-engineering-principles-catalog.en.md#principle.idempotency) → identify repeat requests for the same cancellation | Repeated requests produce a single cancellation entry in the change history. |
| Show the result to the user | User understanding and control → status visibility → display progress, completion, and failure | Users can tell what is happening and what to do next when the operation is delayed or fails. |

The transaction assumes that the order state and change history live in the same data store. If separate systems own them, define how to detect and recover from partial completion. The choice of implementation follows from those conditions.

[Proposal for applying the principles to ADACA (Korean)](../proposals/PROP-003-engineering-principles-by-context.md)
