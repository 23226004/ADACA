"""Publish one validated local edition without replacing any existing name."""
from __future__ import annotations

import ctypes
import errno
import hashlib
import os
import stat
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Iterable

from autodocs.foundation import ManifestInvalid

PREFIX = ".autodocs-edition-"


def destination(path: Path, inputs: Iterable[Path]) -> Path:
    """Resolve parent aliases, never follow a link at the destination itself."""
    out = path.parent.resolve() / path.name
    if not path.name or path.name == ".." or any(p.startswith(PREFIX) for p in out.parts):
        raise ManifestInvalid(f"파생판 출력 경로 오류: {path}")
    # Case-insensitive volumes can give the same input directory multiple names.
    parents = [p for p in out.parents if p.exists()]
    for root in inputs:
        root = root.resolve()
        if (out.is_relative_to(root) or root.is_relative_to(out)
                or root.exists() and any(p.samefile(root) for p in parents)):
            raise ManifestInvalid("출력은 입력 저장소와 공급 이력 밖에 지정하세요")
    return out


def _rename_exclusive(stage: Path, out: Path) -> None:
    # A separate exists() check followed by POSIX rename can replace an empty directory.
    if sys.platform == "win32":
        os.rename(stage, out)  # Windows fails if the destination already exists.
        return
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(stage), os.fsencode(out)
    if sys.platform == "darwin" and hasattr(libc, "renamex_np"):
        rename = libc.renamex_np
        rename.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
        result = rename(src, dst, 0x00000004)  # RENAME_EXCL
    elif sys.platform == "linux" and hasattr(libc, "renameat2"):
        rename = libc.renameat2
        rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
        result = rename(-100, src, -100, dst, 1)  # AT_FDCWD, RENAME_NOREPLACE
    else:
        raise OSError(errno.ENOTSUP, "기존 경로를 보호하는 원자적 이름 변경을 지원하지 않습니다")
    if result != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(out))


def _tree(root: Path) -> dict:
    """Include the root, empty directories and non-package files such as tests."""
    rows = {}

    def visit(path: Path):
        before = path.lstat()
        key = path.relative_to(root)
        mode = before.st_mode
        if getattr(before, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ManifestInvalid(f"파생판 링크 경로: {path}")
        if stat.S_ISDIR(mode):
            rows[key] = (mode, None)
            for child in path.iterdir():
                visit(child)
        elif path != root and stat.S_ISREG(mode) and before.st_nlink == 1:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            rows[key] = (mode, digest.digest())
        else:
            raise ManifestInvalid(f"파생판 파일 형식 충돌: {path}")
        after = path.lstat()
        if (not os.path.samestat(before, after) or before.st_mode != after.st_mode
                or before.st_mtime_ns != after.st_mtime_ns):
            raise ManifestInvalid(f"대조 중 파생판 변경: {path}")

    visit(root)
    return rows


def publish(out: Path, build_and_validate: Callable[[Path], None], *,
            recheck: Callable[[], None] | None = None) -> str:
    """Give each run a private sibling. Never clean, repair or replace the final tree."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=PREFIX, dir=out.parent) as folder:
        stage = Path(folder) / "candidate"
        stage.mkdir()
        build_and_validate(stage)
        expected = _tree(stage)
        if recheck is not None:
            recheck()
        try:
            _rename_exclusive(stage, out)
        except OSError as exc:
            if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            actual = _tree(out)
            if recheck is not None:
                recheck()
            if expected != actual:
                raise ManifestInvalid(f"기존 파생판과 충돌합니다. 다른 출력 경로를 지정하세요: {out}") from exc
            return "reused"
        return "created"
