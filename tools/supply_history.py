"""ADR-005: read immutable delivery evidence. Never select historical files here."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from autodocs.foundation import ManifestInvalid
from tools import release_files as rf


def require(condition, message: str) -> None:
    if not condition:
        raise ManifestInvalid(f"공급 승인: {message}")


def parse(raw: bytes, where: str) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"{where}: {key} 중복")
            result[key] = value
        return result

    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise ManifestInvalid(f"{where}: JSON 오류") from exc
    require(isinstance(obj, dict), f"{where}: 객체 필요")
    return obj


def load_approval(folder: Path, repo: Path, unit: str, commit: str) -> tuple[dict, Path]:
    """The operator supplies a read-only export outside the candidate repository."""
    require(not folder.is_symlink() and not folder.resolve().is_relative_to(repo.resolve()),
            "저장소 외부 승인 디렉터리 필요")
    path = rf.regular(folder, unit + ".json")
    row = parse(path.read_bytes(), path.name)
    require(row.get("unit") == unit and row.get("state") == "delivered", f"{unit} 공급 확인 필요")
    require(row.get("commit") == commit, f"{unit} 직전 승인 커밋 불일치")
    fmt = row.get("record_format")
    require(fmt == "release.json" or (unit == "plugin" and fmt == "plugin-release.json"),
            f"{unit} 기록 형식 오류")
    digest = row.get("record_sha256")
    require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "기록 SHA-256 필요")
    return row, rf.regular(folder, f"records/{digest}.json")


def read_record(path: Path, digest: str, commit: str, tree: str) -> dict:
    require(not path.is_symlink() and path.is_file(), "원본 기록 파일 필요")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "원본 기록 SHA-256 불일치")
    record = parse(raw, path.name)
    require(record.get("commit") == commit and record.get("tree") == tree, "원본 커밋·트리 불일치")
    require(record.get("channel") in ("engine", "plugin", "both"), "공급 채널 오류")
    files = record.get("files")
    require(isinstance(files, dict), "파일 목록 필요")
    seen = set()
    for name, row in files.items():
        key = rf.canonical(name).casefold()
        require(key not in seen, f"경로 충돌: {name}")
        seen.add(key)
        require(isinstance(row, dict) and set(row) == {"role", "mode", "sha256"}, f"파일 행 오류: {name}")
        role = row["role"]
        require(role in ("both", "engine", "receipt") and (role == "receipt") == (name == rf.BASELINE),
                f"역할 오류: {name}")
        require(row["mode"] in ("100644", "100755") and (role != "receipt" or row["mode"] == "100644"),
                f"모드 오류: {name}")
        require(isinstance(row["sha256"], str) and re.fullmatch("[0-9a-f]{64}", row["sha256"]),
                f"해시 오류: {name}")
    for name, role in ((rf.BASELINE, "receipt"), ("pyproject.toml", "engine"),
                       (".claude-plugin/marketplace.json", "engine"), (".claude-plugin/plugin.json", "both")):
        require(name in files and files[name]["role"] == role, f"필수 경로 또는 역할 오류: {name}")
    return record


def match_approval(row: dict, record: dict, unit: str, fields: dict) -> None:
    plugin_only = record["channel"] == "plugin"
    require(record["channel"] in ("both", unit), f"{unit} 미공급 채널")
    require(plugin_only == (row["record_format"] == "plugin-release.json"), "채널별 기록 형식 불일치")
    for key in ("repository", "edition", "commit", "tree"):
        require(row.get(key) == record[key], f"{unit} {key} 불일치")
    actual = record["fingerprints"][unit]
    require(row.get("version") == actual["version"] and row.get("fields") == fields,
            f"{unit} 승인 버전·설정 불일치")
    require(row.get("fingerprint") == {k: actual[k] for k in ("format", "sha256")},
            f"{unit} 승인 지문 불일치")
