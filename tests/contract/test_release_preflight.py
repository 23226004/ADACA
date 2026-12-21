"""AC-02/04 — 패키징 전에 기본판과 이전 판의 실제 배포 입력을 대조한다."""
import shutil
import subprocess
import sys

import pytest

from autodocs.features import profile
from autodocs.foundation import AutodocsError, ManifestInvalid
from autodocs.platform import standard, versions, yaml_io
from tools import build_standard_index, verify_release

ARCHIVE = "versions/previous"


def archive(root):
    base = root / "standard"
    old = shutil.copytree(base, root / "old", ignore=shutil.ignore_patterns("versions"))
    shutil.copytree(root / "docs/guides", old / "guides")
    entry = yaml_io.load(old / "manifest.yaml")
    entry["standard"]["version"] = "previous"
    yaml_io.dump(entry, old / "manifest.yaml")
    (base / "versions").mkdir(exist_ok=True)
    return old.rename(base / ARCHIVE)


def save_index(root):
    # 결함을 넣은 뒤 지문도 갱신해 지문 불일치가 검사 누락을 가리지 않게 한다.
    base = root / "standard"
    ref = versions.fingerprint(standard.load_manifest(base / ARCHIVE))
    row = dict(edition=ref.edition, version=ref.version, digest=ref.digest, path=ARCHIVE)
    index = base / versions.INDEX
    rows = yaml_io.load(index)["versions"] if index.exists() else []
    yaml_io.dump({"versions": [*rows, row]}, index)
    return row


@pytest.mark.parametrize("previous", [False, True], ids=["default", "previous"])
@pytest.mark.parametrize("filename,token,expected", [
    ("CHANGELOG.md", "### Fixed", "Fixed"),
    ("database.md", "## ERD", "ERD"),
    ("adr.md", "## Decision", "Decision"),
    ("POINTER.md", "$context_path", "context_path"),
    ("proposal.md", "$date", "bad_variable"),
])
def test_invalid_template_blocks_release(release_root, previous, filename, token, expected):
    model = release_root / "standard"
    if previous:
        model = archive(release_root)
    path = model / "templates" / filename
    before = path.read_text(encoding="utf-8")
    assert token in before
    new = "$bad_variable" if token == "$date" else ""
    path.write_text(before.replace(token, new), encoding="utf-8")
    if previous:
        save_index(release_root)
    with pytest.raises(ManifestInvalid) as exc:
        verify_release.verify(release_root)
    message = str(exc.value)
    assert filename in message and expected in message
    field = "docs.pointer_template" if filename == "POINTER.md" else "docs.types."
    assert field in message
    meta = yaml_io.load(model / "manifest.yaml")["standard"]
    assert meta["edition"] in message and meta["version"] in message
    with pytest.raises(ManifestInvalid, match=expected):
        build_standard_index.build(release_root / "standard", [ARCHIVE] if previous else [])


def test_pointer_requires_an_actual_substitution_at_release(release_root):
    path = release_root / "standard/templates/POINTER.md"
    path.write_text("docs/context/project-context.md $$context_path", encoding="utf-8")
    with pytest.raises(ManifestInvalid, match="context_path"):
        verify_release.verify(release_root)
    path.write_text("${context_path}", encoding="utf-8")
    with pytest.raises(ManifestInvalid, match="summary_labels"):
        verify_release.verify(release_root)
    path.write_text("${context_path}\n${summary_labels}", encoding="utf-8")
    ref = versions.fingerprint(standard.load_manifest(release_root / "standard"))
    marker = release_root / ".standard/project.yaml"
    yaml_io.dump(profile.pinned(yaml_io.load(marker), ref), marker)
    assert verify_release.verify(release_root)["ko"]["workflow.check"]


def test_duplicate_index_rejected_before_build_and_reported_by_cli(release_root, capsys, monkeypatch):
    archive(release_root)
    row = save_index(release_root)
    index = release_root / "standard" / versions.INDEX
    yaml_io.dump({"versions": [row, row.copy()]}, index)
    before = index.read_bytes()
    monkeypatch.setattr(sys, "argv", ["verify_release", str(release_root)])
    assert verify_release.main() == 1
    output = capsys.readouterr().out
    assert "index.yaml" in output and "중복" in output and "previous" in output
    assert index.read_bytes() == before


