"""ADR-007. Exercise both verification paths without using the generator as the oracle."""
import json
import shutil
import subprocess

import pytest

from autodocs.foundation import ManifestInvalid
from tests.contract.test_edition_inputs import repos, run_review
from tests.contract.test_release_candidate import commit, git
from tools import prepare_edition as pe, release_files

INDEX = "tools/build_standard_index.py"
PAIR = ("tools/edition_inputs.py", "tools/edition_versions.py")
RECEIPT = "tools/release-baseline.json"
NEW = "tools/unlisted.py"
EXTRAS = (NEW, "tools/sub/new.py", "tools/notes.txt", "tools/sub/release-baseline.json",
          "tools/__pycache__/fixture.pyc")
# Deliberately independent of BUILD and the production selector.
ENGINE = {"tools/" + name + ".py" for name in (
    "artifact_versions", "package_checks", "release_files", "supply_history", "supply_ledger", "verify_release")}
REPOSITORY = {"tools/" + name + ".py" for name in (
    "atomic_output", "build_standard_index", "check_upgrade", "install_paths", "manage_supply",
    "prepare_edition", "release_candidate")}


@pytest.fixture(scope="module")
def legacy(repos, tmp_path_factory):
    source, base, db, plan = repos
    folder = tmp_path_factory.mktemp("legacy-tools")
    old = shutil.copytree(source, folder / "source")
    target = shutil.copytree(base, folder / "base")
    for tree in (old, target):
        for name in PAIR:
            (tree / name).unlink()
    review = dict(plan, source=dict(plan["source"], commit=commit(old)),
                  target=dict(plan["target"], base_sha=commit(target)))
    return old, target, db, review


def check_tools(source, plan, out, expected):
    ref = plan["source"]["commit"]
    paths = set(git(source, "ls-tree", "-r", "--name-only", ref, "--", "tools").splitlines())
    assert paths == expected | {RECEIPT}
    assert {p.relative_to(out).as_posix() for p in (out / "tools").rglob("*") if p.is_file()} == paths
    for name in sorted(expected):
        raw = subprocess.check_output(["git", "-C", source, "show", ref + ":" + name])
        mode = git(source, "ls-tree", ref, "--", name).split()[0]
        assert raw == (out / name).read_bytes()
        assert mode == ("100755" if (out / name).stat().st_mode & 0o111 else "100644")
    assert (out / RECEIPT).read_bytes() != (source / RECEIPT).read_bytes()
    rows = release_files.inventory(out)
    assert {k: row["role"] for k, row in rows.items() if k.startswith("tools/")} == {
        **dict.fromkeys(ENGINE, "engine"), RECEIPT: "receipt"}


@pytest.mark.parametrize("old_source,old_base", [(True, True), (False, False), (False, True)])
def test_pinned_source_selects_helpers(repos, legacy, tmp_path, old_source, old_base):
    source, _, _, upstream = legacy if old_source else repos
    _, base, db, plan = legacy if old_base else repos
    review = dict(plan, source=upstream["source"])
    inputs = (source, base, db, review)
    out = tmp_path / "out"
    built = run_review(inputs, review, out=out)
    assert built.returncode == 0, built.stderr
    check_tools(source, review, out, ENGINE | REPOSITORY | (set() if old_source else set(PAIR)))
    # Construct the commit separately, including adoption of both helpers by a legacy base.
    target = shutil.copytree(base, tmp_path / "target")
    if old_base and not old_source:
        for name in PAIR:
            shutil.copy2(source / name, target / name)
        candidate = commit(target)
    else:
        candidate = review["target"]["base_sha"]
    result = run_review((source, target, db, review), review, candidate=candidate)
    assert result.returncode == 0, result.stderr


def change(root, name, action):
    path = root / name
    if action == "missing":
        path.unlink()
    elif action == "mode":
        path.chmod(0o644 if path.stat().st_mode & 0o111 else 0o755)
    elif action == "bytes":
        text = path.read_text()
        assert 'return {"versions": entries}' in text
        path.write_text(text.replace('return {"versions": entries}', 'return {"versions": []}'))
    elif action == "link":
        path.symlink_to("build_standard_index.py")
    else:
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"unregistered content must not appear in errors")


