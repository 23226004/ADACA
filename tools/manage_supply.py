"""ADR-005 operator commands. Record evidence and issue a single grant, never publish."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.foundation import ManifestInvalid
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


def initialize(path, repo, engine, plugin, *, first_engine=None, evidence=None):
    """Publish a complete ledger once. Only confirmed deliveries get initial events."""
    ledger.external(path, repo)
    require(not path.exists(), "이력 덮어쓰기 금지")
    require((engine is None) == (first_engine is not None) == (evidence is not None),
            "직전 엔진 또는 미발행 결정 중 하나 필요")
    refs = {"plugin": plugin} if engine is None else {"engine": engine, "plugin": plugin}
    require(all(isinstance(ref, str) and re.fullmatch("[0-9a-f]{40}", ref) for ref in refs.values()),
            "전체 커밋 SHA 필요")
    if engine is None:
        decision = ledger.decision(evidence, first_engine)
        require(all(decision[k] == v for k, v in av._identity(repo).items()), "미발행 결정 저장소·판 불일치")
        prior = av.historical(repo, plugin)
    else:
        prior = av.historical(repo, engine, plugin)
    for k, v in av._identity(repo).items():
        require(prior[k] == v, "초기 배포판 불일치")
    rows = []
    for unit, commit in refs.items():
        tree = av._git(repo, "rev-parse", commit + "^{tree}").decode().strip()
        row = _approval(prior, unit, tree, "legacy", None, {}, None)
        if first_engine:
            row["first_engine_sha256"] = first_engine
        rows.append(row)
    with TemporaryDirectory(dir=path.parent) as tmp:
        stage = Path(tmp) / "history.db"
        stage.touch(mode=0o600, exist_ok=False)
        with ledger.transaction(stage, repo, write=True) as db:
            _create(db, rows, first_engine, evidence)
        with ledger.transaction(stage, repo) as db:
            heads = _state(db, repo)["delivered"]
        try:
            # Hard linking a closed SQLite file is atomic and cannot replace an existing name.
            os.link(stage, path)
        except FileExistsError as exc:
            raise ManifestInvalid("이력 덮어쓰기 금지") from exc
        return heads


def _create(db, rows, first_engine, evidence):
    tables = ["approvals", "events"]
    if first_engine:
        db.execute("""CREATE TABLE engine_start(id INTEGER PRIMARY KEY CHECK(id=1),
                   digest TEXT NOT NULL, evidence BLOB NOT NULL)""")
        db.execute("INSERT INTO engine_start VALUES(1,?,?)", (first_engine, evidence))
        db.execute("""CREATE TRIGGER block_engine_start_INSERT BEFORE INSERT ON engine_start
                   BEGIN SELECT RAISE(ABORT,'immutable'); END""")
        tables.append("engine_start")
    db.execute("""CREATE TABLE approvals(approval_id TEXT PRIMARY KEY, unit TEXT, seq INTEGER,
               version TEXT, body TEXT NOT NULL, record BLOB, UNIQUE(unit,seq), UNIQUE(unit,version))""")
    db.execute("""CREATE TABLE events(id INTEGER PRIMARY KEY, approval_id TEXT REFERENCES approvals,
               state TEXT, attempt TEXT, evidence TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    for table in tables:
        for op in ("UPDATE", "DELETE"):
            db.execute(f"""CREATE TRIGGER block_{table}_{op} BEFORE {op} ON {table}
                       BEGIN SELECT RAISE(ABORT,'append only'); END""")
    for row in rows:
        _append(db, row, None, initial=True)


def _state(db, repo):
    state = ledger.read(db)
    require(all(state["delivered"]["plugin"][k] == v for k, v in av._identity(repo).items()),
            "저장소·배포판과 승인 이력 불일치")
    return state


def status(path, repo):
    with ledger.transaction(path, repo) as db:
        return _state(db, repo)


def checkpoint(path, repo, expected=None):
    """Compare a restored copy to an independently retained logical snapshot."""
    with ledger.transaction(path, repo) as db:
        require([r[0] for r in db.execute("PRAGMA integrity_check")] == ["ok"] and
                not db.execute("PRAGMA foreign_key_check").fetchone(), "원장 무결성 오류")
        state = _state(db, repo)
        for row in state["approvals"].values():
            if row["record_format"] != "legacy":
                ledger.original(db, path, row)
        triggers = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))
        protected = {f"block_{table}_{op}" for table in ("approvals", "events")
                     for op in ("UPDATE", "DELETE")}
        if "engine_start" in state:
            protected.update(f"block_engine_start_{op}" for op in ("INSERT", "UPDATE", "DELETE"))
        require(protected <= triggers.keys(), "원장 변경 방지 규칙 누락")
        digest = ledger.identifier(dict(state=state, triggers=triggers))
        require(expected is None or digest == expected, "복원 원장과 독립 보관한 최신 상태 불일치")
        return dict(state_sha256=digest, events=len(state["events"]),
                    delivered={k: v["approval_id"] for k, v in state["delivered"].items()},
                    pending={k: {f: v[f] for f in ("approval_id", "attempt", "state")}
                             for k, v in state["pending"].items()},
                    engine_start=state.get("engine_start"))


