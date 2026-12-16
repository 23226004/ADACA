"""ADR-006. Resolve one external review against pinned Git objects and delivery heads."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, fields
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.foundation import StandardRef
from tools import artifact_versions as av, supply_history, supply_ledger
from tools.verify_release import require


@dataclass(frozen=True)
class Source:
    repository: str
    commit: str
    edition: str
    version: str
    digest: str

    def standard(self) -> StandardRef:
        return StandardRef(self.edition, self.version, self.digest)


@dataclass(frozen=True)
class Target:
    repository: str
    edition: str
    base_sha: str
    main_sha: str


@dataclass(frozen=True)
class Goals:
    standard: str
    digest: str
    engine: str
    plugin: str
    channel: str


@dataclass(frozen=True)
class Delivery:
    commit: str
    version: str
    format: str
    sha256: str
    approval_id: str
    record_sha256: str | None


@dataclass(frozen=True)
class Unpublished:
    state: str
    evidence_sha256: str


@dataclass(frozen=True)
class EditionInputs:
    source: Source
    target: Target
    goals: Goals
    engine: Delivery | Unpublished
    plugin: Delivery
    review_sha256: str

    def target_standard(self) -> StandardRef:
        return StandardRef(self.target.edition, self.goals.standard, self.goals.digest)


def _keys(obj, names, where):
    require(isinstance(obj, dict) and set(obj) == set(names), f"review: {where} 필드 누락 또는 추가")


def _group(cls, obj, where):
    _keys(obj, [f.name for f in fields(cls)], where)
    for name, value in obj.items():
        if name == "record_sha256" and obj["format"] == "v1":
            require(value is None, f"{where}: 구형 원본 해시 오류")
            continue
        require(isinstance(value, str) and value, f"{where}.{name}: 문자열 필요")
        if name in ("digest", "sha256", "approval_id", "record_sha256", "evidence_sha256"):
            require(re.fullmatch("[0-9a-f]{64}", value), f"{where}.{name}: SHA-256 필요")
        elif name in ("commit", "base_sha", "main_sha"):
            full_sha(value, f"{where}.{name}")
        elif name in ("version", "standard", "engine", "plugin"):
            av._version(value, f"{where}.{name}")
        elif name == "repository":
            require(re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", value, re.ASCII),
                    f"{where}: GitHub 저장소 URL 필요")
        elif name == "edition":
            require(re.fullmatch(r"[a-z0-9][a-z0-9-]*", value), f"{where}: 배포판 오류")
    return cls(**obj)


def full_sha(value, where):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value), f"{where}: 전체 커밋 SHA 필요")


def parse(raw: bytes) -> EditionInputs:
    data = supply_history.parse(raw, "review")
    _keys(data, ("source", "target", "goals", "prior"), "root")
    _keys(data["prior"], av.UNITS, "prior")
    source = _group(Source, data["source"], "source")
    target = _group(Target, data["target"], "target")
    goals = _group(Goals, data["goals"], "goals")
    raw_engine = data["prior"]["engine"]
    first = isinstance(raw_engine, dict) and "state" in raw_engine
    engine = _group(Unpublished if first else Delivery, raw_engine, "prior.engine")
    plugin = _group(Delivery, data["prior"]["plugin"], "prior.plugin")
    require(source.edition == "adaca" and target.edition != source.edition and
            target.repository != source.repository, "review: 원본·대상 식별자 불일치")
    require(goals.channel in ("both", *av.UNITS), "review: channel 오류")
    if first:
        require(engine.state == "unpublished" and goals.channel == "both" and plugin.format == "v1",
                "review: 최초 엔진은 기존 플러그인과 공동 검증 필요")
    else:
        require(engine.format in ("v1", "v2") and plugin.format in ("v1", "v2"),
                "review: 직전 지문 형식 오류")
    return EditionInputs(source, target, goals, engine, plugin, hashlib.sha256(raw).hexdigest())


def _origin(repo, expected):
    url = av._git(repo, "remote", "get-url", "origin").decode().strip().removesuffix(".git")
    if url.startswith("git@github.com:"):
        url = "https://github.com/" + url.split(":", 1)[1]
    require(url == expected, "review: origin 저장소 불일치")


def check_refs(review: EditionInputs, source: Path, target: Path, candidate: str | None):
    _origin(source, review.source.repository)
    _origin(target, review.target.repository)
    pin = review.target
    main = av._git(target, "rev-parse", "--verify", "refs/remotes/origin/main").decode().strip()
    require(main == pin.main_sha, "review: origin/main 변경")
    if candidate is not None:
        full_sha(candidate, "candidate")
        require(all(candidate != row.commit for row in (review.engine, review.plugin)
                    if isinstance(row, Delivery)), "직전 공급 커밋 자기 참조")
        for parent in (pin.base_sha, main):
            require(av._git(target, "merge-base", parent, candidate).decode().strip() == parent,
                    "review: 후보가 대상 기준 또는 main을 포함하지 않습니다")


def history(review: EditionInputs, repo: Path, approvals: Path):
    """Bind both IDs and originals to one read transaction, including legacy first deliveries."""
    if isinstance(review.engine, Unpublished):
        pin = review.plugin
        receipt, rows = av.first_baseline(repo, pin.commit, approvals, review.engine.evidence_sha256,
                                          plugin_id=pin.approval_id)
        require(receipt == dict(repository=review.target.repository, edition=review.target.edition,
                                engine={"state": "unpublished"},
                                plugin=dict(commit=pin.commit, version=pin.version,
                                            format=pin.format, sha256=pin.sha256)),
                "review: 최초 엔진 또는 직전 플러그인 불일치")
        return receipt, rows
    with TemporaryDirectory() as tmp:
        export = Path(tmp) / "confirmed"
        heads = supply_ledger.snapshot(approvals, repo, export)
        for unit in av.UNITS:
            row = heads[unit]
            expected = getattr(review, unit)
            current = Delivery(row["commit"], row["version"], **row["fingerprint"],
                               approval_id=row["approval_id"], record_sha256=row["record_sha256"])
            require(current == expected and row["repository"] == review.target.repository and
                    row["edition"] == review.target.edition, f"review: {unit} 직전 공급 승인 변경")
        supplied = export if any(h["record_format"] != "legacy" for h in heads.values()) else None
        receipt, rows = av._supplied(repo, review.engine.commit, review.plugin.commit, supplied)
        require(receipt["repository"] == review.target.repository and receipt["edition"] == review.target.edition,
                "review: 직전 공급 저장소·판 불일치")
        for unit in av.UNITS:
            pin = getattr(review, unit)
            require(av._unit(receipt, unit) == dict(commit=pin.commit, version=pin.version,
                                                    format=pin.format, sha256=pin.sha256),
                    f"review: {unit} 직전 원본과 불일치")
        return receipt, rows
