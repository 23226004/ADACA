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
from tools import verify_release as release

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def copy(tmp_path):
    root = tmp_path / "copy"
    for folder in ("standard", "docs/guides", "adapters", "skills", "commands", "bin", "hooks", ".claude-plugin"):
        shutil.copytree(ROOT / folder, root / folder)
    for name in ("pyproject.toml", "README.md", "install.sh", "install.ps1"):
        shutil.copy2(ROOT / name, root / name)
    return root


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
def test_invalid_definitions_fail_before_use(copy, case):
    path = copy / "standard/sections/workflow.yaml"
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
        standard.load_manifest(copy / "standard")


@pytest.mark.parametrize("case", ["file", "anchor", "duplicate", "link", "parity"])
def test_missing_guidance_is_unverified_and_blocks_release(copy, case):
    page = copy / "docs/guides/applying-engineering-principles.en.md"
    if case == "file":
        page.unlink()
    else:
        text = release.read(page)
        text = {"anchor": text.replace("review.retry.check", "review.retry.bad"),
                "duplicate": text + '\n<a id="review.retry"></a>duplicate',
                "link": text.replace("#principle.data", "#principle.absent", 1),
                "parity": text.replace("review.plan.measurement", "review.plan.changed")}[case]
        page.write_text(text, encoding="utf-8")
    result = workflow.describe(standard.load_manifest(copy / "standard"), "claude", "ko", "retry")
    assert result["assessment"] == "unverified" and result["diagnostic"] and not result["stages"]
    with pytest.raises(ManifestInvalid):
        release.verify(copy)


def test_source_and_archived_guides_have_same_identity(copy, tmp_path):
    archive = shutil.copytree(copy / "standard", tmp_path / "old")
    shutil.copytree(copy / "docs/guides", archive / "guides")
    model = standard.load_manifest(archive)
    ref = versions.fingerprint(model)
    assert ref == versions.fingerprint(standard.load_manifest(copy / "standard"))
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
])
def test_only_changed_distribution_fails(copy, name, old, new, monkeypatch, capsys):
    file, = copy.glob(name)
    file.write_text(release.read(file).replace(old, new, 1), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["verify_release", str(copy), str(ROOT)])
    assert release.main() == 1
    output = capsys.readouterr().out
    assert f"FAIL {copy}" in output and f"PASS {ROOT}" in output
