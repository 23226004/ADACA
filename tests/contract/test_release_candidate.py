"""ADR-003 — exercise pinned Git selection, clean rebuild and publication recheck."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from autodocs.foundation import ManifestInvalid
from tools import release_candidate as rc, release_files

ROOT = Path(__file__).resolve().parents[2]


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def commit(root):
    git(root, "init", "-q")
    git(root, "add", "--force", ".")
    git(root, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "Approved input")
    return git(root, "rev-parse", "HEAD")


def initial_supply(root):
    originals = {}
    for name in ("pyproject.toml", "uv.lock", ".claude-plugin/plugin.json"):
        path = root / name
        originals[path] = path.read_bytes()
        path.write_bytes(originals[path].replace(b'0.2.0', b'0.1.0', 1))
    previous = commit(root)
    receipt = rc.artifact_versions.historical(root, previous)
    (root / rc.artifact_versions.BASELINE).write_text(json.dumps(receipt))
    for path, data in originals.items():
        path.write_bytes(data)
    return previous


def test_pinned_build_isolated_and_rechecked(release_root, tmp_path):
    root = release_root
    (root / "ref").mkdir()
    (root / "ref/notes.md").write_text("tracked but excluded", encoding="utf-8")
    previous = initial_supply(root)
    sha = commit(root)
    baseline = json.loads((root / "tools/release-baseline.json").read_text(encoding="utf-8"))
    original = (root / "src/autodocs/cli.py").read_bytes()
    (root / "src/autodocs/cli.py").write_bytes(b"# local change")
    (root / "src/autodocs/untracked.py").write_bytes(b"# untracked module")
    (root / ".standard/project.yaml").write_bytes(b"broken")
    dest = tmp_path / "output"
    args = [root, sha, baseline["repository"], baseline["edition"], dest]
    record = rc.candidate(*args, previous=previous)
    assert record["tree"] == git(root, "rev-parse", "HEAD^{tree}")
    assert record["recovery"] == baseline
    assert record == json.loads((dest / "release.json").read_text())
    assert not any(name.startswith("ref/") for name in record["files"])
    assert "src/autodocs/untracked.py" not in record["files"]
    src, = dest.glob("*.tar.gz")
    with tarfile.open(src) as archive:
        cli, = [p for p in archive if p.name.endswith("/src/autodocs/cli.py")]
        assert archive.extractfile(cli).read() == original
        assert len(archive.getmembers()) == len(record["files"]) + 1
    assert rc.candidate(*args, recheck=True, previous=previous) == record
    with pytest.raises(ManifestInvalid, match="출력"):
        rc.candidate(*args, previous=previous)
    (dest / "SHA256SUMS").write_bytes(b"edited")
    with pytest.raises(ManifestInvalid, match="SHA256SUMS"):
        rc.candidate(*args, recheck=True, previous=previous)


def test_wrong_identity_and_partial_build_leave_no_candidate(release_root, tmp_path, monkeypatch):
    root = release_root
    previous = initial_supply(root)
    sha = commit(root)
    dest = tmp_path / "out"
    baseline = json.loads((root / "tools/release-baseline.json").read_text(encoding="utf-8"))
    repository, edition = baseline["repository"], baseline["edition"]
    for wrong_repo, wrong_edition in [(repository + "-other", edition), (repository, edition + "-other")]:
        with pytest.raises(ManifestInvalid, match="배포판"):
            rc.candidate(root, sha, wrong_repo, wrong_edition, dest)
        assert not dest.exists()
    with pytest.raises(ManifestInvalid, match="SHA"):
        rc.candidate(root, "HEAD", repository, edition, dest)

    def broken(*args):
        raise ManifestInvalid("simulated rebuild failure")

    monkeypatch.setattr(rc, "_package_pair", broken)
    with pytest.raises(ManifestInvalid, match="simulated"):
        rc.candidate(root, sha, repository, edition, dest, previous=previous)
    assert not dest.exists()


def test_reject_selected_symlink(release_root):
    name = "src/autodocs/cli.py"
    path = release_root / name
    try:
        path.rename(path.with_suffix(".old"))
        path.symlink_to("cli.old")
    except OSError as error:
        pytest.skip(str(error))
    with pytest.raises(ManifestInvalid, match="링크"):
        release_files.source_files(release_root)
    with pytest.raises(ManifestInvalid, match="일반 파일"):
        rc.Commit(release_root, commit(release_root)).stage(release_root.parent / "stage")


def test_cli_does_not_print_bad_archive_contents(release_root, tmp_path):
    baseline = json.loads((release_root / "tools/release-baseline.json").read_text(encoding="utf-8"))
    name = tmp_path / f"autodocs-{rc.artifact_versions.engine_version(release_root)}.tar.gz"
    name.write_bytes(b"private test text")
    result = subprocess.run([sys.executable, "-m", "tools.verify_release", release_root,
                             "--sdist", name], cwd=ROOT, env={**os.environ, "PYTHONPATH": "src"},
                            text=True, capture_output=True)
    assert result.returncode == 1 and baseline["edition"] in result.stdout
    assert "private test text" not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr


def test_refresh_reuses_only_the_original_files(release_root, tmp_path):
    root = release_root
    first = initial_supply(root)
    published = commit(root)
    receipt = rc.artifact_versions.historical(root, published)
    output = tmp_path / "published"
    identity = (receipt["repository"], receipt["edition"])
    original = rc.candidate(root, published, *identity, output, previous=first)
    record_hash = rc._hash(output / "release.json")
    before = {f.name: f.read_bytes() for f in output.iterdir()}
    (root / rc.artifact_versions.BASELINE).write_text(json.dumps(receipt))
    candidate = commit(root)
    with pytest.raises(ManifestInvalid, match="재발행"):
        rc.candidate(root, candidate, *identity, tmp_path / "other", previous=published)
    assert not (tmp_path / "other").exists()
    args = (root, candidate, *identity, output)
    options = dict(previous=published, recheck=True, original_record_sha256=record_hash)
    assert rc.candidate(*args, **options) == original
    assert before == {f.name: f.read_bytes() for f in output.iterdir()}
    with pytest.raises(ManifestInvalid, match="SHA-256"):
        rc.candidate(*args, previous=published, recheck=True, original_record_sha256="0" * 64)
    next(output.glob("*.whl")).write_bytes(b"changed")
    with pytest.raises(ManifestInvalid, match="해시"):
        rc.candidate(*args, **options)
