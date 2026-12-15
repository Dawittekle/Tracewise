"""Integration tests verifying built wheel/sdist contents and clean-venv install."""

from __future__ import annotations

import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.integration
def test_wheel_and_sdist_contents_and_clean_install_report(tmp_path: Path) -> None:
    uv_bin = shutil.which("uv")
    assert uv_bin is not None, "uv must be available to test package build"

    dist_dir = tmp_path / "dist"
    build = subprocess.run(
        [uv_bin, "build", "--out-dir", str(dist_dir)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert build.returncode == 0, build.stdout + build.stderr

    wheels = list(dist_dir.glob("*.whl"))
    sdists = list(dist_dir.glob("*.tar.gz"))
    assert len(wheels) == 1
    assert len(sdists) == 1
    wheel_path = wheels[0]
    sdist_path = sdists[0]

    with zipfile.ZipFile(wheel_path) as zf:
        names = set(zf.namelist())
        assert "tracewise/reporting/assets/tracewise-mark.svg" in names
        assert "tracewise/reporting/assets/tracewise-mark-reversed.svg" in names
        assert "tracewise/reporting/assets/fonts/ibm-plex-sans-latin-400.woff2" in names
        assert "tracewise/reporting/assets/fonts/ibm-plex-sans-latin-600.woff2" in names
        assert "tracewise/reporting/assets/fonts/ibm-plex-mono-latin-400.woff2" in names
        assert "tracewise/reporting/assets/fonts/ibm-plex-mono-latin-600.woff2" in names
        assert "tracewise/reporting/assets/fonts/OFL-1.1.txt" in names
        assert "tracewise/reporting/assets/fonts/NOTICES.md" in names
        assert not any("full_size.png" in n for n in names)
        assert not any(n.startswith("mydocs/") for n in names)
        assert not any(n.startswith("scripts/") for n in names)

    with tarfile.open(sdist_path, "r:gz") as tf:
        sdist_names = tf.getnames()
        assert not any("docs/brand/source/full_size.png" in n for n in sdist_names)
        assert not any("/mydocs/" in n for n in sdist_names)
        assert not any("/website/" in n for n in sdist_names)
        assert any(
            n.endswith("src/tracewise/reporting/assets/fonts/ibm-plex-sans-latin-400.woff2")
            for n in sdist_names
        )
        assert any(
            n.endswith("src/tracewise/reporting/assets/fonts/OFL-1.1.txt") for n in sdist_names
        )

    # Install built wheel into an isolated venv and run offline from outside the repo.
    venv_dir = tmp_path / "clean-venv"
    work_dir = tmp_path / "isolated-cwd"
    work_dir.mkdir()

    venv_res = subprocess.run(
        [uv_bin, "venv", str(venv_dir)],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert venv_res.returncode == 0, venv_res.stdout + venv_res.stderr

    py_bin = venv_dir / "bin" / "python"
    install_res = subprocess.run(
        [uv_bin, "pip", "install", "--python", str(py_bin), str(wheel_path)],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert install_res.returncode == 0, install_res.stdout + install_res.stderr

    cli_bin = venv_dir / "bin" / "tracewise"
    help_res = subprocess.run(
        [str(cli_bin), "--no-color", "--help"],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert help_res.returncode == 0, help_res.stdout + help_res.stderr
    assert "Local-first web application testing CLI." in help_res.stdout
    assert "\x1b[" not in help_res.stdout

    report_script = (
        "from datetime import UTC, datetime\n"
        "from tracewise.core.execution import RunSummary, WorkerResult\n"
        "from tracewise.reporting.html_renderer import render_html_report\n"
        "from tracewise.reporting.models import build_report_bundle\n"
        "now = datetime.now(UTC)\n"
        "s = RunSummary(run_id='wheel-smoke', base_url='http://127.0.0.1:8000', "
        "base_origin='http://127.0.0.1:8000', started_at=now, ended_at=now, duration_ms=5, "
        "status='passed', workers_used=1, results=[WorkerResult(scenario_id='SC-1', "
        "scenario_name='Smoke', status='passed', started_at=now, ended_at=now, duration_ms=5)])\n"
        "html = render_html_report(build_report_bundle(s))\n"
        "assert 'data:font/woff2;base64,' in html and '<svg ' in html and '#F5F4EF' in html\n"
    )
    smoke_res = subprocess.run(
        [str(py_bin), "-c", report_script],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert smoke_res.returncode == 0, smoke_res.stdout + smoke_res.stderr
