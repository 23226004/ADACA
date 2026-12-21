"""ADR-003: compute exact paths from approved declarations, never a directory walk."""
from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Callable
from pathlib import Path

from autodocs.foundation import ManifestInvalid
from autodocs.platform import yaml_io

# Changes to executable inputs require a reviewed path change.
MODULES = """
__init__.py __main__.py cli.py customization/__init__.py
features/__init__.py features/adopt.py features/audit.py features/checks/__init__.py
features/checks/docs.py features/checks/meta.py features/checks/structure.py
features/init.py features/layout.py features/profile.py features/project.py
features/release.py features/render.py features/report.py features/state.py features/workflow.py features/work_documents.py
foundation/__init__.py foundation/errors.py foundation/paths.py foundation/types.py
platform/__init__.py platform/fs.py platform/guides.py platform/imports.py
platform/manifest_schema.py platform/standard.py platform/versions.py platform/yaml_io.py
""".split()
BUILD = """
pyproject.toml hatch_build.py README.md uv.lock .standard/project.yaml
tools/verify_release.py tools/release_files.py tools/package_checks.py
tools/artifact_versions.py tools/supply_history.py tools/supply_ledger.py
""".split()
BASELINE = "tools/release-baseline.json"
INSTALL = ("install.sh", "install.ps1", ".claude-plugin/marketplace.json")
RUNTIME = """
.claude-plugin/plugin.json
bin/autodocs bin/py.sh hooks/_common.py hooks/hooks.json
""".split()
HOOKS = {
    "session-start": ("SessionStart", "session_start.py"),
    "post-write-docs": ("PostToolUse", "post_write.py"),
    "stop-check": ("Stop", "stop.py"),
}


def canonical(name: str) -> str:
    """Reject ambiguous tar, zip, Git and local filesystem names before joining paths."""
    if (not name or "\\" in name or ":" in name or unicodedata.normalize("NFC", name) != name
            or any(ord(c) < 32 for c in name)
            or any(not part or part.rstrip(" .") != part for part in name.split("/"))):
        raise ManifestInvalid(f"배포 경로 오류: {name!r}")
    return name


def regular(root: Path, name: str) -> Path:
    path = root
    for part in canonical(name).split("/"):
        path = path / part
        if path.is_symlink():
            raise ManifestInvalid(f"배포 파일 링크 금지: {name}")
    if not path.is_file():
        raise ManifestInvalid(f"필수 배포 파일 누락 또는 일반 파일 아님: {name}")
    return path


def _bundle(read: Callable[[str], bytes], prefix: str, guide_dir: str, add: Callable[[str, str], None]) -> dict:
    def document(rel):
        path = canonical(prefix + rel)
        add(path, "both")
        return yaml_io.loads(read(path).decode("utf-8"), where=path, manifest=True)

    entry = document("manifest.yaml")
    model = dict(entry)
    for key, rel in entry.get("sections", {}).items():
        if not rel.startswith("sections/") or not rel.endswith(".yaml"):
            raise ManifestInvalid(f"표준 영역 경로 오류: {rel}")
        model[key] = document(rel)
    docs = model["docs"]
    for rel in [docs["pointer_template"], *(v["template"] for v in docs["types"].values())]:
        if not rel.startswith("templates/") or not rel.endswith((".md", ".yaml")):
            raise ManifestInvalid(f"템플릿 경로 오류: {rel}")
        add(prefix + rel, "both")
    for pair in model["workflow"].get("guides", {}).values():
        for rel in pair.values():
            if not rel.endswith(".md"):
                raise ManifestInvalid(f"가이드 경로 오류: {rel}")
            add(guide_dir + rel, "both")
    return model


def select(read: Callable[[str], bytes], exists: Callable[[str], bool]) -> dict[str, str]:
    """Assign version responsibilities at selection time, including derived editions."""
    paths = {}
    seen = set()

    def add(name: str, role: str):
        key = canonical(name).casefold()
        if key in seen or role not in ("engine", "both", "receipt"):
            raise ManifestInvalid(f"배포 파일 중복·경로 충돌 또는 미분류: {name}")
        seen.add(key)
        paths[name] = role

    add(BASELINE, "receipt")
    for name in (*BUILD, *INSTALL):
        add(name, "engine")
    for name in (*RUNTIME, "standard/DECISIONS.md"):
        add(name, "both")
    for name in MODULES:
        add("src/autodocs/" + name, "both")
    model = _bundle(read, "standard/", "docs/guides/", add)
    index = "standard/versions/index.yaml"
    if exists(index):
        add(index, "both")
        for row in yaml_io.loads(read(index).decode("utf-8"), where=index, manifest=True)["versions"]:
            rel = canonical(row["path"])
            if not rel.startswith("versions/") or row["edition"] != model["standard"]["edition"]:
                raise ManifestInvalid(f"보관본 경로 또는 배포판 불일치: {rel}")
            prefix = "standard/" + rel + "/"
            _bundle(read, prefix, prefix + "guides/", add)

    for tool, folder in (("codex", "adapters/codex"), ("claude", "skills")):
        for item in model["adapters"][tool]["provides"]:
            for skill in item.get("skills", []):
                add(f"{folder}/{skill}/SKILL.md", "engine" if tool == "codex" else "both")
            for command in item.get("commands", []):
                add(f"commands/{command}.md", "both")
            for hook in item.get("hooks", []):
                add("hooks/" + HOOKS[hook][1], "both")
    return dict(sorted(paths.items()))


def entry(name: str, role: str, mode: str, data: bytes) -> dict:
    if mode not in ("100644", "100755") or (name == BASELINE and mode != "100644"):
        raise ManifestInvalid(f"{name}: Git 모드 오류 {mode}")
    if role not in ("engine", "both", "receipt") or (name == BASELINE) != (role == "receipt"):
        raise ManifestInvalid(f"{name}: 배포 파일 역할 오류")
    return {"role": role, "mode": mode, "sha256": hashlib.sha256(data).hexdigest()}


def inventory(root: Path) -> dict[str, dict]:
    """Git-free rebuild. The candidate builder restores executable bits before this step."""
    selected = select(lambda p: regular(root, p).read_bytes(),
                      lambda p: (root / p).is_symlink() or (root / p).exists())
    result = {}
    for name, role in selected.items():
        path = regular(root, name)
        mode = "100755" if path.stat().st_mode & 0o111 else "100644"
        result[name] = entry(name, role, mode, path.read_bytes())
    return result


def source_files(root: Path, files: dict | None = None) -> dict[str, Path]:
    if files is None:
        files = inventory(root)
    return {name: regular(root, name) for name in files}


def wheel_files(files: dict[str, Path]) -> dict[str, Path]:
    mapping = (("src/autodocs/", "autodocs/"), ("standard/", "autodocs/standard/"),
               ("docs/guides/", "autodocs/guides/"))
    return {dest + name[len(prefix):]: path for name, path in files.items()
            for prefix, dest in mapping if name.startswith(prefix)}


def index_bytes(index: dict) -> bytes:
    import json
    return (json.dumps(index, sort_keys=True, indent=2) + "\n").encode("utf-8")
