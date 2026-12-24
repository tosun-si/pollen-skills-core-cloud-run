# LinkedIn post

- **Image**: `article/images/architecture.png`
- **Collaborator**: the pollen co-author
- **Planned**: Tuesday 29 December, 8:30 Paris time (fallback: Tuesday 5 January)

## Post

```text
Same prompt. Same model. Two very different codebases.

🧪 I gave Antigravity (gemini-4-neon-high) the exact same request twice, in an empty folder: a Python MCP server on the 2026 World Cup BigQuery dataset, a CLI, tests, a Dockerfile and a GitHub Actions pipeline to Cloud Run.
First run: 0 skills. Second run: our 14 team conventions, installed as Agent Skills.

🎯 The first result was honestly clean. 40 passing tests, uv, multi-stage Docker, even Workload Identity Federation.
But it wasn't our code: no hexagonal layout, no mypy --strict, MagicMock instead of fakes, :latest pushed with no build cache, identifiers in secrets instead of vars, no release workflow.
Someone on my team would have sent it back with the usual review comments.

📦 The second run followed every convention: flat hexagonal, Typer + pydantic-settings, Given-When-Then tests, non-root image, Docker Bake with registry cache, dev on main and prd on tag. Green on Cloud Run in under 2 minutes.

🚀 The catalog is shared with pollen: one pollen.yaml, pinned to a commit, the same skills on every laptop and in CI.
(Disclosure: I co-author pollen and wrote the skills catalog.)

Try it yourself: take the review comment you write most often, turn it into a skill, and run the same prompt twice.

Full article in the first comment 👇

#AgentSkills #GoogleCloud #CloudRun #Antigravity #Python
```

## First comment

```text
📖 Full article: https://medium.com/@mazlum.tosun/same-prompt-two-codebases-our-team-conventions-as-agent-skills-e1b2a6220ab8
💻 Companion repo: https://github.com/tosun-si/pollen-skills-core-cloud-run
```

## Second comment

```text
If pollen solves a problem you have, a ⭐ helps other teams find it: https://github.com/groupbees/pollen
```
