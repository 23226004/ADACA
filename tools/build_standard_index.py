"""배포 준비용. 명시한 이전 표준 묶음만 검증하고 로컬 버전 색인을 출력한다."""
from __future__ import annotations

import argparse
from pathlib import Path

from autodocs.features.release import validate_bundle
from autodocs.foundation import AutodocsError, norm_rel
from autodocs.platform import standard, versions, yaml_io


def build(root: Path, archives: list[str]) -> dict:
    default = standard.load_manifest(root)
    validate_bundle(default)
    entries = []
    for rel in sorted(archives):
        ref, _ = validate_bundle(versions.load_archive(default, rel))
        entries.append({"edition": ref.edition, "version": ref.version, "path": norm_rel(rel), "digest": ref.digest})
    versions.verify_support(default, versions.index_entries(default, entries))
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
