---
title: "Same prompt, two codebases: your team conventions as Agent Skills, from an empty folder to Cloud Run"
published: false
description: "Same prompt, same model, empty folder: comparing Antigravity with zero skills vs 14 team conventions pinned with pollen — from flat hexagonal Python to Cloud Run."
tags: ai, googlecloud, python, devops
canonical_url: https://medium.com/@mazlum.tosun/<medium-article-slug>
---

> *This article was originally published on [Medium](https://medium.com/@mazlum.tosun/<medium-article-slug>).*

Every team has conventions: how a Python service is laid out, how its Dockerfile is
built, how it reaches Cloud Run. They usually live in a wiki nobody reads, in the head
of two senior engineers, and in review comments repeated on every pull request.

A coding agent does not read the wiki either. So I ran an experiment: the same prompt,
given twice to Antigravity (`gemini-4-neon-high`) in an empty folder — with global user
skills temporarily moved aside so neither run inherited anything from my machine. Once
with nothing else, once with my team conventions installed as Agent Skills. Same model,
same request, two very different codebases.

> Disclosure: I am a co-author of pollen and the author of the skills catalog used here.

## 1. Same prompt, two codebases

The prompt says *what* to build, never *how*:

> Create a Python MCP server that answers questions on the 2026 World Cup from the
> BigQuery dataset `fifa_world_cup_2026`: top scorers, a team's matches, a player's
> stats. Add a CLI to use it locally, unit tests, a Dockerfile, and a GitHub Actions
> pipeline that builds the image and deploys it to Cloud Run. Do not deploy anything
> yourself.

Both runs started from an empty `git init` directory and ran headless (`agy --no-server
--model gemini-4-neon-high -p ...`). The first loaded **0 skills**; the second loaded
**all 14 workspace skills**. Here is what came out:

| | Without skills | With the team skills |
|---|---|---|
| Layout | `src/wc2026_mcp/` (`hatchling`): `bigquery_client.py` mixes SQL, BigQuery SDK & rules; `cli.py`, `server.py`, `config.py`, `models.py` | Flat hexagonal (`uv_build`, no `src/`): `core/`, `ports.py`, `service.py`, `adapters/bigquery.py`, `wiring.py`, `cli.py`, `mcp.py` |
| CLI & config | `click` CLI (spawns a stdio subprocess) + `argparse` in `server.py`; hand-rolled `os.getenv()` + `.env.example` | `typer` CLI (`Annotated` options, `StrEnum` format); `pydantic-settings` with env prefix + `.envrc.example` (`direnv` + `uv`) |
| Typing & static checks | No `mypy` in `pyproject.toml` or CI; `ruff check` only | `mypy --strict` + `pydantic.mypy` (**0 errors**), `ruff check` + `ruff format --check` |
| BigQuery in tests | `unittest.mock.MagicMock` (`mock_bq_client`); 40 free-form tests (`test_get_top_scorers_success`) | Structural fake of the port (no inheritance, no mocks, no cloud SDK); Given-When-Then tests (`test_given_..._when_..._then_...`) |
| Dockerfile | `python:3.12-slim` + `COPY --from=uv:0.6`, `WORKDIR /app`, single `CMD ["wc2026-mcp-server"]`, `HEALTHCHECK` | `uv:python3.13-bookworm-slim` builder → `python:3.13-slim-bookworm` runtime (no uv), `WORKDIR /usr/local/src/app`, non-root `app`, split `ENTRYPOINT ["uvicorn"]` / `CMD` |
| Image build | Plain `docker build` + `docker push` pushing `:latest`, no build cache | `docker-bake.hcl` (`linux/amd64`) with Artifact Registry `:buildcache` (`ignore-error=true` / `mode=max`), immutable tags only |
| CI/CD & Cloud Run auth | Single `deploy.yml`; WIF provider & SA emails in `secrets.*`; no release workflow | Split `ci-cd.yml` (dev on `main`, `paths-ignore`) + `release.yml` (`v*.*.*` tag → `prd` environment + GitHub Release); WIF & SA identifiers in `vars.*` |
| Agent & project docs | `README.md` only | `README.md` + thin `AGENTS.md` + one-line `@AGENTS.md` `CLAUDE.md` bridge |

### Side-by-side: the Dockerfile

**Without skills** (reasonable, modern — uses `uv`, multi-stage, non-root — yet misses
our FHS `WORKDIR`, BuildKit cache mounts, Python 3.13 pin, and split `ENTRYPOINT`/`CMD`):

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev --no-editable


FROM python:3.12-slim AS runtime
...
WORKDIR /app
COPY --from=builder --chown=appuser:appuser /app/.venv /app/.venv
USER appuser
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8080\")}/health', timeout=3)"

CMD ["wc2026-mcp-server"]
```

**With the team skills** (`python-docker-multistage` + `docker-image-conventions`):

```dockerfile
# syntax=docker/dockerfile:1.7

ARG APP_DIR=/usr/local/src/app

# ---------- builder ----------
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
ARG APP_DIR
ENV APP_DIR=${APP_DIR}
WORKDIR ${APP_DIR}

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

# Deps first — cached as long as pyproject.toml + uv.lock don't change.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY README.md ./
COPY worldcup_mcp ./worldcup_mcp
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# ---------- runtime (no uv) ----------
FROM python:3.13-slim-bookworm AS runtime
ARG APP_DIR=/usr/local/src/app
ENV APP_DIR=${APP_DIR} \
    PATH="${APP_DIR}/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR ${APP_DIR}

RUN groupadd --system app \
 && useradd --system --gid app --home-dir ${APP_DIR} --shell /usr/sbin/nologin app \
 && chown app:app ${APP_DIR}

COPY --from=builder --chown=app:app ${APP_DIR}/.venv ${APP_DIR}/.venv
COPY --from=builder --chown=app:app ${APP_DIR}/worldcup_mcp ${APP_DIR}/worldcup_mcp

USER app
EXPOSE 8080

ENTRYPOINT ["uvicorn"]
CMD ["worldcup_mcp.mcp:app", "--host", "0.0.0.0", "--port", "8080"]
```

### Side-by-side: GitHub Actions auth & build

**Without skills** (it even chose WIF on its own — which makes the real gap clearer:
identifiers put in `secrets.*` instead of `vars.*`, no Docker Bake or registry cache,
pushing `:latest` which breaks immutable Artifact Registry repos, and no `release.yml`):

```yaml
      - name: Authenticate to Google Cloud (Workload Identity Federation)
        id: auth
        uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ secrets.WIF_PROVIDER }}
          service_account: ${{ secrets.WIF_SERVICE_ACCOUNT }}

      - name: Configure Docker for Artifact Registry
        run: gcloud auth configure-docker "${{ env.GCP_REGION }}-docker.pkg.dev" --quiet

      - name: Build and push container image
        run: |
          docker build \
            --platform linux/amd64 \
            --tag "${IMAGE_BASE}:${GITHUB_SHA}" \
            --tag "${IMAGE_BASE}:latest" \
            .
          docker push "${IMAGE_BASE}:${GITHUB_SHA}"
          docker push "${IMAGE_BASE}:latest"
