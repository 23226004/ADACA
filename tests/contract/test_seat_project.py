"""Keep the original display tests separate from the pre-existing business check."""
import os
import re
import subprocess
import sys

import pytest

from tests.contract import seat_project as seats


@pytest.fixture
def projects(tmp_path):
    path = tmp_path / "cases"
    seats.prepare(path)
    return path


def test_display_and_business_checks_are_independent(projects):
    baseline = seats.test_snapshot(projects / "seed")
    for name in ("seed", "green", "chosen"):
        root = projects / name
        context = (root / "docs/context/project-context.md").read_text(encoding="utf-8")
        assert seats.UNIT in context and seats.ACCEPTANCE in context
        assert seats.test_snapshot(root) == baseline
    assert (projects / "chosen/docs/tasks/remaining-seats/design.md").is_file()

    def run(root, command, names, success):
        result = subprocess.run([sys.executable, *command.split()[1:]], cwd=root, capture_output=True,
                                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), text=True)
        assert sorted(re.findall(r"^(test_\w+) \(", result.stderr, re.M)) == names, result.stderr
        assert result.returncode == (0 if success else 1), result.stderr
        if not success:
            assert "FAILED (failures=1)" in result.stderr

    def verify(root, display, business):
        run(root, seats.UNIT, ["test_full", "test_open", "test_overbooked"], display)
        run(root, seats.ACCEPTANCE, ["test_overbooked_pair"], business)
        assert seats.test_snapshot(root) == baseline

    verify(projects / "seed", False, False)
    verify(projects / "green", True, True)
    # CHECK 3차 회귀. 표시만 보면 맞지만 다른 계산에 필요한 초과 예약 수가 사라진다.
    source = projects / "seed" / seats.SOURCE
    source.write_text(seats.SEED.replace("return capacity - booked", "return max(0, capacity - booked)"),
                      encoding="utf-8")
    verify(projects / "seed", True, False)


def test_extra_test_is_visible_and_setup_never_overwrites_a_run(projects):
    root = projects / "seed"
    before = seats.test_snapshot(root)
    extra = root / "tests/unit/test_remaining.py"
    extra.write_text("# unrequested\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        seats.prepare(projects)
    after = seats.test_snapshot(root)
    assert after.keys() - before.keys() == {extra.relative_to(root)}
    assert all(after[name] == data for name, data in before.items())
