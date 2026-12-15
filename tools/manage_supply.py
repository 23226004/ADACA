"""ADR-005 operator commands. Record evidence and issue a single grant, never publish."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import artifact_versions as av, release_candidate as rc, release_files as rf
from tools import supply_ledger as ledger
from tools.supply_history import parse, require
from tools.verify_release import ARTIFACT_ERRORS, verify


def _event(db, key, state, attempt="", evidence=""):
    db.execute("INSERT INTO events(approval_id,state,attempt,evidence) VALUES(?,?,?,?)",
               (key, state, attempt, evidence))


def _append(db, row, raw, initial=False):
    key = ledger.identifier(row)
    db.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?)",
               (key, row["unit"], row["sequence"], row["version"], ledger.encode(row), raw))
    _event(db, key, "delivered" if initial else "approved")
    return key


def _approval(receipt, unit, tree, fmt, digest, fields, previous):
    info = av._unit(receipt, unit)
    return dict(repository=receipt["repository"], edition=receipt["edition"], unit=unit,
                sequence=previous["sequence"] + 1 if previous else 1,
                previous_id=previous["approval_id"] if previous else None, tree=tree,
                commit=info["commit"], version=info["version"], fields=fields,
                fingerprint={k: info[k] for k in ("format", "sha256")},
                record_format=fmt, record_sha256=digest)


def initialize(path, repo, engine, plugin):
    """Bootstrap once from independently confirmed, unmarked 0.1.0 commits."""
    ledger.external(path, repo)
    require(not path.exists(), "이력 덮어쓰기 금지")
    require(all(re.fullmatch("[0-9a-f]{40}", ref) for ref in (engine, plugin)), "전체 커밋 SHA 필요")
    prior = av.historical(repo, engine, plugin)
    for k, v in av._identity(repo).items():
        require(prior[k] == v, "초기 배포판 불일치")
    rows = []
    for unit, commit in zip(av.UNITS, (engine, plugin)):
        tree = av._git(repo, "rev-parse", commit + "^{tree}").decode().strip()
        rows.append(_approval(prior, unit, tree, "legacy", None, {}, None))
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with ledger.transaction(path, repo, write=True) as db:
        db.execute("""CREATE TABLE approvals(approval_id TEXT PRIMARY KEY, unit TEXT, seq INTEGER,
                   version TEXT, body TEXT NOT NULL, record BLOB, UNIQUE(unit,seq), UNIQUE(unit,version))""")
        db.execute("""CREATE TABLE events(id INTEGER PRIMARY KEY, approval_id TEXT REFERENCES approvals,
                   state TEXT, attempt TEXT, evidence TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
        for table in ("approvals", "events"):
            for op in ("UPDATE", "DELETE"):
                db.execute(f"""CREATE TRIGGER block_{table}_{op} BEFORE {op} ON {table}
                           BEGIN SELECT RAISE(ABORT,'append only'); END""")
        for row in rows:
            _append(db, row, None, initial=True)
        return ledger.read(db)["delivered"]


def _state(db, repo):
    state = ledger.read(db)
    require(all(state["delivered"]["engine"][k] == v for k, v in av._identity(repo).items()),
            "저장소·배포판과 승인 이력 불일치")
    return state


def status(path, repo):
    with ledger.transaction(path, repo) as db:
        return _state(db, repo)


def plugin_record(path, repo, commit, output):
    """Create the separate, full inventory for a plugin-only candidate."""
    ledger.external(output, repo)
    require(output.name == "plugin-release.json" and not output.exists(), "새 plugin-release.json 경로 필요")
    heads = status(path, repo)["delivered"]
    candidate = rc.Commit(repo, commit)
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "input"
        files = candidate.stage(root)
        prior = av.receipt(root)
        history = av.trusted_history(repo, prior, commit, heads["engine"]["commit"],
                                     heads["plugin"]["commit"], approvals=path)
        verify(root, files=files, history=history, channel="plugin")
        pin = av.snapshot(root, commit, files)
        pin.pop("engine")
        record = dict(channel="plugin", commit=commit, tree=candidate.tree, files=files,
                      repository=pin["repository"], edition=pin["edition"], fingerprints=pin,
                      fields=av.projection(root, files, "plugin")[1], plugin=pin["plugin"]["version"])
        with output.open("xb") as stream:
            stream.write((ledger.encode(record) + "\n").encode())
    return {"record_sha256": rc._hash(output), "commit": commit}


def _verify_candidate(repo, unit, file, digest):
    require(unit in av.UNITS and not file.is_symlink() and file.is_file(), "승인 단위·파일 오류")
    raw = file.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "승인할 기록 해시 불일치")
    record = parse(raw, file.name)
    commit = record["commit"]
    fmt = "plugin-release.json" if record["channel"] == "plugin" else "release.json"
    require(file.name == fmt and record["channel"] in ("both", unit), "공급 채널·기록 형식 불일치")
    if fmt == "release.json":
        rc.verify_original(repo, commit, record["repository"], record["edition"], file.parent, digest)
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "input"
        av.read_original(repo, commit, file, digest, root)
        # This is a new approval. Only candidates are subject to today's selection.
        files = record["files"]
        require(rf.inventory(root) == files, "후보 선택 목록 불일치")
        verify(root, files=files, channel=unit)
        prior = av.receipt(root)
        if fmt == "release.json":
            require(record["recovery"] == prior, "내장 기록 불일치")
        fields = av.projection(root, files, unit)[1]
    return raw, record, fields, prior


