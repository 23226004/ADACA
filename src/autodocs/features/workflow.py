"""L2 — 선택한 작업 조건에 맞는 검토 항목과 인계 근거를 읽기 전용으로 제공한다."""
from __future__ import annotations

from datetime import date

from autodocs.features import work_documents
from autodocs.foundation import AutodocsError, ManifestInvalid, Snapshot
from autodocs.platform import guides


def _summary_text(rows: dict) -> str:
    return "\n".join(rows[field] for field in ("instruction", *guides.SUMMARY_ROWS))


def summary_labels(manifest: dict) -> str:
    """파일을 열 수 없는 첫 질문에도 포인터에서 행 이름을 확인할 수 있다."""
    summary = manifest["workflow"].get("work_summary")
    if not summary:
        return ""
    return " / ".join(" · ".join(summary[lang][key].partition(" — ")[0] for key in guides.SUMMARY_ROWS)
                      for lang in guides.LANGUAGES)


def summary_instructions(manifest: dict) -> str:
    """첫 질문 전에 언어가 정해지지 않은 세션과 프로젝트 컨텍스트에 같은 규칙을 제공한다."""
    summary = manifest["workflow"].get("work_summary")
    if not summary:
        return ""
    return "\n".join(["[workflow.work_summary] Use only the reply language.",
                      *(_summary_text(summary[lang]) for lang in guides.LANGUAGES)])


def _conditions(items: dict, reviews: list[str]) -> list[dict]:
    rows = []
    for key, item in items.items():
        if not any(key.startswith(prefix + ".") for prefix in reviews):
            continue
        principles = [p for p in item.links if p.startswith("principle.")]
        branches = [p.replace("principle.", "map.", 1) for p in principles]
        rows.append({"id": key, "review": item.text, "principles": principles, "branches": branches,
                     "references": {k: items[k].ref for k in [key, *branches, *principles]}})
    return rows


def document_instructions(manifest: dict, snapshot: Snapshot | None = None) -> str:
    if "work_documents" not in manifest["workflow"]:
        return ""
    lines = ["[workflow.work_documents]"]
    if snapshot is not None:
        lines.append(f"next_title_prefix: `{work_documents.next_prefix(manifest, snapshot, date.today())}`")
    lines.extend(work_documents.instructions(manifest, lang)["instruction"] for lang in guides.LANGUAGES)
    return "\n".join(lines)


def describe(manifest: dict, tool: str, lang: str, context: str | None = None, stage: str | None = None,
             *, snapshot: Snapshot | None = None) -> dict:
    workflow = manifest["workflow"]
    adapter = manifest["adapters"].get(tool, {})
    if adapter.get("status") != "available" or "workflow" not in adapter:
        raise ManifestInvalid(f"{tool} 워크플로를 제공하지 않는 표준입니다")
    if context and context not in workflow.get("contexts", {}):
        raise ManifestInvalid(f"제공하지 않는 작업 조건: {context}")
    result = {"edition": manifest["standard"].get("edition", "adaca"), "version": manifest["standard"]["version"],
              "tool": tool, "language": lang,
              "context": context, "assessment": "unverified"}
    try:
        items = guides.index(manifest)[lang]
    except (AutodocsError, OSError, UnicodeError) as exc:
        return dict(result, stages=[], diagnostic=str(exc), next="CHECK")
    done = workflow["definition_of_done"]
    if adapter["workflow"] != done["guide"]:
        raise ManifestInvalid(f"adapters.{tool}.workflow와 완료 기준이 다릅니다")
    selected = workflow["contexts"].get(context, {})
    result.update(guide_root=str(guides.location(manifest)), completion=items[done["guide"]].text,
                  revisit=done["revisit"], evidence=selected.get("evidence", []))
    if spec := workflow.get("work_documents"):
        info = work_documents.instructions(manifest, lang, stage)
        info["reference"] = items[spec["guide"]].ref
        if snapshot is not None:
            info["next_title_prefix"] = work_documents.next_prefix(manifest, snapshot, date.today(), stage)
        result["work_documents"] = info
    result["stages"] = []
    if summary := workflow.get("work_summary"):
        result["work_summary"] = {**summary[lang], "reference": items[summary["guide"]].ref}
    if selected:
        result["condition"] = items[selected["condition"]].text
    for name in guides.STAGES:
        if stage and name != stage:
            continue
        spec = workflow["stages"][name]
        row = selected.get("stages", {}).get(name, {})
        guide = items[spec["guide"]]
        reviews = [*spec["reviews"], *([row["review"]] if row else [])]
        branches = row.get("branches", [])
        principles = sorted({key for branch in branches for key in items[branch].links})
        refs = [guide.anchor, *reviews, *branches, *principles, done["guide"]]
        if selected:
            refs.append(selected["condition"])
        handoff = items[row["review"]].text if row else guide.text
        result["stages"].append({
            "stage": name, "verb": spec["verb"], "actions": spec["actions"],
            "documents": {field: {k: manifest["docs"]["types"][k]["path"] for k in spec[field]}
                          for field in ("read", "read_related") if field in spec},
            "reviews": reviews, "branches": branches, "principles": principles,
            "handoff": handoff.strip("| ").split("|")[-1].strip(),
            "conditions": [] if selected else _conditions(items, reviews),
            "references": {key: items[key].ref for key in refs},
        })
    # 항목 조회와 CLI 통과만으로 업무 결과가 증명되지는 않는다.
    if stage in ("PLAN", "DESIGN", "DO"):
        result["next"] = guides.STAGES[guides.STAGES.index(stage) + 1]
    else:
        result["next"] = done["revisit"]["insufficient_evidence"]
    return result


def text(view: dict) -> str:
    label = "미확인" if view["language"] == "ko" else "Unverified"
    if "diagnostic" in view:
        return f"{label} — {view['diagnostic']}"
    lines = [view["guide_root"], view.get("condition", "")]
    if docs := view.get("work_documents"):
        lines.append(docs["instruction"])
        if "stage" in docs:
            lines.append(f"{docs['stage']} · {docs['path']}")
        if "next_title_prefix" in docs:
            lines.append("next_title_prefix: " + docs["next_title_prefix"])
    for row in view["stages"]:
        lines.extend([f"{row['stage']} · {row['verb']}", row["handoff"], *row["references"].values()])
        lines.extend(c["id"] + " " + c["review"] for c in row["conditions"])
    lines.extend([view["completion"], f"{label} → {view['next']}"])
    if "work_summary" in view:
        lines.append(_summary_text(view["work_summary"]))
    return "\n".join(lines)
