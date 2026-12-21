"""L1 — manifest 구조 검증. 로드 직후 한 번 실행되어 이후 코드가 KeyError/ValueError 로 죽지 않게 한다.

외부 스키마 라이브러리 없이 필요한 만큼만 검사한다. 오류는 모두 ManifestInvalid 로 모아 한 번에 보고.
"""
from __future__ import annotations

import re

from autodocs.foundation import ManifestInvalid, PathEscape, Severity, norm_rel
from autodocs.platform.guides import validate_workflow

_SEVERITY = tuple(level.value for level in Severity)
_REQUIREMENT = ("required", "conditional", "optional")
_FORMAT = ("markdown", "markdown+mermaid", "openapi")
_STATES = ("new", "legacy", "partial", "compliant")
_PROFILE_TYPES = ("string", "enum", "bool")
_WHEN = re.compile(r"project_profile\.(\w+)\s*==\s*(true|false)")


def _validate_profile(schema: object, errs: list[str]) -> dict:
    if not isinstance(schema, dict):
        errs.append("project_profile.schema 는 매핑이어야 합니다")
        return {}
    for field, spec in schema.items():
        path = f"project_profile.schema.{field}"
        if not isinstance(spec, dict) or spec.get("type") not in _PROFILE_TYPES:
            errs.append(f"{path}.type 은 {sorted(_PROFILE_TYPES)} 중 하나")
            continue
        if field in ("standard_version", "standard_edition", "standard_digest"):
            if spec["type"] != "string" or "default" in spec:
                errs.append(f"{path} 는 기본값 없는 문자열이어야 합니다")
            if field != "standard_version" and spec.get("required"):
                errs.append(f"{path} 는 기존 마커와 호환되도록 선택 필드로 선언하세요")
        if spec["type"] == "enum" and not isinstance(spec.get("values"), list):
            errs.append(f"{path}.values 는 목록")
        if "required" in spec and not isinstance(spec["required"], bool):
            errs.append(f"{path}.required 는 bool 이어야 함")
        default_type = bool if spec["type"] == "bool" else str
        if "default" in spec and not isinstance(spec["default"], default_type):
            errs.append(f"{path}.default 는 {spec['type']} 이어야 함")
    for key in ("name", "kind", "language", "layout_preset", "standard_version"):
        if key not in schema:
            errs.append(f"project_profile.schema.{key} 누락")
    return schema


def parse_when(expr: object) -> tuple[str, bool]:
    """검증과 조건 평가가 같은 문법을 쓴다."""
    match = _WHEN.fullmatch(expr.strip()) if isinstance(expr, str) else None
    if not match:
        raise ManifestInvalid(f"{expr!r} 대신 project_profile.<field> == true 또는 false 를 사용하세요")
    field, expected = match.groups()
    return field, expected == "true"


def _validate_when(spec: dict, schema: dict, path: str, errs: list[str]) -> None:
    if spec.get("requirement") != "conditional":
        if "when" in spec:
            errs.append(f"{path}.when 은 conditional 문서에만 지정하세요")
        return
    try:
        field, _ = parse_when(spec.get("when"))
    except ManifestInvalid as exc:
        errs.append(f"{path}.when — {exc}")
        return
    target = schema.get(field)
    source = f"{path}.when → project_profile.schema.{field}"
    if not isinstance(target, dict) or target.get("type") != "bool":
        errs.append(f"{source} — 스키마에 선언된 bool 필드를 사용하세요")
    elif target.get("required") is not True and "default" not in target:
        errs.append(f"{source} — 선택 필드에는 bool 기본값(default)이 필요합니다")


