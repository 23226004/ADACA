# 2026-12-10 · 02 · Software Engineering Principles Catalog

[한국어](software-engineering-principles-catalog.md) · English

First edition for ADACA review · 2026-12-10

This catalog gathers recurring decisions across software design, implementation, verification, deployment, and operations. Its scope draws on IEEE SWEBOK and ACM, IEEE-CS, and AAAI's CS2023. The tables express each principle as a decision teams can make in practice. The map connects those principles to one another and to implementation examples. [IEEE SWEBOK v4.0a](https://ieeecs-media.computer.org/media/education/swebok/swebok-v4.pdf) · [CS2023 final report](https://csed.acm.org/final-report/) · [Map of software engineering principles](software-engineering-principles-map.en.md)

<a id="principle.requirements"></a>
## Problems and requirements

| Principle | How to apply it |
|---|---|
| Define the problem first | Identify whose problem the work should solve and what that problem is. |
| Consistent domain language | Agree on how to name the same domain concept in documents, code, and user-facing text. |
| Verifiable requirements | Express expected outcomes through observable scenarios and acceptance criteria. |
| Explicit quality attributes and constraints | Specify the required level and measurement conditions for attributes such as latency, accessibility, and reliability. |
| Explicit assumptions and uncertainty | Record unverified assumptions and the decisions affected if they prove false. |
| Define implementation scope | Describe the starting state, what the system is responsible for, and what it guarantees on completion. |
| Resolve conflicting goals | Record priorities and the rationale when requirements are difficult to satisfy together. |
| Requirements traceability | Link important requirements to the design and code that implement them and the evidence that verifies them. |

