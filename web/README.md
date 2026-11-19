# SPP Navigator web front end (PLAN.md step 10)

Next.js + TypeScript. Same pages as the Streamlit app (portfolio, product with the "why", interactive
supply chain map, export, what-if and review, data quality, edit and sign off), reading everything
from the API in `../api`. No business logic here.

```bash
# 1. start the API (from the project root)
uvicorn api.main:create_app --factory --port 8000
# 2. start the front end
cd web && npm install && npm run dev        # http://localhost:3000
```

- Types come from the API's OpenAPI schema: after changing the API, run `python -m api.export_openapi`
  (project root) and then `npm run gen:api` here. `npm run typecheck` fails if the pages no longer match.
- `NEXT_PUBLIC_API_URL` sets where the API runs (default http://localhost:8000; see `.env.example`).
- `docker compose up --build` in the project root runs API and front end together.
