# projet-integrateur — MARS

## Structure

```text
MARS/
├── frontend/           # React (Vite, TypeScript) + Dockerfile + nginx.conf
├── api/                # FastAPI (Python 3.12, uv) + Dockerfile
├── docker-compose.yml  # Full stack in containers (local)
└── docs/               # Project documentation
```

## Prérequis

- Node.js 22+
- [uv](https://docs.astral.sh/uv/) (installe Python 3.12 tout seul)
- Docker (uniquement pour le mode 2)

## Lancer en local

### Mode 1 — Développement (rechargement à chaud)

Dans deux terminaux :

```bash
# Terminal 1 — API sur http://localhost:8000 (docs : /docs)
cd api
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

```bash
# Terminal 2 — Frontend sur http://localhost:5173
cd frontend
npm install
npm run dev
```

Le frontend appelle toujours `/api/...`. En local, le proxy Vite redirige vers `localhost:8000` en retirant `/api`. En ligne, c'est Nginx qui le fait. Le code est donc identique partout.

### Mode 2 — Stack complète dans Docker (comme en ligne)

```bash
docker compose up --build
```

Puis ouvrir http://localhost:8080.

## Tests et lint

```bash
cd api && uv run pytest && uv run ruff check . && uv run ruff format --check .
cd frontend && npm run lint && npm run build
```

## Branches

- `main` : protégée, toujours déployable.
- `feature/*` : une branche par ticket Jira, mergée par Pull Request.

## Documentation

La documentation de suivi du projet se trouve dans [docs/README.md](docs/README.md).
