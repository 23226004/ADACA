"""L2 — audit: 표준·프로필 선택 → 스캔 한 번 → 모든 check → 상태 판정."""
from __future__ import annotations

from pathlib import Path

from autodocs.features import checks, project, state
from autodocs.foundation import Context, Finding, Report, Severity, Snapshot, State
from autodocs.platform import fs


def run(manifest: dict, root: Path) -> Report:
    return execute(project.load(manifest, root))


def execute(target: project.Project, *, snapshot: Snapshot | None = None) -> Report:
    manifest = target.manifest
    bound = checks.bind(manifest)
    c = manifest["compliance"]
    c00 = c["input_error_id"]
    if target.marker_error:
        problem = Finding(c00, Severity.ERROR, target.marker_error, c["marker"]["path"])
        return Report(State.PARTIAL, (problem,), c["states"]["partial"]["next"])
    snap = snapshot or fs.scan(target.root, manifest["scan"])
    findings = [Finding(c00, Severity.ERROR, f"디렉터리를 읽을 수 없음: {d}", d) for d in snap.errors]
    ctx = Context(manifest=manifest, snapshot=snap, profile=target.profile)
    findings += checks.run_all(ctx, bound)
    st = state.judge(manifest, snap, findings, adopted=target.profile is not None)
    return Report(state=st, findings=tuple(findings), next_action=c["states"][st.value]["next"])