@pytest.mark.parametrize("name,action", [
    (INDEX, "missing"), (INDEX, "bytes"), (INDEX, "mode"), ("tools/prepare_edition.py", "mode"),
    *((name, "extra") for name in (*EXTRAS, PAIR[0], "tools/.hidden")),
    ("tools/other.py", "link"),
])
def test_stage_and_independent_commit_reject_changes(legacy, tmp_path, monkeypatch, name, action):
    source, base, db, review = legacy
    target = shutil.copytree(base, tmp_path / "target")
    change(target, name, action)
    candidate = commit(target)
    raw = json.dumps(review).encode()
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep").write_bytes(b"preserve")
    before = db.read_bytes()
    assemble = pe._assemble

    def corrupt(source, base, stage, *args):
        assemble(source, base, stage, *args)
        change(stage, name, action)

    monkeypatch.setattr(pe, "_assemble", corrupt)
    for stage, options in (("stage", dict(out=out)), ("candidate", dict(candidate=candidate))):
        with pytest.raises(ManifestInvalid) as failure:
            pe.prepare(source, target, db, raw, **options)
        message = str(failure.value)
        assert name in message and "unregistered content" not in message
        assert f"[{stage}]" in message
        if action != "link":
            assert action in message
    assert db.read_bytes() == before
    assert list(out.iterdir()) == [out / "keep"] and (out / "keep").read_bytes() == b"preserve"
    assert set(tmp_path.iterdir()) == {target, out}


@pytest.mark.parametrize("name,action", [
    *((name, "extra") for name in (*EXTRAS, *PAIR)), (INDEX, "missing"), ("tools/verify_release.py", "missing"),
])
def test_matching_invalid_trees_still_fail_at_source(legacy, tmp_path, name, action):
    old, base, db, plan = legacy
    source = shutil.copytree(old, tmp_path / "source")
    target = shutil.copytree(base, tmp_path / "target")
    for root in (source, target):
        change(root, name, action)
    review = dict(plan, source=dict(plan["source"], commit=commit(source)))
    out = tmp_path / "out"
    for options in (dict(out=out), dict(candidate=commit(target))):
        with pytest.raises(ManifestInvalid) as failure:
            pe.prepare(source, target, db, json.dumps(review).encode(), **options)
        # Missing package inputs may already fail the standalone source check.
        if name not in ENGINE:
            assert "[source]" in str(failure.value)
        assert (PAIR[1 - PAIR.index(name)] if name in PAIR else name) in str(failure.value)
    assert not out.exists()


@pytest.mark.parametrize("names", [(NEW,), (PAIR[0],), PAIR])
def test_never_drop_local_or_previously_adopted_tools(legacy, tmp_path, names):
    source, base, db, plan = legacy
    target = shutil.copytree(base, tmp_path / "target")
    for name in names:
        change(target, name, "extra")
    review = dict(plan, target=dict(plan["target"], base_sha=commit(target)))
    for name in names:
        (target / name).unlink()
    candidate = commit(target)
    out = tmp_path / "out"
    for options in (dict(out=out), dict(candidate=candidate)):
        with pytest.raises(ManifestInvalid, match=r"\[base\] would-drop " + names[0]):
            pe.prepare(source, target, db, json.dumps(review).encode(), **options)
    assert not out.exists()
    assert git(target, "rev-parse", "HEAD") == candidate


def test_reviewed_new_path_is_required_and_copied_individually(legacy, tmp_path, monkeypatch):
    old, base, db, plan = legacy
    source = shutil.copytree(old, tmp_path / "source")
    target = shutil.copytree(base, tmp_path / "target")
    nested = "tools/extra/review.py"
    for root in (source, target):
        change(root, nested, "extra")
        (root / nested).chmod(0o755)
    candidate = commit(target)
    review = dict(plan, source=dict(plan["source"], commit=commit(source)))
    raw = json.dumps(review).encode()
    out = tmp_path / "out"
    with pytest.raises(ManifestInvalid, match=r"\[source\] extra " + nested):
        pe.prepare(source, target, db, raw, out=out)
    assert not out.exists()
    monkeypatch.setattr(pe, "REPOSITORY_TOOLS", (*pe.REPOSITORY_TOOLS, nested))
    # A local file outside the pinned commit must never be copied or affect selection.
    (source / NEW).write_text("local only")
    copytree = shutil.copytree

    def check_copy(src, *args, **kwargs):
        assert src.name != "tools"
        return copytree(src, *args, **kwargs)

    monkeypatch.setattr(shutil, "copytree", check_copy)
    assert pe.prepare(source, target, db, raw, out=out).startswith("created")
    check_tools(source, review, out, ENGINE | REPOSITORY | {nested})
    assert pe.prepare(source, target, db, raw, candidate=candidate).startswith("AC-06")
    for action in ("mode", "bytes", "missing"):
        if action == "bytes":
            shutil.copy2(source / nested, target / nested)
            (target / nested).write_text("changed")
        else:
            change(target, nested, action)
        with pytest.raises(ManifestInvalid, match=action + " " + nested):
            pe.prepare(source, target, db, raw, candidate=commit(target))


