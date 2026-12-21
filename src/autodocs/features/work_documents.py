"""단계 문서의 저장 안내와 C12가 같은 프로젝트 스냅샷의 일일 번호를 사용한다."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from pathlib import PurePosixPath

from autodocs.foundation import AutodocsError, Context, Finding, Severity, Snapshot, norm_rel
from autodocs.platform.guides import LANGUAGES, STAGE_TITLE

_HEADING = re.compile(r"# ([0-9]{4}-[0-9]{2}-[0-9]{2}) · ([0-9]{2,9}) · (\S.*)")


def _key(text: str) -> tuple[str, int] | None:
    match = _HEADING.fullmatch(text.removeprefix("\ufeff").partition("\n")[0].rstrip())
    if not match:
        return None
    day, digits, _ = match.groups()
    try:
        date.fromisoformat(day)
    except ValueError:
        return None
    number = int(digits)
    return (day, number) if number and digits == f"{number:02d}" else None


def _roots(manifest: dict) -> tuple[str, str]:
    root = norm_rel(manifest["docs"]["root"]) + "/"
    return root, root + manifest["workflow"]["work_documents"]["directory"] + "/"


def _stage_file(stem: str, stages: set[str], *, task: bool, staged_title: bool) -> str | None:
    parts = re.split(r"[-_.]", stem.lower())
    if parts[0] in stages and (task or len(parts) == 1 or parts[1].isdigit()):
        return parts[0].upper()
    # cart-plan-2의 회차는 단계 판정에서만 제외하고 문서·번역본 식별에는 유지한다.
    if staged_title and len(parts) >= 3 and parts[-1].isdigit():
        parts.pop()
    if (task or parts[0].isdigit()) and parts[-1] in stages:
        return parts[-1].upper()
    return None


def _heading_stage(text: str, stages: dict) -> str | None:
    # 기존 한국어·영어 회차 표기(DO 2차, ANALYSIS 4 follow-up)도 보존한다.
    fields = text.partition("\n")[0].split(" · ", 3)
    if len(fields) != 4 or not fields[3].strip():
        return None
    match = re.fullmatch(r"([A-Z]+)(?: [1-9][0-9]*차?(?: .+)?)?", fields[2])
    return match[1] if match and match[1] in stages else None


def _inspect(manifest: dict, snapshot: Snapshot) -> tuple[list[Finding], dict[str, int]]:
    root, directory = _roots(manifest)
    stages = {s.lower() for s in manifest["workflow"]["stages"]}
    title = manifest["workflow"]["work_documents"]["title"]
    staged_title = title == STAGE_TITLE
    issues = []
    numbers = defaultdict(int)
    owners = defaultdict(set)
    translations = defaultdict(set)
    records = {}

    def problem(path: str, message: str, hint: str) -> None:
        issues.append(Finding("work_documents", Severity.ERROR, message, path, hint))

    for path in snapshot.files:
        if not path.lower().endswith(".md"):
            continue
        stem = path[:-3]
        if stem.rpartition(".")[2] in LANGUAGES and "." in PurePosixPath(stem).name:
            stem = stem.rpartition(".")[0]
        task = path.startswith(directory)
        stage = _stage_file(PurePosixPath(stem).name, stages, task=task, staged_title=staged_title)
        if not path.startswith(root):
            if stage:
                problem(path, "단계 문서가 문서 폴더 밖에 있습니다", f"{directory}<task>/<stage>.md")
            continue
        if task and "/" not in path[len(directory):]:
            problem(path, "작업별 하위 폴더 누락", f"{directory}<task>/<stage>.md")
        try:
            text = snapshot.read(path)
            key = _key(text)
        except AutodocsError as exc:
            problem(path, str(exc), "문서 읽기 권한과 링크를 확인하세요")
            continue
        if key is None:
            if task or stage:
                problem(path, "첫 H1의 날짜·일일 순번·제목이 누락되었거나 잘못되었습니다",
                        "# " + title)
            continue
        day, number = key
        numbers[day] = max(numbers[day], number)
        records[path] = (stem, key)
        owners[key].add(stem)
        actual = None
        if staged_title and (task or stage):
            actual = _heading_stage(text, manifest["workflow"]["stages"])
            if not actual:
                problem(path, "첫 H1의 단계가 없거나 잘못되었습니다",
                        "# " + title.replace("STAGE", stage or " | ".join(manifest["workflow"]["stages"])))
            elif stage and actual != stage:
                problem(path, f"단계 불일치 (파일명 {stage}, 제목 {actual})", "파일명과 제목의 단계를 맞추세요")
        translations[stem].add((key, actual))

    for path, (stem, key) in records.items():
        if len(owners[key]) > 1:
            problem(path, f"일일 순번 중복: {key[0]} · {key[1]:02d}",
                    f"기존 번호를 유지하고 새 문서에는 {numbers[key[0]] + 1:02d}부터 부여하세요")
        if len(translations[stem]) > 1:
            fields = "날짜·순번·단계" if staged_title else "날짜·순번"
            problem(path, f"번역본의 {fields} 불일치", f"원문과 같은 {fields} 표기를 사용하세요")
    return sorted(issues, key=lambda f: f.path), numbers


def work_document_titles(ctx: Context) -> list[Finding]:
    return _inspect(ctx.manifest, ctx.snapshot)[0]


def instructions(manifest: dict, lang: str, stage: str | None = None) -> dict:
    spec = manifest["workflow"]["work_documents"]
    _, directory = _roots(manifest)
    path = directory + "<task>/<stage>.md"
    text = spec[lang].replace("{path}", path).replace("{title}", spec["title"])
    info = {"path": path, "title": spec["title"], "instruction": text}
    if spec["title"] == STAGE_TITLE and stage:
        info.update(stage=stage, path=path.replace("<stage>", stage.lower()), title=spec["title"].replace("STAGE", stage))
    return info


def next_prefix(manifest: dict, snapshot: Snapshot, day: date, stage: str | None = None) -> str:
    _, high = _inspect(manifest, snapshot)
    prefix = f"# {day.isoformat()} · {high.get(day.isoformat(), 0) + 1:02d} · "
    if manifest["workflow"]["work_documents"]["title"] == STAGE_TITLE:
        prefix += f"{stage or '<STAGE>'} · "
    return prefix
