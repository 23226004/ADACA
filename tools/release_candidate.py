"""ADR-003: build or recheck an isolated package pair from an approved Git commit."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.platform import yaml_io
from tools import artifact_versions, release_files, supply_history, supply_ledger
from tools.verify_release import ARTIFACT_ERRORS, require, verify, verify_sdist, verify_wheel


class Commit:
    """Resolve the entire inventory once. Never use checkout bytes for staged inputs."""

    def __init__(self, repo: Path, sha: str):
        self.repo = repo
        require(bool(re.fullmatch("[0-9a-f]{40}", sha)), "승인한 전체 커밋 SHA가 필요합니다")
        self.sha = sha
        require(self.git("cat-file", "-t", sha).strip() == b"commit", "커밋 SHA 불일치")
        self.tree = self.git("rev-parse", sha + "^{tree}").decode().strip()
        self.entries = {}
        for line in self.git("ls-tree", "-rz", self.tree).split(b"\0"):
            if line:
                entry, name = line.split(b"\t", 1)
                self.entries[os.fsdecode(name)] = entry.decode().split()
        self.cache = {}

    def git(self, *args) -> bytes:
        result = subprocess.run(["git", "--no-replace-objects", "-C", self.repo, *args],
                                capture_output=True, timeout=60)
        require(result.returncode == 0, f"Git {args[0]} 오류: {self.sha}")
        return result.stdout

    def read(self, name: str) -> bytes:
        if name not in self.cache:
            require(name in self.entries, f"커밋에서 배포 파일 누락: {name}")
            mode, kind, oid = self.entries[name]
            require(kind == "blob" and mode in ("100644", "100755"), f"일반 파일 아님: {name}")
            self.cache[name] = self.git("cat-file", "blob", oid)
        return self.cache[name]

    def stage(self, root: Path) -> dict:
        files = {}
        for name, role in release_files.select(self.read, self.entries.__contains__).items():
            data = self.read(name)
            mode = self.entries[name][0]
            _write(root / name, data, int(mode[-3:], 8))
            files[name] = release_files.entry(name, role, mode, data)
        return files


def _write(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    path.chmod(mode)


def _build(root: Path, target: str, dest: Path, channel: str) -> Path:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTHON", "HATCH_", "AUTODOCS_")) and k != "SOURCE_DATE_EPOCH"}
    if channel == "engine":
        env["AUTODOCS_ENGINE_ONLY"] = "1"
    result = subprocess.run([sys.executable, "-I", "-B", "-m", "hatchling", "build", "-t", target,
                             "-d", dest], cwd=root, env=env, capture_output=True, timeout=180)
    require(result.returncode == 0, f"{target} 격리 빌드 실패")
    files = list(dest.iterdir())
    require(len(files) == 1, f"{target} 산출물 수 오류")
    return release_files.regular(dest, files[0].name)


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _record(commit, edition, version_info, files, packages):
    return {
        "repository": version_info["repository"], "edition": edition, "commit": commit.sha,
        "tree": commit.tree, "standard": version_info["standard"],
        "engine": version_info["engine"], "plugin": version_info["plugin"],
        "recovery": version_info["recovery"], "files": files,
        "channel": version_info["channel"], "fingerprints": version_info["fingerprints"],
        "artifacts": {p.name: _hash(p) for p in packages},
        "tools": {"python": platform.python_version(), "git": commit.git("--version").decode().strip(),
                  **{key: version(key) for key in ("hatchling", "pyyaml", "packaging", "pathspec", "pluggy")}},
    }


def _package_pair(reference, tmp, source, index, files, channel):
    # Validate members before writing any archive bytes. Use only the checked paths
    # and bytes, never tar extraction, symlinks or a second read of a supplied archive.
    data = verify_sdist(reference, source, files=files)
    rebuilt = tmp / "rebuild"
    for name, contents in data.items():
        mode = int(files[name]["mode"][-3:], 8) if name != "PKG-INFO" else 0o644
        _write(rebuilt / name, contents, mode)
    wheel = _build(rebuilt, "wheel", tmp / "wheel", channel)
    verify_wheel(reference, wheel, index, files=files)
    return wheel


def _original(repo, previous, folder, output, repository, edition, record_hash):
    """A receipt refresh may recheck the pinned original, never replace it with a rebuild."""
    path = release_files.regular(output, "release.json")
    require(record_hash, "최초 발행 기록의 승인된 SHA-256 필요")
    record = artifact_versions.read_original(repo, previous, path, record_hash, folder)
    require((record["repository"], record["edition"]) == (repository, edition)
            and record["channel"] in ("engine", "both"), "최초 발행 이력 불일치")
    require({p.name for p in output.iterdir()} == set(record["artifacts"]) | {"SHA256SUMS", "release.json"},
            "최초 발행 파일 목록 불일치")
    verify_artifacts(output, record)
    return record


def verify_artifacts(output, record):
    """Check both published files and the exact checksum manifest against the pinned record."""
    version = record["engine"]
    source, wheel = f"autodocs-{version}.tar.gz", f"autodocs-{version}-py3-none-any.whl"
    require(set(record["artifacts"]) == {source, wheel}, "최초 발행 파일 목록 불일치")
    sums = ""
    for name in (source, wheel):
        digest = _hash(release_files.regular(output, name))
        require(record["artifacts"][name] == digest, f"최초 발행 해시 불일치: {name}")
        sums += f"{digest}  {name}\n"
    require(release_files.regular(output, "SHA256SUMS").read_bytes() == sums.encode(), "SHA256SUMS 불일치")


def verify_original(repo: Path, sha: str, repository: str, edition: str, output: Path,
                    record_hash: str) -> dict:
    """Check delivered bytes against an independent record hash without a candidate build."""
    require(output.is_dir() and not output.is_symlink(), "최초 발행 폴더 필요")
    with TemporaryDirectory() as tmp:
        return _original(repo, sha, Path(tmp) / "original", output, repository, edition, record_hash)


def candidate(repo: Path, sha: str, repository: str, edition: str, output: Path, *,
              previous=None, previous_plugin=None, channel="both", recheck=False,
              original_record_sha256=None, approvals: Path | None = None, first_engine=None):
    require(channel in ("engine", "both"), "플러그인 전용 검사는 check_upgrade를 사용하세요")
    require(first_engine is None or channel == "both", "최초 엔진은 공동 후보 필요")
    commit = Commit(repo, sha)
    require(not output.is_symlink(), "출력 경로 링크 금지")
    if recheck:
        require(output.is_dir(), "검증할 후보 디렉터리가 없습니다")
    else:
        require(not output.exists(), "새 출력 경로를 사용하세요")
        output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=None if recheck else output.parent) as folder:
        tmp = Path(folder).resolve()
        reference = tmp / "reference"
        files = commit.stage(reference)
        marker = yaml_io.load(reference / ".standard/project.yaml", manifest=True)
        baseline = artifact_versions.receipt(reference)
        require(marker["standard_edition"] == edition and baseline["repository"] == repository,
                "승인한 저장소 또는 배포판 불일치")
        def history_snapshot():
            return artifact_versions.trusted_history(repo, baseline, sha, previous, previous_plugin,
                                                     approvals=approvals, first_engine=first_engine)

        history = history_snapshot()
        index = verify(reference, files=files, history=history, channel=channel)
        fingerprints = artifact_versions.snapshot(reference, sha, files)
        if first_engine is None and fingerprints["engine"]["version"] == baseline["engine"]["version"]:
            require(recheck, "같은 버전 재발행 금지 — 최초 발행본을 재검증하세요")
            if approvals is not None:
                if approvals.is_file():
                    with supply_ledger.transaction(approvals, repo) as db:
                        approval = supply_ledger.read(db)["delivered"]["engine"]
                    require(approval["commit"] == previous, "직전 엔진 승인 변경")
                else:
                    approval, _ = supply_history.load_approval(approvals, repo, "engine", previous)
                require(original_record_sha256 == approval["record_sha256"], "최초 승인 SHA-256 불일치")
            return _original(repo, previous, tmp / "original", output, repository, edition, original_record_sha256)
        require(original_record_sha256 is None, "최초 발행 기록은 같은 버전 재검증에만 사용하세요")
        info = {"channel": channel, "fingerprints": fingerprints,
                "repository": repository, "engine": artifact_versions.engine_version(reference),
                "plugin": artifact_versions.plugin_version(reference), "recovery": baseline,
                "standard": {"version": marker["standard_version"], "digest": marker["standard_digest"]}}
        archive = _build(shutil.copytree(reference, tmp / "input"), "sdist", tmp / "sdist", channel)
        if recheck:
            supplied = release_files.regular(output, archive.name)
            verify_sdist(reference, supplied, files=files)
            require(_hash(supplied) == _hash(archive), f"소스 배포본 해시 불일치: {archive.name}")
            archive = supplied
        wheel = _package_pair(reference, tmp, archive, index, files, channel)
        if recheck:
            supplied = release_files.regular(output, wheel.name)
            verify_wheel(reference, supplied, index, files=files)
            require(_hash(supplied) == _hash(wheel), f"휠 재빌드 해시 불일치: {wheel.name}")
            wheel = supplied
        packages = [archive, wheel]
        record = _record(commit, edition, info, files, packages)
        evidence = {
            "release.json": (json.dumps(record, indent=2, sort_keys=True) + "\n").encode(),
            "SHA256SUMS": "".join(f"{digest}  {name}\n" for name, digest in record["artifacts"].items()).encode(),
        }
        if recheck:
            expected = set(evidence) | set(record["artifacts"])
            require({p.name for p in output.iterdir()} == expected, "후보 디렉터리 파일 목록 불일치")
            for name, contents in evidence.items():
                require(release_files.regular(output, name).read_bytes() == contents, f"검증 기록 불일치: {name}")
        else:
            ready = tmp / "ready"
            ready.mkdir()
            for package in packages:
                shutil.copyfile(package, ready / package.name)
            for name, contents in evidence.items():
                _write(ready / name, contents, 0o644)
        for name, digest in record["artifacts"].items():
            require(_hash((output if recheck else ready) / name) == digest, f"최종 해시 불일치: {name}")
        if first_engine is not None:
            require(history_snapshot() == history, "빌드 중 최초 공급 기준 변경")
        if not recheck:
            ready.rename(output)
        return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--commit", required=True)
    parser.add_argument("--repository", required=True, help="승인한 저장소의 HTTPS URL")
    parser.add_argument("--edition", required=True)
    parser.add_argument("--output", required=True, type=Path)
    prior = parser.add_mutually_exclusive_group()
    prior.add_argument("--previous", help="외부에서 확인한 직전 공급 커밋 전체 SHA")
    prior.add_argument("--first-engine", help="최초 엔진 미발행 결정 원본의 SHA-256")
    parser.add_argument("--previous-plugin", help="플러그인의 직전 커밋이 다르면 별도로 지정")
    parser.add_argument("--channel", choices=("both", "engine"), default="both")
    parser.add_argument("--original-record-sha256", help="같은 버전 재검사 시 보존한 release.json의 해시")
    parser.add_argument("--recheck", action="store_true", help="게시 직전 기존 후보를 읽기 전용으로 재검증")
    parser.add_argument("--supply-approvals", type=Path, help="공급 이력 SQLite 파일 또는 오프라인 승인 디렉터리")
    parser.add_argument("--verify-original", action="store_true", help="기존 발행 파일만 읽기 전용으로 검증")
    args = parser.parse_args()
    try:
        if args.verify_original:
            if (args.recheck or args.previous or args.first_engine is not None or args.previous_plugin or args.supply_approvals
                    or not args.original_record_sha256):
                parser.error("--verify-original requires --original-record-sha256 without candidate options")
            record = verify_original(args.repo, args.commit, args.repository, args.edition, args.output,
                                     args.original_record_sha256)
        else:
            if not args.previous and args.first_engine is None:
                parser.error("--previous or --first-engine is required for a candidate")
            record = candidate(args.repo, args.commit, args.repository, args.edition, args.output,
                               recheck=args.recheck, previous=args.previous, previous_plugin=args.previous_plugin,
                               channel=args.channel, original_record_sha256=args.original_record_sha256,
                               approvals=args.supply_approvals, first_engine=args.first_engine)
    except ARTIFACT_ERRORS as exc:
        print(f"FAIL {args.edition} {args.output} {exc}", file=sys.stderr)
        return 1
    print(f"PASS {args.edition} {record['commit']} {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
