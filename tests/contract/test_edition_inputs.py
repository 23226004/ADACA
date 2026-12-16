"""ADR-006. Exercise reviewed generation and comparison against independent Git commits."""
import json
import shutil
import subprocess
import sys
from dataclasses import asdict

import pytest

from autodocs.foundation import ManifestInvalid
from autodocs.platform import standard, versions
from tests.contract.conftest import ROOT, copy_release
from tests.contract.release_versions import next_patch, set_engine, set_plugin
from tests.contract.test_release_candidate import commit, git, initial_supply
from tools import artifact_versions as av, edition_inputs, edition_versions, manage_supply, prepare_edition as pe


def standard_pin(root):
    return asdict(versions.fingerprint(standard.load_manifest(root / "standard")))


def local_repo(root):
    ref = commit(root)
    git(root, "remote", "add", "origin", av._identity(root)["repository"] + ".git")
    return ref


@pytest.fixture(scope="module")
def repos(tmp_path_factory):
    if av._identity(ROOT)["edition"] != "adaca":
        pytest.skip("Only the upstream checkout produces derived editions")
    tmp = tmp_path_factory.mktemp("review")
    source = copy_release(tmp / "upstream")
    for name in ("tests", "docs/architecture", "docs/requirements", "docs/proposals", "docs/adr",
                 "docs/releases", "docs/context"):
        shutil.copytree(ROOT / name, source / name, ignore=pe.IGNORE)
    for name in (".gitattributes", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "CHANGELOG.md", ".gitignore"):
        shutil.copy2(ROOT / name, source / name)
    ref = local_repo(source)
    base = copy_release(tmp / "downstream")
    edition, repo = "fixture", "example/fixture"
    for name in pe.INSTALL:
        path = base / name
        text = path.read_text().replace("23226004/ADACA", repo).replace("adaca-workflow", pe.CORE_SKILL)
        text = text.replace('"adaca"', '"fixture"').replace("autodocs@adaca", "autodocs@fixture")
        if name == "README.md":
            text = pe.edition_readme(text, edition, standard_pin(source)["version"])
        path.write_text(text)
    shutil.copytree(source / "docs/context", base / "docs/context")
    skill = base / "adapters/codex/adaca-workflow"
    skill = skill.rename(skill.with_name(pe.CORE_SKILL)) / "SKILL.md"
    skill.write_text(skill.read_text().replace("adaca-workflow", pe.CORE_SKILL))
    shutil.rmtree(base / "standard/versions", ignore_errors=True)
    shutil.rmtree(base / "docs/guides")
    for rel, text in pe.expected(source, edition, repo).items():
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_text(text)
    (base / ".standard/project.yaml").unlink()
    pe.write_candidate_marker(source, base)
    old = initial_supply(base)
    target_sha = local_repo(base)
    git(base, "update-ref", "refs/remotes/origin/main", old)
    db = tmp / "delivery.sqlite3"
    heads = manage_supply.initialize(db, base, old, old)
    pin = standard_pin(base)
    review = dict(source=dict(repository=av._identity(source)["repository"], commit=ref, **standard_pin(source)),
                  target=dict(**av._identity(base), base_sha=target_sha, main_sha=old),
                  goals=dict(standard=pin["version"], digest=pin["digest"], engine=av.engine_version(source),
                             plugin=av.plugin_version(base), channel="both"),
                  prior={u: dict(commit=h["commit"], version=h["version"], **h["fingerprint"],
                                 approval_id=h["approval_id"], record_sha256=h["record_sha256"])
                         for u, h in heads.items()})
    return source, base, db, review


def run_review(repos, review, *, out=None, candidate=None, extra=()):
    source, base, db, _ = repos
    cmd = (["tools.prepare_edition", base, out, "--source", source] if out else
           ["tools.verify_release", base, "--upstream", source, "--candidate", candidate])
    return subprocess.run([sys.executable, "-m", *cmd, "--review-input", "-", "--supply-approvals", db, *extra],
                          input=json.dumps(review), text=True, capture_output=True, cwd=ROOT, timeout=45)


