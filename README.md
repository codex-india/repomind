# RepoMind

RepoMind gives contributors an evidence-based first read of a public GitHub repository. It fetches repository metadata and a bounded set of source files, then provides file browsing, onboarding notes, evidence-based Q&A, and a path-based diff review.

## Features

- Public GitHub repository validation and read-only retrieval.
- A saved snapshot of the inspected tree and retrieved file contents.
- Architecture overview, dependency-manifest list, onboarding notes, and an optional interactive Mermaid map.
- Lexical retrieval by default; optional embeddings and grounded answers with source paths when an AI provider is configured.
- Diff path overlap review, clearly labeled as a heuristic.

## Run locally

Requirements: Python 3.11+, Node.js 22+, npm, and Git.

Terminal 1, from this repository:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Terminal 2, from the repository root:

```powershell
npm install
npm run dev
```

Open http://localhost:5173. API documentation is at http://localhost:8000/docs. The API uses a local SQLite file by default. No AI key is needed for the deterministic features.

To run multiple standalone apps side by side, set `API_PROXY_TARGET` in `frontend/.env.local` to that app's backend URL. It defaults to `http://localhost:8000`.

## Configuration

Copy `.env.example` to `.env`. `GITHUB_TOKEN` is optional and can raise GitHub API limits. `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_EMBEDDING_MODEL` are optional. RepoMind currently supports public repositories only and does not clone or execute their code.

## Checks

```powershell
Set-Location backend
ruff check app tests migrations ../shared/common/ai_engineering_lab_common
pytest -q
Set-Location ..
npm run build
```

## Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The frontend is served on port 5173, the API on port 8000, and PostgreSQL stores the snapshot data. See [SECURITY.md](SECURITY.md) for deployment limits.
