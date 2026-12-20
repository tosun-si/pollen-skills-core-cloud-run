# Your team conventions as Agent Skills: from an empty folder to Cloud Run with Antigravity and pollen

<!-- Draft. Audience: GDE / Google Cloud community. Tool: Antigravity.
     [TBD] marks what must come from the real run: generated code, outputs, screenshots. -->

Every team has conventions: how a Python service is laid out, how its Dockerfile is
built, how it reaches Cloud Run. They usually live in a wiki nobody reads, in the head
of two senior engineers, and in review comments repeated on every pull request.

A coding agent does not read the wiki either. Ask Antigravity for "a Python service
deployed to Cloud Run" and you get *a* service: a `src/` layout or not, a single-stage
Dockerfile running as root, a service account key in a GitHub secret. Reasonable code,
just not **your** code.

Agent Skills fix the first half of the problem: a skill is a folder with a `SKILL.md`
that the agent loads when the task matches its description. Put your conventions in
skills and the agent follows them. This article covers the second half: **how a team
shares those skills, pins them, and upgrades them on purpose** — with
[pollen](https://github.com/groupbees/pollen).

> Disclosure: I am the author of pollen and of the skills catalog used here.

## 1. The catalog: conventions as skills

[`skills-core`](https://github.com/tosun-si/skills-core) is an open-source catalog of
the conventions I use on Google Cloud projects. For this article, fourteen of them:

| Area | Skills |
|---|---|
| Architecture | `python-hexagonal-flat` |
| Python | `python-typer-cli`, `python-pydantic-settings`, `python-typing-models`, `python-functional-style`, `python-uv-direnv`, `unit-test-given-when-then` |
| Container | `docker-image-conventions`, `python-docker-multistage`, `docker-bake-cache` |
| CI/CD | `cloud-run-cicd-gha` |
| Docs | `readme-manager`, `agents-md-manager` |

They compose: `python-docker-multistage` builds on `docker-image-conventions`,
`cloud-run-cicd-gha` builds the image with the bake file of `docker-bake-cache`.
None of them is specific to this project — that is the point of a catalog.

## 2. Installing skills: copy, vendor, or declare

Antigravity reads workspace skills from `.agents/skills/` (and still from the older
`.agent/skills/`). Its documentation suggests committing them so the team shares
them. That works, and it is pinned and reviewed. It also means:

- copied files that drift from the catalog, with no record of which version they came from;
- upgrades by hand, drowned in large diffs;
- the same skills copied into every repository of the team.

pollen takes the other route: the repository commits a **declaration**, and the
skills are deployed from it.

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

pollen deploys the skills into `.agents/skills/` (Antigravity, Gemini CLI, Codex…)
and `.claude/skills/` (Claude Code), records what it installed, and both folders are
gitignored. `pollen list` says which commit each skill comes from.

Three details matter:

- **`revision` is a commit, not a tag.** A tag can be moved by anyone with push rights;
  a commit is the hash of its content. The tag stays readable in the comment.
- **The pinned `pollen.yaml` is the lock.** Skills have no transitive dependencies and
  pollen resolves no version ranges, so there is no lockfile to maintain beside it.
- **Choosing is explicit.** `pollen show <repo>` lists what a source provides and prints
  the `revision:` line to paste; you take the skills you need, not the whole catalog.

## 3. Generating the app in Antigravity

The app: a small MCP server answering questions on the 2026 World Cup from BigQuery.
Why an MCP server? It is exactly what `python-hexagonal-flat` is for: one core, several
entrypoints — a CLI to try it locally, MCP over HTTP once deployed — and BigQuery
behind a port, replaced by a fake in the tests.

The prompt, deliberately short — the conventions are in the skills, not in the prompt:

> [TBD: final prompt] Create a Python MCP server that answers questions on the 2026
> World Cup from the BigQuery dataset `fifa_world_cup_2026`: top scorers, a team's
> matches, a player's stats. Add a CLI for local use. Deploy it to Cloud Run.

[TBD: screenshot — the skills Antigravity loaded for this task]

### What the skills changed

[TBD: run the same prompt in an empty folder without skills, and compare.]

| | Without skills | With skills-core |
|---|---|---|
| Layout | [TBD] | `core/`, `ports.py`, `service.py`, `adapters/`, `wiring.py`, `cli.py`, `mcp.py` |
| BigQuery in tests | [TBD] | a structural fake of the port, no cloud |
| Dockerfile | [TBD] | uv builder, lean runtime without uv, non-root user |
| CI auth to Google Cloud | [TBD] | Workload Identity Federation, no JSON key |
| Image build | [TBD] | Docker Bake with a registry cache in Artifact Registry |

[TBD: excerpts of the generated `service.py`, `ports.py`, `Dockerfile`, `.github/workflows/ci-cd.yml`]

One limit to state plainly: pinning pins the **conventions**, not the output. Two runs
of the same prompt do not produce the same code. They produce code that follows the
same rules, which is what a reviewer checks.

## 4. Deploying to Cloud Run

[TBD: the WIF setup, the repo Variables, the first push to `main`, the deployed service,
a call from an MCP client.]

## 5. Upgrading the conventions on purpose

The catalog evolves: a new rule in `python-docker-multistage`, a fix in
`cloud-run-cicd-gha`. A team wants those changes, but not silently.

```bash
pollen outdated
```

```bash
pollen autoupdate --freeze --min-release-age 7d
```

`autoupdate --freeze` moves each source to its highest stable release and writes the
commit of that tag; with `--min-release-age 7d`, to the highest release at least seven
days old. That catches a broken or quickly pulled release, not an attacker: a tag's date
is set by whoever creates it, so it can be backdated.

The real safeguard is the pull request: one line per source, and the reviewer reads what
changed upstream before merging.

```bash
git diff fb9c10b3..<new commit> -- skills/
```

## 6. Guarding the pin in CI

```bash
pollen validate --config-only --pinned
```

Offline, it fails when a source is pinned to a branch or a tag instead of a commit.
pollen also refuses skills whose files hold invisible characters — a classic way to
hide instructions from a human reviewer while the agent still reads them.

[TBD, once shipped in pollen: the check that a pinned commit is the commit of an
upstream release. Without it, a commit pushed to a fork can be fetched through the
upstream URL and pinned under a reassuring `# vX.Y.Z` comment.]

## 7. Takeaways

- Conventions a coding agent follows have to be **skills**, not a wiki.
- A team shares skills best through a **declaration**: one `pollen.yaml`, pinned to
  commits, the deployed skills gitignored.
- Upgrades become **reviewed pull requests**, with a grace period.
- The same `pollen.yaml` serves Antigravity, Gemini CLI, Codex and Claude Code.

[TBD: links to the repo, pollen, skills-core; blog-article-footer]
