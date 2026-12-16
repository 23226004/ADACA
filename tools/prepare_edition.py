"""검증한 원본과 파생판의 설치 자료로 새 디렉터리에 독립 배포 후보를 만든다."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import signal
from dataclasses import asdict
from pathlib import Path

from autodocs.features import profile
from autodocs.foundation import safe_path
from autodocs.platform import standard, versions, yaml_io
from tools import artifact_versions as artifacts
from tools import atomic_output, release_files
from tools.verify_release import ARTIFACT_ERRORS, read, readme_version, require, verify

CORE_SKILL = "adaca-core-workflow"
COMMON = ("src/autodocs", "standard/templates", "bin", "commands", "hooks", "skills")
INSTALL = ("README.md", "install.sh", "install.ps1", ".claude-plugin/marketplace.json", ".claude-plugin/plugin.json")
IGNORE = shutil.ignore_patterns("*.pyc", "__pycache__", ".DS_Store", ".pytest_cache", "release-baseline.json")


def hashes(root: Path) -> dict:
    inventory = release_files.inventory(root)
    common = {name: row for name, row in inventory.items()
              if name.startswith(tuple(folder + "/" for folder in COMMON))
              or (name in release_files.BUILD and name not in ("README.md", ".standard/project.yaml"))}
    for name in ("tools/release_candidate.py", "tools/check_upgrade.py", "tools/manage_supply.py",
                 "tools/install_paths.py", "tools/prepare_edition.py", "tools/atomic_output.py"):
        common[name] = hashlib.sha256(release_files.regular(root, name).read_bytes()).hexdigest()
    return common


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
    edition = model["standard"]["edition"]
    for owner, version in versions.read_index(model, optional=True):
        require(owner == edition, f"{edition}의 색인에 다른 배포판이 있습니다: {owner} {version}")
    wanted = expected(source, edition, model["adapters"]["claude"]["repository"])
    for rel, content in wanted.items():
        require((target / rel).read_bytes() == content.encode("utf-8"), f"허용되지 않은 변경: {rel}")
    left, right = hashes(source), hashes(target)
    differences = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
    require(not differences, f"공통 파일 해시 불일치: {differences}")


def edition_readme(text: str, edition: str, version: str) -> str:
    """파생판의 설치 절차와 이력은 보존하고 현재 버전과 복구 안내만 갱신한다."""
    field = readme_version(text)
    text = text[:field.start(1)] + version + text[field.end(1):]
    start, end = "<!-- edition-policy -->", "<!-- /edition-policy -->"
    block = f"""{start}
### 표준 선택과 복구 / Standard selection and recovery

이 체크아웃의 배포판은 `{edition}`이다. 기존 프로젝트는 채택한 판을 유지한다. 배포판·지문이 없는 이전 마커는 이 저장소에서 최초 채택 커밋을 확인한 뒤 그 커밋의 `standard/`를 별도로 지정한다. 다른 배포판의 같은 버전 번호로 대체하지 않는다.

For an older marker without an edition or digest, identify the adoption commit and select its original standard explicitly. Review changes on a project copy before switching versions.

```bash
python -m tools.verify_release .
autodocs --standard /path/to/original/standard --root /path/to/project check --json
```

