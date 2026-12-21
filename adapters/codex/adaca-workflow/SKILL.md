---
name: adaca-workflow
description: Explain or apply ADACA and its engineering and UI/UX principles. Use for every task in ADACA projects, including brief questions without tools, and when the user requests or tests ADACA. End task replies with one 📊 ADACA 작업 요약 or 📊 ADACA Work Summary in the reply language.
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
Before editing, consult the selected version's project context or `work_documents.instruction`. Prefer the selected `guide_root` over links to a newer checkout.

If a prior decision record is required, save it in a separate operation, then read it back. Start with the read if an existing decision still applies. Wait for the verified path and decision before issuing the first dependent edit. Never batch the record and dependent changes in one patch or parallel calls. On failure, hold dependent edits until verification succeeds. Reverting a premature edit does not satisfy this ordering.

When a fix could affect both a value and its display, callers, stored data or boundary behavior, apply these checks in the requested order.

- **Before editing** (`review.do.logic`), reproduce the failure first if requested. Identify the behavior to change and the values to preserve from the request, an applicable decision or the project's requirements. Read the relevant requirement and acceptance criteria before choosing where to fix the issue unless already established. If missing or conflicting evidence would change the fix, pause the edit and ask.
- **After editing** (`review.check.all`), rerun the original tests. Match assertions to both changed and preserved behavior. For uncovered conditions only, use a boundary input that distinguishes the fixes and check both values directly. A one-off check is enough. Record the source, input, expected and actual values in the existing report or reply. Report blocked checks as unverified separately from passing tests. Continue CHECK for missing evidence and return to DO for a mismatch.

When the selected standard declares `workflow.work_documents`, finish the reads, tests and restores needed for this document before requesting its number. From the project immediately before saving a new file, run `autodocs workflow --tool codex --lang ko --stage PLAN --json` with the actual stage. Check the selected version, stage, `work_documents.path` and `work_documents.next_title_prefix` together. Save with that prefix in the next call. If another tool intervenes, the local date changes or a new file is still needed after resuming, repeat the lookup once ready. On failure or incomplete results, hold the save without guessing.

Keep the original date, number and stage on revisions and translations. After the last edit, reread each saved file and verify its path and H1. Run `autodocs check`. For a C12 duplicate, preserve existing files and translations. Only if you can identify your own new file, refresh its number, correct that file alone, reread and recheck. When the selected title format includes STAGE, apply `work_summary.documents` to that H1. If the rule requires a verbatim label, copy everything after the daily number and its separator, including the round. Compare each final link with its own file. Identify the current stage separately from the next action.

Use the selected standard's `workflow.work_summary` on every final reply, including simple questions without tool calls. Follow the localized `work_summary` returned by the workflow command or already supplied in project context. Use one block even if several instructions request it. Preserve strict output formats such as JSON only. Apply `work_summary.used` to actual decisions, deliverables and independent checks. Group supporting work with its stage as directed. Preserve returns independently of document count. Check `work_summary.next` against the outcome. When requesting input, say what you need and what you will do once it arrives. The CLI's top-level `next` is a lookup hint. For older pins, follow their own guide.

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
- For a stage record, follow the selected title format, e.g. **`YYYY-MM-DD · NN · PLAN · Title`**. Keep **`YYYY-MM-DD · NN · Title`** for general documents or pins without stage labels. Assign dates using the user's working time zone. Only for older standards without a work document policy, check opening H1s across the workspace's `docs/` and use the next number after the highest for that date, starting at `01`. Translations share a number, revisions retain the original date and number, and document identifiers such as `PROP-` and `ADR-` stay in the title. Verify the saved location and title and link to the file in the response. [Document locations and titles](../../../docs/guides/engineering-workflow.en.md#where-to-save-and-how-to-title-work-documents)

## Apply the relevant stage

1. Honor the user's scope. State the current stage when it helps the user follow the work. For a planning or design request, provide decisions and planned checks for the requested stages. For implementation, use existing work records and test results when available.
2. Choose principles from the actual change conditions. A change can involve several conditions, such as user-facing state, authorization, persisted data, and retries. Use the relevant rows to turn each principle into an observable result.
3. Carry decisions forward. PLAN states the goal and acceptance criteria. DESIGN defines the responsibilities, states, or contracts and how to verify them. DO implements the decisions. CHECK records verified behavior and remaining gaps. ANALYSIS decides whether to close the work, return to a stage, or capture a reusable lesson.
4. State what was observed and what still needs verification. For UI/UX, compare alternatives when choices affect the user's task and use the planned interaction evidence at CHECK. Whether the user asks for a brief plan or a completed implementation, keep the record proportional to the change.
5. When a response ends at the user's requested stage or progress depends on their input, put the next stage and concrete action in the summary's **Next** row. Ask directly for the decision or input needed, including available choices and what the answer enables. Continue authorized work yourself and close completed work with its result and evidence. [Handoff guidance](../../../docs/guides/engineering-workflow.en.md#tell-the-user-what-happens-next)

## Report the result

For an ordinary reply when no lookup is possible, lead with the result and material findings. After a Markdown divider add one compact **📊 ADACA Work Summary** block. Use **📊 ADACA 작업 요약** for Korean replies and the matching labels below. [Summary format](../../../docs/guides/engineering-workflow.en.md#workflow.summary)

- **✅ Used / 적용** — Follow the selected summary rule for the work performed and its results.
- **⏭️ Skipped / 생략** — If a relevant stage or check was omitted, give the task-specific reason.
- **📄 Documents / 문서** — Always include this row when you create or update a work document, even if the reply already links to it. Put a link to the saved file in this row. Omit the row when no work document changed.
- **💡 Next / 다음** — Use the selected handoff rule when work or a decision remains.

Use one short line per applicable row. Keep a small task to the meaningful operations and checks. Report verification failures as findings, and planned actions as next steps.
