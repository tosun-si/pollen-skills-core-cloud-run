# LinkedIn posts

## Teaser

- **Image**: `article/images/teaser.png`
- **Planned**: Thursday 24 December, 8:30 to 9:00 Paris time
- **No link**, neither in the post nor in a comment: if someone asks for the article,
  reply with the Medium link in the thread
- **Purpose**: test the holiday audience. If it gets close to the 2,500 impressions of
  Tuesday 22 December, keep the main post on Tuesday 29 December

```text
Our team conventions live in a wiki nobody opens.

Our coding agent doesn't open it either.

🧪 So I tried something: turn the review comments I write on every pull request into Agent Skills, and see if Antigravity follows them from an empty folder.

🎯 Short answer: it changes almost everything. Layout, tests, Dockerfile, CI/CD.

Full write-up early next week.

🎄 Happy holidays to everyone celebrating!

#AgentSkills #GoogleCloud #Antigravity
```

## Main post

- **Image**: `article/images/architecture.png`
- **Collaborator**: the pollen co-author
- **Planned**: Tuesday 29 December, 8:30 Paris time (fallback: Tuesday 5 January)

### Post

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

### First comment

```text
📖 Full article: https://medium.com/@mazlum.tosun/same-prompt-two-codebases-our-team-conventions-as-agent-skills-e1b2a6220ab8
💻 Companion repo: https://github.com/tosun-si/pollen-skills-core-cloud-run
```

### Second comment

```text
If pollen solves a problem you have, a ⭐ helps other teams find it: https://github.com/groupbees/pollen
```
