"""ADR-002 — 이전 설치와 비교하고 같은 버전의 다른 배포물을 거부한다."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

import autodocs
from autodocs.foundation import ManifestInvalid
from tools import artifact_versions as artifacts
from tools import prepare_edition, verify_release

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ".claude-plugin/plugin.json"
MARKET = ".claude-plugin/marketplace.json"


def put(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def pin_current(root):
    put(root / artifacts.BASELINE, artifacts.snapshot(root, "a" * 40))


def change_plugin(root, version):
    path = root / PLUGIN
    data = json.loads(path.read_text(encoding="utf-8"))
    if version is None:
        del data["version"]
    else:
        data["version"] = version
    put(path, data)


def test_version_authorities():
    assert artifacts.engine_version(ROOT) == autodocs.__version__
    assert artifacts.plugin_version(ROOT)
    assert "version" not in json.loads((ROOT / MARKET).read_text(encoding="utf-8"))["plugins"][0]


@pytest.mark.parametrize("invalid", [None, "", "  ", True, "01.2.0", "0.2", "v0.2.0"])
def test_missing_or_invalid_plugin_version(release_root, invalid):
    change_plugin(release_root, invalid)
    with pytest.raises(ManifestInvalid, match="plugin.json"):
        verify_release.verify(release_root)


def test_even_matching_marketplace_duplicate_is_invalid(release_root):
    path = release_root / MARKET
    data = json.loads(path.read_text(encoding="utf-8"))
    data["plugins"][0]["version"] = json.loads((release_root / PLUGIN).read_text())["version"]
    put(path, data)
    with pytest.raises(ManifestInvalid, match="marketplace.json"):
        verify_release.verify(release_root)


def test_stale_lock(release_root):
    path = release_root / "uv.lock"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('name = "autodocs"', 'name = "foreign"', 1), encoding="utf-8")
    with pytest.raises(ManifestInvalid, match="uv.lock"):
        verify_release.verify(release_root)


def test_duplicate_plugin_version_key(release_root):
    path = release_root / PLUGIN
    original = path.read_text(encoding="utf-8")
    path.write_text(original.replace("{", '{"version": "0.1.0",', 1), encoding="utf-8")
    with pytest.raises(ManifestInvalid, match="plugin.json: version 중복"):
        verify_release.verify(release_root)


def test_wheel_with_stale_metadata_or_name(release_root, tmp_path):
    version = artifacts.engine_version(release_root)
    wheel = tmp_path / f"autodocs-{version}-py3-none-any.whl"
    with ZipFile(wheel, "w") as output:
        output.writestr(f"autodocs-{version}.dist-info/METADATA", "Name: autodocs\nVersion: 0.0.0\n")
    with pytest.raises(ManifestInvalid, match="METADATA"):
        verify_release.verify_wheel(release_root, wheel, {})
    with pytest.raises(ManifestInvalid, match="파일명"):
        verify_release.verify_wheel(release_root, tmp_path / "old.whl", {})
    with pytest.raises(ManifestInvalid, match="파일명"):
        verify_release.verify_sdist(release_root, tmp_path / "old.tar.gz")


def test_migrate_market_once_then_preserve_independent_plugin(release_root, tmp_path):
    out = tmp_path / "candidate"
    shutil.copytree(release_root, out)
    path = out / MARKET
    market = json.loads(path.read_text(encoding="utf-8"))
    market["plugins"][0]["repository"] = "https://example.invalid/edition"
    market["plugins"][0]["version"] = "0.1.0"
    put(path, market)
    change_plugin(out, "0.1.0")
    prepare_edition.prepare_installation(ROOT, release_root, out, None, None)
    assert artifacts.plugin_version(out) == artifacts.plugin_version(ROOT)
    del market["plugins"][0]["version"]
    assert json.loads(path.read_text(encoding="utf-8")) == market
    prepare_edition.prepare_installation(ROOT, release_root, out, None, "0.3.1")
    prepare_edition.prepare_installation(ROOT, release_root, out, None, None)
    assert artifacts.plugin_version(out) == "0.3.1"
    assert (out / "README.md").read_text(encoding="utf-8").count("<!-- artifact-upgrade -->") == 1


@pytest.mark.parametrize("file,unit", [
    ("src/autodocs/cli.py", "engine"), ("hooks/stop.py", "plugin"),
    ("bin/py.sh", "plugin"), ("commands/std-init.md", "plugin"),
    ("skills/standard-workflow/SKILL.md", "plugin"),
    ("standard/templates/README.md", "engine"), ("docs/guides/engineering-workflow.md", "engine"),
    ("tools/release_files.py", "engine"), ("tools/package_checks.py", "engine"),
])
def test_reuse_or_replay(release_root, file, unit):
    pin_current(release_root)
    artifacts.verify(release_root)
    with (release_root / file).open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(ManifestInvalid, match=unit):
        artifacts.verify(release_root)


def test_hook_only_bump_and_numeric_order(release_root):
    change_plugin(release_root, "0.9.0")
    pin_current(release_root)
    change_plugin(release_root, "0.10.0")
    verify_release.verify(release_root, channel="plugin")
    # Reissuing the sdist with a new plugin manifest requires an engine bump too.
    with pytest.raises(ManifestInvalid, match="engine"):
        verify_release.verify(release_root)
    change_plugin(release_root, "0.8.0")
    with pytest.raises(ManifestInvalid, match="plugin"):
        artifacts.verify(release_root)


def test_foreign_or_missing_history(release_root):
    path = release_root / artifacts.BASELINE
    base = json.loads(path.read_text(encoding="utf-8"))
    put(path, dict(base, edition="foreign"))
    with pytest.raises(ManifestInvalid, match="edition"):
        verify_release.verify(release_root)
    path.unlink()
    with pytest.raises(ManifestInvalid, match="baseline"):
        verify_release.verify(release_root)


@pytest.mark.parametrize("kind", ["sdist", "wheel"])
def test_build_blocks_reused_plugin_version(release_root, kind, tmp_path):
    pin_current(release_root)
    with (release_root / "hooks/session_start.py").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    output = tmp_path / "dist"
    run = subprocess.run([sys.executable, "-m", "hatchling", "build", "-t", kind, "-d", str(output)],
                         cwd=release_root, capture_output=True, text=True)
    assert run.returncode != 0 and "plugin" in run.stderr
    assert not list(output.glob("*"))
