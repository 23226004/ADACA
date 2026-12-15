"""ADR-002: 직전 배포 커밋의 설치 내용과 후보를 비교한다. 후보 자신을 기준으로 삼지 않는다."""
from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from autodocs.foundation import ManifestInvalid

BASELINE = "tools/release-baseline.json"
PLUGIN = ".claude-plugin/plugin.json"
MARKET = ".claude-plugin/marketplace.json"
SHARED = ("src/autodocs", "standard", "docs/guides")


def _version(value, location: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        raise ManifestInvalid(f"{location}: 버전은 major.minor.patch 형식이어야 합니다")
    return value


def _toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ManifestInvalid(f"{path.name}: {exc}") from exc


def _json(path: Path) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ManifestInvalid(f"{path.name}: {key} 중복")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def engine_version(root: Path) -> str:
    project = _toml(root / "pyproject.toml")["project"]
    if project.get("name") != "autodocs":
        raise ManifestInvalid("pyproject.toml: project.name 불일치")
    return _version(project.get("version"), "pyproject.toml: project.version")


def plugin_version(root: Path) -> str:
    return _version(_json(root / PLUGIN).get("version"), PLUGIN)


def _digest(root: Path, folders: tuple[str, ...], metadata: dict) -> str:
    hasher = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode())
    for folder in folders:
        for file in sorted((root / folder).rglob("*")):
            if not file.is_file() or file.name == ".DS_Store" or file.suffix == ".pyc" or "__pycache__" in file.parts:
                continue
            hasher.update(file.relative_to(root).as_posix().encode() + b"\0")
            hasher.update(hashlib.sha256(file.read_bytes()).digest())
    return hasher.hexdigest()


def snapshot(root: Path, commit: str) -> dict:
    """마켓플레이스는 구버전 단일 매니페스트에도 있는 배포판 식별자다."""
    market = _json(root / MARKET)
    entry, = market["plugins"]
    project = _toml(root / "pyproject.toml")
    shared = _digest(root, SHARED, {})
    hook = root / "hatch_build.py"
    engine = {"shared": shared, "package": project["project"],
              "wheel": project["tool"]["hatch"]["build"]["targets"]["wheel"],
              "hook": hashlib.sha256(hook.read_bytes()).hexdigest() if hook.exists() else None}
    # Preserve the earlier fingerprint format for commits that predate ADR-003.
    if (root / "tools/release_files.py").is_file():
        engine["build"] = project["build-system"]
        engine["sdist"] = project["tool"]["hatch"]["build"]["targets"]["sdist"]
        engine["verification"] = {
            name: hashlib.sha256((root / "tools" / name).read_bytes()).hexdigest()
            for name in ("release_files.py", "package_checks.py", "artifact_versions.py", "verify_release.py")
        }
    plugin = {"shared": shared, "manifest": _json(root / PLUGIN),
              "engine": engine_version(root), "dependencies": project["project"].get("dependencies", [])}
    return {
        "edition": market["name"], "repository": entry["repository"], "commit": commit,
        "engine": {"version": engine_version(root), "sha256": _digest(root, (), engine)},
        "plugin": {"version": plugin_version(root),
                   "sha256": _digest(root, ("bin", "commands", "hooks", "skills"), plugin)},
    }


def export_commit(repo: Path, ref: str, out: Path) -> str:
    """Git 작업 폴더의 미커밋 파일을 제외하고 지정한 커밋만 새 경로에 추출한다."""
    git = ["git", "-C", str(repo)]
    commit = subprocess.check_output([*git, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
                                     text=True).strip()
    archive = subprocess.check_output([*git, "archive", "--format=tar", commit])
    out.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        for member in files:
            if member.isfile():
                dest = out / member.name
                if not dest.resolve().is_relative_to(out.resolve()):
                    raise ManifestInvalid(f"Git 경로 오류: {member.name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(files.extractfile(member).read())
    return commit


def historical(repo: Path, ref: str) -> dict:
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "previous"
        commit = export_commit(repo, ref, out)
        return snapshot(out, commit)


def verify(root: Path) -> None:
    if not (root / "src/autodocs/__init__.py").is_file():
        raise ManifestInvalid("src/autodocs/__init__.py: 엔진 버전 조회 모듈 누락")
    locked = _toml(root / "uv.lock").get("package", [])
    if [row.get("version") for row in locked if row.get("name") == "autodocs"] != [engine_version(root)]:
        raise ManifestInvalid("uv.lock: autodocs와 pyproject.toml 버전 불일치")
    if not (root / BASELINE).is_file():
        raise ManifestInvalid(f"{BASELINE}: 직전 배포 기록이 필요합니다")
    prior = _json(root / BASELINE)
    if not re.fullmatch("[0-9a-f]{40}", prior.get("commit", "")):
        raise ManifestInvalid(f"{BASELINE}: 직전 커밋 오류")
    current = snapshot(root, prior["commit"])
    for key in ("edition", "repository"):
        if current[key] != prior.get(key):
            raise ManifestInvalid(f"{BASELINE}: {key} 불일치")
    for unit in ("engine", "plugin"):
        old, new = prior[unit], current[unit]
        version = _version(old.get("version"), f"{BASELINE}: {unit}")
        if not re.fullmatch("[0-9a-f]{64}", old.get("sha256", "")):
            raise ManifestInvalid(f"{BASELINE}: {unit} 지문 오류")
        if new == old:
            continue
        if tuple(map(int, new["version"].split("."))) <= tuple(map(int, version.split("."))):
            raise ManifestInvalid(f"{unit}: 직전 {version} 이후 설치 내용 변경 또는 버전 하락 — 버전 갱신 필요")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("ref", help="실제로 배포한 태그 또는 커밋")
    args = parser.parse_args()
    print(json.dumps(historical(args.repository, args.ref), ensure_ascii=False, indent=2))
