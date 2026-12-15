"""Docker smoke tests verifying non-root runtime, exclusions, and CLI health."""

import json
import subprocess

import pytest


@pytest.mark.docker
def test_docker_compose_smoke() -> None:
    build = subprocess.run(
        ["docker", "compose", "build", "tracewise"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr

    user_res = subprocess.run(
        ["docker", "compose", "run", "--rm", "--entrypoint", "id", "tracewise", "-un"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert user_res.returncode == 0, user_res.stderr
    assert user_res.stdout.strip() == "pwuser"

    leak_res = subprocess.run(
        [
            "docker",
            "compose",
            "run",
            "--rm",
            "--entrypoint",
            "sh",
            "tracewise",
            "-c",
            "test ! -e /app/mydocs && test ! -e /app/.git && test ! -e /app/.env",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert leak_res.returncode == 0, leak_res.stderr

    doctor_res = subprocess.run(
        ["docker", "compose", "run", "--rm", "tracewise", "doctor", "--json"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert doctor_res.returncode == 0, doctor_res.stderr
    payload = json.loads(doctor_res.stdout)
    by_name = {item["name"]: item for item in payload["checks"]}
    assert by_name["playwright"]["status"] == "ok"
    assert by_name["container_shm"]["status"] == "ok"


@pytest.mark.docker
def test_docker_compose_scan_demo_app() -> None:
    up = subprocess.run(
        ["docker", "compose", "up", "-d", "--build", "demo-app"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert up.returncode == 0, up.stderr
    try:
        scan = subprocess.run(
            [
                "docker",
                "compose",
                "run",
                "--rm",
                "tracewise",
                "scan",
                "--url",
                "http://demo-app:8000",
                "--allow-private-networks",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert scan.returncode == 0, scan.stderr
        model = json.loads(scan.stdout)
        assert model["schema_version"] == 1
        paths = {r["path"] for r in model["routes"]}
        assert {"/", "/products", "/feedback"}.issubset(paths)

        test_res = subprocess.run(
            [
                "docker",
                "compose",
                "run",
                "--rm",
                "tracewise",
                "test",
                "--url",
                "http://demo-app:8000",
                "--scenarios",
                "/app/examples/scenarios/SC-001-browse-product.json",
                "--allow-private-networks",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert test_res.returncode == 0, test_res.stderr
        summary = json.loads(test_res.stdout)
        assert summary["status"] == "passed"
        assert summary["results"][0]["scenario_id"] == "SC-001"

        # Verify SQLite run persistence survives container exit on /data volume
        latest_res = subprocess.run(
            ["docker", "compose", "run", "--rm", "tracewise", "runs", "latest", "--json"],
            check=False,
            capture_output=True,
            text=True,
        )
        assert latest_res.returncode == 0, latest_res.stderr
        latest_summary = json.loads(latest_res.stdout)
        assert latest_summary["run_id"] == summary["run_id"]

        # Verify concurrent workers=2 + broken-page detection inside container
        conc_res = subprocess.run(
            [
                "docker",
                "compose",
                "run",
                "--rm",
                "tracewise",
                "test",
                "--url",
                "http://demo-app:8000",
                "--scenarios",
                "/app/examples/scenarios/SC-003-broken-page-detection.json",
                "--workers",
                "2",
                "--allow-private-networks",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert conc_res.returncode == 0, conc_res.stderr
        conc_summary = json.loads(conc_res.stdout)
        categories = {f["category"] for f in conc_summary["findings"]}
        assert {"pageerror", "http_5xx"}.issubset(categories)

        # Verify headless container fails closed for OS keyring
        ai_status_res = subprocess.run(
            ["docker", "compose", "run", "--rm", "tracewise", "ai", "auth", "status", "--json"],
            check=False,
            capture_output=True,
            text=True,
        )
        assert ai_status_res.returncode == 0, ai_status_res.stderr
        ai_statuses = json.loads(ai_status_res.stdout)
        assert all(item["backend_approved"] is False for item in ai_statuses)
    finally:
        subprocess.run(["docker", "compose", "down"], check=False, capture_output=True)
