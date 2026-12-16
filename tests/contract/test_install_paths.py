"""ADR-005 S4-04. Every installation must satisfy an independent candidate contract."""
import csv
import hashlib
import json
import os
import shutil

import pytest

from autodocs.foundation import ManifestInvalid
from tests.contract.release_versions import next_patch, set_plugin
from tools import artifact_versions as av, release_files as rf

OLD = "src/autodocs/customization/__init__.py"
NEW = "src/autodocs/customization.py"


@pytest.mark.parametrize("scope", ["user", "project"])
def test_same_version_leaves_previous_launcher(release_root, tmp_path, scope):
    """A refreshed marketplace and a matching plugin version can hide a stale cache."""
    from tools import check_upgrade, install_paths as ip

    candidate = release_root
    installed = shutil.copytree(candidate, tmp_path / "installed")
    launcher = installed / "bin/py.sh"
    launcher.write_bytes(b'#!/bin/sh\nexec python "$@"\n')
    old_files = rf.inventory(installed)
    history = av.projection(installed, old_files, "plugin")
    previous = av.snapshot(installed, "a" * 40, old_files)
    (candidate / av.BASELINE).write_text(json.dumps(previous))
    assert av.plugin_version(installed) == av.plugin_version(candidate)
    with pytest.raises(ManifestInvalid, match=r"plugin: .*bin/py\.sh"):
        av.verify(candidate, history={"plugin": history}, channel="plugin")

    before, plan = ip.plugin_plan(installed, candidate, history, rf.inventory(candidate))
    target = f"plugin/{scope}"
    failures = []
    assert check_upgrade.check_paths(installed, before, target, "previous", failures)
    for stage in ("upgrade", "retry"):
        assert not check_upgrade.check_paths(installed, plan, target, stage, failures)
    fresh = shutil.copytree(candidate, tmp_path / "fresh")
    assert check_upgrade.check_paths(fresh, plan, target, "fresh", failures)
    assert failures == [f"{target}/{s} 내용 불일치: bin/py.sh" for s in ("upgrade", "retry")]

    # Changing only the reported version cannot repair the installed bytes.
    version = next_patch(av.plugin_version(candidate))
    set_plugin(candidate, version)
    set_plugin(installed, version)
    av.verify(candidate, history={"plugin": history}, channel="plugin")
    _, patched = ip.plugin_plan(installed, candidate, history, rf.inventory(candidate))
    assert ip.inspect(installed, patched, target, "upgrade") == [failures[0]]
    shutil.copy2(candidate / "bin/py.sh", launcher)
    assert not ip.inspect(installed, patched, target, "upgrade")
    assert not ip.inspect(installed, patched, target, "retry")


def plugin_plan(root, case):
    from tools import install_paths as ip

    history = av.projection(root, rf.inventory(root), "plugin")
    files = rf.inventory(root)
    if case in ("delete", "move", "retain", "role"):
        files.pop(OLD)
    if case == "move":
        (root / OLD).rename(root / NEW)
        files[NEW] = rf.entry(NEW, "both", "100644", (root / NEW).read_bytes())
    elif case == "delete":
        (root / OLD).unlink()
    elif case in ("retain", "role"):
        (root / OLD).write_bytes(b"# retained in Git")
        if case == "role":
            files[OLD] = rf.entry(OLD, "engine", "100644", (root / OLD).read_bytes())
    return ip, ip.plugin_plan(root, root, history, files)[1]


@pytest.mark.parametrize("case", ["delete", "move", "retain", "role"])
def test_removed_and_retained_plugin_files(release_root, tmp_path, case):
    ip, plan = plugin_plan(release_root, case)
    installed = shutil.copytree(release_root, tmp_path / "installed")
    (installed / "unrelated.txt").write_text("local notes")
    (installed / "README.md").unlink()
    assert not ip.inspect(division="plugin", stage="fresh", root=installed, plan=plan)
    (installed / OLD).write_bytes(b"stale")
    if case == "move":
        (installed / NEW).unlink()
    errors = ip.inspect(installed, plan, "plugin", "upgrade")
    assert any(OLD in e and ("잔존" if case in ("delete", "move") else "내용") in e for e in errors)
    if case == "move":
        assert any(NEW in e and "누락" in e for e in errors)


