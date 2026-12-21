"""AC-05/06 — 동일한 안내, 업무 증거의 한계, 실제 배포 파일을 검증한다."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from autodocs.features import workflow
from autodocs.foundation import ManifestInvalid
from autodocs.platform import guides, standard, versions, yaml_io
from tools import prepare_edition, release_files, verify_release as release

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("lang,labels", [
    ("ko", ("📊 ADACA 작업 요약", "✅ 적용", "⏭️ 생략", "📄 문서", "💡 다음")),
    ("en", ("📊 ADACA Work Summary", "✅ Used", "⏭️ Skipped", "📄 Documents", "💡 Next")),
])
def test_work_summary_is_localized_and_shared_across_tools(tmp_path, lang, labels):
    spec = yaml_io.load(ROOT / "standard/sections/workflow.yaml")["work_summary"]
    for tool in ("codex", "claude"):
        cmd = [sys.executable, str(ROOT / "bin/autodocs"), "--standard", str(ROOT / "standard"),
               "--root", str(tmp_path), "workflow", "--tool", tool, "--lang", lang]
        general = json.loads(subprocess.check_output([*cmd, "--json"]))["work_summary"]
        step = [*cmd, "--stage", "CHECK", "--context", "retry"]
        assert json.loads(subprocess.check_output([*step, "--json"]))["work_summary"] == general
        assert general["reference"].endswith((".en.md" if lang == "en" else ".md") + "#workflow.summary")
        text = subprocess.check_output(step, text=True)
        for field, label in zip(("instruction", "used", "skipped", "documents", "next"), labels, strict=True):
            assert label in general[field] == spec[lang][field]
            assert text.count(general[field]) == 1
        assert "JSON" in general["instruction"] and "---" in general["instruction"]
        assert ("링크" if lang == "ko" else "link") in general["documents"]
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("lang,before,hold", [
    ("ko", "종속 변경 전에", "종속 변경을 보류"),
    ("en", "before the dependent change", "Hold the dependent change"),
])
def test_decision_order_and_handoff_are_explicit_in_each_language(lang, before, hold):
    # 한 언어의 지시가 사라져도 스키마와 도구 간 동등성만으로는 발견할 수 없다.
    spec = yaml_io.load(ROOT / "standard/sections/workflow.yaml")
    summary = spec["work_summary"][lang]
    assert before in spec["work_documents"][lang] and hold in spec["work_documents"][lang]
    assert "CHECK → DO → CHECK · " in summary["used"]
    assert "DESIGN → DO → CHECK" in summary["used"]
    assert ("DESIGN까지만" if lang == "ko" else "end the sequence at DESIGN") in summary["used"]
    assert ("단계 · " if lang == "ko" else "STAGE · ") in summary["used"]
    assert all(stage in summary["next"] for stage in guides.STAGES)
    assert ("근거 부족은 CHECK" if lang == "ko" else "unreproduced issue, use CHECK") in summary["next"]
    guide = (ROOT / "docs/guides" / spec["guides"]["workflow"][lang]).read_text(encoding="utf-8")
    assert "CHECK → DO → CHECK" in guide and "CHECK → ANALYSIS" in guide
    assert "— CHECK ·" in guide and "— DESIGN ·" in guide


# 같은 필드와 단계명이 남아도 역할이 바뀔 수 있다. 각 언어에서 독립적으로 확인한다.
@pytest.mark.parametrize("row,ko,en", [
    ("documents", "링크에 단계명을 표시한다", "include its stage in the link label"),
    ("documents", "H1에서 `# 날짜 · 순번 · `만 빼고", "H1 verbatim after removing only `# date · number · `"),
    ("documents", "회차와 제목 전체를 그대로", "the round and the full title"),
    ("used", "보조 테스트와 재시도는 해당 단계에 포함한다", "Group supporting tests and retries with their stage"),
    ("used", "단순 수정과 사후 보고는 DO만", "A simple fix with a retrospective report is DO only"),
    ("used", "요청된 검증까지 하면 DO → CHECK", "with requested verification is DO → CHECK"),
    ("next", "이어갈 단계명 · 필요한 행동이나 입력과 그 뒤 할 일",
     "next stage · Action or input needed and what follows"),
    ("next", "답을 받은 뒤의 행동까지 같은 행에", "what you will do with it in the same row"),
], ids=["stage-label", "prefix", "round-title", "support", "report", "reuse", "handoff", "follow-up"])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_summary_rule_in_selected_language(lang, row, ko, en):
    spec = yaml_io.load(ROOT / "standard/sections/workflow.yaml")
    assert (ko if lang == "ko" else en) in spec["work_summary"][lang][row]


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_summary_examples_match_saved_heading_and_actual_stages(lang):
    spec = yaml_io.load(ROOT / "standard/sections/workflow.yaml")
    guide = (ROOT / "docs/guides" / spec["guides"]["workflow"][lang]).read_text(encoding="utf-8")
    summary = guide.split('id="workflow.summary"', 1)[1].split("\n## ", 1)[0]
    heading, = re.findall(r"`# \d{4}-\d\d-\d\d · \d+ · ([^`]+)`", summary)
    label, = re.findall(r"^📄 .*? — \[(.+?)\]\(docs/tasks/remaining-seats/do.md\)$", summary, re.M)
    assert label == heading
    assert label.startswith("DO 2") and label.count(" · ") >= 2
    assert re.findall(r"^✅ .*? — (.+?) · ", summary, re.M) == ["CHECK → DO → CHECK"]
    assert re.findall(r"^\| .*? \| `([A-Z →]+)` \|$", summary, re.M) == ["DO", "DO", "DO → CHECK"]
    plan, = re.findall(r"^> 💡 .*? — PLAN · (.+)$", guide, re.M)
    choices, handoff, result = (
        (("기준", "표시"), "알려 주시면", "완료 기준") if lang == "ko"
        else (("Please choose", "threshold", "display"), "I will", "acceptance criteria")
    )
    request, _, action = plan.partition(handoff)
    assert all(term in request for term in choices) and result in action


@pytest.fixture(scope="module", params=["claude", "codex"])
def released_skill(request):
    tool = request.param
    folder = "skills" if tool == "claude" else "adapters/codex"
    path, = (ROOT / folder).glob("*/SKILL.md")
    entry = release_files.inventory(ROOT)[path.relative_to(ROOT).as_posix()]
    assert entry["role"] == ("both" if tool == "claude" else "engine")
    text = path.read_text(encoding="utf-8")
    if tool == "codex":  # 파생판에는 이 구간만 전달된다.
        _, text = text.split("<!-- workflow-lookup -->")
        text, _ = text.split("<!-- /workflow-lookup -->")
    return tool, text


def test_adapter_uses_selected_document_and_summary_rules(released_skill):
    _, skill = released_skill
    for field in ("work_documents.instruction", "work_summary.used", "work_summary.documents", "work_summary.next"):
        assert field in skill


@pytest.mark.parametrize("anchor,ko,en", [
    ("review.do.logic", ("편집 전", "요구사항", "바꿀 동작", "보존할 값", "수용 기준", "편집을 보류"),
     ("Before editing", "behavior to change", "values to preserve", "requirements", "acceptance criteria", "pause the edit")),
    ("review.check.all", ("기존 테스트", "단언", "빠진 조건", "경계값", "기대값과 실제값", "미확인"),
     ("original tests", "assertions", "uncovered", "boundary", "expected and actual", "unverified")),
    ("work_documents.next_title_prefix", ("테스트·복원", "work_documents.path", "다음 호출", "다른 도구", "현지 날짜", "재개", "다시 조회"),
     ("tests and restores", "work_documents.path", "next call", "another tool", "local date", "resuming", "repeat the lookup")),
], ids=["before-edit", "after-edit", "refresh-before-save"])
def test_released_skill_requires_evidence_and_fresh_lookup(released_skill, anchor, ko, en):
    tool, text = released_skill
    rules = [line for line in text.splitlines() if anchor in line]
    assert len(rules) == 1, anchor
    for term in ko if tool == "claude" else en:
        assert term in rules[0]


def test_stage_command_refreshes_the_daily_number(released_skill, tmp_path):
    tool, skill = released_skill
    if tool == "claude":
        assert "`autodocs audit`" in skill and "`autodocs check`" in skill
        assert "autodocs workflow --tool claude --lang ko --context retry --json" in skill
    command, = re.findall(rf"`autodocs (workflow --tool {tool} [^`\n]*--stage PLAN [^`\n]*)`", skill)

    def lookup(stage):
        args = command.replace("PLAN", stage).split()
        result = subprocess.check_output([sys.executable, str(ROOT / "bin/autodocs"), *args], cwd=tmp_path)
        view = json.loads(result)
        assert view["tool"] == tool and view["work_documents"]["stage"] == stage
        return view["work_documents"]

    first = lookup("ANALYSIS")
    plan = lookup("PLAN")
    other = tmp_path / plan["path"].replace("<task>", "other")
    other.parent.mkdir(parents=True)
    other.write_text(plan["next_title_prefix"] + "Other task\n", encoding="utf-8")
    refreshed = lookup("ANALYSIS")
    assert refreshed["path"] == first["path"] == "docs/tasks/<task>/analysis.md"
    assert first["next_title_prefix"].endswith(" · 01 · ANALYSIS · ")
    assert refreshed["next_title_prefix"].endswith(" · 02 · ANALYSIS · ")


@pytest.mark.parametrize("anchor,required", [
    ("검증 명령", ("기존 테스트", "단독으로", "허용된 기존 검사", "결합하지 않는다")),
    ("검증 중단", ("승인이 필요", "거부", "즉시 중단", "승인 대기", "거절")),
    ("검증 범위", ("새 테스트 파일", "임시 스크립트", "설정 변경", "다른 도구", "우회하지 않는다",
                "합의한 범위", "독립 작업", "검색 범위")),
    ("검증 인계", ("미확인", "💡 다음 — CHECK ·", "필요한 승인", "승인 후", "재요청하지 않고")),
    ("work_documents.next_title_prefix", ("단독으로", "파이프", "필터링", "`tool`이 `claude`", "work_documents.stage",
                                          "work_documents.path", "잘린 응답으로 저장하지 않는다")),
    ("work_documents.next_title_prefix", ("저장 직전에", "매번 전체 JSON", "work_documents.path", "실제 단계")),
    ("실행 경로", ("각각 단독으로 실행", "이미 허용된", "같은 프로젝트와 판", "한 번만", "권한이 불명확하면 중단")),
    ("`diagnostic`", ("저장을 보류한다", "누락·불일치", "추정하지 않는다", "순번을 요청하지 않는다", "다시 조회")),
    ("마지막 Write", ("Edit 뒤 별도 Read", "실제 경로", "첫 H1", "미확인", "링크를 생략")),
    ("Read 권한 거부", ("EACCES", "다른 도구로 우회하지 않는다", "종속 편집을 보류", "Read로 재확인")),
    ("결정 문서 저장", ("별도 Read로 확인 → 종속 편집", "선택 내용·근거", "예약하지 않는다",
                    "💡 다음 — DESIGN ·", "기록부터")),
    ("C12", ("기존 문서와 번역", "다시 조회", "재검사")),
], ids=["separate-checks", "approval", "scope", "handoff", "full-response",
        "before-save", "allowed-retry", "failed-lookup", "after-save", "read-denied", "prior-decision", "collision"])
def test_claude_workflow_safeguards(anchor, required):
    skill = (ROOT / "skills/standard-workflow/SKILL.md").read_text(encoding="utf-8")
    rule = next((line for line in skill.splitlines() if anchor in line), "")
    assert rule, anchor
    for term in required:
        assert term in rule


@pytest.mark.parametrize("case", ["missing", "blank", "guide", "language", "row"])
def test_broken_summary_blocks_release(release_root, case):
    path = release_root / "standard/sections/workflow.yaml"
    w = yaml_io.load(path)
    summary = w["work_summary"]
    if case == "missing":
        del w["work_summary"]
    elif case == "blank":
        summary["en"]["next"] = " "
    elif case == "guide":
        summary["guide"] = "workflow.completion"
    elif case == "language":
        del summary["ko"]
    else:
        del summary["ko"]["documents"]
    yaml_io.dump(w, path)
    with pytest.raises(ManifestInvalid, match="work_summary"):
        release.verify(release_root)


@pytest.mark.parametrize("tool", ["codex", "claude"])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_overengineering_uses_the_general_review_rows(tool, lang, tmp_path):
    cmd = [sys.executable, str(ROOT / "bin/autodocs"), "--standard", str(ROOT / "standard"),
           "--root", str(tmp_path), "workflow", "--tool", tool, "--lang", lang, "--json"]
    view = json.loads(subprocess.check_output([*cmd, "--context", "overengineering"], cwd=tmp_path))
    general = json.loads(subprocess.check_output(cmd, cwd=tmp_path))
    assert view["assessment"] == "unverified" and view["next"] == "CHECK"
    assert view["evidence"] == ["current_requirement", "simpler_alternative", "verification_result", "decision"]
    assert ("보안" if lang == "ko" else "security") in view["condition"]
    assert [s["stage"] for s in view["stages"]] == list(guides.STAGES)
    for stage, ordinary in zip(view["stages"], general["stages"], strict=True):
        suffix = stage["stage"].lower()
        key = "review.overengineering." + suffix
        row, = [r for r in ordinary["conditions"] if r["id"] == f"review.{suffix}.overengineering"]
        assert stage["reviews"][-1] == key
        assert row["branches"] == stage["branches"] == ["map.simplicity"]
        assert row["principles"] == stage["principles"] == ["principle.simplicity"]
        assert "?" in row["review"] and stage["handoff"] in row["review"]
        assert stage["references"][key].endswith(".md#" + key)
    decision = view["stages"][-1]["handoff"]
    assert all(word in decision for word in (("유지", "단순화", "보류") if lang == "ko"
                                             else ("keep", "simplify", "defer")))
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("tool", ["codex", "claude"])
@pytest.mark.parametrize("lang", ["ko", "en"])
def test_retry_from_target_project(tool, lang, tmp_path):
    env = os.environ.copy()
    env.pop("AUTODOCS_STANDARD_DIR", None)
    cmd = [sys.executable, str(ROOT / "bin/autodocs"), "--root", str(tmp_path),
           "workflow", "--tool", tool, "--lang", lang, "--context", "retry", "--json"]
    result = json.loads(subprocess.check_output(cmd, cwd=tmp_path, env=env))
    assert not list(tmp_path.iterdir())
    assert result["assessment"] == "unverified" and result["next"] == "CHECK"
    assert result["evidence"] == ["request_trace", "order_state", "refund_count"]
    assert result["revisit"] == dict(insufficient_evidence="CHECK", implementation="DO", contract="DESIGN", scope="PLAN")
    assert "P0" in result["completion"] and "P1" in result["completion"]
    assert [s["stage"] for s in result["stages"]] == list(guides.STAGES)
    assert [s["verb"] for s in result["stages"]] == ["Align", "Design", "Act", "Check", "Analyze"]
    for step in result["stages"]:
        name = step["stage"]
        assert step["reviews"][-1] == "review.retry." + name.lower()
        expected = ["principle.idempotency"]
        if name in {"DESIGN", "DO"}:
            expected.append("principle.soc")
        assert step["principles"] == expected
        assert step["handoff"]
        for key, ref in step["references"].items():
            file, anchor = ref.split("#")
            assert anchor == key and file.endswith(".en.md") == (lang == "en")
            assert f'<a id="{anchor}"></a>' in release.read(Path(result["guide_root"]) / file)
    check = result["stages"][3]["handoff"]
    assert all(token in check for token in ("C02", "C08", "미확인" if lang == "ko" else "unverified"))


def test_general_conditions_follow_the_map():
    manifest = standard.load_manifest(ROOT / "standard")
    views = [workflow.describe(manifest, "codex", lang) for lang in guides.LANGUAGES]
    def links(view):
        return {c["id"]: (c["branches"], c["principles"]) for step in view["stages"] for c in step["conditions"]}
    assert links(views[0]) == links(views[1])
    assert all(branches and principles for branches, principles in links(views[0]).values())
    assert "review.plan.measurement" in links(views[0])
    assert "review.check.cleanup" in links(views[0])
    if "ui" in manifest["workflow"]["contexts"]:
        assert len(workflow.describe(manifest, "claude", "ko", "ui")["stages"]) == 5
    else:
        with pytest.raises(ManifestInvalid, match="ui"):
            workflow.describe(manifest, "claude", "ko", "ui")


@pytest.mark.parametrize("case", ["action", "path", "stage", "route", "types"])
def test_invalid_definitions_fail_before_use(release_root, case):
    path = release_root / "standard/sections/workflow.yaml"
    w = yaml_io.load(path)
    if case == "action":
        w["stages"]["DO"]["actions"] = ["sh ./script"]
    if case == "path":
        w["guides"]["map"]["ko"] = "../map.md"
    if case == "stage":
        del w["contexts"]["retry"]["stages"]["PLAN"]
    if case == "route":
        del w["definition_of_done"]["revisit"]["contract"]
    if case == "types":
        w["contexts"]["retry"]["stages"]["DO"]["branches"] = "map.retry"
    yaml_io.dump(w, path)
    with pytest.raises(ManifestInvalid, match="workflow.yaml"):
        standard.load_manifest(release_root / "standard")


@pytest.mark.parametrize("case", ["file", "anchor", "duplicate", "link", "parity"])
def test_missing_guidance_is_unverified_and_blocks_release(release_root, case):
    page = release_root / "docs/guides/applying-engineering-principles.en.md"
    if case == "file":
        page.unlink()
    else:
        text = release.read(page)
        text = {"anchor": text.replace("review.retry.check", "review.retry.bad"),
                "duplicate": text + '\n<a id="review.retry"></a>duplicate',
                "link": text.replace("#principle.data", "#principle.absent", 1),
                "parity": text.replace("review.plan.measurement", "review.plan.changed")}[case]
        page.write_text(text, encoding="utf-8")
    result = workflow.describe(standard.load_manifest(release_root / "standard"), "claude", "ko", "retry")
    assert result["assessment"] == "unverified" and result["diagnostic"] and not result["stages"]
    with pytest.raises(ManifestInvalid):
        release.verify(release_root)


def test_source_and_archived_guides_have_same_identity(release_root, tmp_path):
    archive = shutil.copytree(release_root / "standard", tmp_path / "old")
    shutil.copytree(release_root / "docs/guides", archive / "guides")
    model = standard.load_manifest(archive)
    ref = versions.fingerprint(model)
    assert ref == versions.fingerprint(standard.load_manifest(release_root / "standard"))
    assert workflow.describe(model, "codex", "ko")["guide_root"] == str(archive / "guides")
    file = archive / "guides/engineering-workflow.md"
    file.write_text(release.read(file) + "\n", encoding="utf-8")
    assert ref != versions.fingerprint(standard.load_manifest(archive))


@pytest.mark.parametrize("name,old,new", [
    ("adapters/codex/*/SKILL.md", "name: ", "name: wrong-"),
    ("adapters/codex/*/SKILL.md", "workflow.work_summary", "workflow.missing"),
    ("skills/standard-workflow/SKILL.md", "workflow.work_summary", "workflow.missing"),
    ("standard/templates/project-context.md", "$work_summary", ""),
    ("standard/templates/project-context.md", "$work_documents", ""),
    ("adapters/codex/*/SKILL.md", "workflow.work_documents", "workflow.missing"),
    ("skills/standard-workflow/SKILL.md", "next_title_prefix", "missing_prefix"),
    ("adapters/codex/*/SKILL.md", "workflow --tool codex", "workflow --tool other"),
    ("skills/standard-workflow/SKILL.md", "workflow --tool claude", "workflow --tool other"),
    ("commands/std-init.md", "name: std-init", "name: init"),
    ("hooks/hooks.json", "session_start.py", "unknown.py"),
    ("hooks/hooks.json", "Edit(**/*.md)", "Write(**/*.md)"),
    (".claude-plugin/marketplace.json", '"source": "./"', '"source": "../"'),
    ("install.ps1", 'Plugin = "autodocs"', 'Plugin = "bad"'),
    ("install.sh", 'PLUGIN="autodocs"', 'PLUGIN="bad"'),
    ("README.md", "claude plugin install autodocs@", "claude plugin install bad@"),
    ("README.md", '"enabledPlugins": { "autodocs@', '"enabledPlugins": { "bad@'),
    ("README.md", "claude plugin marketplace add ", "claude plugin marketplace add wrong/target "),
    ("README.md", "AI Harness Engineering Standard v", "AI Harness Engineering Standard vstale-"),
    ("README.md", "이 프로젝트는 자신이 정의한 AI Harness", "이전 프로젝트가 사용한 AI Harness"),
])
def test_only_changed_distribution_fails(release_root, name, old, new, monkeypatch, capsys):
    file, = release_root.glob(name)
    file.write_text(release.read(file).replace(old, new, 1), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["verify_release", str(release_root), str(ROOT)])
    assert release.main() == 1
    output = capsys.readouterr().out
    assert f"FAIL {release_root}" in output and f"PASS {ROOT}" in output


def test_marketplace_identity_cannot_drift_from_edition(release_root):
    model = standard.load_manifest(release_root / "standard")
    model["standard"]["edition"] = "other-edition"
    with pytest.raises(ManifestInvalid, match="marketplace"):
        release.verify_adapters(release_root, model)


def test_edition_readme_preserves_history_and_installation_settings():
    edition_readme = prepare_edition.edition_readme
    settings = 'claude plugin install autodocs@team --scope project\n'
    history = '## 문서 안내\n\n- 초기 도입 AI Harness Engineering Standard v0.1.0\n'
    old = settings + history + '이 프로젝트는 자신이 정의한 AI Harness Engineering Standard v0.1.0 을 스스로 따른다.\n'
    text = edition_readme(old, "team", "fixture-new")
    assert text.startswith(settings) and history in text
    assert release.readme_version(text).group(1) == "fixture-new"
    assert "team" in text and "--standard" in text
    assert edition_readme(text, "team", "fixture-new") == text
    assert edition_readme(text, "team", "next") == edition_readme(old, "team", "next")
    with pytest.raises(ManifestInvalid, match="README.md"):
        edition_readme(old + old, "team", "next")


def test_downstream_cannot_inherit_another_editions_archive(release_root):
    base = release_root / "standard"
    row = dict(edition="foreign", version="legacy", path="versions/legacy")
    yaml_io.dump({"versions": [row]}, base / versions.INDEX)
    with pytest.raises(ManifestInvalid, match="다른 배포판"):
        prepare_edition.compare(ROOT, release_root)