def _validate_checks(checks: object, types: dict, errs: list[str]) -> None:
    if not isinstance(checks, list) or not checks:
        errs.append("compliance.checks 에 검사 목록을 한 개 이상 선언하세요")
        return
    seen_ids: set[str] = set()
    for index, spec in enumerate(checks):
        path = f"compliance.checks[{index}]"
        if not isinstance(spec, dict):
            errs.append(f"{path} 는 id와 name을 가진 매핑이어야 합니다")
            continue
        if not all(isinstance(spec.get(k), str) and spec[k].strip() for k in ("id", "name")):
            errs.append(f"{path} 의 id와 name은 비어 있지 않은 문자열이어야 합니다")
            continue
        cid = spec["id"]
        if cid in seen_ids:
            errs.append(f"{path}.id 중복: {cid}")
        seen_ids.add(cid)
        if spec.get("severity", "error") not in _SEVERITY:
            errs.append(f"{path}.severity 는 {sorted(_SEVERITY)} 중 하나여야 합니다")
        if "applies_to" in spec:
            targets = spec["applies_to"]
            if not isinstance(targets, list) or not targets:
                errs.append(f"{path}.applies_to 에 대상 문서 목록을 지정하세요")
                continue
            for key in targets:
                if not isinstance(key, str) or key not in types:
                    errs.append(f"{path}.applies_to 에 알 수 없는 문서: {key}")


