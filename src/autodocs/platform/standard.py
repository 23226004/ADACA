"""L1 — 표준(SSOT) 위치 결정 및 로드.

우선순위:
  1. --standard (명시) — 없으면 오류. 폴백하지 않는다.
  2. AUTODOCS_STANDARD_DIR 환경변수 — 없으면 오류. 폴백하지 않는다.
  3. 소스 체크아웃: <repo>/standard
  4. 패키지 동봉본: autodocs/standard (빌드 시 force-include 로 복사됨)
명시된 경로가 틀렸는데 조용히 기본값으로 떨어지면, 사용자는 커스텀 표준을 쓴다고 믿은 채 다른 규칙으로 검사받는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from autodocs.foundation import AutodocsError, ManifestInvalid, StandardNotFound, norm_rel, safe_path
from autodocs.platform.manifest_schema import validate
from autodocs.platform.yaml_io import load

MANIFEST = "manifest.yaml"
_SECTIONS = ("docs", "structure", "compliance", "workflow", "adapters")


class Manifest(dict):
    """두 파일 형식 모두 같은 매핑을 제공한다. 진단용 출처는 규칙 키와 분리한다."""

    def __init__(self, data: dict):
        super().__init__(data)
        self.sources: dict[str, str] = {}
        self.inputs: dict[Path, bytes] = {}


def source_path(manifest: dict, key: str) -> Path:
    return Path(manifest.get("_dir", ".")) / getattr(manifest, "sources", {}).get(key, MANIFEST)


def locate(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return _must(explicit, "--standard")
    env = os.environ.get("AUTODOCS_STANDARD_DIR")
    if env:
        return _must(Path(env), "AUTODOCS_STANDARD_DIR")
    for c in (Path(__file__).resolve().parents[3] / "standard", Path(__file__).resolve().parents[1] / "standard"):
        if (c / MANIFEST).is_file():
            return c
    raise StandardNotFound("standard/manifest.yaml 을 찾을 수 없습니다. --standard 또는 AUTODOCS_STANDARD_DIR 를 지정하세요.")


def _must(d: Path, origin: str) -> Path:
    if not (d / MANIFEST).is_file():
        raise StandardNotFound(f"{origin}={d} 에 {MANIFEST} 이 없습니다.")
    return d.resolve()


def _references(m: Manifest) -> dict:
    if "schema_version" not in m:
        if "sections" in m:
            raise ManifestInvalid("sections 참조에는 schema_version: 2 를 지정하세요")
        return {}
    version = m.pop("schema_version")
    if type(version) is not int or version != 2:
        raise ManifestInvalid(f"지원하지 않는 schema_version: {version!r}. --standard 로 호환되는 표준을 지정하세요")
    extra = m.keys() - {"standard", "project_profile", "scan", "sections"}
    if extra:
        raise ManifestInvalid(f"형식 2에서는 인라인 영역·추가 키를 제거하세요: {', '.join(map(str, extra))}")
    refs = m.pop("sections", None)
    if not isinstance(refs, dict) or set(refs) != set(_SECTIONS):
        raise ManifestInvalid(f"sections 에 {', '.join(_SECTIONS)} 다섯 경로만 선언하세요 (입력: {refs!r})")
    return refs


def _read_sections(path: Path, m: Manifest, refs: dict) -> None:
    seen = {p.stat() for p in m.inputs}
    for key in refs:
        rel = refs[key]
        try:
            target = safe_path(path.parent, rel)
            if not target.is_file():
                raise ManifestInvalid("존재하는 YAML 파일을 지정하세요")
            info = target.stat()
            if any(os.path.samestat(info, previous) for previous in seen):
                raise ManifestInvalid("중복·순환 참조입니다. 서로 다른 영역 파일을 지정하세요")
            seen.add(info)
            data = load(target, manifest=True, capture=m.inputs)
            if not data or data.keys() & {"sections", "schema_version", *_SECTIONS}:
                raise ManifestInvalid("중첩 참조나 영역 이름으로 감싸지 말고 영역의 본문을 직접 선언하세요")
        except (AutodocsError, OSError, UnicodeError) as exc:
            raise ManifestInvalid(f"sections.{key} ({rel!r}) — {exc}") from exc
        m.sources[key] = norm_rel(rel)
        m[key] = data


def _normalize_legacy(m: Manifest) -> None:
    """동일한 구형 중복 선언만 합친다. 분리 형식에서는 소유자가 한 곳이어야 한다."""
    st = m["structure"]
    documents = {norm_rel(spec["path"]): key for key, spec in m["docs"]["types"].items()}
    for path, spec in list(st["top_level"].items()):
        key = documents.get(norm_rel(path))
        if key is None:
            continue
        if m.sources or path.endswith("/") or spec["requirement"] != m["docs"]["types"][key]["requirement"]:
            raise ManifestInvalid(f"{source_path(m, 'structure')} structure.top_level[{path}] 중복 또는 충돌 — "
                                  f"{source_path(m, 'docs')} docs.types.{key}.path 에만 선언하세요")
        del st["top_level"][path]
    generic = st["presets"]["generic"]["layer_dirs"]
    for layer in st["layers"]:
        lid = layer["id"]
        if "dir" not in layer:
            continue
        if m.sources or norm_rel(layer["dir"]) != norm_rel(generic[lid]):
            raise ManifestInvalid(f"{source_path(m, 'structure')} structure.layers[{lid}].dir 중복 또는 충돌 — "
                                  f"structure.presets.generic.layer_dirs.{lid} 에만 선언하세요")
        del layer["dir"]


@dataclass
class Entry:
    """버전 선택에 필요한 진입점과 마커 선언만 먼저 읽는다."""

    manifest: Manifest
    remaining: dict | None

    def complete(self) -> Manifest:
        m = self.manifest
        if self.remaining is None:
            return m
        path = Path(m["_dir"]) / MANIFEST
        try:
            _read_sections(path, m, self.remaining)
            validate(m, sources=m.sources)
            _normalize_legacy(m)
            self.remaining = None
        except (AutodocsError, OSError, UnicodeError) as exc:
            raise ManifestInvalid(f"{path} — {exc}") from exc
        return m


def read_entry(standard_dir: Path) -> Entry:
    path = safe_path(standard_dir, MANIFEST)
    try:
        if not path.is_file():
            raise ManifestInvalid("일반 파일이 아닙니다")
        m = Manifest({})
        m.update(load(path, manifest=True, capture=m.inputs))
        refs = _references(m)
        if refs:
            _read_sections(path, m, {"compliance": refs.pop("compliance")})
        m["_dir"] = str(path.parent)
        return Entry(m, refs)
    except (AutodocsError, OSError, UnicodeError) as exc:
        raise ManifestInvalid(f"{path} — {exc}") from exc


def load_manifest(standard_dir: Path) -> Manifest:
    return read_entry(standard_dir).complete()


def template_path(manifest: dict, rel: str) -> Path:
    """템플릿은 standard_dir 아래만 허용 (심링크는 목적지가 그 안일 때만). manifest 의 template: 값도 신뢰하지 않는다."""
    return safe_path(Path(manifest["_dir"]), rel)