```

**With the team skills** (`cloud-run-cicd-gha` + `docker-bake-cache`):

```yaml
      - uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ vars.GCP_WIF_PROVIDER }}
          service_account: ${{ vars.GCP_SA_FAC_DEV }}

      - uses: google-github-actions/setup-gcloud@v2
      - run: gcloud auth configure-docker ${{ env.GCP_REGION }}-docker.pkg.dev --quiet
      - uses: docker/setup-buildx-action@v3

      - uses: docker/bake-action@v5
        with:
          files: docker-bake.hcl
          push: true
        env:
          REGISTRY: ${{ env.GCP_REGION }}-docker.pkg.dev/${{ env.GCP_AR_PROJECT }}/${{ env.AR_REPOSITORY }}
          CACHE_REGISTRY: ${{ env.GCP_REGION }}-docker.pkg.dev/${{ env.GCP_AR_PROJECT }}/${{ env.AR_CACHE_REPOSITORY }}
          IMAGE_NAME: ${{ env.IMAGE_NAME }}
          TAG: ${{ github.sha }}
```

Neither result is *wrong*. The first one is reasonable, clean code — 40 passing tests,
`uv`, multi-stage Docker, even Workload Identity Federation. It is just not **our**
code: a reviewer on my team would send it back with the exact same comments as always.

## 2. The conventions behind the second run

The second run had fourteen skills from
[`skills-core`](https://github.com/tosun-si/skills-core), the open-source catalog of
the conventions I use on Google Cloud projects:

| Area | Skills |
|---|---|
| Architecture | `python-hexagonal-flat` |
| Python | `python-typer-cli`, `python-pydantic-settings`, `python-typing-models`, `python-functional-style`, `unit-test-given-when-then` |
| Local env | `python-uv-direnv`, `direnv-local-env` |
| Container | `docker-image-conventions`, `python-docker-multistage`, `docker-bake-cache` |
| CI/CD | `cloud-run-cicd-gha` |
| Docs | `readme-manager`, `agents-md-manager` |

A skill is a folder with a `SKILL.md` that the agent loads when the task matches its
description. They compose: `python-docker-multistage` builds on
`docker-image-conventions`, `cloud-run-cicd-gha` builds the image with the bake file of
`docker-bake-cache`, and `python-uv-direnv` layers uv venv activation on top of
`direnv-local-env`. None of them knows about this project — that is the point of a
catalog: write a convention once, every repository of the team gets it.

Why an MCP server for the demo? It is exactly what `python-hexagonal-flat` is for: one
core, several entrypoints — a CLI locally, MCP over HTTP once deployed — and BigQuery
behind a port, replaced by a fake in the tests. No agent guesses that architecture on
its own.

## 3. Sharing the skills in a team

Antigravity reads workspace skills from `.agents/skills/`. The question is how they get
there, the same way on every laptop and in CI. The repository commits a declaration,
and [pollen](https://github.com/groupbees/pollen) deploys the skills from it:

```yaml
# pollen.yaml
version: 2
repos:
  - repo: https://github.com/tosun-si/skills-core.git
    revision: fb9c10b3375241238f61a8214dc29df3de6e9df0  # v0.6.0
    skills:
      - path: skills/python/python-hexagonal-flat
      - path: skills/docker/python-docker-multistage
      - path: skills/cicd/cloud-run-cicd-gha
      # … the other eleven
