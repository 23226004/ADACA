"""L2 — 검사 레지스트리. manifest.compliance.checks[].name ↔ 함수 이름으로 연결된다.

각 check 는 `(ctx: Context) -> list[Finding]` 인 순수 함수이며 Snapshot 만 본다.
실행 가능한 검사인지 먼저 확인하고 위반에만 manifest 심각도를 적용한다.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from autodocs.features import layout, work_documents
from autodocs.foundation import AutodocsError, Context, Diagnostic, Finding, ManifestInvalid, ProfileInvalid, Severity
from autodocs.platform.standard import source_path

from . import docs, meta, structure

Check = Callable[[Context], list[Finding]]

REGISTRY: dict[str, Check] = {
    "work_document_titles": work_documents.work_document_titles,
    "required_docs_present": docs.required_docs_present,
    "conditional_docs_present": docs.conditional_docs_present,
    "doc_required_sections": docs.doc_required_sections,
    "mermaid_block_present": docs.mermaid_block_present,
    "openapi_valid": docs.openapi_valid,
    "changelog_has_unreleased_or_latest": docs.changelog_has_unreleased_or_latest,
    "required_dirs_present": structure.required_dirs_present,
    "layer_dirs_present": structure.layer_dirs_present,
    "dependency_direction": structure.dependency_direction,
    "standard_version_pinned": meta.standard_version_pinned,
    "adapter_files_are_pointers": meta.adapter_files_are_pointers,
}

# applies_to를 실제로 해석하는 검사와 해당 구현이 처리할 수 있는 형식.
_TARGET_FORMAT = {
    docs.openapi_valid: "openapi",
    docs.mermaid_block_present: "markdown+mermaid",
}


def bind(manifest: dict) -> list[tuple[dict, Check]]:
    """L1 스키마 검증을 통과한 선언을 실제 검사와 연결한다."""
    source = source_path(manifest, "compliance")
    bound = []
    for spec in manifest["compliance"]["checks"]:
        fn = REGISTRY.get(spec["name"])
        where = f"{source} — compliance.checks[{spec['id']}]"
        if not callable(fn):
            raise ManifestInvalid(f"{where}.name — 미등록 검사 {spec['name']!r}. 등록된 함수명을 사용하세요")
        for key in spec.get("applies_to", []):
            target = manifest["docs"]["types"][key]
            if _TARGET_FORMAT.get(fn) != target["format"]:
                raise ManifestInvalid(f"{where}.applies_to — {spec['name']}의 검사 대상과 맞지 않는 문서 {key!r}")
        bound.append((spec, fn))
    if not bound:
        raise ManifestInvalid(f"{source} — compliance.checks 에 검사를 한 개 이상 선언하세요")
    expected = int("work_documents" in manifest["workflow"])
    if sum(fn is work_documents.work_document_titles for _, fn in bound) != expected:
        raise ManifestInvalid(f"{source} — workflow.work_documents와 work_document_titles 검사를 함께 선언하세요")
    return bound


def run_all(ctx: Context, bound: list[tuple[dict, Check]] | None = None) -> list[Finding]:
    """선언 순서대로 실행한다. 진단과 입력 오류는 위반 심각도와 구분한다."""
    out: list[Finding] = []
    if bound is None:
        bound = bind(ctx.manifest)
    try:
        ctx = replace(ctx, layout=layout.for_context(ctx))
    except ProfileInvalid as exc:
        c = ctx.manifest["compliance"]
        out.append(Finding(c["input_error_id"], Severity.ERROR, str(exc), c["marker"]["path"]))
        ctx = replace(ctx, profile=None, layout=layout.resolve(ctx.manifest, None))
    for spec, fn in bound:
        sev = Severity(spec.get("severity", "error"))
        try:
            results = fn(replace(ctx, check=spec))
        except ManifestInvalid:
            raise
        except ProfileInvalid as e:   # 프로필 유래 오류는 프로젝트의 문제 → C00 (같은 메시지는 한 번만)
            f = Finding(ctx.manifest["compliance"]["input_error_id"], Severity.ERROR, str(e), ctx.manifest["compliance"]["marker"]["path"])
            if f not in out:
                out.append(f)
            continue
        except AutodocsError as e:    # 읽기 실패·root 밖 심링크 등 대상 프로젝트의 문제 → 해당 check 의 finding
            out.append(Finding(spec["id"], Severity.ERROR, str(e)))
            continue
        for f in results:
            severity = f.severity if isinstance(f, Diagnostic) else sev
            out.append(replace(f, check_id=spec["id"], severity=severity))
    return out
