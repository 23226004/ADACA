"""ADR-005 S4-03. The operator owns the ledger, candidates only read it."""
import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from autodocs.foundation import ManifestInvalid
from tests.contract.release_versions import next_patch, set_plugin
from tools import artifact_versions as av, release_candidate as rc


@pytest.fixture
def delivery(release_root, tmp_path):
    from tools import manage_supply as ops
    from tests.contract.test_release_candidate import commit, initial_supply

    repo = release_root
    old = initial_supply(repo)
    sha = commit(repo)
    pin = av.receipt(repo)
    root = tmp_path / "published"
    record = rc.candidate(repo, sha, pin["repository"], pin["edition"], root, previous=old)
    db = tmp_path / "history.sqlite3"
    heads = ops.initialize(db, repo, old, old)
    return ops, db, repo, heads, record, root / "release.json"


def approve(delivery, unit="engine"):
    ops, db, repo, heads, record, path = delivery
    return ops.approve(db, repo, unit, heads[unit]["approval_id"], path, rc._hash(path))


def test_only_confirmed_unit_advances_and_duplicate_is_read_only(delivery):
    ops, db, repo, heads, record, path = delivery
    old = heads["engine"]["commit"]
    row = approve(delivery)
    assert row["state"] == "approved" and row["sequence"] == 2
    assert row["previous_id"] == heads["engine"]["approval_id"]
    key = row["approval_id"]
    assert ops.status(db, repo)["delivered"] == heads
    assert ops.begin(db, repo, key, "job1")["granted"]
    assert not ops.begin(db, repo, key, "job1")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "job1", market_commit=record["commit"])
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "other", artifacts=path.parent)
    done = ops.confirm(db, repo, key, "job1", artifacts=path.parent)
    assert done["state"] == "delivered"
    before = db.read_bytes()
    assert approve(delivery) == done
    assert ops.confirm(db, repo, key, "job1", artifacts=path.parent) == done
    assert not ops.begin(db, repo, key, "retry")["granted"]
    assert ops.status(db, repo)["delivered"] == {"engine": done, "plugin": heads["plugin"]}
    current = av.historical(repo, record["commit"], old, approvals=db)
    assert current["engine"] == record["fingerprints"]["engine"]
    assert current["plugin"]["format"] == "v1"
    with pytest.raises(ManifestInvalid):
        av.historical(repo, old, old, approvals=db)
    assert db.read_bytes() == before


def test_unknown_blocks_retry_until_external_reconciliation(delivery):
    ops, db, repo, heads, record, path = delivery
    key = approve(delivery, "plugin")["approval_id"]
    assert ops.begin(db, repo, key, "one")["granted"]
    assert ops.uncertain(db, repo, key, "one")["state"] == "uncertain"
    assert not ops.begin(db, repo, key, "two")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "one", market_commit="f" * 40)
    assert ops.status(db, repo)["delivered"] == heads
    assert approve(delivery)["state"] == "approved"
    ops.not_delivered(db, repo, key, "one", "market-audit-17")
    assert not ops.begin(db, repo, key, "one")["granted"]
    assert ops.begin(db, repo, key, "two")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "one", market_commit=record["commit"])
    ops.uncertain(db, repo, key, "two")
    done = ops.confirm(db, repo, key, "two", market_commit=record["commit"])
    status = ops.status(db, repo)
    assert status["delivered"] == {"plugin": done, "engine": heads["engine"]}
    assert [e["state"] for e in status["events"] if e["approval_id"] == key] == [
        "approved", "attempting", "uncertain", "not_delivered", "attempting", "uncertain", "delivered"]


def test_concurrent_approval_and_claim(delivery):
    ops, db, repo, heads, record, path = delivery

    def race(fn):
        gate = Barrier(2)

        def run(i):
            gate.wait(timeout=10)
            try:
                return fn(i)
            except ManifestInvalid:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(run, (0, 1)))

    # Two verified records for the same version with distinct raw hashes.
    other = path.parent.parent / "other"
    import shutil
    shutil.copytree(path.parent, other)
    alt = other / path.name
    alt.write_bytes(path.read_bytes() + b"\n")
    results = race(lambda i: ops.approve(db, repo, "engine", heads["engine"]["approval_id"],
                                         (path, alt)[i], rc._hash((path, alt)[i])))
    winner, = [row for row in results if row]
    key = winner["approval_id"]
    claimed = race(lambda i: ops.begin(db, repo, key, f"run{i}"))
    assert sum(row["granted"] for row in claimed) == 1
    assert ops.status(db, repo)["delivered"] == heads


def test_wrong_pin_channel_identity_and_stale_predecessor(delivery):
    ops, db, repo, heads, record, path = delivery
    for prev, pin in ((heads["plugin"]["approval_id"], rc._hash(path)),
                      (heads["engine"]["approval_id"], "0" * 64)):
        with pytest.raises(ManifestInvalid):
            ops.approve(db, repo, "engine", prev, path, pin)
    original = path.read_bytes()
    for key in ("edition", "repository", "tree"):
        path.write_text(json.dumps(dict(record, **{key: "other"})))
        with pytest.raises(ManifestInvalid):
            approve(delivery)
    path.write_bytes(original)
    with pytest.raises(ManifestInvalid):
        ops.initialize(db, repo, heads["engine"]["commit"], heads["plugin"]["commit"])
    with pytest.raises(ManifestInvalid):
        ops.initialize(repo / "local.sqlite3", repo, heads["engine"]["commit"], heads["plugin"]["commit"])
    assert ops.status(db, repo)["delivered"] == heads


