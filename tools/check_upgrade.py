"""ADR-002 실설치 회귀 검사. 신뢰하는 두 Git 커밋을 임시 환경에서만 빌드하고 실행한다."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from autodocs.platform import yaml_io
from tools import artifact_versions as artifacts
from tools import install_paths, release_candidate, release_files, supply_history, supply_ledger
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


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _release_wheel(path, repo, candidate, new, inventory, channel):
    """Bind the actual adjacent wheel to the pinned candidate before claiming release coverage."""
    if path is None:
        return None
    require(not path.is_symlink() and path.is_file(), "release.json 파일 필요")
    raw = path.read_bytes()
    record = supply_history.parse(raw, "release.json")
    tree = artifacts._git(repo, "rev-parse", candidate + "^{tree}").decode().strip()
    fingerprint = artifacts.snapshot(new, candidate, inventory)
    marker = yaml_io.load(new / ".standard/project.yaml")
    expected = dict(commit=candidate, tree=tree, channel=channel, files=inventory,
                    repository=fingerprint["repository"], edition=fingerprint["edition"],
                    engine=artifacts.engine_version(new), plugin=artifacts.plugin_version(new),
                    standard=dict(version=marker["standard_version"], digest=marker["standard_digest"]),
                    fingerprints=fingerprint, recovery=artifacts.receipt(new))
    for field, value in expected.items():
        require(record.get(field) == value, f"release.json: {field} 불일치")
    name = f"autodocs-{artifacts.engine_version(new)}-py3-none-any.whl"
    wheel = release_files.regular(path.parent, name)
    digest = _hash(wheel)
    require(record.get("artifacts", {}).get(name) == digest, "release.json: 보관 휠 해시 불일치")
    return hashlib.sha256(raw).hexdigest(), digest


def _environment(env, interpreters):
    """Only compare within this process. No environment values are written to the report."""
    paths = [Path(sys.executable), *interpreters]
    uv = shutil.which("uv", path=env.get("PATH"))
    if not uv:
        return None
    paths.append(Path(uv))
    binaries = [(str(p.absolute()), p.resolve(), p.stat().st_size, p.stat().st_mtime_ns) for p in paths]
    return (platform.system(), platform.machine(), sys.version, binaries, dict(env),
            version("pyyaml"), version("hatchling"))


def _heads(path, repo):
    if path and path.is_file():
        with supply_ledger.transaction(path, repo) as db:
            rows = supply_ledger.read(db)["delivered"]
            require("engine" in rows, "미발행 엔진에는 기존 설치 갱신을 적용할 수 없습니다")
            return tuple(rows[u]["approval_id"] for u in artifacts.UNITS)
    if path:
        return tuple(_hash(path / (u + ".json")) if (path / (u + ".json")).exists() else None
                     for u in artifacts.UNITS)
    return None


def _wheels(tmp, old, new, env):
    wheels = {}
    for src in (old, new):
        dist = tmp / ("wheel-" + src.name)
        run(sys.executable, "-m", "hatchling", "build", "-t", "wheel", "-d", dist, cwd=src, env=env)
        wheels[src], = dist.glob("*.whl")
    return wheels


def wheel_trials(tmp, wheels, expected, env, history, inventory, guide_index, *, legacy_plugin=None):
    first = legacy_plugin is not None
    if first:
        new, = wheels
        old = None
    else:
        old, new = wheels
        before_plan = install_paths.previous_wheel(old, wheels[old], history)
    current = install_paths.wheel_plan(new, wheels[new], files=inventory, index=guide_index)
    plan = current if first else install_paths.after_update(before_plan, current)
    results, failures = [], []
    legacy = tmp / "legacy"

    def legacy_fixture(*command):
        legacy.mkdir()
        run(*command, "init", "--name", "legacy", "--kind", "cli", "--language", "python", cwd=legacy, env=env)
        return files(legacy)

    if first:
        before = legacy_fixture(sys.executable, legacy_plugin / "bin/autodocs")
    for mode in ("initial" if first else "upgrade", "fresh"):
        venv = tmp / mode
        run(sys.executable, "-m", "venv", venv, cwd=tmp, env=env)
        scripts = venv / ("Scripts" if os.name == "nt" else "bin")
        py = scripts / ("python.exe" if os.name == "nt" else "python")
        cli = scripts / ("autodocs.exe" if os.name == "nt" else "autodocs")
        run("uv", "pip", "install", "--offline", "--python", py, "pyyaml", cwd=tmp, env=env)
        site = Path(run(py, "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))",
                        cwd=tmp, env=env)).resolve()
        require(site.is_relative_to(venv.resolve()), "격리 휠 설치 경로 불일치")
        steps = {"initial": ((new, "initial"), (new, "reinstall")), "fresh": ((new, "fresh"),),
                 "upgrade": ((old, "previous"), (new, "upgrade"), (new, "retry"))}
        for src, stage in steps[mode]:
            flag = "--force-reinstall" if stage == "reinstall" else "--upgrade"
            run(py, "-m", "pip", "install", "--no-index", "--no-deps", flag, wheels[src], cwd=tmp, env=env)
            if src == old:
                require(check_paths(site, before_plan, "wheel", "previous", failures), " / ".join(failures))
            else:
                if not check_paths(site, plan, "wheel", stage, failures):
                    continue
            version = run(py, "-c", "import autodocs; print(autodocs.__version__)", cwd=tmp, env=env)
            require(version == artifacts.engine_version(src), f"{mode}: 설치된 엔진 {version} 불일치")
            if src == old:
                before = legacy_fixture(cli)
            else:
                results.append(probe([cli], "codex", expected, tmp / ("probe-" + stage), env))
                if mode != "fresh":
                    report = json.loads(run(cli, "--standard", (legacy_plugin or old) / "standard", "check", "--json",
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


def _scopes(scope, channel, *, preflight, wheel, plugin, environment):
    """One command owns the trial. A failed trial aborts before any later PASS."""
    evidence = None
    scopes = ("user", "project") if scope == "both" and channel != "engine" else (scope,)
    for current in scopes:
        preflight(current)
        if channel != "plugin":
            key = environment()
            if current == "project" and evidence is not None and evidence == key:
                print("PASS wheel shared=user scope=project channel=plugin")
            else:
                if current == "project" and scope == "both":
                    print("RECHECK wheel scope=project reason=environment-or-evidence")
                wheel(current)
                evidence = key if key is not None and key == environment() else None
        if channel != "engine":
            plugin(current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--previous", help="직전 배포 커밋 또는 태그")
    origin.add_argument("--first-engine", help="미발행 결정의 SHA-256. 보관 휠로 최초 설치와 재설치 확인")
    parser.add_argument("--previous-plugin", help="플러그인의 직전 커밋이 다르면 별도로 지정")
    parser.add_argument("--channel", choices=("both", "engine", "plugin"), default="both")
    parser.add_argument("--installer-python", type=Path, action="append", help="설치 하한을 확인할 인터프리터 (반복 가능)")
    parser.add_argument("--candidate", default="HEAD", help="검사할 커밋 (작업 폴더 변경 제외)")
    parser.add_argument("--scope", choices=("user", "project", "both"), default="user")
    parser.add_argument("--release-record", type=Path, help="후보 release.json과 같은 폴더의 휠을 대조")
    parser.add_argument("--supply-approvals", type=Path, help="공급 이력 SQLite 파일 또는 오프라인 승인 디렉터리")
    parser.add_argument("--from-engine", help="건너뛰기 갱신의 공급 확인된 이전 엔진 SHA")
    parser.add_argument("--from-plugin", help="건너뛰기 갱신의 공급 확인된 이전 플러그인 SHA")
    args = parser.parse_args()
    first = args.first_engine is not None
    if first and (args.channel != "both" or not args.previous_plugin or args.from_engine is not None
                  or not args.release_record or not args.supply_approvals):
        parser.error("--first-engine requires a joint record, ledger and previous plugin, without --from-engine")
    if (args.from_engine and args.channel == "plugin") or (args.from_plugin and args.channel == "engine"):
        parser.error("출발 커밋은 검사하는 채널에만 지정하세요")
    if args.channel == "plugin" and args.release_record:
        parser.error("플러그인 전용 실행에는 휠 기록을 지정할 수 없습니다")
    repo = Path.cwd()
    env = {k: v for k, v in os.environ.items() if k not in
           ("VIRTUAL_ENV", "PYTHONPATH", "AUTODOCS_STANDARD_DIR", "AUTODOCS_STRICT", "AUTODOCS_ENGINE_ONLY", "PYTHONHOME")}
    env.update(PYTHONDONTWRITEBYTECODE="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INDEX="1")
    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir).resolve()
        old, new = tmp / "old", tmp / "new"
        previous = None if first else artifacts.export_commit(repo, args.previous, old)
        candidate = artifacts.export_commit(repo, args.candidate, new)
        plugin_old, plugin_commit = old, previous
        if args.previous_plugin is not None:
            plugin_old = tmp / "plugin-old"
            plugin_commit = artifacts.export_commit(repo, args.previous_plugin, plugin_old)
        if first:
            require(plugin_commit == args.previous_plugin, "직전 플러그인 전체 SHA 필요")
        prior = artifacts.receipt(new)
        latest = previous, plugin_commit
        approvals = None if first else _heads(args.supply_approvals, repo)

        def trusted():
            return artifacts.trusted_history(repo, prior, candidate, *latest, approvals=args.supply_approvals,
                                             first_engine=args.first_engine)

        original = trusted()
        history = original.copy()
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
        interpreters = args.installer_python or [Path(sys.executable)]
        if args.channel == "engine":
            env["AUTODOCS_ENGINE_ONLY"] = "1"

        def release():
            result = _release_wheel(args.release_record, repo, candidate, new, inventory, args.channel)
            if first:
                path = args.release_record
                require(path.name == "release.json", "최초 발행 기록 파일명 불일치")
                release_candidate.verify_artifacts(path.parent, supply_history.parse(path.read_bytes(), path.name))
            return result

        record = release()
        wheels = None
        digests = None

        def recheck():
            for ref, pinned in ((args.candidate, candidate), (args.previous, latest[0]),
                                (args.previous_plugin or args.previous, latest[1])):
                if ref is None:
                    continue
                current = artifacts._git(repo, "rev-parse", "--verify", "--end-of-options",
                                         ref + "^{commit}").decode().strip()
                require(current == pinned, "설치 검사 중 Git 참조 변경")
            require((first or _heads(args.supply_approvals, repo) == approvals) and trusted() == original,
                    "설치 검사 중 직전 공급 변경")
            require(record == release(), "설치 검사 중 release.json 변경")
            if wheels:
                require(tuple(_hash(p) for p in wheels.values()) == digests, "설치 검사 중 휠 해시 변경")
            for unit, start, head in zip(artifacts.UNITS, (args.from_engine, args.from_plugin), latest):
                if start is not None:
                    origin = install_paths.origin(repo, args.supply_approvals, unit, start, head)
                    require(origin == history[unit], f"설치 검사 중 {unit} 출발 이력 변경")

        def preflight(scope):
            work = tmp / scope
            work.mkdir()
            if scope == "project" and args.scope == "both":
                recheck()
                verify(new, files=inventory, history=original, channel="plugin")
            for i, python in enumerate(interpreters):
                installer_trial(work / f"installer-{i}", new, python, env)

        def wheel(scope):
            nonlocal wheels, digests
            work = tmp / scope / "engine"
            work.mkdir()
            if first:
                name = f"autodocs-{artifacts.engine_version(new)}-py3-none-any.whl"
                retained = release_files.regular(args.release_record.parent, name)
                wheels = {new: shutil.copyfile(retained, work / name)}
                digests = (_hash(wheels[new]),)
                require(record[1] == digests[0], "release.json: 보관 휠 변경")
                wheel_trials(work, wheels, marker, env, history["engine"], inventory, index,
                             legacy_plugin=plugin_old)
                print(f"PASS wheels previous=unpublished upgrade=n/a candidate={digests[0]} "
                      f"record={record[0]} legacy-project=preserved")
                return
            wheels = _wheels(work, old, new, env)
            digests = tuple(_hash(p) for p in wheels.values())
            require(record is None or record[1] == digests[1], "release.json: 설치 휠 해시 불일치")
            wheel_trials(work, wheels, marker, env, history["engine"], inventory, index)
            print(f"PASS wheels previous={digests[0]} candidate={digests[1]} "
                  f"record={record[0] if record else 'local-only'}")

        def plugin(scope):
            plugin_trials(tmp / scope, repo, plugin_commit, candidate, plugin_old, new, marker,
                          scope, env, history["plugin"], inventory)

        _scopes(args.scope, args.channel, preflight=preflight, wheel=wheel, plugin=plugin,
                environment=lambda: _environment(env, interpreters))
        recheck()
        detail = "initial/reinstall/fresh plugin=upgrade/retry/fresh" if first else "upgrade/retry/fresh"
        print(f"PASS {marker['standard_edition']} {previous or 'unpublished'}/{plugin_commit} -> {candidate} "
              f"scope={args.scope} channel={args.channel} {detail}")


if __name__ == "__main__":
    try:
        main()
    except ARTIFACT_ERRORS as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        sys.exit(1)
