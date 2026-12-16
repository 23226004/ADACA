"""ADR-006. Locate a reviewed value without serializing the surrounding file."""
from __future__ import annotations

import re
from pathlib import Path

from tools import artifact_versions as av, supply_history
from tools.edition_inputs import Goals
from tools.verify_release import readme_version, require

ENGINE_FILES = ("pyproject.toml", "uv.lock")
CONTEXT = "docs/context/project-context.md"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"


def _value(name: str, data: bytes) -> str:
    if name == av.PLUGIN:
        row = supply_history.parse(data, name)
    else:
        doc = av.tomllib.loads(data.decode())
        if name == "pyproject.toml":
            row = doc["project"]
            require(row["name"] == "autodocs", f"{name}: project.name 오류")
        else:
            own = [r for r in doc["package"] if r["name"] == "autodocs"]
            require(len(own) == 1 and own[0].get("source") == {"editable": "."},
                    f"{name}: 유일한 로컬 autodocs 항목 필요")
            row = own[0]
    return av._version(row.get("version"), name)


def replace_version(name: str, data: bytes, desired: str) -> bytes:
    """Use a parse probe to prove the located literal owns the requested semantic field."""
    original = _value(name, data)
    av._version(desired, name)
    if name == av.PLUGIN:
        pattern = rb'^[ \t]*"version"[ \t]*:[ \t]*"([0-9.]+)"[ \t]*,?[ \t]*\r?$'
    else:
        table = b"[project]" if name == "pyproject.toml" else b"[[package]]"
        pattern = (rb"^" + re.escape(table) + rb'[ \t]*\r?\nname[ \t]*=[ \t]*"autodocs"[ \t]*\r?\n'
                   rb'version[ \t]*=[ \t]*"([0-9.]+)"[ \t]*\r?$')
    spans = list(re.finditer(pattern, data, re.M))
    require(len(spans) == 1 and spans[0][1].decode() == original, f"{name}: 버전 위치가 모호합니다")
    begin, end = spans[0].span(1)
    prefix, suffix = data[:begin], data[end:]
    probe = "0.0.0" if original != "0.0.0" else "0.0.1"
    require(_value(name, prefix + probe.encode() + suffix) == probe, f"{name}: 버전 필드 불일치")
    result = prefix + desired.encode() + suffix
    require(_value(name, result) == desired, f"{name}: 목표 버전 불일치")
    return result


def verify_version(name: str, original: bytes, candidate: bytes, goal: str) -> bytes:
    actual = _value(name, candidate)
    require(actual == goal, f"{name}: 기대 {goal}, 실제 {actual}")
    expected = replace_version(name, original, goal)
    require(candidate == expected and
            replace_version(name, candidate, _value(name, original)) == original,
            f"{name}: 버전 이외 변경")
    return expected


def _region(text, start, end, name):
    require(text.count(start) == text.count(end) == 1 and text.index(start) < text.index(end),
            f"{name}: 안내 구간 누락·중복 또는 순서 오류")
    return text.index(start) + len(start), text.index(end)


def _sentence(block: str, pattern: str, old: dict, new: dict, name: str) -> str:
    matches = list(re.finditer(pattern, block, re.M))
    require(len(matches) == 1, f"{name}: 현재 버전 안내 누락 또는 중복")
    match = matches[0]
    for key, value in reversed(list(match.groupdict().items())):
        if value is None:
            continue
        if key == "joint":
            require(old["engine"] == old["plugin"] and new["engine"] == new["plugin"],
                    f"{name}: 엔진과 플러그인 개별 표기 필요")
        field = "engine" if key == "joint" else key
        require(old[field] == value, f"{name}: 기준 {field} 안내 불일치")
        first, last = match.span(key)
        block = block[:first] + new[field] + block[last:]
    return block


def documents(base: Path, goals: Goals, edition: str) -> dict[str, bytes]:
    """Preserve every byte outside known current-version slots in the target base."""
    old = dict(engine=av.engine_version(base), plugin=av.plugin_version(base), standard=goals.standard)
    new = dict(engine=goals.engine, plugin=goals.plugin, standard=goals.standard)
    readme = (base / "README.md").read_bytes().decode()
    a, b = _region(readme, "<!-- edition-policy -->", "<!-- /edition-policy -->", "README.md")
    require(f"이 체크아웃의 배포판은 `{edition}`이다." in readme[a:b] and
            readme_version(readme).group(1) == goals.standard, "README.md: 표준 또는 배포판 불일치")
    start, end = _region(readme, "<!-- artifact-upgrade -->", "<!-- /artifact-upgrade -->", "README.md")
    block = readme[start:end]
    ko = (rf"^(?:엔진과 Claude Code 플러그인의 (?:다음 배포 후보는 각각|시험 후보는) "
          rf"\*\*(?P<joint>{VERSION})\*\*|엔진 \*\*(?P<engine>{VERSION})\*\*과 "
          rf"Claude Code 플러그인 \*\*(?P<plugin>{VERSION})\*\*)"
          rf"(?:이며 표준은 \*\*(?P<standard>{VERSION})\*\*)?이다\.")
    block = _sentence(block, ko, old, new, "README.md ko")
    if "시험 후보는" in block or "The trial engine" in block:
        en = (rf"^The trial engine (?:and plugin are (?P<joint>{VERSION})|"
              rf"is (?P<engine>{VERSION}) and the plugin is (?P<plugin>{VERSION})) "
              rf"with standard (?P<standard>{VERSION})\.")
        block = _sentence(block, en, old, new, "README.md en")
        require("이며 표준은 **" in block, "README.md ko: 시험 표준 누락")
    else:
        require(block.count("Update the marketplace and plugin in their original scope.") == 1,
                "README.md en: 갱신 안내 누락 또는 중복")
    readme = readme[:start] + block + readme[end:]
    text = (base / CONTEXT).read_bytes().decode()
    start, end = _region(text, "## 현재 상태", "## 기술 스택", CONTEXT)
    pattern = (rf"^- 단계: 개발\. 엔진(?:과 Claude Code 플러그인 (?P<joint>{VERSION})| "
               rf"(?P<engine>{VERSION})과 Claude Code 플러그인 (?P<plugin>{VERSION}))(?=은 |는 )")
    block = _sentence(text[start:end], pattern, old, new, CONTEXT)
    require(re.findall(r"^- 표준 버전: (\S+)", block, re.M) == [goals.standard] and
            re.findall(r"^표준: AI Harness Engineering Standard v(\S+)", text, re.M) == [goals.standard],
            f"{CONTEXT}: 표준 불일치")
    return {"README.md": readme.encode(), CONTEXT: (text[:start] + block + text[end:]).encode()}