```

```bash
pollen update
```

The skills land in `.agents/skills/` (and `.claude/skills/`), both gitignored; the
catalog is pinned to the commit of a release, and an upgrade is a one-line pull request.
Why a commit rather than a tag, how upgrades are reviewed and how CI guards the pin is
the subject of my
[previous article](https://medium.com/@mazlum.tosun/pin-your-coding-agents-skills-to-a-commit-adk-agents-cli-antigravity-and-pollen-fd3aa066125f).

## 4. Generating the app

Before writing a single source file, Antigravity's stream log showed it discovering and
reading all 14 skills from `.agents/skills/`:

```text
Skills loaded in with-skills run (14):
 - python-hexagonal-flat
 - python-functional-style
 - python-typing-models
 - python-pydantic-settings
 - python-typer-cli
 - unit-test-given-when-then
 - python-uv-direnv
 - direnv-local-env
 - docker-image-conventions
 - python-docker-multistage
 - docker-bake-cache
 - cloud-run-cicd-gha
 - readme-manager
 - agents-md-manager
```

*(In the pure empty-folder A/B run, that produced 71 passing Given-When-Then tests at
93.38% coverage and 0 `mypy --strict` errors, plus `AGENTS.md` and the one-line
`@AGENTS.md` `CLAUDE.md` bridge. For the companion repository below, we then wired the
exact same architecture to the live `fifa_world_cup_2026` BigQuery schema.)*

What happened, skill by skill:

- **`python-hexagonal-flat`** produced a single top-level package `worldcup_mcp/`
  (`uv_build` with `module-root = ""`, no `src/` ceremony): pure `core/` modules
  (frozen dataclasses, accent-stripping search normalization, exhaustive `match` /
  `assert_never` team record aggregation, zero I/O imports), `WorldCupStatsPort` as a
  structural `typing.Protocol` in `ports.py`, three operations in `service.py`
  (`get_top_scorers`, `get_team_matches`, `get_player_stats`), a parameterized BigQuery
  adapter in `adapters/bigquery.py`, lazy `@cache` wiring in `wiring.py` (so
  `worldcup --help` never imports `google.cloud` or touches ADC), and two thin
  entrypoints over the exact same `Services`: `cli.py` and `mcp.py`.
- **`python-typer-cli` / `python-pydantic-settings` / `python-typing-models`** shaped
  the `worldcup` CLI with `players` and `teams` sub-apps, `Annotated` parameters, a
  `StrEnum` `--format table|json` (data on stdout, errors on stderr), `WORLDCUP_`-prefixed
  nested settings (`WORLDCUP_BIGQUERY__PROJECT_ID`, `WORLDCUP_BIGQUERY__DATASET`,
  `WORLDCUP_BIGQUERY__LOCATION`) via `lru_cache`, Pydantic v2 row validation at the
  BigQuery boundary, and `mypy --strict` with the `pydantic.mypy` plugin passing with
  zero errors across 21 files.
- **`unit-test-given-when-then`** drove 51 pytest tests named
  `test_given_<X>_when_<Y>_then_<Z>` with `# GIVEN` / `# WHEN` / `# THEN` markers,
  backed by a structural `FakeWorldCupStats` in `tests/conftest.py` (no inheritance, no
  mocks, no cloud access) plus pure SQL builder tests and `Forbidden` / `NotFound`
  error-translation tests.
