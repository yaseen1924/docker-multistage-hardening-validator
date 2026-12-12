"""Tests for Dockerfile CIS hardening validator and FastAPI sample service."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

from docker_validator.cli import format_markdown, main
from docker_validator.rules import lint_dockerfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sample_app"))

from app.main import app as sample_fastapi_app  # noqa: E402


def test_hardened_dockerfiles_pass_all_checks() -> None:
    dockerfiles = [
        ROOT / "dockerfiles" / "python-fastapi" / "Dockerfile",
        ROOT / "dockerfiles" / "java-sonarqube" / "Dockerfile",
        ROOT / "dockerfiles" / "node-service" / "Dockerfile",
    ]
    root_ignore = ROOT / ".dockerignore"
    for df in dockerfiles:
        report = lint_dockerfile(df, dockerignore_path=root_ignore)
        assert report.stages == 2
        assert report.score == 100
        assert report.passed is True
        assert report.findings == []


def test_insecure_dockerfile_triggers_expected_rules() -> None:
    report = lint_dockerfile(ROOT / "examples" / "Dockerfile.insecure")
    rule_ids = {f.rule_id for f in report.findings}
    assert report.passed is False
    assert {
        "DKR-001",
        "DKR-002",
        "DKR-003",
        "DKR-004",
        "DKR-005",
        "DKR-006",
        "DKR-007",
        "DKR-009",
        "DKR-010",
        "DKR-011",
        "DKR-012",
    }.issubset(rule_ids)
    assert "DKR-002" in format_markdown(report)


def test_sample_fastapi_app_health_and_security_headers() -> None:
    client = TestClient(sample_fastapi_app)
    r_health = client.get("/healthz")
    r_ready = client.get("/readyz")
    r_info = client.get("/api/v1/info")

    assert r_health.status_code == 200
    assert r_health.json() == {"status": "healthy"}
    assert r_ready.json() == {"status": "ready"}
    assert r_info.headers["X-Content-Type-Options"] == "nosniff"
    assert r_info.headers["X-Frame-Options"] == "DENY"


def test_cli_exit_codes() -> None:
    hardened = str(ROOT / "dockerfiles" / "python-fastapi" / "Dockerfile")
    insecure = str(ROOT / "examples" / "Dockerfile.insecure")
    assert main(["lint", hardened, "--dockerignore", str(ROOT / ".dockerignore"), "--strict"]) == 0
    assert main(["lint", insecure, "--strict"]) == 1
    assert main(["lint", str(ROOT / "missing.Dockerfile")]) == 2
