"""ADR-005 S4-01 and S4-02. Historical inputs may outlive a selector change."""
import hashlib
import json
import subprocess

import pytest

from autodocs.foundation import ManifestInvalid
from tests.contract.release_versions import next_patch, set_engine, set_plugin
from tools import artifact_versions as av, release_candidate as rc, release_files as rf

OLD = "src/autodocs/customization/__init__.py"
NEW = "src/autodocs/features/new_report.py"


def commit(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], text=True).strip()
    git("init", "-q")
    git("add", "-f", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture")
    return git("rev-parse", "HEAD")


def forbidden(*_args, **_kwargs):
    pytest.fail("current selector or builder called")


def test_no_implicit_v2_history(release_root):
    prior = commit(release_root)
    with pytest.raises(ManifestInvalid, match="승인"):
        av.historical(release_root, prior)


def test_unchanged_original_has_no_selector_dependency(release_root, pin_supply, monkeypatch):
    root = release_root
    prior = commit(root)
    snapshot = av.snapshot(root, prior)
    approvals = pin_supply(root, prior)
    (root / OLD).unlink()
    (root / "tools/release_files.py").write_text("raise AssertionError()")
    monkeypatch.setattr(rf, "select", forbidden)
    monkeypatch.setattr(rf, "inventory", forbidden)
    assert av.historical(root, prior, approvals=approvals) == snapshot
    history = av.trusted_history(root, snapshot, "f" * 40, prior, None, approvals=approvals)
    assert OLD in {row[0] for row in history["plugin"][0]}


@pytest.mark.parametrize("case", ["missing", "duplicate", "mode", "content", "role", "unknown",
                                  "omit", "receipt", "collision", "traversal", "tree", "channel",
                                  "commit", "repository", "version", "fields", "state", "format"])
def test_bad_evidence_fails_closed(release_root, pin_supply, case):
    root = release_root
    prior = commit(root)
    folder = pin_supply(root, prior)
    path = folder / "engine.json"
    entry = json.loads(path.read_bytes())
    record = folder / "records" / (entry["record_sha256"] + ".json")
    data = json.loads(record.read_bytes())
    files = data["files"]
    if case == "missing":
        path.unlink()
    elif case in {"fields", "state", "format"}:
        key = "record_format" if case == "format" else case
        entry[key] = "invalid"
        path.write_text(json.dumps(entry))
    else:
        if case == "mode":
            files[OLD]["mode"] = "100755"
        if case == "content":
            files[OLD]["sha256"] = "0" * 64
        if case in ("role", "unknown"):
            files[OLD]["role"] = "engine" if case == "role" else "unassigned"
        if case in ("omit", "receipt"):
            files.pop(OLD if case == "omit" else av.BASELINE)
        if case in ("traversal", "collision"):
            files["../unknown" if case == "traversal" else OLD.upper()] = files[OLD]
        if case in ("tree", "commit", "repository", "channel"):
            data[case] = "wrong"
        if case == "version":
            data["engine"] = next_patch(data["engine"])
        raw = json.dumps(data).encode()
        if case == "duplicate":
            raw = b'{"files":{},' + raw[1:]
        entry["record_sha256"] = hashlib.sha256(raw).hexdigest()
        (record.parent / (entry["record_sha256"] + ".json")).write_bytes(raw)
        path.write_text(json.dumps(entry))
    with pytest.raises(ManifestInvalid):
        av.historical(root, prior, approvals=folder)


@pytest.mark.parametrize("case", ["add", "move", "delete", "reclassify"])
@pytest.mark.parametrize("bump", [False, True])
def test_compare_each_revision_with_its_own_inventory(release_root, pin_supply, monkeypatch,
                                                     tmp_path, case, bump):
    root = release_root
    prior = commit(root)
    folder = pin_supply(root, prior)
    receipt = av.snapshot(root, prior)
    (root / av.BASELINE).write_text(json.dumps(receipt))
    modules = list(rf.MODULES)
    if case in ("move", "delete"):
        modules.remove(OLD.removeprefix("src/autodocs/"))
        (root / OLD).unlink()
    if case in ("move", "add"):
        modules.append(NEW.removeprefix("src/autodocs/"))
        (root / NEW).write_text("# fixture\n")
    if case == "reclassify":
        modules.remove(OLD.removeprefix("src/autodocs/"))
        monkeypatch.setattr(rf, "BUILD", [*rf.BUILD, OLD])
    monkeypatch.setattr(rf, "MODULES", modules)
    if bump:
        set_engine(root, next_patch(receipt["engine"]["version"]))
        set_plugin(root, next_patch(receipt["plugin"]["version"]))
    current = commit(root)
    assert av.historical(root, prior, approvals=folder) == receipt
    history = av.trusted_history(root, receipt, current, prior, None, approvals=folder)
    if bump:
        av.verify(root, history=history)
    else:
        with pytest.raises(ManifestInvalid, match="new_report|customization"):
            av.verify(root, history=history, channel="plugin")
    # Recalculating a different previous digest cannot authorize even a higher version.
    receipt["plugin"]["sha256"] = "0" * 64
    (root / av.BASELINE).write_text(json.dumps(receipt))
    changed = commit(root)
    monkeypatch.setattr(rc, "_build", forbidden)
    target = tmp_path / "out"
    with pytest.raises(ManifestInvalid, match="plugin"):
        rc.candidate(root, changed, receipt["repository"], receipt["edition"], target,
                     previous=prior, approvals=folder)
    assert not target.exists()


def test_approval_must_be_external_and_original(release_root, pin_supply):
    root = release_root
    prior = commit(root)
    folder = pin_supply(root, prior)
    entry = json.loads((folder / "engine.json").read_bytes())
    path = folder / "records" / (entry["record_sha256"] + ".json")
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ManifestInvalid, match="SHA-256"):
        av.historical(root, prior, approvals=folder)
    folder.rename(root / "approvals")
    with pytest.raises(ManifestInvalid, match="외부"):
        av.historical(root, prior, approvals=root / "approvals")
