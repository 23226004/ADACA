"""ADR-006 V4. Share only an equivalent wheel trial within a single invocation."""
from __future__ import annotations

import hashlib
import json
import sys

import pytest

from autodocs.foundation import ManifestInvalid
from autodocs.platform import yaml_io
from tests.contract.test_release_candidate import commit, git, initial_supply
from tools import artifact_versions as av, check_upgrade as upgrade, release_files


@pytest.mark.parametrize("channel,scope,expected", [
    ("both", "both", ["wheel/user", "plugin/user", "plugin/project"]),
    ("both", "user", ["wheel/user", "plugin/user"]),
    ("both", "project", ["wheel/project", "plugin/project"]),
    ("plugin", "both", ["plugin/user", "plugin/project"]),
    ("engine", "both", ["wheel/both"]),
])
def test_scopes_never_reuse_a_previous_run(channel, scope, expected):
    calls = []
    for _ in range(2):
        upgrade._scopes(scope, channel, preflight=lambda s: None,
                        wheel=lambda s: calls.append("wheel/" + s),
                        plugin=lambda s: calls.append("plugin/" + s), environment=lambda: "fixed")
    assert calls == expected * 2


@pytest.mark.parametrize("keys", [(1, 1, 2), (1, 2, 2), (None, None, None), (1, 1, None)])
def test_environment_change_or_missing_proof_repeats_all_wheel_stages(keys):
    events = []
    inputs = iter(keys)
    upgrade._scopes("both", "both", preflight=lambda s: None, wheel=events.append,
                    plugin=lambda s: None, environment=lambda: next(inputs, None))
    assert events == ["user", "project"]


@pytest.mark.parametrize("where", ["wheel/user", "plugin/user", "plugin/project", "preflight/project"])
def test_first_failure_remains_a_failure(where, capsys):
    events = []

    def trial(kind):
        def run(scope):
            events.append(f"{kind}/{scope}")
            if events[-1] == where:
                raise ManifestInvalid(where)
        return run

    with pytest.raises(ManifestInvalid, match=where):
        upgrade._scopes("both", "both", preflight=trial("preflight"), wheel=trial("wheel"),
                        plugin=trial("plugin"), environment=lambda: "fixed")
    assert events[-1] == where
    if where != "plugin/project":
        assert "shared=" not in capsys.readouterr().out


@pytest.fixture
def trial(release_root, tmp_path, monkeypatch):
    repo = release_root
    previous = initial_supply(repo)
    candidate = commit(repo)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(sys, "argv", ["check_upgrade", "--candidate", candidate, "--scope", "both",
                                     "--previous", previous, "--previous-plugin", previous])
    name = f"autodocs-{av.engine_version(repo)}-py3-none-any.whl"
    out = tmp_path / "built"
    out.mkdir()
    (out / name).write_bytes(b"candidate")
    marker = yaml_io.load(repo / ".standard/project.yaml")
    data = dict(**av._identity(repo), engine=av.engine_version(repo), plugin=av.plugin_version(repo),
                standard=dict(version=marker["standard_version"], digest=marker["standard_digest"]),
                commit=candidate, tree=git(repo, "rev-parse", "HEAD^{tree}"), files=release_files.inventory(repo),
                channel="both", fingerprints=av.snapshot(repo, candidate), recovery=av.receipt(repo),
                artifacts={name: hashlib.sha256(b"candidate").hexdigest()})
    record = out / "release.json"
    record.write_text(json.dumps(data))
    sys.argv.extend(["--release-record", str(record)])
    events = []

    def wheels(tmp, old, new, env):
        before = tmp / "old.whl"
        before.write_bytes(b"previous")
        after = tmp / name
        after.write_bytes(b"candidate")
        return {old: before, new: after}

    def wheel(tmp, artifacts, marker, env, history, inventory, index):
        events.append(("wheel", tmp.parent.name, next(iter(artifacts)).name, history))
        assert "AUTODOCS_ENGINE_ONLY" not in env

    def plugin(tmp, repo, previous, candidate, old, new, marker, scope, env, history, inventory):
        events.append(("plugin", scope, old.name, history))
        assert tmp.name == scope

    monkeypatch.setattr(upgrade, "_wheels", wheels)
    monkeypatch.setattr(upgrade, "wheel_trials", wheel)
    monkeypatch.setattr(upgrade, "plugin_trials", plugin)
    monkeypatch.setattr(upgrade, "installer_trial", lambda *a: events.append(("installer", a[0].parent.name)))
    monkeypatch.setattr(upgrade, "_environment", lambda *a: "fixed")
    return repo, record, events


