"""AC-02 — 표준 형식, 생성 본문, 포인터, 누락 진단이 같은 경로를 따른다."""
import copy
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from autodocs import cli
from autodocs.features import adopt, audit, init, layout, report
from autodocs.features.checks.docs import missing_sections
from autodocs.foundation import AutodocsError, ManifestInvalid, State
from autodocs.platform import fs, standard, yaml_io


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.fixture(scope="module")
def flat(manifest, tmp_path_factory):
    """기존 형식의 동일한 표준. 최상위 문서와 layers[].dir 중복도 복원한다."""
    model = copy.deepcopy(dict(manifest))
    base = tmp_path_factory.mktemp("flat")
    shutil.copytree(Path(model.pop("_dir")) / "templates", base / "templates")
    st = model["structure"]
    for key in ("readme", "changelog"):
        st["top_level"][model["docs"]["types"][key]["path"]] = {"requirement": "required"}
    for layer in st["layers"]:
        layer["dir"] = st["presets"]["generic"]["layer_dirs"][layer["id"]]
    yaml_io.dump(model, base / "manifest.yaml")
    return standard.load_manifest(base)


@pytest.mark.parametrize("preset,language,layer", [
    ("generic", "typescript", "src/features"),
    ("python-package", "python", "src/my_app/features"),
    ("dotnet-solution", "csharp", "src/MyApp.Features"),
    ("sveltekit", "typescript", "src/lib/features"),
])
@pytest.mark.parametrize("api,db", [(False, False), (True, False), (False, True), (True, True)])
def test_flat_and_split_parity(tmp_path, manifest, flat, profile, preset, language, layer, api, db):
    selected = replace(profile, name="my-app", language=language, layout_preset=preset, has_api=api, has_database=db)
    outputs, digests = [], []
    for name, model in (("flat", flat), ("split", manifest)):
        root = tmp_path / name
        root.mkdir()
        result = init.run(model, root, selected)
        tree = _tree(root)
        assert layer in tree and result.created[-1] == ".standard/project.yaml"
        assert set(tree) >= {"README.md", "docs/context/project-context.md", "CLAUDE.md", "AGENTS.md", "GEMINI.md"}
        assert not any("{" in p for p in tree)
        for flag, rel in ((api, "api/openapi.yaml"), (db, "database/database.md")):
            assert (f"docs/{rel}" in tree) == flag
            assert (f"](docs/{rel})".encode() in tree["README.md"]) == flag
            assert (f"](../{rel})".encode() in tree["docs/context/project-context.md"]) == flag
        before = audit.run(model, root)
        assert before.state is State.COMPLIANT and not before.findings
        shutil.rmtree(root / layer)
        (root / "README.md").unlink()
        wanted = {("C01", "README.md"), ("C04", layer)}
        for flag, rel in ((api, "docs/api/openapi.yaml"), (db, "docs/database/database.md")):
            if flag:
                (root / rel).unlink()
                wanted.add(("C02", rel))
        after = audit.run(model, root)
        assert {(f.check_id, f.path) for f in after.findings} == wanted
        # 지문은 파일 형식과 원본 바이트를 식별한다. 나머지 모든 마커 값과 출력은 같아야 한다.
        marker = yaml_io.loads(tree.pop(".standard/project.yaml").decode("utf-8"))
        digests.append(marker.pop("standard_digest"))
        outputs.append((result, tree, marker, report.json_str(before), report.json_str(after)))
    assert digests[0] != digests[1]
    assert outputs[0] == outputs[1]


def test_move_paths_across_generation_and_checks(tmp_path, manifest, profile):
    base = shutil.copytree(manifest["_dir"], tmp_path / "base")
    docs_path = base / "sections/docs.yaml"
    docs = yaml_io.load(docs_path)
    moved = {"readme": "docs/overview.md", "project_context": "guide/start.md",
             "api": "contracts/new api.yaml", "architecture": "guide/layers.md", "changelog": "news.md"}
    for key, path in moved.items():
        docs["types"][key]["path"] = path
    yaml_io.dump(docs, docs_path)
    model = standard.load_manifest(base)
    root = tmp_path / "project"
    root.mkdir()
    init.run(model, root, replace(profile, layout_preset="python-package"))
    tree = _tree(root)
    assert not {"README.md", "CHANGELOG.md", "docs/api/openapi.yaml", "docs/context/project-context.md"} & tree.keys()
    overview, context = tree["docs/overview.md"], tree["guide/start.md"]
    assert b"](../guide/start.md)" in overview and b"](../news.md)" in overview
    assert b"](layers.md)" in context and b"](../.standard/project.yaml)" in overview
    for text in (overview, context):
        assert b"](../contracts/new%20api.yaml)" in text and b"api/openapi.yaml" not in text
    for p in ("CLAUDE.md", "AGENTS.md", "GEMINI.md"):
        assert b"guide/start.md" in tree[p]
    assert not audit.run(model, root).findings
    (root / "AGENTS.md").write_text("docs/context/project-context.md", encoding="utf-8")
    for key in ("api", "readme", "project_context"):
        (root / moved[key]).unlink()
    assert {(f.check_id, f.path) for f in audit.run(model, root).findings} == {
        ("C01", moved["readme"]), ("C01", moved["project_context"]), ("C02", moved["api"]), ("C11", "AGENTS.md")
    }


