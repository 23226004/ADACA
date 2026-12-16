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
from tests.contract.release_versions import next_patch, set_engine, set_plugin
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
    av = rc.artifact_versions
    # A real unmarked 0.1.0 supply predates the inventory module.
    selector = root / "tools/release_files.py"
    paths = (root / "pyproject.toml", root / "uv.lock", root / av.PLUGIN, selector)
    originals = {path: path.read_bytes() for path in paths}
    try:
        set_engine(root, "0.1.0")
        set_plugin(root, "0.1.0")
        selector.unlink()
        previous = commit(root)
        receipt = av.historical(root, previous)
        assert receipt["engine"]["version"] == receipt["plugin"]["version"] == "0.1.0"
        (root / av.BASELINE).write_text(json.dumps(receipt))
    finally:
        for path, data in originals.items():
            path.write_bytes(data)
    return previous


def test_independent_versions_and_legacy_round_trip(release_root):
    root = release_root
    av = rc.artifact_versions
    # The same version may also appear in unrelated dependencies and text.
    engine = av.engine_version(root)
    with (root / "uv.lock").open("a", encoding="utf-8") as lock:
        lock.write(f'\n[[package]]\nname = "fixture"\nversion = "{engine}"\n')
    plugin = json.loads((root / av.PLUGIN).read_bytes())
    plugin["description"] = av.plugin_version(root)
    (root / av.PLUGIN).write_text(json.dumps(plugin), encoding="utf-8")
    set_engine(root, next_patch(engine))
    assert av.plugin_version(root) == plugin["version"]
    set_plugin(root, next_patch(next_patch(plugin["version"])))
    assert av.engine_version(root) == next_patch(engine)
    assert av._toml(root / "uv.lock")["package"][-1]["version"] == engine
    assert json.loads((root / av.PLUGIN).read_bytes())["description"] == plugin["description"]
    paths = [root / name for name in ("pyproject.toml", "uv.lock", av.PLUGIN, "tools/release_files.py")]
    original = [p.read_bytes() for p in paths]
    initial_supply(root)
    assert [p.read_bytes() for p in paths] == original


def test_patch_is_numeric_and_fixture_writes_must_change(release_root):
    assert next_patch("1.4.9") == "1.4.10"
    with pytest.raises(AssertionError, match="engine fixture"):
        set_engine(release_root, rc.artifact_versions.engine_version(release_root))
    with pytest.raises(AssertionError, match="plugin fixture"):
        set_plugin(release_root, rc.artifact_versions.plugin_version(release_root))


def test_pinned_build_isolated_and_rechecked(release_root, tmp_path):
    root = release_root
    (root / "ref").mkdir()
    (root / "ref/notes.md").write_text("tracked but excluded", encoding="utf-8")
    previous = initial_supply(root)
    sha = commit(root)
    baseline = json.loads((root / "tools/release-baseline.json").read_text(encoding="utf-8"))
    altered = dict(baseline, engine=dict(baseline["engine"], sha256="0" * 64))
    with pytest.raises(ManifestInvalid, match="구형"):
        rc.artifact_versions.trusted_history(root, altered, sha, previous, None)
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


def test_refresh_reuses_only_the_original_files(release_root, tmp_path, pin_supply, monkeypatch):
    root = release_root
    first = initial_supply(root)
    published = commit(root)
    receipt = rc.artifact_versions.snapshot(root, published)
    output = tmp_path / "published"
    identity = (receipt["repository"], receipt["edition"])
    original = rc.candidate(root, published, *identity, output, previous=first)
    approvals = pin_supply(root, published, original=output / "release.json")
    record_hash = rc._hash(output / "release.json")
    with monkeypatch.context() as m:
        def forbidden(*args):
            pytest.fail("original verification must not select or rebuild")

        m.setattr(release_files, "select", forbidden)
        m.setattr(rc, "_build", forbidden)
        assert rc.verify_original(root, published, *identity, output, record_hash) == original
    before = {f.name: f.read_bytes() for f in output.iterdir()}
    (root / rc.artifact_versions.BASELINE).write_text(json.dumps(receipt))
    candidate = commit(root)
    with pytest.raises(ManifestInvalid, match="재발행"):
        rc.candidate(root, candidate, *identity, tmp_path / "other", previous=published, approvals=approvals)
    assert not (tmp_path / "other").exists()
    args = (root, candidate, *identity, output)
    options = dict(previous=published, approvals=approvals, recheck=True, original_record_sha256=record_hash)
    assert rc.candidate(*args, **options) == original
    assert before == {f.name: f.read_bytes() for f in output.iterdir()}
    with pytest.raises(ManifestInvalid, match="SHA-256"):
        rc.candidate(*args, previous=published, approvals=approvals, recheck=True, original_record_sha256="0" * 64)
    next(output.glob("*.whl")).write_bytes(b"changed")
    with pytest.raises(ManifestInvalid, match="해시"):
        rc.candidate(*args, **options)


def test_plugin_only_delivery_with_legacy_engine(release_root, pin_supply):
    root = release_root
    av = rc.artifact_versions
    engine = initial_supply(root)
    plugin = commit(root)
    approvals = pin_supply(root, plugin, channel="plugin")
    split = av.historical(root, engine, plugin, approvals=approvals)
    assert split["engine"]["format"] == "v1" and split["plugin"]["format"] == "v2"
    history = av.trusted_history(root, split, "f" * 40, engine, plugin, approvals=approvals)
    assert history["engine"] is None and history["plugin"] == av.projection(
        root, release_files.inventory(root), "plugin")
    (approvals / "plugin.json").unlink()
    with pytest.raises(ManifestInvalid, match="승인"):
        av.historical(root, engine, plugin, approvals=approvals)