def test_ledger_write_failure_does_not_grant_or_overwrite(delivery):
    ops, db, repo, heads, record, path = delivery
    key = approve(delivery)["approval_id"]
    with sqlite3.connect(db) as con:
        con.execute("CREATE TRIGGER fail BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'stop'); END")
    with pytest.raises(ManifestInvalid):
        ops.begin(db, repo, key, "crash")
    assert ops.status(db, repo)["delivered"] == heads
    with sqlite3.connect(db) as con:
        con.execute("DROP TRIGGER fail")
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("DELETE FROM events")
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("UPDATE approvals SET body = '{}'")
    assert ops.begin(db, repo, key, "crash")["granted"]
    next(path.parent.glob("*.whl")).write_bytes(b"damaged")
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "crash", artifacts=path.parent)
    assert not ops.begin(db, repo, key, "replay")["granted"]


def test_plugin_record_split_and_backup_validation(delivery, tmp_path):
    ops, db, repo, heads, record, path = delivery
    from tests.contract.test_release_candidate import commit

    key = approve(delivery)["approval_id"]
    ops.begin(db, repo, key, "engine1")
    ops.confirm(db, repo, key, "engine1", artifacts=path.parent)
    old = heads["plugin"]["commit"]
    prior = av.historical(repo, record["commit"], old, approvals=db)
    (repo / av.BASELINE).write_text(json.dumps(prior))
    version = next_patch(record["plugin"])
    set_plugin(repo, version)
    assert av.engine_version(repo) == record["engine"]
    sha = commit(repo)
    file = tmp_path / "plugin-release.json"
    ops.plugin_record(db, repo, sha, file)
    with pytest.raises(ManifestInvalid):
        ops.plugin_record(db, repo, sha, file)
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    with pytest.raises(ManifestInvalid):
        ops.approve(db, repo, "engine", key, file, digest)
    row = ops.approve(db, repo, "plugin", heads["plugin"]["approval_id"], file, digest)
    assert row["version"] == version
    ops.begin(db, repo, row["approval_id"], "plugin1")
    ops.confirm(db, repo, row["approval_id"], "plugin1", market_commit=sha)
    actual = av.historical(repo, record["commit"], sha, approvals=db)
    assert actual["engine"] == prior["engine"] and actual["plugin"]["commit"] == sha
    with pytest.raises(ManifestInvalid):
        av.historical(repo, record["commit"], old, approvals=db)
    with pytest.raises(ManifestInvalid):
        ops.approve(db, repo, "plugin", heads["plugin"]["approval_id"], path, rc._hash(path))


def test_corrupt_record_requires_independently_pinned_backup(delivery):
    ops, db, repo, heads, record, path = delivery
    row = approve(delivery)
    key = row["approval_id"]
    ops.begin(db, repo, key, "engine1")
    ops.confirm(db, repo, key, "engine1", artifacts=path.parent)
    args = repo, record["commit"], heads["plugin"]["commit"]
    expected = av.historical(*args, approvals=db)
    # Simulate storage corruption outside the operator API.
    with sqlite3.connect(db) as con:
        con.execute("DROP TRIGGER block_approvals_UPDATE")
        con.execute("UPDATE approvals SET record=? WHERE approval_id=?", (b"damaged", key))
    with pytest.raises(ManifestInvalid):
        av.historical(*args, approvals=db)
    backup = db.parent / "records" / (row["record_sha256"] + ".json")
    backup.parent.mkdir()
    backup.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ManifestInvalid):
        av.historical(*args, approvals=db)
    backup.write_bytes(path.read_bytes())
    assert av.historical(*args, approvals=db) == expected


def test_partial_delivery_does_not_repeat_successful_channel(delivery, monkeypatch):
    ops, db, repo, heads, record, path = delivery
    plugin = approve(delivery, "plugin")["approval_id"]
    ops.begin(db, repo, plugin, "first")
    done = ops.confirm(db, repo, plugin, "first", market_commit=record["commit"])
    engine = approve(delivery)["approval_id"]
    ops.begin(db, repo, engine, "second")
    ops.uncertain(db, repo, engine, "second")
    assert ops.status(db, repo)["delivered"]["engine"] == heads["engine"]
    ops.confirm(db, repo, engine, "second", artifacts=path.parent)
    assert av.historical(repo, record["commit"], approvals=db) == record["fingerprints"]
    monkeypatch.setattr(rc.release_files, "select", lambda *args: pytest.fail("old selector"))
    assert approve(delivery, "plugin") == done
    assert not ops.begin(db, repo, plugin, "again")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.not_delivered(db, repo, plugin, "first", "stale")
