"""L1 — 파일 시스템 접근. 프로젝트 트리를 정확히 한 번 걷고, 쓰기는 반드시 foundation.safe_path 를 거친다.

심링크 정책: root 안을 가리키는 링크는 "이미 있음" 으로 취급해 건너뛴다. root 밖은 PathEscape."""
from __future__ import annotations

import os
import stat
from pathlib import Path

from autodocs.foundation import AutodocsError, ManifestInvalid, Snapshot, safe_path

def require_dir(path: Path, what: str = "경로") -> Path:
    if not path.is_dir():
        raise AutodocsError(f"{what}가 디렉터리가 아니거나 존재하지 않습니다: {path}")
    return path.resolve()


def scan(root: Path, policy: dict) -> Snapshot:
    """os.walk 한 번으로 Snapshot 생성. policy = manifest["scan"] (skip_dirs, source_ext). 심링크는 따라가지 않는다."""
    skip_dirs = set(policy["skip_dirs"])
    source_ext = set(policy["source_ext"])
    root = require_dir(root, "프로젝트 루트")
    files: set[str] = set()
    dirs: set[str] = set()
    errors: list[str] = []

    def on_error(e: OSError) -> None:   # 읽을 수 없는 디렉터리를 조용히 건너뛰지 않는다
        errors.append(Path(e.filename).relative_to(root).as_posix() if e.filename else str(e))

    for cur, subdirs, names in os.walk(root, followlinks=False, onerror=on_error):
        subdirs[:] = [d for d in subdirs if d not in skip_dirs]
        rel_dir = Path(cur).relative_to(root).as_posix()
        if rel_dir != ".":
            dirs.add(rel_dir)
        for n in names:
            mode = os.lstat(os.path.join(cur, n)).st_mode
            if stat.S_ISREG(mode) or stat.S_ISLNK(mode):   # FIFO·소켓·디바이스는 파일로 치지 않는다 (read 가 블록됨)
                files.add(n if rel_dir == "." else f"{rel_dir}/{n}")
    source = frozenset(f for f in files if Path(f).suffix in source_ext)
    return Snapshot(root=root, files=frozenset(files), dirs=frozenset(dirs), source_files=source, errors=tuple(errors))


def _case_clash(path: Path) -> str | None:
    """대소문자 무시 FS(macOS/Windows) 대비: 이름만 다른 형제가 있으면 그 이름. (Readme.md vs README.md)"""
    if not path.parent.is_dir():
        return None
    names = os.listdir(path.parent)
    if path.name in names:
        return None
    low = path.name.lower()
    return next((n for n in names if n.lower() == low), None)


def write_text(root: Path, rel: str, content: str) -> bool:
    """root/rel 에 파일 생성. 이미 있으면(심링크 포함) 건드리지 않고 False. 그 자리에 디렉터리가 있으면 오류."""
    path = safe_path(root, rel)
    if path.is_dir() and not path.is_symlink():
        raise AutodocsError(f"파일 자리에 디렉터리가 있습니다: {rel}")
    if path.exists() or path.is_symlink():   # dangling 이라도 root 안 링크면 건드리지 않는다
        return False
    if (clash := _case_clash(path)):
        raise AutodocsError(f"대소문자만 다른 파일이 이미 있습니다: {clash} (표준 이름: {path.name})")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", encoding="utf-8") as f:   # 'x': 경쟁 상태에서도 덮어쓰지 않음
        f.write(content)
    return True


def ensure_dir(root: Path, rel: str, keep_file: str | None = None) -> bool:
    path = safe_path(root, rel)
    if path.is_dir() or path.is_symlink():
        return False
    if path.exists():
        raise AutodocsError(f"디렉터리 자리에 파일이 있습니다: {rel}")
    if (clash := _case_clash(path)):
        raise AutodocsError(f"대소문자만 다른 디렉터리가 이미 있습니다: {clash} (표준 이름: {path.name})")
    path.mkdir(parents=True, exist_ok=True)
    if keep_file:
        (path / keep_file).touch()
    return True


def preflight(root: Path, targets: list[tuple[str, str]]) -> None:
    """쓰기 전에 모든 (rel, kind) 를 먼저 검증한다. kind 는 'file' | 'dir'.
    경로 탈출이나 종류 불일치(파일 자리에 디렉터리 등)가 하나라도 있으면 아무것도 쓰지 않는다 (원자성)."""
    planned = {}
    for rel, kind in targets:
        p = safe_path(root, rel)
        # 상위 경로도 디렉터리로 예약한다. 새 파일끼리의 충돌은 디스크 검사만으로 알 수 없다.
        for part in p.relative_to(root).parents:
            if part != Path("."):
                _reserve(planned, part.as_posix(), "dir")
                parent = root / part
                if parent.exists() and not parent.is_dir():
                    raise AutodocsError(f"출력 상위 경로가 디렉터리가 아닙니다: {part}")
                if clash := _case_clash(parent):
                    raise AutodocsError(f"대소문자만 다른 상위 경로가 있습니다: {clash} (표준 이름: {part})")
        _reserve(planned, p.relative_to(root).as_posix(), kind)
        # 대소문자를 구분하지 않는 파일시스템에서는 다른 철자여도 exists()가 참이다.
        if clash := _case_clash(p):
            raise AutodocsError(f"대소문자만 다른 항목이 이미 있습니다: {clash} (표준 이름: {p.name})")
        if p.is_symlink():
            continue
        if kind == "dir" and p.exists() and not p.is_dir():
            raise AutodocsError(f"디렉터리 자리에 파일이 있습니다: {rel}")
        if kind == "file" and p.is_dir():
            raise AutodocsError(f"파일 자리에 디렉터리가 있습니다: {rel}")


def _reserve(planned: dict, rel: str, kind: str) -> None:
    previous = planned.get(rel.casefold())
    if previous and (previous != (rel, kind) or kind == "file"):
        raise ManifestInvalid(f"출력 경로 충돌: {previous[0]} ({previous[1]}) / {rel} ({kind})")
    planned[rel.casefold()] = (rel, kind)
