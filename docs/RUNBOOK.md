# Operations Runbook

Source of truth: `render.yaml`, `Dockerfile`, `src/main/resources/application.properties`

## Architecture

```text
GitHub Pages (frontend)
  -> Render.com (primary backend, Quarkus JVM uber-jar)
  -> Vercel Serverless Function (fallback `/api/all`, direct Supabase-backed generation)
Render.com -> Supabase (PostgreSQL)
```

## Deployment

### Backend (Render)

- Trigger: push to `master`.
- Runtime: Docker image based on Temurin 21 JRE.
- Build artifact: Quarkus uber-jar (`*-runner.jar`), tests skipped in Docker build stage.
- Health check: `GET /q/health`.
- Required env vars in Render dashboard:
- `SUPABASE_DB_URL`
- `SUPABASE_DB_USER`
- `SUPABASE_DB_PASSWORD`

### Frontend (GitHub Pages)

- Trigger: push to `master` with changes under `frontend/**`, or manual workflow dispatch.
- Workflow: `.github/workflows/frontend.yml`

### Fallback API (Vercel Lambda)

- Frontend fallback target is hardcoded in `frontend/app.js`:
  - `FALLBACK_API_BASE = https://propozitii-nostime.vercel.app/api`
- Function implementation:
  - `api/all.ts` (TypeScript Vercel function)
- Function contract used by frontend:
  - `GET /api/all?minRarity=1..5&rarity=1..5`
  - response keys: `haiku`, `distih`, `comparison`, `definition`, `tautogram`, `mirror`
- Required CORS response header for GitHub Pages callers:
  - `Access-Control-Allow-Origin: <allowed origin from ALLOWED_ORIGINS>`
- Required env vars in Vercel project:
  - `SUPABASE_URL`
  - `SUPABASE_PUBLISHABLE_KEY` (preferred)
- `SUPABASE_URL` must be `https://<project-ref>.supabase.co` (HTTP API URL), not a JDBC URL.
- Optional env vars:
  - `ALLOWED_ORIGINS` (comma-separated)
  - `ALLOW_SUPABASE_SERVICE_ROLE_FALLBACK=true` (explicit opt-in only)

### Database (Supabase)

- Schema migrations via Flyway files in `src/main/resources/db/migration/`.
- In production, auto-migrate at startup is disabled (`%prod.quarkus.flyway.migrate-at-start=false`). No Flyway tracking table exists on prod.
- Apply production schema changes via GitHub Actions: `.github/workflows/database.yml` → `run-migrations` with explicit versions (e.g. `V4,V5`).
- For V6–V10 follow the [LOC rollout](loc.md) before deploying either consumer. Refresh via `import-loc` and restart Render to refresh its counts.
- Apply V10 and check `generation_heads` on both roles before merging the definition change. Populated V9 needs no reimport.
- Before merging the mixed-tense generators into master, confirm the V9 import has populated both tenses and both runtime roles can read them. A green production gate can trigger deployment immediately. CI uses isolated fixtures and cannot verify live readiness.
- Required GitHub secrets: `SUPABASE_DB_URL`, `SUPABASE_DB_USER`, `SUPABASE_DB_PASSWORD`.

## Monitoring

### Health Check

```bash
curl https://propozitii-nostime.onrender.com/q/health
```

Expected healthy response:
```json
{"status":"UP"}
```

Fallback API check:
```bash
curl "https://propozitii-nostime.vercel.app/api/all?minRarity=1&rarity=2"
```

### Primary/Fallback smoke parity

Validate both `/api/all` surfaces with one command:
```bash
npm run smoke:parity
```

Overrides:
- `SMOKE_PRIMARY_API_BASE`
- `SMOKE_FALLBACK_API_BASE`
- `SMOKE_TIMEOUT_MS` (default `65000`)

The script checks response shape and string payloads for the shared contract; it does not require identical generated text.

### Logs

- Backend logs: Render dashboard.
- Default log level: `INFO`.
- Package debug level: `scrabble.phrases` set to `DEBUG`.
- Generator diagnostics (debug): `WordRepository` now logs selection strategy (`count_offset`, `order_by_random_not_in`, rhyme-group cache/DB path), rarity range, and exclude-set size when `DEBUG` is enabled for `scrabble.phrases`.

## Common Incidents

| Error Code | Meaning | Possible Cause | Action |
|-------------|---------|---------------|--------|
| 401         | Unauthorized | Invalid or missing `SUPABASE_PUBLISHABLE_KEY` or `SUPABASE_SERVICE_ROLE_KEY`. | Verify environment variables in Vercel/Render. |
| 403         | Forbidden | Origin mismatch in `ALLOWED_ORIGINS`. | Ensure the request `Origin` is in the allowlist. |
| 404         | Not Found | Missing table or schema mismatch. | Check if migrations (Flyway) were applied successfully. |
| 429         | Too Many Requests | Rate limiting triggered. | Reduce request frequency or check Supabase usage dashboard. |
| 500         | Internal Error | Unexpected server-side failure. | Check Render/Vercel logs for stack traces. |


### Cold Start Latency

Symptom:
- first request after idle can be slow on free tier.

