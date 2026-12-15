"""L2 — 색인 생성과 패키징에 공통으로 적용하는 표준 묶음 검증."""
from __future__ import annotations

from autodocs.features import checks, render
from autodocs.foundation import ManifestInvalid, StandardRef
from autodocs.platform import guides, standard, versions


def validate_bundle(model: standard.Manifest) -> tuple[StandardRef, dict]:
    """검사 등록과 실제 배포 바이트를 확인한다. 이전 표준에는 가이드 선언이 없을 수 있다."""
    try:
        checks.bind(model)
        ref = versions.fingerprint(model)
        render.validate_templates(model)
        index = guides.references(guides.index(model)) if "guides" in model["workflow"] else {}
    except ManifestInvalid as exc:
        edition, version = versions.identity(model["standard"])
        raise ManifestInvalid(f"{edition} {version} — {exc}") from exc
    return ref, index
