"""The verifier must pass a correct lab and fail a broken one."""

from __future__ import annotations

import shutil

from labkit.check import FIXTURES, main


def test_replay_passes_the_documented_state(tmp_path):
    report = tmp_path / "r.md"
    assert main(["--lab", "s1", "--replay", "--report", str(report)]) == 0
    body = report.read_text()
    assert "PASS" in body and "FAIL" not in body


def test_a_downed_link_fails(tmp_path):
    """Break the trunk on ACC1: the cabling check must catch it, not the YAML."""
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES / "s1", fixtures / "s1")
    brief = fixtures / "s1" / "ACC1" / "show-ip-interface-brief.txt"
    brief.write_text(brief.read_text().replace(
        "GigabitEthernet0/0     unassigned      YES unset  up                    up",
        "GigabitEthernet0/0     unassigned      YES unset  down                  down"))
    assert main(["--lab", "s1", "--replay", str(fixtures)]) == 1


def test_a_missing_recording_is_reported_not_crashed(tmp_path):
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES / "s1", fixtures / "s1")
    (fixtures / "s1" / "CORE1" / "show-ip-ospf-neighbor.txt").unlink()
    assert main(["--lab", "s1", "--replay", str(fixtures)]) == 1


def test_report_cells_are_single_line(tmp_path):
    from labkit.check import write_report
    rows = [{"node": "CORE1", "why": "w", "command": "show i", "ok": True,
             "detail": "line one\nline two | pipe"}]
    path = tmp_path / "r.md"
    write_report(path, "S1", rows)
    table = [ln for ln in path.read_text().splitlines() if ln.startswith("| PASS")]
    assert len(table) == 1 and "line two" in table[0] and "\\|" in table[0]


def test_fixtures_exist_for_every_check():
    """A check with no recorded output can only ever fail — keep the two in sync."""
    from labkit.check import load_checks
    missing = []
    for chk in load_checks("s1"):
        name = chk["command"].lower().replace(" ", "-").replace("/", "-")
        if not (FIXTURES / "s1" / chk["node"] / (name + ".txt")).exists():
            missing.append((chk["node"], name))
    assert missing == []
