"""ADR-002 실설치 회귀 검사. 신뢰하는 두 Git 커밋을 임시 환경에서만 빌드하고 실행한다."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.platform import yaml_io
from tools import artifact_versions as artifacts
from tools import install_paths, release_files
from tools.verify_release import ARTIFACT_ERRORS, require, verify


def run(*cmd, cwd: Path, env: dict) -> str:
    result = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(f"{cmd[0]} {cmd[1]} (exit {result.returncode}): {(result.stderr or result.stdout)[-800:]}")
    return result.stdout.strip()


def probe(command, tool, expected, work, env):
    """기존 프로젝트의 고정 버전과 분리해 기본판 자체와 실제 조회 결과를 확인한다."""
    work.mkdir()
    run(*command, "init", "--name", "probe", "--kind", "cli", "--language", "python", cwd=work, env=env)
    marker = yaml_io.load(work / ".standard/project.yaml")
    for field in ("standard_edition", "standard_version", "standard_digest"):
        require(marker[field] == expected[field], f"{tool} 설치본 {field} 불일치")
    empty = work / "empty"
    empty.mkdir()
    view = json.loads(run(*command, "workflow", "--tool", tool, "--json", cwd=empty, env=env))
    require((view["edition"], view["version"]) == (marker["standard_edition"], marker["standard_version"]),
            f"{tool} 기본판 불일치")
    require([s["stage"] for s in view["stages"]] == ["PLAN", "DESIGN", "DO", "CHECK", "ANALYSIS"],
            f"{tool} 단계 조회 실패")
    view.pop("guide_root")
    return view


def installer_trial(work, new, python, env):
    """Run the actual shell installer with one interpreter and an offline registration stub."""
    work.mkdir()
    python = Path(python).absolute()
    actual = run(python, "-c", "import sys; print('%s.%s' % sys.version_info[:2])", cwd=work, env=env)
    floor = artifacts._toml(new / "pyproject.toml")["project"]["requires-python"][2:]
    supported = tuple(map(int, actual.split("."))) >= tuple(map(int, floor.split(".")))
    if supported:
        run(python, "-c", "import yaml", cwd=work, env=env)
    for name, line in (("python3", 'exec "$TRIAL_PYTHON" "$@"'),
                       ("claude", 'echo "$1 $2" >> "$HOME/calls"')):
        script = work / name
        script.write_text("#!/bin/sh\n" + line + "\n", encoding="utf-8")
        script.chmod(0o755)
    shell = shutil.which("sh")
    require(shell, "설치 검사에 sh가 필요합니다")
    trial = dict(env, TRIAL_PYTHON=str(python), HOME=str(work), PATH=str(work), PIP_NO_INDEX="1")
    result = subprocess.run([shell, new / "install.sh", "--dev", new], cwd=work, env=trial,
                            text=True, capture_output=True, timeout=30)
    calls = work / "calls"
    if supported:
        require(result.returncode == 0 and calls.exists() and
                calls.read_text().splitlines() == ["plugin marketplace", "plugin install"],
                f"install.sh: Python {actual} 등록 호출 실패")
    else:
        require(result.returncode != 0 and not calls.exists() and f"Python {floor}+" in result.stderr,
                f"install.sh: Python {actual} 지원 범위 밖 실행 또는 오류 메시지 불일치")
    print(f"PASS install.sh Python {actual} supported={supported} registration=stub")


def check_paths(root, plan, target, stage, failures):
    errors = install_paths.inspect(root, plan, target, stage)
    failures.extend(errors)
    if not errors:
        print(f"PASS {target}/{stage} files={len(plan.files)} absent={len(plan.absent)}")
    return not errors


def wheel_trials(tmp, old, new, expected, env, history, inventory, guide_index):
    wheels = {}
    for src in (old, new):
        dist = tmp / ("wheel-" + src.name)
        run(sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", dist, cwd=src, env=env)
        wheels[src], = dist.glob("*.whl")
    before_plan = install_paths.previous_wheel(old, wheels[old], history)
    current = install_paths.wheel_plan(new, wheels[new], files=inventory, index=guide_index)
    plan = install_paths.after_update(before_plan, current)
    results, failures = [], []
    for mode in ("upgrade", "fresh"):
        venv = tmp / mode
        run(sys.executable, "-m", "venv", venv, cwd=tmp, env=env)
        scripts = venv / ("Scripts" if os.name == "nt" else "bin")
        py = scripts / ("python.exe" if os.name == "nt" else "python")
        cli = scripts / ("autodocs.exe" if os.name == "nt" else "autodocs")
        run("uv", "pip", "install", "--offline", "--python", py, "pyyaml", cwd=tmp, env=env)
        site = Path(run(py, "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))",
                        cwd=tmp, env=env)).resolve()
        require(site.is_relative_to(venv.resolve()), "격리 휠 설치 경로 불일치")
        legacy = tmp / "legacy"
        for index, src in enumerate((old, new, new) if mode == "upgrade" else (new,)):
            run(py, "-m", "pip", "install", "--no-index", "--no-deps", "--upgrade", wheels[src], cwd=tmp, env=env)
            if src == old:
                require(check_paths(site, before_plan, "wheel", "previous", failures), " / ".join(failures))
            else:
                stage = "fresh" if mode == "fresh" else ("upgrade" if index == 1 else "retry")
                if not check_paths(site, plan, "wheel", stage, failures):
                    continue
            version = run(py, "-c", "import autodocs; print(autodocs.__version__)", cwd=tmp, env=env)
            require(version == artifacts.engine_version(src), f"{mode}: 설치된 엔진 {version} 불일치")
            if src == old:
                legacy.mkdir()
                run(cli, "init", "--name", "legacy", "--kind", "cli", "--language", "python", cwd=legacy, env=env)
                before = files(legacy)
            else:
                results.append(probe([cli], "codex", expected, tmp / f"{mode}-{index}", env))
                if mode == "upgrade":
                    report = json.loads(run(cli, "--standard", old / "standard", "check", "--json",
                                            cwd=legacy, env=env))
                    require(report["state"] == "compliant" and report["ok"], "이전 표준 복구 실패")
                    require(files(legacy) == before, "이전 프로젝트 복구 중 파일 변경")
    require(not failures, " / ".join(failures))
    require(results[0] == results[1] == results[2], "휠 갱신·재시도·신규 설치 조회 불일치")


def files(root):
    return {f.relative_to(root): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def plugin_trials(tmp, repo, previous, candidate, old, new, expected, scope, env, history, inventory):
    """Git 마켓플레이스의 설치 캐시를 검사한다. 로컬 폴더 직접 로딩을 허용하지 않는다."""
    store = tmp / "store.git"
    alias = "https://example.invalid/isolated/autodocs.git"
    env = dict(env, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.{store.as_uri()}.insteadOf",
               GIT_CONFIG_VALUE_0=alias, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
               DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_TELEMETRY="1")

    def git(*args):
        return run("git", *args, cwd=tmp, env=env)

    git("clone", "--bare", "--no-hardlinks", "--quiet", repo, store)
    ref = "refs/heads/upgrade-test"
    git("-C", store, "update-ref", ref, previous)
    git("-C", store, "symbolic-ref", "HEAD", ref)
    require(git("ls-remote", alias, "HEAD").split()[0] == previous, "격리 Git 원본 확인 실패")
    market = expected["standard_edition"]
    plugin = "autodocs@" + market
    version = artifacts.plugin_version(new)
    before_plan, plan = install_paths.plugin_plan(old, new, history, inventory)
    results, failures = [], []
    target = f"plugin/{scope}"
    for mode in ("upgrade", "fresh"):
        home = tmp / ("claude-" + mode)
        project = home / "project"
        project.mkdir(parents=True)
        profile = dict(env, HOME=str(home), USERPROFILE=str(home), CLAUDE_CONFIG_DIR=str(home / "config"))

        def claude(*args):
            return run("claude", "plugin", *args, cwd=project, env=profile)

        def installed(wanted, commit):
            registry = home / "config/plugins/known_marketplaces.json"
            entry = json.loads(registry.read_text(encoding="utf-8"))[market]
            checkout = Path(entry["installLocation"]).resolve()
            require(checkout.is_relative_to(home) and entry["source"]["source"] == "git" and
                    git("-C", checkout, "rev-parse", "HEAD") == commit, "마켓플레이스 커밋 불일치")
            row, = [i for i in json.loads(claude("list", "--json")) if i["id"] == plugin and i["scope"] == scope]
            path = Path(row["installPath"]).resolve()
            require(path.is_relative_to(home) and row["enabled"] and not row.get("readFromFolder"),
                    "격리된 Git 설치 캐시가 필요합니다")
            require(row["version"] == wanted, f"플러그인 갱신 누락: {row['version']}")
            return path

        claude("marketplace", "add", alias, "--scope", scope)
        claude("install", plugin, "--scope", scope)
        if mode == "upgrade":
            initial = installed(artifacts.plugin_version(old), previous)
            require(check_paths(initial, before_plan, target, "previous", failures), " / ".join(failures))
            git("-C", store, "update-ref", ref, candidate)
        for step in range(2 if mode == "upgrade" else 1):
            if mode == "upgrade":
                claude("marketplace", "update", market)
                claude("update", plugin, "--scope", scope, "--json")
            path = installed(version, candidate)
            stage = "fresh" if mode == "fresh" else ("upgrade" if step == 0 else "retry")
            if not check_paths(path, plan, target, stage, failures):
                continue
            launcher = path / "bin/autodocs"
            direct = [launcher] if os.name == "posix" else [sys.executable, launcher]
            view = probe(direct, "claude", expected, home / f"probe-{step}", profile)
            via_shell = probe(["sh", path / "bin/py.sh", launcher], "claude", expected,
                              home / f"shell-{step}", profile)
            require(view == via_shell, "플러그인 진입점 조회 불일치")
            results.append(view)
    require(not failures, " / ".join(failures))
    require(results[0] == results[1] == results[2], "플러그인 갱신·재시도·신규 설치 조회 불일치")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True, help="직전 배포 커밋 또는 태그")
    parser.add_argument("--previous-plugin", help="플러그인의 직전 커밋이 다르면 별도로 지정")
    parser.add_argument("--channel", choices=("both", "engine", "plugin"), default="both")
    parser.add_argument("--installer-python", type=Path, action="append", help="설치 하한을 확인할 인터프리터 (반복 가능)")
    parser.add_argument("--candidate", default="HEAD", help="검사할 커밋 (작업 폴더 변경 제외)")
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument("--supply-approvals", type=Path, help="공급 이력 SQLite 파일 또는 오프라인 승인 디렉터리")
    parser.add_argument("--from-engine", help="건너뛰기 갱신의 공급 확인된 이전 엔진 SHA")
    parser.add_argument("--from-plugin", help="건너뛰기 갱신의 공급 확인된 이전 플러그인 SHA")
    args = parser.parse_args()
    if (args.from_engine and args.channel == "plugin") or (args.from_plugin and args.channel == "engine"):
        parser.error("출발 커밋은 검사하는 채널에만 지정하세요")
    repo = Path.cwd()
    env = {k: v for k, v in os.environ.items() if k not in
           ("VIRTUAL_ENV", "PYTHONPATH", "AUTODOCS_STANDARD_DIR", "AUTODOCS_STRICT", "PYTHONHOME")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INDEX="1")
    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir).resolve()
        old, new = tmp / "old", tmp / "new"
        previous = artifacts.export_commit(repo, args.previous, old)
        candidate = artifacts.export_commit(repo, args.candidate, new)
        plugin_old, plugin_commit = old, previous
        if args.previous_plugin is not None:
            plugin_old = tmp / "plugin-old"
            plugin_commit = artifacts.export_commit(repo, args.previous_plugin, plugin_old)
        prior = artifacts.receipt(new)
        history = artifacts.trusted_history(repo, prior, candidate, previous, plugin_commit,
                                            approvals=args.supply_approvals)
        inventory = release_files.inventory(new)
        index = verify(new, files=inventory, history=history, channel=args.channel)
        # Keep version comparisons tied to the latest delivered heads even for a skip upgrade.
        if args.from_engine is not None:
            history["engine"] = install_paths.origin(repo, args.supply_approvals, "engine",
                                                     args.from_engine, previous)
            old = tmp / "engine-start"
            previous = artifacts.export_commit(repo, args.from_engine, old)
        if args.from_plugin is not None:
            history["plugin"] = install_paths.origin(repo, args.supply_approvals, "plugin",
                                                     args.from_plugin, plugin_commit)
            plugin_old = tmp / "plugin-start"
            plugin_commit = artifacts.export_commit(repo, args.from_plugin, plugin_old)
        marker = yaml_io.load(new / ".standard/project.yaml")
        for i, python in enumerate(args.installer_python or [sys.executable]):
            installer_trial(tmp / f"installer-{i}", new, python, env)
        if args.channel in ("engine", "both"):
            if args.channel == "engine":
                env["AUTODOCS_ENGINE_ONLY"] = "1"
            wheel_trials(tmp, old, new, marker, env, history["engine"], inventory, index)
        if args.channel in ("plugin", "both"):
            plugin_trials(tmp, repo, plugin_commit, candidate, plugin_old, new, marker, args.scope, env,
                          history["plugin"], inventory)
        print(f"PASS {marker['standard_edition']} {previous}/{plugin_commit} -> {candidate} "
              f"scope={args.scope} channel={args.channel} upgrade/retry/fresh")


if __name__ == "__main__":
    try:
        main()
    except ARTIFACT_ERRORS as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        sys.exit(1)