전환한 복사본에서 `autodocs --root /path/to/copy workflow --tool codex --lang ko --json`으로 배포판·버전·가이드 경로를 확인한다. [전환 절차](standard/DECISIONS.md#복구와-수동-전환) · [한국어](docs/adr/ADR-001.md) · [English](docs/adr/ADR-001.en.md)

같은 이름의 Codex 스킬은 한 번에 한 체크아웃만 연결한다. CLI는 배포판별 가상환경에 설치한다.
{end}"""
    if start in text or end in text:
        require(text.count(start) == text.count(end) == 1 and text.index(start) < text.index(end),
                "README.md: 배포판 복구 안내 범위 오류")
        return text[:text.index(start)] + block + text[text.index(end) + len(end):]
    heading = "## 문서 안내\n"
    require(text.count(heading) == 1, "README.md: 문서 안내 위치를 확인하세요")
    return text.replace(heading, block + "\n\n" + heading)


def write_candidate_marker(downstream: Path, out: Path) -> None:
    previous = standard.load_manifest(downstream / "standard")
    data = yaml_io.load(safe_path(downstream, versions.marker_path(previous)), manifest=True)
    candidate = standard.load_manifest(out / "standard")
    marker = profile.pinned(data, versions.fingerprint(candidate))
    profile.from_dict(candidate, marker)
    path = safe_path(out, versions.marker_path(candidate))
    require(not path.exists(), f"후보 마커 경로가 기존 파일과 충돌합니다: {path}")
    yaml_io.dump(marker, path)


def prepare_installation(source: Path, downstream: Path, out: Path, prior: dict | None,
                         plugin_version: str | None) -> None:
    """마켓 이름·URL·작성자는 대상 저장소에서, 직전 지문은 해당 배포판 이력에서 가져온다."""
    baseline = downstream / artifacts.BASELINE
    if prior is not None:
        (out / artifacts.BASELINE).write_text(json.dumps(prior, indent=2) + "\n", encoding="utf-8")
    else:
        shutil.copy2(baseline, out / artifacts.BASELINE)

    market = json.loads(read(out / artifacts.MARKET))
    plugin = json.loads(read(out / artifacts.PLUGIN))
    entry, = market["plugins"]
    if plugin_version is not None:
        plugin["version"] = plugin_version
    elif "version" in entry:  # ADR-002 첫 전환. 이후에는 배포판 자체 버전을 유지한다.
        plugin["version"] = artifacts.plugin_version(source)
    entry.pop("version", None)
    for path, data in ((artifacts.MARKET, market), (artifacts.PLUGIN, plugin)):
        (out / path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 기존 팀 설정과 명령은 보존하고 공통 갱신 안내만 동기화한다.
    start, end = "<!-- artifact-upgrade -->", "<!-- /artifact-upgrade -->"
    original = read(source / "README.md")
    block = original[original.index(start):original.index(end) + len(end)]
    original_market = json.loads(read(source / artifacts.MARKET))
    block = block.replace(f"EDITION={original_market['name']}\n", f"EDITION={market['name']}\n")
    block = block.replace(original_market["plugins"][0]["repository"], entry["repository"])
    path = out / "README.md"
    text = read(path)
    if start in text:
        require(text.count(start) == text.count(end) == 1 and text.index(start) < text.index(end),
                "README.md: 설치 갱신 안내 범위 오류")
        text = text[:text.index(start)] + block + text[text.index(end) + len(end):]
    else:
        heading = "### CLI 로 (플러그인 없이, CI 등)"
        require(text.count(heading) == 1, "README.md: CLI 설치 안내 위치를 확인하세요")
        text = text.replace(heading, block + "\n\n" + heading)
    old = ". 새 버전을 배포할 때는 `plugin.json` 과 `marketplace.json` 의 `version` 을 올려야 기존 사용자에게 반영된다."
    path.write_text(text.replace(old, "."), encoding="utf-8")


def prepare(source: Path, downstream: Path, out: Path, edition: str, *,
            previous_ref: str | None = None, plugin_version: str | None = None,
            previous_plugin_ref: str | None = None,
            approvals: Path | None = None) -> str:
    inputs = [source, downstream]
    if approvals is not None:
        inputs.append(approvals)
    out = atomic_output.destination(out, inputs)
    verify(source)
    market = json.loads(read(downstream / ".claude-plugin/marketplace.json"))
    require(market["name"] == edition, "파생판 마켓플레이스 이름 불일치")
    repo = market["plugins"][0]["repository"].removeprefix("https://github.com/")
    content = expected(source, edition, repo)
    require(previous_ref, "파생판의 직전 공급 커밋을 지정하세요")
    if approvals is not None:
        require(not approvals.resolve().is_relative_to(source.resolve()), "원본 저장소 외부 승인 디렉터리 필요")
    prior = artifacts.historical(downstream, previous_ref, previous_plugin_ref, approvals=approvals)
    require((prior["edition"], prior["repository"]) == (edition, market["plugins"][0]["repository"]),
            "파생판 직전 공급 이력 불일치")

    def build_and_validate(stage: Path) -> None:
        _assemble(source, downstream, stage, content, prior, plugin_version)
        verify(stage, files=release_files.inventory(stage))
        compare(source, stage)
        require(artifacts.receipt(stage) == prior, "파생판 공급 기록 불일치")
        current = artifacts.historical(downstream, previous_ref, previous_plugin_ref, approvals=approvals)
        require(current == prior, "생성 중 파생판 직전 공급 이력이 변경되었습니다")

    return atomic_output.publish(out, build_and_validate)


def _assemble(source: Path, downstream: Path, out: Path, content: dict[str, str],
              prior: dict, plugin_version: str | None) -> None:
    # Only propagate approved common runtime files. Guides, adapters and
    # historical bundles are resolved again for the destination edition.
    for rel, path in release_files.source_files(source).items():
        if rel.startswith(tuple(name + "/" for name in COMMON)):
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out / rel)
    for name in ("tools", "tests", "docs/context", "docs/architecture",
                 "docs/requirements", "docs/proposals", "docs/adr", "docs/releases"):
        shutil.copytree(source / name, out / name, ignore=IGNORE)
    for name in ("pyproject.toml", "hatch_build.py", "uv.lock", "standard/DECISIONS.md", ".gitattributes",
                 "AGENTS.md", "CLAUDE.md", "GEMINI.md", "CHANGELOG.md", ".gitignore"):
        shutil.copy2(source / name, out / name)
    for name in INSTALL:
        (out / name).parent.mkdir(exist_ok=True)
        shutil.copy2(downstream / name, out / name)
    prepare_installation(source, downstream, out, prior, plugin_version)
    for rel, text in content.items():
        (out / rel).parent.mkdir(exist_ok=True, parents=True)
        (out / rel).write_text(text, encoding="utf-8")
    readme = out / "README.md"
    info = yaml_io.load(out / "standard/manifest.yaml")["standard"]
    readme.write_text(edition_readme(read(readme), info["edition"], info["version"]), encoding="utf-8")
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
    name = read(readme).splitlines()[0].removeprefix("# ")
    body = read(context).replace("adaca-workflow", CORE_SKILL)
    context.write_text(body.replace("# 프로젝트 컨텍스트 — autodocs", f"# 프로젝트 컨텍스트 — {name}", 1),
                       encoding="utf-8")
    write_candidate_marker(downstream, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downstream", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    parser.add_argument("--edition", required=True)
    parser.add_argument("--previous-ref", required=True, help="파생판 직전 공급 커밋")
    parser.add_argument("--previous-plugin-ref", help="플러그인의 직전 공급 커밋이 다른 경우 지정")
    parser.add_argument("--plugin-version", help="파생판이 별도로 올릴 플러그인 버전")
    parser.add_argument("--supply-approvals", type=Path, help="공급 이력 SQLite 파일 또는 오프라인 승인 디렉터리")
    args = parser.parse_args()

    def cancel(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, cancel)
    try:
        status = prepare(args.source, args.downstream, args.output, args.edition,
                         previous_ref=args.previous_ref, plugin_version=args.plugin_version,
                         previous_plugin_ref=args.previous_plugin_ref, approvals=args.supply_approvals)
        print(f"PASS {status} {args.output}")
    except KeyboardInterrupt:
        parser.exit(130, "CANCEL 파생판 생성 중단\n")
    except ARTIFACT_ERRORS as exc:
        parser.exit(1, f"FAIL {exc}\n")
