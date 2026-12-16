"""First engine delivery alongside an independently observed legacy plugin."""
import hashlib
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from autodocs.foundation import ManifestInvalid
from tests.contract.test_release_candidate import commit, initial_supply
from tools import artifact_versions as av, manage_supply as ops, release_candidate as rc


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def start(release_root, tmp_path):
    repo = release_root
    plugin = initial_supply(repo)
    decision = dict(av._identity(repo), unit="engine", decision="unpublished", reviewer="operator",
                    reviewed_at="2026-12-16T15:00:00+09:00", scope="GitHub and offline distribution",
                    references=["release-audit", "operator-attestation"])
    return tmp_path / "history.db", repo, plugin, json.dumps(decision).encode()


def init(db, repo, plugin, raw):
    return ops.initialize(db, repo, None, plugin, first_engine=digest(raw), evidence=raw)


def race(fn):
    barrier = Barrier(2)

    def run(i):
        barrier.wait(timeout=10)
        try:
            return fn(i)
        except ManifestInvalid:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(run, (0, 1)))


def test_first_initialization_is_atomic_and_plugin_only(start, monkeypatch):
    db, repo, plugin, raw = start
    original = ops._append

    def interrupt(*args, **kwargs):
        original(*args, **kwargs)
        assert not db.exists()
        raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(ops, "_append", interrupt)
        with pytest.raises(RuntimeError, match="interrupted"):
            init(*start)
    assert not db.exists()
    heads, = [r for r in race(lambda _: init(*start)) if r is not None]
    assert set(heads) == {"plugin"}
    assert heads["plugin"]["commit"] == plugin
    state = ops.status(db, repo)
    assert state["delivered"] == heads and not state["pending"]
    assert len(state["approvals"]) == len(state["events"]) == 1
    assert state["engine_start"] == {"state": "unpublished", "evidence_sha256": digest(raw)}
    before = db.read_bytes()
    with pytest.raises(ManifestInvalid):
        init(*start)
    assert before == db.read_bytes()
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT evidence FROM engine_start").fetchone() == (raw,)
        for sql in ("DELETE FROM engine_start", "UPDATE engine_start SET evidence=NULL",
                    "INSERT OR REPLACE INTO engine_start SELECT * FROM engine_start"):
            with pytest.raises(sqlite3.IntegrityError):
                con.execute(sql)


def test_unresolved_history_cannot_become_first_supply(start):
    db, repo, plugin, raw = start
    for patch in ({"decision": "unknown"}, {"decision": "delivered"}, {"unit": "plugin"},
                  {"edition": "other"}, {"repository": "other"}, {"references": []},
                  {"scope": " "}, {"reviewer": ""}, {"reviewed_at": "yesterday"},
                  {"previous_id": None}, {"version": "0.1.0"}):
        with pytest.raises(ManifestInvalid):
            init(db, repo, plugin, json.dumps(dict(json.loads(raw), **patch)).encode())
        assert not db.exists()
    for bad in (b"", b"{}", raw[:-1] + b', "unit":"engine"}'):
        with pytest.raises(ManifestInvalid):
            init(db, repo, plugin, bad)
    for previous, proof, pin in ((plugin, raw, digest(raw)), (None, raw, "f"*64),
                                 (None, None, digest(raw)), (None, raw, None), (None, None, None)):
        with pytest.raises(ManifestInvalid):
            ops.initialize(db, repo, previous, plugin, first_engine=pin, evidence=proof)
    assert not db.exists()


@pytest.fixture
def joint(start, tmp_path):
    db, repo, plugin, raw = start
    heads = init(*start)
    prior = dict(av._identity(repo), engine={"state": "unpublished"},
                 plugin=av._unit(av.receipt(repo), "plugin"))
    (repo / av.BASELINE).write_text(json.dumps(prior))
    sha = commit(repo)
    out = tmp_path / "joint"
    record = rc.candidate(repo, sha, prior["repository"], prior["edition"], out,
                          previous_plugin=plugin, first_engine=digest(raw), approvals=db)
    assert record["recovery"] == prior and digest(raw) not in json.dumps(record)
    return heads["plugin"]["approval_id"], out / "release.json", record


def approve(start, joint, unit):
    db, repo, _, raw = start
    previous, file, _ = joint
    return ops.approve(db, repo, unit, previous if unit == "plugin" else None,
                       file, rc._hash(file), first_engine=digest(raw))


