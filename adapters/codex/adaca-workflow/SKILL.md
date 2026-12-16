---
name: adaca-workflow
description: Explain or apply the ADACA five-stage workflow and its software and UI/UX principles. Use when the user asks how to use ADACA, requests it for a task, selects this skill, or wants to test the workflow.
---

# ADACA workflow

ADACA stands for **Align, Design, Act, Check, Analyze**. The five verbs correspond to the stages in the [common workflow](../../../docs/guides/engineering-workflow.en.md#stages-and-completion-criteria).

| ADACA verb | Stage |
|---|---|
| Align | PLAN |
| Design | DESIGN |
| Act | DO |
| Check | CHECK |
| Analyze | ANALYSIS |

When asked how to use ADACA, give the full name and stage mapping. Explain that the user can select `$adaca-workflow` or ask to work with ADACA in plain language. Give a ready-to-use prompt that fits the current project and shows how to request a stage.

## Find the references

<!-- workflow-lookup -->
Use the [stage definitions](../../../standard/sections/workflow.yaml) from the selected standard. Set `ADACA_ROOT` to the checkout three levels above the resolved skill directory. From the target project, look up the stages and evidence for a retry (`review.retry`) with

```sh
sh "$ADACA_ROOT/bin/py.sh" "$ADACA_ROOT/bin/autodocs" --root "$PWD" workflow --tool codex --lang ko --context retry --json
```

Use `--lang en` for English. Omit `--context retry` for general work and choose applicable conditions. Resolve the returned references under `guide_root`, including the principle map. Use the selected version throughout. Missing guidance or CLI checks alone leave the business outcome unverified. Record the stage, item ID, judgment, evidence and next action in the target project. Apply `workflow.completion` only after verifying acceptance evidence and resolving P0 and P1 issues.
For a proposed abstraction, dependency or process, or on an explicit overengineering request, use `--context overengineering` when the selected standard provides it. Compare the simplest option against the same acceptance criteria, including required safeguards. Record keep, simplify or defer with evidence and a trigger to reconsider. Use the existing summary for small changes. Keep earlier project pins on their own guidance.
<!-- /workflow-lookup -->

Resolve this `SKILL.md` to its real filesystem path before following the relative links. A user-level skill folder can be a symlink. Its target is in the ADACA checkout under `adapters/codex/adaca-workflow/`. The ADACA checkout supplies the guidance. The current project supplies the work, its constraints, and its verification commands.

- Read the [common workflow](../../../docs/guides/engineering-workflow.md) for **PLAN → DESIGN → DO → CHECK → ANALYSIS** and the handoff expected at each stage.
- Read the relevant stage sections of [Applying Engineering Principles by Stage](../../../docs/guides/applying-engineering-principles.md) to connect work conditions to principles, review questions, and evidence. Consult the [principles catalog](../../../docs/guides/software-engineering-principles-catalog.md) for definitions when needed.
- For work that changes a user flow, screen, visual treatment, or interaction, also read the relevant sections of [UI/UX Design Principles by Work Stage](../../../docs/guides/ui-ux-design-principles.md). For English work, the corresponding references use the `.en.md` suffix.
- Follow the target project's own instructions and adopted standards. In projects already using autodocs, use the project's documented `audit` and `check` entry points where appropriate.

## Save work documents

- Save new work documents under the **target workspace's `docs/`**. Check existing files of the same document type and follow their directory and filename pattern, even when it is only evident from the files. For example, if PLAN files use `docs/NN-<task>-plan.md`, keep that pattern and advance the project's filename sequence independently of the daily number in the H1. Use `docs/tasks/<task>/<stage>.md` only when the project has no established pattern for that document type. Update existing canonical files in place.
- Title new documents **`YYYY-MM-DD · NN · Title`** using the user's working time zone. Before writing, check document titles (the opening H1 in Markdown) across the workspace's `docs/` and use the next number after the highest for that date, starting at `01`. Translations share a number, revisions retain the original date and number, and document identifiers such as `PROP-` and `ADR-` stay in the title. Verify the saved location and title and link to the file in the response. [Document locations and titles](../../../docs/guides/engineering-workflow.en.md#where-to-save-and-how-to-title-work-documents)

## Apply the relevant stage

1. Honor the user's scope. State the current stage when it helps the user follow the work. For a planning or design request, provide decisions and planned checks for the requested stages. For implementation, use existing work records and test results when available.
2. Choose principles from the actual change conditions. A change can involve several conditions, such as user-facing state, authorization, persisted data, and retries. Use the relevant rows to turn each principle into an observable result.
3. Carry decisions forward. PLAN states the goal and acceptance criteria. DESIGN defines the responsibilities, states, or contracts and how to verify them. DO implements the decisions. CHECK records verified behavior and remaining gaps. ANALYSIS decides whether to close the work, return to a stage, or capture a reusable lesson.
4. State what was observed and what still needs verification. For UI/UX, compare alternatives when choices affect the user's task and use the planned interaction evidence at CHECK. Whether the user asks for a brief plan or a completed implementation, keep the record proportional to the change.
5. When a response ends at the user's requested stage or progress depends on their input, put the next stage and concrete action in the summary's **Next** row. Ask directly for the decision or input needed, including available choices and what the answer enables. Continue authorized work yourself and close completed work with its result and evidence. [Handoff guidance](../../../docs/guides/engineering-workflow.en.md#tell-the-user-what-happens-next)

## Report the result

Lead with the result and material verification findings. Separate it with a Markdown rule and end each task reply with one compact **📊 ADACA Work Summary** block. Use **📊 ADACA 작업 요약** for Korean replies and the matching labels below. [Summary format](../../../docs/guides/engineering-workflow.en.md#adaca-work-summary-format)

- **✅ Used / 적용** — Name the operations, workflow stages, or checks actually performed.
- **⏭️ Skipped / 생략** — If a relevant stage or check was omitted, give the task-specific reason.
- **📄 Documents / 문서** — Always include this row when you create or update a work document, even if the reply already links to it. Put a link to the saved file in this row. Omit the row when no work document changed.
- **💡 Next / 다음** — Give the concrete next action or decision when one remains or would help the user continue.

Use one short line per applicable row. Keep a small task to the meaningful operations and checks. Report verification failures as findings, and planned actions as next steps.
