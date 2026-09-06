# Estate Pulse UI

The frontend for the Moldova Real Estate Research Platform. It is a Vue 3 + TypeScript single-page application built with Vite and Chart.js.

## Local development

The backend should be available at `http://127.0.0.1:18080`. Vite proxies `/api`, Swagger, and OpenAPI requests to the backend.

```powershell
pnpm install
pnpm dev
```

Open <http://localhost:5173>.

Set `VITE_API_BASE_URL` to use a different API base path. The default is `/api/v1`; see `.env.example`.

## Production build

```powershell
pnpm install --frozen-lockfile
pnpm build
pnpm preview
```

The Docker image builds the static application and serves it through nginx. From the repository root, `docker compose up --build -d` starts the production-style frontend together with the backend and PostgreSQL.

## Main areas

- **Overview** — database size, active listings, price history and job health.
- **Listings** — filters, sorting, pagination and listing details.
- **Research / EDA** — descriptive statistics, distributions, segments, price-area plots, feature coverage, outliers, maps and association heatmaps.
- **Collection** — discovery, detail processing, queue counters, heartbeats, cancellation and job history.
- **Data quality** — missing-field validation and safe raw-to-typed backfill.

The UI is a research and operations client. It does not bypass source access controls and relies on the backend's rate limiter and job state machine.
