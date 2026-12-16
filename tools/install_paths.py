"""ADR-005 S4-04: compare each installation against trusted Git and wheel inputs."""
from __future__ import annotations

import csv
import hashlib
import stat
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.features.release import validate_bundle
from autodocs.foundation import ManifestInvalid
from autodocs.platform import standard
from tools import artifact_versions as av, release_files as rf, supply_history, supply_ledger
from tools.verify_release import require, verify_wheel

# Independently reviewed 0.1.0 Git path sets, sorted, one UTF-8 path per LF.
# Both derivatives shipped the same paths. Verify bytes and modes separately.
LEGACY_PACKAGE = "392e4991de9c1bc206c86cdfd16963279cf2b1156a21e8f2694be933a6059596"
LEGACY_PLUGINS = {
    "f07c037801dfdad4460dfb5712e6d03c0938fff98e807a8c2f950223fe045573",
    "02914e9e3fdb3df7e04f1a54aa69069b44b2d2aa954699f55dae99c50ceb90bb",
}


@dataclass(frozen=True)
class Plan:
    files: dict[str, tuple[str, str]]
    absent: frozenset[str] = frozenset()
    fields: dict | None = None
    record: str | None = None


def after_update(previous: Plan, candidate: Plan) -> Plan:
    old = set(previous.files)
    if previous.record:
        old.add(previous.record)
    missing = old - candidate.files.keys() - {candidate.record}
    return replace(candidate, absent=candidate.absent.union(missing))


def origin(repo: Path, ledger: Path | None, unit: str, start: str, latest: str):
    """Select an earlier delivered installation without relaxing the release baseline."""
    require(ledger is not None and ledger.is_file(), "건너뛰기 갱신에 승인 이력 파일 필요")
    with supply_ledger.transaction(ledger, repo) as db:
        state = supply_ledger.read(db)
        require(unit in state["delivered"], "미발행 채널에는 이전 설치 경로가 없습니다")
        head = state["delivered"][unit]
        require(head["commit"] == latest, f"{unit} 직전 공급 변경")
        matches = [row for row in state["approvals"].values() if row["unit"] == unit
                   and row["state"] == "delivered" and row["commit"] == start
                   and row["sequence"] < head["sequence"]]
        require(len(matches) == 1, f"{unit} 확인된 이전 출발 커밋 필요")
        row = matches[0]
        if row["record_format"] == "legacy":
            prior = av.historical(repo, start)
            expected = dict(row["fingerprint"], version=row["version"], commit=start)
            require(av._unit(prior, unit) == expected and
                    all(prior[k] == row[k] for k in ("edition", "repository")), "구형 출발 이력 불일치")
            return None
        raw = supply_ledger.original(db, ledger, row)
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "origin"
        path = Path(tmp) / "record.json"
        path.write_bytes(raw)
        record = av.read_original(repo, start, path, row["record_sha256"], root)
        inputs = av.projection(root, record["files"], unit)
        supply_history.match_approval(row, record, unit, inputs[1])
        return inputs


def _legacy(root: Path, plugin: bool) -> dict:
    folders = ["src/autodocs", "standard"]
    if plugin:
        folders.extend(("docs/guides", "bin", "commands", "skills", "hooks", "adapters/codex"))
    names = {p.relative_to(root).as_posix() for folder in folders for p in (root / folder).rglob("*")
             if p.is_file() or p.is_symlink()}
    if plugin:
        names.add(av.PLUGIN)
    digest = hashlib.sha256("".join(name + "\n" for name in sorted(names)).encode()).hexdigest()
    require(av.engine_version(root) == av.plugin_version(root) == "0.1.0"
            and digest in (LEGACY_PLUGINS if plugin else {LEGACY_PACKAGE}), "미검증 구형 설치 경로")
    return {name: _signature(rf.regular(root, name)) for name in names}


def _signature(path: Path) -> tuple[str, str]:
    mode = "100755" if path.stat().st_mode & 0o111 else "100644"
    return mode, hashlib.sha256(path.read_bytes()).hexdigest()


