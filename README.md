# pollen-skills-core-cloud-run

A conventions catalog, pinned with pollen, drives Antigravity to generate a flat hexagonal Python MCP server, its uv Dockerfile and its GitHub Actions deployment to Cloud Run.

## Description

Companion code of a blog article for the Google Developer Experts community. The team conventions live as Agent Skills in [`tosun-si/skills-core`](https://github.com/tosun-si/skills-core), declared in [`pollen.yaml`](pollen.yaml) and pinned to the commit of a release. The coding agent reads them from `.agents/skills/` and generates the app accordingly.

The article draft is in [`article/article.md`](article/article.md).

## Getting started

### Prerequisites

- [pollen](https://github.com/groupbees/pollen) ≥ 0.8.0
- [uv](https://docs.astral.sh/uv/)

### Installation

Deploy the pinned skills into `.claude/skills/` and `.agents/skills/`:

```bash
pollen update
```

Check what is deployed, and from which commit:

```bash
pollen list
```

### Usage

Check that every source is pinned to a full commit SHA (offline, CI-friendly):

```bash
pollen validate --config-only --pinned
```

See whether a source has a newer release:

```bash
pollen outdated
```
