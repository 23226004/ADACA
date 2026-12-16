"""ADR-002: 직전 배포 커밋의 설치 내용과 후보를 비교한다. 후보 자신을 기준으로 삼지 않는다."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from autodocs.foundation import ManifestInvalid

from tools import release_files, supply_history, supply_ledger

BASELINE = release_files.BASELINE
UNITS = ("engine", "plugin")
PLUGIN = ".claude-plugin/plugin.json"
MARKET = ".claude-plugin/marketplace.json"
SHARED = ("src/autodocs", "standard", "docs/guides")


def _version(value, location: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        raise ManifestInvalid(f"{location}: 버전은 major.minor.patch 형식이어야 합니다")
    return value


def _toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ManifestInvalid(f"{path.name}: {exc}") from exc


def _json(path: Path) -> dict:
    return supply_history.parse(path.read_bytes(), path.name)


def engine_version(root: Path) -> str:
    project = _toml(root / "pyproject.toml")["project"]
    if project.get("name") != "autodocs":
        raise ManifestInvalid("pyproject.toml: project.name 불일치")
    return _version(project.get("version"), "pyproject.toml: project.version")


def plugin_version(root: Path) -> str:
    return _version(_json(root / PLUGIN).get("version"), PLUGIN)


def _digest(root: Path, folders: tuple[str, ...], metadata: dict) -> str:
    hasher = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode())
    for folder in folders:
        for file in sorted((root / folder).rglob("*")):
            if not file.is_file() or file.name == ".DS_Store" or file.suffix == ".pyc" or "__pycache__" in file.parts:
                continue
            hasher.update(file.relative_to(root).as_posix().encode() + b"\0")
            hasher.update(hashlib.sha256(file.read_bytes()).digest())
    return hasher.hexdigest()


def _legacy(root: Path, commit: str) -> dict:
    """마켓플레이스는 구버전 단일 매니페스트에도 있는 배포판 식별자다."""
    market = _json(root / MARKET)
    entry, = market["plugins"]
    project = _toml(root / "pyproject.toml")
    shared = _digest(root, SHARED, {})
    hook = root / "hatch_build.py"
    engine = {"shared": shared, "package": project["project"],
              "wheel": project["tool"]["hatch"]["build"]["targets"]["wheel"],
              "hook": hashlib.sha256(hook.read_bytes()).hexdigest() if hook.exists() else None}
    # Preserve the earlier fingerprint format for commits that predate ADR-003.
    if (root / "tools/release_files.py").is_file():
        engine["build"] = project["build-system"]
        engine["sdist"] = project["tool"]["hatch"]["build"]["targets"]["sdist"]
        engine["verification"] = {
            name: hashlib.sha256((root / "tools" / name).read_bytes()).hexdigest()
            for name in ("release_files.py", "package_checks.py", "artifact_versions.py", "verify_release.py")
        }
    plugin = {"shared": shared, "manifest": _json(root / PLUGIN),
              "engine": engine_version(root), "dependencies": project["project"].get("dependencies", [])}
    return {
        "edition": market["name"], "repository": entry["repository"], "commit": commit,
        "engine": {"version": engine_version(root), "sha256": _digest(root, (), engine)},
        "plugin": {"version": plugin_version(root),
                   "sha256": _digest(root, ("bin", "commands", "hooks", "skills"), plugin)},
    }


def _git(repo: Path, *args: str, data: bytes = b"") -> bytes:
    result = subprocess.run(["git", "--no-replace-objects", "-C", repo, *args],
                            input=data, capture_output=True, timeout=60)
    if result.returncode:
        raise ManifestInvalid(f"직전 배포 Git {args[0]} 오류")
    return result.stdout


def export_commit(repo: Path, ref: str, out: Path, *, recorded: dict | None = None) -> str:
    """Export exact Git blobs and modes, including for pre-inventory installations."""
    commit = _git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    out.mkdir()
    entries = []
    for row in _git(repo, "ls-tree", "-rz", commit).split(b"\0"):
        if not row:
            continue
        meta, path = row.split(b"\t", 1)
        mode, kind, oid = meta.split()
        if recorded is not None:
            name = path.decode("utf-8", errors="surrogateescape")
            if name not in recorded:
                continue
            supply_history.require(mode.decode() == recorded[name]["mode"], f"Git 모드 불일치: {name}")
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ManifestInvalid(f"직전 배포 일반 파일 아님: {path!r}")
        # Historical trees contain decomposed filenames outside the release inventory.
        name = path.decode()
        if "\\" in name or ":" in name or any(p in ("", ".", "..") for p in name.split("/")):
            raise ManifestInvalid(f"Git 경로 오류: {name!r}")
        entries.append((name, mode, oid))
    if recorded is not None:
        supply_history.require(len(entries) == len(recorded), "기록된 Git 경로 누락")
    data = _git(repo, "cat-file", "--batch", data=b"".join(oid + b"\n" for _, _, oid in entries))
    offset = 0
    for name, mode, oid in entries:
        end = data.index(b"\n", offset)
        actual, kind, size = data[offset:end].split()
        offset = end + 1
        end = offset + int(size)
        if oid != actual or kind != b"blob" or data[end:end + 1] != b"\n":
            raise ManifestInvalid(f"Git blob 불일치: {name}")
        if recorded is not None:
            digest = hashlib.sha256(data[offset:end]).hexdigest()
            supply_history.require(recorded[name]["sha256"] == digest, f"Git 바이트 불일치: {name}")
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(data[offset:end])
        dest.chmod(int(mode[-3:], 8))
        offset = end + 1
    return commit


def _identity(root: Path) -> dict:
    market = _json(root / MARKET)
    item, = market["plugins"]
    return {"edition": market["name"], "repository": item["repository"]}


def projection(root: Path, files: dict, unit: str) -> tuple[list, dict]:
    """Use the same rows for diagnostics and hashing. Commit IDs are evidence only."""
    if unit not in UNITS:
        raise ManifestInvalid(f"알 수 없는 설치 단위: {unit}")
    rows = [[path, meta["mode"], meta["sha256"]] for path, meta in sorted(files.items())
            if meta["role"] == "both" or (unit == "engine" and meta["role"] == "engine")]
    fields = {}
    if unit == "plugin":
        project = _toml(root / "pyproject.toml")["project"]
        fields = {k: project[k] for k in ("version", "requires-python", "dependencies")}
    return rows, fields


def fingerprint(identity: dict, unit: str, rows: list, fields: dict) -> str:
    payload = ["v2", identity["repository"], identity["edition"], unit, rows, fields]
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def snapshot(root: Path, commit: str, files: dict | None = None) -> dict:
    if files is None:
        files = release_files.inventory(root)
    record = _identity(root)
    for unit, version in (("engine", engine_version(root)), ("plugin", plugin_version(root))):
        value = fingerprint(record, unit, *projection(root, files, unit))
        record[unit] = {"format": "v2", "commit": commit, "version": version, "sha256": value}
    return record


def _unit(record, unit):
    """Read the original untagged receipt without changing its stored bytes."""
    if not isinstance(record, dict) or not isinstance(record.get(unit), dict):
        raise ManifestInvalid(f"{BASELINE}: {unit} 기록 누락")
    old = record[unit]
    if "commit" in record:
        if set(old) != {"version", "sha256"}:
            raise ManifestInvalid(f"{BASELINE}: 구형 {unit} 형식 오류")
        old = dict(old, commit=record["commit"], format="v1")
    if (set(old) != {"commit", "version", "format", "sha256"} or old["format"] not in ("v1", "v2")
            or not isinstance(old["commit"], str) or not re.fullmatch("[0-9a-f]{40}", old["commit"])
            or not isinstance(old["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", old["sha256"])):
        raise ManifestInvalid(f"{BASELINE}: {unit} 커밋·형식 또는 지문 오류")
    _version(old["version"], f"{BASELINE}: {unit}")
    return old


def receipt(root: Path) -> dict:
    prior = _json(release_files.regular(root, BASELINE))
    identity = _identity(root)
    if not isinstance(prior, dict) or set(prior) not in (set(identity) | set(UNITS),
                                                       set(identity) | set(UNITS) | {"commit"}):
        raise ManifestInvalid(f"{BASELINE}: 공급 기록 형식 오류")
    for key, value in identity.items():
        if prior[key] != value:
            raise ManifestInvalid(f"{BASELINE}: {key} 불일치")
    for unit in UNITS:
        if unit == "engine" and prior[unit] == {"state": "unpublished"}:
            supply_history.require("commit" not in prior, "미발행 엔진에 공통 커밋 사용 불가")
            continue
        _unit(prior, unit)
    return prior


def read_original(repo: Path, commit: str, path: Path, digest: str, out: Path) -> dict:
    """Reconstruct exactly the approved inventory without running an old or current selector."""
    require = supply_history.require
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "전체 커밋 SHA 필요")
    tree = _git(repo, "rev-parse", "--verify", commit + "^{tree}").decode().strip()
    record = supply_history.read_record(path, digest, commit, tree)
    files = record["files"]
    require(export_commit(repo, commit, out, recorded=files) == commit, "Git 커밋 불일치")
    actual = snapshot(out, commit, files)
    for key in ("repository", "edition"):
        require(record.get(key) == actual[key], f"{key} 불일치")
    if record["channel"] == "plugin":
        actual.pop("engine")
        require(record.get("fields") == projection(out, files, "plugin")[1], "플러그인 설정 불일치")
    for unit in UNITS:
        if unit in actual:
            require(record.get(unit) == actual[unit]["version"], f"{unit} 기록 버전 불일치")
    require(record.get("fingerprints") == actual, "v2 기록 지문 불일치")
    return record


def _supplied(repo: Path, engine: str, plugin: str, approvals: Path | None):
    """Return the two verified unit receipts and independent comparison rows."""
    with TemporaryDirectory() as tmp:
        if approvals is not None and approvals.is_file():
            folder = Path(tmp) / "confirmed"
            heads = supply_ledger.snapshot(approvals, repo, folder)
            exported = folder if any(row["record_format"] != "legacy" for row in heads.values()) else None
            prior, rows = _supplied(repo, engine, plugin, exported)
            for unit, row in heads.items():
                expected = dict(row["fingerprint"], commit=row["commit"], version=row["version"])
                supply_history.require(_unit(prior, unit) == expected and
                                       all(prior[k] == row[k] for k in ("repository", "edition")),
                                       f"{unit} 직전 승인 불일치")
            return prior, rows
        cache = {}
        units, rows, identity = {}, {}, None
        for unit, ref in zip(UNITS, (engine, plugin)):
            commit = _git(repo, "rev-parse", "--verify", "--end-of-options",
                          ref + "^{commit}").decode().strip()
            # A plugin can move to v2 while the engine still uses an unmarked 0.1.0.
            entry = approvals / (unit + ".json") if approvals is not None else None
            if entry is None or (engine != plugin and not entry.exists() and not entry.is_symlink()):
                if commit not in cache:
                    if _git(repo, "ls-tree", "--name-only", commit, "--", "tools/release_files.py"):
                        raise ManifestInvalid(f"{BASELINE}: {unit} v2 외부 승인 자료 필요")
                    root = Path(tmp) / commit
                    export_commit(repo, commit, root)
                    if engine_version(root) != "0.1.0" or plugin_version(root) != "0.1.0":
                        raise ManifestInvalid(f"{BASELINE}: {unit} v2 외부 승인 자료 필요")
                    cache[commit] = _legacy(root, commit)
                source = cache[commit]
                rows[unit] = None
            else:
                approval, path = supply_history.load_approval(approvals, repo, unit, commit)
                digest = approval["record_sha256"]
                key = (commit, digest)
                if key not in cache:
                    root = Path(tmp) / unit
                    record = read_original(repo, commit, path, digest, root)
                    cache[key] = (root, record)
                root, record = cache[key]
                rows[unit] = projection(root, record["files"], unit)
                supply_history.match_approval(approval, record, unit, rows[unit][1])
                source = record["fingerprints"]
            current = {k: source[k] for k in ("repository", "edition")}
            if identity is not None and identity != current:
                raise ManifestInvalid("채널 간 배포판 불일치")
            identity = current
            units[unit] = _unit(source, unit)
        if approvals is None and engine == plugin:
            return source, rows
        return {**identity, **units}, rows


def historical(repo: Path, ref: str, plugin_ref: str | None = None, *, approvals: Path | None = None) -> dict:
    return _supplied(repo, ref, plugin_ref or ref, approvals)[0]


def _difference(before, after) -> str:
    old, new = ({path: (mode, digest) for path, mode, digest in p[0]} for p in (before, after))
    changed = []
    for path in sorted(old.keys() | new.keys()):
        if old.get(path) == new.get(path):
            continue
        if path not in old:
            reason = "추가"
        elif path not in new:
            reason = "삭제"
        elif old[path][0] != new[path][0]:
            reason = f"모드 {old[path][0]} → {new[path][0]}"
        else:
            reason = "내용"
        changed.append(f"{path} ({reason})")
    changed.extend(f"pyproject.toml ({key})" for key in after[1] if before[1].get(key) != after[1][key])
    return ", ".join(changed)


def first_baseline(repo, plugin, approvals, digest, *, plugin_id=None):
    """Read one consistent decision and confirmed legacy plugin, excluding private evidence."""
    require = supply_history.require
    require(approvals is not None and approvals.is_file(), "최초 엔진은 외부 SQLite 승인 이력 필요")
    require(isinstance(plugin, str) and re.fullmatch("[0-9a-f]{40}", plugin),
            "직전 플러그인 전체 SHA 필요")
    with supply_ledger.transaction(approvals, repo) as db:
        state = supply_ledger.read(db)
        require("engine" not in state["delivered"] and not state["pending"] and
                state["engine_start"]["evidence_sha256"] == digest, "최초 엔진 근거 또는 공급 상태 변경")
        head = state["delivered"]["plugin"]
        require(head["record_format"] == "legacy" and head["commit"] == plugin and
                (plugin_id is None or head["approval_id"] == plugin_id),
                "직전 플러그인 공급 변경")
    supplied = historical(repo, plugin)
    actual = _unit(supplied, "plugin")
    require(all(supplied[k] == head[k] for k in ("repository", "edition")) and
            actual == dict(head["fingerprint"], version=head["version"], commit=plugin),
            "직전 플러그인 기록 불일치")
    return (dict(repository=head["repository"], edition=head["edition"],
                 engine={"state": "unpublished"}, plugin=actual),
            {"engine": {"state": "unpublished"}, "plugin": None})


def trusted_history(repo: Path, prior: dict, candidate: str, previous: str | None, plugin_previous: str | None,
                    *, approvals: Path | None = None, first_engine: str | None = None):
    if first_engine is not None:
        supply_history.require(previous is None and plugin_previous != candidate,
                               "미발행 엔진에 직전 커밋 지정 또는 후보 자기 참조 금지")
        expected, history = first_baseline(repo, plugin_previous, approvals, first_engine)
        supply_history.require(prior == expected, "최초 엔진 또는 직전 플러그인 기록 불일치")
        return history
    refs = (previous, plugin_previous if plugin_previous is not None else previous)
    for unit, ref in zip(UNITS, refs):
        if not ref or not re.fullmatch("[0-9a-f]{40}", ref) or ref == candidate or ref != _unit(prior, unit)["commit"]:
            raise ManifestInvalid(f"{BASELINE}: {unit} 직전 배포 커밋과 기록 불일치 또는 자기 참조")
    expected, rows = _supplied(repo, *refs, approvals)
    if any(prior[k] != expected[k] for k in ("repository", "edition")):
        raise ManifestInvalid(f"{BASELINE}: 직전 배포판 불일치")
    for unit in UNITS:
        if _unit(prior, unit) != _unit(expected, unit):
            kind = "구형" if rows[unit] is None else "v2"
            raise ManifestInvalid(f"{BASELINE}: {unit} {kind} 기록 불일치")
    return rows


def verify(root: Path, files: dict | None = None, *, history=None, channel="both") -> None:
    if channel not in (*UNITS, "both"):
        raise ManifestInvalid("배포 채널 오류")
    if not (root / "src/autodocs/__init__.py").is_file():
        raise ManifestInvalid("src/autodocs/__init__.py: 엔진 버전 조회 모듈 누락")
    locked = _toml(root / "uv.lock").get("package", [])
    if [row.get("version") for row in locked if row.get("name") == "autodocs"] != [engine_version(root)]:
        raise ManifestInvalid("uv.lock: autodocs와 pyproject.toml 버전 불일치")
    prior = receipt(root)
    if files is None:
        files = release_files.inventory(root)
    current = snapshot(root, "", files)
    failures = []
    for unit in UNITS if channel == "both" else (channel,):
        if unit == "engine" and prior[unit] == {"state": "unpublished"}:
            # Standalone package builds check structure. Promotion still requires the external ledger.
            supply_history.require(history is None or history.get(unit) == prior[unit],
                                   "엔진 미발행 근거 불일치")
            continue
        old, new = _unit(prior, unit), current[unit]
        version = old["version"]
        if tuple(map(int, new["version"].split("."))) < tuple(map(int, version.split("."))):
            failures.append(f"{unit}: 직전 {version}보다 낮은 버전")
        elif version == new["version"]:
            prev = history[unit] if history is not None else None
            if prev is not None:
                detail = _difference(prev, projection(root, files, unit))
                if detail:
                    failures.append(f"{unit}: {version} 변경 — {detail}")
            elif old["format"] != "v2":
                failures.append(f"{unit}: 구형 기록 검증 후 v2로 재구성하거나 버전을 올리세요")
            elif old["sha256"] != new["sha256"]:
                failures.append(f"{unit}: 직전 {version} 이후 설치 내용 변경")
    if failures:
        raise ManifestInvalid(" / ".join(failures) + " — 버전 갱신 필요")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("ref", help="실제로 배포한 태그 또는 커밋")
    parser.add_argument("--plugin-ref", help="플러그인의 직전 공급 커밋이 다른 경우 지정")
    parser.add_argument("--supply-approvals", type=Path, help="후보 밖에서 관리하는 공급 이력 SQLite 파일 또는 오프라인 승인 디렉터리")
    args = parser.parse_args()
    try:
        prior = historical(args.repository, args.ref, args.plugin_ref, approvals=args.supply_approvals)
    except (ManifestInvalid, OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"FAIL {exc}\n")
    print(json.dumps(prior, ensure_ascii=False, indent=2))