def plugin_record(path, repo, commit, output):
    """Create the separate, full inventory for a plugin-only candidate."""
    ledger.external(output, repo)
    require(output.name == "plugin-release.json" and not output.exists(), "새 plugin-release.json 경로 필요")
    heads = status(path, repo)["delivered"]
    require("engine" in heads, "최초 엔진은 공동 공급 기록 필요")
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
        prior = av.receipt(root)
        first = prior["engine"] == {"state": "unpublished"}
        index = verify(root, files=files, channel="both" if first else unit)
        if first:
            require(record["channel"] == "both", "최초 엔진은 공동 후보 필요")
            version = record["engine"]
            rc.verify_sdist(root, rf.regular(file.parent, f"autodocs-{version}.tar.gz"), files=files)
            rc.verify_wheel(root, rf.regular(file.parent, f"autodocs-{version}-py3-none-any.whl"),
                            index, files=files)
        if fmt == "release.json":
            require(record["recovery"] == prior, "내장 기록 불일치")
        fields = av.projection(root, files, unit)[1]
    return raw, record, fields, prior


def _existing(db, path, state, unit, digest, previous_id, first_engine):
    for row in state["approvals"].values():
        if row["unit"] == unit and row["record_sha256"] == digest:
            require(row.get("first_engine_sha256") == first_engine and
                    row["previous_id"] == previous_id, "재요청의 승인 기준 불일치")
            ledger.original(db, path, row)
            return row
    return None


def _first_binding(db, path, state, unit, first_engine, record, digest, prior):
    """Bind each half to the same decision. Never substitute the newly delivered plugin as prior."""
    heads = state["delivered"]
    if "engine" in heads:
        require(first_engine is None and prior["engine"] != {"state": "unpublished"},
                "최초 엔진 재승인 금지")
        return {}
    require(first_engine == state["engine_start"]["evidence_sha256"] and
            prior["engine"] == {"state": "unpublished"}, "최초 엔진 근거 불일치")
    require(not state["pending"] and record["channel"] == "both", "미확정 시도 또는 공동 기록 누락")
    binding = {"first_engine_sha256": first_engine}
    plugin = heads["plugin"]
    if unit == "plugin":
        require(plugin["record_format"] == "legacy", "공동 기록의 엔진 확인 대기")
    else:
        require(plugin["record_format"] == "release.json" and plugin["record_sha256"] == digest
                and plugin["commit"] == record["commit"] and plugin["tree"] == record["tree"],
                "동일 기록의 플러그인 공급 확인 필요")
        ledger.original(db, path, plugin)
        binding["plugin_approval_id"] = plugin["approval_id"]
        plugin = state["approvals"][plugin["previous_id"]]
    require(av._unit(prior, "plugin") == dict(plugin["fingerprint"], version=plugin["version"],
                                               commit=plugin["commit"]), "직전 플러그인 불일치")
    return binding


