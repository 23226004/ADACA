"""Change only the version fields in disposable release fixtures."""
import json

import tomlkit

from tools import artifact_versions as av


def next_patch(version: str) -> str:
    major, minor, patch = map(int, version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def set_engine(root, target):
    project_path = root / "pyproject.toml"
    lock_path = root / "uv.lock"
    current = av.engine_version(root)
    assert current != target, "engine fixture would not change"
    project = tomlkit.parse(project_path.read_text(encoding="utf-8"))
    lock = tomlkit.parse(lock_path.read_text(encoding="utf-8"))
    package, = [p for p in lock["package"] if p["name"] == "autodocs"]
    assert package["version"] == current, "stale autodocs lock entry"
    project["project"]["version"] = package["version"] = target
    project_path.write_text(tomlkit.dumps(project), encoding="utf-8")
    lock_path.write_text(tomlkit.dumps(lock), encoding="utf-8")
    assert av.engine_version(root) == target
    packages = av._toml(lock_path)["package"]
    assert [p["version"] for p in packages if p["name"] == "autodocs"] == [target]


def set_plugin(root, target):
    path = root / av.PLUGIN
    assert av.plugin_version(root) != target, "plugin fixture would not change"
    data = json.loads(path.read_bytes())
    data["version"] = target
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert av.plugin_version(root) == target
