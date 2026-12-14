"""L2 — 명령 하나에 사용할 표준과 프로젝트 입력을 전체 스캔 전에 한 번 결정한다."""
from __future__ import annotations

from copy import copy
from dataclasses import dataclass
from pathlib import Path

from autodocs.features import profile
from autodocs.foundation import AutodocsError, ManifestInvalid, Profile, ProfileInvalid, StandardRef, safe_path
from autodocs.platform import fs, standard, versions, yaml_io


@dataclass(frozen=True)
class Project:
    root: Path
    manifest: standard.Manifest
    ref: StandardRef
    profile: Profile | None
    marker_error: str | None

    def for_write(self, requested: Profile) -> Profile:
        if self.marker_error:
            raise ProfileInvalid(self.marker_error)
        return self.profile or requested


def _marker(root: Path, rel: str) -> dict | None:
    try:
        path = safe_path(root, rel)
        try:
            path.lstat()
        except FileNotFoundError:
            return None
        if not path.is_file():
            raise ProfileInvalid("마커가 일반 파일이 아닙니다")
        raw = yaml_io.load(path, manifest=True)
        for field in ("standard_version", "standard_edition", "standard_digest"):
            if field != "standard_version" and field not in raw:
                continue
            value = raw.get(field)
            if not isinstance(value, str) or not value or value.strip() != value:
                raise ProfileInvalid(f"{field}에 비어 있지 않은 문자열이 필요합니다")
        return raw
    except (AutodocsError, OSError, UnicodeError) as exc:
        raise ProfileInvalid(f"{rel} — {exc}") from exc


def load(default: standard.Entry | standard.Manifest, root: Path) -> Project:
    root = fs.require_dir(root, "프로젝트 루트")
    if not isinstance(default, standard.Entry):
        # 이미 로드한 표준을 받는 Python API에서도 명령마다 독립적인 입력을 사용한다.
        model = copy(default)
        model.inputs = default.inputs.copy()
        default = standard.Entry(model, None)
    base = default.manifest
    if not isinstance(base.get("standard"), dict):
        raise ManifestInvalid("manifest.yaml — standard 매핑이 필요합니다")
    wanted = versions.identity(base["standard"])
    marker = versions.marker_path(base)
    error = None
    try:
        raw = _marker(root, marker)
    except ProfileInvalid as exc:
        raw, error = None, str(exc)
    if raw is not None:
        wanted = raw.get("standard_edition", wanted[0]), raw["standard_version"]
    expected = raw.get("standard_digest") if raw is not None else None
    selected, ref = versions.resolve(default, wanted, expected)
    existing = None
    if raw is not None:
        try:
            existing = profile.from_dict(selected, raw)
        except ProfileInvalid as exc:
            error = str(exc)
    return Project(root, selected, ref, existing, error)