def _projection(projected: tuple) -> Plan:
    rows, fields = projected
    return Plan({name: (mode, digest) for name, mode, digest in rows}, fields=fields)


def plugin_plan(old: Path, new: Path, history, files: dict) -> tuple[Plan, Plan]:
    if history is None:
        before = Plan(_legacy(old, True), fields=av.projection(old, {}, "plugin")[1])
    else:
        before = _projection(history)
    current = _projection(av.projection(new, files, "plugin"))
    # Git marketplaces retain tracked files even after a role change or delisting.
    for name in before.files.keys() - current.files.keys():
        if (new / name).exists() or (new / name).is_symlink():
            current.files[name] = _signature(rf.regular(new, name))
    return before, after_update(before, current)


def wheel_plan(root: Path, wheel: Path, *, files: dict, index: dict, legacy=False) -> Plan:
    payload = verify_wheel(root, wheel, index, files=files, legacy=legacy)
    return Plan(payload, record=f"autodocs-{av.engine_version(root)}.dist-info/RECORD")


def previous_wheel(root: Path, wheel: Path, history) -> Plan:
    if history is None:
        return wheel_plan(root, wheel, files=_legacy(root, False), index={}, legacy=True)
    # The old package must not be reselected with the candidate's module list.
    files = {name: (mode, digest) for name, mode, digest in history[0]}
    _, index = validate_bundle(standard.load_manifest(root / "standard"))
    return wheel_plan(root, wheel, files=files, index=index)


def _absent(root: Path, name: str) -> bool:
    path = root
    for part in rf.canonical(name).split("/"):
        path = path / part
        try:
            if stat.S_ISLNK(path.lstat().st_mode):
                return False
        except FileNotFoundError:
            return True
    return False


def _ownership(root: Path, plan: Plan) -> list[str]:
    # pip rewrites RECORD and creates scripts, metadata and caches of its own.
    # Compare package ownership without following paths outside site-packages.
    owned = set()
    with rf.regular(root, plan.record).open(encoding="utf-8", newline="") as f:
        for row in csv.reader(f, strict=True):
            require(len(row) == 3, "설치 RECORD 형식 오류")
            name = row[0].replace("\\", "/")
            if name.startswith("autodocs/") and "__pycache__" not in name.split("/"):
                require(rf.canonical(name) not in owned, f"설치 RECORD 중복: {name}")
                owned.add(name)
    expected = {name for name in plan.files if name.startswith("autodocs/")}
    return [f"RECORD 소유 경로 불일치: {name}" for name in sorted(expected ^ owned)]


def inspect(root: Path, plan: Plan, division: str, stage: str) -> list[str]:
    """Retain diagnostics for every stage. Never repair or import a suspect file."""
    errors = []
    require(root.is_dir() and not root.is_symlink(), f"{division}/{stage} 설치 루트 오류")
    for name, expected in sorted(plan.files.items()):
        try:
            actual = _signature(rf.regular(root, name))
            if actual[0] != expected[0]:
                errors.append(f"실행 권한 불일치: {name}")
            if actual[1] != expected[1]:
                errors.append(f"내용 불일치: {name}")
        except (ManifestInvalid, OSError) as exc:
            errors.append(f"{name}: {exc}")
    for name in sorted(plan.absent):
        if not _absent(root, name):
            errors.append(f"삭제 경로 잔존: {name}")
    if plan.fields is not None:
        try:
            rf.regular(root, "pyproject.toml")
            fields = av.projection(root, {}, "plugin")[1]
            for key, value in plan.fields.items():
                if fields[key] != value:
                    errors.append(f"pyproject.toml 설정 불일치: {key}")
        except (ManifestInvalid, OSError, KeyError, TypeError) as exc:
            errors.append(f"pyproject.toml: {exc}")
    if plan.record:
        try:
            errors.extend(_ownership(root, plan))
        except (ManifestInvalid, OSError, UnicodeError, csv.Error) as exc:
            errors.append(f"{plan.record}: {exc}")
    return [f"{division}/{stage} {error}" for error in errors]