Mitigation:
- frontend tries Render with an 8s fetch timeout (`FETCH_TIMEOUT = 8000`)
- if Render is not already marked healthy, the fallback API starts after a 1.2s hedge delay and the first successful response wins
- background health polling keeps checking Render for up to 12 retries at 5s intervals, so a temporarily cold backend can recover without blocking the visible fallback

### Database Connection Errors

Symptom:
- `PSQLException`, backend 500s.

Checks:
1. Verify Render env vars are set correctly.
2. Verify Supabase project is active.
3. Validate connectivity from backend logs.

### Supabase Query Status Matrix

| Status | Surface | Usually means | First check |
|--------|---------|---------------|-------------|
| 500 | Render backend or Vercel fallback | Missing or invalid Supabase env vars, bad Supabase URL, database auth/connectivity failure, or an unhandled exception. Vercel returns `Missing SUPABASE_URL or Supabase API key` when initialization fails. | Verify `SUPABASE_*` env vars, confirm the Supabase URL is `https://<project-ref>.supabase.co`, then inspect backend/fallback logs. |
| 429 | Render backend | Per-IP rate limit exceeded before query execution. The limiter uses the first `X-Forwarded-For` value and allows 30 requests/minute. | Wait for the 60s window to clear or lower the request rate while testing. |

### Migration Drift / Validation Failures

Symptom:
- Flyway validation errors in non-prod environments.

Fix:
1. Do not modify already-applied migration files.
2. Add new migration files for schema changes.
3. If needed, repair failed Flyway history entries carefully.

### Rate Limiting Complaints

Behavior:
- backend limits to 30 requests/minute per `X-Forwarded-For` first IP.
- returns HTTP 429 with JSON error body.

## Rollback

### Backend

1. Render dashboard rollback to previous deploy.
2. Or `git revert <commit>` and push to `master`.

### Frontend

1. Revert commit touching `frontend/**` and push.
2. Or redeploy older commit via GitHub Actions run.

### Database

- Flyway is forward-only by default.
- Emergency rollback is manual SQL and should be documented per incident.

## Operational Parameters

| Parameter | Value | Source |
|---|---|---|
| Rate limit | 30 req/min/IP | `RateLimitFilter.kt` |
| DB pool max | 4 | `application.properties` |
| DB acquisition timeout | 60s | `application.properties` |
| Prod flyway auto-migrate | disabled | `application.properties` |
| Health path | `/q/health` | Quarkus config |
| Rarity range | `minRarity=1..5` (default 1), `rarity=1..5` (default 2) | `PhraseResource.kt` |

### Automatic production deployments

Every merge or direct push to `master` runs the backend and Node suites on
that commit. Database migrations remain manual. The separate GitHub Pages
workflow runs for frontend changes and uses a distinct job name to avoid
colliding with the backend check.

Vercel requires only the GitHub check `production-gate` for Production.
[The workflow](../.github/workflows/production-gate.yml) runs on every push
to master. PRs run the offline tests as `Test production gate`.

- [The gate](../scripts/ci/production_gate.py) requires all seven baseline
  GitHub Actions results in `REQUIRED` on the exact commit. It also checks
  newly reported jobs, workflow runs and the latest status in each context.
  Leave the gate independent of other jobs. It ignores its own job and run
  and the `Vercel` status from `vercel[bot]` to avoid a promotion deadlock.
- Only successful results pass. Failed, skipped, neutral and cancelled results
  block release. Allow 30 seconds with a stable green set before promotion.
  Missing required results or prolonged pending jobs time out after 15 minutes.
  API errors fail closed. Inspect the gate log for the missing or failed name.
- Additional checks reported during that window are picked up automatically.
  A check that never starts or first appears after the gate exits cannot be
  discovered. Add new mandatory GitHub Actions job names to `REQUIRED` and
  the test fixture, and run them on every master push. Keep names unique.
  Update the same list when renaming a required job. A check that depends on
  production promotion must not be a prerequisite for that promotion.
- Test locally with `python3 -B -m unittest discover -s scripts/ci -v`.
  After a transient failure, resolve or rerun failing checks first, then
  rerun Production gate on the same SHA. Check the live SHA before retrying.

- Both apps need access to `fabian20ro/propozitii-absurde` (repository ID
  `1322516687`). The original GitHub URL redirects to an archived repository.
- Render uses **Git Provider** with Docker, branch `master`, **Auto-Deploy →
  After CI Checks Pass**. Keep build filters empty. Render waits for GitHub
  checks before starting the deployment. It accepts neutral and skipped
  results, so keep master CI unconditional. Match the Live SHA on the Deploys
  page to the merge commit and check [health](https://propozitii-nostime.onrender.com/q/health).
- Vercel tracks `master` in Production with automatic domain assignment.
  It can build during CI. Production traffic stays on the previous deployment
  until `production-gate` passes. Use output directory `public` and the
  following project build override.
  Compare [version.txt](https://propozitii-nostime.vercel.app/version.txt)
  with the same merge SHA after the deployment is Ready.

  ```sh
  npm run build && mkdir -p public && printf '%s\n' "${VERCEL_GIT_COMMIT_SHA:-$(git rev-parse HEAD)}" > public/version.txt
  ```

- Run `npm run smoke:parity` for the six shared fields, timestamp and Vercel's
  minimalist field. Check the browser at 1–2 and 1–5. Measure both latency and
  content since an unsatisfied constraint can return HTTP 200.