def test_first_engine_requires_confirmed_joint_plugin(start, joint):
    db, repo, old, raw = start
    previous, file, record = joint
    for unit, prev, pin in (("engine", None, digest(raw)), ("engine", previous, digest(raw)),
                            ("plugin", previous, None), ("plugin", previous, "f"*64),
                            ("plugin", "a"*64, digest(raw))):
        with pytest.raises(ManifestInvalid):
            ops.approve(db, repo, unit, prev, file, rc._hash(file), first_engine=pin)
    assert not ops.status(db, repo)["pending"]
    plugin = approve(start, joint, "plugin")
    key = plugin["approval_id"]
    assert plugin["first_engine_sha256"] == digest(raw) and plugin["previous_id"] == previous
    assert ops.begin(db, repo, key, "market")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "market", market_commit=old)
    ops.uncertain(db, repo, key, "market")
    with pytest.raises(ManifestInvalid):
        approve(start, joint, "engine")
    assert ops.status(db, repo)["delivered"]["plugin"]["approval_id"] == previous
    delivered = ops.confirm(db, repo, key, "market", market_commit=record["commit"])
    assert ops.status(db, repo)["delivered"] == {"plugin": delivered}
    file.write_bytes(file.read_bytes() + b"\n")
    with pytest.raises(ManifestInvalid, match="동일 기록"):
        approve(start, joint, "engine")
    assert not ops.status(db, repo)["pending"]


def test_uncertain_first_engine_reconciles_once_without_republishing_plugin(start, joint):
    db, repo, _, raw = start
    previous, file, record = joint
    plugin = approve(start, joint, "plugin")["approval_id"]
    assert ops.begin(db, repo, plugin, "publish")["granted"]
    confirmed = ops.confirm(db, repo, plugin, "publish", market_commit=record["commit"])
    engine, duplicate = race(lambda _: approve(start, joint, "engine"))
    assert engine and engine == duplicate
    assert engine["sequence"] == 1 and engine["previous_id"] is None and engine["state"] == "approved"
    assert engine["plugin_approval_id"] == plugin and engine["first_engine_sha256"] == digest(raw)
    key = engine["approval_id"]
    assert ops.status(db, repo)["delivered"] == {"plugin": confirmed}
    attempts = race(lambda _: ops.begin(db, repo, key, "first"))
    assert sorted(row["granted"] for row in attempts) == [False, True]
    lost = ops.uncertain(db, repo, key, "first")
    state = ops.status(db, repo)
    assert state["pending"] == {"engine": lost} and state["delivered"] == {"plugin": confirmed}
    assert not ops.begin(db, repo, key, "second")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.not_delivered(db, repo, key, "first", " ")
    ops.not_delivered(db, repo, key, "first", "publication audit 42")
    assert not ops.begin(db, repo, key, "first")["granted"]
    assert ops.begin(db, repo, key, "second")["granted"]
    with pytest.raises(ManifestInvalid):
        ops.confirm(db, repo, key, "first", artifacts=file.parent)
    for name in [*record["artifacts"], "SHA256SUMS"]:
        artifact = file.parent / name
        original = artifact.read_bytes()
        artifact.write_bytes(original + b"x")
        with pytest.raises(ManifestInvalid):
            ops.confirm(db, repo, key, "second", artifacts=file.parent)
        assert ops.status(db, repo)["delivered"] == {"plugin": confirmed}
        artifact.write_bytes(original)
    done = ops.confirm(db, repo, key, "second", artifacts=file.parent)
    before = db.read_bytes()
    assert ops.confirm(db, repo, key, "second", artifacts=file.parent) == done
    assert approve(start, joint, "plugin") == confirmed
    assert approve(start, joint, "engine") == done
    assert not ops.begin(db, repo, key, "third")["granted"]
    state = ops.status(db, repo)
    assert state["delivered"] == {"plugin": confirmed, "engine": done} and not state["pending"]
    assert [e["state"] for e in state["events"] if e["approval_id"] == key] == [
        "approved", "attempting", "uncertain", "not_delivered", "attempting", "delivered"]
    assert av.historical(repo, record["commit"], approvals=db) == record["fingerprints"]
    with pytest.raises(ManifestInvalid):
        av.trusted_history(repo, record["recovery"], record["commit"], None, start[2],
                           approvals=db, first_engine=digest(raw))
    assert db.read_bytes() == before


