"""L1 — 한·영 가이드의 명시적 ID를 같은 언어의 파일·앵커와 연결한다."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from autodocs.foundation import ManifestInvalid, norm_rel, safe_path

LANGUAGES = ("ko", "en")
SUMMARY_ROWS = ("used", "skipped", "documents", "next")
STAGES = ("PLAN", "DESIGN", "DO", "CHECK", "ANALYSIS")
STAGE_TITLE = "YYYY-MM-DD · NN · STAGE · Title"
ACTIONS = frozenset({"read_context", "audit", "scope", "define_contract", "design_tests",
                     "implement", "test", "update_docs", "check", "verify_evidence", "assess", "handoff"})
_ANCHOR = re.compile(r'<a id="([a-z][a-z0-9_.-]*)"></a>')
_LINK = re.compile(r'\]\(([^()#]+\.md)#((?:workflow|review|principle|map|ui)\.[\w.-]+)\)')


def location(manifest: dict) -> Path:
    """버전 묶음이 동봉한 자료를 우선한다. 과거 버전에서 기본판 자료로 넘어가지 않는다."""
    root = Path(manifest["_dir"])
    for child in ("guides", "docs/guides"):
        local = safe_path(root, child)
        if local.is_dir():
            return local
    if root.name == "standard":
        if (root.parent / "pyproject.toml").is_file():
            return safe_path(root.parent, "docs/guides")
        if (root.parent / "__init__.py").is_file():
            return safe_path(root.parent, "guides")
    return safe_path(root, "guides")


@dataclass(frozen=True)
class Item:
    file: str
    anchor: str
    text: str
    links: tuple[str, ...]

    @property
    def ref(self) -> str:
        return f"{self.file}#{self.anchor}"


def _read(root: Path, name: str, group: str, items: dict[str, Item], inputs: dict) -> None:
    path = safe_path(root, name)
    if not path.is_file():
        raise ManifestInvalid(f"가이드 누락: {path}")
    raw = inputs[path] if path in inputs else path.read_bytes()
    lines = raw.decode("utf-8").splitlines()
    for i, line in enumerate(lines):
        for anchor in _ANCHOR.findall(line):
            if anchor in items or not anchor.startswith(group + "."):
                raise ManifestInvalid(f"{name}:{i+1} ID 중복 또는 영역 불일치: {anchor}")
            body = _ANCHOR.sub("", line).strip()
            if not body and i+1 < len(lines):
                body = lines[i+1].lstrip("# ")
            if not body:
                raise ManifestInvalid(f"{name}:{i+1} 빈 항목: {anchor}")
            links = tuple(k for _, k in _LINK.findall(body))
            items[anchor] = Item(name, anchor, body, links)


def _references(workflow: dict):
    yield workflow["definition_of_done"]["guide"]
    if "work_documents" in workflow:
        yield workflow["work_documents"]["guide"]
    if "work_summary" in workflow:
        yield workflow["work_summary"]["guide"]
    for stage, spec in workflow["stages"].items():
        yield spec["guide"]
        yield from spec["reviews"]
    for context in workflow["contexts"].values():
        yield context["condition"]
        for row in context["stages"].values():
            yield row["review"]
            yield from row.get("branches", [])


def references(items: dict[str, dict[str, Item]]) -> dict:
    return {lang: {key: item.ref for key, item in table.items()} for lang, table in items.items()}


def index(manifest: dict) -> dict[str, dict[str, Item]]:
    workflow = manifest["workflow"]
    if "stages" not in workflow:
        raise ManifestInvalid("workflow.stages가 없는 이전 표준입니다")
    root = location(manifest)
    result = {}
    for lang in LANGUAGES:
        items = {}
        for group, paths in workflow["guides"].items():
            _read(root, paths[lang], group, items, getattr(manifest, "inputs", {}))
        for key in _references(workflow):
            if key not in items:
                raise ManifestInvalid(f"{lang} 가이드 참조 누락: {key}")
        for key, item in items.items():
            for name, linked in _LINK.findall(item.text):
                if linked not in items or items[linked].file != name:
                    raise ManifestInvalid(f"{lang} {item.ref} → {name}#{linked} 참조 오류")
                if key.startswith("review.") and linked.startswith("principle."):
                    branch = "map." + linked.split(".", 1)[1]
                    if branch not in items or linked not in items[branch].links:
                        raise ManifestInvalid(f"{lang} {item.ref} → {branch} 지도 연결 누락")
            if key.startswith("map.") and not any(link.startswith("principle.") for link in item.links):
                raise ManifestInvalid(f"{lang} {item.ref} 원칙 참조 누락")
            if re.match(r"review\.(plan|design|do|check|analysis)\.", key) and not item.links:
                raise ManifestInvalid(f"{lang} {item.ref} 점검 원칙 누락")
        result[lang] = items
    ko, en = result["ko"], result["en"]
    if ko.keys() != en.keys():
        raise ManifestInvalid(f"한·영 가이드 ID 불일치: {sorted(ko.keys() ^ en.keys())}")
    for key in ko:
        if set(ko[key].links) != set(en[key].links):
            raise ManifestInvalid(f"한·영 가이드 연결 불일치: {key}")
    if root.parent == Path(__file__).resolve().parents[1] and root.name == "guides":
        try:
            compiled = json.loads((root.parent / "guide-index.json").read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            raise ManifestInvalid("휠 가이드 색인을 읽을 수 없습니다") from exc
        if references(result) != compiled:
            raise ManifestInvalid("휠 가이드 색인 불일치")
    return result


def validate_workflow(w: dict, docs: dict) -> None:
    if "task_start" in w and not {"stages", "guides", "contexts"} & w.keys():
        return  # 기존 task_start/task_body/task_end 형식
    try:
        if set(w["stages"]) != set(STAGES):
            raise ManifestInvalid("stages에 다섯 단계를 선언하세요")
        for stage in STAGES:
            spec = w["stages"][stage]
            for field in ("read", "read_related"):
                keys = spec.get(field, [])
                if not isinstance(keys, list) or set(keys) - docs.keys():
                    raise ManifestInvalid(f"stages.{stage}.{field} 문서 키 오류")
            if not isinstance(spec["actions"], list) or not spec["actions"] or set(spec["actions"]) - ACTIONS:
                raise ManifestInvalid(f"stages.{stage}.actions에 등록된 동작 ID만 사용하세요")
            if (spec["guide"] != "workflow." + stage.lower() or not isinstance(spec["reviews"], list)
                    or "review." + stage.lower() not in spec["reviews"]):
                raise ManifestInvalid(f"stages.{stage} 가이드와 점검 항목을 확인하세요")
            if not isinstance(spec["verb"], str) or not spec["verb"]:
                raise ManifestInvalid(f"stages.{stage}.verb 누락")
        if not {"workflow", "map", "principle", "review"} <= w["guides"].keys():
            raise ManifestInvalid("guides에 공통 가이드가 필요합니다")
        for group, files in w["guides"].items():
            if set(files) != set(LANGUAGES) or len(set(files.values())) != 2:
                raise ManifestInvalid(f"guides.{group} 한·영 경로 오류")
            for value in files.values():
                if norm_rel(value) != value or not value.endswith(".md"):
                    raise ManifestInvalid(f"guides.{group} 상대 경로 오류: {value}")
        if "retry" not in w["contexts"]:
            raise ManifestInvalid("contexts.retry 누락")
        for name, ctx in w["contexts"].items():
            if set(ctx["stages"]) != set(STAGES):
                raise ManifestInvalid(f"contexts.{name} 단계 누락")
            for stage, row in ctx["stages"].items():
                if not isinstance(row.get("branches", []), list) or not row["review"].endswith("." + stage.lower()):
                    raise ManifestInvalid(f"contexts.{name}.{stage} 원칙 지도 또는 단계 참조 오류")
                if any(not b.startswith("map.") for b in row.get("branches", [])):
                    raise ManifestInvalid(f"contexts.{name}.{stage} 지도 ID 오류")
            evidence = ctx.get("evidence", [])
            if not isinstance(evidence, list) or not all(isinstance(e, str) and e for e in evidence):
                raise ManifestInvalid(f"contexts.{name}.evidence 목록 오류")
        if w["definition_of_done"]["guide"] != "workflow.completion":
            raise ManifestInvalid("definition_of_done.guide 완료 기준 오류")
        # 이전 표준에는 이 항목이 없다. 선언한 버전은 두 언어를 모두 제공해야 한다.
        if "work_documents" in w:
            spec = w["work_documents"]
            if (not isinstance(spec, dict) or set(spec) != {"guide", "directory", "title", *LANGUAGES}
                    or spec["guide"] != "workflow.documents"
                    or spec["title"] not in ("YYYY-MM-DD · NN · Title", STAGE_TITLE)
                    or not spec["directory"] or norm_rel(spec["directory"]) != spec["directory"]):
                raise ManifestInvalid("work_documents 문서 폴더, 제목 형식 또는 가이드 오류")
            for lang in LANGUAGES:
                line = spec[lang]
                if (not isinstance(line, str) or len(line.splitlines()) != 1
                        or not all(token in line for token in ("{path}", "{title}", "next_title_prefix"))):
                    raise ManifestInvalid(f"work_documents.{lang}에 경로·제목·다음 번호 안내가 필요합니다")
                if spec["title"] == STAGE_TITLE and "--stage" not in line:
                    raise ManifestInvalid(f"work_documents.{lang}에 --stage 조회 안내가 필요합니다")
        if "work_summary" in w:
            summary = w["work_summary"]
            if (not isinstance(summary, dict) or set(summary) != {"guide", *LANGUAGES}
                    or summary["guide"] != "workflow.summary"):
                raise ManifestInvalid("work_summary 한·영 선언 또는 가이드 오류")
            for lang in LANGUAGES:
                rows = summary[lang]
                if (not isinstance(rows, dict) or set(rows) != {"instruction", *SUMMARY_ROWS}
                        or any(not isinstance(v, str) or not v.strip() or len(v.splitlines()) != 1
                               for v in rows.values())):
                    raise ManifestInvalid(f"work_summary.{lang}에 출력 지시와 네 행을 한 줄씩 지정하세요")
                for key in SUMMARY_ROWS:
                    label, _, meaning = rows[key].partition(" — ")
                    if not label.strip() or not meaning.strip():
                        raise ManifestInvalid(f"work_summary.{lang}.{key}에 '항목 — 설명'을 지정하세요")
        revisit = w["definition_of_done"]["revisit"]
        if not {"insufficient_evidence", "implementation", "contract", "scope"} <= revisit.keys() or any(
                s not in STAGES for s in revisit.values()):
            raise ManifestInvalid("definition_of_done.revisit 단계 오류")
        if not all(isinstance(key, str) and key for key in _references(w)):
            raise ManifestInvalid("항목 ID는 문자열이어야 합니다")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ManifestInvalid(f"workflow 필드 누락 또는 자료형 오류: {exc}") from exc
