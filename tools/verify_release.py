"""배포 전 소스·어댑터·소스 배포본 및 휠을 검사한다. 각 루트는 별개로 판정한다."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tarfile
import zlib
from pathlib import Path
from zipfile import BadZipFile

from autodocs.features import profile
from autodocs.features.release import validate_bundle
from autodocs.foundation import AutodocsError, ManifestInvalid, StandardRef, safe_path
from autodocs.platform import guides, standard, versions, yaml_io
from tools import artifact_versions, release_files
from tools.package_checks import verify_sdist, verify_wheel
from tools.release_files import HOOKS

ARTIFACT_ERRORS = (AutodocsError, OSError, BadZipFile, tarfile.TarError, EOFError, RuntimeError,
                   KeyError, ValueError, TypeError, AttributeError, zlib.error, subprocess.TimeoutExpired)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ManifestInvalid(message)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def readme_version(text: str) -> re.Match[str]:
    """과거 이력·휠 버전을 제외하고 이 저장소의 표준 선언만 찾는다."""
    fields = list(re.finditer(r"^이 프로젝트는 [^\n]*?AI Harness Engineering Standard v(\S+)", text, re.M))
    require(len(fields) == 1, "README.md: 현재 표준 버전 선언이 하나 필요합니다")
    return fields[0]


def names(paths, tool: str = "") -> list[str]:
    actual = []
    for path in sorted(paths):
        start, header, body = read(path).split("---", 2)
        data = yaml_io.loads(header, where=str(path), manifest=True)
        name = data["name"]
        expected = path.parent.name if tool else path.stem
        require(not start and data["description"] and name == expected,
                f"{path}: name={name!r}, expected={expected!r}")
        if tool:
            targets = re.findall(r"\bworkflow\s+--tool\s+([\w-]+)", body)
            require(set(targets) == {tool}, f"{path}: workflow --tool 대상 불일치 {targets}")
            require(all(token in body for token in (f"workflow --tool {tool}", "review.retry",
                                                      "workflow.completion", "workflow.work_summary",
                                                      "workflow.work_documents", "next_title_prefix", "--stage", "guide_root")),
                    f"{path}: 공통 단계 조회 안내 누락")
        actual.append(name)
    return actual


def verify_adapters(root: Path, m: dict) -> None:
    specs = m["adapters"]
    require("work_summary" in m["workflow"], "기본판에 workflow.work_summary가 필요합니다")
    require("work_documents" in m["workflow"], "기본판에 workflow.work_documents가 필요합니다")
    require(m["workflow"]["work_documents"]["title"] == guides.STAGE_TITLE, "workflow.work_documents 제목에 STAGE가 필요합니다")
    readme = read(root / "README.md")
    for tool, folder in (("codex", "adapters/codex"), ("claude", "skills")):
        spec = specs[tool]
        declarations = {k: sorted(v) for part in spec["provides"] for k, v in part.items()}
        paths = sorted((root / folder).glob("*/SKILL.md"))
        actual = [p.parent.name for p in paths]
        require(actual == declarations["skills"] and bool(actual),
                f"{tool} skills declared={declarations['skills']} actual={actual}")
        names(paths, tool)
        require(spec["status"] == "available" and spec["workflow"] == m["workflow"]["definition_of_done"]["guide"],
                f"{tool}: status 또는 workflow 불일치")
        if tool == "codex":
            for skill in actual:
                for token in (f"{folder}/{skill}/SKILL.md", f"$HOME/.agents/skills/{skill}", f"${skill}"):
                    require(token in readme, f"README.md: {token} 누락")
        else:
            commands = names((root / "commands").glob("*.md"))
            require(commands == declarations["commands"], f"commands: {commands}")
            verify_hooks(root, declarations["hooks"])
    for name, spec in specs.items():
        if spec.get("status") == "planned":
            require(not spec.get("provides") and not re.search(rf"plugin install \S+@{re.escape(name)}\b", readme),
                    f"{name}: planned 항목은 설치할 수 없습니다")
    edition, version = versions.identity(m["standard"])
    require(edition == specs["claude"]["marketplace"], "배포판과 Claude marketplace 이름 불일치")
    require(readme_version(readme).group(1) == version, f"README.md: 현재 표준 버전 불일치 (기대 {version})")
    verify_marketplace(root, specs["claude"], readme)


def verify_hooks(root: Path, declared: list[str]) -> None:
    events = json.loads(read(root / "hooks/hooks.json"))["hooks"]
    actual = set()
    filters = []
    for event, groups in events.items():
        for group in groups:
            for hook in group["hooks"]:
                match = re.fullmatch(r'sh "\$\{CLAUDE_PLUGIN_ROOT\}/bin/py.sh" "\$\{CLAUDE_PLUGIN_ROOT\}/hooks/(\w+\.py)"',
                                     hook["command"])
                require(match and hook["type"] == "command" and (root / "hooks" / match[1]).is_file(),
                        f"hooks.json: {event} 실행 경로 오류")
                actual.add((event, match[1]))
                if event == "PostToolUse":
                    require(group.get("matcher") == "Write|Edit", "hooks.json: PostToolUse matcher 오류")
                    filters.append(hook.get("if"))
    require(actual == {HOOKS[k] for k in declared}, f"hooks.json: {actual}")
    if "post-write-docs" in declared:
        require(len(filters) == 2 and set(filters) == {"Write(**/*.md)", "Edit(**/*.md)"},
                "hooks.json: 문서 Write/Edit 등록 불일치")
    for launcher in ("bin/autodocs", "bin/py.sh"):
        require((root / launcher).is_file(), f"{launcher} 누락")


def verify_marketplace(root: Path, spec: dict, readme: str) -> None:
    market = json.loads(read(root / ".claude-plugin/marketplace.json"))
    plugin = json.loads(read(root / ".claude-plugin/plugin.json"))
    entry, = market["plugins"]
    artifact_versions.plugin_version(root)
    require("version" not in entry, "marketplace.json: version 중복 선언 금지 — plugin.json만 사용하세요")
    repo, store, name = spec["repository"], spec["marketplace"], spec["plugin"]
    url = f"https://github.com/{repo}"
    require(market["name"] == store and entry["source"] == "./" and
            entry["name"] == plugin["name"] == name and
            entry["repository"] == market["owner"]["url"] == url,
            "marketplace.json / plugin.json / adapters.claude 불일치")
    for filename in ("install.sh", "install.ps1"):
        values = re.findall(r'(?i)\b(repo|market|plugin)\s*=\s*"([^"]+)"', read(root / filename))
        require({k.lower(): v for k, v in values} == {"repo": repo, "market": store, "plugin": name},
                f"{filename}: 저장소·마켓플레이스·플러그인 불일치")
    installs = re.findall(r"claude plugin install ([\w-]+@[\w-]+)", readme)
    registrations = re.findall(r'^claude plugin marketplace add ("\$\(pwd -P\)"|\S+)', readme, re.M)
    clones = re.findall(r"^(?:git|gh repo) clone (\S+)", readme, re.M)
    targets = {repo, url, url + ".git"}
    require(registrations and set(registrations) <= targets | {'"$(pwd -P)"'} and set(clones) <= targets
            and set(installs) == {f"{name}@{store}"},
            "README.md: 설치 대상 불일치")
    settings, = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", readme, re.S)
                 if "extraKnownMarketplaces" in block]
    source = settings["extraKnownMarketplaces"].get(store, {}).get("source")
    require(source in ({"source": "github", "repo": repo}, {"source": "git", "url": url + ".git"})
            and settings["enabledPlugins"].get(f"{name}@{store}") is True,
            "README.md: 팀 설치 설정 불일치")


def verify_installation(root: Path, files: dict) -> None:
    """Keep the standalone bootstraps consistent even when both versions increase."""
    constraint = artifact_versions._toml(root / "pyproject.toml")["project"]["requires-python"]
    match = re.fullmatch(r">=(\d+)\.(\d+)", constraint)
    require(match is not None, f"pyproject.toml: Python 하한 형식 오류 {constraint}")
    floor = match.groups()
    for name in ("bin/autodocs", "bin/py.sh", "install.sh"):
        require(files[name]["mode"] == "100755", f"engine/plugin {name}: 실행 모드 100755 필요")
    for name, count in (("install.sh", 2), ("install.ps1", 1), ("bin/py.sh", 2)):
        text = read(root / name)
        tests = re.findall(r"sys\.version_info\s*>=\s*\((\d+),\s*(\d+)\)", text)
        require(tests == [floor] * count and f"Python {'.'.join(floor)}+" in text,
                f"engine {name}: Python 하한 또는 오류 안내가 {constraint}와 불일치")
    docs = re.findall(r"Python (\d+)\.(\d+)(?:\+| 이상)", read(root / "README.md"))
    require(bool(docs) and set(docs) == {floor}, f"README.md: Python 하한 {constraint} 불일치")


def _verify(root: Path, *, files=None, history=None, channel="both") -> tuple[StandardRef, dict]:
    m = standard.load_manifest(root / "standard")
    current, index = validate_bundle(m)
    verify_adapters(root, m)
    require(bool(index), "기본판에 workflow.guides가 필요합니다")
    guide_paths = {p for pair in m["workflow"]["guides"].values() for p in pair.values()}
    require(guide_paths == {p.relative_to(root / "docs/guides").as_posix() for p in (root / "docs/guides").rglob("*.md")},
            "docs/guides: 선언과 배포 파일 불일치")
    entries = versions.read_index(m, optional=True)
    for key, row in entries.items():
        ref, _ = validate_bundle(versions.load_archive(m, row["path"]))
        where = f"{versions.INDEX}: {row['path']}"
        require((ref.edition, ref.version) == key, f"{where} 식별자 불일치 (기대 {key}, 실제 {(ref.edition, ref.version)})")
        require(ref.digest == row.get("digest"), f"{where} {key} SHA-256 지문 누락 또는 불일치")
    versions.verify_support(m, entries)
    # 배포 후보 자체가 보관본에 고정돼 있어도 일반 프로젝트 검사는 통과할 수 있다.
    path = safe_path(root, versions.marker_path(m))
    require(path.is_file(), f"자체 마커 누락: {path}")
    marker = yaml_io.load(path, manifest=True)
    for field, value in profile.pinned({}, current).items():
        require(marker.get(field) == value, f"{path} — 자체 마커 {field} 불일치 (기대 {value})")
    profile.from_dict(m, marker)
    if files is None:
        files = release_files.inventory(root)
    verify_installation(root, files)
    artifact_versions.verify(root, files, history=history, channel=channel)
    return current, index


def verify(root: Path, *, files=None, history=None, channel="both") -> dict:
    """빌드 훅과 파생판 준비 도구에는 검증된 기본판의 가이드 색인을 반환한다."""
    _, index = _verify(root, files=files, history=history, channel=channel)
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--sdist", type=Path)
    parser.add_argument("--upstream", type=Path)
    parser.add_argument("--review-input", choices=["-"])
    parser.add_argument("--candidate")
    parser.add_argument("--supply-approvals", type=Path)
    args = parser.parse_args()
    review = (args.upstream, args.review_input, args.candidate, args.supply_approvals)
    if any(arg is not None for arg in review):
        if not all(review) or len(args.roots) != 1 or args.wheel or args.sdist:
            parser.error("AC-06: TARGET --upstream SOURCE --review-input - --candidate SHA --supply-approvals DB")
        from tools.prepare_edition import prepare
        try:
            result = prepare(args.upstream, args.roots[0], args.supply_approvals,
                             sys.stdin.buffer.read(), candidate=args.candidate)
            print(f"PASS {result}")
            return 0
        except ARTIFACT_ERRORS as exc:
            parser.exit(1, f"FAIL {exc}\n")
    if (args.wheel or args.sdist) and len(args.roots) != 1:
        parser.error("--wheel, --sdist는 한 배포판씩 검사하세요")
    failed = False
    for root in args.roots:
        ref = None
        checking = "preflight"
        try:
            ref, idx = _verify(root)
            if args.sdist:
                checking = f"sdist {args.sdist}"
                verify_sdist(root, args.sdist)
            if args.wheel:
                checking = f"wheel {args.wheel}"
                verify_wheel(root, args.wheel, idx)
            print(f"PASS {root} {ref.edition} {ref.version} {ref.digest} ko/en={len(idx['ko'])}")
        except ARTIFACT_ERRORS as exc:
            failed = True
            print(f"FAIL {root} {ref.edition if ref else ''} {checking} {exc}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
