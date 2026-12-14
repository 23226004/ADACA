"""휠에 들어갈 가이드 색인을 만들기 전에 선언과 설치 자료를 대조한다."""
import json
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
            from tools.verify_release import verify

            index = verify(root)
        finally:
            del sys.path[:2]
        self.temp = TemporaryDirectory()
        path = Path(self.temp.name) / "guide-index.json"
        path.write_text(json.dumps(index, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        build_data["force_include"][str(path)] = "autodocs/guide-index.json"

    def finalize(self, version, build_data, artifact_path):
        if version != "editable":
            self.temp.cleanup()
