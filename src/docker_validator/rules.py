"""12 CIS Docker Benchmark & DevSecOps container hardening rules."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

from docker_validator.parser import ParsedDockerfile, parse_dockerfile

SEVERITY_DEDUCTION = {
    "CRITICAL": 25,
    "HIGH": 15,
    "MEDIUM": 10,
    "LOW": 5,
}

_SECRET_KV_RE = re.compile(
    r"(?i)\b([A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_KEY|PRIVATE_KEY)[A-Z0-9_]*)"
    r"\s*(?:=|\s)\s*(['\"]?[^\s'\"]{4,}['\"]?)"
)
_PIPE_SHELL_RE = re.compile(r"(?i)(?:curl|wget)[^\n|]*\|\s*(?:bash|sh)\b")


@dataclass
class DockerFinding:
    """Single Dockerfile security or best-practice finding."""

    rule_id: str
    severity: str
    line: int
    message: str
    remediation: str


@dataclass
class DockerLintReport:
    """Aggregated Dockerfile linting result."""

    target: str
    stages: int
    score: int
    passed: bool
    findings: list[DockerFinding]

    def to_dict(self) -> dict:
        return {
            "target": self.target,
            "stages": self.stages,
            "score": self.score,
            "passed": self.passed,
            "finding_count": len(self.findings),
            "findings": [asdict(f) for f in self.findings],
        }


def evaluate_dockerfile(
    parsed: ParsedDockerfile,
    target: str = "Dockerfile",
    dockerignore_text: str | None = None,
) -> DockerLintReport:
    """Evaluate a `ParsedDockerfile` against 12 CIS-aligned rules."""
    findings: list[DockerFinding] = []
    final_stage = parsed.stages[-1]

    # DKR-001: No :latest or untagged base image
    for stage in parsed.stages:
        base = stage.base_image
        if base.lower() == "scratch":
            continue
        if base.endswith(":latest") or (":" not in base and "@sha256:" not in base):
            findings.append(
                DockerFinding(
                    rule_id="DKR-001",
                    severity="HIGH",
                    line=stage.line_number,
                    message=f"Base image '{base}' uses mutable ':latest' or omits version tag.",
                    remediation="Pin base image to an explicit version tag or SHA-256 digest.",
                )
            )

    # DKR-002: Final runtime stage must specify non-root USER
    user_instrs = [i for i in final_stage.instructions if i.name == "USER"]
    if not user_instrs or user_instrs[-1].args.split(":")[0] in {"root", "0"}:
        findings.append(
            DockerFinding(
                rule_id="DKR-002",
                severity="CRITICAL",
                line=final_stage.line_number,
                message="Final container stage runs as root (missing non-root USER).",
                remediation="Create and switch to a dedicated non-root USER in the runtime stage.",
            )
        )

    # DKR-003: HEALTHCHECK configured in final stage
    if not any(i.name == "HEALTHCHECK" for i in final_stage.instructions):
        findings.append(
            DockerFinding(
                rule_id="DKR-003",
                severity="MEDIUM",
                line=final_stage.line_number,
                message="Runtime stage lacks a HEALTHCHECK instruction.",
                remediation="Add HEALTHCHECK verifying application liveness.",
            )
        )

    # DKR-004: Explicit WORKDIR
    if not any(i.name == "WORKDIR" for i in final_stage.instructions):
        findings.append(
            DockerFinding(
                rule_id="DKR-004",
                severity="LOW",
                line=final_stage.line_number,
                message="Final stage omits explicit WORKDIR.",
                remediation="Set WORKDIR /app before copying runtime artifacts.",
            )
        )

    # DKR-005: Multi-stage build check when build tools are detected
    raw_lower = parsed.raw_text.lower()
    has_build_tools = any(
        t in raw_lower for t in ("pip ", "npm ", "mvn ", "gcc", "build-essential")
    )
    if has_build_tools and len(parsed.stages) < 2:
        findings.append(
            DockerFinding(
                rule_id="DKR-005",
                severity="MEDIUM",
                line=1,
                message="Build/package tooling detected in single-stage Dockerfile.",
                remediation="Use multi-stage builds to exclude compilers/caches from runtime.",
            )
        )

    # Instruction-level checks across all stages
    for instr in parsed.instructions:
        # DKR-006: Hardcoded secrets in ENV / ARG
        if instr.name in {"ENV", "ARG"} and _SECRET_KV_RE.search(instr.args):
            findings.append(
                DockerFinding(
                    rule_id="DKR-006",
                    severity="CRITICAL",
                    line=instr.line_number,
                    message=f"Potential secret literal found in {instr.name} instruction.",
                    remediation="Inject secrets at runtime or via BuildKit --mount=type=secret.",
                )
            )

        # DKR-007: ADD used with remote URL or instead of COPY
        if instr.name == "ADD":
            if "http://" in instr.args.lower() or "https://" in instr.args.lower():
                findings.append(
                    DockerFinding(
                        rule_id="DKR-007",
                        severity="HIGH",
                        line=instr.line_number,
                        message="ADD fetches remote URL without integrity verification.",
                        remediation=(
                            "Use curl/wget with sha256sum verification or COPY local files."
                        ),
                    )
                )
            else:
                findings.append(
                    DockerFinding(
                        rule_id="DKR-008",
                        severity="LOW",
                        line=instr.line_number,
                        message="ADD used for local files instead of explicit COPY.",
                        remediation="Prefer COPY for local files to avoid implicit tar extraction.",
                    )
                )

        if instr.name == "RUN":
            # DKR-009: curl | bash
            if _PIPE_SHELL_RE.search(instr.args):
                findings.append(
                    DockerFinding(
                        rule_id="DKR-009",
                        severity="HIGH",
                        line=instr.line_number,
                        message="RUN pipes remote download directly into sh/bash.",
                        remediation="Verify downloaded artifact checksum before execution.",
                    )
                )

            # DKR-010: apt-get install without list cleanup
            if "apt-get install" in instr.args and "/var/lib/apt/lists" not in instr.args:
                findings.append(
                    DockerFinding(
                        rule_id="DKR-010",
                        severity="LOW",
                        line=instr.line_number,
                        message="apt-get install does not clean /var/lib/apt/lists/*.",
                        remediation="Append '&& rm -rf /var/lib/apt/lists/*' in the same layer.",
                    )
                )

            # DKR-011: World-writable chmod 777
            if re.search(r"\bchmod\s+(?:-R\s+)?777\b", instr.args):
                findings.append(
                    DockerFinding(
                        rule_id="DKR-011",
                        severity="HIGH",
                        line=instr.line_number,
                        message="Overly permissive 'chmod 777' detected in RUN instruction.",
                        remediation="Apply least-privilege file modes (e.g. 750 or 644).",
                    )
                )

        # DKR-012: Exposing SSH port 22
        if instr.name == "EXPOSE" and re.search(r"\b22(?:/tcp)?\b", instr.args):
            findings.append(
                DockerFinding(
                    rule_id="DKR-012",
                    severity="MEDIUM",
                    line=instr.line_number,
                    message="Container exposes SSH port 22.",
                    remediation="Remove SSH daemon/port 22; inspect via orchestrator exec.",
                )
            )

    # Optional .dockerignore hygiene check (DKR-013)
    if dockerignore_text is not None:
        patterns = {line.strip() for line in dockerignore_text.splitlines() if line.strip()}
        if ".git" not in patterns or ".env" not in patterns:
            findings.append(
                DockerFinding(
                    rule_id="DKR-013",
                    severity="MEDIUM",
                    line=1,
                    message=".dockerignore does not exclude both '.git' and '.env'.",
                    remediation="Add '.git' and '.env' to .dockerignore.",
                )
            )

    deductions = sum(SEVERITY_DEDUCTION.get(f.severity, 5) for f in findings)
    score = max(0, 100 - deductions)
    high_or_crit = any(f.severity in {"CRITICAL", "HIGH"} for f in findings)

    return DockerLintReport(
        target=target,
        stages=len(parsed.stages),
        score=score,
        passed=(score >= 80 and not high_or_crit),
        findings=findings,
    )


def lint_dockerfile(
    dockerfile_path: Path,
    dockerignore_path: Path | None = None,
) -> DockerLintReport:
    """Parse and lint a Dockerfile path (and optional `.dockerignore`)."""
    if not dockerfile_path.is_file():
        raise FileNotFoundError(f"Dockerfile not found: {dockerfile_path}")

    parsed = parse_dockerfile(dockerfile_path.read_text(encoding="utf-8"))
    ignore_text = (
        dockerignore_path.read_text(encoding="utf-8")
        if dockerignore_path and dockerignore_path.is_file()
        else None
    )
    return evaluate_dockerfile(
        parsed,
        target=str(dockerfile_path),
        dockerignore_text=ignore_text,
    )
