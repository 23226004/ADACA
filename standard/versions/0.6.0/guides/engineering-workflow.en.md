# 2026-12-10 · 04 · ADACA Common Engineering Workflow

[한국어](engineering-workflow.md) · English

Review draft · 2026-12-10

ADACA stands for **Align, Design, Act, Check, Analyze**. The common sequence is **PLAN → DESIGN → DO → CHECK → ANALYSIS**. At each stage, review the perspectives relevant to the work and record the decisions and evidence the next stage needs. Use the work's responsibilities, state, inputs, and potential failure impact to find the principles that apply. [Map of software engineering principles](software-engineering-principles-map.en.md)

## Stages and completion criteria

| ADACA | Stage | Key question | Handoff |
|---|---|---|---|
| <a id="workflow.plan"></a>**A** · Align | [PLAN](applying-engineering-principles.en.md#plan) | What problem should we solve, what is in scope, and how will we judge success? | Scope, acceptance criteria, current state, key assumptions, and risks |
| <a id="workflow.design"></a>**D** · Design | [DESIGN](applying-engineering-principles.en.md#design) | What structure and behavior will meet the criteria, and how will we verify them? | Decisions about responsibilities, state, contracts, and failure handling, plus verification scenarios and a list of code smells |
| <a id="workflow.do"></a>**A** · Act | [DO](applying-engineering-principles.en.md#do) | Does the change implement the design, and have we addressed the issues found during implementation? | Implementation and affected documentation, evidence from individual changes, and deviations from the design |
| <a id="workflow.check"></a>**C** · Check | [CHECK](applying-engineering-principles.en.md#check) | Does the actual result meet PLAN's acceptance criteria and DESIGN's guarantees? | Results and reproducible evidence for each criterion, unverified items, and finding severity |
| <a id="workflow.analysis"></a>**A** · Analyze | [ANALYSIS](applying-engineering-principles.en.md#analysis) | Why did we get this result, and should we close the work, revise it, or follow up? | Decision to close or revisit, causes and impact, and criteria to reuse |

When a change calls for new structure, use the [overengineering review](applying-engineering-principles.en.md#review.overengineering). One line of reasoning in the existing summary is enough for a small change. File and layer counts alone cannot establish overengineering.

```mermaid
flowchart LR
    P[PLAN] --> D[DESIGN]
    D --> O[DO]
    O --> C[CHECK]
    C --> A[ANALYSIS]
    A -->|Redefine goal, scope, or success criteria| P
    A -->|Revise the design| D
    A -->|Fix the implementation| O
    A -->|Gather more verification evidence| C
    A -->|Acceptance criteria met| E[Complete]
```

## Review from multiple perspectives

- Consider purpose and scope, responsibilities and dependencies, state and authorization, performance and failure, user experience and operations, and verification evidence. Select the checks that apply to the work. For example, examine sampling bias and statistical power in an experiment, or user flows and accessibility in a UI change.
- Record `stage / item ID / perspective / assessment / evidence / next action` in an existing issue, work note, or pull request. Mark assessments `pass`, `action required`, `unverified`, or `not applicable`. Explain important cases marked unverified or not applicable. For a small change, the decisions and evidence for all stages can fit in one record.
- Classify findings by likely impact. **P0** covers serious problems such as unauthorized access, major data damage, or service disruption. **P1** covers broken acceptance criteria, contracts, or important responsibility boundaries. **P2** covers matters of preference or presentation that leave behavior and guarantees intact. From the second review onward, focus on resolving P0 and P1 findings. Resolve applicable P0 and P1 findings before proceeding to implementation or closing the work. Use ANALYSIS to route findings from CHECK to the stage that can address them.

## Where to save and how to title work documents

<a id="workflow.documents"></a>Save new work documents **under `docs/` in the target workspace**. Inspect the target project's guidance and documentation layout before writing. Read reference material from the installed ADACA skill and choose output paths relative to the workspace where the task is being done.

| Document purpose | Default location |
|---|---|
| Requirements and architecture | Canonical documents in `docs/requirements/` and `docs/architecture/` |
| API and database design | Canonical documents in `docs/api/` and `docs/database/` |
| Change proposals and decisions | `docs/proposals/` and `docs/adr/` |
| Project context and release notes | `docs/context/` and `docs/releases/` |
| Guides reused across tasks | `docs/guides/` |
| Task-stage artifacts without a defined location | `docs/tasks/<task>/<stage>.md` |

Look for existing files of the same document type and follow the target project's directory and filename pattern. For example, if PLAN files use `docs/NN-<task>-plan.md`, advance the project's filename sequence and assign the daily H1 sequence separately. Update existing canonical documents in place. When there is no established pattern for the document type, keep its records together under one task folder, using names such as `docs/tasks/<task>/plan.md`, `design.md`, `check.md`, and `analysis.md`.

Start a stage document with **`# YYYY-MM-DD · NN · STAGE · Title`**. Use PLAN for goals and acceptance criteria, DESIGN for implementation choices, DO for work performed, CHECK for verification, and ANALYSIS for causes and decisions. For example, follow `# 2026-12-10 · 07 · PLAN · Order cancellation goals` with `# 2026-12-10 · 08 · DESIGN · Cancellation flow`. Keep iteration labels such as `DO 2`. General guides and reference documents retain their own titles. Use the user's working time zone for the date. Just before saving, look across the workspace's `docs/` for titles with that date and use the next number after the highest one found. For Markdown, use the opening H1 as the title. Start at `01` on a new date. Translations of the same document share the date and number. Revisions keep the original date and number. Preserve identifiers such as `PROP-` and `ADR-` in the title.

Create the documents the task calls for, verify the saved paths and titles, and link to the files in the response.

Just before saving, run `autodocs workflow --tool codex --lang en --stage PLAN --json` or use `--tool claude` from the project root. Select the stage of the document and append the title to `work_documents.next_title_prefix`. Without a stage, `<STAGE>` is a placeholder. The suggested `work_documents.next_title_prefix` uses the machine’s local date. If the user’s working date differs, check the numbers for that date. This value does not reserve a number. After a concurrent write, query again and adjust only the new document.

C12 checks the location and first-line H1 of Markdown task records and recognized stage filenames. It reports missing or unknown stages and conflicts such as DESIGN in `plan.md`. It detects duplicate numbers for a date across the documentation tree. Translations in the same directory differing only by a final `.ko` or `.en` must share their original date, number and applicable stage. Keep gaps in historical records. Run `autodocs check` and verify the actual file link after writing.

## ADACA Work Summary format

<a id="workflow.summary"></a>Lead with the result even for simple questions and replies without tools. End with exactly one **📊 ADACA Work Summary** below a Markdown divider. Honor strict output requests such as JSON only.

Codex and Claude follow `workflow.work_summary` in the selected standard. Use the reply language and one line per applicable row. Update an existing summary in place.

| Row | Content |
|---|---|
| ✅ Used | Main operations, ADACA stages, or checks actually performed |
| ⏭️ Skipped | A relevant stage or check that was skipped, with the task-specific reason |
| 📄 Documents | If you create or update a work document, include this row with a link to the saved file, even if the reply already links to it. Label each stage record, e.g. `[PLAN · Goals](path)` or `[DESIGN · Approach](path)`. |
| 💡 Next | The next action or decision, the person responsible, or a ready-to-use prompt when useful |

Include the rows that fit the task. Report verification failures as findings and put planned work under **Next**. Here is an example after cloning a repository and confirming its path.

> **📊 ADACA Work Summary**
>
> - **✅ Used** Git clone and destination check
> - **⏭️ Skipped** PLAN and DESIGN review · repository clone request
> - **💡 Next** When you start feature work, ask for a PLAN for the feature you want to add.

## Tell the user what happens next

When stopping at the requested stage or waiting for user input, use **Next** to state the next stage and action. Ask the user directly for the decision or material needed, including any available choices. If someone else owns the decision, ask the user to share that person's answer. Explain what the answer enables. ADACA continues work within the authorized scope and reports the outcome and evidence when the requested work is complete.

> **Next · DESIGN** — Tell me whether approvals are limited to team leads or also available to designated staff. I’ll use your answer to define what the approval screen shows and which authorization scenarios to verify.

## PLAN

- [ ] **Goal and scope** — Identify whose problem the change solves, what is in scope, and what counts as success. Read the project context and relevant requirements and design. Run `autodocs audit` to establish the current state.
- [ ] **Edge cases** — Could empty values, limits, duplicate requests, dependency failures, or other boundary cases change the success criteria?
- [ ] **Single source of truth** — Where are the authoritative requirements, data, and business rules? Which descriptions or assumptions conflict?
- [ ] **Measurement validity** — Apply this check to analyses and experiments.
  - Define the population, denominator, and comparison baseline. Record inclusion and exclusion criteria and how to handle missing data, including dropouts and nonresponse. Review survivorship bias and selection bias.
  - When estimating causal effects, identify the main confounders and specify how to control for them.
  - When an experiment requires a sample size calculation, set the minimum detectable effect (MDE) and target statistical power, then calculate the required sample size per group.

## DESIGN

For design changes, the source's **three or more reviews from different perspectives** are represented by the following passes. Consider the overall context in the first pass. Later passes focus on resolving P0 and P1 findings and on newly discovered impacts. Use the relevant questions for small changes within an existing design as well.

- [ ] **Pass 1 · Responsibilities and dependencies** — Have we used separation of concerns (SoC) to decide which responsibilities to separate and which functions to keep together? For code that adopts FSD, check whether a lightweight or full structure fits its scale. Review the need for public API boundaries and the adapter pattern.
- [ ] **Pass 2 · State and trust boundaries** — Have we made states and transitions explicit enough to expose an implicit state machine? Apply a Zero Trust perspective to input validation, object-level authorization to prevent IDOR, and rate limiting where appropriate.
- [ ] **Pass 3 · Data and failure handling** — Are transaction boundaries clear for changes that must succeed together? Review indexing and pagination when queries change. Define verification scenarios for failures, retries, and denied access, and identify the contracts and documents affected.
- [ ] **Inventory code smells before implementation** — Review affected paths for bloaters, circular dependencies, duplicate derived state, prop drilling, and bypassed public boundaries. Mark which findings belong in the current work and which belong in follow-up work.
  - For **bloaters**, look for long functions (Long Method), classes or components with too many responsibilities (Large Class), reliance on primitive types for key domain values (Primitive Obsession), long parameter lists (Long Parameter List), and groups of data repeatedly passed together (Data Clumps).
  - Where useful, use the AST to measure function length, parameter count, maximum nesting depth, and cyclomatic complexity. Use the measurements to identify where to review responsibilities and the risk of change more closely.

## DO

- [ ] **Small changes** — Implement one purpose at a time against the design and acceptance criteria. If a significant design decision changes, assess its impact and update DESIGN.
- [ ] **Concurrency and repeated execution** — Address race conditions, out-of-order responses, and duplicate execution. Identify where idempotency is guaranteed when it applies.
- [ ] **Request and rendering cost** — Check for N+1 queries, waterfall requests, and unnecessary re-renders. Decide whether repeated inputs or events need debouncing or throttling.
- [ ] **Data processing** — For data work, check for join fan-out and data leakage. If repeated operations are a bottleneck, compare results and costs before and after vectorization.
- [ ] **Documentation and execution evidence** — Update affected contracts and documentation to match the implementation. Record test or execution evidence for significant changes.

## CHECK

- [ ] **Acceptance and regression** — Verify PLAN's criteria through the entry points callers use. Use regression tests and branch coverage to check promised behavior on normal, boundary, and error paths.
- [ ] **Failure and resource management** — Check defensive parsing for external responses and inputs. Verify cleanup of resources such as connections, subscriptions, and timers, look for memory leaks, and exercise fallbacks such as graceful degradation and error boundaries.
- [ ] **User experience** — For UI changes, check visual hierarchy and whitespace, operability, and layout shifts (CLS) caused by long content or loading.
- [ ] **Operations and documentation consistency** — Verify that structured logging makes important results and errors traceable. Check for documentation drift across code, contracts, and documentation, and record the result of `autodocs check`.
- [ ] **Measurement evidence** — When an experiment compares multiple metrics or groups, check whether multiple testing correction is needed. Record the samples and conditions used in the comparisons.

## ANALYSIS

- [ ] **Interpret outcomes and impact** — Compare CHECK evidence with PLAN's baseline and acceptance criteria. Record intended outcomes, unexpected effects, issues introduced by the change, pre-existing issues, and anything still unverified.
- [ ] **Identify causes** — Determine whether a finding comes from the problem or scope definition, design, implementation, or verification. For measurement work, examine effect size, uncertainty, selection bias, and possible confounding. Record the evidence behind candidate explanations.
- [ ] <a id="workflow.completion"></a>**Close the work or return to a stage** — Record the evidence for completion once acceptance criteria are met and P0 and P1 findings are resolved. Return to PLAN when goals or scope change, DESIGN when responsibility, contract, or state decisions need revision, DO when the implementation diverges from the design, or CHECK when more evidence is needed. Record the conditions and owner for follow-up work.
- [ ] **Turn recurring findings into rules** — Record reusable lessons, such as recurring gaps in authorization or state transitions, with the conditions and checks that apply. Put project rules in the project context and organization-wide candidates in a proposal to change the standard.

## Worked example · Order cancellation

See the [retry and refund evidence by stage](applying-engineering-principles.en.md#review.retry)

| Stage | Decision and evidence |
|---|---|
| PLAN | Authorized users must be able to cancel eligible orders. A retry after a delayed response must leave a single cancellation entry. |
| DESIGN | Separate UI updates from the cancellation decision. If order state and history share a database, write both in one transaction. Define how to identify the same request on retry. |
| DO | Implement cancellation and check that authorization, state changes, and UI notifications follow the defined responsibility boundaries. Check the paths for duplicate execution and failed writes. |
| CHECK | Use the actual entry points to check allowed and denied requests, a retry, a failure to write history, and progress and failure states in the UI. |
| ANALYSIS | Compare the results with the requirements. If a retry adds a duplicate history entry and the design lacks a rule for repeat requests, return to DESIGN and define that rule. |

## ADACA standard and references

Link CHECK evidence and ANALYSIS decisions in the pull request. When merging and releasing, follow the existing changelog and release record procedures. [Current ADACA workflow](../../standard/manifest.yaml) · [Project context](../context/project-context.md) · [Proposal for applying design principles by context](../proposals/PROP-003-engineering-principles-by-context.md)

The review questions draw on the stage-specific lists in section 0 and decision criteria in section 10 of the user-provided vibe coding glossary. The Code Smell List-up is the final DESIGN review. ANALYSIS handles recording recurring CHECK findings as rules.
