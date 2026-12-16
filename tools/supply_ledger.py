"""Read the operator's append-only, single-edition SQLite delivery history."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

from autodocs.foundation import ManifestInvalid
from tools import release_files as rf
from tools.supply_history import parse, require

UNITS = ("engine", "plugin")
TRANSITIONS = {
    "approved": ("attempting",),
    "attempting": ("uncertain", "delivered", "not_delivered"),
    "uncertain": ("delivered", "not_delivered"),
    "not_delivered": ("attempting",),
    "delivered": (),
}


def encode(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def identifier(value) -> str:
    return hashlib.sha256(encode(value).encode()).hexdigest()


def decision(raw: bytes, digest: str) -> dict:
    """Check an independently pinned operator decision. An empty search is insufficient."""
    require(isinstance(raw, bytes) and hashlib.sha256(raw).hexdigest() == digest,
            "최초 엔진 미발행 근거 해시 불일치")
    data = parse(raw, "engine_start")
    fields = {"repository", "edition", "unit", "decision", "reviewer", "reviewed_at", "scope"}
    require(data.keys() == fields | {"references"} and
            all(isinstance(data[k], str) and data[k].strip() for k in fields) and
            data["unit"] == "engine" and data["decision"] == "unpublished",
            "최초 엔진 미발행 결정 필요")
    refs = data["references"]
    require(isinstance(refs, list) and refs and all(isinstance(ref, str) and ref.strip() for ref in refs),
            "미발행 확인 자료 필요")
    stamp = data["reviewed_at"]
    try:
        when = datetime.fromisoformat(stamp.removesuffix("Z") + ("+00:00" if stamp.endswith("Z") else ""))
    except ValueError as exc:
        raise ManifestInvalid("미발행 확인 시각 오류") from exc
    require(when.tzinfo is not None, "미발행 확인 시각에 시간대 필요")
    return data


def _engine_start(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='engine_start'").fetchone():
        return None
    rows = db.execute("SELECT digest, evidence FROM engine_start").fetchall()
    require(len(rows) == 1, "엔진 초기 결정 누락 또는 중복")
    digest, raw = rows[0]
    data = decision(raw, digest)
    return digest, (data["repository"], data["edition"])


def external(path: Path, repo: Path) -> None:
    require(not path.is_symlink() and not path.resolve().is_relative_to(repo.resolve()),
            "저장소 외부 승인 이력 필요")


@contextmanager
def transaction(path: Path, repo: Path, *, write=False):
    external(path, repo)
    require(path.is_file(), "승인 이력 파일 누락")
    uri = path.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro")
    try:
        with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=15)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
    except sqlite3.Error as exc:
        raise ManifestInvalid(f"승인 이력 처리 실패: {exc}") from exc


def _check_first(row, start, delivered, pending):
    """Validate ordering during replay, not just when approving a new record."""
    require(not pending and row.get("first_engine_sha256") == start[0], "최초 공급 근거 또는 순서 오류")
    if not delivered:
        require(row["unit"] == "plugin" and row["record_format"] == "legacy", "기존 플러그인 공급 필요")
        return
    plugin = delivered["plugin"]
    require(row["record_format"] == "release.json", "최초 엔진 공동 공급 기록 필요")
    if row["unit"] == "plugin":
        require(plugin["record_format"] == "legacy", "공동 기록의 엔진 확인 대기")
    else:
        require(plugin["record_format"] == "release.json" and
                row.get("plugin_approval_id") == plugin["approval_id"] and
                all(row[k] == plugin[k] for k in ("record_sha256", "commit", "tree")),
                "동일 기록의 플러그인 공급 확인 필요")


def read(db: sqlite3.Connection) -> dict:
    """Replay immutable approvals and transitions in a single consistent snapshot."""
    approvals, delivered, pending, events = {}, {}, {}, []
    start = _engine_start(db)
    identity = start[1] if start else None
    for stored in db.execute("SELECT approval_id, unit, seq, version, body FROM approvals"):
        row = parse(stored["body"].encode(), "approval")
        key = stored["approval_id"]
        require(identifier(row) == key and row["unit"] in UNITS, "승인 식별자 오류")
        require((stored["unit"], stored["seq"], stored["version"]) ==
                (row["unit"], row["sequence"], row["version"]), "승인 색인 불일치")
        current = (row["repository"], row["edition"])
        require(identity in (None, current), "다른 배포판 승인 혼입")
        identity = current
        approvals[key] = dict(row, approval_id=key)
    attempts = set()
    for item in db.execute("SELECT * FROM events ORDER BY id"):
        event = dict(item)
        key, state, attempt = event["approval_id"], event["state"], event["attempt"]
        require(key in approvals and event["id"] == len(events) + 1, "공급 이력 누락")
        row = approvals[key]
        unit = row["unit"]
        head = delivered.get(unit)
        if "state" not in row:
            require(unit not in pending, "채널 중복 승인")
            require(row["previous_id"] == (head["approval_id"] if head else None)
                    and row["sequence"] == (head["sequence"] + 1 if head else 1), "승인 순서 오류")
            if start and "engine" not in delivered:
                _check_first(row, start, delivered, pending)
            else:
                require("first_engine_sha256" not in row and "plugin_approval_id" not in row,
                        "최초 엔진 근거 재사용 금지")
            initial = head is None and not (start and unit == "engine")
            require(state == ("delivered" if initial else "approved") and not attempt, "첫 공급 상태 오류")
            pending[unit] = row
        else:
            require(state in TRANSITIONS[row["state"]] and pending.get(unit) is row, "공급 상태 전이 오류")
            if state == "attempting":
                require(attempt and (key, attempt) not in attempts, "공급 시도 재사용")
                attempts.add((key, attempt))
            else:
                require(row["attempt"] == attempt, "공급 시도 불일치")
        row.update(state=state, attempt=attempt)
        if state == "delivered":
            delivered[unit] = pending.pop(unit)
        events.append(event)
    require("plugin" in delivered and (start or "engine" in delivered) and
            all("state" in row for row in approvals.values()),
            "채널별 공급 이력 누락")
    result = dict(delivered=delivered, pending=pending, approvals=approvals, events=events)
    if start:
        result["engine_start"] = dict(state="unpublished", evidence_sha256=start[0])
    return result


def original(db, path: Path, row: dict) -> bytes:
    """Fallback only to a separately retained byte-for-byte copy of the pinned record."""
    digest = row["record_sha256"]
    raw, = db.execute("SELECT record FROM approvals WHERE approval_id=?", (row["approval_id"],)).fetchone()
    if raw is None or hashlib.sha256(raw).hexdigest() != digest:
        raw = rf.regular(path.parent, f"records/{digest}.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "공급 기록과 보관 사본 불일치")
    return raw


def snapshot(path: Path, repo: Path, folder: Path) -> dict:
    """Materialize only confirmed v2 records for the independent ADR-005 reader."""
    with transaction(path, repo) as db:
        heads = read(db)["delivered"]
        require("engine" in heads, "미발행 엔진은 기존 공급 이력으로 내보낼 수 없습니다")
        (folder / "records").mkdir(parents=True)
        for unit, row in heads.items():
            if row["record_format"] == "legacy":
                continue
            raw = original(db, path, row)
            (folder / "records" / (row["record_sha256"] + ".json")).write_bytes(raw)
            (folder / (unit + ".json")).write_text(encode(row), encoding="utf-8")
        return heads
