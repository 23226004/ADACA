"""ADR-003: compute exact paths from approved declarations, never a directory walk."""
from __future__ import annotations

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
features/release.py features/render.py features/report.py features/state.py features/workflow.py
foundation/__init__.py foundation/errors.py foundation/paths.py foundation/types.py
platform/__init__.py platform/fs.py platform/guides.py platform/imports.py
platform/manifest_schema.py platform/standard.py platform/versions.py platform/yaml_io.py
""".split()
BUILD = """
pyproject.toml hatch_build.py README.md uv.lock .standard/project.yaml
tools/verify_release.py tools/release_files.py tools/package_checks.py
tools/artifact_versions.py tools/release-baseline.json
""".split()
INSTALL = """
install.sh install.ps1 .claude-plugin/marketplace.json .claude-plugin/plugin.json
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


def _bundle(read: Callable[[str], bytes], prefix: str, guide_dir: str, selected: set[str]) -> dict:
    def document(rel):
        path = canonical(prefix + rel)
        selected.add(path)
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
        selected.add(canonical(prefix + rel))
    for pair in model["workflow"].get("guides", {}).values():
        for rel in pair.values():
            if not rel.endswith(".md"):
                raise ManifestInvalid(f"가이드 경로 오류: {rel}")
            selected.add(canonical(guide_dir + rel))
    return model


def select(read: Callable[[str], bytes], exists: Callable[[str], bool]) -> list[str]:
    """The reader may be backed by immutable Git blobs or by a local source tree."""
    paths = {*BUILD, *INSTALL, "standard/DECISIONS.md"}
    paths.update("src/autodocs/" + name for name in MODULES)
    model = _bundle(read, "standard/", "docs/guides/", paths)
    index = "standard/versions/index.yaml"
    if exists(index):
        paths.add(index)
        for row in yaml_io.loads(read(index).decode("utf-8"), where=index, manifest=True)["versions"]:
            rel = canonical(row["path"])
            if not rel.startswith("versions/") or row["edition"] != model["standard"]["edition"]:
                raise ManifestInvalid(f"보관본 경로 또는 배포판 불일치: {rel}")
            prefix = "standard/" + rel + "/"
            _bundle(read, prefix, prefix + "guides/", paths)

    for tool, folder in (("codex", "adapters/codex"), ("claude", "skills")):
        for item in model["adapters"][tool]["provides"]:
            for skill in item.get("skills", []):
                paths.add(f"{folder}/{skill}/SKILL.md")
            for command in item.get("commands", []):
                paths.add(f"commands/{command}.md")
            for hook in item.get("hooks", []):
                paths.add("hooks/" + HOOKS[hook][1])
    if len({canonical(p).casefold() for p in paths}) != len(paths):
        raise ManifestInvalid("배포 파일 경로 충돌")
    return sorted(paths)


def source_files(root: Path) -> dict[str, Path]:
    names = select(lambda p: regular(root, p).read_bytes(), lambda p: (root / p).exists())
    return {name: regular(root, name) for name in names}


def wheel_files(files: dict[str, Path]) -> dict[str, Path]:
    mapping = (("src/autodocs/", "autodocs/"), ("standard/", "autodocs/standard/"),
               ("docs/guides/", "autodocs/guides/"))
    return {dest + name[len(prefix):]: path for name, path in files.items()
            for prefix, dest in mapping if name.startswith(prefix)}


def index_bytes(index: dict) -> bytes:
    import json
    return (json.dumps(index, sort_keys=True, indent=2) + "\n").encode("utf-8")
