# pollen-skills-core-cloud-run

[![ci-cd](https://github.com/tosun-si/pollen-skills-core-cloud-run/actions/workflows/ci-cd.yml/badge.svg?branch=main)](https://github.com/tosun-si/pollen-skills-core-cloud-run/actions/workflows/ci-cd.yml)

A conventions catalog, pinned with pollen, drives Antigravity to generate a flat hexagonal Python MCP server, its uv Dockerfile, and its GitHub Actions deployment to Cloud Run.

## Description

Companion code of a blog article for the Google Developer Experts community. Team conventions live as Agent Skills in [`tosun-si/skills-core`](https://github.com/tosun-si/skills-core), declared in [`pollen.yaml`](pollen.yaml) and pinned to a release commit. Antigravity reads them from `.agents/skills/` and generates a FIFA World Cup 2026 stats tool backed by BigQuery (`fifa_world_cup_2026`) — flat hexagonal architecture (`python-hexagonal-flat`) with one core and two entrypoints: a local Typer CLI (`worldcup_mcp/cli.py`) and a Streamable HTTP MCP server (`worldcup_mcp/mcp.py`).

Article: [Same prompt, two codebases: our team conventions as Agent Skills](https://medium.com/@mazlum.tosun/same-prompt-two-codebases-our-team-conventions-as-agent-skills-e1b2a6220ab8) (source in [tech-articles](https://github.com/tosun-si/tech-articles/tree/main/agent-skills-team-conventions)).

## Getting started

### Prerequisites

- [pollen](https://github.com/groupbees/pollen) ≥ 0.8.0
- [uv](https://docs.astral.sh/uv/)
- [direnv](https://direnv.net/) (optional, for automatic `.envrc` and `.venv` activation)
- Google Cloud ADC (`gcloud auth application-default login`) with `roles/bigquery.dataViewer` on `<your-gcp-project>.fifa_world_cup_2026` and `roles/bigquery.jobUser` on `<your-gcp-project>`

### Installation

Deploy the pinned Agent Skills into `.agents/skills/` and `.claude/skills/`:

```bash
pollen update
```

Copy the environment template and activate the uv virtualenv:

```bash
cp .envrc.example .envrc && direnv allow
```

Install Python dependencies from the lockfile:

```bash
uv sync
```

### Configuration

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `WORLDCUP_BIGQUERY__PROJECT_ID` | yes | — | GCP project hosting the BigQuery dataset |
| `WORLDCUP_BIGQUERY__DATASET` | no | `fifa_world_cup_2026` | BigQuery dataset name |
| `WORLDCUP_BIGQUERY__LOCATION` | no | `europe-west1` | BigQuery dataset location |
| `WORLDCUP_LOG_LEVEL` | no | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `WORLDCUP_DEFAULT_TOP_SCORERS_LIMIT` | no | `10` | Default top-scorers page size (`1..100`) |

### Usage

Query top scorers, a team's matches, or a player's stats via the CLI:

```bash
uv run worldcup players top-scorers --limit 5
```

```bash
uv run worldcup teams matches France
```

```bash
uv run worldcup players stats "Mbappe" --format json
```

Run the Streamable HTTP MCP server locally on port `8080` (`/mcp` and `/health`):

```bash
uv run uvicorn worldcup_mcp.mcp:app --host 0.0.0.0 --port 8080
```

Verify pinned skills offline:

```bash
pollen validate --config-only --pinned
```

## Development

Run lint, format check, strict type checking, and unit tests (no cloud access required):

```bash
uv run ruff check .
```

```bash
uv run ruff format --check .
```

```bash
uv run mypy worldcup_mcp tests
```

```bash
uv run pytest --cov=worldcup_mcp -q
```

Build the container image locally with Docker Bake (without pushing cache):

```bash
docker buildx bake -f docker-bake.hcl --set '*.cache-to=' --set '*.output=type=docker'
```

## Deployment

GitHub Actions builds the multi-stage image via [`docker-bake.hcl`](docker-bake.hcl) and deploys `worldcup-mcp` to Cloud Run (`--no-allow-unauthenticated`) using Workload Identity Federation (no JSON keys). Configure repository Variables `GCP_WIF_PROVIDER`, `GCP_SA_FAC_DEV`, `GCP_SA_FAC_PRD`, `GCP_RUNTIME_PROJECT_DEV`, `GCP_RUNTIME_PROJECT_PRD`, `GCP_AR_PROJECT`, `AR_REPOSITORY`, `AR_CACHE_REPOSITORY`, `CLOUD_RUN_RUNTIME_SA_DEV`, and `CLOUD_RUN_RUNTIME_SA_PRD`.

| Environment | Target | Triggered by |
|-------------|--------|--------------|
| dev | `vars.GCP_RUNTIME_PROJECT_DEV` (`europe-west1`, `worldcup-mcp`) | Push to `main` or manual dispatch (`.github/workflows/ci-cd.yml`) |
| prd | `vars.GCP_RUNTIME_PROJECT_PRD` (`europe-west1`, `worldcup-mcp`) | Tag `v*.*.*` with `prd` environment gate (`.github/workflows/release.yml`) |
