"""AC-04 — 프로젝트가 채택한 표준을 선택하고 손상·누락 시 판정 전에 멈춘다."""
import json
import shutil
from pathlib import Path

import pytest

from autodocs import cli
from autodocs.platform import fs, yaml_io

EDITION = yaml_io.load(Path(__file__).resolve().parents[2] / "standard/manifest.yaml")["standard"]["edition"]
OLD, NEW = "fixture-old", "fixture-new"
MARKER = ".standard/project.yaml"
ARGS = ["--name", "demo", "--kind", "web", "--language", "python", "--api"]


def run(capsys, base, root, command, *args, code=0):
    options = ARGS if command in ("init", "adopt") else ["--json"]
    status = cli.main(["--standard", str(base), "--root", str(root), command, *options, *args])
    out = capsys.readouterr()
    assert status == code, (out.out, out.err)
    if code == 2:
        assert not out.out and "internal error" not in out.err
        return out.err
    return json.loads(out.out) if command in ("audit", "check") else out.out


def tree(root):
    return {p.relative_to(root): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.fixture
def base(manifest, tmp_path):
    # 배포판의 실제 색인을 섞지 않고 두 시험 버전을 독립적으로 만든다.
    root = shutil.copytree(manifest["_dir"], tmp_path / "standard", ignore=shutil.ignore_patterns("versions"))
    entry = yaml_io.load(root / "manifest.yaml")
    entry["standard"].pop("supported_versions", None)
    entry["standard"]["version"] = OLD
    yaml_io.dump(entry, root / "manifest.yaml")
    return root


@pytest.fixture
def installed(base, manifest, tmp_path, capsys):
    shutil.copytree(Path(manifest["_dir"]).parent / "docs/guides", base / "guides")
    root = tmp_path / "project"
    root.mkdir()
    run(capsys, base, root, "init")
    current = run(capsys, base, root, "audit")
    old = tmp_path / "archive"
    shutil.copytree(base, old)
    old = old.rename(base / "archive")
    index = base / "versions/index.yaml"
    yaml_io.dump({"versions": [{"edition": EDITION, "version": OLD, "path": "archive"}]}, index)
    entry = yaml_io.load(base / "manifest.yaml")
    entry["standard"]["version"] = NEW
    entry["scan"]["skip_dirs"].append("docs")
    entry["project_profile"]["schema"]["kind"]["values"].remove("web")
    yaml_io.dump(entry, base / "manifest.yaml")
    docs = yaml_io.load(base / "sections/docs.yaml")
    docs["types"]["readme"]["path"] = "overview.md"
    yaml_io.dump(docs, base / "sections/docs.yaml")
    return base, root, old, current


def test_exact_selection_in_all_commands(installed, capsys):
    base, root, old, current = installed
    marker = yaml_io.load(root / MARKER)
    assert marker["standard_edition"] == EDITION and marker["standard_version"] == OLD
    assert len(bytes.fromhex(marker["standard_digest"])) == 32
    assert current["state"] == "compliant" and not current["findings"]
    assert run(capsys, base, root, "audit") == run(capsys, base, root, "check") == current
    before = tree(root)
    for command in ("init", "adopt"):
        (root / "README.md").unlink()
        run(capsys, base, root, command)
        assert (root / "README.md").read_bytes() == before[Path("README.md")]
        assert (root / MARKER).read_bytes() == before[Path(MARKER)]
        assert not (root / "overview.md").exists()
    (root / "docs/api/openapi.yaml").unlink()
    assert run(capsys, base, root, "check", code=1) == run(capsys, old, root, "check", code=1)


@pytest.mark.parametrize("command", ["init", "adopt", "audit", "check"])
@pytest.mark.parametrize("rel", ["versions/index.yaml", "archive/manifest.yaml",
                                  "archive/sections/docs.yaml", "archive/templates/README.md"])
def test_unavailable_or_modified_standard_stops_before_scan(installed, capsys, monkeypatch, command, rel):
    base, root, _, current = installed
    target = base / rel
    content = target.read_bytes()
    if rel == "versions/index.yaml":
        target.unlink()
    else:
        target.write_bytes(content + b"\n# changed\n")
    before = tree(root)
    with monkeypatch.context() as patch:
        patch.setattr(fs, "scan", lambda *_: pytest.fail("scanned before resolving standard"))
        flags = ("--override", "test") if command == "check" else ()
        error = run(capsys, base, root, command, *flags, code=2)
    assert EDITION in error and OLD in error and "--standard" in error
    assert tree(root) == before
    target.write_bytes(content)
    assert run(capsys, base, root, "check") == current


def test_default_digest_covers_guides_but_not_catalog_or_previous_versions(base, tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    guide = base / "guides/guide.md"
    guide.parent.mkdir(exist_ok=True)
    guide.write_text("guide", encoding="utf-8")
    run(capsys, base, project, "adopt")
    before = tree(project)
    initial = run(capsys, base, project, "audit")
    yaml_io.dump({"versions": []}, base / "versions/index.yaml")
    yaml_io.dump({"version": 1}, base / "versions/other/manifest.yaml")
    (base / "digest.sha256").write_text("ignored", encoding="utf-8")
    assert run(capsys, base, project, "check") == initial
    guide.write_text("changed", encoding="utf-8")
    assert "standard_digest" in run(capsys, base, project, "check", "--override", "reason", code=2)
    assert tree(project) == before
    guide.write_text("guide", encoding="utf-8")
    assert run(capsys, base, project, "check") == initial


def test_legacy_marker_is_not_rewritten(installed, capsys):
    base, root, old, current = installed
    data = yaml_io.load(root / MARKER)
    del data["standard_edition"], data["standard_digest"]
    yaml_io.dump(data, root / MARKER)
    before = tree(root)
    assert run(capsys, base, root, "check") == current
    run(capsys, base, root, "init")
    assert tree(root) == before
    old.rename(base / "moved")
    assert OLD in run(capsys, base, root, "audit", code=2)
    assert run(capsys, base / "moved", root, "check") == current


@pytest.mark.parametrize("bad", [
    b"\xff", b"[]", b"standard_version: []", b"standard_version: fixture-old\nstandard_version: fixture-new",
    b"standard_version: fixture-old\nstandard_edition: []", b"standard_version: fixture-old\nstandard_digest: false",
])
def test_invalid_marker_is_project_input_not_a_missing_standard(installed, capsys, bad):
    base, root, _, _ = installed
    (root / MARKER).write_bytes(bad)
    before = tree(root)
    report = run(capsys, base, root, "audit")
    assert report == run(capsys, base, root, "check", code=1)
    assert report["state"] == "partial"
    assert [(f["check_id"], f["path"]) for f in report["findings"]] == [("C00", MARKER)]
    for cmd in ("init", "adopt"):
        run(capsys, base, root, cmd, code=2)
    assert tree(root) == before


@pytest.mark.parametrize("case", ["edition", "version", "duplicate", "escape", "wrong_bundle",
                                  "marker_move", "digest", "invalid_format"])
def test_index_rejects_ambiguous_incorrect_or_unsafe_entries(installed, capsys, case):
    base, root, old, _ = installed
    path = base / "versions/index.yaml"
    index = yaml_io.load(path)
    item = index["versions"][0]
    if case in ("edition", "version"):
        item[case] = "other"
    elif case == "duplicate":
        index["versions"].append(dict(item))
    elif case == "escape":
        item["path"] = "../archive"
        old.rename(root.parent / "archive")
    elif case == "digest":
        item["digest"] = "0" * 64
    elif case == "marker_move":
        section = old / "sections/compliance.yaml"
        data = yaml_io.load(section)
        data["marker"]["path"] = "different/project.yaml"
        yaml_io.dump(data, section)
    else:
        entry = yaml_io.load(old / "manifest.yaml")
        if case == "wrong_bundle":
            entry["standard"]["version"] = "9.9.9"
        else:
            entry["schema_version"] = 555
        yaml_io.dump(entry, old / "manifest.yaml")
    yaml_io.dump(index, path)
    before = tree(root)
    error = run(capsys, base, root, "check", "--override", "skip", code=2)
    assert EDITION in error and OLD in error and "--standard" in error
    assert tree(root) == before


def test_index_generator_and_old_marker_integrity(installed, capsys):
    from autodocs.foundation import ManifestInvalid
    from tools.build_standard_index import build
    base, root, old, current = installed
    with pytest.raises(ManifestInvalid, match="중복"):
        build(base, ["archive", "./archive"])
    index = build(base, ["archive"])
    yaml_io.dump(index, base / "versions/index.yaml")
    marker = yaml_io.load(root / MARKER)
    assert index["versions"][0]["digest"] == marker.pop("standard_digest")
    yaml_io.dump(marker, root / MARKER)
    assert run(capsys, base, root, "audit") == current
    (old / "templates/POINTER.md").write_text("modified", encoding="utf-8")
    assert "지문" in run(capsys, base, root, "check", code=2)


def test_marker_is_read_once_before_selected_scan(installed, capsys, monkeypatch):
    base, root, _, _ = installed
    original = Path.read_bytes
    scan = fs.scan
    calls = []

    def read(path):
        if path == root / MARKER:
            calls.append("marker")
        return original(path)

    def walk(directory, policy):
        assert "docs" not in policy["skip_dirs"]
        calls.append("scan")
        return scan(directory, policy)

    monkeypatch.setattr(Path, "read_bytes", read)
    monkeypatch.setattr(fs, "scan", walk)
    for cmd in ("audit", "check", "init", "adopt"):
        calls.clear()
        run(capsys, base, root, cmd)
        assert calls == (["marker"] if cmd == "init" else ["marker", "scan"])


def test_pinned_version_is_independent_of_unselected_rules(installed, capsys):
    base, root, old, current = installed
    (base / "sections/docs.yaml").write_text("types: [", encoding="utf-8")
    assert run(capsys, base, root, "check") == current
    (old / "sections/docs.yaml").write_text("types: [", encoding="utf-8")
    assert "docs.yaml" in run(capsys, base, root, "check", code=2)


def test_pre_split_standard_and_marker(base, tmp_path, capsys):
    old = base / "versions/old"
    shutil.copytree(base / "templates", old / "templates")
    model = yaml_io.load(base / "manifest.yaml")
    model.pop("schema_version")
    model["standard"].pop("edition")
    for field in ("standard_digest", "standard_edition"):
        del model["project_profile"]["schema"][field]
    for key, rel in model.pop("sections").items():
        model[key] = yaml_io.load(base / rel)
    yaml_io.dump(model, old / "manifest.yaml")
    root = tmp_path / "project"
    root.mkdir()
    run(capsys, old, root, "init")
    legacy = yaml_io.load(root / MARKER)
    del legacy["standard_edition"], legacy["standard_digest"]
    yaml_io.dump(legacy, root / MARKER)
    before = tree(root)
    original = run(capsys, old, root, "check")
    entry = yaml_io.load(base / "manifest.yaml")
    entry["standard"]["edition"] = "adaca"  # 단일 파일의 기본 배포판
    entry["standard"]["version"] = NEW
    yaml_io.dump(entry, base / "manifest.yaml")
    yaml_io.dump({"versions": [{"edition": "adaca", "version": OLD, "path": "versions/old"}]},
                 base / "versions/index.yaml")
    assert run(capsys, base, root, "check") == original
    assert tree(root) == before


@pytest.mark.skipif(__import__("os").name == "nt", reason="심링크 생성 권한")
def test_index_cannot_follow_an_external_directory(installed, capsys):
    base, root, old, _ = installed
    external = old.rename(root.parent / "outside")
    old.symlink_to(external, target_is_directory=True)
    assert "root 밖" in run(capsys, base, root, "audit", code=2)


def test_existing_invalid_marker_never_becomes_a_new_project(installed, capsys):
    base, root, _, _ = installed
    (root / MARKER).unlink()
    (root / MARKER).mkdir()
    state = run(capsys, base, root, "check", code=1)
    assert state["state"] == "partial" and state["findings"][0]["check_id"] == "C00"
    run(capsys, base, root, "adopt", code=2)
    assert (root / MARKER).is_dir()
