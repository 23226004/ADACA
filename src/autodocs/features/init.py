"""L2 — init/adopt의 비파괴 생성. 모든 내용을 준비한 뒤 새 파일만 쓰고 마커를 마지막에 둔다."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from autodocs.features import checks, layout, profile as profile_mod, render
from autodocs.foundation import AutodocsError, Profile, ProjectLayout
from autodocs.platform import fs


@dataclass
class InitResult:
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def run(manifest: dict, root: Path, profile: Profile, *, with_adapters: bool = True) -> InitResult:
    checks.bind(manifest)
    root = fs.require_dir(root, "프로젝트 루트")
    selected = profile_mod.select(manifest, root, profile)
    paths = layout.resolve(manifest, selected)
    return create_files(manifest, root, selected, paths, with_adapters=with_adapters, requested=profile)


def create_files(manifest: dict, root: Path, profile: Profile, paths: ProjectLayout, *,
                 with_adapters: bool, requested: Profile, plan: tuple[str, str] | None = None) -> InitResult:
    res = InitResult()
    if profile != requested:
        res.warnings.append(f"요청과 다른 기존 {paths.marker}의 프로젝트 설정을 유지했습니다.")
    if warning := layout.preset_warning(manifest, profile):
        res.warnings.append(warning)

    dirs = list(dict.fromkeys((*paths.required_dirs, *paths.layer_dirs.values(), *paths.optional_dirs.values())))
    dirs = [d for d in dirs if d != "."]
    subs = render.substitutions(manifest, profile, paths)
    files = [(paths.doc_paths[key], render.document(manifest, paths, key, subs)) for key in paths.required_keys]
    if with_adapters and paths.pointers:
        pointer = render.pointer(manifest, subs)
        files.extend((p, pointer) for p in paths.pointers.values())
    if plan:
        files.append(plan)
    files.append((paths.marker, profile_mod.render(profile)))

    keep = manifest["scan"]["keep_file"]
    targets = [(d, "dir") for d in dirs] + [(p, "file") for p, _ in files]
    if keep:
        targets.extend((f"{d}/{keep}", "file") for d in dirs)
    fs.preflight(root, targets)
    try:
        for rel in dirs:
            _track(res, rel + "/", fs.ensure_dir(root, rel, keep))
        for rel, text in files:
            _track(res, rel, fs.write_text(root, rel, text))
    except (OSError, AutodocsError) as exc:
        raise AutodocsError(f"쓰기 실패: {rel} ({exc}) — 생성 {res.created}, 유지 {res.skipped}. "
                            "원인을 해결한 뒤 같은 명령을 다시 실행하세요.") from exc
    return res


def _track(res: InitResult, rel: str, created: bool) -> None:
    (res.created if created else res.skipped).append(rel)
