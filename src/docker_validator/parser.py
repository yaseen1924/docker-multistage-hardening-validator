"""Multi-stage aware Dockerfile parser."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class DockerInstruction:
    """Single logical Dockerfile instruction with original start line."""

    name: str
    args: str
    line_number: int


@dataclass
class DockerStage:
    """Represents one build or runtime `FROM` stage."""

    base_image: str
    alias: str | None
    line_number: int
    instructions: list[DockerInstruction] = field(default_factory=list)


@dataclass
class ParsedDockerfile:
    """Structured multi-stage Dockerfile representation."""

    stages: list[DockerStage]
    instructions: list[DockerInstruction]
    raw_text: str


_FROM_RE = re.compile(r"^([^\s]+)(?:\s+[Aa][Ss]\s+([A-Za-z0-9_.-]+))?")


def parse_dockerfile(content: str) -> ParsedDockerfile:
    """Parse Dockerfile text handling line continuations (`\\`) and stages."""
    if not content or not content.strip():
        raise ValueError("Dockerfile content cannot be empty.")

    logical_lines: list[tuple[int, str]] = []
    buffer = ""
    start_line = 1

    for idx, raw_line in enumerate(content.splitlines(), start=1):
        stripped = raw_line.strip()
        if not buffer and (not stripped or stripped.startswith("#")):
            continue
        if not buffer:
            start_line = idx
        if stripped.endswith("\\"):
            buffer += stripped[:-1].rstrip() + " "
            continue
        buffer += stripped
        logical_lines.append((start_line, buffer.strip()))
        buffer = ""

    if buffer.strip():
        logical_lines.append((start_line, buffer.strip()))

    instructions: list[DockerInstruction] = []
    stages: list[DockerStage] = []
    current_stage: DockerStage | None = None

    for line_no, text in logical_lines:
        parts = text.split(None, 1)
        instr_name = parts[0].upper()
        args = parts[1].strip() if len(parts) > 1 else ""
        instr = DockerInstruction(name=instr_name, args=args, line_number=line_no)
        instructions.append(instr)

        if instr_name == "FROM":
            m = _FROM_RE.match(args)
            base_image = m.group(1) if m else args
            alias = m.group(2) if m else None
            current_stage = DockerStage(
                base_image=base_image,
                alias=alias,
                line_number=line_no,
                instructions=[instr],
            )
            stages.append(current_stage)
        elif current_stage is not None:
            current_stage.instructions.append(instr)

    if not stages:
        raise ValueError("Dockerfile must contain at least one FROM instruction.")

    return ParsedDockerfile(stages=stages, instructions=instructions, raw_text=content)
