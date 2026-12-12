"""CLI & formatters for docker-multistage-hardening-validator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from docker_validator.rules import DockerLintReport, lint_dockerfile


def format_markdown(report: DockerLintReport) -> str:
    """Format `DockerLintReport` as Markdown."""
    status = "PASS" if report.passed else "FAIL"
    lines = [
        f"# Dockerfile Security Audit: `{report.target}`",
        "",
        f"- **Status:** {status} (**Score:** {report.score}/100)",
        f"- **Build Stages:** {report.stages}",
        f"- **Findings:** {len(report.findings)}",
        "",
    ]
    if not report.findings:
        lines.append("All Dockerfile CIS hardening and secret hygiene controls passed.")
        return "\n".join(lines)

    lines.extend(["| Rule | Severity | Line | Finding | Remediation |", "|---|---|---|---|---|"])
    for f in report.findings:
        lines.append(
            f"| `{f.rule_id}` | {f.severity} | {f.line} | {f.message} | {f.remediation} |"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser."""
    parser = argparse.ArgumentParser(
        prog="docker-validator",
        description="Lint Dockerfiles against CIS Docker Benchmark hardening controls.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    lint_p = sub.add_parser("lint", help="Lint a Dockerfile.")
    lint_p.add_argument("dockerfile", help="Path to Dockerfile.")
    lint_p.add_argument("--dockerignore", help="Optional path to .dockerignore.")
    lint_p.add_argument("--format", choices=["markdown", "json"], default="markdown")
    lint_p.add_argument("--strict", action="store_true", help="Exit 1 if lint fails.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    df_path = Path(args.dockerfile)

    if not df_path.is_file():
        print(f"Error: Dockerfile not found: {df_path}", file=sys.stderr)
        return 2

    ignore_path = Path(args.dockerignore) if args.dockerignore else None
    report = lint_dockerfile(df_path, dockerignore_path=ignore_path)

    output = (
        json.dumps(report.to_dict(), indent=2)
        if args.format == "json"
        else format_markdown(report)
    )
    print(output)
    if args.strict and not report.passed:
        return 1
    return 0