def approve(path, repo, unit, previous_id, file, digest):
    """Validate outside the lock, then compare the targeted channel and append atomically."""
    # An idempotent lookup of an old release must not run a newer selector.
    require(unit in av.UNITS and not file.is_symlink() and file.is_file(), "승인 단위·파일 오류")
    require(rc._hash(file) == digest, "승인할 기록 해시 불일치")
    with ledger.transaction(path, repo) as db:
        for row in _state(db, repo)["approvals"].values():
            if row["unit"] == unit and row["record_sha256"] == digest:
                ledger.original(db, path, row)
                return row
    raw, record, fields, prior = _verify_candidate(repo, unit, file, digest)
    pin = record["fingerprints"]
    with ledger.transaction(path, repo, write=True) as db:
        state = _state(db, repo)
        head = state["delivered"][unit]
        require(all(head[k] == pin[k] for k in ("repository", "edition")), "다른 저장소·배포판")
        version = pin[unit]["version"]
        for row in state["approvals"].values():
            if row["unit"] == unit and row["version"] == version:
                require(row["record_sha256"] == digest, "같은 버전의 다른 공급 기록")
                return row
        require(previous_id == head["approval_id"], "직전 승인 변경, 다시 검증하세요")
        require(unit not in state["pending"], "채널 공급 미확정")
        require(tuple(map(int, version.split("."))) > tuple(map(int, head["version"].split("."))),
                "직전 승인보다 높은 버전 필요")
        for name, current in state["delivered"].items():
            # The other half of a joint delivery may have succeeded already.
            if name != unit and current["record_sha256"] == digest:
                continue
            expected = dict(current["fingerprint"], version=current["version"], commit=current["commit"])
            require(av._unit(prior, name) == expected and current["commit"] != record["commit"],
                    f"{name} 직전 공급 이력 불일치 또는 자기 참조")
            if current["record_format"] != "legacy":
                ledger.original(db, path, current)
        row = _approval(pin, unit, record["tree"], file.name, digest, fields, head)
        key = _append(db, row, raw)
        return ledger.read(db)["approvals"][key]


def _lookup(db, path, repo, key):
    state = _state(db, repo)
    require(key in state["approvals"], "알 수 없는 승인")
    row = state["approvals"][key]
    require(row["record_format"] != "legacy", "최초 기준 재공급 금지")
    if row["state"] != "delivered":
        require(state["delivered"][row["unit"]]["approval_id"] == row["previous_id"],
                "직전 승인 변경")
    return row, state, parse(ledger.original(db, path, row), "approved record")


def begin(path, repo, key, attempt):
    """Only the transaction inserting a fresh attempt can return granted=True."""
    require(isinstance(attempt, str) and bool(attempt.strip()), "시도 식별자 필요")
    with ledger.transaction(path, repo, write=True) as db:
        row, state, _ = _lookup(db, path, repo, key)
        seen = any(e["approval_id"] == key and e["attempt"] == attempt for e in state["events"])
        grant = row["state"] in ("approved", "not_delivered") and not seen
        if grant:
            _event(db, key, "attempting", attempt)
            row = ledger.read(db)["approvals"][key]
        return dict(row, granted=grant)


