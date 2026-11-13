"""Unit tests for `tracewise doctor` diagnostics."""

from pathlib import Path

import pytest

from tracewise.config.doctor import run_doctor


@pytest.mark.unit
def test_doctor_warns_when_optional_tools_missing(tmp_path: Path) -> None:
    report = run_doctor(
        workspace=tmp_path / ".tracewise",
        python_version=(3, 13, 9),
        playwright_probe=lambda: (False, "Playwright not installed."),
        which_fn=lambda _name: None,
        is_container=False,
    )
    assert report.overall_status == "warn"
    assert not report.has_failures
    by_name = {c.name: c for c in report.checks}
    assert by_name["python"].status == "ok"
    assert by_name["workspace"].status == "ok"
    assert by_name["playwright"].status == "warn"
    assert by_name["k6"].status == "warn"
    assert by_name["container_shm"].status == "ok"


@pytest.mark.unit
def test_doctor_fails_on_unsupported_python(tmp_path: Path) -> None:
    report = run_doctor(
        workspace=tmp_path / ".tracewise",
        python_version=(3, 10, 0),
        playwright_probe=lambda: (True, "ok"),
        which_fn=lambda _name: "/usr/bin/k6",
        is_container=False,
    )
    assert report.overall_status == "fail"
    assert report.has_failures


@pytest.mark.unit
def test_doctor_fails_on_invalid_config(tmp_path: Path) -> None:
    ws = tmp_path / ".tracewise"
    ws.mkdir()
    (ws / "config.yaml").write_text("version: 999\n", encoding="utf-8")

    report = run_doctor(
        workspace=ws,
        python_version=(3, 13, 9),
        playwright_probe=lambda: (True, "ok"),
        which_fn=lambda _name: "/usr/bin/k6",
        is_container=False,
    )
    assert report.has_failures
    by_name = {c.name: c for c in report.checks}
    assert by_name["workspace"].status == "fail"