def cli(db, repo, *args, evidence=b"", code=0):
    result = subprocess.run([sys.executable, "-m", "tools.manage_supply", "--ledger", db,
                             "--repo", repo, *args], input=evidence, capture_output=True, timeout=60)
    assert result.returncode == code, result.stderr.decode()
    assert b"Traceback" not in result.stderr
    return json.loads(result.stdout) if result.stdout else None


def test_cli_requires_external_decision_and_rechecks_before_execute(start, joint):
    db, repo, old, raw = start
    previous, file, record = joint
    other = db.with_name("operator.db")
    init_args = ("init", "--previous-plugin", old, "--first-engine", digest(raw))
    cli(other, repo, *init_args, "--previous", old, evidence=raw, code=2)
    cli(other, repo, *init_args, code=1)
    assert not other.exists()
    assert cli(other, repo, *init_args, evidence=raw)["plugin"]["approval_id"] == previous
    assert cli(other, repo, "status")["engine_start"]["evidence_sha256"] == digest(raw)
    args = ("approve", "--record", file, "--record-sha256", rc._hash(file),
            "--first-engine", digest(raw))
    cli(other, repo, *args, "--unit", "plugin", code=1)
    plugin = cli(other, repo, *args, "--unit", "plugin", "--previous-id", previous)
    attempt = ("--approval-id", plugin["approval_id"], "--attempt", "1")
    assert cli(other, repo, "begin", *attempt)["granted"]
    assert not cli(other, repo, "begin", *attempt, code=3)["granted"]
    cli(other, repo, "confirm", *attempt, "--market-commit", record["commit"])
    engine = cli(other, repo, *args, "--unit", "engine")
    with sqlite3.connect(other) as con:
        con.execute("DROP TRIGGER block_engine_start_UPDATE")
        altered = raw + b" "
        con.execute("UPDATE engine_start SET digest=?,evidence=?", (digest(altered), altered))
    cli(other, repo, "begin", "--approval-id", engine["approval_id"], "--attempt", "2", code=1)
    with sqlite3.connect(other) as con:
        assert con.execute("SELECT state FROM events ORDER BY id DESC LIMIT 1").fetchone() == ("approved",)


def test_prior_history_cannot_be_reclassified_or_guessed(start, tmp_path):
    db, repo, plugin, raw = start
    prior = av.receipt(repo)
    legacy = ops.initialize(db, repo, plugin, plugin)
    before = db.read_bytes()
    with pytest.raises(ManifestInvalid):
        init(*start)
    baseline = dict(av._identity(repo), engine={"state": "unpublished"}, plugin=av._unit(prior, "plugin"))
    sha = "b"*40
    for path in (db, None, tmp_path):
        with pytest.raises(ManifestInvalid):
            av.trusted_history(repo, baseline, sha, None, plugin, approvals=path, first_engine=digest(raw))
    assert ops.status(db, repo)["delivered"] == legacy and db.read_bytes() == before
    another = tmp_path / "first.db"
    init(another, repo, plugin, raw)
    with pytest.raises(ManifestInvalid):
        av.historical(repo, plugin, approvals=another)
    with pytest.raises(ManifestInvalid):
        ops.plugin_record(another, repo, sha, tmp_path / "plugin-release.json")
    for old, prev, pin in ((plugin, plugin, digest(raw)), (None, None, digest(raw)),
                           (None, sha, digest(raw)), (None, plugin, "f"*64), (None, plugin, None)):
        with pytest.raises(ManifestInvalid):
            av.trusted_history(repo, baseline, sha, old, prev, approvals=another, first_engine=pin)
    for invalid in (dict(baseline, plugin=baseline["engine"]), dict(baseline, commit=plugin),
                    dict(baseline, engine=dict(baseline["engine"], version="0.1.0"))):
        (repo / av.BASELINE).write_text(json.dumps(invalid))
        with pytest.raises(ManifestInvalid):
            av.receipt(repo)


