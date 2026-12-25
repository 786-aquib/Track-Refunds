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

### Local password recovery

Run `npm run recovery` from mobile/ and keep it running. The Supabase Site URL
for local development is http://localhost:3000/. Open the reset email on the same
Mac, set a new password and return to the app to sign in. The recovery page uses
a temporary session in memory. Signed-in users can use Profile → Change password.
For a hosted build, configure EXPO_PUBLIC_RECOVERY_URL and allow that exact HTTPS
URL in Supabase Auth before building. This flow uses Supabase's default recovery
email link and implicit flow.

### Match statement credits

Choose **Import CSV → Bank statement**. In demo mode, try the sample statement. For your own CSV use up to 5,000 rows and 1 MB, with dates in DD/MM/YYYY or YYYY-MM-DD and amounts in rupees.

```csv
Date,Description,Reference,Credit
10/12/2026,Flipkart OD3291,TX100,1000.00
```

Use a unique bank reference per credit. A blank credit means no deposit. Alternatively use Amount and Type (CR or DR) instead of Credit. The app checks for a merchant or order reference in the description or an exact reference match, and excludes amounts over the outstanding balance. Review each suggestion before confirming. Skip payments already counted manually. Undo from the statement or unlink from refund details.

Parsing happens locally. Confirming sends the bank reference, date and amount with the target refund and prior received total. The app does not upload the file or narration. Run Alembic through revision 004 before using this feature.

### Extract refund details

Sign in and choose Add refund → Read screenshot or message. Paste a single INR refund notice or choose a JPEG/PNG from Files (4 MB, 16 MP maximum). Review and edit before saving. Status, category and relative timelines are preview hints only. Received funds require separate confirmation.

Run uv sync in backend after updating dependencies. Local mode uses the backend with Apple Vision on macOS for screenshots and pattern matching for text. On other platforms local mode supports text only. Gemini mode sends the selected content to Google. Use synthetic examples only on the free tier. The default model is gemini-3.1-flash-lite (override with GEMINI_MODEL). Set GOOGLE_API_KEY in the root .env and restart the API. Never include it in Expo. LangGraph tracing is disabled for extraction.
