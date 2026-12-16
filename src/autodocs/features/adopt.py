"""L2 — adopt: 기존(legacy) 프로젝트를 표준으로 옮기기 위한 **계획**을 만든다.

코드를 옮기는 판단(이 파일이 L1 인가 L2 인가)은 AI/사람이 한다. 엔진은
  1) 마커·문서·디렉터리처럼 결정론적으로 만들 수 있는 것은 init 과 같은 방식으로 생성하고
  2) 계층 밖 소스 파일 목록을 계획서(PROP-000)로 내놓는다.
계획서는 docs/proposals/ 에 두어 Proposal 문서로 취급한다 (합의 후 실행).
"""
from __future__ import annotations

from pathlib import Path

from autodocs.features import checks, init, layout, project
from autodocs.features.checks.structure import Resolver
from autodocs.foundation import Profile, norm_rel
from autodocs.platform import fs


def run(manifest: dict, root: Path, profile: Profile, *, with_adapters: bool = True) -> tuple[init.InitResult, str]:
    return execute(project.load(manifest, root), profile, with_adapters=with_adapters)


def execute(target: project.Project, profile: Profile, *, with_adapters: bool) -> tuple[init.InitResult, str]:
    manifest = target.manifest
    checks.bind(manifest)
    selected = target.for_write(profile)
    plan_rel = norm_rel(manifest["compliance"]["adopt_plan"])
    snap_before = fs.scan(target.root, manifest["scan"])
    paths = layout.resolve(manifest, selected)
    preset = layout.preset_of(manifest, selected)
    resolver = Resolver(snap_before, paths.layer_dirs, preset, manifest["scan"])
    unclassified = sorted(f for f in snap_before.source_files
                          if resolver.layer_of_path(f) is None and not _outside_scope(manifest, preset, f))
    plan = _plan(manifest, selected, paths.layer_dirs, unclassified)
    res = init.create_files(target, selected, paths, with_adapters=with_adapters,
                            requested=profile, plan=(plan_rel, plan))
    return res, plan_rel


def _outside_scope(manifest: dict, preset: dict, rel: str) -> bool:
    """계층 배치 대상이 아닌 파일: src 외 최상위 디렉터리 + code_detection.exclude_dirs + preset.entry_dirs (src/routes 등)."""
    cd = manifest["compliance"]["code_detection"]
    src_dirs = {norm_rel(d) for d in cd["source_dirs"]}
    excl = {d for d in layout.top_level_dirs(manifest) if d not in src_dirs}
    excl |= {norm_rel(d) for d in cd["exclude_dirs"]}
    excl |= {norm_rel(d) for d in preset.get("entry_dirs", [])}
    return any(rel.startswith(d + "/") for d in excl)


def _plan(manifest: dict, profile: Profile, dirs: dict[str, str], unclassified: list[str]) -> str:
    layers = manifest["structure"]["layers"]
    guide = "\n".join(f"| {l['id']} | `{dirs[l['id']]}/` | {', '.join(l['role'])} |" for l in layers)
    files = "\n".join(f"| `{f}` |  |  |" for f in unclassified) or "| (없음) |  |  |"
    return f"""# PROP-000 표준 구조 도입 (adopt)

## 제안 배경

기존 프로젝트 `{profile.name}` 을 AI Harness Engineering Standard v{manifest['standard']['version']} 구조로 옮긴다.
`autodocs adopt` 가 마커·필수 문서·계층 디렉터리는 생성했고, **소스 파일의 계층 배치는 아래 표를 채워 합의한 뒤 실행**한다.

## 제안 내용

### 계층 기준

| 계층 | 디렉터리 | 역할 |
|---|---|---|
{guide}

### 미분류 소스 파일 ({len(unclassified)}개)

각 파일의 목적지 계층과 이유를 채운다. 판단 원칙: 가능하면 L2(features), 프로젝트 고유 설정은 L3, 외부 시스템 접근은 L1, 공통 기반만 L0.
tests/, docs/, tools/ 와 프레임워크 진입점(entry_dirs) 아래 파일은 계층 배치 대상이 아니므로 목록에 없다.

| 파일 | 목적지 계층 | 이유 |
|---|---|---|
{files}

## 기대 효과

- 모든 프로젝트가 동일한 구조를 가져 AI/개발자의 탐색·수정 범위가 명확해진다.
- `autodocs check` 로 의존성 방향 위반을 자동 검출할 수 있게 된다.

## 예상 영향 범위

- import 경로 전면 변경 → 테스트 전체 실행 필요
- 빌드/패키징 설정(경로 참조) 변경

## 참고 자료

- standard/manifest.yaml에서 참조하는 구조 표준 (structure.layers, dependency_rules)
"""
