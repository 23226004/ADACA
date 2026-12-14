"""L1 — YAML 읽기/쓰기. PyYAML 의존은 이 모듈에만 둔다. 파싱 오류는 AutodocsError 로 바꾼다."""
from __future__ import annotations

from pathlib import Path

import yaml
from yaml.constructor import ConstructorError

from autodocs.foundation import AutodocsError


class _ManifestLoader(yaml.SafeLoader):
    """표준의 중복 키가 앞선 규칙을 조용히 덮어쓰지 않게 한다."""

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = {}
            for key_node, _ in node.value:
                # YAML 병합 키는 SafeLoader가 매핑을 펼칠 때 처리한다.
                if key_node.tag == "tag:yaml.org,2002:merge":
                    key = "<<"
                else:
                    key = self.construct_object(key_node, deep=deep)
                try:
                    if key in seen:
                        raise ConstructorError("manifest 키 중복", seen[key],
                                               f"{key!r} 키는 한 번만 선언하세요", key_node.start_mark)
                    seen[key] = key_node.start_mark
                except TypeError as exc:
                    raise ConstructorError(None, None, "잘못된 매핑 키", key_node.start_mark) from exc
        return super().construct_mapping(node, deep=deep)


def load(path: Path, *, manifest: bool = False, capture: dict[Path, bytes] | None = None) -> dict:
    raw = path.read_bytes()
    if capture is not None:
        capture[path] = raw
    return loads(raw.decode("utf-8"), where=str(path), manifest=manifest)


def loads(text: str, *, where: str = "<text>", manifest: bool = False) -> dict:
    try:
        data = yaml.load(text, Loader=_ManifestLoader if manifest else yaml.SafeLoader)
    except yaml.YAMLError as e:
        raise AutodocsError(f"YAML 파싱 실패: {where} — {e}") from e
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise AutodocsError(f"YAML 최상위가 매핑이 아닙니다: {where}")
    return data


def dumps(data: dict) -> str:
    return yaml.safe_dump(dict(data), allow_unicode=True, sort_keys=False)


def dump(data: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(data), encoding="utf-8")