def validate(m: dict, *, sources: dict[str, str] | None = None) -> None:
    errs: list[str] = []
    need = lambda d, key, path: (errs.append(f"{path}.{key} 누락") or False) if key not in d else True  # noqa: E731

    def typed(d, key, t, path):
        if key in d and not isinstance(d[key], t):
            errs.append(f"{path}.{key} 는 {getattr(t, '__name__', t)} 이어야 함 (실제 {type(d[key]).__name__})")

    def path_key(value, key):
        try:
            rel = norm_rel(value)
        except PathEscape as exc:
            errs.append(f"{key} — {exc}")
            return None
        if not rel:
            errs.append(f"{key} 에 비어 있지 않은 상대 경로를 지정하세요")
        return rel

    for k in ("standard", "project_profile", "scan", "docs", "structure", "workflow", "compliance", "adapters"):
        need(m, k, "manifest")
        typed(m, k, dict, "manifest")
    if errs:
        raise ManifestInvalid("manifest 최상위 키 오류: " + ", ".join(errs))

    # standard
    need(m["standard"], "version", "standard")
    typed(m["standard"], "version", str, "standard")   # YAML 1.0 → float 이 되면 profile 검증이 실패한다
    for field in ("edition", "version"):
        value = m["standard"].get(field, "adaca" if field == "edition" else "")
        if not isinstance(value, str) or not value or value.strip() != value:
            errs.append(f"standard.{field} 에 비어 있지 않은 문자열을 지정하세요")

    supported = m["standard"].get("supported_versions", {})
    if not isinstance(supported, dict):
        errs.append("standard.supported_versions는 이전 버전과 SHA-256 지문의 매핑입니다")
    else:
        for version, digest in supported.items():
            if (not isinstance(version, str) or not version or version.strip() != version
                    or version == m["standard"].get("version")):
                errs.append(f"standard.supported_versions에 기본판과 다른 이전 버전을 지정하세요: {version!r}")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                errs.append(f"standard.supported_versions[{version!r}]의 SHA-256 지문이 올바르지 않습니다")

    schema = _validate_profile(m["project_profile"].get("schema"), errs)

    # scan
    sc = m["scan"]
    if not isinstance(sc.get("skip_dirs"), list):
        errs.append("scan.skip_dirs 는 목록")
    if not isinstance(sc.get("source_ext"), dict) or not all(str(e).startswith(".") for e in sc.get("source_ext", {})):
        errs.append("scan.source_ext 는 {'.ext': language} 매핑")
    need(sc, "keep_file", "scan")
    typed(sc, "keep_file", str, "scan")
    keep = sc.get("keep_file")
    if isinstance(keep, str) and keep:
        if path_key(keep, "scan.keep_file") != keep or "/" in keep:
            errs.append("scan.keep_file 은 디렉터리 없는 파일 이름이어야 합니다")
    typed(sc, "index_files", list, "scan")

    # docs.types
    types = m["docs"].get("types")
    if not isinstance(types, dict):
        errs.append("docs.types 는 매핑이어야 합니다")
        types = {}
    if "project_context" not in types:
        errs.append("docs.types.project_context 필수 (포인터 파일의 목적지)")
    depth = m["docs"].get("section_heading_depth")
    if type(depth) is not int or not 1 <= depth <= 6:
        errs.append("docs.section_heading_depth 는 1~6 사이 정수")
    path_key(m["docs"].get("pointer_template"), "docs.pointer_template")
    paths = {}
    for key, spec in types.items():
        p = f"docs.types.{key}"
        if not isinstance(key, str) or not key.strip():
            errs.append(f"{p} 의 문서 키는 비어 있지 않은 문자열이어야 합니다")
        if not isinstance(spec, dict):
            errs.append(f"{p} 는 매핑")
            continue
        if key == "project_context" and spec.get("requirement") != "required":
            errs.append(f"{p}.requirement 는 포인터 대상이므로 required 로 지정하세요")
        for f in ("title", "path", "format", "template", "requirement"):
            need(spec, f, p)
            typed(spec, f, str, p)
        typed(spec, "purpose", str, p)
        typed(spec, "context_note", str, p)
        path_key(spec.get("template"), f"{p}.template")
        rel = path_key(spec.get("path"), f"{p}.path")
        if rel:
            if rel in paths:
                errs.append(f"{p}.path 와 {paths[rel]}.path 에 같은 경로 {rel} 중복")
            paths[rel] = p
            if "{" in rel and (spec.get("requirement") != "optional" or key == "project_context"):
                errs.append(f"{p}.path 에 단일 파일 경로를 지정하세요")
        for field in ("sections", "must_contain", "must_have"):
            values = spec.get(field, [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
                errs.append(f"{p}.{field} 는 문자열 목록")
        if spec.get("format") == "openapi":
            for f in ("openapi_version", "must_have"):
                need(spec, f, p)
            typed(spec, "openapi_version", str, p)
        if spec.get("requirement") not in _REQUIREMENT:
            errs.append(f"{p}.requirement 는 {sorted(_REQUIREMENT)} 중 하나")
        _validate_when(spec, schema, p, errs)
        if spec.get("format") not in _FORMAT:
            errs.append(f"{p}.format 은 {sorted(_FORMAT)} 중 하나")

    # structure
    st = m["structure"]
    layers = st.get("layers")
    if not isinstance(layers, list) or not all(isinstance(l, dict) and isinstance(l.get("id"), str) for l in layers):
        layers = []
    ids = [l.get("id") for l in layers]
    if not ids or len(set(ids)) != len(ids):
        errs.append("structure.layers 는 고유한 id 를 가진 목록")
    for l in layers:
        for f in ("id", "name", "role"):
            need(l, f, f"structure.layers[{l.get('id')}]")
        if not isinstance(l.get("role"), list) or not all(isinstance(v, str) for v in l["role"]):
            errs.append(f"structure.layers[{l.get('id')}].role 는 문자열 목록")
    presets = st.get("presets")
    if not isinstance(presets, dict):
        presets = {}
    if "generic" not in presets:
        errs.append("structure.presets.generic 필수")
    preset_schema = schema.get("layout_preset")
    if isinstance(preset_schema, dict):
        default = preset_schema.get("default", "generic")
        if not isinstance(default, str) or default not in presets:
            errs.append(f"project_profile.schema.layout_preset.default 에 등록된 프리셋을 지정하세요: {default!r}")
    for name, p in presets.items():
        if not isinstance(p, dict) or not isinstance(p.get("layer_dirs"), dict):
            errs.append(f"structure.presets.{name}.layer_dirs 는 매핑")
            continue
        if set(p["layer_dirs"]) != set(ids):
            errs.append(f"structure.presets.{name}.layer_dirs 키가 layers id {ids} 와 다름")
        seen = set()
        for lid, raw in p["layer_dirs"].items():
            key = f"structure.presets.{name}.layer_dirs.{lid}"
            rel = path_key(raw, key)
            if rel and (rel in seen or re.search(r"[{}]", rel.replace("{Name}", "").replace("{package}", ""))):
                errs.append(f"{key} 경로 중복 또는 잘못된 치환 변수: {rel}")
            seen.add(rel)
        if not isinstance(p.get("import_roots"), list):
            errs.append(f"structure.presets.{name}.import_roots 는 목록")
        for f in ("aliases",):
            typed(p, f, dict, f"structure.presets.{name}")
        for f in ("entry_dirs", "languages", "default_for", "discouraged_for"):
            typed(p, f, list, f"structure.presets.{name}")
    rules = st["dependency_rules"].get("allowed") if isinstance(st.get("dependency_rules"), dict) else None
    if not isinstance(rules, list):
        errs.append("structure.dependency_rules.allowed 는 목록")
    else:
        for r in rules:
            if (not isinstance(r, dict) or r.get("from") not in ids or not isinstance(r.get("to", []), list)
                    or any(t not in ids for t in r.get("to", []))):
                errs.append(f"structure.dependency_rules.allowed 에 알 수 없는 계층 id: {r}")
    if not isinstance(st.get("top_level"), dict):
        errs.append("structure.top_level 는 매핑")
    else:
        for k, v in st["top_level"].items():
            path_key(k, f"structure.top_level[{k}]")
            if not isinstance(v, dict) or v.get("requirement") not in _REQUIREMENT:
                errs.append(f"structure.top_level[{k}] 는 {{requirement: ...}} 매핑")

    # compliance
    c = m["compliance"]
    for f in ("marker", "code_detection", "adopt_plan", "input_error_id", "pointer_max_lines", "states", "checks"):
        need(c, f, "compliance")
    path_key(c["marker"].get("path") if isinstance(c.get("marker"), dict) else None, "compliance.marker.path")
    path_key(c.get("adopt_plan"), "compliance.adopt_plan")
    typed(c, "pointer_max_lines", int, "compliance")
    for f in ("adopt_plan", "input_error_id", "override_log"):
        typed(c, f, str, "compliance")
    need(c, "override_log", "compliance")
    cd = c["code_detection"] if isinstance(c.get("code_detection"), dict) else {}
    for f in ("source_dirs", "exclude_dirs", "min_source_files"):
        need(cd, f, "compliance.code_detection")
    typed(cd, "source_dirs", list, "compliance.code_detection")
    typed(cd, "exclude_dirs", list, "compliance.code_detection")
    typed(cd, "min_source_files", int, "compliance.code_detection")
    states = c["states"] if isinstance(c.get("states"), dict) else {}
    for s in _STATES:
        if not isinstance(states.get(s), dict) or not isinstance(states[s].get("next"), str):
            errs.append(f"compliance.states.{s}.next 는 문자열 필수")
    _validate_checks(c.get("checks"), types, errs)
    if "work_documents" in m["workflow"]:
        path_key(m["docs"].get("root"), "docs.root")

    try:
        validate_workflow(m["workflow"], types)
    except (ManifestInvalid, PathEscape) as exc:
        errs.append(f"workflow.stages — {exc}")

    # adapters
    for name, ad in (m.get("adapters") or {}).items():
        if not isinstance(ad, dict) or "pointer_file" not in ad:
            errs.append(f"adapters.{name}.pointer_file 누락")
        elif ad["pointer_file"] is not None:
            path_key(ad["pointer_file"], f"adapters.{name}.pointer_file")

    if errs:
        details = []
        for error in errs:
            source = (sources or {}).get(error.partition(".")[0])
            details.append(f"{source} — {error}" if source else error)
        raise ManifestInvalid("manifest 검증 실패:\n  - " + "\n  - ".join(details))
