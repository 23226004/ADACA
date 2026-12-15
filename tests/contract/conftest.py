import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def release_root(tmp_path):
    root = tmp_path / "copy"
    for folder in (".standard", "standard", "docs/guides", "adapters", "skills", "commands", "bin", "hooks", ".claude-plugin"):
        shutil.copytree(ROOT / folder, root / folder)
    for name in ("pyproject.toml", "README.md", "install.sh", "install.ps1"):
        shutil.copy2(ROOT / name, root / name)
    return root
