"""L2 — 확정된 경로에서 문서와 포인터 본문을 만든다. 프로젝트에는 쓰지 않는다."""
from __future__ import annotations

import posixpath
from datetime import date
from string import Template
from urllib.parse import quote

from autodocs.features.checks.docs import missing_sections
from autodocs.foundation import ManifestInvalid, Profile, ProjectLayout
from autodocs.platform import standard


def substitutions(manifest: dict, profile: Profile, paths: ProjectLayout) -> dict[str, str]:
    return {
        "project_name": profile.name,
        "project_kind": profile.kind,
        "language": profile.language,
        "standard_version": manifest["standard"]["version"],
        "date": date.today().isoformat(),
        "context_path": paths.doc_paths["project_context"],
        "layer_dirs": "\n".join(f"- {lid}: `{d}/`" for lid, d in paths.layer_dirs.items()),
    }


def _link(origin: str, target: str, directory: bool = False) -> str:
    rel = posixpath.relpath(target, posixpath.dirname(origin) or ".")
    if directory:
        rel += "/"
    return f"[`{rel}`]({quote(rel)})"


def _references(types: dict, paths: ProjectLayout, key: str) -> dict[str, str]:
    origin = paths.doc_paths[key]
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


def _render(manifest: dict, rel: str, subs: dict[str, str]) -> str:
    path = standard.template_path(manifest, rel)
    if path not in manifest.inputs:
        raise ManifestInvalid(f"지문에 포함되지 않은 템플릿입니다: {path}")
    tpl = Template(manifest.inputs[path].decode("utf-8"))
    # 치환한 프로젝트 이름이나 셸 변수($HOME)를 미정의 템플릿 변수로 오인하지 않는다.
    names = {m["named"] or m["braced"] for m in tpl.pattern.finditer(tpl.template)}
    missing = sorted(k for k in names if k and k[0].islower() and k not in subs)
    if missing:
        raise ManifestInvalid(f"{path} — 미치환 변수 {', '.join(missing)} 의 이름을 확인하세요")
    return tpl.safe_substitute(subs)


def document(manifest: dict, paths: ProjectLayout, key: str, subs: dict[str, str]) -> str:
    docs = manifest["docs"]
    spec = docs["types"][key]
    values = subs | _references(docs["types"], paths, key)
    if spec["format"] == "openapi":
        values["openapi_version"] = spec["openapi_version"]
    text = _render(manifest, spec["template"], values)
    if missing := missing_sections(text, spec, docs["section_heading_depth"]):
        raise ManifestInvalid(f"{spec['template']} — docs.types.{key}.sections 필수 제목 누락: {', '.join(missing)}")
    return text


def pointer(manifest: dict, subs: dict[str, str]) -> str:
    rel = manifest["docs"]["pointer_template"]
    text = _render(manifest, rel, subs)
    if subs["context_path"] not in text:
        raise ManifestInvalid(f"{rel} — 프로젝트 컨텍스트를 가리키도록 $context_path 를 넣으세요")
    return text
