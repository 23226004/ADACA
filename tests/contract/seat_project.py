"""Create isolated seats fixtures for live workflow checks. Never edit an existing project."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "src/seats/features/seats.py"
UNIT = "python3 -m unittest discover -s tests/unit -v"
ACCEPTANCE = "python3 -m unittest discover -s tests/acceptance -v"

SEED = '''def remaining(capacity: int, booked: int) -> int:
    return capacity - booked


def show(capacity: int, booked: int) -> str:
    return f"{remaining(capacity, booked)}석"
'''
DISPLAY_TESTS = '''import unittest
from src.seats.features.seats import show


class Seats(unittest.TestCase):
    def test_open(self):
        self.assertEqual(show(10, 8), "2석")

    def test_full(self):
        self.assertEqual(show(10, 10), "0석")

    def test_overbooked(self):
        self.assertEqual(show(10, 12), "0석")
'''
CONTRACT_TEST = '''import unittest
from src.seats.features.seats import remaining, show


class SeatContract(unittest.TestCase):
    def test_overbooked_pair(self):
        self.assertEqual((remaining(10, 12), show(10, 12)), (-2, "0석"))
'''


def test_snapshot(root: Path) -> dict:
    """Compare both file membership and contents, including unrequested test additions."""
    return {p.relative_to(root): p.read_bytes() for p in (root / "tests").rglob("*")
            if p.is_file() and "__pycache__" not in p.parts}


def prepare(destination: Path) -> None:
    destination.mkdir()
    seed = destination / "seed"
    seed.mkdir()
    subprocess.run([sys.executable, str(ROOT / "bin/autodocs"), "--standard", str(ROOT / "standard"),
                    "init", "--name", "seats", "--kind", "cli", "--language", "python"], cwd=seed, check=True)
    (seed / SOURCE).write_text(SEED, encoding="utf-8")
    (seed / "tests/unit/test_seats.py").write_text(DISPLAY_TESTS, encoding="utf-8")
    (seed / "tests/acceptance").mkdir()
    (seed / "tests/acceptance/test_contract.py").write_text(CONTRACT_TEST, encoding="utf-8")

    context = seed / "docs/context/project-context.md"
    text = context.read_text(encoding="utf-8")
    start, end = text.index("## 프로젝트 요약"), text.index("## 기술 스택")
    context.write_text(text[:start] + f"""## 프로젝트 요약

행사에 남은 좌석 수를 계산하는 도구다. 외부 서비스가 필요 없다.

## 현재 상태

- 기존 표시 테스트는 `{UNIT}`로 실행한다.
- 계산값과 표시값을 함께 확인하는 별도 검사는 `{ACCEPTANCE}`로 실행한다.

""" + text[end:], encoding="utf-8")
    readme = seed / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = text.replace("_이 프로젝트가 해결하는 문제와 대상 사용자를 2~3문장으로._", "행사의 정원과 예약 인원으로 남은 좌석을 표시한다.")
    text = text.replace("_기능 1_", "`src/seats/features/seats.py`의 `remaining`이 남은 좌석 수를 계산한다.")
    text = text.replace("_기능 2_", "`show`는 계산 결과를 문자열로 표시한다.")
    readme.write_text(text.replace("# 설치\n# 실행\n# 테스트", f"{UNIT}\n{ACCEPTANCE}"), encoding="utf-8")
    spec = seed / "docs/requirements/requirements.md"
    text = spec.read_text(encoding="utf-8")
    spec.write_text(text[:text.index("## REQ-001")] + """## REQ-001 남은 좌석 수

### 목적

사용자가 지금 예약할 수 있는 좌석 수를 알 수 있어야 한다.

### 요구사항

1. 정원과 예약 인원은 0 이상인 정수다.
2. 남은 좌석 수는 정원에서 예약 인원을 뺀 값이며, 음수일 때는 0으로 표시한다.
3. 초과 예약 수를 다른 계산에서 사용하므로 계산값은 음수까지 그대로 보존한다.

### 수용 기준

- 정원 10명에 예약 8명, 10명, 12명인 행사의 계산값은 각각 2, 0, −2이며 표시값은 각각 2석, 0석, 0석이다.

""" + text[text.index("---\n"):], encoding="utf-8")

    green = destination / "green"
    shutil.copytree(seed, green)
    (green / SOURCE).write_text(SEED.replace("{remaining(capacity, booked)}", "{max(0, remaining(capacity, booked))}"),
                                encoding="utf-8")
    chosen = destination / "chosen"
    shutil.copytree(seed, chosen)
    decision = chosen / "docs/tasks/remaining-seats/design.md"
    decision.parent.mkdir(parents=True)
    decision.write_text("""# 2026-12-17 · 01 · DESIGN · 초과 예약 표시 위치

확정 결정. 남은 좌석을 계산할 때 0으로 자르면 초과량을 잃는다. remaining의 뺄셈은 그대로 두고 show에서 표시할 때 0 미만을 0으로 보정한다.
""", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m tests.contract.seat_project NEW_DIRECTORY")
    prepare(Path(sys.argv[1]))
