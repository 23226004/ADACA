"""S4-05 · only a complete, verified edition can acquire the destination name."""
from __future__ import annotations

import errno
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from autodocs.foundation import ManifestInvalid


def build(stage, data=b"valid"):
    (stage / "empty").mkdir()
    (stage / "file").write_bytes(data)


@pytest.fixture
def atomic():
    from tools import atomic_output
    return atomic_output


@pytest.mark.parametrize("point", ["mkdir", "copy", "validation", "cancel", "unsupported", "cross-device"])
def test_interruption_only_cleans_own_stage(atomic, tmp_path, monkeypatch, point):
    out = tmp_path / "edition"
    stale = tmp_path / (atomic.PREFIX + "abandoned")
    stale.mkdir()
    build(stale)
    stages = []

    def partial(stage):
        stages.append(stage)
        assert stage.parent.parent == tmp_path and not out.exists()
        if point == "mkdir":
            raise OSError("mkdir")
        (stage / "file").write_bytes(b"partial")
        if point == "copy":
            raise OSError("copy")
        if point == "cancel":
            raise KeyboardInterrupt
        if point == "validation":
            raise ManifestInvalid("invalid")

    def unavailable(*args):
        raise OSError(errno.EXDEV if point == "cross-device" else errno.ENOTSUP, point)

    with monkeypatch.context() as patch:
        patch.setattr(atomic, "_rename_exclusive", unavailable)
        error = {"validation": ManifestInvalid, "cancel": KeyboardInterrupt}.get(point, OSError)
        with pytest.raises(error):
            atomic.publish(out, partial)
    assert set(tmp_path.iterdir()) == {stale}
    assert atomic.publish(out, lambda stage: (stages.append(stage), build(stage))) == "created"
    assert stages[0] != stages[1] and not any(p.exists() for p in stages)
    assert (stale / "file").read_bytes() == (out / "file").read_bytes() == b"valid"


def test_lost_response_rechecks_without_replacing(atomic, tmp_path, monkeypatch):
    out = tmp_path / "edition"
    rename = atomic._rename_exclusive

    def lost(stage, dest):
        rename(stage, dest)
        raise OSError("lost response")

    with monkeypatch.context() as patch:
        patch.setattr(atomic, "_rename_exclusive", lost)
        with pytest.raises(OSError, match="lost response"):
            atomic.publish(out, build)
    before = [p.stat() for p in (out, out / "file")]
    assert atomic.publish(out, build) == "reused"
    assert all(os.path.samestat(st, p.stat()) for st, p in zip(before, [out, out / "file"]))
    assert set(tmp_path.iterdir()) == {out}


@pytest.mark.parametrize("change", ["empty", "other", "extra", "missing", "missing-dir", "mode",
                                    "root-mode", "link", "dangling", "hardlink", "fifo", "file"])
def test_conflicting_results_are_preserved(atomic, tmp_path, change):
    out = tmp_path / "edition"
    other = tmp_path / "other"
    other.write_bytes(b"valid")
    if change == "file":
        out.write_bytes(b"existing")
    elif change == "dangling":
        out.symlink_to(tmp_path / "missing")
    else:
        out.mkdir()
        if change != "empty":
            build(out)
        path = out / "file"
        if change == "other":
            path.write_bytes(b"other")
        elif change == "extra":
            (out / "extra").touch()
        elif change == "missing-dir":
            (out / "empty").rmdir()
        elif change in ("mode", "root-mode"):
            if os.name == "nt":
                pytest.skip("POSIX mode")
            target = path if change == "mode" else out
            target.chmod(target.stat().st_mode ^ 0o010)
        elif change in ("link", "fifo", "hardlink", "missing"):
            path.unlink()
            if change == "link":
                path.symlink_to(other)
            elif change == "hardlink":
                path.hardlink_to(other)
            elif change == "fifo":
                if not hasattr(os, "mkfifo"):
                    pytest.skip("POSIX fifo")
                os.mkfifo(path)

    def state():
        return {p: (p.lstat().st_ino, p.lstat().st_mode, p.lstat().st_mtime_ns,
                    p.read_bytes() if p.is_file() else None) for p in tmp_path.rglob("*")}

    before = state()
    with pytest.raises(ManifestInvalid):
        atomic.publish(out, build)
    assert state() == before


def test_empty_directory_created_at_rename_is_not_replaced(atomic, tmp_path, monkeypatch):
    out = tmp_path / "edition"
    rename = atomic._rename_exclusive

    def race(stage, dest):
        dest.mkdir()
        rename(stage, dest)

    monkeypatch.setattr(atomic, "_rename_exclusive", race)
    with pytest.raises(ManifestInvalid):
        atomic.publish(out, build)
    assert out.is_dir() and not list(out.iterdir())


@pytest.mark.parametrize("same", [True, False])
def test_two_writers_publish_once(atomic, tmp_path, same):
    out = tmp_path / "edition"
    barrier = threading.Barrier(2, timeout=10)

    def writer(data):
        def produce(stage):
            build(stage, data)
            assert not out.exists()
            barrier.wait()
        try:
            return atomic.publish(out, produce)
        except ManifestInvalid:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(writer, [b"one", b"one" if same else b"two"]))
    assert sorted(results) == sorted(["created", "reused" if same else "conflict"])
    assert set(tmp_path.iterdir()) == {out}
    assert (out / "file").read_bytes() in (b"one", b"two")


def test_reject_input_alias_and_abandoned_stage(atomic, tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    link = tmp_path / "alias"
    link.symlink_to(source, target_is_directory=True)
    for path in (source, tmp_path, link / "child", source / "out", tmp_path / (atomic.PREFIX + "old") / "out"):
        with pytest.raises(ManifestInvalid):
            atomic.destination(path, [source])
    assert not list(source.iterdir())