def test_combined_cli_keeps_installer_and_both_plugin_starts(trial, monkeypatch, capsys):
    repo, record, events = trial
    previous = sys.argv[sys.argv.index("--previous") + 1]
    starts = {"engine": "a" * 40, "plugin": "b" * 40}
    sys.argv.extend(["--from-engine", starts["engine"], "--from-plugin", starts["plugin"]])
    monkeypatch.setenv("AUTODOCS_ENGINE_ONLY", "1")
    calls = []

    def origin(root, ledger, unit, start, latest):
        assert latest == previous and start == starts[unit]
        calls.append(unit)
        return unit

    export = av.export_commit
    monkeypatch.setattr(upgrade.install_paths, "origin", origin)
    monkeypatch.setattr(av, "export_commit", lambda root, ref, dest, **kw:
                        export(root, previous if ref in starts.values() else ref, dest, **kw))
    upgrade.main()
    assert set(calls) == {"plugin", "engine"}
    assert events == [("installer", "user"), ("wheel", "user", "engine-start", "engine"),
                      ("plugin", "user", "plugin-start", "plugin"), ("installer", "project"),
                      ("plugin", "project", "plugin-start", "plugin")]
    output = capsys.readouterr().out
    assert "shared=user" in output and upgrade._hash(record) in output


@pytest.mark.parametrize("field", ["commit", "tree", "files", "channel", "fingerprints", "recovery",
                                    "repository", "edition", "engine", "plugin", "standard",
                                    "artifacts", "stored-wheel", "installed-wheel"])
def test_release_record_must_match_actual_wheel_and_candidate(trial, field, monkeypatch):
    _, record, events = trial
    if field == "stored-wheel":
        next(record.parent.glob("*.whl")).write_bytes(b"other")
    elif field == "installed-wheel":
        original = upgrade._wheels

        def changed(*args):
            wheels = original(*args)
            list(wheels.values())[-1].write_bytes(b"other")
            return wheels
        monkeypatch.setattr(upgrade, "_wheels", changed)
    else:
        data = json.loads(record.read_bytes())
        data[field] = {} if isinstance(data[field], dict) else "other"
        record.write_text(json.dumps(data))
    with pytest.raises(ManifestInvalid, match="release.json"):
        upgrade.main()
    assert not any(e[0] in ("wheel", "plugin") for e in events)


@pytest.mark.parametrize("change", ["wheel", "approval", "release"])
def test_changed_inputs_invalidate_run_before_project(trial, monkeypatch, change):
    _, record, events = trial
    original = upgrade.plugin_trials
    head = [1]
    monkeypatch.setattr(upgrade, "_heads", lambda *args: head[0])

    def mutate(tmp, *args):
        original(tmp, *args)
        if change == "wheel":
            (tmp / "engine/old.whl").write_bytes(b"lost")
        elif change == "approval":
            head[0] += 1
        else:
            record.write_bytes(record.read_bytes() + b"\n")

    monkeypatch.setattr(upgrade, "plugin_trials", mutate)
    with pytest.raises(ManifestInvalid, match="변경"):
        upgrade.main()
    assert all(event[1] != "project" for event in events)


def test_local_run_never_claims_release_evidence(trial, capsys):
    _, _, events = trial
    del sys.argv[-2:]
    upgrade.main()
    assert "record=local-only" in capsys.readouterr().out
    assert [event[0] for event in events].count("wheel") == 1


def test_wrong_prior_plugin_stops_both_scopes(trial):
    _, _, events = trial
    sys.argv[sys.argv.index("--previous-plugin") + 1] = sys.argv[sys.argv.index("--candidate") + 1]
    with pytest.raises(ManifestInvalid, match="plugin 직전"):
        upgrade.main()
    assert not events


def test_moving_previous_ref_cannot_share_results(trial, monkeypatch):
    repo, _, events = trial
    pos = sys.argv.index("--previous") + 1
    git(repo, "tag", "prior", sys.argv[pos])
    sys.argv[pos] = "prior"
    original = upgrade.plugin_trials

    def move(*args):
        original(*args)
        git(repo, "tag", "-f", "prior", "HEAD")

    monkeypatch.setattr(upgrade, "plugin_trials", move)
    with pytest.raises(ManifestInvalid, match="Git 참조 변경"):
        upgrade.main()
    assert all(event[1] != "project" for event in events)
