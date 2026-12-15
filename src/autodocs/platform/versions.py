"""L1 — 로컬 배포판 선택과 내용 지문. 마커의 식별자는 경로로 해석하지 않는다."""
from __future__ import annotations

import hashlib
from pathlib import Path

from autodocs.foundation import AutodocsError, ManifestInvalid, PathEscape, StandardRef, norm_rel, safe_path
from autodocs.platform import guides, standard, yaml_io

INDEX = "versions/index.yaml"


def identity(data: dict) -> tuple[str, str]:
    # edition을 도입하기 전 단일 파일은 원본 배포판으로 읽는다.
    edition, version = data.get("edition", "adaca"), data.get("version")
    if not all(isinstance(v, str) and v.strip() and v == v.strip() for v in (edition, version)):
        raise ManifestInvalid("standard.edition과 standard.version에는 비어 있지 않은 문자열을 지정하세요")
    return edition, version


def marker_path(manifest: dict) -> str:
    try:
        rel = norm_rel(manifest["compliance"]["marker"]["path"])
    except (KeyError, TypeError, PathEscape) as exc:
        raise ManifestInvalid(f"{standard.source_path(manifest, 'compliance')} — compliance.marker.path 오류") from exc
    if not rel:
        raise ManifestInvalid("compliance.marker.path에 마커 경로를 지정하세요")
    return rel


