# RefundRadar backend

Run from the project root with Docker Desktop and uv. For a fresh checkout,
copy .env.example to .env and set POSTGRES_PASSWORD to a random value.
Keep the same password when restarting an existing database volume.

```sh
docker compose up -d --wait
uv sync --project backend --locked
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
backend/.venv/bin/uvicorn app.main:app --app-dir backend --port 8000
```

Open http://127.0.0.1:8000/docs. GET /health checks the process.
GET /ready checks database access and the refunds table. The local database
and username are both refundradar at 127.0.0.1 port 54329.

Set SUPABASE_URL to your project URL for GET /api/v1/me. Use a Supabase
access token from a project with asymmetric ES256 or RS256 signing.
Authentication uses the project's public JWKS. DATABASE_URL independently
overrides local PostgreSQL for both the API and migrations.

Stop the API with Ctrl+C in its terminal and stop PostgreSQL with
`docker compose stop`. The named volume persists across restarts.

## Authenticated ledger

Sign in through Supabase Auth on the client. Paste the access token into
Swagger's Authorize dialog or send it as a Bearer token. All routes below
use /api/v1 and derive ownership from the verified token.

- GET /me returns the authenticated UUID. PUT /profile sets display_name.
- PUT /accounts/{record_id} accepts institution, kind (bank or credit_card)
  and last_four as a four-digit string.
- PUT /transactions/{record_id} accepts account_id, posted_on (YYYY-MM-DD),
  amount_paise, direction (credit or debit), description and optional reference.
- PUT /refunds/{record_id} accepts merchant, expected_paise and optional
  expected_by, account_id and reference. These are expected refunds only.
- GET /profile, /accounts, /transactions and /refunds read your records.
  Lists accept limit and offset.

Use a fresh UUID per new record and reuse it on retries. Different payloads
for the same record return 409. Monetary values use positive integer paise.
The local PostgreSQL owner bypasses RLS, so API queries explicitly scope
reads and foreign keys by owner. New tables default to deny for direct clients.

Run the rollback-only integration check after migration:
`backend/.venv/bin/python -m unittest discover -s backend`.

## Mobile and web app

In mobile/, copy .env.example to .env.local and enter the Supabase URL
and public publishable key. Never use a service role key in the app.
For physical devices, set EXPO_PUBLIC_API_URL to a reachable API ending in /api/v1.

Run `npm ci --legacy-peer-deps` and `npm run web` in mobile/.
The local web origin is http://localhost:8081. Demo changes reset on reload.
Sign in to persist refunds and manual confirmations through the backend.
