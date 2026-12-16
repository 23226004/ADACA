"""형식 2의 참조 경계와 기존 단일 파일의 중복 선언 호환성."""
import copy
import os
import shutil

import pytest

from autodocs import cli
from autodocs.foundation import ManifestInvalid
from autodocs.platform import standard, yaml_io


@pytest.fixture
def base(manifest, tmp_path):
    return shutil.copytree(manifest["_dir"], tmp_path / "standard")


def test_load_each_section_once(base, monkeypatch):
    entry = yaml_io.load(base / "manifest.yaml")
    entry["standard"]["version"] = "split-test"
    yaml_io.dump(entry, base / "manifest.yaml")
    calls = []
    read = standard.load

    def record(path, **kwargs):
        calls.append(path.relative_to(base).as_posix())
        return read(path, **kwargs)

    monkeypatch.setattr(standard, "load", record)
    model = standard.load_manifest(base)
    keys = {"docs", "structure", "workflow", "adapters", "compliance"}
    assert set(model) == keys | {"standard", "project_profile", "scan", "_dir"}
    assert len(calls) == 6 and set(calls) == {"manifest.yaml"} | {f"sections/{k}.yaml" for k in keys}
    assert model["standard"]["version"] == "split-test"
    assert "README.md" not in model["structure"]["top_level"]
    assert all("dir" not in layer for layer in model["structure"]["layers"])


@pytest.mark.parametrize("bad", [None, [], {"": "a" * 64}, {"old": 42}, {"old": "bad"}, {"old": "A" * 64}])
def test_invalid_support_declaration(base, bad):
    path = base / "manifest.yaml"
    entry = yaml_io.load(path)
    entry["standard"]["supported_versions"] = bad
    yaml_io.dump(entry, path)
    with pytest.raises(ManifestInvalid, match="supported_versions"):
        standard.load_manifest(base)


def test_default_cannot_be_its_own_archive(base):
    path = base / "manifest.yaml"
    entry = yaml_io.load(path)
    entry["standard"]["supported_versions"] = {entry["standard"]["version"]: "a" * 64}
    yaml_io.dump(entry, path)
    with pytest.raises(ManifestInvalid, match="supported_versions"):
        standard.load_manifest(base)


@pytest.mark.parametrize("change", [
    lambda m: m.update(schema_version=2.0),
    lambda m: m.update(schema_version=True),
    lambda m: m.pop("schema_version"),
    lambda m: m.update(docs={}),
    lambda m: m.update(sections=[]),
    lambda m: m["sections"].pop("adapters"),
    lambda m: m["sections"].update(unexpected="extra.yaml"),
    lambda m: m["sections"].update(docs=None),
    lambda m: m["sections"].update(docs="../other.yaml"),
    lambda m: m["sections"].update(docs="/tmp/docs.yaml"),
    lambda m: m["sections"].update(docs="sections"),
    lambda m: m["sections"].update(docs="missing.yaml"),
    lambda m: m["sections"].update(docs="manifest.yaml"),
    lambda m: m["sections"].update(workflow="./sections/docs.yaml"),
])
def test_reject_invalid_reference(base, change):
    path = base / "manifest.yaml"
    raw = yaml_io.load(path)
    change(raw)
    yaml_io.dump(raw, path)
    with pytest.raises(ManifestInvalid, match="manifest.yaml"):
        standard.load_manifest(base)


@pytest.mark.parametrize("text", [
    "workflow: {task_start: []}", "sections: {docs: more.yaml}", "[]", "a: 1\na: 2", "",
])
def test_invalid_section_reports_real_source(base, text):
    (base / "sections/workflow.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(ManifestInvalid, match="sections/workflow.yaml"):
        standard.load_manifest(base)


@pytest.mark.skipif(os.name == "nt", reason="심링크 생성 권한")
def test_section_symlink_cannot_leave_root(base, tmp_path):
    dest = tmp_path / "external.yaml"
    path = base / "sections/docs.yaml"
    path.rename(dest)
    path.symlink_to(dest)
    with pytest.raises(ManifestInvalid, match="sections.docs"):
        standard.load_manifest(base)


@pytest.mark.parametrize("command", ["init", "adopt", "audit", "check"])
@pytest.mark.parametrize("section,bad_key", [("docs", "types.api.when"), ("compliance", "C01")])
def test_split_validation_reports_source_before_execution(base, tmp_path, capsys, command, section, bad_key):
    path = base / f"sections/{section}.yaml"
    data = yaml_io.load(path)
    if section == "docs":
        data["types"]["api"]["when"] = "project_profile.has_ap1 == true"
    else:
        data["checks"][0]["name"] = "no_such_check"
    yaml_io.dump(data, path)
    project = tmp_path / "project"
    project.mkdir()
    args = ["--root", str(project), "--standard", str(base), command]
    if command in ("init", "adopt"):
        args.extend(["--name", "demo", "--kind", "web", "--language", "python"])
    assert cli.main(args) == 2
    output = capsys.readouterr()
    assert not output.out and path.name in output.err and bad_key in output.err
    assert not list(project.iterdir())


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("kind", ["doc", "layer"])
def test_duplicate_paths_report_both_declarations(base, manifest, split, kind):
    if split:
        path = base / "sections/structure.yaml"
        data = st = yaml_io.load(path)
    else:
        path = base / "manifest.yaml"
        data = copy.deepcopy(dict(manifest))
        data.pop("_dir")
        st = data["structure"]
    if kind == "doc":
        st["top_level"]["./README.md"] = {"requirement": "required" if split else "optional"}
        keys = ["structure.top_level", "docs.types.readme.path"]
    else:
        st["layers"][0]["dir"] = "src/foundation" if split else "src/other"
        keys = ["structure.layers[L0].dir", "structure.presets.generic.layer_dirs.L0"]
    yaml_io.dump(data, path)
    with pytest.raises(ManifestInvalid) as exc:
        standard.load_manifest(base)
    assert all(k in str(exc.value) for k in keys)