def approve(path, repo, unit, previous_id, file, digest, *, first_engine=None):
    """Verify outside the lock and compare delivery state again before appending."""
    require(unit in av.UNITS and not file.is_symlink() and file.is_file(), "승인 단위·파일 오류")
    require(rc._hash(file) == digest, "승인할 기록 해시 불일치")
    require((previous_id is None) == (first_engine is not None and unit == "engine"),
            "최초 엔진 승인만 직전 ID 없이 요청할 수 있습니다")
    # A replay returns the original approval without running a newer selector.
    with ledger.transaction(path, repo) as db:
        existing = _existing(db, path, _state(db, repo), unit, digest, previous_id, first_engine)
        if existing:
            return existing
    raw, record, fields, prior = _verify_candidate(repo, unit, file, digest)
    pin = record["fingerprints"]
    with ledger.transaction(path, repo, write=True) as db:
        state = _state(db, repo)
        existing = _existing(db, path, state, unit, digest, previous_id, first_engine)
        if existing:
            return existing
        head = state["delivered"].get(unit)
        require(all(state["delivered"]["plugin"][k] == pin[k] for k in ("repository", "edition")),
                "다른 저장소·배포판")
        version = pin[unit]["version"]
        require(not any(row["unit"] == unit and row["version"] == version
                        for row in state["approvals"].values()), "같은 버전의 다른 공급 기록")
        binding = _first_binding(db, path, state, unit, first_engine, record, digest, prior)
        require(previous_id == (head["approval_id"] if head else None), "직전 승인 변경, 다시 검증하세요")
        require(unit not in state["pending"], "채널 공급 미확정")
        if head:
            require(tuple(map(int, version.split("."))) > tuple(map(int, head["version"].split("."))),
                    "직전 승인보다 높은 버전 필요")
        for name, current in state["delivered"].items():
            if name != unit and current["record_sha256"] == digest:
                continue
            expected = dict(current["fingerprint"], version=current["version"], commit=current["commit"])
            require(av._unit(prior, name) == expected and current["commit"] != record["commit"],
                    f"{name} 직전 공급 이력 불일치 또는 자기 참조")
            if current["record_format"] != "legacy":
                ledger.original(db, path, current)
        row = _approval(pin, unit, record["tree"], file.name, digest, fields, head)
        row.update(binding)
        key = _append(db, row, raw)
        return ledger.read(db)["approvals"][key]


def _lookup(db, path, repo, key):
    state = _state(db, repo)
    require(key in state["approvals"], "알 수 없는 승인")
    row = state["approvals"][key]
    require(row["record_format"] != "legacy", "최초 기준 재공급 금지")
    if row["state"] != "delivered":
        head = state["delivered"].get(row["unit"])
        require((head["approval_id"] if head else None) == row["previous_id"], "직전 승인 변경")
        if "plugin_approval_id" in row:
            plugin = state["delivered"]["plugin"]
            require(plugin["approval_id"] == row["plugin_approval_id"], "플러그인 승인 변경")
            ledger.original(db, path, plugin)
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
        if "first_engine_sha256" in row:
            rc.verify_artifacts(artifacts, record)
            return ledger.encode(record["artifacts"])
        hashes = {name: rc._hash(rf.regular(artifacts, name)) for name in record["artifacts"]}
        require(hashes == record["artifacts"], "발행 파일 해시 불일치")
        return ledger.encode(hashes)

    return _finish(path, repo, key, attempt, "delivered", observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True, help="저장소 밖의 배포판별 SQLite 이력")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init", help="확인된 공급 이력으로 최초 한 번 생성")
    origin = init.add_mutually_exclusive_group(required=True)
    origin.add_argument("--previous")
    origin.add_argument("--first-engine", help="표준 입력으로 받는 엔진 미발행 결정 원본의 SHA-256")
    init.add_argument("--previous-plugin", required=True)
    commands.add_parser("status")
    commands.add_parser("checkpoint", help="보관할 승인·공급·시도 이력의 지문 확인")
    restore = commands.add_parser("verify-restore", help="복원한 원장을 독립 보관한 최신 지문과 대조")
    restore.add_argument("--state-sha256", required=True)
    plugin = commands.add_parser("plugin-record")
    plugin.add_argument("--commit", required=True)
    plugin.add_argument("--output", required=True, type=Path)
    approval = commands.add_parser("approve")
    approval.add_argument("--unit", choices=av.UNITS, required=True)
    approval.add_argument("--previous-id", help="해당 채널의 직전 공급 ID. 최초 엔진 승인만 생략")
    approval.add_argument("--first-engine", help="공동 후보의 두 승인에 사용할 미발행 결정 SHA-256")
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
            evidence = sys.stdin.buffer.read() if args.first_engine is not None else None
            result = initialize(*inputs, args.previous, args.previous_plugin,
                                first_engine=args.first_engine, evidence=evidence)
        elif args.action == "status":
            result = status(*inputs)
        elif args.action in ("checkpoint", "verify-restore"):
            result = checkpoint(*inputs, expected=getattr(args, "state_sha256", None))
        elif args.action == "plugin-record":
            result = plugin_record(*inputs, args.commit, args.output)
        elif args.action == "approve":
            result = approve(*inputs, args.unit, args.previous_id, args.record, args.record_sha256,
                             first_engine=args.first_engine)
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
