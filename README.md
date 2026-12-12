# Docker Multi-Stage Hardening Validator

[![CI Validation](https://github.com/yaseen1924/docker-multistage-hardening-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/yaseen1924/docker-multistage-hardening-validator/actions/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/Docker-Multi_Stage_CIS-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Sample_Service-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)


## 1. Professional Project Overview

**Docker Multi-Stage Hardening Validator** delivers production-ready, CIS-aligned multi-stage Dockerfile templates (Python FastAPI, Java Maven/SonarQube, and Node.js), a runnable FastAPI microservice with defensive security headers, an automated container smoke-test script (`scripts/container-smoke-test.sh`), and a 13-rule Python Dockerfile linter (`docker-validator`).

## 2. Project Objectives

- Reduce container attack surface and image size using builder-to-runtime multi-stage builds.
- Enforce non-root execution (`USER appuser` / `USER node`), pinned base image tags, `HEALTHCHECK` probes, and `.dockerignore` hygiene.
- Provide static pre-build validation (`docker-validator`) plus runtime smoke testing (UID != 0, read-only root filesystem, security headers).

## 3. Key Features

- **Three Multi-Stage Dockerfile Templates**:
  - `dockerfiles/python-fastapi/Dockerfile`: Compiles dependencies in a venv builder stage and runs `sample_app` as UID `10001` on `python:3.12.7-slim`.
  - `dockerfiles/java-sonarqube/Dockerfile`: Executes `mvn clean verify` in a JDK builder and deploys `app.jar` into `eclipse-temurin:21-jre-alpine` as UID `10001`.
  - `dockerfiles/node-service/Dockerfile`: Prunes dev dependencies during build and runs as non-root `node` on `node:20.18.0-alpine`.
- **13-Rule CIS Dockerfile Linter (`DKR-001`..`DKR-013`)**: Detects `:latest` tags, missing non-root `USER`, missing `HEALTHCHECK`/`WORKDIR`, single-stage builds with compilers, hardcoded `ENV`/`ARG` secrets, remote `ADD` URLs, `curl | bash`, missing apt cleanup, `chmod 777`, exposed port `22`, and incomplete `.dockerignore`.
- **Runnable FastAPI Service & Container Smoke Suite**: Exposes `/healthz`, `/readyz`, and `/api/v1/info` with `X-Content-Type-Options`, `X-Frame-Options`, and `Cache-Control` headers, tested both via `TestClient` and Docker runtime checks.

## 4. Technologies and Tools Used

| Category | Technology / Tool | Role in Project |
|---|---|---|
| Containerization | Docker Multi-Stage Builds | Builder/runtime isolation, non-root users, health checks |
| Static Linter | Python 3.11+ (`docker-validator`) | Line-continuation-aware Dockerfile & `.dockerignore` auditor |
| Sample Microservice | FastAPI & Uvicorn | Containerized HTTP health, readiness, and security header target |
| Container Smoke Testing | Bash & ShellCheck | Non-root UID verification, `--read-only` FS, and HTTP checks |
| Testing & CI | pytest, httpx, Ruff, GitHub Actions | Unit/API tests, live `docker build`, and runtime smoke execution |

## 5. System Architecture / Workflow

1. **Parse**: `docker_validator.parser` joins `\` line continuations, maps instructions across build `FROM` stages, and preserves exact line numbers.
2. **Audit**: `docker_validator.rules` evaluates the final runtime stage, all intermediate instructions, and optional `.dockerignore` exclusions against `DKR-001`–`DKR-013`.
3. **Build & Smoke Verify**: In CI, Docker builds `dockerfiles/python-fastapi/Dockerfile` and runs `scripts/container-smoke-test.sh` against a `--read-only` container instance.

## 6. Project Architecture Diagram

```mermaid
flowchart LR
    DF["Multi-Stage Dockerfile + .dockerignore"] --> PARSER["docker_validator.parser"]
    PARSER --> RULES["docker_validator.rules (DKR-001..DKR-013)"]
    RULES --> PASS{"Score >= 80 & No HIGH/CRIT?"}
    PASS -->|Yes| BUILD["docker build -f dockerfiles/python-fastapi/Dockerfile"]
    BUILD --> SMOKE["scripts/container-smoke-test.sh (--read-only, non-root)"]
    PASS -->|No| FAIL["Block Pipeline + Remediation Table"]
```

## 7. Repository Structure

```text
docker-multistage-hardening-validator/
├── .github/
│   └── workflows/
│       └── ci.yml
├── dockerfiles/
│   ├── java-sonarqube/
│   │   └── Dockerfile
│   ├── node-service/
│   │   └── Dockerfile
│   └── python-fastapi/
│       ├── .dockerignore
│       └── Dockerfile
├── examples/
│   └── Dockerfile.insecure
├── sample_app/
│   └── app/
│       ├── __init__.py
│       └── main.py
├── scripts/
│   └── container-smoke-test.sh
├── src/
│   └── docker_validator/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── parser.py
│       └── rules.py
├── tests/
│   └── test_docker_validator.py
├── .dockerignore
├── .gitattributes
├── .gitignore
├── LICENSE
├── pyproject.toml
└── requirements.txt
```

## 8. Prerequisites

- Python 3.10+ (tested locally on Python 3.13.0)
- Docker Engine & Bash (verified on GitHub Actions `ubuntu-latest` runners; static linting and FastAPI API tests run locally without Docker)

## 9. Installation and Setup

```bash
git clone https://github.com/yaseen1924/docker-multistage-hardening-validator.git
cd docker-multistage-hardening-validator
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## 10. Configuration

- **`.dockerignore`**: Excludes `.git`, `.github`, `.venv`, `__pycache__`, `.env`, `tests`, and markdown files from Docker build contexts.
- **`APP_ENV`**: Optional runtime environment variable consumed by `sample_app/app/main.py` (`/api/v1/info`, defaults to `production`).

## 11. Step-by-Step Execution Instructions

1. **Lint hardened Dockerfiles**:
   ```bash
   python -m docker_validator lint dockerfiles/python-fastapi/Dockerfile --dockerignore .dockerignore --strict
   python -m docker_validator lint dockerfiles/java-sonarqube/Dockerfile --dockerignore .dockerignore --strict
   python -m docker_validator lint dockerfiles/node-service/Dockerfile --dockerignore .dockerignore --strict
   ```
2. **Inspect non-compliant findings against the insecure example**:
   ```bash
   python -m docker_validator lint examples/Dockerfile.insecure
   ```
3. **Build and smoke-test the FastAPI image** (requires Docker daemon):
   ```bash
   docker build -f dockerfiles/python-fastapi/Dockerfile -t secure-fastapi:ci .
   bash scripts/container-smoke-test.sh secure-fastapi:ci
   ```

## 12. Usage Examples

```bash
python -m docker_validator lint dockerfiles/python-fastapi/Dockerfile --dockerignore .dockerignore --format json
```

## 13. Testing and Validation

### Local Verification (Executed)

```bash
ruff check src tests sample_app
python -m pytest -v
```

Observed results:
- `pytest -v`: `4 passed` covering all 3 hardened multi-stage Dockerfiles (`100/100`), 11 rule detections on `examples/Dockerfile.insecure`, FastAPI `/healthz`, `/readyz`, `/api/v1/info` security headers, and strict CLI exit codes.
- `ruff check src tests sample_app`: verified clean after formatting.

### GitHub Actions CI & Environment Scope

- `.github/workflows/ci.yml` executes `ruff check`, `pytest -v`, `docker_validator lint --strict` across all 3 templates, `shellcheck scripts/container-smoke-test.sh`, `docker build`, and `bash scripts/container-smoke-test.sh` on `ubuntu-latest`.
- Docker Desktop / Engine is not installed on the local authoring host, so live `docker build` and `container-smoke-test.sh` execution run in GitHub Actions CI.

## 14. Security Considerations

- Runtime images run under non-root UID `10001` (`appuser`) or `node` and support `--read-only` root filesystems.
- Secret leakage via `ENV` or `ARG` triggers `CRITICAL` rule `DKR-006`.
- `.dockerignore` checks (`DKR-013`) prevent accidentally bundling `.git` metadata or `.env` files into image layers.

## 15. Expected Results

Verified output from `python -m docker_validator lint dockerfiles/python-fastapi/Dockerfile --dockerignore .dockerignore --strict`:

```markdown
# Dockerfile Security Audit: `dockerfiles\python-fastapi\Dockerfile`

- **Status:** PASS (**Score:** 100/100)
- **Build Stages:** 2
- **Findings:** 0

All Dockerfile CIS hardening and secret hygiene controls passed.
```

## 16. Workflow & Output Examples

Verified summary from `python -m docker_validator lint examples/Dockerfile.insecure`:

```markdown
# Dockerfile Security Audit: `examples\Dockerfile.insecure`

- **Status:** FAIL (**Score:** 0/100)
- **Build Stages:** 1
- **Findings:** 11
```

Detected violations span `DKR-001` (`python:latest`), `DKR-002` (root user), `DKR-003` (missing `HEALTHCHECK`), `DKR-004` (missing `WORKDIR`), `DKR-005` (single-stage build), `DKR-006` (hardcoded `API_SECRET_TOKEN`), `DKR-007` (remote `ADD`), `DKR-009` (`curl | bash`), `DKR-010` (apt cache cleanup), `DKR-011` (`chmod 777`), and `DKR-012` (`EXPOSE 22`).

## 17. Troubleshooting

- **`COPY failed: sample_app/app` when building**: Run `docker build` from the repository root (`docker build -f dockerfiles/python-fastapi/Dockerfile .`), not inside `dockerfiles/python-fastapi/`.
- **Smoke test fails on Windows CRLF**: `.gitattributes` enforces `eol=lf` for `*.sh` scripts.

## 18. Future Improvements

- Integrate `trivy` JSON output parsing directly into `docker-validator` to combine Dockerfile CIS checks with OS package CVE summaries.
- Add Distroless (`gcr.io/distroless/python3-debian12`) Dockerfile variants alongside slim/Alpine templates.

## 19. License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for full details.