@pytest.mark.parametrize("patch", [False, True])
def test_reviewed_roundtrip(repos, tmp_path, patch):
    _, base, _, review = repos
    if patch:
        goal = next_patch(review["goals"]["engine"])
        review = dict(review, goals=dict(review["goals"], engine=goal, plugin=goal))
    out = tmp_path / "output"
    result = run_review(repos, review, out=out)
    assert result.returncode == 0, result.stderr
    assert av.engine_version(out) == review["goals"]["engine"]
    assert av.plugin_version(out) == review["goals"]["plugin"]
    assert av.engine_version(base) == repos[3]["goals"]["engine"]
    clone = tmp_path / "candidate"
    shutil.copytree(base, clone)
    shutil.copytree(out, clone, dirs_exist_ok=True)
    sha = commit(clone) if git(clone, "status", "--porcelain") else review["target"]["base_sha"]
    checked = run_review((repos[0], clone, *repos[2:]), review, candidate=sha)
    assert checked.returncode == 0, checked.stderr
    if patch:
        # The old generator silently accepted this combination with the upstream engine.
        set_engine(clone, av.engine_version(base))
        assert run_review((repos[0], clone, *repos[2:]), review, candidate=commit(clone)).returncode == 1


def test_failed_edition_never_creates_final_path(repos, tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("after copy")

    monkeypatch.setattr(edition_versions, "documents", fail)
    with pytest.raises(OSError, match="after copy"):
        pe.prepare(*repos[:3], json.dumps(repos[3]).encode(), out=tmp_path / "result")
    assert not list(tmp_path.iterdir())


def test_preparation_rechecks_history_even_when_reusing(repos, tmp_path, monkeypatch):
    out = tmp_path / "result"

    def prepare():
        return pe.prepare(*repos[:3], json.dumps(repos[3]).encode(), out=out)

    assert prepare().startswith("created")
    assert prepare().startswith("reused")
    before = (out / av.BASELINE).read_bytes()
    prior, rows = edition_inputs.history(edition_inputs.parse(json.dumps(repos[3]).encode()), repos[1], repos[2])
    other = dict(prior, commit="b" * 40)
    history = iter([(prior, rows), (other, rows)])
    monkeypatch.setattr(edition_inputs, "history", lambda *args: next(history))
    with pytest.raises(ManifestInvalid, match="직전 원본 변경"):
        prepare()
    monkeypatch.setattr(edition_inputs, "history", lambda *args: (other, rows))
    with pytest.raises(ManifestInvalid, match="충돌"):
        prepare()
    assert (out / av.BASELINE).read_bytes() == before
    assert set(tmp_path.iterdir()) == {out}


@pytest.mark.parametrize("field,value", [
    ("source.commit", "main"), ("source.version", 2), ("target.base_sha", "abc"),
    ("target.main_sha", "HEAD"), ("target.extra", "unreviewed"), ("target.edition", "adaca"),
    ("prior.engine.commit", "f" * 39), ("prior.engine.approval_id", None),
    ("prior.plugin.version", "0.02.0"), ("prior.engine.record_sha256", "f" * 64),
    ("prior.plugin.format", "v3"), ("goals.standard", True), ("goals.engine", "x"),
    ("goals.channel", "all"), ("goals.plugin", None), ("goals.digest", "f" * 63),
])
def test_review_schema_rejects_ambiguous_inputs(repos, field, value):
    review = json.loads(json.dumps(repos[3]))
    obj = review
    *path, name = field.split(".")
    for k in path:
        obj = obj[k]
    obj[name] = value
    with pytest.raises(ManifestInvalid):
        edition_inputs.parse(json.dumps(review).encode())


def test_no_inferred_or_duplicate_goals(repos):
    review = json.dumps(repos[3])
    for raw in (review.replace('"goals":', '"goals": {}, "goals":'),
                json.dumps({k: v for k, v in repos[3].items() if k != "goals"})):
        with pytest.raises(ManifestInvalid):
            edition_inputs.parse(raw.encode())
    source, base, _, _ = repos
    with pytest.raises(ManifestInvalid, match="검토 입력 필요"):
        pe.compare(source, base)
    cmd = [sys.executable, "-m", "tools.verify_release", base, "--upstream", source]
    assert subprocess.run(cmd, cwd=ROOT, capture_output=True).returncode == 2


@pytest.mark.parametrize("key", ["source", "target", "origin", "main", "approval", "prior", "self", "abbrev"])
def test_review_cannot_substitute_identity_or_history(repos, key):
    review = json.loads(json.dumps(repos[3]))
    candidate = review["target"]["base_sha"]
    if key == "source":
        review["source"]["digest"] = "f" * 64
    elif key == "target":
        review["goals"]["digest"] = "f" * 64
    elif key == "origin":
        review["target"]["repository"] = "https://github.com/other/fixture"
    elif key == "main":
        review["target"]["main_sha"] = candidate
    elif key == "approval":
        review["prior"]["engine"]["approval_id"] = review["prior"]["plugin"]["approval_id"]
    elif key == "prior":
        review["prior"]["plugin"]["commit"] = candidate
    elif key == "self":
        candidate = review["prior"]["plugin"]["commit"]
    else:
        candidate = candidate[:10]
    with pytest.raises(ManifestInvalid):
        pe.prepare(*repos[:3], json.dumps(review).encode(), candidate=candidate)


@pytest.mark.parametrize("name", [*edition_versions.ENGINE_FILES, av.PLUGIN])
def test_version_replacement_is_lossless_and_reversible(name):
    original = (ROOT / name).read_bytes()
    goal = "11.200.300"
    changed = edition_versions.replace_version(name, original, goal)
    assert changed != original
    edition_versions.verify_version(name, original, changed, goal)
    assert edition_versions.replace_version(name, changed, goal) == changed
    with pytest.raises(ManifestInvalid):
        edition_versions.verify_version(name, original, changed + b" ", goal)


@pytest.mark.parametrize("edit", ["engine", "lock", "pair", "plugin", "market", "dependency",
                                  "other_package", "comment", "lock_mode", "tool_mode", "entrypoint",
                                  "context", "readme_ko", "readme_en", "plugin_setting"])
def test_reviewed_candidate_detects_unapproved_changes(repos, tmp_path, edit):
    source, base, db, review = repos
    clone = tmp_path / "candidate"
    shutil.copytree(base, clone)
    goal = next_patch(review["goals"]["engine"])

    def replace(name, old, new):
        path = clone / name
        text = path.read_text()
        assert old in text
        path.write_text(text.replace(old, new, 1))

    if edit in ("engine", "lock", "pair"):
        for name in edition_versions.ENGINE_FILES:
            if edit == "pair" or (edit == "engine") == (name == "pyproject.toml"):
                path = clone / name
                path.write_bytes(edition_versions.replace_version(name, path.read_bytes(), goal))
    elif edit == "plugin":
        set_plugin(clone, next_patch(review["goals"]["plugin"]))
    elif edit == "market":
        market = av._json(clone / av.MARKET)
        market["plugins"][0]["version"] = av.plugin_version(clone)
        (clone / av.MARKET).write_text(json.dumps(market))
    elif edit == "dependency":
        replace("pyproject.toml", "pyyaml>=6", "pyyaml>=7")
    elif edit == "entrypoint":
        replace("pyproject.toml", "autodocs.cli:main", "autodocs.cli:other")
    elif edit == "other_package":
        with (clone / "uv.lock").open("a") as f:
            f.write('\n[[package]]\nname = "unrelated"\nversion = "1.0.0"\n')
    elif edit == "comment":
        with (clone / "uv.lock").open("a") as f:
            f.write("# extra\n")
    elif edit.endswith("_mode"):
        path = clone / ("uv.lock" if edit == "lock_mode" else "tools/prepare_edition.py")
        path.chmod(0o644 if path.stat().st_mode & 0o111 else 0o755)
    elif edit == "plugin_setting":
        replace(av.PLUGIN, '"description": "', '"description": "other ')
    elif edit == "context":
        replace(edition_versions.CONTEXT, "엔진과 Claude Code 플러그인 ", "엔진과 Claude Code 플러그인 9.")
    elif edit == "readme_ko":
        replace("README.md", "다음 배포 후보는 각각 **", "다음 배포 후보는 각각 **9.")
    else:
        replace("README.md", "Update the marketplace and plugin in their original scope.", "")
    with pytest.raises(ManifestInvalid, match=r"pyproject|uv\.lock|plugin|market|prepare_edition|README|project-context"):
        pe.prepare(source, clone, db, json.dumps(review).encode(), candidate=commit(clone))


def test_independent_goals_require_distinct_document_slots(repos, tmp_path):
    source, base, db, initial = repos
    clone = tmp_path / "split"
    shutil.copytree(base, clone)
    old = initial["goals"]["engine"]
    std = initial["goals"]["standard"]
    engine, plugin = next_patch(old), next_patch(next_patch(old))
    review = dict(initial, goals=dict(initial["goals"], engine=engine, plugin=plugin))
    out = tmp_path / "out"
    with pytest.raises(ManifestInvalid, match="개별 표기"):
        pe.prepare(source, clone, db, json.dumps(review).encode(), out=out)
    assert not out.exists()
    readme = clone / "README.md"
    text = readme.read_text().replace(f"엔진과 Claude Code 플러그인의 다음 배포 후보는 각각 **{old}**이다.",
                                     f"엔진 **{old}**과 Claude Code 플러그인 **{old}**이며 표준은 **{std}**이다.")
    text = text.replace("Update the marketplace", f"The trial engine is {old} and the plugin is {old} "
                        f"with standard {std}. Preserve local history {old}. Update the marketplace", 1)
    readme.write_text(text)
    context = clone / edition_versions.CONTEXT
    context.write_text(context.read_text().replace(f"엔진과 Claude Code 플러그인 {old}",
                                                   f"엔진 {old}과 Claude Code 플러그인 {old}"))
    review["target"] = dict(initial["target"], base_sha=commit(clone))
    pe.prepare(source, clone, db, json.dumps(review).encode(), out=out)
    assert (av.engine_version(out), av.plugin_version(out)) == (engine, plugin)
    result = (out / "README.md").read_text()
    assert f"엔진 **{engine}**과 Claude Code 플러그인 **{plugin}**" in result
    assert f"The trial engine is {engine} and the plugin is {plugin} with standard {std}." in result
    assert f"Preserve local history {old}." in result
    assert f"엔진 {engine}과 Claude Code 플러그인 {plugin}" in (out / edition_versions.CONTEXT).read_text()


@pytest.mark.parametrize("name", [*edition_versions.ENGINE_FILES, av.PLUGIN])
def test_duplicate_and_missing_fields_never_rewritten(name):
    data = (ROOT / name).read_bytes()
    line = next(row for row in data.splitlines(True) if b'version = "' in row or b'"version": "' in row)
    for malformed in (data.replace(line, b"", 1), data.replace(line, line * 2, 1)):
        with pytest.raises((ValueError, ManifestInvalid, KeyError)):
            edition_versions.replace_version(name, malformed, "7.0.0")


def test_duplicate_self_package_and_unrelated_version():
    raw = (ROOT / "uv.lock").read_bytes()
    own = av.engine_version(ROOT)
    suffix = f'\n[[package]]\nname = "other"\nversion = "{own}"\n'.encode()
    assert edition_versions.replace_version("uv.lock", raw + suffix, next_patch(own)).endswith(suffix)
    with pytest.raises(ManifestInvalid):
        edition_versions.replace_version("uv.lock", raw + suffix.replace(b"other", b"autodocs"), own)


def test_v2_history_checks_original_bytes_and_excluded_channel(repos, tmp_path):
    source, base, db, review = repos
    ledger = tmp_path / "test.sqlite3"
    shutil.copy2(db, ledger)
    record = tmp_path / "plugin-release.json"
    sha = review["target"]["base_sha"]
    summary = manage_supply.plugin_record(ledger, base, sha, record)
    prior = review["prior"]["plugin"]
    approved = manage_supply.approve(ledger, base, "plugin", prior["approval_id"], record,
                                     summary["record_sha256"])
    key = approved["approval_id"]
    manage_supply.begin(ledger, base, key, "one")
    manage_supply.confirm(ledger, base, key, "one", market_commit=sha)
    out = tmp_path / "out"
    with pytest.raises(ManifestInvalid, match="plugin 직전 공급 승인 변경"):
        pe.prepare(source, base, ledger, json.dumps(review).encode(), out=out)
    updated = dict(commit=sha, version=approved["version"], approval_id=key,
                   record_sha256=approved["record_sha256"], **approved["fingerprint"])
    plan = dict(review, prior=dict(review["prior"], plugin=updated),
                goals=dict(review["goals"], channel="engine"))
    pe.prepare(source, base, ledger, json.dumps(plan).encode(), out=out)
    assert av._unit(av.receipt(out), "plugin")["format"] == "v2"
    plan["prior"]["plugin"] = dict(updated, record_sha256="0" * 64)
    with pytest.raises(ManifestInvalid, match="plugin 직전 공급 승인 변경"):
        pe.prepare(source, base, ledger, json.dumps(plan).encode(), out=out)
    plan["prior"]["plugin"] = updated
    plan["goals"]["engine"] = plan["goals"]["plugin"] = next_patch(updated["version"])
    with pytest.raises(ManifestInvalid, match="제외한 plugin"):
        pe.prepare(source, base, ledger, json.dumps(plan).encode(), out=tmp_path / "bad")
