"""L2 — 확정된 경로에서 문서와 포인터 본문을 만든다. 프로젝트에는 쓰지 않는다."""
from __future__ import annotations

import posixpath
from datetime import date
from string import Template
from urllib.parse import quote

from autodocs.features import layout, workflow
from autodocs.features.checks.docs import missing_sections
from autodocs.foundation import ManifestInvalid, Profile, ProjectLayout, norm_rel
from autodocs.platform import standard


def substitutions(manifest: dict, profile: Profile, paths: ProjectLayout) -> dict[str, str]:
    return {
        "project_name": profile.name,
        "project_kind": profile.kind,
        "language": profile.language,
        "standard_version": manifest["standard"]["version"],
        "date": date.today().isoformat(),
        "context_path": paths.doc_paths["project_context"],
        "work_summary": workflow.summary_instructions(manifest),
        "work_documents": workflow.document_instructions(manifest),
        "summary_labels": workflow.summary_labels(manifest),
        "layer_dirs": "\n".join(f"- {lid}: `{d}/`" for lid, d in paths.layer_dirs.items()),
    }


def _link(origin: str, target: str, directory: bool = False) -> str:
    rel = posixpath.relpath(target, posixpath.dirname(origin) or ".")
    if directory:
        rel += "/"
    return f"[`{rel}`]({quote(rel)})"


def _references(types: dict, paths: ProjectLayout, key: str) -> dict[str, str]:
    # ADR 등 파일명이 정해지지 않은 문서도 선언한 디렉터리에서 링크를 계산한다.
    origin = paths.doc_paths.get(key) or norm_rel(types[key]["path"])
    links = {"marker_link": _link(origin, paths.marker)}
    rows, notes = [], []
    for other, spec in types.items():
        if other == key:
            continue
        if other in paths.required_keys:
            link = _link(origin, paths.doc_paths[other])
        elif other in paths.optional_dirs:
            link = _link(origin, paths.optional_dirs[other], directory=True)
        else:
            links[f"{other}_link"] = ""
            continue
        links[f"{other}_link"] = link
        rows.append(f"| {spec['title']} | {link} | {spec.get('purpose', '')} |")
        if note := spec.get("context_note"):
            notes.append("- " + note.replace("{link}", link))
    return dict(links, document_index="\n".join(rows), context_notes="\n".join(notes))


def _render(manifest: dict, rel: str, subs: dict[str, str], field: str, *, required: str | None = None) -> str:
    path = standard.template_path(manifest, rel)
    if path not in manifest.inputs:
        raise ManifestInvalid(f"지문에 포함되지 않은 템플릿입니다: {path}")
    tpl = Template(manifest.inputs[path].decode("utf-8"))
    # 치환한 프로젝트 이름이나 셸 변수($HOME)를 미정의 템플릿 변수로 오인하지 않는다.
    names = {m["named"] or m["braced"] for m in tpl.pattern.finditer(tpl.template)}
    missing = sorted(k for k in names if k and k[0].islower() and k not in subs)
    if missing:
        raise ManifestInvalid(f"{path} — {field} 미치환 변수 {', '.join(missing)} 의 이름을 확인하세요")
    if required and required not in names:
        raise ManifestInvalid(f"{rel} — {field}에 ${required} 변수를 넣으세요")
    return tpl.safe_substitute(subs)


def document(manifest: dict, paths: ProjectLayout, key: str, subs: dict[str, str]) -> str:
    docs = manifest["docs"]
    spec = docs["types"][key]
    values = subs | _references(docs["types"], paths, key)
    if spec["format"] == "openapi":
        values["openapi_version"] = spec["openapi_version"]
    text = _render(manifest, spec["template"], values, f"docs.types.{key}")
    if missing := missing_sections(text, spec, docs["section_heading_depth"]):
        raise ManifestInvalid(f"{spec['template']} — docs.types.{key}.sections 필수 제목 누락: {', '.join(missing)}")
    return text


def pointer(manifest: dict, subs: dict[str, str], *, require_variable: bool = False) -> str:
    rel = manifest["docs"]["pointer_template"]
    text = _render(manifest, rel, subs, "docs.pointer_template", required="context_path" if require_variable else None)
    if subs["context_path"] not in text:
        raise ManifestInvalid(f"{rel} — 프로젝트 컨텍스트를 가리키도록 $context_path 를 넣으세요")
    return text


def validate_templates(manifest: standard.Manifest) -> None:
    """지문에 포함된 모든 문서를 메모리에서 렌더링한다. 조건·선택 여부로 거르지 않는다."""
    paths = layout.resolve(manifest, None)
    sample = Profile(name="project", kind="example", language="example",
                     standard_version=manifest["standard"]["version"])
    subs = substitutions(manifest, sample, paths)
    entry = pointer(manifest, subs, require_variable=True)
    if subs["summary_labels"] and entry.count(subs["summary_labels"]) != 1:
        raise ManifestInvalid("docs.pointer_template에 $summary_labels를 한 번 넣으세요")
    for key in manifest["docs"]["types"]:
        text = document(manifest, paths, key, subs)
        if key == "project_context" and subs["work_summary"] and text.count(subs["work_summary"]) != 1:
            raise ManifestInvalid("docs.types.project_context에 $work_summary를 한 번 넣으세요")
        if key == "project_context" and subs["work_documents"] and text.count(subs["work_documents"]) != 1:
            raise ManifestInvalid("docs.types.project_context에 $work_documents를 한 번 넣으세요")
