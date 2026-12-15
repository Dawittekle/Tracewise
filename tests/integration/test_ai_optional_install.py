"""Integration test verifying core wheel works without optional AI extras."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.integration
def test_clean_wheel_without_ai_extras_runs_core_and_gives_actionable_ai_hints(
    tmp_path: Path,
) -> None:
    uv_bin = shutil.which("uv")
    assert uv_bin is not None, "uv must be available"

    dist_dir = tmp_path / "dist"
    build = subprocess.run(
        [uv_bin, "build", "--wheel", "--out-dir", str(dist_dir)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert build.returncode == 0, build.stdout + build.stderr
    wheels = list(dist_dir.glob("*.whl"))
    assert len(wheels) == 1

    venv_dir = tmp_path / "clean-venv"
    work_dir = tmp_path / "isolated-cwd"
    work_dir.mkdir()

    assert (
        subprocess.run(
            [uv_bin, "venv", str(venv_dir)],
            cwd=work_dir,
            capture_output=True,
            text=True,
            check=False,
        ).returncode
        == 0
    )

    py_bin = venv_dir / "bin" / "python"
    install_res = subprocess.run(
        [uv_bin, "pip", "install", "--python", str(py_bin), str(wheels[0])],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert install_res.returncode == 0, install_res.stdout + install_res.stderr

    cli_bin = venv_dir / "bin" / "tracewise"
    providers_res = subprocess.run(
        [str(cli_bin), "ai", "providers", "--json"],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert providers_res.returncode == 0, providers_res.stdout + providers_res.stderr
    providers_data = json.loads(providers_res.stdout)
    assert all(p["sdk_installed"] is False for p in providers_data["providers"])

    # Verify pricing_catalog.json is bundled and missing SDK / keyring produce TracewiseError hints.
    probe_script = (
        "import importlib.util\n"
        "assert importlib.util.find_spec('openai') is None\n"
        "assert importlib.util.find_spec('anthropic') is None\n"
        "assert importlib.util.find_spec('google') is None\n"
        "assert importlib.util.find_spec('keyring') is None\n"
        "from tracewise.core.errors import CredentialError, ProviderError\n"
        "from tracewise.credentials.policy import verify_keyring_backend\n"
        "from tracewise.llm.pricing import load_pricing_catalog\n"
        "from tracewise.llm.registry import require_sdk_installed\n"
        "assert load_pricing_catalog().catalog_version == '2026-12-14'\n"
        "try:\n"
        "    require_sdk_installed('openai')\n"
        "    raise AssertionError('Expected ProviderError')\n"
        "except ProviderError as exc:\n"
        "    assert 'uv sync --extra ai-openai' in str(exc)\n"
        "try:\n"
        "    verify_keyring_backend()\n"
        "    raise AssertionError('Expected CredentialError')\n"
        "except CredentialError as exc:\n"
        "    assert 'ai-keyring' in (exc.hint or '')\n"
    )
    probe_res = subprocess.run(
        [str(py_bin), "-c", probe_script],
        cwd=work_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert probe_res.returncode == 0, probe_res.stdout + probe_res.stderr