@pytest.mark.parametrize("name", [INDEX, "tools/verify_release.py", RECEIPT, "tools/Build_standard_index.py",
                                  PAIR[1], "outside.py", "tools/../other.py"])
def test_duplicate_or_ambiguous_registration(monkeypatch, name):
    monkeypatch.setattr(pe, "REPOSITORY_TOOLS", (*pe.REPOSITORY_TOOLS, name))
    with pytest.raises(ManifestInvalid, match=r"\[policy\]"):
        pe._tool_roles(ENGINE | REPOSITORY)


@pytest.mark.parametrize("name", ["tools/verify_release.py", INDEX])
def test_release_and_repository_roles_cannot_be_swapped(legacy, monkeypatch, name):
    source = legacy[0]
    roles = pe._tool_roles(ENGINE | REPOSITORY)
    assert roles == {**dict.fromkeys(ENGINE, "engine"), **dict.fromkeys(REPOSITORY, "tool")}
    rows = release_files.inventory(source)
    if name in ENGINE:
        rows.pop(name)
    else:
        rows[name] = dict(role="engine")
    monkeypatch.setattr(release_files, "inventory", lambda _: rows)
    with pytest.raises(ManifestInvalid, match="role " + name):
        pe.hashes(source, tool_roles=roles, where="source")


@pytest.mark.parametrize("missing", [(PAIR[0],), (PAIR[1],), PAIR])
def test_current_source_cannot_lose_either_helper(repos, tmp_path, missing):
    source, base, db, review = repos
    target = shutil.copytree(base, tmp_path / "target")
    for name in missing:
        (target / name).unlink()
    with pytest.raises(ManifestInvalid, match=r"\[candidate\] missing " + missing[0]):
        pe.prepare(source, target, db, json.dumps(review).encode(), candidate=commit(target))


@pytest.mark.parametrize("name", ["Tools/sample.py", "tools/e\u0301.py", "tools/BUILD_STANDARD_INDEX.PY"])
def test_check_raw_git_names_before_export(legacy, tmp_path, name):
    target = shutil.copytree(legacy[1], tmp_path / "repo")
    blob = git(target, "rev-parse", "HEAD:" + INDEX)
    git(target, "-c", "core.ignorecase=false", "-c", "core.precomposeunicode=false",
        "update-index", "--add", "--cacheinfo", "100644", blob, name)
    with pytest.raises(ManifestInvalid, match=r"\[candidate\]"):
        pe._export(target, commit_index(target), tmp_path / "export", "candidate")
    assert not (tmp_path / "export").exists()


def commit_index(target):
    return git(target, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
               "commit-tree", git(target, "write-tree"), "-p", "HEAD", "-m", "raw Git entry")


def test_candidate_gitlink_is_not_a_regular_tool(legacy, tmp_path):
    target = shutil.copytree(legacy[1], tmp_path / "repo")
    git(target, "update-index", "--add", "--cacheinfo", "160000", git(target, "rev-parse", "HEAD"), NEW)
    with pytest.raises(ManifestInvalid, match=NEW):
        pe._export(target, commit_index(target), tmp_path / "export", "candidate")


def test_legacy_candidate_cannot_select_its_own_pair(legacy, repos, tmp_path):
    source, base, db, plan = legacy
    target = shutil.copytree(base, tmp_path / "target")
    for name in PAIR:
        shutil.copy2(repos[0] / name, target / name)
    with pytest.raises(ManifestInvalid, match=r"\[candidate\] extra " + PAIR[0]):
        pe.prepare(source, target, db, json.dumps(plan).encode(), candidate=commit(target))


@pytest.mark.parametrize("action", ["missing", "mode", "source"])
def test_target_receipt_keeps_its_own_contract(legacy, tmp_path, action):
    source, base, db, plan = legacy
    target = shutil.copytree(base, tmp_path / "target")
    if action == "source":
        shutil.copy2(source / RECEIPT, target / RECEIPT)
    else:
        change(target, RECEIPT, action)
    with pytest.raises(ManifestInvalid, match=RECEIPT):
        pe.prepare(source, target, db, json.dumps(plan).encode(), candidate=commit(target))
