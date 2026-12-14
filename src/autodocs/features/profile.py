"""L2 — `.standard/project.yaml` 읽기/검증/쓰기. 스키마는 manifest.project_profile.schema 가 정의한다."""
from __future__ import annotations

from dataclasses import asdict, fields
from pathlib import Path

from autodocs.foundation import Profile, ProfileInvalid, Snapshot, norm_rel
from autodocs.platform import fs, yaml_io

_KNOWN = {f.name for f in fields(Profile)} - {"extra"}
_TYPES = {"string": str, "enum": str, "bool": bool}


def marker_rel(manifest: dict) -> str:
    return norm_rel(manifest["compliance"]["marker"]["path"])


def load(manifest: dict, snapshot: Snapshot) -> Profile | None:
    rel = marker_rel(manifest)
    if not snapshot.has_file(rel):
        return None
    return from_dict(manifest, yaml_io.loads(snapshot.read(rel), where=rel))


def select(manifest: dict, root: Path, requested: Profile, snapshot: Snapshot | None = None) -> Profile:
    """재실행 시 마커를 보존하고 그 선택값으로 누락분만 복구한다."""
    rel = marker_rel(manifest)
    path = fs.safe_path(root, rel)
    if not path.exists() and not path.is_symlink():
        return requested
    if not path.is_file():
        raise ProfileInvalid(f"프로젝트 마커가 일반 파일이 아닙니다: {path}")
    if snapshot is not None and snapshot.has_file(rel):
        return from_dict(manifest, yaml_io.loads(snapshot.read(rel), where=str(path)))
    return from_dict(manifest, yaml_io.load(path))


def from_dict(manifest: dict, raw: dict) -> Profile:
    schema = manifest["project_profile"]["schema"]
    missing = [k for k, s in schema.items() if s.get("required") and k not in raw]
    if missing:
        raise ProfileInvalid(f"project.yaml 필수 항목 누락: {', '.join(missing)}")
    data: dict = {}
    for k, s in schema.items():
        if k not in raw:
            if "default" in s:
                data[k] = s["default"]
            continue
        v = raw[k]
        want = _TYPES.get(s.get("type", "string"), str)
        if not isinstance(v, want) or (want is str and isinstance(v, bool)):
            raise ProfileInvalid(f"project.yaml {k}: {s.get('type')} 이어야 함, 실제 {type(v).__name__}")
        if s.get("type") == "enum" and v not in s["values"]:
            raise ProfileInvalid(f"project.yaml {k}={v!r} 는 허용값 {s['values']} 에 없습니다")
        data[k] = v
    presets = manifest["structure"].get("presets", {})
    if data.get("layout_preset", "generic") not in presets:
        raise ProfileInvalid(f"project.yaml layout_preset={data.get('layout_preset')!r} 는 presets 에 없습니다 ({', '.join(presets)})")
    known = {k: v for k, v in data.items() if k in _KNOWN}
    # 확장 필드의 스키마 기본값도 조건 평가와 마커 저장에 사용한다.
    extra = {k: v for k, v in (raw | data).items() if k not in _KNOWN}
    return Profile(**known, extra=extra)


def render(profile: Profile) -> str:
    """다른 출력물과 함께 쓰기 전에 직렬화를 마친다."""
    data = asdict(profile)
    data.update(data.pop("extra"))
    return yaml_io.dumps(data)
