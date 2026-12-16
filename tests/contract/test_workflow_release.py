"""AC-05/06 — 동일한 안내, 업무 증거의 한계, 실제 배포 파일을 검증한다."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from autodocs.features import workflow
from autodocs.foundation import ManifestInvalid
from autodocs.platform import guides, standard, versions, yaml_io
from tools import prepare_edition, verify_release as release

ROOT = Path(__file__).resolve().parents[2]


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
    ("skills/standard-workflow/SKILL.md", "workflow --tool claude", "workflow --tool other"),
    ("commands/std-init.md", "name: std-init", "name: init"),
    ("hooks/hooks.json", "session_start.py", "unknown.py"),
    ("hooks/hooks.json", "Edit(docs/**/*.md)", "Write(docs/**/*.md)"),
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
