"""ADR-001 — 실제 배포본의 지원 지문, 자체 마커, 사용자 프로젝트의 전환·복구 계약."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from autodocs import cli
from autodocs.features import profile
from autodocs.foundation import ManifestInvalid
from autodocs.platform import standard, versions, yaml_io
from tools import build_standard_index, prepare_edition, verify_release

ROOT = Path(__file__).resolve().parents[2]
MARKER = ".standard/project.yaml"
PR5 = "24b58d1eb6e36431b0ffc47f63858f5752296bd0791b36d15f1f6c669c155907"
PR4 = "d95fd709698675cf18ffa558f4c710041dc9395dc37c3570425a0584ffdfd97f"
ARGS = ["--name", "sample", "--kind", "service", "--language", "python", "--api", "--db"]


def run(capsys, base, root, op, *args, code=0):
    status = cli.main(["--standard", str(base), "--root", str(root), op, *args])
    out = capsys.readouterr()
    assert status == code, (out.out, out.err)
    if code == 2:
        assert not out.out and "--standard" in out.err and "internal error" not in out.err
        return out.err
    return json.loads(out.out) if "--json" in args else out.out


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


def test_current_checkout_and_new_project_use_default(capsys, tmp_path):
    base = ROOT / "standard"
    model = standard.load_manifest(base)
    ref = versions.fingerprint(model)
    assert yaml_io.load(base / "manifest.yaml")["schema_version"] == 2
    assert yaml_io.load(ROOT / MARKER).items() >= profile.pinned({}, ref).items()
    for root in (ROOT, tmp_path):
        if root == tmp_path:
            run(capsys, base, root, "init", *ARGS)
            assert yaml_io.load(root / MARKER).items() >= profile.pinned({}, ref).items()
        flow = run(capsys, base, root, "workflow", "--tool", "codex", "--json")
        assert (flow["edition"], flow["version"]) == (ref.edition, ref.version)
        assert Path(flow["guide_root"]) == ROOT / "docs/guides"
    entries = versions.read_index(model, optional=True)
    if ref.edition == "adaca":
        assert model["standard"]["supported_versions"]["0.1.0"] == PR5
        assert entries["adaca", "0.1.0"]["digest"] == PR5
    else:
        assert all(key[0] == ref.edition for key in entries)
        assert PR5 not in model["standard"].get("supported_versions", {}).values()


def test_old_checkout_pin_is_valid_for_a_project_but_not_for_release(upstream, capsys):
    base, archive = upstream
    root = base.parent
    old = versions.fingerprint(standard.load_manifest(archive))
    yaml_io.dump(profile.pinned(yaml_io.load(root / MARKER), old), root / MARKER)
    run(capsys, base, root, "init", *ARGS)  # 배포 입력 사본에 빠진 프로젝트 디렉터리·문서만 생성
    assert run(capsys, base, root, "check", "--json")["state"] == "compliant"
    assert run(capsys, base, root, "workflow", "--tool", "codex", "--json")["version"] == old.version
    with pytest.raises(ManifestInvalid, match="자체 마커 standard_version"):
        verify_release.verify(root)


def test_030_pins_keep_their_original_session_and_workflow(upstream, tmp_path, capsys):
    base, _ = upstream
    archive = base / "versions/0.3.0"
    root = tmp_path / "pinned"
    root.mkdir()
    run(capsys, archive, root, "init", *ARGS)
    before = tree(root)
    assert yaml_io.load(root / MARKER)["standard_digest"] == (
        "1e28bbb169f12e98a573e5905d4a443c101994b1380d15af4c4d45ece3fcc5e4")
    for tool in ("codex", "claude"):
        view = run(capsys, base, root, "workflow", "--tool", tool, "--json")
        assert view["version"] == "0.3.0" and "work_summary" not in view
        assert Path(view["guide_root"]) == archive / "guides"
    hook = subprocess.check_output([sys.executable, str(ROOT / "hooks/session_start.py")],
                                   input=json.dumps({"cwd": str(root)}), text=True)
    assert "adaca 0.3.0" in hook and "workflow.work_summary" not in hook
    assert run(capsys, base, root, "check", "--json")["ok"] and tree(root) == before


def test_020_projects_keep_their_own_workflow(upstream, tmp_path, capsys):
    base, _ = upstream
    archive = base / "versions/0.2.0"
    root = tmp_path / "pinned"
    root.mkdir()
    run(capsys, archive, root, "init", *ARGS)
    before = tree(root)
    assert yaml_io.load(root / MARKER)["standard_digest"] == (
        "319f38461b9c13b3e0edadec81815f4a918d5abce4fef30b04a13ed28a3a326e")
    for tool in ("codex", "claude"):
        flow = run(capsys, base, root, "workflow", "--tool", tool, "--json")
        assert flow["version"] == "0.2.0" and Path(flow["guide_root"]) == archive / "guides"
        assert "overengineering" not in json.dumps(flow)
        assert cli.main(["--standard", str(base), "--root", str(root), "workflow",
                         "--tool", tool, "--context", "overengineering"]) == 2
        assert "overengineering" in capsys.readouterr().err
    assert run(capsys, base, root, "check", "--json")["state"] == "compliant"
    assert tree(root) == before


@pytest.mark.parametrize("field,value", [
    ("standard_version", "older"), ("standard_digest", "a" * 64),
    ("standard_edition", "wrong"), ("standard_digest", None), ("missing", None),
])
def test_release_requires_own_complete_pin(release_root, field, value):
    path = release_root / MARKER
    marker = yaml_io.load(path)
    if field == "missing":
        path.unlink()
    else:
        if value is None:
            del marker[field]
        else:
            marker[field] = value
        yaml_io.dump(marker, path)
    with pytest.raises(ManifestInvalid, match="자체 마커"):
        verify_release.verify(release_root)


def test_candidate_keeps_downstream_profile(release_root, tmp_path):
    source = release_root / MARKER
    original = dict(yaml_io.load(source), name="custom", has_database=True, custom_option="keep")
    yaml_io.dump(original, source)
    before = source.read_bytes()
    out = tmp_path / "candidate"
    shutil.copytree(release_root / "standard", out / "standard", ignore=shutil.ignore_patterns("versions"))
    shutil.copytree(release_root / "docs/guides", out / "standard/guides")
    entry = yaml_io.load(out / "standard/manifest.yaml")
    entry["standard"].pop("supported_versions", None)
    entry["standard"]["edition"] = "local-edition"
    yaml_io.dump(entry, out / "standard/manifest.yaml")
    prepare_edition.write_candidate_marker(release_root, out)
    ref = versions.fingerprint(standard.load_manifest(out / "standard"))
    assert yaml_io.load(out / MARKER) == profile.pinned(original, ref)
    assert source.read_bytes() == before
    with pytest.raises(ManifestInvalid, match="충돌"):
        prepare_edition.write_candidate_marker(release_root, out)


@pytest.fixture
def upstream(release_root):
    base = release_root / "standard"
    model = standard.load_manifest(base)
    if model["standard"]["edition"] != "adaca":
        pytest.skip("PR #5는 원본 배포판에서만 동봉한다")
    row = versions.read_index(model)["adaca", "0.1.0"]
    assert row["digest"] == PR5
    return base, base / row["path"]


@pytest.mark.parametrize("defect", ["index", "bundle", "rehashed"])
def test_promised_archive_cannot_disappear_or_be_reissued(upstream, defect):
    base, archive = upstream
    if defect == "index":
        (base / versions.INDEX).unlink()
    elif defect == "bundle":
        (base / "versions").rename(base.parent / "removed")
    else:
        page = archive / "guides/engineering-workflow.md"
        page.write_bytes(page.read_bytes() + b"\n")
        index = yaml_io.load(base / versions.INDEX)
        changed = versions.fingerprint(standard.load_manifest(archive))
        for row in index["versions"]:
            if row["digest"] == PR5:
                row["digest"] = changed.digest
        yaml_io.dump(index, base / versions.INDEX)
        with pytest.raises(ManifestInvalid, match="supported_versions"):
            build_standard_index.build(base, [row["path"] for row in index["versions"]])
        # 구형 마커에 지문이 없어도 현재 배포판이 약속한 보관본과 달라지면 거부한다.
        with pytest.raises(ManifestInvalid, match="supported_versions"):
            versions.resolve(standard.read_entry(base), ("adaca", "0.1.0"), None)
    with pytest.raises(ManifestInvalid, match="지원 버전 누락|supported_versions"):
        verify_release.verify(base.parent)


def test_pinned_and_legacy_projects_keep_earlier_guides(upstream, tmp_path, capsys):
    base, archive = upstream
    root = tmp_path / "existing"
    root.mkdir()
    run(capsys, archive, root, "init", *ARGS)
    marker = yaml_io.load(root / MARKER)
    assert marker["standard_digest"] == PR5
    baseline = run(capsys, archive, root, "check", "--json")
    for legacy in (False, True):
        if legacy:
            del marker["standard_digest"], marker["standard_edition"]
            yaml_io.dump(marker, root / MARKER)
        before = tree(root)
        assert run(capsys, base, root, "check", "--json") == baseline
        flow = run(capsys, base, root, "workflow", "--tool", "claude", "--json")
        assert flow["version"] == "0.1.0" and Path(flow["guide_root"]) == archive / "guides"
        run(capsys, base, root, "init", *ARGS)
        assert tree(root) == before
    yaml_io.dump(dict(marker, standard_edition="adaca", standard_digest=PR4), root / MARKER)
    before = tree(root)
    error = run(capsys, base, root, "check", "--override", "retry", code=2)
    assert PR4 in error and PR5 in error and tree(root) == before


def test_explicit_migration_and_rollback_in_a_copy(upstream, tmp_path, capsys):
    base, archive = upstream
    old, new = tmp_path / "existing", tmp_path / "new"
    for root, source in ((old, archive), (new, base)):
        root.mkdir()
        run(capsys, source, root, "init", *ARGS)
        (root / "src/sample/features/custom.py").write_bytes(b"KEEP = 1\n")
        with (root / "README.md").open("ab") as f:
            f.write(b"\nLocal notes\n")
    snapshot = tree(old)
    expected = run(capsys, base, old, "check", "--json")
    trial = shutil.copytree(old, tmp_path / "trial")
    ref = versions.fingerprint(standard.load_manifest(base))
    yaml_io.dump(profile.pinned(yaml_io.load(trial / MARKER), ref), trial / MARKER)
    assert run(capsys, base, trial, "check", "--json") == expected
    labels = {"README.md", "docs/context/project-context.md", "docs/requirements/requirements.md",
              "docs/architecture/architecture.md", "docs/database/database.md"}
    previous = b"AI Harness Engineering Standard v0.1.0"
    current = f"AI Harness Engineering Standard v{ref.version}".encode()
    for name in labels:
        path = trial / name
        assert path.read_bytes().count(previous) == 1
        path.write_bytes(path.read_bytes().replace(previous, current))
    migrated = tree(trial)
    assert {k for k in snapshot if migrated[k] != snapshot[k]} == labels | {MARKER}
    fresh = tree(new)
    assert migrated.keys() == fresh.keys()
    # 마커만 옮기면 사용자 문서에는 새 요약 지시가 없다. 기존 내용은 그대로 두고
    # 신규 템플릿에서 추가된 요약 구간만 검토해 복사한 뒤 다시 비교한다.
    pointers = {"AGENTS.md", "CLAUDE.md", "GEMINI.md"}
    context = "docs/context/project-context.md"
    for name in pointers | {context}:
        source = (new / name).read_text(encoding="utf-8")
        path = trial / name
        original = path.read_text(encoding="utf-8")
        boundary = "\n## 용어집" if name == context else "\n작업 절차"
        before, separator, after = original.partition(boundary)
        assert separator and source.startswith(before) and source.endswith(separator + after)
        block = source[len(before):-len(separator + after)]
        if name == context:
            assert block.startswith("\n### 작업 요약\n") and "workflow.work_summary" in block
        else:
            assert "project-context.md#작업-요약" in block and "✅ 적용" in block
        path.write_text(before + block + separator + after, encoding="utf-8")
    upgraded = tree(trial)
    assert {k for k in fresh if fresh[k] != upgraded[k]} == {"CHANGELOG.md"}
    assert run(capsys, base, trial, "check", "--json") == expected
    for name in labels | pointers | {MARKER}:
        shutil.copyfile(old / name, trial / name)
    assert tree(trial) == snapshot == tree(old)
    assert run(capsys, base, trial, "check", "--json") == expected