@pytest.mark.parametrize("case,expected", [
    ("default", "중복"), ("marker", "marker.path"), ("unknown", "미등록"), ("guide", "가이드 누락"),
])
def test_generator_and_release_reject_same_archives(release_root, case, expected):
    base = release_root / "standard"
    old = archive(release_root)
    if case == "default":
        shutil.copyfile(base / "manifest.yaml", old / "manifest.yaml")
    elif case == "guide":
        (old / "guides/engineering-workflow.en.md").unlink()
    else:
        path = old / "sections/compliance.yaml"
        config = yaml_io.load(path)
        if case == "marker":
            config["marker"]["path"] = "changed/project.yaml"
        else:
            config["checks"][0]["name"] = "unknown"
        yaml_io.dump(config, path)
    save_index(release_root)
    with pytest.raises(ManifestInvalid, match=expected):
        build_standard_index.build(base, [ARCHIVE])
    with pytest.raises(ManifestInvalid, match=expected):
        verify_release.verify(release_root)


@pytest.mark.parametrize("field,value", [
    ("version", "wrong"), ("edition", "wrong"), ("digest", "0" * 64),
    ("digest", None), ("path", "../outside"), ("path", "."),
])
def test_index_must_match_the_archive(release_root, field, value):
    archive(release_root)
    row = save_index(release_root)
    if value is None:
        del row[field]
    else:
        row[field] = value
    yaml_io.dump({"versions": [row]}, release_root / "standard" / versions.INDEX)
    with pytest.raises(AutodocsError):
        verify_release.verify(release_root)


@pytest.mark.parametrize("rows", [None, {}, [None], [{"path": ARCHIVE}]])
def test_invalid_index_structure_is_rejected(release_root, rows):
    yaml_io.dump({"versions": rows}, release_root / "standard" / versions.INDEX)
    with pytest.raises(ManifestInvalid, match="index.yaml"):
        verify_release.verify(release_root)


def test_runtime_only_opens_requested_bundle(release_root):
    base = release_root / "standard"
    archive(release_root)
    row = save_index(release_root)
    other = dict(row, version="absent", path="versions/absent")
    yaml_io.dump({"versions": [row, other]}, base / versions.INDEX)
    _, ref = versions.resolve(standard.read_entry(base), versions.identity(row), row["digest"])
    assert ref.version == "previous"
    with pytest.raises(ManifestInvalid, match="absent"):
        verify_release.verify(release_root)


@pytest.mark.parametrize("foreign", [False, True])
def test_valid_index_checks_normalized_headings_and_distinct_editions(release_root, foreign):
    base = release_root / "standard"
    old = archive(release_root)
    meta = yaml_io.load(base / "manifest.yaml")
    if foreign:
        meta["standard"]["edition"] = "another-edition"
    else:
        meta["standard"]["version"] = "previous"
    yaml_io.dump(meta, old / "manifest.yaml")
    path = old / "templates/CHANGELOG.md"
    path.write_text(path.read_text(encoding="utf-8").replace("### Fixed", "### 3. **Fixed** — details"),
                    encoding="utf-8")
    paths = [row["path"] for row in versions.read_index(standard.load_manifest(base), optional=True).values()]
    index = build_standard_index.build(base, [*paths, ARCHIVE])
    yaml_io.dump(index, base / versions.INDEX)
    # The general resolver supports distinct identities. Distribution archives
    # must belong to their own edition, as already required by the package selector.
    if foreign:
        with pytest.raises(ManifestInvalid, match="보관본 경로 또는 배포판 불일치"):
            verify_release.verify(release_root)
    else:
        assert verify_release.verify(release_root)["ko"]["workflow.check"]
    selected, ref = versions.resolve(standard.read_entry(base), versions.identity(meta["standard"]), None)
    assert ref.digest == next(row["digest"] for row in index["versions"] if row["path"] == ARCHIVE)
    assert selected["standard"] == meta["standard"]


@pytest.mark.parametrize("target", ["wheel", "sdist"])
@pytest.mark.parametrize("case", ["valid", "heading", "duplicate"])
def test_build_hook_runs_before_artifact_creation(release_root, tmp_path, target, case):
    old = archive(release_root)
    if case == "heading":
        template = old / "templates/CHANGELOG.md"
        template.write_text(template.read_text(encoding="utf-8").replace("### Fixed", ""), encoding="utf-8")
    row = save_index(release_root)
    if case == "duplicate":
        yaml_io.dump({"versions": [row, row.copy()]}, release_root / "standard" / versions.INDEX)

    dest = tmp_path / "dist"
    result = subprocess.run([sys.executable, "-m", "hatchling", "build", "-t", target, "-d", str(dest)],
                            cwd=release_root, text=True, capture_output=True)
    artifacts = [p for p in dest.rglob("*") if p.is_file()]
    if case == "valid":
        assert result.returncode == 0, result.stderr
        artifact, = artifacts
        if target == "wheel":
            verify_release.verify_wheel(release_root, artifact, verify_release.verify(release_root))
        else:
            assert artifact.name.endswith(".tar.gz")
    else:
        assert result.returncode != 0 and not artifacts
        assert ("필수 제목 누락: Fixed" if case == "heading" else "중복") in result.stderr