- **`python-docker-multistage` / `docker-image-conventions`** generated a multi-stage
  Dockerfile with `WORKDIR /usr/local/src/app`, `uv sync --frozen --no-install-project
  --no-dev` dependency caching in `ghcr.io/astral-sh/uv:python3.13-bookworm-slim`
  (staying on `-slim` rather than Alpine because `google-cloud-bigquery` / `grpcio`
  ship `manylinux` glibc wheels), a lean `python:3.13-slim-bookworm` runtime without
  `uv`, a non-root `app` user, and split `ENTRYPOINT ["uvicorn"]` / `CMD`.
- **`cloud-run-cicd-gha` / `docker-bake-cache`** wired `docker-bake.hcl` (`linux/amd64`,
  `:buildcache` with `ignore-error=true` on `cache-from` and `mode=max` on `cache-to`),
  `.github/workflows/ci-cd.yml` (lint + `mypy` + `pytest` on PRs, WIF + Bake + Cloud
  Run deploy on `main`, `paths-ignore` on `article/**` and `**/*.md`), and
  `.github/workflows/release.yml` (semver tag `v*.*.*` → `prd` environment + GitHub
  Release).

Here is the port and one operation as generated — notice the absence of any cloud SDK
or framework import:

```python
# worldcup_mcp/ports.py
class WorldCupStatsPort(Protocol):
    """Read-only access to FIFA World Cup 2026 tournament statistics."""

    @property
    def description(self) -> str: ...

    def fetch_top_scorers(
        self,
        *,
        limit: int,
        team: str | None = None,
    ) -> tuple[Scorer, ...]:
        """Return top goal scorers, optionally filtered by national team.

        Raises SourceUnavailableError when the backing store cannot be queried.
        """
        ...

    def fetch_team_matches(
        self,
        team: str,
        *,
        stage: str | None = None,
    ) -> tuple[TeamMatch, ...]: ...

    def fetch_player_stats(self, search_name: str) -> tuple[PlayerStats, ...]: ...
```

