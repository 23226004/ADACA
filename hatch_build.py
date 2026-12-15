"""소스 배포본과 휠을 만들기 전에 표준을 검증하고 휠에만 가이드 색인을 넣는다."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class GuideIndex(BuildHookInterface):
    def initialize(self, version, build_data):
        if version == "editable":
            return
        root = Path(self.root)
        sys.path[:0] = [str(root), str(root / "src")]
        try:
            from tools import release_files
            from tools.artifact_versions import engine_version
            from tools.verify_release import require, verify

            index = verify(root)
            require(self.metadata.version == engine_version(root), "빌드 메타데이터와 project.version 불일치")
            files = release_files.source_files(root)
            if self.target_name == "wheel":
                files = release_files.wheel_files(files)
            # Replace implicit VCS/readme additions as well as directory globs.
            build_data["force_include"] = {str(path): name for name, path in files.items()}
        finally:
            del sys.path[:2]
        if self.target_name != "wheel":
            return
        self.temp = TemporaryDirectory()
        path = Path(self.temp.name) / "guide-index.json"
        path.write_bytes(release_files.index_bytes(index))
        build_data["force_include"][str(path)] = "autodocs/guide-index.json"

    def finalize(self, version, build_data, artifact_path):
        if self.target_name == "wheel" and version != "editable":
            self.temp.cleanup()
