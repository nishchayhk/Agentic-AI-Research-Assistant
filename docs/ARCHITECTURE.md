# Architecture and implementation notes

## Components

| Component | Responsibility |
|---|---|
| React + Vite | Account screen, topic composer, polling, report rendering and export |
| FastAPI | Typed API, JWT authentication, job orchestration |
| SQLite | User accounts and owned research records, WAL mode |
| LangGraph | Fixed four-node asynchronous pipeline, bounded state |
| SearXNG | Internet metasearch through a trusted configured endpoint |
| Ollama | Local JSON generation for planning, analysis and report writing |
| Nginx | Static production frontend and same-origin API reverse proxy |

## Pipeline

1. Planner receives topic and query budget. Original question is retained; duplicate queries removed.
2. Collector executes queries concurrently, stores up to 12 unique HTTP(S) result URLs with snippets and stable IDs. Search failures are recorded; zero evidence fails the job.
3. Analyst receives the collected snippets as untrusted data and produces findings plus gaps. Findings lacking known citation IDs are discarded.
4. Writer assembles report sections with known IDs. If no valid sections are produced, cited analyst findings are used instead. Source ID validation is structural, not a guarantee of accuracy.

The graph is intentionally bounded: maximum five searches, 12 sources, three model requests and two concurrent jobs. The application is not a general autonomous agent with arbitrary tools or shell execution. No LLM-generated code is executed. No arbitrary page fetches are performed server-side. Prompt injection is mitigated by instructions and structured data, not eliminated.

## Persistence and access

Accounts are stored with Argon2 hashes. JWT claims are verified with HS256, issuer and expiry. All job reads, exports and deletes are scoped by owner. SQLite transactions enforce the global active-job limit. Jobs are in-process; deployment must use one worker. A server restart marks unfinished records failed. For multi-worker hosting, replace with a durable broker and worker service plus PostgreSQL and per-tenant rate limits.

## Evaluation plan

- Unit: citation filtering, URL validation.
- Integration: register/login, unauthorized access, ownership isolation, demo pipeline, export, deletion, provider failures.
- Live evaluation (requires installed providers): compare report claims with original source pages; measure source coverage, citation entailment, conflicting evidence, latency and failures. Test adversarial snippets with embedded instructions. Do not treat ID validation as fact checking.
- UI: verify sign-in, keyboard navigation, mobile layout, job polling, source navigation and export in a browser.

## Verification status at delivery

Backend tests passed with the sequential runner because LangGraph was not installed in the generation environment. The normal dependency installation enables the graph runner; live SearXNG/Ollama, Docker builds and the production frontend build require local verification. The npm registry was inaccessible in the generation environment.