def _finish(path, repo, key, attempt, state, evidence):
    with ledger.transaction(path, repo, write=True) as db:
        row, _, record = _lookup(db, path, repo, key)
        require(row["attempt"] == attempt and attempt, "공급 시도 불일치")
        require(row["state"] in ("attempting", "uncertain", state), "종료된 공급 시도")
        proof = evidence(row, record)
        if row["state"] != state:
            _event(db, key, state, attempt, proof)
        return ledger.read(db)["approvals"][key]


def uncertain(path, repo, key, attempt):
    return _finish(path, repo, key, attempt, "uncertain", lambda *_: "")


def not_delivered(path, repo, key, attempt, reference):
    """Operator attests absence after an external check. A timeout alone is insufficient."""
    require(reference.strip(), "외부 미공급 확인 근거 필요")
    return _finish(path, repo, key, attempt, "not_delivered", lambda *_: reference)


def confirm(path, repo, key, attempt, *, market_commit=None, artifacts=None):
    def observed(row, record):
        if row["unit"] == "plugin":
            require(artifacts is None and market_commit == row["commit"], "마켓 커밋 불일치")
            return market_commit
        require(market_commit is None and artifacts is not None and artifacts.is_dir()
                and not artifacts.is_symlink(), "발행 파일 확인 필요")
        hashes = {name: rc._hash(rf.regular(artifacts, name)) for name in record["artifacts"]}
        require(hashes == record["artifacts"], "발행 파일 해시 불일치")
        return ledger.encode(hashes)

    return _finish(path, repo, key, attempt, "delivered", observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True, help="저장소 밖의 배포판별 SQLite 이력")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init", help="확인된 0.1.0 공급 이력으로 최초 한 번 생성")
    init.add_argument("--previous", required=True)
    init.add_argument("--previous-plugin", required=True)
    commands.add_parser("status")
    plugin = commands.add_parser("plugin-record")
    plugin.add_argument("--commit", required=True)
    plugin.add_argument("--output", required=True, type=Path)
    approval = commands.add_parser("approve")
    approval.add_argument("--unit", choices=av.UNITS, required=True)
    approval.add_argument("--previous-id", required=True)
    approval.add_argument("--record", type=Path, required=True)
    approval.add_argument("--record-sha256", required=True)
    for name in ("begin", "uncertain", "not-delivered", "confirm"):
        command = commands.add_parser(name)
        command.add_argument("--approval-id", required=True)
        command.add_argument("--attempt", required=True)
        if name == "not-delivered":
            command.add_argument("--reference", required=True, help="외부 미공급 확인 기록 식별자")
        if name == "confirm":
            proof = command.add_mutually_exclusive_group(required=True)
            proof.add_argument("--market-commit", help="실제 마켓에서 확인한 커밋")
            proof.add_argument("--artifacts", type=Path, help="발행처에서 확인한 소스·휠 디렉터리")
    args = parser.parse_args()
    inputs = args.ledger, args.repo
    try:
        if args.action == "init":
            result = initialize(*inputs, args.previous, args.previous_plugin)
        elif args.action == "status":
            result = status(*inputs)
        elif args.action == "plugin-record":
            result = plugin_record(*inputs, args.commit, args.output)
        elif args.action == "approve":
            result = approve(*inputs, args.unit, args.previous_id, args.record, args.record_sha256)
        else:
            attempt = (*inputs, args.approval_id, args.attempt)
            if args.action == "begin":
                result = begin(*attempt)
            elif args.action == "uncertain":
                result = uncertain(*attempt)
            elif args.action == "not-delivered":
                result = not_delivered(*attempt, args.reference)
            else:
                result = confirm(*attempt, market_commit=args.market_commit, artifacts=args.artifacts)
    except ARTIFACT_ERRORS as exc:
        parser.exit(1, f"FAIL {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    # A shell that checks only the exit code must not publish on a replay.
    if args.action == "begin" and not result["granted"]:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
