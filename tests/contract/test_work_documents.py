"""C12 — 두 작성 도구, 파일시스템에 남은 문서, 이전 표준을 독립적으로 대조한다."""
import json
import subprocess
import sys
from datetime import date
from itertools import product
from pathlib import Path

import pytest

from autodocs import cli
from autodocs.foundation import ManifestInvalid
from autodocs.platform import yaml_io
from tools import verify_release

ROOT = Path(__file__).resolve().parents[2]
TODAY = date.today().isoformat()


def run(capsys, root, *args, code=0, standard=ROOT / "standard"):
    actual = cli.main(["--standard", str(standard), "--root", str(root), *args])
    out = capsys.readouterr()
    assert actual == code, (out.out, out.err)
    return json.loads(out.out) if "--json" in args else out.out


def hook(root, name, **options):
    result = subprocess.run([sys.executable, str(ROOT / "hooks" / name)], cwd=root,
                            input=json.dumps({"cwd": str(root), **options}), text=True,
                            capture_output=True, check=True)
    assert not result.stderr and len(result.stdout) <= 6000
    return result.stdout


def write(root, path, h1):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(h1 + "\n\n## body\n", encoding="utf-8")
    return p


@pytest.fixture
def project(tmp_path, capsys):
    run(capsys, tmp_path, "init", "--name", "sample", "--language", "mixed", "--kind", "cli")
    return tmp_path


@pytest.mark.parametrize("lang", ["ko", "en"])
def test_both_adapters_share_live_prefix_and_preserve_template(project, capsys, lang):
    def view(tool, stage="PLAN"):
        result = run(capsys, project, "workflow", "--tool", tool, "--lang", lang, "--stage", stage, "--json")
        return result["work_documents"]

    assert view("codex")["next_title_prefix"] == f"# {TODAY} · 01 · PLAN · "
    write(project, "docs/adr/ADR-010.md", f"# {TODAY} · 09 · ADR-010")
    write(project, "docs/99-cancel-plan.md", f"# {TODAY} · 02 · PLAN · Cancel")
    write(project, "docs/tasks/sample/plan.md", "# 2024-02-29 · 88 · PLAN · Earlier")
    write(project, "docs/tasks/sample/check.json", "{}")
    spec = view("codex")
    assert spec == view("claude")
    assert spec["path"] == "docs/tasks/<task>/plan.md"
    assert spec["next_title_prefix"] == f"# {TODAY} · 10 · PLAN · "
    assert spec["reference"].endswith("#workflow.documents")
    startup = hook(project, "session_start.py")
    assert f"# {TODAY} · 10 · <STAGE> · " in startup
    context = (project / "docs/context/project-context.md").read_text(encoding="utf-8")
    assert spec["instruction"] in startup and spec["instruction"] in context
    assert "next_title_prefix: " not in context  # 프로젝트 생성 시점의 번호를 고정하지 않는다.
    for file in ("AGENTS.md", "CLAUDE.md"):
        assert "project-context.md#작업-문서" in (project / file).read_text(encoding="utf-8")
    write(project, "docs/tasks/sample/check.md", view("codex", "CHECK")["next_title_prefix"] + "Check")
    assert view("claude")["next_title_prefix"] == f"# {TODAY} · 11 · PLAN · "
    assert run(capsys, project, "check", "--json")["ok"]


@pytest.mark.parametrize("heading", [
    "# 2026-12-16 · PLAN · Sample", "# 2026-02-29 · 01 · Sample", "# 2026-12-16 · 00 · Sample",
    "# 2026-12-16 · 1 · Sample", "# 2026-12-16 · 001 · Sample", "# 2026-12-16 · 01 · ",
    "# Plan\n# 2026-12-16 · 01 · Sample", "## 2026-12-16 · 01 · Sample",
    "# 2026-12-16 · 01 · Sample", "# 2026-12-16 · 01 · WRONG · Sample",
    "# 2026-12-16 · 01 · PLAN · ", "# 2026-12-16 · 01 · <STAGE> · Sample",
])
def test_malformed_work_heading_is_an_error(project, capsys, heading):
    doc = "docs/tasks/feature/plan.md"
    write(project, doc, heading)
    check = run(capsys, project, "check", "--json", code=1)
    assert check == run(capsys, project, "audit", "--json")
    assert [(x["check_id"], x["path"], x["severity"]) for x in check["findings"]] == [("C12", doc, "error")]


@pytest.mark.parametrize("path", ["plan.md", "tmp/PLAN.md", "07-cart-plan.md", "docs/tasks/design.md"])
def test_misplaced_stage_document_reaches_write_hook(project, capsys, path):
    write(project, path, "# 2026-12-16 · 01 · Sample")
    result = run(capsys, project, "check", "--json", code=1)
    assert result["findings"][0]["path"] == path
    message = hook(project, "post_write.py", tool_input={"file_path": path})
    assert "[C12]" in message and path in message


