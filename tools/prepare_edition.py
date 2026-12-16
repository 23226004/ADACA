"""검증한 원본과 파생판의 설치 자료로 새 디렉터리에 독립 배포 후보를 만든다."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import signal
import stat
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.features import profile
from autodocs.foundation import ManifestInvalid, safe_path
from autodocs.platform import standard, versions, yaml_io
from tools import artifact_versions as artifacts
from tools import atomic_output, edition_inputs, edition_versions, release_files, supply_ledger
from tools.verify_release import ARTIFACT_ERRORS, read, readme_version, require, verify

CORE_SKILL = "adaca-core-workflow"
COMMON = ("src/autodocs", "standard/templates", "bin", "commands", "hooks", "skills")
INSTALL = ("README.md", "install.sh", "install.ps1", ".claude-plugin/marketplace.json", ".claude-plugin/plugin.json")
IGNORE = shutil.ignore_patterns("*.pyc", "__pycache__", ".DS_Store", ".pytest_cache", "release-baseline.json")
REPOSITORY_TOOLS = (
    "tools/atomic_output.py", "tools/build_standard_index.py", "tools/check_upgrade.py",
    "tools/install_paths.py", "tools/manage_supply.py", "tools/prepare_edition.py", "tools/release_candidate.py",
)
REVIEW_HELPERS = ("tools/edition_inputs.py", "tools/edition_versions.py")


def _in_tools(name: str) -> bool:
    return name.partition("/")[0].rstrip(" .").casefold() == "tools"


def _check_tool_names(names, where: str) -> None:
    """Reject aliases and duplicates before turning paths into keys."""
    seen = set()
    for name in names:
        try:
            key = release_files.canonical(name).casefold()
        except ManifestInvalid as exc:
            raise ManifestInvalid(f"AC-06 [{where}] {exc}") from exc
        require(name.startswith("tools/") and key not in seen, f"AC-06 [{where}] ambiguous {name}")
        seen.add(key)


def _export(repo: Path, sha: str, root: Path, where: str) -> None:
    # A case-insensitive or normalizing filesystem can hide the original Git spelling.
    raw = artifacts._git(repo, "ls-tree", "-rz", "--name-only", sha)
    names = (path.decode() for path in raw.split(b"\0") if path)
    _check_tool_names((n for n in names if _in_tools(n)), where)
    try:
        require(artifacts.export_commit(repo, sha, root) == sha, "Git 커밋 불일치")
    except ManifestInvalid as exc:
        raise ManifestInvalid(f"AC-06 [{where}] {exc}") from exc


def _tool_paths(root: Path, where: str) -> set[str]:
    """Observe all tool files in a private tree, including hidden files and tracked caches."""
    paths = []
    pending = [p for p in root.iterdir() if _in_tools(p.name)]
    while pending:
        path = pending.pop()
        name = path.relative_to(root).as_posix()
        info = path.lstat()
        require(name == "tools" or name.startswith("tools/"), f"AC-06 [{where}] ambiguous {name}")
        if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ManifestInvalid(f"AC-06 [{where}] link {name}")
        if stat.S_ISDIR(info.st_mode):
            pending.extend(path.iterdir())
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"AC-06 [{where}] type {name}")
            paths.append(name)
    _check_tool_names(sorted(paths), where)
    return set(paths) - {artifacts.BASELINE}


def _tool_roles(source_paths: set[str]) -> dict[str, str]:
    """Only the pinned source can opt into the two review helpers, as a pair."""
    engine = [name for name in release_files.BUILD if name.startswith("tools/")]
    _check_tool_names([artifacts.BASELINE, *engine, *REPOSITORY_TOOLS, *REVIEW_HELPERS], "policy")
    roles = dict.fromkeys(engine, "engine")
    roles.update(dict.fromkeys(REPOSITORY_TOOLS, "tool"))
    helpers = set(REVIEW_HELPERS)
    if source_paths & helpers:
        missing = helpers - source_paths
        if missing:
            raise ManifestInvalid(f"AC-06 [source] incomplete pair, missing {min(missing)}")
        roles.update(dict.fromkeys(REVIEW_HELPERS, "tool"))
    return roles


def _check_tool_set(actual: set[str], roles: dict[str, str], where: str) -> None:
    differences = sorted(actual ^ roles.keys())
    if differences:
        errors = [f"{'extra' if name in actual else 'missing'} {name}" for name in differences]
        raise ManifestInvalid(f"AC-06 [{where}] " + ", ".join(errors))


def _select_tools(source: Path, base: Path) -> dict[str, str]:
    paths = _tool_paths(source, "source")
    roles = _tool_roles(paths)
    _check_tool_set(paths, roles, "source")
    dropped = _tool_paths(base, "base") - roles.keys()
    if dropped:
        raise ManifestInvalid("AC-06 [base] would-drop " + ", ".join(sorted(dropped)))
    return roles


def _tool(root, name):
    path = release_files.regular(root, name)
    return dict(role="tool", mode="100755" if path.stat().st_mode & 0o111 else "100644",
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def hashes(root: Path, *, tool_roles: dict[str, str], where: str) -> dict:
    inventory = release_files.inventory(root)
    common = {name: row for name, row in inventory.items()
              if name.startswith(tuple(folder + "/" for folder in COMMON))
              or (name in release_files.BUILD and name not in ("README.md", ".standard/project.yaml"))}
    for name, role in tool_roles.items():
        if role == "engine":
            require(name in common and common[name]["role"] == role, f"AC-06 [{where}] role {name}")
        else:
            require(name not in inventory, f"AC-06 [{where}] role {name}")
            common[name] = _tool(root, name)
    return common


def expected(source: Path, edition: str, repo: str, *, destination: Path | None = None) -> dict[str, str]:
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
    manifest = "standard/manifest.yaml"
    result = {manifest: yaml_io.dumps(entry)}
    if destination is not None:
        # Keep the destination's archive promise, including its original position and bytes.
        raw = (destination / manifest).read_bytes()
        local = yaml_io.loads(raw.decode(), where=manifest)
        if "supported_versions" in local["standard"]:
            local["standard"].pop("supported_versions")
            require(local == entry, "보존: 대상 지원 이력 외 매니페스트 변경")
            result[manifest] = raw.decode()
    for key, path in entry["sections"].items():
        rel = "standard/" + path
        result[rel] = yaml_io.dumps(base[key]) if key in ("adapters", "workflow") else read(source / rel)
    for pair in workflow["guides"].values():
        for file in pair.values():
            rel = "docs/guides/" + file
            result[rel] = "".join(line for line in read(source / rel).splitlines(True)
                                  if "ui-ux-design-principles." not in line)
    return result


def compare(source: Path, target: Path, review: edition_inputs.EditionInputs | None = None, *,
            base: Path | None = None, final: bool = True) -> None:
    model = standard.load_manifest(target / "standard")
    edition = model["standard"]["edition"]
    for owner, version in versions.read_index(model, optional=True):
        require(owner == edition, f"{edition}의 색인에 다른 배포판이 있습니다: {owner} {version}")
    require(review is not None, "AC-06: 검토 입력 필요")
    require(base is not None, "AC-06: 대상 기준 필요")
    where = "candidate" if final else "stage"
    # Derive expectations again, independently of what _assemble chose to copy.
    roles = _select_tools(source, base)
    _check_tool_set(_tool_paths(target, where), roles, where)
    repo = model["adapters"]["claude"]["repository"]
    require(edition == review.target.edition and
            repo == review.target.repository.removeprefix("https://github.com/"),
            "review: 대상 판·저장소 불일치")
    require(versions.fingerprint(model) == review.target_standard(), "review: 대상 표준 지문 불일치")
    wanted = expected(source, edition, repo, destination=base)
    for rel, content in wanted.items():
        path = release_files.regular(target, rel)
        require(path.read_bytes() == content.encode("utf-8") and not path.stat().st_mode & 0o111,
                f"허용되지 않은 내용 또는 모드 변경: {rel}")
    left = hashes(source, tool_roles=roles, where="source")
    right = hashes(target, tool_roles=roles, where=where)
    for name in edition_versions.ENGINE_FILES:
        original = (source / name).read_bytes()
        actual = (target / name).read_bytes()
        expected_bytes = edition_versions.verify_version(name, original, actual, review.goals.engine)
        # Only the comparison copy changes. Inventory and v2 consume real bytes.
        left[name] = dict(left[name], sha256=hashlib.sha256(expected_bytes).hexdigest())
    _compare_rows(left, right, where)


def _compare_rows(left: dict, right: dict, where: str) -> None:
    errors = []
    for name in sorted(left.keys() | right.keys()):
        if name not in left or name not in right:
            errors.append(f"{'extra' if name in right else 'missing'} {name}")
            continue
        for field, reason in (("role", "role"), ("mode", "mode"), ("sha256", "bytes")):
            before, after = left[name][field], right[name][field]
            if before != after:
                errors.append(f"{reason} {name} {before} → {after}")
    if errors:
        raise ManifestInvalid(f"AC-06 [{where}] " + ", ".join(errors))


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
    """Legacy ADR-002 marketplace migration before pinning a base. Never import upstream prose."""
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


SKILL = f"adapters/codex/{CORE_SKILL}/SKILL.md"


def _skill(source: Path, base: Path) -> bytes:
    """Only the common lookup block may change. Never synthesize a missing boundary."""
    start, end = b"<!-- workflow-lookup -->", b"<!-- /workflow-lookup -->"

    def split(path):
        data = path.read_bytes()
        require(data.count(start) == data.count(end) == 1 and data.index(start) < data.index(end),
                f"보존: {path.name} workflow-lookup 구간 오류")
        a, b = data.index(start), data.index(end) + len(end)
        return data[:a], data[a:b], data[b:]

    prefix, _, suffix = split(base / SKILL)
    _, block, _ = split(source / "adapters/codex/adaca-workflow/SKILL.md")
    return prefix + block + suffix


def _owned(root: Path, *, final: bool):
    """Files in exported Git trees, never a package selector. References stay in Git only."""
    paths = [*root.glob("*.md"), root / "standard/DECISIONS.md"]
    folders = ("docs", "standard/versions", ".standard")
    for name in folders + (("ref",) if final else ()):
        paths.extend((root / name).rglob("*"))
    return {p.relative_to(root).as_posix(): p for p in paths if p.is_file()
            and not (p.is_relative_to(root / "docs/guides") and p.suffix == ".md")
            and p.relative_to(root).as_posix() not in ("README.md", edition_versions.CONTEXT)}


def _preserved(source, base, root, *, final):
    before, after = _owned(base, final=final), _owned(root, final=final)
    require(before.keys() == after.keys(), f"보존 경로 불일치: {sorted(before.keys() ^ after.keys())}")
    for name, path in before.items():
        actual = after[name]
        require(path.read_bytes() == actual.read_bytes() and
                (path.stat().st_mode ^ actual.stat().st_mode) & 0o111 == 0, f"보존 파일 변경: {name}")
    skill = release_files.regular(root, SKILL)
    require(skill.read_bytes() == _skill(source, base) and
            (skill.stat().st_mode ^ (base / SKILL).stat().st_mode) & 0o111 == 0, f"보존 파일 변경: {SKILL}")


def _assemble(source: Path, downstream: Path, out: Path, content: dict[str, str],
              prior: dict, review: edition_inputs.EditionInputs) -> None:
    roles = _select_tools(source, downstream)
    # Only propagate approved common runtime files. Guides, adapters and
    # historical bundles are resolved again for the destination edition.
    for rel, path in release_files.source_files(source).items():
        if rel.startswith(tuple(name + "/" for name in COMMON)):
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out / rel)
    for name in sorted(roles):
        path = release_files.regular(source, name)
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out / name)
    shutil.copytree(source / "tests", out / "tests", ignore=IGNORE)
    for name in ("pyproject.toml", "hatch_build.py", "uv.lock", ".gitattributes", ".gitignore"):
        shutil.copy2(source / name, out / name)
    for name, path in _owned(downstream, final=False).items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out / name)
    for name in INSTALL:
        (out / name).parent.mkdir(exist_ok=True)
        shutil.copy2(downstream / name, out / name)
    goals = review.goals
    (out / artifacts.BASELINE).write_text(json.dumps(prior, indent=2) + "\n", encoding="utf-8")
    for name in (*edition_versions.ENGINE_FILES, artifacts.PLUGIN):
        path = out / name
        goal = goals.plugin if name == artifacts.PLUGIN else goals.engine
        path.write_bytes(edition_versions.replace_version(name, path.read_bytes(), goal))
    for name, data in edition_versions.documents(downstream, goals, review.target.edition).items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(downstream / name, out / name)
        (out / name).write_bytes(data)
    for rel, text in content.items():
        (out / rel).parent.mkdir(exist_ok=True, parents=True)
        (out / rel).write_text(text, encoding="utf-8")
    (out / SKILL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(downstream / SKILL, out / SKILL)
    (out / SKILL).write_bytes(_skill(source, downstream))


def _check_target(base, candidate, review):
    goals = review.goals
    plugin = artifacts.PLUGIN
    edition_versions.verify_version(plugin, (base / plugin).read_bytes(), (candidate / plugin).read_bytes(),
                                    goals.plugin)
    docs = edition_versions.documents(base, goals, review.target.edition)
    for name in (*INSTALL, edition_versions.CONTEXT):
        before = release_files.regular(base, name)
        after = release_files.regular(candidate, name)
        if name != plugin:
            expected_bytes = docs[name] if name in docs else before.read_bytes()
            require(after.read_bytes() == expected_bytes, f"{name}: 대상 설정 또는 현재 안내 불일치")
        require((before.stat().st_mode ^ after.stat().st_mode) & 0o111 == 0, f"{name}: 실행 모드 변경")


def _validate(source, base, root, review, prior, rows, *, final):
    _preserved(source, base, root, final=final)
    compare(source, root, review, base=base, final=final)
    _check_target(base, root, review)
    require(artifacts.receipt(root) == prior, "review: 직전 공급 기록 불일치")
    files = release_files.inventory(root)
    channel = review.goals.channel
    verify(root, files=files, history=rows, channel=channel)
    if channel != "both":
        other = "plugin" if channel == "engine" else "engine"
        original = rows[other]
        require(original is not None and original == artifacts.projection(root, files, other),
                f"review: 제외한 {other} 채널 변경 또는 비교 근거 부족")
        require(getattr(review.goals, other) == getattr(review, other).version,
                f"review: 제외한 {other} 버전 변경")


def prepare(source_repo: Path, target_repo: Path, approvals: Path, raw: bytes, *,
            out: Path | None = None, candidate: str | None = None) -> str:
    """Generate a private stage or examine an independent final commit, never a working tree."""
    require((out is None) != (candidate is None), "출력 또는 최종 후보 중 하나만 지정하세요")
    review = edition_inputs.parse(raw)
    tool = Path(__file__).resolve().parents[1]
    head = artifacts._git(tool, "rev-parse", "HEAD").decode().strip()
    if artifacts._git(tool, "status", "--porcelain", "--", "tools", "src/autodocs"):
        head += "-dirty"
    supply_ledger.external(approvals, source_repo)
    edition_inputs.check_refs(review, source_repo, target_repo, candidate)
    prior, rows = edition_inputs.history(review, target_repo, approvals)
    with TemporaryDirectory() as folder:
        source, base = Path(folder) / "source", Path(folder) / "base"
        for repo, sha, root, pin in ((source_repo, review.source.commit, source, review.source),
                                     (target_repo, review.target.base_sha, base, review.target)):
            _export(repo, sha, root, root.name)
            require(artifacts._identity(root) == dict(edition=pin.edition, repository=pin.repository),
                    "review: 마켓과 저장소 불일치")
        verify(source)
        require(versions.fingerprint(standard.load_manifest(source / "standard")) == review.source.standard(),
                "review: 원본 표준 불일치")
        require(versions.fingerprint(standard.load_manifest(base / "standard")) == review.target_standard(),
                "review: 기준 표준 변경은 별도 이관 필요")

        def recheck():
            edition_inputs.check_refs(review, source_repo, target_repo, candidate)
            require(edition_inputs.history(review, target_repo, approvals) == (prior, rows),
                    "review: 검증 중 직전 원본 변경")

        if candidate is not None:
            final = Path(folder) / "final"
            _export(target_repo, candidate, final, "candidate")
            _validate(source, base, final, review, prior, rows, final=True)
            recheck()
            tree = artifacts._git(target_repo, "rev-parse", candidate + "^{tree}").decode().strip()
            status = f"AC-06 candidate={candidate} tree={tree}"
        else:
            dest = atomic_output.destination(out, [source_repo, target_repo, approvals])
            content = expected(source, review.target.edition,
                               review.target.repository.removeprefix("https://github.com/"), destination=base)

            def build(stage):
                _assemble(source, base, stage, content, prior, review)
                _validate(source, base, stage, review, prior, rows, final=False)

            status = f"{atomic_output.publish(dest, build, recheck=recheck)} {dest}"
    return f"{status} review={review.review_sha256} channel={review.goals.channel} tool={head}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downstream", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--review-input", choices=["-"], required=True, help="표준 입력으로 검토 JSON 전달")
    parser.add_argument("--supply-approvals", type=Path, required=True, help="저장소 밖 SQLite 직전 공급 이력")
    args = parser.parse_args()

    def cancel(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, cancel)
    try:
        status = prepare(args.source, args.downstream, args.supply_approvals, sys.stdin.buffer.read(),
                            out=args.output)
        print(f"PASS {status}")
    except KeyboardInterrupt:
        parser.exit(130, "CANCEL 파생판 생성 중단\n")
    except ARTIFACT_ERRORS as exc:
        parser.exit(1, f"FAIL {exc}\n")