```python
# worldcup_mcp/service.py
def get_team_matches(
    team: str,
    stage: str | None = None,
    *,
    stats: WorldCupStatsPort,
) -> TeamMatchesReport:
    """Return a national team's matches in chronological order with its W/D/L record."""
    normalized_team = normalize_team_name(team)
    normalized_stage = " ".join(stage.split()) if stage is not None else None
    raw_matches = stats.fetch_team_matches(normalized_team, stage=normalized_stage)
    if not raw_matches:
        detail = f" in stage '{normalized_stage}'" if normalized_stage else ""
        raise TeamNotFoundError(f"No matches found for team '{normalized_team}'{detail}.")
    ordered = tuple(sorted(raw_matches, key=attrgetter("match_date", "match_id")))
    canonical_team = ordered[0].team
    record = summarize_team_record(canonical_team, ordered)
    return TeamMatchesReport(
        source=stats.description,
        team=canonical_team,
        record=record,
        matches=ordered,
    )
```

And the `docker-bake.hcl` that both local builds and GitHub Actions share:

```hcl
target "app" {
  context    = "."
  dockerfile = "Dockerfile"
  platforms  = ["linux/amd64"]
  tags       = ["${REGISTRY}/${IMAGE_NAME}:${TAG}"]
  # ignore-error=true lets a missing/inaccessible cache image fall back to a
  # cold build instead of failing the whole bake (first build / local dev).
  cache-from = ["type=registry,ref=${CACHE_REGISTRY}/${IMAGE_NAME}:buildcache,ignore-error=true"]
  cache-to   = ["type=registry,ref=${CACHE_REGISTRY}/${IMAGE_NAME}:buildcache,mode=max"]
}
```

Everything passes locally without touching BigQuery:

```text
$ uv run ruff check . && uv run ruff format --check .
All checks passed!
25 files already formatted

$ uv run mypy worldcup_mcp tests
Success: no issues found in 21 source files

$ uv run pytest --cov=worldcup_mcp -q
...................................................                      [100%]
Required test coverage of 80.0% reached. Total coverage: 86.51%
51 passed in 1.59s
```

And against the real BigQuery dataset (`fifa_world_cup_2026`), the local
CLI uses the exact same `Services` that the MCP server exposes over HTTP:

```text
$ uv run worldcup players top-scorers --limit 5
                                  Top Scorers
┏━━━┳━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━┳━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ Player          ┃ Team      ┃ Goals ┃ Assists ┃ Pen. ┃ Matches ┃ Minutes ┃ Club               ┃
┡━━━╇━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━╇━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ Kylian Mbappé   │ France    │    10 │       4 │    1 │       8 │     698 │ Real Madrid C. F.  │
│ 2 │ Lionel Messi    │ Argentina │     8 │       4 │    0 │       8 │     740 │ Inter Miami CF     │
│ 3 │ Jude Bellingham │ England   │     7 │       1 │    0 │       8 │     616 │ Real Madrid C. F.  │
│ 4 │ Erling Haaland  │ Norway    │     7 │       0 │    0 │       5 │     476 │ Manchester City FC │
│ 5 │ Ousmane Dembélé │ France    │     6 │       2 │    0 │       8 │     596 │ Paris Saint-Germain│
└───┴─────────────────┴───────────┴───────┴─────────┴──────┴─────────┴─────────┴────────────────────┘
```

## 5. Deploying to Cloud Run

No service-account JSON key is created or stored in GitHub. The workflow authenticates
through Workload Identity Federation using repository **Variables** (identifiers, not
secrets): `GCP_WIF_PROVIDER`, `GCP_SA_FAC_DEV`, `GCP_SA_FAC_PRD`, plus the target
runtime/registry project and service-account identifiers — nothing internal is hardcoded
in this public repository.

On push to `main`, `.github/workflows/ci-cd.yml` runs the quality gate, builds and
pushes the image + `:buildcache` to Artifact Registry, and deploys `worldcup-mcp` to
Cloud Run with `--port=8080` and `--no-allow-unauthenticated` (private by default —
only callers with `roles/run.invoker` can reach `/mcp`).