def test_all_shipped_templates_have_declared_headings(manifest):
    docs = manifest["docs"]
    for key, spec in docs["types"].items():
        text = standard.template_path(manifest, spec["template"]).read_text(encoding="utf-8")
        assert not missing_sections(text, spec, docs["section_heading_depth"]), key


@pytest.mark.parametrize("command", ["init", "adopt"])
@pytest.mark.parametrize("case", ["heading", "pointer", "missing", "conflict", "parent"])
def test_preflight_leaves_existing_project_untouched(tmp_path, manifest, capsys, command, case):
    base = shutil.copytree(manifest["_dir"], tmp_path / "std")
    root = tmp_path / "project"
    root.mkdir()
    (root / "app.py").write_text("# existing", encoding="utf-8")
    before = _tree(root)
    if case == "heading":
        tpl = base / "templates/CHANGELOG.md"
        tpl.write_text("## Added\n## Changed\n", encoding="utf-8")
        expected = "Fixed"
    elif case == "pointer":
        (base / "templates/POINTER.md").write_text("old.md", encoding="utf-8")
        expected = "context_path"
    elif case == "missing":
        (base / "templates/architecture.md").unlink()
        expected = "templates/architecture.md"
    else:
        path = base / "sections/adapters.yaml"
        data = yaml_io.load(path)
        data["codex"]["pointer_file"] = "./README.md" if case == "conflict" else "docs/context"
        yaml_io.dump(data, path)
        expected = "충돌"
    code = cli.main(["--standard", str(base), "--root", str(root), command,
                     "--name", "demo", "--kind", "web", "--language", "typescript"])
    assert code == 2 and expected in capsys.readouterr().err
    assert _tree(root) == before


def test_recover_after_write_failure_then_keep_existing_profile(manifest, tmp_path, profile, monkeypatch):
    selected = replace(profile, layout_preset="python-package")
    write = fs.write_text

    def fail_plan(root, rel, text):
        if rel == manifest["compliance"]["adopt_plan"]:
            raise OSError("full")
        return write(root, rel, text)

    with monkeypatch.context() as patch:
        patch.setattr(fs, "write_text", fail_plan)
        with pytest.raises(AutodocsError, match="PROP-000.*full.*README"):
            adopt.run(manifest, tmp_path, selected)
    assert not (tmp_path / ".standard/project.yaml").exists()
    result, plan = adopt.run(manifest, tmp_path, selected)
    assert "README.md" in result.skipped and result.created == [plan, ".standard/project.yaml"]
    assert "src/demo/features/" in (tmp_path / plan).read_text(encoding="utf-8")
    before = _tree(tmp_path)
    (tmp_path / "docs/api/openapi.yaml").unlink()
    other = replace(profile, name="other", has_api=False, has_database=True)
    retry = init.run(manifest, tmp_path, other)
    assert retry.created == ["docs/api/openapi.yaml"] and retry.warnings
    assert _tree(tmp_path) == before


def test_single_layout_and_scan_per_command(manifest, tmp_path, profile, monkeypatch):
    calls = []
    for module, name in ((fs, "scan"), (layout, "resolve")):
        fn = getattr(module, name)

        def record(*args, original=fn, label=name, **kwargs):
            calls.append(label)
            return original(*args, **kwargs)

        monkeypatch.setattr(module, name, record)
    init.run(manifest, tmp_path, profile)
    assert calls == ["resolve"]
    calls.clear()
    adopt.run(manifest, tmp_path, profile)
    assert calls == ["scan", "resolve"]
    calls.clear()
    audit.run(manifest, tmp_path)
    assert calls == ["scan", "resolve"]


def test_inactive_docs_are_kept_but_not_linked(tmp_path, manifest, profile):
    api = tmp_path / "docs/api/openapi.yaml"
    api.parent.mkdir(parents=True)
    api.write_text("openapi: 3.1.0\ninfo: {}\npaths: {}\n", encoding="utf-8")
    before = api.read_bytes()
    init.run(manifest, tmp_path, replace(profile, has_api=False))
    assert api.read_bytes() == before
    for rel in ("README.md", "docs/context/project-context.md"):
        assert "openapi.yaml" not in (tmp_path / rel).read_text(encoding="utf-8")
    assert audit.run(manifest, tmp_path).ok


def test_preflight_and_c06_normalize_the_same_headings(tmp_path, manifest, profile):
    base = shutil.copytree(manifest["_dir"], tmp_path / "standard")
    tpl = base / "templates/README.md"
    text = tpl.read_text(encoding="utf-8").replace("## 프로젝트 목적", "## 1. **프로젝트 목적** — 개요")
    tpl.write_text(text, encoding="utf-8")
    model = standard.load_manifest(base)
    project = tmp_path / "project"
    project.mkdir()
    init.run(model, project, profile)
    assert not any(f.check_id == "C06" for f in audit.run(model, project).findings)
    readme = project / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8").replace("프로젝트 목적", "대상"), encoding="utf-8")
    assert [f.path for f in audit.run(model, project).findings if f.check_id == "C06"] == ["README.md"]


def test_adopt_plan_cannot_overwrite_the_marker(tmp_path, manifest, profile):
    model = copy.deepcopy(manifest)
    model["compliance"]["adopt_plan"] = model["compliance"]["marker"]["path"]
    with pytest.raises(ManifestInvalid, match="충돌"):
        adopt.run(model, tmp_path, profile)
    assert not list(tmp_path.iterdir())
