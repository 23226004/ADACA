"""L2 — manifest + profile 로부터 "이 프로젝트에 실제로 요구되는 것"을 계산한다.

manifest 는 일반 규칙, profile 은 프로젝트 선언. 둘을 합쳐 구체 경로 목록을 만든다.
모든 함수는 순수 함수이며 디스크를 읽지 않는다. 반환하는 경로는 전부 norm_rel 을 거친 정규형이다.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from autodocs.features.profile import marker_rel
from autodocs.foundation import Context, ManifestInvalid, Profile, ProfileInvalid, ProjectLayout, norm_rel
from autodocs.platform.manifest_schema import parse_when


def resolve(manifest: dict, profile: Profile | None) -> ProjectLayout:
    types = manifest["docs"]["types"]
    layers = layer_dirs(manifest, profile)
    if len(set(layers.values())) != len(layers):
        raise ManifestInvalid(f"structure.presets 의 계층 경로가 치환 후 중복됩니다: {layers}")
    return ProjectLayout(
        doc_paths={k: path for k, spec in types.items() if (path := doc_path(spec))},
        required_keys=tuple(required_docs(manifest, profile)),
        optional_dirs={k: str(PurePosixPath(norm_rel(s["path"])).parent) for k, s in optional_docs(manifest).items()},
        required_dirs=tuple(required_dirs(manifest)),
        required_files=tuple(required_top_files(manifest)),
        layer_dirs=layers,
        pointers={k: norm_rel(ad["pointer_file"]) for k, ad in manifest["adapters"].items() if ad.get("pointer_file")},
        marker=marker_rel(manifest),
    )


def for_context(ctx: Context) -> ProjectLayout:
    """단일 검사 직접 호출도 지원한다. run_all은 모든 검사에 같은 결과를 전달한다."""
    return ctx.layout or resolve(ctx.manifest, ctx.profile)


def _when_ok(expr: str | None, profile: Profile | None) -> bool:
    """`when: project_profile.has_api == true` 형태만 지원. profile 없으면 조건부는 요구하지 않음."""
    field, expected = parse_when(expr)
    if profile is None:
        return False
    actual = profile.extra.get(field, getattr(profile, field, None))
    if not isinstance(actual, bool):
        raise ProfileInvalid(f"project.yaml {field} 값은 bool 이어야 합니다")
    return actual is expected


def required_docs(manifest: dict, profile: Profile | None) -> dict[str, dict]:
    """required + (조건 충족한) conditional 문서. {doc_key: spec}"""
    out = {}
    for key, spec in manifest["docs"]["types"].items():
        req = spec.get("requirement", "optional")
        if req == "required" or (req == "conditional" and _when_ok(spec.get("when"), profile)):
            out[key] = spec
    return out


def optional_docs(manifest: dict) -> dict[str, dict]:
    return {k: s for k, s in manifest["docs"]["types"].items() if s.get("requirement") == "optional"}


def doc_path(spec: dict) -> str | None:
    """단일 파일 문서의 정규화 경로. `{id}` 같은 placeholder 가 있으면(proposal/adr) None."""
    p = spec["path"]
    return None if "{" in p else norm_rel(p)


def top_level_dirs(manifest: dict) -> list[str]:
    return [norm_rel(p) for p in manifest["structure"]["top_level"] if p.endswith("/")]


def required_dirs(manifest: dict) -> list[str]:
    return [norm_rel(p) for p, spec in manifest["structure"]["top_level"].items()
            if p.endswith("/") and spec.get("requirement") == "required"]


def required_top_files(manifest: dict) -> list[str]:
    return [norm_rel(p) for p, spec in manifest["structure"]["top_level"].items()
            if not p.endswith("/") and spec.get("requirement") == "required"]


def preset_names(manifest: dict) -> list[str]:
    return list(manifest["structure"].get("presets", {"generic": None}))


def layer_dirs(manifest: dict, profile: Profile | None) -> dict[str, str]:
    """{L0: 'src/foundation', ...} — preset 과 placeholder 를 해석한 실제 경로.

    placeholder 는 정제된 값만 치환한다 ({package}=snake, {Name}=Pascal). 원문 name 은 경로에 넣지 않는다.
    """
    raw = preset_of(manifest, profile)["layer_dirs"]
    name = profile.name if profile else "project"
    subs = {"Name": lambda: _pascal(name), "package": lambda: _snake(name)}   # placeholder 가 실제 있을 때만 정제
    return {lid: norm_rel(_fill(path, subs)) for lid, path in raw.items()}


def layer_order(manifest: dict) -> list[str]:
    return [l["id"] for l in manifest["structure"]["layers"]]


def preset_of(manifest: dict, profile: Profile | None) -> dict:
    name = profile.layout_preset if profile else default_preset(manifest, "")
    presets = manifest["structure"]["presets"]
    if name not in presets:
        raise ProfileInvalid(f"알 수 없는 layout_preset: {name!r} (가능: {', '.join(presets)})")
    return presets[name]


def default_preset(manifest: dict, language: str) -> str:
    """언어의 기본 preset (preset.default_for). 없으면 프로필 스키마 기본값."""
    for name, p in manifest["structure"]["presets"].items():
        if language in p.get("default_for", []):
            return name
    return manifest["project_profile"]["schema"]["layout_preset"].get("default", "generic")


def preset_warning(manifest: dict, profile: Profile | None) -> str | None:
    if profile is None:
        return None
    p = preset_of(manifest, profile)
    if profile.language in p.get("discouraged_for", []):
        return (f"layout_preset={profile.layout_preset!r} 는 {profile.language} 에 권장하지 않음 "
                f"(권장: {default_preset(manifest, profile.language)}) — 표준 라이브러리 이름과 계층 디렉터리가 충돌할 수 있음")
    return None


def allowed_edges(manifest: dict) -> set[tuple[str, str]]:
    """dependency_rules.allowed → {(from, to)}. 코드는 계층 순서를 가정하지 않는다."""
    rules = manifest["structure"]["dependency_rules"]["allowed"]
    return {(r["from"], t) for r in rules for t in r.get("to", [])}


def _fill(s: str, subs: dict) -> str:
    for k, v in subs.items():
        if "{" + k + "}" in s:
            s = s.replace("{" + k + "}", v())
    if "{" in s:
        raise ManifestInvalid(f"preset 경로에 알 수 없는 placeholder: {s}")
    return s


def _snake(s: str) -> str:
    out = re.sub(r"[^a-z0-9_]+", "_", s.lower()).strip("_")
    if not out:
        raise ProfileInvalid(f"프로젝트 이름 {s!r} 에서 패키지명을 만들 수 없습니다 (영문·숫자 필요)")
    return out


def _pascal(s: str) -> str:
    out = "".join(w[0].upper() + w[1:] for w in re.split(r"[^A-Za-z0-9]+", s) if w)   # CadAddon → CadAddon, cad-addon → CadAddon
    if not out:
        raise ProfileInvalid(f"프로젝트 이름 {s!r} 에서 식별자를 만들 수 없습니다 (영문·숫자 필요)")
    return out