@pytest.mark.parametrize("stage", ["upgrade", "retry", "fresh"])
@pytest.mark.parametrize("case", ["stale", "mode", "content", "missing", "fields", "link"])
def test_all_three_installations_can_be_wrong(release_root, stage, case):
    ip, plan = plugin_plan(release_root, "delete")
    file = release_root / "bin/autodocs"
    if case == "stale":
        file = release_root / OLD
        file.write_bytes(b"old")
    elif case == "mode":
        if os.name != "posix":
            pytest.skip("POSIX executable bit")
        file.chmod(0o644)
    elif case == "content":
        file.write_bytes(b"changed")
    elif case == "missing":
        file.unlink()
    elif case == "fields":
        file = release_root / "pyproject.toml"
        file.write_text(file.read_text().replace(">=3.10", ">=3.11"))
    else:
        file.unlink()
        try:
            file.symlink_to("py.sh")
        except OSError as exc:
            pytest.skip(str(exc))
    errors = ip.inspect(release_root, plan, "plugin", stage)
    assert any(stage in e and file.name in e and "plugin" in e for e in errors)


def test_unknown_legacy_inventory_is_not_inferred(release_root):
    from tools import install_paths as ip
    with pytest.raises(ManifestInvalid, match="구형"):
        ip.plugin_plan(release_root, release_root, None, rf.inventory(release_root))


def test_wheel_previous_paths_and_installed_ownership(tmp_path):
    from tools import install_paths as ip
    name = "autodocs/cli.py"
    old = "autodocs/discontinued.py"
    record = "autodocs-0.2.0.dist-info/RECORD"
    (tmp_path / "autodocs").mkdir()
    (tmp_path / name).write_bytes(b"ok")
    (tmp_path / record).parent.mkdir()
    item = ("100644", hashlib.sha256(b"ok").hexdigest())
    plan = ip.after_update(ip.Plan({old: item}), ip.Plan({name: item}, record=record))
    (tmp_path / "other.py").write_bytes(b"not owned")
    with (tmp_path / record).open("w") as f:
        csv.writer(f).writerows([[name, "", ""], [record, "", ""]])
    assert not ip.inspect(tmp_path, plan, "wheel", "fresh")
    (tmp_path / old).write_bytes(b"left behind")
    assert any(old in e and "잔존" in e for e in ip.inspect(tmp_path, plan, "wheel", "upgrade"))
    (tmp_path / old).unlink()
    with (tmp_path / record).open("a") as f:
        csv.writer(f).writerow(["autodocs/extra.py", "", ""])
    assert any("extra.py" in e for e in ip.inspect(tmp_path, plan, "wheel", "retry"))
    (tmp_path / name).write_bytes(b"wrong")
    assert any(name in e for e in ip.inspect(tmp_path, plan, "wheel", "retry"))


def test_skipped_version_uses_only_confirmed_origin(release_root, tmp_path):
    from tools import install_paths as ip, manage_supply as ops, release_candidate as rc
    from tests.contract.test_release_candidate import commit, initial_supply

    old = initial_supply(release_root)
    current = commit(release_root)
    db = tmp_path / "history.sqlite3"
    initial = ops.initialize(db, release_root, old, old)
    pin = av.receipt(release_root)
    bundle = tmp_path / "published"
    rc.candidate(release_root, current, pin["repository"], pin["edition"], bundle, previous=old)
    file = bundle / "release.json"
    key = ops.approve(db, release_root, "plugin", initial["plugin"]["approval_id"],
                      file, rc._hash(file))["approval_id"]
    with pytest.raises(ManifestInvalid):
        ip.origin(release_root, db, "plugin", current, old)
    ops.begin(db, release_root, key, "job")
    ops.confirm(db, release_root, key, "job", market_commit=current)
    assert ip.origin(release_root, db, "plugin", old, current) is None
    with pytest.raises(ManifestInvalid):
        ip.origin(release_root, db, "engine", old, current)
    with pytest.raises(ManifestInvalid):
        ip.origin(release_root, db, "plugin", "f" * 40, current)
    with pytest.raises(ManifestInvalid):
        ip.origin(release_root, tmp_path, "plugin", old, current)
