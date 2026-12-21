"""autodocs CLI — 얇은 디스패처. 판단 로직은 features 에만 있다.

  autodocs audit  [--json]                     준수 상태 판정 (new/legacy/partial/compliant)
  autodocs check  [--json] [--override 사유]    audit 와 같으나 error 가 있으면 exit 1 (PR 게이트용)
                                               --override 는 .standard/overrides.log 에 기록되며 AUTODOCS_STRICT=1 이면 금지
  autodocs init   --name X --kind web --language python [--api] [--db] [--preset generic] [--no-adapters]
  autodocs adopt  (init 과 동일 인자)            기존 프로젝트: 마커·문서 생성 + 계층 배치 계획서
  autodocs workflow --tool codex|claude        단계별 원칙, 점검 질문과 근거 조회

exit code: 0 통과 · 1 위반 있음 · 2 엔진/사용 오류 (잘못된 입력, 표준 없음, 예외)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from autodocs.features import adopt, audit, init, layout, profile as profile_mod, project, report, workflow
from autodocs.foundation import AutodocsError, safe_path
from autodocs.platform import fs, guides, standard

# Claude 시작 안내와 실제 인자 등록이 같은 명령·옵션 이름을 사용한다.
AUDIT_COMMAND = "audit"
CHECK_COMMAND = "check"
JSON_OPTION = "--json"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):   # cp949 등 비UTF-8 콘솔에서 아이콘 때문에 죽지 않게
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    try:
        args = _parser().parse_args(argv)
        entry = standard.read_entry(standard.locate(args.standard))
        return args.func(args, project.load(entry, args.root))
    except AutodocsError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except SystemExit as e:                    # argparse 오류 → 2 (사용 오류)
        return 2 if e.code else 0
    except Exception as e:  # noqa: BLE001 — 어떤 예외도 "위반 있음(1)" 과 섞이면 안 된다
        print(f"internal error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="autodocs", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=Path.cwd(), help="프로젝트 루트 (기본: cwd)")
    p.add_argument("--standard", type=Path, default=None, help="standard/ 디렉터리 (기본: 자동 탐색)")
    sub = p.add_subparsers(dest="cmd", required=True)

    for name, strict in ((AUDIT_COMMAND, False), (CHECK_COMMAND, True)):
        s = sub.add_parser(name)
        s.add_argument(JSON_OPTION, dest="json", action="store_true", help="검사 결과를 JSON으로 표준 출력에 기록")
        if strict:
            s.add_argument("--override", metavar="REASON", default=None,
                           help="위반이 있어도 exit 0. 사유가 출력에 남는다 (긴급 탈출구)")
        s.set_defaults(func=_cmd_audit, strict=strict)

    for name, fn in (("init", _cmd_init), ("adopt", _cmd_adopt)):
        s = sub.add_parser(name)
        s.add_argument("--name", required=True)
        s.add_argument("--kind", required=True)
        s.add_argument("--language", required=True)
        s.add_argument("--api", action="store_true", dest="has_api", default=argparse.SUPPRESS)
        s.add_argument("--db", action="store_true", dest="has_database", default=argparse.SUPPRESS)
        s.add_argument("--preset", default=None, dest="layout_preset", help="기본: 언어별 default_for (Python=python-package)")
        s.add_argument("--no-adapters", action="store_true", help="CLAUDE.md 등 포인터 파일을 만들지 않음")
        s.set_defaults(func=fn)
    s = sub.add_parser("workflow", help="단계별 원칙과 인계 근거 조회 (읽기 전용)")
    s.add_argument("--tool", required=True, choices=("codex", "claude"))
    s.add_argument("--lang", default="ko", choices=guides.LANGUAGES)
    s.add_argument("--context", help="작업자가 선택한 검토 조건")
    s.add_argument("--stage", choices=guides.STAGES)
    s.add_argument(JSON_OPTION, dest="json", action="store_true")
    s.set_defaults(func=_cmd_workflow)
    return p


def _cmd_workflow(args, target: project.Project) -> int:
    if target.marker_error:
        raise AutodocsError(target.marker_error)
    model = target.manifest
    snapshot = fs.scan(target.root, model["scan"]) if "work_documents" in model["workflow"] else None
    view = workflow.describe(model, args.tool, args.lang, args.context, args.stage, snapshot=snapshot)
    print(json.dumps(view, indent=2, ensure_ascii=False) if args.json else workflow.text(view))
    return 0


def _cmd_audit(args, target: project.Project) -> int:
    manifest = target.manifest
    rep = audit.execute(target)
    override = getattr(args, "override", None)
    print(report.json_str(rep, override=override) if args.json else report.text(rep, override=override))
    if not args.strict or rep.ok:
        return 0
    if override:
        if os.environ.get("AUTODOCS_STRICT", "").lower() in ("1", "true", "yes"):
            print(f"error: AUTODOCS_STRICT 환경에서는 --override 를 쓸 수 없습니다 (위반 {len(rep.errors)}건)", file=sys.stderr)
            return 1
        _log_override(args.root, manifest["compliance"]["override_log"], override, rep)
        print(f"OVERRIDE: 위반 {len(rep.errors)}건을 사유 '{override}' 로 통과시킴 ({manifest['compliance']['override_log']} 에 기록)", file=sys.stderr)
        return 0
    return 1


def _log_override(root: Path, log_rel: str, reason: str, rep) -> None:
    """탈출구 사용 흔적. 저장소에 남아 리뷰·감사에서 보인다."""
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} | {reason} | " \
           f"{'; '.join(f'[{f.check_id}] {f.message}' for f in rep.errors)}\n"
    path = safe_path(root, log_rel)
    if path.is_symlink():
        raise AutodocsError("overrides.log 가 심볼릭 링크입니다 — 감사 로그는 일반 파일이어야 합니다")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)


def _profile(args, manifest: dict):
    return profile_mod.from_dict(manifest, {
        "name": args.name, "kind": args.kind, "language": args.language,
        **{k: vars(args)[k] for k in ("has_api", "has_database") if k in vars(args)},
        "layout_preset": args.layout_preset or layout.default_preset(manifest, args.language),
        "standard_version": manifest["standard"]["version"],
    })


def _cmd_init(args, target: project.Project) -> int:
    res = init.execute(target, _profile(args, target.manifest), with_adapters=not args.no_adapters)
    _print_init(res)
    return 0


def _cmd_adopt(args, target: project.Project) -> int:
    res, plan = adopt.execute(target, _profile(args, target.manifest), with_adapters=not args.no_adapters)
    _print_init(res)
    print(f"\n다음: {plan} 의 미분류 파일 표를 채운 뒤 이동을 실행하고 `autodocs check` 를 돌리세요.")
    return 0


def _print_init(res: init.InitResult) -> None:
    for p in res.created:
        print(f"+ {p}")
    for p in res.skipped:
        print(f"= {p} (이미 있음, 유지)")
    for w in res.warnings:
        print(f"! {w}")
    print(f"\n{len(res.created)} created, {len(res.skipped)} kept")


if __name__ == "__main__":
    sys.exit(main())