def test_translation_and_duplicate_write(project, capsys):
    doc = "docs/tasks/sample/plan.md"
    en = "docs/tasks/sample/plan.en.md"
    write(project, doc, f"# {TODAY} · 99 · PLAN · 계획")
    write(project, en, f"# {TODAY} · 99 · PLAN · Plan")
    assert run(capsys, project, "check", "--json")["ok"]
    assert hook(project, "post_write.py", tool_input={"file_path": doc}) == ""
    write(project, en, f"# {TODAY} · 100 · PLAN · Plan")
    mismatch = run(capsys, project, "check", "--json", code=1)
    assert all("번역본" in f["message"] for f in mismatch["findings"])
    write(project, en, f"# {TODAY} · 99 · PLAN · Plan")
    other = "docs/tasks/another/design.md"
    write(project, other, f"# {TODAY} · 99 · DESIGN · 충돌")
    duplicates = run(capsys, project, "check", "--json", code=1)
    assert {f["path"] for f in duplicates["findings"]} == {doc, en, other}
    assert "중복" in hook(project, "post_write.py", tool_input={"file_path": other})
    assert f"# {TODAY} · 100 · " in run(capsys, project, "workflow", "--tool", "codex")
    write(project, other, f"# {TODAY} · 100 · DESIGN · 수정")
    assert run(capsys, project, "check", "--json")["ok"]


def test_pinned_040_keeps_prior_plan_and_summary(tmp_path, capsys):
    archive = ROOT / "standard/versions/0.4.0"
    run(capsys, tmp_path, "init", "--name", "old", "--language", "mixed", "--kind", "cli", standard=archive)
    write(tmp_path, "docs/tasks/probe/plan.md", "# 2026-12-16 · PLAN · 문서 검사 결과 덮어쓰기 방지")
    old = run(capsys, tmp_path, "workflow", "--tool", "claude", "--json")
    assert old["version"] == "0.4.0" and "work_summary" in old and "work_documents" not in old
    assert run(capsys, tmp_path, "check", "--json")["ok"]
    assert "workflow.work_documents" not in hook(tmp_path, "session_start.py")


@pytest.mark.parametrize("case", ["directory", "title", "locale", "unbound"])
def test_broken_document_policy_blocks_release(release_root, case):
    path = release_root / "standard/sections/workflow.yaml"
    workflow = yaml_io.load(path)
    policy = workflow["work_documents"]
    if case == "unbound":
        del workflow["work_documents"]
    else:
        field, value = {"directory": ("directory", "../out"), "title": ("title", "Title"),
                        "locale": ("en", "No fields")}[case]
        policy[field] = value
    yaml_io.dump(workflow, path)
    with pytest.raises(ManifestInvalid):
        verify_release.verify(release_root)


@pytest.mark.parametrize("stage", ["PLAN", "DESIGN", "DO", "CHECK", "ANALYSIS"])
def test_stage_prefix_matches_path_and_link_guidance(project, capsys, stage):
    policy = yaml_io.load(ROOT / "standard/sections/workflow.yaml")
    for tool, lang in product(("codex", "claude"), ("ko", "en")):
        result = run(capsys, project, "workflow", "--tool", tool, "--lang", lang, "--stage", stage, "--json")
        spec = result["work_documents"]
        assert spec["stage"] == stage
        assert spec["path"] == f"docs/tasks/<task>/{stage.lower()}.md"
        assert spec["title"] == f"YYYY-MM-DD · NN · {stage} · Title"
        assert spec["next_title_prefix"] == f"# {TODAY} · 01 · {stage} · "
        assert "[PLAN · " in result["work_summary"]["documents"]
        assert spec["instruction"] == policy["work_documents"][lang].format(
            path="docs/tasks/<task>/<stage>.md", title=policy["work_documents"]["title"])
        for row in ("used", "documents", "next"):
            assert result["work_summary"][row] == policy["work_summary"][lang][row]
    write(project, spec["path"].replace("<task>", "cart"), spec["next_title_prefix"] + "Cart")
    assert run(capsys, project, "check", "--json")["ok"]


@pytest.mark.parametrize("name,expected", [
    ("plan.md", "PLAN"), ("plan-2.en.md", "PLAN"), ("07-cart-plan.md", "PLAN"), ("cart-plan.md", "PLAN"),
    ("cart-plan-2.md", "PLAN"), ("mixed-stage-070-do-7.md", "DO"),
    ("cart_CHECK_10.ko.md", "CHECK"), ("cart.analysis.3.en.md", "ANALYSIS"),
])
def test_wrong_stage_reaches_hook(project, capsys, name, expected):
    path = "docs/tasks/cart/" + name
    write(project, path, f"# {TODAY} · 01 · DESIGN · Cart")
    report = run(capsys, project, "check", "--json", code=1)
    issue, = report["findings"]
    assert issue["check_id"] == "C12" and issue["path"] == path
    hook_text = hook(project, "post_write.py", tool_input={"file_path": path})
    assert expected in issue["message"] and "DESIGN" in issue["message"]
    assert expected in hook_text and "DESIGN" in hook_text and "C12" in hook_text


