"""배포 전 소스·어댑터 및 휠을 검사한다. 각 루트는 별개로 판정한다."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from autodocs.features import checks
from autodocs.foundation import AutodocsError, ManifestInvalid, safe_path
from autodocs.platform import guides, standard, versions, yaml_io

HOOKS = {
    "session-start": ("SessionStart", "session_start.py"),
    "post-write-docs": ("PostToolUse", "post_write.py"),
    "stop-check": ("Stop", "stop.py"),
}


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ManifestInvalid(message)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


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
            require(all(token in body for token in (f"workflow --tool {tool}", "review.retry",
                                                      "workflow.completion", "guide_root")),
                    f"{path}: 공통 단계 조회 안내 누락")
        actual.append(name)
    return actual


def verify_adapters(root: Path, m: dict) -> None:
    specs = m["adapters"]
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
        require(len(filters) == 2 and set(filters) == {"Write(docs/**/*.md)", "Edit(docs/**/*.md)"},
                "hooks.json: 문서 Write/Edit 등록 불일치")
    for launcher in ("bin/autodocs", "bin/py.sh"):
        require((root / launcher).is_file(), f"{launcher} 누락")


def verify_marketplace(root: Path, spec: dict, readme: str) -> None:
    market = json.loads(read(root / ".claude-plugin/marketplace.json"))
    plugin = json.loads(read(root / ".claude-plugin/plugin.json"))
    entry, = market["plugins"]
    repo, store, name = spec["repository"], spec["marketplace"], spec["plugin"]
    url = f"https://github.com/{repo}"
    require(market["name"] == store and entry["source"] == "./" and
            entry["name"] == plugin["name"] == name and entry["version"] == plugin["version"] and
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


def verify(root: Path) -> dict:
    m = standard.load_manifest(root / "standard")
    checks.bind(m)
    verify_adapters(root, m)
    items = guides.index(m)
    files = {p for pair in m["workflow"]["guides"].values() for p in pair.values()}
    require(files == {p.relative_to(root / "docs/guides").as_posix() for p in (root / "docs/guides").rglob("*.md")},
            "docs/guides: 선언과 배포 파일 불일치")
    archive = root / "standard" / versions.INDEX
    if archive.is_file():
        for row in yaml_io.load(archive, manifest=True)["versions"]:
            old = standard.load_manifest(safe_path(root / "standard", row["path"]))
            if "guides" in old["workflow"]:
                guides.index(old)
            ref = versions.fingerprint(old)
            require((ref.edition, ref.version, ref.digest) == (row["edition"], row["version"], row["digest"]),
                    f"{archive}: {row['path']} 버전 색인 불일치")
    return guides.references(items)


def verify_wheel(root: Path, wheel: Path, index: dict) -> None:
    with ZipFile(wheel) as z:
        require(json.loads(z.read("autodocs/guide-index.json")) == index, "휠 가이드 색인 불일치")
        for folder, prefix, pattern in (("docs/guides", "guides/", "*.md"), ("standard", "standard/", "*"),
                                        ("src/autodocs", "", "*.py")):
            base = root / folder
            files = {"autodocs/" + prefix + p.relative_to(base).as_posix(): p
                     for p in base.rglob(pattern) if p.is_file() and p.name != ".DS_Store"}
            if prefix:
                actual = {p for p in z.namelist() if p.startswith("autodocs/" + prefix) and not p.endswith("/")}
                require(actual == files.keys(), f"휠 {prefix} 누락 또는 추가 파일: {actual ^ files.keys()}")
            for name, path in files.items():
                require(z.read(name) == path.read_bytes(), f"휠 원본 불일치: {name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+")
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--upstream", type=Path)
    args = parser.parse_args()
    if args.wheel and len(args.roots) != 1:
        parser.error("--wheel 은 한 배포판씩 검사하세요")
    failed = False
    for root in args.roots:
        try:
            idx = verify(root)
            if args.upstream:
                from tools.prepare_edition import compare
                compare(args.upstream, root)
            if args.wheel:
                verify_wheel(root, args.wheel, idx)
            ref = versions.fingerprint(standard.load_manifest(root / "standard"))
            print(f"PASS {root} {ref.edition} {ref.version} {ref.digest} ko/en={len(idx['ko'])}")
        except (AutodocsError, OSError, BadZipFile, KeyError, ValueError, TypeError, AttributeError) as exc:
            failed = True
            print(f"FAIL {root} {exc}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
