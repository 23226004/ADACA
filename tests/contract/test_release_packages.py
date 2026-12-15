"""ADR-003 — inspect finished packages separately from the builder's input."""
from __future__ import annotations

import copy
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path
from zipfile import ZipFile

import pytest
import yaml

from autodocs.foundation import ManifestInvalid
from tools import verify_release as release


def build(root, target, out):
    subprocess.run([sys.executable, "-m", "hatchling", "build", "-t", target, "-d", str(out)],
                   cwd=root, check=True)
    artifact, = out.iterdir()
    return artifact


@pytest.fixture(scope="module")
def packages(tmp_path_factory):
    from .conftest import copy_release
    tmp = tmp_path_factory.mktemp("packages")
    root = copy_release(tmp)
    return root, build(root, "sdist", tmp / "src"), build(root, "wheel", tmp / "binary")


def test_ordinary_build_excludes_untracked_files(release_root, tmp_path):
    for rel in ("docs/tasks/private.md", "ref/private.md", "src/autodocs/private.py",
                "standard/templates/private.md", "hooks/private.py"):
        path = release_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# private\n", encoding="utf-8")
    src = build(release_root, "sdist", tmp_path / "src")
    wheel = build(release_root, "wheel", tmp_path / "binary")
    with tarfile.open(src) as archive, ZipFile(wheel) as z:
        assert not any("private." in f for f in archive.getnames() + z.namelist())
        assert not any("/ref/" in f or "/docs/tasks/" in f for f in archive.getnames())
    release.verify_sdist(release_root, src)
    release.verify_wheel(release_root, wheel, release.verify(release_root))


def test_clean_archives(packages):
    root, src, wheel = packages
    release.verify_sdist(root, src)
    release.verify_wheel(root, wheel, release.verify(root))


def test_editable_exposes_src_without_relying_on_pytest_pythonpath(release_root, tmp_path):
    dest = tmp_path / "editable"
    dest.mkdir()
    subprocess.run([sys.executable, "-I", "-c",
                    "import sys, hatchling.build; hatchling.build.build_editable(sys.argv[1])", dest],
                   cwd=release_root, check=True)
    wheel, = dest.glob("*.whl")
    with ZipFile(wheel) as archive:
        paths = [Path(line).resolve() for name in archive.namelist() if name.endswith(".pth")
                 for line in archive.read(name).decode().splitlines()]
    assert paths == [(release_root / "src").resolve()]


@pytest.mark.parametrize("combined", [False, True])
def test_cli_rejects_other_edition_at_same_version(packages, tmp_path, combined):
    root, src, wheel = packages
    dest = tmp_path / src.name
    with tarfile.open(src) as original, tarfile.open(dest, "w:gz") as result:
        for member in original:
            data = original.extractfile(member).read()
            if member.name.split("/", 1)[1] == "standard/manifest.yaml":
                edition = yaml.safe_load(data)["standard"]["edition"]
                data = data.replace(edition.encode(), b"other-edition", 1)
                member.size = len(data)
            result.addfile(member, io.BytesIO(data))
    args = [sys.executable, "-m", "tools.verify_release", root, "--sdist", dest]
    if combined:
        args.extend(["--wheel", wheel])
    run = subprocess.run(args, cwd=Path(__file__).resolve().parents[2],
                         env={**os.environ, "PYTHONPATH": "src"}, capture_output=True, text=True)
    assert run.returncode == 1 and "FAIL" in run.stdout and "PASS" not in run.stdout
    assert "standard/manifest.yaml" in run.stdout and edition in run.stdout
    assert "other-edition" not in run.stdout + run.stderr


@pytest.mark.parametrize("case", [
    "edition", "template", "engine", "marker", "guide", "adapter", "lock", "mode",
    "missing", "duplicate", "extra", "metadata", "parent", "absolute", "backslash",
    "symlink", "hardlink", "fifo", "wrong-root", "case-collision",
])
def test_reject_altered_sdist(packages, tmp_path, case):
    root, src, _ = packages
    target = {
        "edition": "standard/manifest.yaml", "template": "standard/templates/README.md",
        "engine": "src/autodocs/cli.py", "marker": ".standard/project.yaml",
        "guide": "docs/guides/engineering-workflow.en.md", "adapter": ".claude-plugin/plugin.json",
        "lock": "uv.lock", "mode": "bin/py.sh", "metadata": "PKG-INFO",
    }.get(case, "README.md")
    dest = tmp_path / src.name
    changed = False
    with tarfile.open(src) as original, tarfile.open(dest, "w:gz") as result:
        for member in original:
            data = original.extractfile(member).read()
            prefix, rel = member.name.split("/", 1)
            if rel == target:
                changed = True
                if case == "missing":
                    continue
                if case in ("duplicate", "extra", "case-collision"):
                    result.addfile(copy.copy(member), io.BytesIO(data))
                    if case != "duplicate":
                        member.name = prefix + ("/extra" if case == "extra" else "/readme.md")
                elif case in ("symlink", "hardlink", "fifo"):
                    member.type = {"symlink": tarfile.SYMTYPE, "hardlink": tarfile.LNKTYPE,
                                   "fifo": tarfile.FIFOTYPE}[case]
                    member.linkname = prefix + "/pyproject.toml"
                    data = b""
                elif case in ("absolute", "parent", "backslash", "wrong-root"):
                    member.name = {"absolute": "/README.md", "parent": prefix + "/../README.md",
                                   "backslash": prefix + "\\README.md", "wrong-root": "wrong/README.md"}[case]
                elif case == "mode":
                    member.mode ^= 0o111
                else:
                    data += b"\n"
                member.size = len(data)
            result.addfile(member, io.BytesIO(data))
    assert changed
    with pytest.raises(ManifestInvalid):
        release.verify_sdist(root, dest)


@pytest.mark.parametrize("case", ["extra", "missing", "duplicate", "link", "entry_points.txt",
                                  "WHEEL", "METADATA", "RECORD", "guide-index.json", "cli.py"])
def test_reject_altered_wheel(packages, tmp_path, case):
    root, _, wheel = packages
    dest = tmp_path / wheel.name
    with ZipFile(wheel) as original, ZipFile(dest, "w") as result:
        for info in original.infolist():
            data = original.read(info)
            if info.filename == "autodocs/cli.py":
                if case == "missing":
                    continue
                if case == "extra":
                    result.writestr("autodocs/private.py", b"")
                if case == "duplicate":
                    result.writestr(copy.copy(info), data)
                if case == "link":
                    info.external_attr = 0o120777 << 16
            if info.filename.endswith("/" + case):
                data += b"\n"
            if case == "duplicate" and info.filename == "autodocs/cli.py":
                with pytest.warns(UserWarning, match="Duplicate"):
                    result.writestr(info, data)
            else:
                result.writestr(info, data)
    with pytest.raises(ManifestInvalid):
        release.verify_wheel(root, dest, release.verify(root))
