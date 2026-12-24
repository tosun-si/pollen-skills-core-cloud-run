---
title: "Same prompt, two codebases: our team conventions as Agent Skills"
published: false
description: "Only one would pass our code review. Same prompt, same model, empty folder: Antigravity without skills vs 14 team conventions pinned with pollen."
tags: ai, googlecloud, python, antigravity
cover_image: https://raw.githubusercontent.com/tosun-si/pollen-skills-core-cloud-run/main/article/images/architecture.png
canonical_url: https://medium.com/@mazlum.tosun/same-prompt-two-codebases-our-team-conventions-as-agent-skills-e1b2a6220ab8
---

> *This article was originally published on [Medium](https://medium.com/@mazlum.tosun/same-prompt-two-codebases-our-team-conventions-as-agent-skills-e1b2a6220ab8).*

Every team has its conventions. How a Python service is laid out, how the Dockerfile is
built, how the code reaches Cloud Run. Most of the time they live in a wiki nobody opens,
in the heads of two senior engineers, and in the same review comments, written again on
every pull request.

A coding agent doesn't open the wiki either. So I tried something simple: give
Antigravity (`gemini-4-neon-high`) the exact same prompt twice, in an empty folder. The
first time with nothing. The second time with my team conventions installed as Agent
Skills. Same model, same request. I moved my global skills aside before both runs, so
neither one inherited anything from my machine.

The two codebases have very little in common.

> Disclosure: I am a co-author of pollen and the author of the skills catalog used here.

![Architecture: team skills pinned with pollen at dev time, GitHub Actions CI/CD, and the MCP server on Cloud Run](https://raw.githubusercontent.com/tosun-si/pollen-skills-core-cloud-run/main/article/images/architecture.png)

*Dev time: pollen deploys the skills-core conventions that Antigravity follows to generate the MCP server. CI/CD: GitHub Actions builds with Docker Bake and deploys through Workload Identity Federation. Run time: Cloud Run serves `/mcp` over BigQuery, with the same services as the local CLI.*

## 1. Same prompt, two codebases

The prompt says *what* to build, never *how*:

> Create a Python MCP server that answers questions on the 2026 World Cup from the
> BigQuery dataset `fifa_world_cup_2026`: top scorers, a team's matches, a player's
> stats. Add a CLI to use it locally, unit tests, a Dockerfile, and a GitHub Actions
> pipeline that builds the image and deploys it to Cloud Run. Do not deploy anything
> yourself.

Both runs started from an empty `git init` folder and ran headless (`agy --no-server
--model gemini-4-neon-high -p ...`). The first one loaded **0 skills**, the second one
**all 14**. Here is what came out:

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

### The Dockerfile

**Without skills.** Honestly, not bad: `uv`, multi-stage, a non-root user. But it misses
our `WORKDIR` under `/usr/local/src/app`, the BuildKit cache mounts, the Python 3.13 pin
and the split `ENTRYPOINT` / `CMD`:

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

### GitHub Actions: auth and build

**Without skills.** It even picked Workload Identity Federation on its own, which makes
the real gap easier to see. The identifiers sit in `secrets.*` instead of `vars.*`,
there is no Docker Bake and no registry cache, it pushes `:latest` (refused by an
immutable Artifact Registry repo), and there is no `release.yml`:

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

Neither result is *wrong*. The first one is clean code: 40 passing tests, `uv`,
multi-stage Docker, even WIF. It's just not **our** code. Someone on my team would send
it back with the same review comments as always. That's exactly the gap skills close.

## 2. The conventions behind the second run

The fourteen skills come from [`skills-core`](https://github.com/tosun-si/skills-core),
the open-source catalog where I keep the conventions I use on Google Cloud projects:

| Area | Skills |
|---|---|
| Architecture | `python-hexagonal-flat` |
| Python | `python-typer-cli`, `python-pydantic-settings`, `python-typing-models`, `python-functional-style`, `unit-test-given-when-then` |
| Local env | `python-uv-direnv`, `direnv-local-env` |
| Container | `docker-image-conventions`, `python-docker-multistage`, `docker-bake-cache` |
| CI/CD | `cloud-run-cicd-gha` |
| Docs | `readme-manager`, `agents-md-manager` |

A skill is a folder with a `SKILL.md`. The agent loads it when the task matches its
description. And skills compose: `python-docker-multistage` builds on
`docker-image-conventions`, `cloud-run-cicd-gha` builds the image with the bake file
from `docker-bake-cache`, and `python-uv-direnv` adds uv venv activation on top of
`direnv-local-env`. None of them knows about this project. That's the whole point of a
catalog: you write a convention once, and every repository of the team gets it.

Why an MCP server for the demo? Because it's exactly what `python-hexagonal-flat` is
made for: one core, several entrypoints (a CLI locally, MCP over HTTP once deployed),
and BigQuery behind a port that a fake replaces in the tests. The baseline run didn't
come up with that architecture on its own.

## 3. Sharing the skills in a team

Antigravity reads workspace skills from `.agents/skills/`. The real question is how they
get there, the same way on every laptop and in CI. The repository commits a declaration,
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

The skills land in `.agents/skills/` (and in `.claude/skills/` for Claude Code), both
gitignored. The catalog is pinned to the commit of a release, so an upgrade is a
one-line pull request. Why a commit rather than a tag, how upgrades get reviewed and how
CI guards the pin: that's the topic of my
[previous article](https://medium.com/@mazlum.tosun/pin-your-coding-agents-skills-to-a-commit-adk-agents-cli-antigravity-and-pollen-fd3aa066125f).

Notice that the skills are installed **in the project**, not on my machine. pollen can
also deploy them machine-wide (`pollen update -g`), which I keep for personal skills
like my commit conventions. For team conventions, the project is the right place: they
only load when a session opens in this repository, so they don't leak into my other
projects, where a client's conventions or another catalog apply.

## 4. Generating the app

Before writing a single file, Antigravity discovered and read all 14 skills from
`.agents/skills/`. You can see it in the stream log:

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

Then, skill by skill:

- **`python-hexagonal-flat`**: one top-level package `worldcup_mcp/`, no `src/`. Pure
  `core/` modules with zero I/O imports, a `WorldCupStatsPort` Protocol in `ports.py`,
  three operations in `service.py`, the BigQuery adapter in `adapters/`, lazy wiring (so
  `worldcup --help` never touches Google Cloud), and two thin entrypoints over the same
  services: `cli.py` and `mcp.py`.
- **`python-typer-cli`, `python-pydantic-settings`, `python-typing-models`**: a
  `worldcup` CLI with `players` and `teams` sub-commands, `WORLDCUP_`-prefixed settings,
  Pydantic validation at the BigQuery boundary, and `mypy --strict` passing on all 21
  files.
- **`unit-test-given-when-then`**: tests named `test_given_<X>_when_<Y>_then_<Z>`, backed
  by a structural `FakeWorldCupStats`. No mocks, no cloud access.
- **`python-docker-multistage`, `docker-image-conventions`**: the Dockerfile above. It
  even stays on `-slim` rather than Alpine on purpose: `google-cloud-bigquery` and
  `grpcio` ship glibc wheels.
- **`cloud-run-cicd-gha`, `docker-bake-cache`**: `docker-bake.hcl` with the registry
  cache, `ci-cd.yml` (checks on pull requests, deploy to dev on `main`) and
  `release.yml` (a `v*.*.*` tag deploys to prd and creates the GitHub Release).

Here is the port and one operation, as generated. Not a single cloud SDK or framework
import:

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

And the `docker-bake.hcl` shared by local builds and GitHub Actions:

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

A word on the numbers. In the empty folder, the agent never looked at BigQuery: the
prompt didn't give the schema, so it guessed one. For the companion repository,
Antigravity worked in the repo itself, with the same 14 skills, and wired the code to the
real `fifa_world_cup_2026` tables on its own. Different code, same conventions, so the
numbers differ a bit (51 tests instead of 71). Everything passes locally, without
touching BigQuery:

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

And against the real dataset, the local CLI uses the exact same services the MCP server
exposes over HTTP:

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

No service account key anywhere. The workflow authenticates with Workload Identity
Federation, and the identifiers are repository **Variables**, not secrets:
`GCP_WIF_PROVIDER`, `GCP_SA_FAC_DEV`, `GCP_SA_FAC_PRD`, plus the registry and runtime
projects. Nothing internal is hardcoded in this public repository.

On every push to `main`, `ci-cd.yml` runs the checks, pushes the image and its
`:buildcache` to Artifact Registry, and deploys `worldcup-mcp` to Cloud Run with
`--no-allow-unauthenticated`. The service is private by default: only callers with
`roles/run.invoker` reach `/mcp`.

The first push to `main` went green in under two minutes:

```text
✓ lint-and-test in 13s
  ✓ uv run ruff check .
  ✓ uv run ruff format --check .
  ✓ uv run mypy worldcup_mcp tests
  ✓ uv run pytest -q
✓ build-and-deploy in 1m44s
  ✓ google-github-actions/auth@v2          (WIF, no JSON key)
  ✓ docker/bake-action@v5                  (image + :buildcache to Artifact Registry)
  ✓ google-github-actions/deploy-cloudrun@v2
```

Without a token, Cloud Run says no (`HTTP 403`). With a short-lived identity token (or
through `gcloud run services proxy`), `/mcp` answers over Streamable HTTP, straight
from BigQuery:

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

## 6. What the skills don't do

Skills pin the **conventions**, not the output. Run the same prompt twice and you won't
get the same code. You get code that follows the same rules, which is what a reviewer
checks, and what the review still has to check.

Skills also change: a new rule in `python-docker-multistage`, a fix in
`cloud-run-cicd-gha`. Our own skills go through code review in the catalog repository,
like any other code. The next step for us is evals: fixed tasks, the agent run headless
several times, and assertions on what must always hold. The Dockerfile runs as non-root,
no JSON key ever gets committed, the tests are still there.

## 7. Takeaways

- If you want a coding agent to follow your conventions, write them as **skills**, not
  in a wiki.
- The proof is cheap: run the same prompt with and without them, and compare.
- A catalog is written once and applies to every repository of the team.
- Share it as a **declaration** pinned to a commit, not as copied files.

Try it with your own conventions: take the review comment you write most often, turn it
into a skill, and run the same prompt twice. I'd love to hear what changes.

If pollen solves a problem you have, a ⭐ on [GitHub](https://github.com/groupbees/pollen)
helps other teams find it. Issues and feedback are just as welcome.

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
