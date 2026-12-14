"""배포 준비용. 명시한 이전 표준 묶음만 검증하고 로컬 버전 색인을 출력한다."""
from __future__ import annotations

import argparse
from pathlib import Path

from autodocs.features import checks
from autodocs.foundation import AutodocsError, ManifestInvalid, norm_rel, safe_path
from autodocs.platform import standard, versions, yaml_io


def build(root: Path, archives: list[str]) -> dict:
    default = standard.load_manifest(root)
    checks.bind(default)
    seen = {versions.identity(default["standard"])}
    entries = []
    for rel in sorted(archives):
        model = standard.load_manifest(safe_path(root, rel))
        checks.bind(model)
        ref = versions.fingerprint(model)
        key = ref.edition, ref.version
        if key in seen:
            raise ManifestInvalid(f"배포판과 버전 중복: {key}")
        if versions.marker_path(model) != versions.marker_path(default):
            raise ManifestInvalid(f"{rel}의 compliance.marker.path가 기본판과 다릅니다")
        seen.add(key)
        entries.append({"edition": ref.edition, "version": ref.version, "path": norm_rel(rel), "digest": ref.digest})
    return {"versions": entries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standard", type=Path, default=Path("standard"))
    parser.add_argument("archives", nargs="+", help="표준 루트 기준의 이전 표준 디렉터리")
    args = parser.parse_args()
    try:
        print(yaml_io.dumps(build(args.standard, args.archives)), end="")
    except (AutodocsError, OSError, UnicodeError) as exc:
        parser.error(str(exc))
