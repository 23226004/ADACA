import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def release_root(tmp_path):
    return copy_release(tmp_path)


def copy_release(tmp_path):
    root = tmp_path / "copy"
    for folder in (".standard", "standard", "docs/guides", "adapters", "skills", "commands", "bin",
                   "hooks", ".claude-plugin", "tools", "src"):
        shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("pyproject.toml", "README.md", "install.sh", "install.ps1", "uv.lock", "hatch_build.py"):
        shutil.copy2(ROOT / name, root / name)
    return root


@pytest.fixture
def pin_supply(tmp_path):
    """Model a previously delivered release outside the candidate checkout."""
    import hashlib
    import json

    from tools import artifact_versions as av, release_files as rf

    folder = tmp_path / "approvals"
    (folder / "records").mkdir(parents=True)

    def pin(root, ref, *, channel="both", original=None):
        files = rf.inventory(root)
        snapshot = av.snapshot(root, ref, files)
        identity = {k: snapshot[k] for k in ("repository", "edition")}
        tree = av._git(root, "rev-parse", ref + "^{tree}").decode().strip()
        record = dict(identity, commit=ref, tree=tree, channel=channel, files=files,
                      engine=snapshot["engine"]["version"], plugin=snapshot["plugin"]["version"],
                      fingerprints=snapshot)
        fmt = "release.json"
        if channel == "plugin":
            fmt = "plugin-release.json"
            record.pop("engine")
            record["fingerprints"] = dict(identity, plugin=snapshot["plugin"])
            record["fields"] = av.projection(root, files, "plugin")[1]
        data = original.read_bytes() if original else json.dumps(record, sort_keys=True).encode()
        digest = hashlib.sha256(data).hexdigest()
        (folder / "records" / (digest + ".json")).write_bytes(data)
        for unit in av.UNITS if channel == "both" else (channel,):
            row = snapshot[unit]
            approval = dict(identity, unit=unit, commit=ref, tree=tree, version=row["version"],
                            state="delivered", record_format=fmt, record_sha256=digest,
                            fields=av.projection(root, files, unit)[1],
                            fingerprint={k: row[k] for k in ("format", "sha256")})
            (folder / (unit + ".json")).write_text(json.dumps(approval), encoding="utf-8")
        return folder

    return pin
