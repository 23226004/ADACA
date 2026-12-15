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


def test_pinned_build_isolated_and_rechecked(release_root, tmp_path):
    root = release_root
    (root / "ref").mkdir()
    (root / "ref/notes.md").write_text("tracked but excluded", encoding="utf-8")
    sha = commit(root)
    baseline = json.loads((root / "tools/release-baseline.json").read_text(encoding="utf-8"))
    original = (root / "src/autodocs/cli.py").read_bytes()
    (root / "src/autodocs/cli.py").write_bytes(b"# local change")
    (root / "src/autodocs/untracked.py").write_bytes(b"# untracked module")
    (root / ".standard/project.yaml").write_bytes(b"broken")
    dest = tmp_path / "output"
    args = [root, sha, baseline["repository"], baseline["edition"], dest]
    record = rc.candidate(*args)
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
    assert rc.candidate(*args, recheck=True) == record
    with pytest.raises(ManifestInvalid, match="출력"):
        rc.candidate(*args)
    (dest / "SHA256SUMS").write_bytes(b"edited")
    with pytest.raises(ManifestInvalid, match="SHA256SUMS"):
        rc.candidate(*args, recheck=True)


def test_wrong_identity_and_partial_build_leave_no_candidate(release_root, tmp_path, monkeypatch):
    root = release_root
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
        rc.candidate(root, sha, repository, edition, dest)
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
