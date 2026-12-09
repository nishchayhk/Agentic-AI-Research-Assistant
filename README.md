# Fieldnote — Agentic AI Research Assistant

A local-first, source-aware research workspace. Ask a question, let four specialized AI stages plan and search, then inspect evidence and export a structured report. A deterministic demo mode makes the complete workflow usable without a model or search engine.

## Features

- Planner, evidence collector, analyst and report writer coordinated with LangGraph.
- Parallel SearXNG metasearch, deduplicated evidence, bounded search depth and validated source IDs.
- Ollama inference with configurable local model; no paid AI API required.
- Responsive React workspace, progress polling, history, cited sections, source inspection and Markdown export.
- FastAPI, automatic OpenAPI docs, SQLite persistence, Argon2 password hashing, expiring JWT authentication and per-user report isolation.
- Docker Compose, Nginx, synthetic demo mode, automated backend tests and GitHub Actions CI.

## Quick start (Windows, macOS or Linux)

Install Docker Desktop (or Docker Engine with Compose). From the repository root:

**PowerShell**

```powershell
Copy-Item .env.example .env
docker compose up --build -d
```

**Linux/macOS**

```bash
cp .env.example .env
docker compose up --build -d
```

Open http://localhost:5173, create an account with a password of at least 10 characters, enter a research question and start research. By default the example environment enables **demo mode**, which returns explicitly labelled synthetic evidence, not real research. Swagger: http://localhost:8000/docs. Health: http://localhost:8000/api/health.

`docker compose logs -f backend` shows backend logs. `docker compose down` stops containers without deleting the database. `docker compose down -v` deletes local data.

## Enable real AI and internet research

1. Install Ollama from https://ollama.com/ and pull a model: `ollama pull qwen2.5:7b`. Smaller models can be used by changing `OLLAMA_MODEL`.
2. Ensure Ollama is running and reachable from the backend container. On Windows, set the user environment variable `OLLAMA_HOST=0.0.0.0:11434`, quit Ollama completely and restart it. On Linux, configure the service environment similarly. Restrict the port with your firewall to trusted local/container traffic; Ollama itself does not require authentication. If you prefer not to expose the listener, use the non-Docker backend instructions below with Ollama bound to localhost.
3. In `.env`, set `DEMO_MODE=false`, `OLLAMA_URL=http://host.docker.internal:11434` and `OLLAMA_MODEL=qwen2.5:7b`. Generate a persistent secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and paste it into `JWT_SECRET`.
4. Start all services: `docker compose --profile live up --build -d`. SearXNG runs on port 8080 and is configured to allow JSON searches. External search engines may rate-limit or block queries; inspect SearXNG logs when results are empty.
5. Refresh the page and submit a question. The model uses bounded context and output, and may take minutes depending on hardware. Source links open in a browser; the backend does not fetch arbitrary result URLs.

## Run without Docker (development)

Python 3.12 and Node.js 22 recommended. Run commands from the specified folders. For the demo, no Ollama or SearXNG needed.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:DEMO_MODE='true'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Linux/macOS equivalent:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
DEMO_MODE=true .venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```


Open http://localhost:5173. Vite proxies API requests to the backend. For live development, start only SearXNG from the root (`docker compose --profile live up -d searxng`), run Ollama locally, and set backend process environment `DEMO_MODE=false`, `OLLAMA_URL=http://localhost:11434`, `SEARXNG_URL=http://localhost:8080`. The Python app reads process environment variables, not the root `.env` file automatically.

## Architecture

```mermaid
flowchart TD
    U[React workspace] --> A[FastAPI / JWT]
    A --> D[(SQLite)]
    A --> P[Planner]
    P --> C[Parallel evidence collector]
    C --> S[SearXNG]
    C --> N[Analyst]
    N --> W[Report writer]
    P -.-> O[Ollama]
    N -.-> O
    W -.-> O
    W --> V[Citation ID validation]
    V --> D
    D --> A
```

See [architecture notes](docs/ARCHITECTURE.md) for design choices and limitations.

### API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | API status and configured model |
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Obtain JWT |
| POST | `/api/research` | Submit topic and search depth (1–5) |
| GET | `/api/research` | Own recent jobs |
| GET | `/api/research/{id}` | Job status and report |
| GET | `/api/research/{id}/export` | Markdown report |
| DELETE | `/api/research/{id}` | Delete finished job |

Send `Authorization: Bearer <token>` for research endpoints. Interactive API docs are available at `/docs` on the backend port.

## Tests and build

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

```bash
cd frontend
npm install
npm run build
```

CI runs both on pushes and pull requests. Dependency versions are ranges; commit the generated npm lockfile and pin Python/container dependencies after verifying them in your environment.

## Publish to GitHub

Create an empty repository named `agentic-ai-research-assistant` in your GitHub account. From the extracted project root:

```bash
 git init
 git add .
 git commit -m "Initial release of Fieldnote AI Research Assistant"
 git branch -M main
 git remote add origin https://github.com/YOUR_USERNAME/agentic-ai-research-assistant.git
 git push -u origin main
```

Replace `YOUR_USERNAME` and ensure `.env`, database files and model files are not committed. The `.gitignore` excludes them. No model weights are distributed here.

## Limitations and security

This is a functional local-first starter, not a hardened public SaaS. It analyzes search snippets, not full source pages. Model output can be wrong even when IDs are valid: users must verify cited pages. Search queries leave the machine through configured search engines; Ollama inference can stay local. Do not submit secrets or private data to search. There is no independent fact-checking, semantic citation verification, embedding store, iterative autonomous browsing or durable task queue. Jobs run in one backend process and interrupted jobs are marked failed after restart. Registration is open on the local service; tokens are held in browser session storage and logout removes the local token but does not revoke it on the server. Before public deployment add TLS, rate limits, account verification, secure cookie sessions/revocation, monitoring, a durable queue and a security review. Demo mode and local settings must not be represented as live results. The backend can run sequentially if LangGraph is unavailable; normal dependency installation enables LangGraph.

## License

MIT for original project code. Third-party packages and model weights retain their own licenses.
