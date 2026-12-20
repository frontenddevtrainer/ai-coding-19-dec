# TalentMatch

AI-assisted shortlisting for NHS recruitment. A recruiter gives a job description. The system finds candidates, ranks them and gives the reasons. A person makes each decision.

The plans and designs are in [plans/](plans/README.md). The coding rules are in [AGENTS.md](AGENTS.md) and [standards/](standards/README.md).

## Folders

| Folder | Content |
|---|---|
| [backend/](backend/README.md) | Python API, workers and migration entry point |
| [frontend/](frontend/README.md) | React and TypeScript web app |
| [infra/](infra/README.md) | Bicep templates and deploy scripts for Azure UK South |
| [.github/workflows/](.github/workflows/) | CI gates, the AI pull request review and the deploy to dev |
| [plans/](plans/README.md) | Architecture, compliance, design and roadmap |
| [standards/](standards/README.md) | Coding standards |

## Run the quality gates

Run the gates before you open a pull request. CI runs the same gates.

```bash
# Backend (uv and Python 3.13)
cd backend
uv sync --locked
uv run ruff format --check . && uv run ruff check . && uv run mypy . && uv run pytest

# Frontend (Node 26, see frontend/.nvmrc)
cd frontend
npm ci
npm run format && npm run lint && npm run typecheck && npm test
```

Install the pre-commit hooks one time: `uvx --from pre-commit pre-commit install`.

## AI pull request review

[pr-review.yml](.github/workflows/pr-review.yml) reviews each pull request one time, when you open it. It uses opencode and an OpenAI model on OpenRouter. It adds a summary and comments on the changed lines. It does not approve or block the pull request.

- Set the repository secret `OPENROUTER_API_KEY` before you use the workflow.
- The workflow sends the diff and the files that it reads to OpenRouter.
- The workflow does not run for pull requests from forks or from Dependabot.
- To change the model, change `REVIEW_MODEL` in the workflow.
- To change the review rules, change [review-prompt.md](.github/review-prompt.md).
