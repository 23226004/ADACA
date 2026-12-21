"""훅 스크립트를 실제 subprocess 로 실행한다 (Claude Code 가 하는 방식과 같이 stdin JSON, stdout 결과).

원칙: 어떤 입력에도 exit 0 (fail-open), 출력 상한, Stop 은 세션당 1회.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HOOKS = REPO / "hooks"


def run_hook(name: str, payload, env: dict | None = None) -> tuple[int, str, str]:
    data = payload if isinstance(payload, str) else json.dumps(payload)
    p = subprocess.run([sys.executable, str(HOOKS / name)], input=data, capture_output=True, text=True,
                       env={**os.environ, **(env or {})}, timeout=30)
    return p.returncode, p.stdout, p.stderr


def _init(root: Path) -> None:
    subprocess.run([sys.executable, str(REPO / "bin" / "autodocs"), "--root", str(root), "init",
                    "--name", "hp", "--kind", "cli", "--language", "python"], check=True, capture_output=True)


# --- SessionStart ------------------------------------------------------------------
@pytest.mark.parametrize("compliant", [True, False])
def test_startup_json_example_matches_real_cli(tmp_path, compliant):
    _init(tmp_path)
    if not compliant:
        (tmp_path / "README.md").unlink()
    code, text, err = run_hook("session_start.py", {"cwd": str(tmp_path)})
    assert code == 0 and not err and "--override" not in text
    assert "autodocs check >" not in text
    example, = re.findall(r"`(autodocs check [^`]+)`", text)
    assert example == "autodocs check --json > check-result.json"
    assert not (tmp_path / "check-result.json").exists()

    cli = [sys.executable, str(REPO / "bin/autodocs")]
    env = os.environ.copy()
    env.pop("AUTODOCS_STANDARD_DIR", None)
    for command in ("check", "audit"):
        help_text = subprocess.check_output([*cli, command, "--help"], cwd=tmp_path, env=env, text=True)
        assert "--json" in help_text
    args, filename = example.split(" > ")
    with (tmp_path / filename).open("wb") as out:
        result = subprocess.run([*cli, *args.split()[1:]], cwd=tmp_path, env=env, stdout=out)
    assert result.returncode == (0 if compliant else 1)
    saved = json.loads((tmp_path / filename).read_bytes())
    assert saved["ok"] is compliant
    assert saved == json.loads(subprocess.check_output([*cli, "audit", "--json"], cwd=tmp_path, env=env))
    if not compliant:
        assert any(item["check_id"] == "C01" for item in saved["findings"])
    with pytest.raises(json.JSONDecodeError):
        json.loads(subprocess.check_output([*cli, "audit"], cwd=tmp_path, env=env))


@pytest.mark.skipif(os.name == "nt", reason="POSIX 셸 명령 검증")
def test_startup_bundled_launcher_handles_spaces_and_quotes(tmp_path, monkeypatch):
    project = tmp_path / "test project"
    project.mkdir()
    _init(project)
    plugin = tmp_path / "plugin's local copy"
    for name in ("bin", "src", "standard", "hooks", "docs/guides"):
        shutil.copytree(REPO / name, plugin / name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "pyproject.toml", plugin)
    monkeypatch.setattr(sys.modules[__name__], "HOOKS", plugin / "hooks")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    monkeypatch.delenv("AUTODOCS_STANDARD_DIR", raising=False)
    code, text, err = run_hook("session_start.py", {"cwd": str(project)})
    assert code == 0 and not err
    command, = re.findall(r"`(sh [^`]+ check --json > check-result.json)`", text)
    assert "$HOME" in command and "CLAUDE_PLUGIN_ROOT" not in command
    subprocess.run(["sh", "-c", command], cwd=project, check=True)
    assert json.loads((project / "check-result.json").read_bytes())["ok"]


def test_summary_reaches_both_tools_before_the_first_question(tmp_path):
    """단순 질문에서 스킬을 직접 호출하지 않아도 요약 규칙을 볼 수 있어야 한다."""
    from autodocs.features import work_documents
    from autodocs.platform import standard, yaml_io

    spec = yaml_io.load(REPO / "standard/sections/workflow.yaml")["work_summary"]
    manifest = standard.load_manifest(REPO / "standard")
    payload = {"cwd": str(tmp_path)}
    code, new, err = run_hook("session_start.py", payload)
    assert code == 0 and not err and "state: new" in new
    _init(tmp_path)
    context = (tmp_path / "docs/context/project-context.md").read_text(encoding="utf-8")
    for pointer in ("AGENTS.md", "CLAUDE.md"):
        text = (tmp_path / pointer).read_text(encoding="utf-8")
        assert "docs/context/project-context.md#작업-요약" in text
        assert "간단한 질문" in text
        for title in ("📊 ADACA 작업 요약", "📊 ADACA Work Summary"):
            assert text.count(title) == 1
        for lang in ("ko", "en"):
            for key in ("used", "skipped", "documents", "next"):
                assert spec[lang][key].split(" — ")[0] in text
    code, ready, err = run_hook("session_start.py", payload)
    assert code == 0 and not err and "state: compliant" in ready
    (tmp_path / "README.md").unlink()
    code, partial, err = run_hook("session_start.py", payload)
    assert code == 0 and not err and "state: partial" in partial and "[C01]" in partial
    for message in (new, ready, partial, context):
        assert message.count("workflow.work_summary") == 1
        for lang in ("ko", "en"):
            assert message.count(work_documents.instructions(manifest, lang)["instruction"]) == 1
            for line in spec[lang].values():
                assert message.count(line) == 1
    assert max(map(len, (new, ready, partial))) <= 6000


def test_session_start_new_project(tmp_path):
    code, out, _ = run_hook("session_start.py", {"cwd": str(tmp_path), "session_id": "s"})
    assert code == 0 and "state: new" in out and "/std-init" in out


def test_session_start_compliant(tmp_path):
    _init(tmp_path)
    code, out, _ = run_hook("session_start.py", {"cwd": str(tmp_path), "session_id": "s"})
    assert code == 0 and "state: compliant" in out and "/std-" not in out


def test_session_start_finds_root_from_subdir(tmp_path):
    _init(tmp_path)
    sub = tmp_path / "src" / "hp" / "features"
    code, out, _ = run_hook("session_start.py", {"cwd": str(sub)})
    assert code == 0 and "state: compliant" in out


def test_session_start_output_is_bounded(tmp_path):
    for i in range(300):   # 많은 소스 → legacy, error 다수
        (tmp_path / f"m{i}.py").write_text("", encoding="utf-8")
    code, out, _ = run_hook("session_start.py", {"cwd": str(tmp_path)})
    assert code == 0 and len(out) < 8000


@pytest.mark.parametrize("payload", ["", "not json", "{}", '{"cwd": "/nonexistent/x"}'])
def test_session_start_fail_open(payload):
    code, _, _ = run_hook("session_start.py", payload)
    assert code == 0


# --- PostToolUse --------------------------------------------------------------------
def test_post_write_reports_only_that_file(tmp_path):
    _init(tmp_path)
    doc = tmp_path / "docs" / "architecture" / "architecture.md"
    doc.write_text("# 없음\n", encoding="utf-8")
    code, out, _ = run_hook("post_write.py", {"cwd": str(tmp_path), "tool_name": "Write", "tool_input": {"file_path": str(doc)}})
    assert code == 0
    d = json.loads(out)["hookSpecificOutput"]
    assert d["hookEventName"] == "PostToolUse" and "architecture.md" in d["additionalContext"]
    assert "README" not in d["additionalContext"]


def test_post_write_silent_when_clean_or_not_md(tmp_path):
    _init(tmp_path)
    ok = tmp_path / "docs" / "requirements" / "requirements.md"
    code, out, _ = run_hook("post_write.py", {"cwd": str(tmp_path), "tool_input": {"file_path": str(ok)}})
    assert code == 0 and out == ""
    code, out, _ = run_hook("post_write.py", {"cwd": str(tmp_path), "tool_input": {"file_path": str(tmp_path / "src/hp/features/a.py")}})
    assert code == 0 and out == ""


# --- Stop -------------------------------------------------------------------------------
def test_stop_blocks_once_per_session(tmp_path):
    _init(tmp_path)
    (tmp_path / "README.md").unlink()
    env = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "_data")}
    code, out, _ = run_hook("stop.py", {"cwd": str(tmp_path), "session_id": "s1", "stop_hook_active": False}, env)
    d = json.loads(out)
    assert code == 0 and d["decision"] == "block" and d["hookSpecificOutput"]["hookEventName"] == "Stop"
    assert "[C01]" in d["reason"]
    code, out, _ = run_hook("stop.py", {"cwd": str(tmp_path), "session_id": "s1"}, env)
    assert code == 0 and out == ""                      # 같은 세션 두 번째: 침묵
    code, out, _ = run_hook("stop.py", {"cwd": str(tmp_path), "session_id": "s2"}, env)
    assert json.loads(out)["decision"] == "block"        # 다른 세션: 다시 1회
    assert not (tmp_path / ".standard" / "s1.notified").exists()   # 프로젝트 안에는 아무것도 쓰지 않음


def test_stop_respects_active_guard_and_ok(tmp_path):
    _init(tmp_path)
    (tmp_path / "README.md").unlink()
    code, out, _ = run_hook("stop.py", {"cwd": str(tmp_path), "session_id": "s", "stop_hook_active": True})
    assert code == 0 and out == ""
    (tmp_path / "README.md").write_text("# hp\n", encoding="utf-8")
    code, out, _ = run_hook("stop.py", {"cwd": str(tmp_path), "session_id": "s3"}, {"CLAUDE_PLUGIN_DATA": str(tmp_path / "_d")})
    assert code == 0 and out == ""                      # error 없음(README 섹션은 warning) → 침묵


def test_stop_silent_on_non_standard_project(tmp_path):
    (tmp_path / "a.py").write_text("", encoding="utf-8")
    code, out, _ = run_hook("stop.py", {"cwd": str(tmp_path), "session_id": "s"})
    assert code == 0 and out == ""


def test_bundled_hooks_use_adopted_version_and_custom_marker(tmp_path, monkeypatch):
    from autodocs.platform import yaml_io

    plugin = tmp_path / "plugin"
    project = tmp_path / "project"
    project.mkdir()
    for folder in ("bin", "src", "standard", "hooks"):
        shutil.copytree(REPO / folder, plugin / folder, ignore=shutil.ignore_patterns("versions"))
    monkeypatch.setattr(sys.modules[__name__], "HOOKS", plugin / "hooks")
    base = plugin / "standard"
    entry = yaml_io.load(base / "manifest.yaml")
    entry["standard"].pop("supported_versions", None)
    entry["standard"]["version"] = "hooks-old"
    yaml_io.dump(entry, base / "manifest.yaml")
    compliance = base / "sections/compliance.yaml"
    data = yaml_io.load(compliance)
    data["marker"]["path"] = "config/pinned.yaml"
    yaml_io.dump(data, compliance)
    subprocess.run([sys.executable, str(plugin / "bin/autodocs"), "--root", str(project),
                    "--standard", str(base), "init", "--name", "hp", "--language", "python", "--kind", "cli"],
                   capture_output=True, check=True)
    shutil.copytree(base, plugin / "original")
    (plugin / "original").rename(base / "original")
    edition = entry["standard"]["edition"]
    yaml_io.dump({"versions": [{"edition": edition, "version": "hooks-old", "path": "original"}]},
                 base / "versions/index.yaml")
    entry["standard"]["version"] = "hooks-new"
    yaml_io.dump(entry, base / "manifest.yaml")
    docs = yaml_io.load(base / "sections/docs.yaml")
    docs["types"]["project_context"]["path"] = "future.md"
    yaml_io.dump(docs, base / "sections/docs.yaml")

    payload = {"cwd": str(project / "src/hp/features"), "session_id": "pinned"}
    env = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "data"), "AUTODOCS_STANDARD_DIR": "/invalid"}
    code, out, err = run_hook("session_start.py", payload, env)
    assert code == 0 and not err and "state: compliant" in out
    assert f"{edition} hooks-old" in out and "docs/context/project-context.md" in out and "future.md" not in out
    (project / "README.md").unlink()
    code, out, err = run_hook("stop.py", payload, env)
    assert code == 0 and not err and "C01" in out
    (base / "versions/index.yaml").unlink()
    payload["tool_input"] = {"file_path": str(project / "docs/context/project-context.md")}
    for hook in ("session_start.py", "post_write.py", "stop.py"):
        code, out, err = run_hook(hook, payload, env)
        assert code == 0 and not out and "hooks-old" in err and "--standard" in err