def index_entries(default: dict, rows: object) -> dict[tuple[str, str], dict]:
    """색인 생성·배포·실행에서 기본판을 포함한 키 유일성과 상대 경로를 확인한다."""
    path = Path(default["_dir"]) / INDEX
    current = identity(default["standard"])
    if not isinstance(rows, list):
        raise ManifestInvalid(f"{path} — versions 목록이 필요합니다")
    entries = {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or not {"edition", "version", "path"} <= row.keys():
            raise ManifestInvalid(f"{path} — versions[{i}]에 edition, version, path가 필요합니다")
        key = identity(row)
        if key == current or key in entries:
            raise ManifestInvalid(f"{path} — versions[{i}] 중복: {key}")
        if not norm_rel(row["path"]):
            raise ManifestInvalid(f"{path} — versions[{i}].path에 표준 디렉터리를 지정하세요")
        entries[key] = row
    return entries


def verify_support(default: dict, entries: dict[tuple[str, str], dict]) -> None:
    """배포 시 색인을 독립적인 지원 약속과 대조한다. 재생성으로 기존 지문을 바꿀 수 없다."""
    edition, _ = identity(default["standard"])
    for version, digest in default["standard"].get("supported_versions", {}).items():
        key = edition, version
        if key not in entries:
            raise ManifestInvalid(f"{INDEX} — 지원 버전 누락: {key}")
        if entries[key].get("digest") != digest:
            raise ManifestInvalid(f"{INDEX} — {key} 지문이 standard.supported_versions와 다릅니다")


def read_index(default: dict, *, optional: bool = False) -> dict[tuple[str, str], dict]:
    path = safe_path(Path(default["_dir"]), INDEX)
    if not path.exists() and not path.is_symlink():
        if optional:
            return {}
        raise ManifestInvalid(f"로컬 색인이 없습니다: {path}")
    if not path.is_file():
        raise ManifestInvalid(f"로컬 색인이 일반 파일이 아닙니다: {path}")
    return index_entries(default, yaml_io.load(path, manifest=True).get("versions"))


def load_archive(default: dict, rel: str) -> standard.Manifest:
    root = Path(default["_dir"])
    target = safe_path(root, rel)
    if target.resolve() == root:
        raise ManifestInvalid(f"{INDEX}에서 기본판을 다시 참조할 수 없습니다")
    model = standard.load_manifest(target)
    if marker_path(model) != marker_path(default):
        raise ManifestInvalid(f"{rel}의 compliance.marker.path가 기본판과 다릅니다: {marker_path(model)}")
    return model


def _guides(root: Path, folder: str):
    """배포본에 동봉한 가이드만 포함한다. 디렉터리 링크는 순환할 수 있다."""
    directory = safe_path(root, folder)
    if not directory.exists():
        return
    if directory.is_symlink() or not directory.is_dir():
        raise ManifestInvalid(f"가이드 디렉터리 오류: {directory}")
    for child in directory.iterdir():
        rel = child.relative_to(root).as_posix()
        path = safe_path(root, rel)
        if path.is_dir():
            yield from _guides(root, rel)
        elif path.suffix.lower() == ".md":
            yield rel


def fingerprint(manifest: standard.Manifest) -> StandardRef:
    """파싱한 YAML 원본과 실제 템플릿·가이드의 정렬된 상대 경로 및 SHA-256을 묶는다."""
    root = Path(manifest["_dir"])
    docs = manifest["docs"]
    resources = {doc["template"] for doc in docs["types"].values()}
    resources.add(docs["pointer_template"])
    resources.update(_guides(root, "guides"))
    resources.update(_guides(root, "docs/guides"))
    hashes = {}
    for name in (standard.MANIFEST, *manifest.sources.values()):
        hashes[name] = hashlib.sha256(manifest.inputs[root / name]).digest()
    for rel in sorted(resources):
        path = safe_path(root, rel)
        if not path.is_file():
            raise ManifestInvalid(f"표준 파일이 없습니다: {path}")
        raw = manifest.inputs[path] if norm_rel(rel) in hashes else path.read_bytes()
        hashes[norm_rel(rel)] = hashlib.sha256(raw).digest()
        manifest.inputs[path] = raw  # 생성 시 지문을 확인한 바이트를 그대로 사용한다.
    # 소스·플러그인(docs/guides)과 휠(guides), 이전 버전(guides)의 논리 경로를 일치시킨다.
    if "guides" in manifest["workflow"]:
        directory = guides.location(manifest)
        for paths in manifest["workflow"]["guides"].values():
            for rel in paths.values():
                path = safe_path(directory, rel)
                if path.is_file():
                    if path not in manifest.inputs:
                        manifest.inputs[path] = path.read_bytes()
                    hashes["guides/" + rel] = hashlib.sha256(manifest.inputs[path]).digest()
    digest = hashlib.sha256()
    for name, value in sorted(hashes.items()):
        digest.update(name.encode("utf-8") + b"\0" + value)
    return StandardRef(*identity(manifest["standard"]), digest.hexdigest())


def resolve(default: standard.Entry, wanted: tuple[str, str], expected: str | None) -> tuple[standard.Manifest, StandardRef]:
    """색인의 경로와 실제 표준의 식별자, 고정 마커 경로, 내용 지문을 함께 대조한다."""
    base = default.manifest
    indexed = None
    supported = None
    try:
        current = identity(base["standard"])
        if current == wanted:
            selected = default.complete()
        else:
            row = read_index(base).get(wanted)
            if row is None:
                raise ManifestInvalid(f"{INDEX}에 해당 배포판과 버전이 없습니다")
            selected = load_archive(base, row["path"])
            indexed = row.get("digest")
            if wanted[0] == current[0]:
                # 기본판 전체를 읽지 않고 선택한 판의 지원 지문만 확인한다.
                pins = base["standard"].get("supported_versions", {})
                if not isinstance(pins, dict):
                    raise ManifestInvalid("standard.supported_versions는 매핑이어야 합니다")
                if wanted[1] in pins:
                    supported = pins[wanted[1]]
                    if not isinstance(supported, str):
                        raise ManifestInvalid(f"standard.supported_versions[{wanted[1]}] 지문 오류")
        if identity(selected["standard"]) != wanted:
            raise ManifestInvalid(f"{INDEX}와 실제 표준의 식별자가 다릅니다: {identity(selected['standard'])}")
        ref = fingerprint(selected)
        for source, value in ((INDEX, indexed), ("standard.supported_versions", supported),
                              ("standard_digest", expected)):
            if value is not None and value != ref.digest:
                raise ManifestInvalid(f"{source} SHA-256 지문 불일치 (기대 {value}, 실제 {ref.digest})")
        return selected, ref
    except (AutodocsError, UnicodeError, OSError) as exc:
        message = (f"표준 {wanted[0]} {wanted[1]} 적용 불가 — {exc}. "
                   f"원본 묶음을 복원하거나 --standard <표준 디렉터리>로 해당 버전을 지정하세요.")
        if isinstance(exc, PathEscape):
            raise PathEscape(message) from exc
        raise ManifestInvalid(message) from exc
