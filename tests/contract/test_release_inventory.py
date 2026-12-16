"""ADR-004: regression cases at the version and installation boundaries."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from autodocs.foundation import ManifestInvalid
from tools import artifact_versions as av, release_files as rf, release_candidate as rc
from tools.verify_release import verify


def save(root, record):
    (root / av.BASELINE).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], text=True).strip()


def commit(root):
    git(root, "add", "-f", ".")
    git(root, "-c", "user.name=Local", "-c", "user.email=local@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture")
    return git(root, "rev-parse", "HEAD")


@pytest.mark.parametrize("name", ["install.sh", "install.ps1", "README.md", "uv.lock",
                                  ".claude-plugin/marketplace.json", ".standard/project.yaml"])
def test_sdist_only_bytes_must_change_engine(release_root, name):
    root = release_root
    prior = av.snapshot(root, "a" * 40)
    save(root, prior)
    (root / name).write_bytes((root / name).read_bytes() + b"\n")
    assert av.snapshot(root, "b" * 40)["plugin"]["sha256"] == prior["plugin"]["sha256"]
    with pytest.raises(ManifestInvalid, match="engine"):
        av.verify(root)


def test_permission_only_change(release_root):
    save(release_root, av.snapshot(release_root, "a" * 40))
    (release_root / "bin/autodocs").chmod(0o644)
    with pytest.raises(ManifestInvalid, match="bin/autodocs"):
        verify(release_root)


@pytest.mark.parametrize("path", ["install.sh", "install.ps1", "bin/py.sh"])
def test_installer_floor_even_with_higher_version(release_root, path):
    f = release_root / path
    f.write_text(f.read_text().replace("3,10", "3,11").replace("3, 10", "3, 11"))
    with pytest.raises(ManifestInvalid, match="Python"):
        verify(release_root)


def test_nonrelease_files_dont_force_bump(release_root):
    prior = av.snapshot(release_root, "a" * 40)
    for file in ("hooks/extra.py", "src/autodocs/local.py", "standard/templates/local.md"):
        (release_root / file).write_text("local")
    assert av.snapshot(release_root, "a" * 40) == prior


def test_v2_canonical_wire_format_and_effective_fields(release_root):
    root = release_root
    files = rf.inventory(root)
    assert files[av.BASELINE]["role"] == "receipt"
    current = av.snapshot(root, "a" * 40)
    for unit in av.UNITS:
        assert current[unit]["format"] == "v2"
        rows = []
        for name in sorted(files, key=lambda s: s.encode("utf-8")):
            plugin = name.startswith(("src/autodocs/", "standard/", "docs/guides/", "bin/",
                                      "commands/", "hooks/", "skills/")) or name == av.PLUGIN
            if name == av.BASELINE or (unit == "plugin" and not plugin):
                continue
            path = root / name
            rows.append([name, "100755" if path.stat().st_mode & 0o111 else "100644",
                         hashlib.sha256(path.read_bytes()).hexdigest()])
        project = av._toml(root / "pyproject.toml")["project"]
        fields = {k: project[k] for k in ("dependencies", "version", "requires-python")} if unit == "plugin" else {}
        encoded = json.dumps(["v2", current["repository"], current["edition"], unit, rows, fields],
                             ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        assert current[unit]["sha256"] == hashlib.sha256(encoded).hexdigest()
        assert av.fingerprint(current, unit, rows, fields) == current[unit]["sha256"]
        assert av.fingerprint(dict(current, edition="other"), unit, rows, fields) != current[unit]["sha256"]
    p = root / "pyproject.toml"
    p.write_text(p.read_text().replace('>=3.10"', '>=3.11"'))
    assert av.snapshot(root, "a" * 40)["plugin"] != current["plugin"]


def test_invalid_inventory_and_duplicate_paths(release_root, monkeypatch):
    with pytest.raises(ManifestInvalid):
        rf.entry("new", "unknown", "100644", b"")
    with pytest.raises(ManifestInvalid):
        rf.entry(av.BASELINE, "receipt", "100755", b"")
    monkeypatch.setattr(rf, "BUILD", [*rf.BUILD, "README.md"])
    with pytest.raises(ManifestInvalid, match="중복"):
        rf.inventory(release_root)


def test_git_restores_modes_and_ignores_checkout(release_root, tmp_path, pin_supply):
    git(release_root, "init", "-q")
    prior = commit(release_root)
    ref = av.snapshot(release_root, prior)
    approvals = pin_supply(release_root, prior)
    (release_root / "bin/autodocs").chmod(0o644)
    dest = tmp_path / "prior"
    av.export_commit(release_root, prior, dest)
    assert (dest / "bin/autodocs").stat().st_mode & 0o111
    assert av.historical(release_root, prior, approvals=approvals) == ref == av.snapshot(dest, prior)


@pytest.mark.parametrize("case", ["installer", "launcher", "hook", "receipt", "plugin-format", "stale", "self"])
def test_reject_before_build_with_path_or_history(release_root, tmp_path, monkeypatch, case, pin_supply):
    root = release_root
    git(root, "init", "-q")
    prev = commit(root)
    approvals = pin_supply(root, prev)
    receipt = av.historical(root, prev, approvals=approvals)
    if case == "receipt":
        receipt["engine"]["sha256"] = "a" * 64
    if case == "plugin-format":
        receipt["plugin"]["format"] = "v9"
    save(root, receipt)
    if case == "installer":
        path = root / "install.sh"
        path.write_text(path.read_text().replace("3,10", "3,11"))
    elif case == "launcher":
        (root / "bin/autodocs").chmod(0o644)
    elif case == "hook":
        with (root / "hooks/stop.py").open("a") as f:
            f.write("\n")
    elif case == "stale":
        prev = commit(root)
        (root / "note.md").write_text("different commit")
    sha = commit(root)
    if case == "self":
        prev = sha
    reason = {"installer": "install.sh", "launcher": "bin/autodocs", "hook": "hooks/stop.py"}.get(case, "baseline")
    monkeypatch.setattr(rc, "_build", lambda *a: pytest.fail("called builder"))
    output = tmp_path / "dist"
    with pytest.raises(ManifestInvalid, match=reason):
        rc.candidate(root, sha, receipt["repository"], receipt["edition"], output, previous=prev, approvals=approvals)
    assert not output.exists()


def test_split_supply_history_and_unmarked_transition(release_root, pin_supply):
    root = release_root
    git(root, "init", "-q")
    engine = commit(root)
    approvals = pin_supply(root, engine)
    legacy = av._legacy(root, engine)
    save(root, legacy)
    with (root / "hooks/stop.py").open("a") as f:
        f.write("\n")
    plugin = commit(root)
    # An unmarked receipt cannot turn an inventory-based release into a legacy release.
    with pytest.raises(ManifestInvalid, match="승인"):
        av.trusted_history(root, legacy, plugin, engine, None)
    with pytest.raises(ManifestInvalid, match="기록 불일치"):
        av.trusted_history(root, legacy, plugin, engine, None, approvals=approvals)
    pin_supply(root, plugin, channel="plugin")
    split = av.historical(root, engine, plugin, approvals=approvals)
    save(root, split)
    current = commit(root)
    with pytest.raises(ManifestInvalid, match="plugin"):
        av.trusted_history(root, split, current, engine, None, approvals=approvals)
    history = av.trusted_history(root, split, current, engine, plugin, approvals=approvals)
    av.verify(root, channel="plugin", history=history)
    with pytest.raises(ManifestInvalid, match="engine"):
        av.verify(root, channel="engine", history=history)


def test_installer_and_direct_launcher(release_root, tmp_path):
    from tools.check_upgrade import installer_trial
    installer_trial(tmp_path / "stub", release_root, sys.executable, os.environ)
    if os.name == "posix":
        env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
        result = subprocess.run([release_root / "bin/autodocs", "--help"], cwd=tmp_path, env=env)
        assert result.returncode == 0
