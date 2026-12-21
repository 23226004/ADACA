#!/usr/bin/env python3
"""SessionStart — 프로젝트 준수 상태를 세션 컨텍스트로 주입한다.

SessionStart 에서는 plain stdout 이 그대로 Claude 의 컨텍스트가 된다.
new/legacy 면 어떤 커맨드를 쓸지, partial 이면 무엇이 빠졌는지 첫 메시지 전에 알게 한다.
"""
import shlex
from pathlib import Path

from _common import MAX_CHARS, PLUGIN_ROOT, emit, guarded, load_project, read_payload, summarize

_CMD = {"new": "/std-init", "legacy": "/std-adopt", "partial": "/std-audit", "compliant": None}


def _report_help() -> str:
    from autodocs.cli import AUDIT_COMMAND, CHECK_COMMAND, JSON_OPTION

    # 훅의 환경 변수는 사용자의 터미널에 없을 수 있다. 실제 설치 경로를 사용한다.
    home = Path.home()
    root = ('"$HOME"/' + shlex.quote(PLUGIN_ROOT.relative_to(home).as_posix())
            if PLUGIN_ROOT.is_relative_to(home) else shlex.quote(PLUGIN_ROOT.as_posix()))
    save = f"{CHECK_COMMAND} {JSON_OPTION} > check-result.json"
    return (
        f"[autodocs CLI] 프로젝트 루트에서 문서 검사는 `autodocs {CHECK_COMMAND}`, "
        f"상태 조회는 `autodocs {AUDIT_COMMAND}`로 한다. 두 명령 모두 {JSON_OPTION}을 지원한다.\n"
        f"JSON 저장을 물으면 `autodocs {save}`를 안내한다. 기본 출력은 텍스트이므로 {JSON_OPTION}이 필수다. "
        f"위반이 있어도 {CHECK_COMMAND}는 JSON을 출력하고 종료 코드 1을 반환한다.\n"
        f"셸에서 autodocs를 찾지 못할 때 쓸 수 있는 플러그인 명령도 함께 안내한다.\n"
        f"`sh {root}/bin/py.sh {root}/bin/autodocs {save}`"
    )


def main() -> None:
    payload = read_payload()
    target = load_project(payload)
    from autodocs.features import audit
    from autodocs.platform import fs
    snapshot = None if target.marker_error else fs.scan(target.root, target.manifest["scan"])
    report = audit.execute(target, snapshot=snapshot)
    if target.marker_error:
        emit(text=f"{_report_help()}\n{summarize(report)}"[:MAX_CHARS])
        return
    from autodocs.foundation import norm_rel
    from autodocs.features.workflow import document_instructions, summary_instructions
    context_path = norm_rel(target.manifest["docs"]["types"]["project_context"]["path"])
    text = summarize(report)
    cmd = _CMD.get(report.state.value)
    if cmd:
        text += f"\n권장: {cmd} 를 실행하거나 사용자에게 제안하세요."
    text += f"\n{context_path} 문서를 먼저 읽고 standard-workflow 스킬을 따르세요. 적용 표준은 {target.ref.edition} {target.ref.version}입니다."
    # 긴 진단이 잘려도 첫 질문에서 필요한 요약과 CLI 안내는 보존한다.
    summary = summary_instructions(target.manifest)
    documents = document_instructions(target.manifest, snapshot)
    emit(text="\n".join(filter(None, (summary, documents, _report_help(), text)))[:MAX_CHARS])


guarded(main)