def test_first_candidate_recheck_rejects_changed_history(start, joint, monkeypatch):
    db, repo, plugin, raw = start
    _, file, record = joint
    args = repo, record["commit"], record["repository"], record["edition"], file.parent
    options = dict(first_engine=digest(raw), previous_plugin=plugin, approvals=db, recheck=True)
    assert rc.candidate(*args, **options) == record
    check = av.trusted_history

    def changed(*args, **kwargs):
        result = check(*args, **kwargs)
        approve(start, joint, "plugin")
        return result

    monkeypatch.setattr(av, "trusted_history", changed)
    with pytest.raises(ManifestInvalid, match="공급 상태 변경"):
        rc.candidate(*args, **options)
    assert json.loads(file.read_bytes()) == record


def test_first_install_uses_retained_wheel_and_revalidates_evidence(start, joint, monkeypatch, capsys):
    from tools import check_upgrade as check

    db, repo, plugin, raw = start
    _, file, record = joint
    monkeypatch.chdir(repo)
    args = ["check_upgrade", "--first-engine", digest(raw), "--supply-approvals", str(db),
            "--previous-plugin", plugin, "--candidate", record["commit"], "--scope", "both",
            "--release-record", str(file)]
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(check, "_wheels", lambda *_: pytest.fail("unexpected previous wheel build"))
    monkeypatch.setattr(check, "installer_trial", lambda *_: None)
    monkeypatch.setattr(check, "_environment", lambda *_: "stable")
    seen = []

    def trial(work, wheels, marker, env, history, inventory, index, *, legacy_plugin):
        retained, = wheels.values()
        assert history == {"state": "unpublished"}
        assert retained.parent == work and retained.read_bytes() == (file.parent / retained.name).read_bytes()
        assert av.plugin_version(legacy_plugin) == "0.1.0"
        seen.append("wheel")

    monkeypatch.setattr(check, "wheel_trials", trial)
    monkeypatch.setattr(check, "plugin_trials", lambda *a: seen.append(a[7]))
    for bad in (["--from-engine", plugin], ["--previous", plugin], ["--channel", "engine"]):
        monkeypatch.setattr(sys, "argv", args + bad)
        with pytest.raises(SystemExit) as exc:
            check.main()
        assert exc.value.code == 2
    monkeypatch.setattr(sys, "argv", args)
    manifest = file.parent / "SHA256SUMS"
    original = manifest.read_bytes()
    manifest.write_bytes(b"bad")
    with pytest.raises(ManifestInvalid, match="SHA256SUMS"):
        check.main()
    assert not seen
    manifest.write_bytes(original)
    check.main()
    assert seen == ["wheel", "user", "project"]
    assert "previous=unpublished upgrade=n/a" in capsys.readouterr().out
    seen.clear()

    def changed(*args):
        seen.append(args[7])
        approve(start, joint, "plugin")

    monkeypatch.setattr(check, "plugin_trials", changed)
    with pytest.raises(ManifestInvalid, match="공급 상태 변경"):
        check.main()
    assert seen == ["wheel", "user"]


def test_restore_rejects_missing_decision_and_same_heads_with_stale_attempt(start, joint, tmp_path):
    db, repo, _, _ = start
    key = approve(start, joint, "plugin")["approval_id"]
    stale = tmp_path / "stale.db"
    stale.write_bytes(db.read_bytes())
    assert ops.begin(db, repo, key, "request")["granted"]
    ops.uncertain(db, repo, key, "request")
    pin = cli(db, repo, "checkpoint")
    assert pin["pending"]["plugin"]["state"] == "uncertain"
    assert pin["delivered"] == ops.checkpoint(stale, repo)["delivered"]
    check = ("verify-restore", "--state-sha256", pin["state_sha256"])
    cli(stale, repo, *check, code=1)
    restored = tmp_path / "restored.db"
    with sqlite3.connect(db) as primary, sqlite3.connect(restored) as copy:
        primary.backup(copy)
    before = restored.read_bytes()
    assert cli(restored, repo, *check) == pin
    assert not ops.begin(restored, repo, key, "retry")["granted"]
    assert before == restored.read_bytes()
    for sql in ("DROP TABLE engine_start", "DROP TRIGGER block_events_UPDATE",
                "DROP TRIGGER block_engine_start_INSERT"):
        damaged = tmp_path / (sql.split()[-1] + ".db")
        damaged.write_bytes(before)
        with sqlite3.connect(damaged) as con:
            con.execute(sql)
        with pytest.raises(ManifestInvalid):
            ops.checkpoint(damaged, repo, pin["state_sha256"])