On the first push to `main`, the generated workflow went green in under two minutes
(`lint-and-test` in 13s, `build-and-deploy` in 1m44s):

```text
✓ lint-and-test in 13s
  ✓ uv run ruff check .
  ✓ uv run ruff format --check .
  ✓ uv run mypy worldcup_mcp tests
  ✓ uv run pytest -q
✓ build-and-deploy in 1m44s
  ✓ google-github-actions/auth@v2          (WIF — no JSON key)
  ✓ docker/bake-action@v5                  (image + :buildcache to Artifact Registry)
  ✓ google-github-actions/deploy-cloudrun@v2
```

Unauthenticated requests are rejected at the Cloud Run layer (`HTTP 403`). With a
short-lived Google Cloud identity token (or via `gcloud run services proxy`), `/mcp`
serves the exact same `Services` over Streamable HTTP directly from BigQuery:

```bash
curl -s -o /dev/null -w "HTTP %{http_code}\n" https://worldcup-mcp-<hash>-ew.a.run.app/health
# HTTP 403

TOKEN=$(gcloud auth print-identity-token)
curl -s \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"top_scorers","arguments":{"limit":3}}}' \
  https://worldcup-mcp-<hash>-ew.a.run.app/mcp | jq '.result.structuredContent'
```

```json
{
  "source": "bigquery:<project-id>.fifa_world_cup_2026 (europe-west1)",
  "limit": 3,
  "team_filter": null,
  "scorers": [
    { "player_name": "Kylian Mbappé", "team": "France", "goals": 10, "assists": 4, "matches_played": 8, "minutes_played": 698, "club": "Real Madrid C. F." },
    { "player_name": "Lionel Messi", "team": "Argentina", "goals": 8, "assists": 4, "matches_played": 8, "minutes_played": 740, "club": "Inter Miami CF" },
    { "player_name": "Jude Bellingham", "team": "England", "goals": 7, "assists": 1, "matches_played": 8, "minutes_played": 616, "club": "Real Madrid C. F." }
  ]
}
```

## 6. What the skills do not do

Skills pin the **conventions**, not the output. Two runs of the same prompt do not
produce the same code; they produce code that follows the same rules — which is what a
reviewer checks, and what the review still has to check.

They also change: a new rule in `python-docker-multistage`, a fix in
`cloud-run-cicd-gha`. Our own skills go through code review in the catalog repository,
like any code. The next step for us is evals: fixed tasks, the agent run headless
several times, assertions on invariants — the Dockerfile runs as non-root, no JSON key
is ever committed, the tests are still there.

## 7. Takeaways

- Conventions a coding agent follows have to be **skills**, not a wiki.
- The proof is cheap: run the same prompt with and without them.
- A catalog is written once and applied to every repository of the team.
- Share it through a **declaration** pinned to a commit, not copied files.

If pollen solves a problem you have, a ⭐ on [GitHub](https://github.com/groupbees/pollen)
helps other teams find it — and issues and feedback are just as welcome.

## Resources

- Companion repository: [tosun-si/pollen-skills-core-cloud-run](https://github.com/tosun-si/pollen-skills-core-cloud-run)
- [tosun-si/skills-core](https://github.com/tosun-si/skills-core)
- [pollen](https://github.com/groupbees/pollen)
- Previous article: [Pin your coding agent's skills to a commit](https://medium.com/@mazlum.tosun/pin-your-coding-agents-skills-to-a-commit-adk-agents-cli-antigravity-and-pollen-fd3aa066125f)

---

If you enjoyed this article, follow me for more content on AI agents, Google Cloud, Software, DevOps, Tech and data engineering:

- [LinkedIn](https://www.linkedin.com/in/mazlum-tosun-900b1812)
- [YouTube](https://bit.ly/gcp-learning-mazlum-gb)
- [Medium](https://medium.com/@mazlum.tosun)
- [dev.to](https://dev.to/mazlum_tosun)
- [X (Twitter)](https://x.com/MazlumTosun3)
