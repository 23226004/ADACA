"""Compare finished artifacts to approved files. Never extract unverified members."""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import stat
import tarfile
from importlib.metadata import version as installed_version
from pathlib import Path
from zipfile import ZipFile

from hatchling.builders.sdist import SdistBuilder
from hatchling.builders.wheel import WheelBuilder

from autodocs.foundation import ManifestInvalid
from tools import release_files
from tools.artifact_versions import engine_version


def _require(ok, message):
    if not ok:
        raise ManifestInvalid(message)


def _metadata(builder) -> bytes:
    # Independent of the supplied PKG-INFO / METADATA. Never import the archive's hook.
    return builder.config.core_metadata_constructor(builder.metadata, extra_dependencies=[]).encode("utf-8")


def _claim(name: str, seen: set[str]) -> None:
    key = release_files.canonical(name).casefold()
    _require(key not in seen, f"중복 또는 경로 충돌: {name}")
    seen.add(key)


def _mode(path: Path) -> int:
    return 0o755 if path.stat().st_mode & 0o111 else 0o644


def verify_sdist(root: Path, sdist: Path, *, files=None) -> dict[str, bytes]:
    """Return only validated regular-file bytes, suitable for a Git-free rebuild."""
    folder = f"autodocs-{engine_version(root)}"
    _require(sdist.name == folder + ".tar.gz", "소스 배포본 파일명과 project.version 불일치")
    expected = release_files.source_files(root, files)
    metadata = _metadata(SdistBuilder(str(root.resolve())))
    seen, contents = set(), {}
    with tarfile.open(sdist, "r:gz") as archive:
        for member in archive:
            _claim(member.name, seen)
            _require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and not member.issparse()
                     and not member.linkname, f"소스 배포본 일반 파일 아님: {member.name}")
            prefix, _, rel = member.name.partition("/")
            _require(prefix == folder, f"소스 배포본 루트 불일치: {member.name}")
            if rel == "PKG-INFO":
                data, mode = metadata, 0o644
            else:
                _require(rel in expected, f"소스 배포본 허용되지 않은 파일: {rel}")
                path = expected[rel]
                data, mode = path.read_bytes(), _mode(path)
            _require(member.mode == mode, f"소스 배포본 권한 불일치: {rel}")
            _require(member.size == len(data) and archive.extractfile(member).read() == data,
                     f"소스 배포본 내용 불일치: {rel}")
            contents[rel] = data
    missing = (expected.keys() | {"PKG-INFO"}) - contents.keys()
    _require(not missing, f"소스 배포본 누락: {sorted(missing)}")
    return contents


def _wheel_metadata(root: Path, index: dict, info: str) -> dict[str, bytes]:
    builder = WheelBuilder(str(root.resolve()))
    generator = installed_version("hatchling")
    return {
        "autodocs/guide-index.json": release_files.index_bytes(index),
        info + "METADATA": _metadata(builder),
        info + "entry_points.txt": builder.construct_entry_points_file().encode("utf-8"),
        info + "WHEEL": (f"Wheel-Version: 1.0\nGenerator: hatchling {generator}\n"
                         "Root-Is-Purelib: true\nTag: py3-none-any\n").encode("ascii"),
    }


def verify_wheel(root: Path, wheel: Path, index: dict, *, files=None,
                 legacy=False) -> dict[str, tuple[str, str]]:
    version = engine_version(root)
    _require(wheel.name == f"autodocs-{version}-py3-none-any.whl", "휠 파일명과 project.version 불일치")
    info = f"autodocs-{version}.dist-info/"
    record = info + "RECORD"
    extras = _wheel_metadata(root, index, info)
    if legacy:
        _require(version == "0.1.0" and files is not None and not index, "구형 휠 형식 오류")
        del extras["autodocs/guide-index.json"]
    payload = {}
    expected = release_files.wheel_files(release_files.source_files(root, files))
    rows = io.StringIO()
    writer = csv.writer(rows, lineterminator="\n")
    seen = set()
    with ZipFile(wheel) as archive:
        for member in archive.infolist():
            name = member.filename
            _claim(name, seen)
            mode = member.external_attr >> 16
            _require(name == member.orig_filename and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                     and not member.flag_bits & 1, f"휠 일반 파일 아님: {name}")
            _require(stat.S_IMODE(mode) == (_mode(expected[name]) if name in expected else 0o644),
                     f"휠 권한 불일치: {name}")
            if name == record:
                continue
            _require(name in expected or name in extras, f"휠 허용되지 않은 파일: {name}")
            data = expected[name].read_bytes() if name in expected else extras[name]
            _require(member.file_size == len(data) and archive.read(member) == data,
                     f"휠 원본 불일치: {name}")
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
            writer.writerow([name, "sha256=" + digest, len(data)])
            payload[name] = ("100755" if mode & 0o111 else "100644", hashlib.sha256(data).hexdigest())
        missing = (expected.keys() | extras.keys() | {record}) - set(archive.namelist())
        _require(not missing, f"휠 누락: {sorted(missing)}")
        writer.writerow([record, "", ""])
        data = rows.getvalue().encode("utf-8")
        _require(archive.getinfo(record).file_size == len(data) and archive.read(record) == data,
                 "휠 RECORD 불일치")
    return payload