def test_round_only_qualifies_a_final_stage_and_preserves_translation_keys(project, capsys):
    write(project, "docs/tasks/cart/cart-design-2.ko.md", f"# {TODAY} · 01 · DESIGN 2차 · 설계")
    write(project, "docs/tasks/cart/cart-design-2.en.md", f"# {TODAY} · 01 · DESIGN 2 · Design")
    write(project, "docs/tasks/cart/cart-design-3.md", f"# {TODAY} · 02 · DESIGN · Revision")
    write(project, "docs/tasks/cart/cart-plan-notes-2.md", f"# {TODAY} · 03 · DO · Notes")
    write(project, "docs/guides/cart-plan-2.md", "# Reference")
    assert run(capsys, project, "check", "--json")["ok"]
    path = "docs/07-cart-plan-2.md"
    write(project, path, f"# {TODAY} · 04 · CHECK · Cart")
    issue, = run(capsys, project, "check", "--json", code=1)["findings"]
    assert issue["path"] == path and issue["check_id"] == "C12" and "PLAN" in issue["message"]


def test_stage_rounds_translations_and_non_stage_docs(project, capsys):
    write(project, "docs/guides/intro.md", f"# {TODAY} · 01 · Introduction")
    write(project, "docs/tasks/cart/notes.md", f"# {TODAY} · 02 · DO 2차 · 구현")
    en = "docs/tasks/cart/notes.en.md"
    write(project, en, f"# {TODAY} · 02 · DO 2 · Implementation")
    assert run(capsys, project, "check", "--json")["ok"]
    write(project, en, f"# {TODAY} · 02 · CHECK · Verification")
    issues = run(capsys, project, "check", "--json", code=1)["findings"]
    assert len(issues) == 2 and all("번역본" in f["message"] and "단계" in f["message"] for f in issues)


def test_pinned_050_keeps_stage_free_prefix_and_validation(tmp_path, capsys):
    archive = ROOT / "standard/versions/0.5.0"
    run(capsys, tmp_path, "init", "--name", "old", "--language", "mixed", "--kind", "cli", standard=archive)
    write(tmp_path, "docs/tasks/cart/plan.md", f"# {TODAY} · 01 · Cart")
    write(tmp_path, "docs/07-cart-plan-2.md", "# Reference")
    old = run(capsys, tmp_path, "workflow", "--tool", "claude", "--stage", "PLAN", "--json")
    assert old["version"] == "0.5.0" and old["work_documents"]["next_title_prefix"] == f"# {TODAY} · 02 · "
    assert old["work_documents"]["path"] == "docs/tasks/<task>/<stage>.md"
    assert run(capsys, tmp_path, "check", "--json")["ok"]


def test_pinned_060_preserves_original_guidance_and_project(tmp_path, capsys):
    archive = ROOT / "standard/versions/0.6.0"
    run(capsys, tmp_path, "init", "--name", "old", "--language", "mixed", "--kind", "cli", standard=archive)
    write(tmp_path, "docs/tasks/cart/do.md", f"# {TODAY} · 01 · DO · Cart")
    marker = yaml_io.load(tmp_path / ".standard/project.yaml")
    assert marker["standard_digest"] == "c32809495ad292618c773d4d3fdcbe74818d30659d76d39b4c7f04cb5830c5a3"

    def snapshot():
        return {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    before = snapshot()
    startup = hook(tmp_path, "session_start.py")
    context = (tmp_path / "docs/context/project-context.md").read_text(encoding="utf-8")
    for tool, lang in product(("codex", "claude"), ("ko", "en")):
        args = ("workflow", "--tool", tool, "--lang", lang, "--stage", "CHECK", "--json")
        view = run(capsys, tmp_path, *args)
        assert view == run(capsys, tmp_path, *args, standard=archive)
        assert view["version"] == "0.6.0" and Path(view["guide_root"]) == archive / "guides"
        assert view["work_documents"]["next_title_prefix"] == f"# {TODAY} · 02 · CHECK · "
        for text in (view["work_documents"]["instruction"], view["work_summary"]["used"],
                     view["work_summary"]["documents"], view["work_summary"]["next"]):
            assert text in startup and text in context
    assert "CHECK → DO → CHECK" not in startup + context
    assert run(capsys, tmp_path, "check", "--json")["ok"]
    assert snapshot() == before