Sources · [IEEE SWEBOK on requirements and models](https://ieeecs-media.computer.org/media/education/swebok/swebok-v4.pdf) · [ADACA requirements template](../../standard/templates/requirements.md)

<a id="principle.boundaries"></a>
## Modules and change boundaries

| Principle | How to apply it |
|---|---|
| <a id="principle.soc"></a>Separation of Concerns (SoC) | Draw boundaries so concerns with different purposes or reasons to change can be handled separately. |
| Abstraction | Give callers the concepts and contracts they need to make decisions. Keep implementation details behind that boundary. |
| Modularity | Group related code and data in units with clear boundaries to limit the scope of changes and verification. |
| Information hiding | Keep decisions likely to change inside a module and limit how much other modules depend on them directly. |
| Encapsulation | Keep state with the operations that manage it and protect that state through permitted operations. |
| High cohesion | Keep responsibilities that serve a common purpose close together. |
| Low coupling | Reduce how much one unit needs to know about another's internal structure, execution order, or implementation. |
| Explicit dependencies | Make the resources and collaborators a module needs visible in its entry points or contracts. |
| Acyclic dependencies | Check for dependency cycles among modules that need to change independently. |

Sources · [Dijkstra on separation of concerns](https://www.cs.utexas.edu/~EWD/transcriptions/EWD04xx/EWD447.html) · [Parnas on criteria for modular decomposition](https://doi.org/10.1145/361598.361623) · [IEEE SWEBOK on software design](https://www.computer.org/education/bodies-of-knowledge/software-engineering)

<a id="principle.simplicity"></a>
## Simplicity and cost of change

| Principle | How to apply it |
|---|---|
| Simplicity (KISS) | Prefer the design that is easiest to explain and verify while meeting current requirements and handling failures. |
| Defer speculative extensions (YAGNI) | Introduce variations and extension points when a confirmed need arises. |
| Avoid duplicating knowledge (DRY) | Reduce the number of places where the same business fact or rule must be updated independently. |
| Local reasoning | Make relevant state and effects apparent in nearby code and contracts when examining a unit's behavior. |
| Law of Demeter (Principle of Least Knowledge) | Reduce dependencies that require an object to navigate through another object's internal structure. |
| Separation of policy and mechanism | Make the policy that determines what to allow or choose independently changeable from the means of carrying it out. |
| Behavior-preserving refactoring | Use regression checks to verify that callers still observe the expected behavior during internal restructuring. |

Sources · [Fowler on YAGNI](https://martinfowler.com/bliki/Yagni.html) · [The Pragmatic Programmer on DRY](https://pragprog.com/titles/tpp20/the-pragmatic-programmer-20th-anniversary-edition/) · [Northeastern University on the Law of Demeter](https://www2.ccs.neu.edu/research/demeter/demeter-method/LawOfDemeter/general-formulation.html) · [Fowler on refactoring](https://martinfowler.com/books/refactoring.html) · [Saltzer and Schroeder on design principles](https://web.mit.edu/saltzer/www/publications/protection/Basic.html)

<a id="principle.contracts"></a>
## Responsibilities and interface contracts

| Principle | How to apply it |
|---|---|
| Single Responsibility Principle (SRP) | Identify responsibilities that change independently for different stakeholders and examine why they belong in the same unit. |
| Open–Closed Principle (OCP) | Where real variations recur, check whether new behavior can be added through a stable contract. |
| Liskov Substitution Principle (LSP) | Preserve the input conditions and outcome guarantees that existing callers rely on when substituting an implementation. |
| Interface Segregation Principle (ISP) | Reduce interfaces that require callers to depend on operations they never use. |
| Dependency Inversion Principle (DIP) | Introduce contracts where high-level policy depends on concrete implementation details and have both sides follow those contracts. |
| Favor composition over inheritance | Consider assembling replaceable components when reusing behavior. Check substitutability when using inheritance. |
| Design by Contract | Express responsibilities as preconditions, postconditions, and invariants. |
| Public contract compatibility | Check existing consumers' expectations and their migration path when changing a published interface. |
| Minimal public interface | Expose the operations consumers need through stable entry points and keep room to change internal behavior. |

Sources · [Robert C. Martin on SOLID](https://blog.cleancoder.com/uncle-bob/2020/10/18/Solid-Relevance.html) · [Liskov and Wing on behavioral subtyping](https://www.cs.cmu.edu/~wing/publications/LiskovWing94.pdf) · [Meyer on Design by Contract](https://se.inf.ethz.ch/~meyer/publications/computer/contract.pdf) · [Semantic Versioning and public API compatibility](https://semver.org/)

<a id="principle.state"></a>
## Computation and state representation

| Principle | How to apply it |
|---|---|
| Purity | Check whether a business decision can be expressed as a computation that returns the same result for the same input without changing external state. |
| Referential transparency | Make it possible to replace an expression with its value while preserving observable program behavior. |
| Separation of effects | Identify I/O, time, randomness, and changes to external state, and execute those effects at the appropriate boundary. |
| Immutability | Check whether shared values need to change after creation and where replacing an independent value can represent an update. |
| Model state with types | Make supported states and transitions explicit and limit the invalid combinations that can be represented. |
| Make errors part of the result | Expose expected failures through return values, error types, or documented exceptions that callers can act on. |
| Input domain and termination | Establish that the computation terminates for supported inputs and state any limits or failure conditions. |
| Explicit invariants | Specify properties that should hold before and after a computation and check them with typical inputs and boundary values. |
| Numerical error and representation limits | Define acceptable output ranges with units, precision, rounding, and overflow in mind. |
| Clear resource lifetimes | Identify who owns files, memory, and connections and when those resources are released on success and failure. |

Sources · [Haskell language report](https://www.haskell.org/onlinereport/haskell2010/) · [CS2023 on programming languages and algorithms](https://csed.acm.org/final-report/) · [The Rust Book on ownership](https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html) · [Goldberg on floating-point arithmetic](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html)

<a id="principle.data"></a>
## Data and consistency

| Principle | How to apply it |
|---|---|
| Authoritative data and write ownership | Decide which copy is authoritative and who can change it when a fact appears in multiple places. |
| Enforce data invariants | Choose an enforcement boundary that preserves uniqueness, valid ranges, and required values across all write paths. |
| Referential integrity | Keep references tied to valid records and apply a defined policy when those records change. |
| Normalization and intentional duplication | Check whether redundant data can become inconsistent. Assign synchronization responsibility when redundancy is necessary. |
| Atomicity | Define a boundary where related changes can either all take effect or all be rolled back. |
| Isolation | Decide which effects concurrent reads and writes are allowed to observe. |
| Durability | Specify when success is acknowledged and which data must survive a failure. |
| Gradual evolution of storage formats | Verify read and write compatibility and migration order while older data and consumers coexist with newer versions. |
| Data provenance and change tracking | Preserve evidence of the inputs and transformations behind important values and who changed them. |

Sources · [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) · [PostgreSQL transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) · [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html) · [Codd's relational model of data](https://doi.org/10.1145/362384.362685) · [W3C PROV overview](https://www.w3.org/TR/prov-overview/)

<a id="principle.concurrency"></a>
## Concurrency and distributed processing

| Principle | How to apply it |
|---|---|
| Minimize shared mutable state | Specify ownership and synchronization when concurrent units share mutable state. |
| Prevent race conditions | Check whether another operation can intervene between a check and an update, and make the necessary sequence atomic. |
| Prevent deadlocks | Define a lock acquisition order or choose a structure that avoids circular waiting when several locks are needed. |
| Structured task lifetimes | Assign responsibility for observing task completion, cancellation, and failure and for cleaning up afterward. |
| Explicit execution order | Define acceptable behavior when messages arrive late, out of order, or more than once. |
| <a id="principle.idempotency"></a>Idempotency | Identify requests or jobs so repeating the same request preserves the promised effect without duplicating it. |
| Explicit delivery guarantees | State where loss, duplication, and reprocessing may occur in the producer and consumer contracts. |
| Explicit consistency model | Specify how long replicas may differ and what freshness or ordering guarantees reads have. |
| Guarantees during network partitions | Define how operations that require consistency and operations that must continue to respond behave when connectivity is lost. |

Sources · [The Go Memory Model](https://go.dev/ref/mem) · [PostgreSQL on explicit locking and deadlocks](https://www.postgresql.org/docs/current/explicit-locking.html) · [JEP 505 on structured concurrency](https://openjdk.org/jeps/505) · [AWS on idempotent APIs and retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) · [Gilbert and Lynch on distributed-system guarantees](https://doi.org/10.1145/564585.564601)

<a id="principle.recovery"></a>
## Failure and recovery

| Principle | How to apply it |
|---|---|
| Failure isolation | Reduce the ways one failed operation can interrupt unrelated requests, users, or resources. |
| Bounded wait times | Set deadlines for external dependencies and for the entire operation. Assign cleanup responsibility when a deadline expires. |
| Bounded retries | Identify retryable failures and limit retry attempts or total elapsed time. |
| Spread retry load | Set retry delays and add variation to avoid many callers retrying at the same time. |
| Backpressure | Signal the consumer's available capacity upstream to keep pending work within a manageable limit. |
| Graceful degradation under overload | Decide which core features to preserve and which secondary work to reduce before overload spreads. |
| Recovery from partial completion | Decide when to resume, compensate, or hand off an operation that has left partial results. |
| Verify recovery | Exercise backup and recovery procedures to find out what point can actually be restored and how long it takes. |

Sources · [AWS on timeouts, retries, and backoff](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) · [Google SRE on handling overload](https://sre.google/sre-book/handling-overload/) · [Google SRE on data integrity and recovery](https://sre.google/sre-book/data-integrity/)

<a id="principle.security"></a>
## Trust and security

| Principle | How to apply it |
|---|---|
| Economy of mechanism | Keep protection decisions understandable and reviewable. |
| Fail-safe defaults | Grant access under explicitly permitted conditions and choose a safe default when there is insufficient basis to grant it. |
| Complete mediation | Apply the same authorization policy at every entry point to a protected operation. |
| Open design | Minimize reliance on keeping the design secret and focus on managing actual secrets. |
| Separation of privilege | Consider independent conditions or approvers for especially sensitive operations. |
| Least privilege | Grant a user, process, or job only the resources and operations it needs. |
| Least common mechanism | Reduce shared mechanisms and state that can create unintended information flows among users. |
| Psychological acceptability | Make normal security procedures easy to understand and follow. |
| Validate inputs at trust boundaries | Check the format, range, and domain meaning of external data at the processing boundary. |
| Context-appropriate output handling | Keep data separate from syntax interpreted as HTML, queries, or commands. |
| Secure secret lifecycle management | Define how credentials are issued, stored, scoped, rotated, and retired, and what related activity is recorded. |
| Data minimization and retention | Set the fields and retention periods needed for a purpose and review additional collection at each processing stage. |
| Defense in depth | Check whether controls rely on the same assumptions and whether one remains effective when another fails. |
| Verify dependency and build provenance | Track the versions, origins, and integrity of released components so vulnerabilities can be addressed. |

Sources · [Saltzer and Schroeder on protection design](https://web.mit.edu/saltzer/www/publications/protection/Basic.html) · [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [NIST Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) · [W3C Privacy Principles](https://www.w3.org/TR/privacy-principles/)

<a id="principle.interaction"></a>
## Human interaction

| Principle | How to apply it |
|---|---|
| Visibility of system status | Tell users what is in progress and report success or failure when that information becomes useful. |
| Use the user's language and workflow | Use the terms and sequence familiar to users from their actual work in screens and messages. |
| User control and undo | Let users stop or cancel an action they started by mistake and reverse it where possible. |
| Consistency and conventions | Use consistent names and behavior for equivalent features and follow conventions familiar in the user's environment. |
| Error prevention | Catch invalid input or states early and explain the consequences of high-impact actions in advance. |
| Recognition over recall | Keep the meaning and state of choices visible so users can make decisions without memorizing earlier screens. |
| Efficiency for different experience levels | Keep a usable path for beginners and let experienced users complete repeated tasks in fewer steps. |
| Prioritize essential information | Put the information people need to decide and act ahead of secondary content. |
| Explain errors and recovery options | Explain what an error means and what the user can do next. |
| Contextual help | Offer help at the point where the user needs it to finish the task. |
| Perceivable | Make content and state available through usable senses and assistive technologies. |
| Operable | Enable navigation and interaction through supported input methods, including the keyboard. |
| Understandable | Present meanings and the results of actions in a predictable way. |
| Robust | Expose semantics and state so user agents and assistive technologies can interpret them reliably. |
| Separate locale and language concerns | Specify where display language, dates, number formats, time zones, and other locale-specific choices are applied. |

Sources · [Nielsen's usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) · [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [W3C introduction to internationalization](https://www.w3.org/International/questions/qa-i18n)

<a id="principle.performance"></a>
## Performance and resources

| Principle | How to apply it |
|---|---|
| Measurement-driven optimization | Measure bottlenecks on paths that matter to users and compare before and after under the same conditions. |
| Time and space complexity | Check whether computation, memory, and I/O stay manageable at the expected input sizes. |
| Examine latency distributions | Track the share and latency of slow requests alongside the average to understand the user experience. |
| Bound resource usage | Limit the memory, connections, and costs that large inputs, excessive parallelism, or growing queues can consume. |
| Exploit locality | Keep data used together close and look for ways to reduce transfer costs on repeated access. |
| Define cache freshness | Specify cache keys, sources of truth, invalidation conditions, and how long stale data is acceptable. |
| Evaluate cost and benefit | Specify what should improve among throughput, cost, response times, and accuracy, and which trade-offs are acceptable. |

Sources · [CS2023 on algorithms and systems](https://csed.acm.org/final-report/) · [Google SRE on monitoring and latency](https://sre.google/sre-book/monitoring-distributed-systems/) · [AWS on caching strategies](https://aws.amazon.com/builders-library/caching-challenges-and-strategies/)

<a id="principle.verification"></a>
## Verification of correctness

| Principle | How to apply it |
|---|---|
| Limits of test evidence | Base conclusions on the conditions actually checked. Be specific about which inputs and states the evidence covers. |
| Risk-based verification | When there are many possible combinations, prioritize checks by the impact and likelihood of failure. |
| Early verification | Review expected behavior and ambiguous requirements before implementation, while changes are inexpensive. |
| Defect clustering | Examine boundaries that attract defects and changes when deciding where to invest more verification effort. |
| Renew tests over time | Update coverage for new boundaries and operating conditions that repeated checks may miss. |
| Verification suited to the context | Combine code review, tests, and runtime observations based on user impact, recoverability, and cost. |
| Validate the business outcome | Check that the implementation meets the requirements and that those requirements solve the intended problem. |
| Reproducible verification | Identify the inputs, settings, timing, and external dependencies that affect the result. |
| Verify boundaries and failures | Check normal values alongside boundary values, unsupported states, authorization denials, and external failures. |
| Verify contracts and integration | Check individual behavior and verify that connected components honor their contracts through real entry points. |
| Regression verification | Keep a small reproducible case that detects a recurrence when important behavior or a fixed defect is affected by a later change. |
| Independent basis for expected results | Derive expected results from requirements, examples, or verifiable properties so the checks can catch errors in the implementation's calculation. |

Sources · [ISTQB Foundation Level syllabus](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf) · [IEEE SWEBOK on software testing and quality](https://ieeecs-media.computer.org/media/education/swebok/swebok-v4.pdf)

<a id="principle.delivery"></a>
## Deployment and operations

| Principle | How to apply it |
|---|---|
| Small changes and quick feedback | Keep changes small enough to explain, verify, and reverse. |
| Separate configuration from code | Identify where environment-specific settings come from and verify that the same code runs across environments. |
| Reproducible builds and execution | Trace how source code, dependencies, configuration, and artifacts are connected and recreate the same conditions when needed. |
| Progressive rollout | Observe a new version with limited exposure and define when to expand it. |
| Reversibility and recovery paths | Before deployment, verify when and how to roll back or roll forward code and data changes. |
| Observability | Collect signals that link symptoms users experience to internal requests and jobs. |
| Service-level objectives (SLOs) | Define reliability targets that matter to users and the metrics that guide changes and operations. |
| Actionable alerts | Connect the observed symptom and its impact to a place where someone can start investigating and responding. |
| Automate repetitive operations | Turn repeated manual procedures that can be verified into reproducible operations. |
| Record change intent and contracts | Record the reasons and impact of significant changes and update affected contracts and architecture documentation alongside the code. |

Sources · [Google Engineering Practices on small changes](https://google.github.io/eng-practices/review/developer/small-cls.html) · [The Twelve-Factor App](https://12factor.net/) · [Google SRE on monitoring](https://sre.google/sre-book/monitoring-distributed-systems/) · [Google SRE Workbook on canarying releases](https://sre.google/workbook/canarying-releases/) · [ADACA manifest](../../standard/manifest.yaml)

<a id="principle.models"></a>
## Model and AI systems

| Principle | How to apply it |
|---|---|
| Define the problem and evaluation criteria first | Identify outcomes that matter to users and compare against a simple baseline. |
| Independent training and evaluation | Check whether examples used to select a model could leak into an independent evaluation and inflate reported performance. |
| Representative evaluation and impact assessment | Evaluate cases that reflect real conditions, including groups and situations where errors have different effects. |
| Traceable evidence and explicit uncertainty | Track the evidence used for an output and the origin of model and configuration choices. Decide how to respond when evidence is limited. |
| Separate prediction from authority to act | Validate the model's proposed results and assign the authority and boundaries for external changes in the surrounding program. |
| Meaningful human intervention | Give people a way to review, correct, stop, or contest decisions with significant effects. |
| Monitor operating conditions and quality drift | Observe whether differences between actual inputs and training or evaluation inputs affect performance after deployment. |
| Verify component and end-to-end quality | Check model outputs and the final results of the entire flow, including retrieval, input transformation, execution, and error reporting. |
| Safe failure handling | Reduce the scope of the operation or hand off to a verifiable fallback when conditions fall outside the supported range. |

Sources · [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) · [Google Rules of ML](https://developers.google.com/machine-learning/rules-of-ml) · [Microsoft Guidelines for Human–AI Interaction](https://www.microsoft.com/en-us/research/project/guidelines-for-human-ai-interaction/)
