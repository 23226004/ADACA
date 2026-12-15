"""검증한 원본과 파생판의 설치 자료로 새 디렉터리에 독립 배포 후보를 만든다."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from dataclasses import asdict
from pathlib import Path

from autodocs.features import profile
from autodocs.foundation import safe_path
from autodocs.platform import standard, versions, yaml_io
from tools.verify_release import read, require, verify

CORE_SKILL = "adaca-core-workflow"
COMMON = ("src/autodocs", "standard/templates", "bin", "commands", "hooks", "skills")
INSTALL = ("README.md", "install.sh", "install.ps1", ".claude-plugin/marketplace.json", ".claude-plugin/plugin.json")
IGNORE = shutil.ignore_patterns("*.pyc", "__pycache__", ".DS_Store", ".pytest_cache")


def hashes(root: Path) -> dict[str, str]:
    files = {}
    for name in COMMON:
        for path in (root / name).rglob("*"):
            if path.is_file() and path.name != ".DS_Store" and "__pycache__" not in path.parts:
                files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def expected(source: Path, edition: str, repo: str) -> dict[str, str]:
    """허용한 차이만 반영한 매니페스트와 가이드 원문을 구한다."""
    base = standard.load_manifest(source / "standard")
    ref = versions.fingerprint(base)
    require(ref.edition == "adaca" and edition != ref.edition, "원본·파생판 식별자를 확인하세요")
    entry = yaml_io.load(source / "standard/manifest.yaml")
    # 파생판의 지원 이력은 원본의 같은 번호로 대체할 수 없다.
    entry["standard"].pop("supported_versions", None)
    entry["standard"].update(edition=edition, upstream=asdict(ref),
                             allowed_differences=["edition", "adapters", "guides.ui", "contexts.ui"])
    adapters = base["adapters"]
    adapters["claude"].update(repository=repo, marketplace=edition)
    adapters["codex"]["provides"] = [{"skills": [CORE_SKILL]}]
    workflow = base["workflow"]
    del workflow["contexts"]["ui"], workflow["guides"]["ui"]
    result = {"standard/manifest.yaml": yaml_io.dumps(entry)}
    for key, path in entry["sections"].items():
        rel = "standard/" + path
        result[rel] = yaml_io.dumps(base[key]) if key in ("adapters", "workflow") else read(source / rel)
    for pair in workflow["guides"].values():
        for file in pair.values():
            rel = "docs/guides/" + file
            result[rel] = "".join(line for line in read(source / rel).splitlines(True)
                                  if "ui-ux-design-principles." not in line)
    return result


def compare(source: Path, target: Path) -> None:
    model = standard.load_manifest(target / "standard")
    wanted = expected(source, model["standard"]["edition"], model["adapters"]["claude"]["repository"])
    for rel, content in wanted.items():
        require((target / rel).read_bytes() == content.encode("utf-8"), f"허용되지 않은 변경: {rel}")
    left, right = hashes(source), hashes(target)
    differences = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
    require(not differences, f"공통 파일 해시 불일치: {differences}")


def write_candidate_marker(downstream: Path, out: Path) -> None:
    previous = standard.load_manifest(downstream / "standard")
    data = yaml_io.load(safe_path(downstream, versions.marker_path(previous)), manifest=True)
    candidate = standard.load_manifest(out / "standard")
    marker = profile.pinned(data, versions.fingerprint(candidate))
    profile.from_dict(candidate, marker)
    path = safe_path(out, versions.marker_path(candidate))
    require(not path.exists(), f"후보 마커 경로가 기존 파일과 충돌합니다: {path}")
    yaml_io.dump(marker, path)


def prepare(source: Path, downstream: Path, out: Path, edition: str) -> None:
    verify(source)
    market = json.loads(read(downstream / ".claude-plugin/marketplace.json"))
    require(market["name"] == edition, "파생판 마켓플레이스 이름 불일치")
    repo = market["plugins"][0]["repository"].removeprefix("https://github.com/")
    content = expected(source, edition, repo)
    for root in (source, downstream):
        require(not out.resolve().is_relative_to(root.resolve()), "출력은 입력 저장소 밖에 지정하세요")
    out.mkdir(parents=True, exist_ok=False)
    for name in (*COMMON, "tools", "tests", "docs/context", "docs/architecture",
                 "docs/requirements", "docs/proposals", "docs/adr", "docs/releases"):
        shutil.copytree(source / name, out / name, ignore=IGNORE)
    for name in ("pyproject.toml", "hatch_build.py", "uv.lock", "standard/DECISIONS.md", ".gitattributes",
                 "AGENTS.md", "CLAUDE.md", "GEMINI.md", "CHANGELOG.md", ".gitignore"):
        shutil.copy2(source / name, out / name)
    for name in INSTALL:
        (out / name).parent.mkdir(exist_ok=True)
        shutil.copy2(downstream / name, out / name)
    for rel, text in content.items():
        (out / rel).parent.mkdir(exist_ok=True, parents=True)
        (out / rel).write_text(text, encoding="utf-8")
    # 파생판 고유의 설명과 호출 이름은 유지하고 공통 조회 절차만 연결한다.
    rel = f"adapters/codex/{CORE_SKILL}/SKILL.md"
    skill = read(downstream / rel)
    original = read(source / "adapters/codex/adaca-workflow/SKILL.md")
    marker = "## Find the references\n"
    start, end = "<!-- workflow-lookup -->", "<!-- /workflow-lookup -->"
    block = original[original.index(start):original.index(end) + len(end)]
    if start in skill:
        skill = skill[:skill.index(start)] + block + skill[skill.index(end) + len(end):]
    else:
        skill = skill.replace(marker, marker + "\n" + block + "\n", 1)
    (out / rel).parent.mkdir(parents=True)
    (out / rel).write_text(skill, encoding="utf-8")
    context = out / "docs/context/project-context.md"
    context.write_text(read(context).replace("adaca-workflow", CORE_SKILL), encoding="utf-8")
    write_candidate_marker(downstream, out)
    verify(out)
    compare(source, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downstream", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    parser.add_argument("--edition", required=True)
    args = parser.parse_args()
    prepare(args.source, args.downstream, args.output, args.edition)
