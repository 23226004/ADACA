"""단일 파일 표준의 실행 전 검증(AC-01)과 심각도 적용(AC-03)."""
import copy
import json
import shutil
from pathlib import Path

import pytest

from autodocs import cli
from autodocs.features import checks
from autodocs.foundation import Context
from autodocs.platform import fs, yaml_io


@pytest.fixture
def workspace(manifest, tmp_path):
    model = copy.deepcopy(manifest)
    standard = shutil.copytree(model.pop("_dir"), tmp_path / "standard")
    project = tmp_path / "project"
    project.mkdir()
    return model, standard / "manifest.yaml", project


def _run(workspace, command, *options):
    _, path, project = workspace
    args = ["--standard", str(path.parent), "--root", str(project), command]
    if command in ("init", "adopt"):
        args.extend(["--name", "demo", "--kind", "service", "--language", "python"])
    else:
        args.append("--json")
    return cli.main([*args, *options])


def _tree(root: Path):
    return {p.relative_to(root): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.mark.parametrize("command", ["init", "adopt", "audit", "check"])
@pytest.mark.parametrize("case,location", [
    ("unknown_check", "C01"),
    ("empty_checks", "compliance.checks"),
    ("unknown_field", "docs.types.api.when"),
    ("string_field", "docs.types.api.when"),
    ("duplicate_key", "severity"),
])
def test_invalid_standard_stops_before_execution(workspace, capsys, monkeypatch, command, case, location):
    model, path, project = workspace
    (project / "existing.py").write_text("# keep\n", encoding="utf-8")
    before = _tree(project)
    if case == "unknown_check":
        model["compliance"]["checks"][0]["name"] = "required_docs_present_typo"
    elif case == "empty_checks":
        model["compliance"]["checks"] = []
    elif case == "unknown_field":
        model["docs"]["types"]["api"]["when"] = "project_profile.has_ap1 == true"
    elif case == "string_field":
        model["docs"]["types"]["api"]["when"] = "project_profile.name == false"
    yaml_io.dump(model, path)
    if case == "duplicate_key":
        raw = path.read_text(encoding="utf-8")
        path.write_text(raw.replace("severity: error", "severity: error\n    severity: warning", 1),
                        encoding="utf-8")

    options = ["--override", "test"] if command == "check" else []
    monkeypatch.setattr(fs, "scan", lambda *_: pytest.fail("표준 검증 전에 프로젝트를 스캔했습니다"))
    result = _run(workspace, command, *options)
    captured = capsys.readouterr()
    assert result == 2
    assert not captured.out
    assert "manifest.yaml" in captured.err and location in captured.err
    assert "internal error" not in captured.err
    assert _tree(project) == before


@pytest.mark.parametrize("severity", ["warning", "error", "info"])
def test_c09_compatibility_check_uses_declared_severity(manifest, profile, tmp_path, severity):
    # 호환 검사 단위의 동작을 보존한다. 엄격한 CLI는 버전 선택 실패 시 C09 실행 전에 종료한다.
    model = copy.deepcopy(manifest)
    model["standard"]["version"] = "different"
    spec = next(c for c in model["compliance"]["checks"] if c["id"] == "C09")
    spec["severity"] = severity
    ctx = Context(model, fs.scan(tmp_path, model["scan"]), profile)
    assert [f.severity.value for f in checks.run_all(ctx) if f.check_id == "C09"] == [severity]


@pytest.mark.parametrize("severity", ["warning", "error", "info"])
def test_c11_severity_controls_report_and_exit(workspace, capsys, severity):
    model, path, project = workspace
    spec = next(c for c in model["compliance"]["checks"] if c["id"] == "C11")
    spec["severity"] = severity
    yaml_io.dump(model, path)
    assert _run(workspace, "init") == 0
    capsys.readouterr()
    (project / "AGENTS.md").write_text("missing pointer\n", encoding="utf-8")

    for command in ("audit", "check"):
        assert _run(workspace, command) == int(command == "check" and severity == "error")
        report = json.loads(capsys.readouterr().out)
        assert report["ok"] == (severity != "error")
        assert report["state"] == ("partial" if severity == "error" else "compliant")
        assert [(f["check_id"], f["severity"]) for f in report["findings"]] == [("C11", severity)]


@pytest.mark.parametrize("severity", ["error", "warning"])
def test_c05_keeps_analysis_diagnostics_separate(workspace, capsys, severity):
    model, path, project = workspace
    spec = next(c for c in model["compliance"]["checks"] if c["id"] == "C05")
    spec["severity"] = severity
    yaml_io.dump(model, path)
    assert _run(workspace, "init") == 0
    capsys.readouterr()
    package = project / "src/demo"
    (package / "features/example.py").write_text("", encoding="utf-8")
    (package / "foundation/bad.py").write_text("def broken(\n", encoding="utf-8")
    (package / "foundation/up.py").write_text("import demo.features.example\n", encoding="utf-8")
    assert _run(workspace, "check") == int(severity == "error")
    results = json.loads(capsys.readouterr().out)["findings"]
    assert [(f["check_id"], Path(f["path"]).name, f["severity"]) for f in results] == [
        ("C05", "bad.py", "info"), ("C05", "up.py", severity),
    ]


def test_incompatible_check_target_rejected(workspace, capsys):
    model, path, _ = workspace
    next(c for c in model["compliance"]["checks"] if c["id"] == "C08")["applies_to"] = ["readme"]
    yaml_io.dump(model, path)
    assert _run(workspace, "audit") == 2
    error = capsys.readouterr().err
    assert "C08" in error and "applies_to" in error and "readme" in error


@pytest.mark.parametrize("field", ["has_api", "custom_feature"])
def test_condition_uses_declared_boolean_default(workspace, capsys, field):
    model, path, project = workspace
    model["project_profile"]["schema"][field] = {"type": "bool", "default": True}
    model["docs"]["types"]["api"]["when"] = f"project_profile.{field} == true"
    yaml_io.dump(model, path)
    assert _run(workspace, "init") == 0
    capsys.readouterr()
    assert (project / "docs/api/openapi.yaml").is_file()
    assert yaml_io.load(project / ".standard/project.yaml")[field] is True
    assert _run(workspace, "check") == 0
    assert json.loads(capsys.readouterr().out)["findings"] == []


def test_diagnostics_and_profile_errors_keep_their_severity(workspace, capsys):
    model, path, project = workspace
    for spec in model["compliance"]["checks"]:
        spec["severity"] = "info"
    yaml_io.dump(model, path)
    assert _run(workspace, "init", "--preset", "generic") == 0
    capsys.readouterr()
    assert _run(workspace, "check") == 0
    result = json.loads(capsys.readouterr().out)
    assert [(f["check_id"], f["severity"]) for f in result["findings"]] == [("C04", "warning")]
    (project / ".standard/project.yaml").write_text("name: invalid\n", encoding="utf-8")
    assert _run(workspace, "check") == 1
    result = json.loads(capsys.readouterr().out)
    assert any(f["check_id"] == "C00" and f["severity"] == "error" for f in result["findings"])
