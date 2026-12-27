# Backsy developer guide

[Back to Backsy](../README.md)

Run from the project root with Docker Desktop and uv. For a fresh checkout,
copy .env.example to .env and set POSTGRES_PASSWORD to a random value.
Keep the same password when restarting an existing database volume.

```sh
docker compose up -d --build --wait
uv sync --project backend --locked
backend/.venv/bin/python backend/app/embeddings.py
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
iOS and Android default to https://refundradar-api-utjy.onrender.com/api/v1.
Web development defaults to the local API. Cloud and local ledgers are separate.
To override the endpoint, set EXPO_PUBLIC_API_URL in mobile/.env.local to an HTTPS
URL ending in /api/v1 and restart Expo with a clean cache. For local development
use http://127.0.0.1:8000/api/v1 on iOS Simulator or on Android after
`adb reverse tcp:8000 tcp:8000`. Never enter real data in a demo session.

For both simulators, start Metro from mobile/ with
`npx expo start --localhost --port 8084 --clear`. Open Expo Go on iOS with
`xcrun simctl openurl booted exp://127.0.0.1:8084`. On Android use
`adb reverse tcp:8084 tcp:8084` followed by
`adb shell am start -a android.intent.action.VIEW -d exp://127.0.0.1:8084 host.exp.exponent`.
Sign in with the same Supabase account on both devices. Refresh the other device
after recording a change. Cloud access requires an internet connection.

Run `npm ci --legacy-peer-deps` and `npm run web` in mobile/.
The local web origin is http://localhost:8081. Demo changes reset on reload.
Sign in to persist refunds and manual confirmations through the backend.

### Password recovery and dashboard caching

Both apps request Supabase recovery email links with an exact HTTPS redirect to https://backsy-refunds.vercel.app/reset. Use EXPO_PUBLIC_RECOVERY_URL to override it for another deployment, then allow that URL in Supabase Authentication. The hosted page expects the implicit recovery flow and talks directly to Supabase. Stage it with deploy/stage.sh using a publishable key in mobile/.env.local. Run node --test deploy/reset.test.mjs to test the form without sending email.

Mobile devices store only an account-bound, timestamped overview of received and outstanding amounts and the open count in SecureStore. The app ignores snapshots after 24 hours and clears the saved summary on sign-out. A preview requires an existing signed-in session. Failed refreshes never queue writes.

### Match statement credits

Choose **Import → Bank statement**. In demo mode, try the sample statement. For your own CSV use up to 5,000 rows and 1 MB, with dates in DD/MM/YYYY or YYYY-MM-DD and amounts in rupees.

```csv
Date,Description,Reference,Credit
10/12/2026,Flipkart OD3291,TX100,1000.00
```

Use a unique bank reference per credit. A blank credit means no deposit. Alternatively use Amount and Type (CR or DR) instead of Credit. The app checks for a merchant or order reference in the description or an exact reference match, and excludes amounts over the outstanding balance. Review each suggestion before confirming. Skip payments already counted manually. Undo from the statement or unlink from refund details.

CSV parsing happens on the device. The optional Find similar merchants button sends the selected credit including its narration to the authenticated backend. Confirming sends the bank reference, date and amount with the target refund and prior received total. The CSV file itself stays on the device. Run Alembic through head before using this feature.

### Extract refund details

Sign in and choose Add refund → Read screenshot or message. Paste a single INR refund notice or choose a JPEG/PNG from Files (4 MB, 16 MP maximum). Review and edit before saving. Status, category and relative timelines are preview hints only. Received funds require separate confirmation.

Run uv sync in backend after updating dependencies. Both mobile platforms use the same API. Docker includes Tesseract with English data for free OCR. For direct development install the tesseract executable and English language data on PATH. Apple Vision is an optional fallback. Manual text works without either reader. A failed OCR attempt never forwards the upload to Google. Gemini mode sends the selected content to Google. Use synthetic examples only on the free tier. The default model is gemini-3.1-flash-lite (override with GEMINI_MODEL). Set GOOGLE_API_KEY in the root .env and restart the API. Never include it in Expo. LangGraph tracing is disabled for extraction.

### Deadlines and notifications

Run uv sync inside backend and npm ci inside mobile. Use Add refund → Calculate deadline, or review the estimate after extraction. Explicit expected dates take priority. If the initiation date is missing the calculator assumes today in India. It uses the upper end of a range, counts from the following day and treats unqualified days as calendar days. Business days skip Saturdays, Sundays and Indian public holidays from the holidays package. These are estimates, not an official bank calendar. Add a state code and any additional closure dates when recalculating. Only the confirmed due date is stored with the refund.

The bell shows due and overdue balances, upcoming deadlines and payment activity across all periods. On a signed-in phone, enable reminders to show merchant and outstanding amount in device notifications. Local alerts target 10 am IST one day before, on the deadline, and two and seven days after. Up to 60 future alerts are queued. The app reconciles on changes and foregrounding. Changes from other devices require reopening the app with connectivity. The web build offers the centre without OS notifications.

Run node --experimental-strip-types --test mobile/plan.test.mjs for scheduler tests and backend/.venv/bin/python -m unittest discover -s backend for API tests.

### PDF reconciliation and pgvector

Run the setup commands above. The PostgreSQL 16 image builds pgvector from pinned source. Migration 005 requires permission to create the vector extension. The model installer downloads a checksum-verified quantized all-MiniLM-L6-v2 model and tokenizer into ignored .local/minilm. Inference runs on the backend CPU. Missing weights leave reference, merchant and alias matching available.

Sign in → Import → Bank statement → Try sample PDF for a read-only run, or Choose PDF → Preview credits. Use a text-based INR statement up to 5 MB, 40 pages and 500 unique credits. Supported tables need date, narration, unique bank reference and deposit/credit columns or amount with CR/DR. The parser tries grid lines and then aligned headers. Scans, wrapped rows and unfamiliar layouts can be missed or misread. Review amounts and reference numbers. An unmatched refund is not evidence of a missing payment.

The mobile picker may create a local cache copy. The PDF and optional password go to the authenticated API over localhost or HTTPS. A subprocess parses them in memory before LangGraph starts. No statement is sent to Gemini. The workflow filters by account owner and remaining balance, retrieves pgvector cosine neighbours and ranks candidates by reference, merchant, alias or similar text. Scores are heuristic ranks, not probabilities. Only merchant embeddings are cached, keyed by owner and refund. Confirming a credit uses the existing idempotent ledger endpoint. Repeated imports and manual payments still need review.

Optional Langfuse tracing uses LANGFUSE_BASE_URL, LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY in the root .env. Use your project's regional endpoint and restart the API. With no credentials, only local aggregate logs are written. The reconciliation span reports credit count, suggested count, vector availability and matching duration. No document, password, account ID, narration or merchant is included. Full graph tracing stays disabled.

### Qdrant merchant catalogue

Docker Compose runs Qdrant on the loopback interface with a persistent volume. Set QDRANT_URL=http://127.0.0.1:6333 in the root .env, install the embedding model, then run from the repository root:

```sh
docker compose up -d qdrant
PYTHONPATH=backend backend/.venv/bin/python -m app.catalogue
```

This seeds a versioned collection of public merchant aliases using deterministic point IDs. Restart the API after editing .env. Local Qdrant receives query vectors only. The optional cloud configuration uses an HTTPS QDRANT_URL and QDRANT_API_KEY. Run the same seed command with write access and use a read-only collection key for the runtime. Remote mode retrieves the small public catalogue and scores it locally, keeping statement-derived vectors off the cloud. pgvector remains the per-user index. Matching continues without catalogue suggestions when Qdrant is offline.

For a US Langfuse project set LANGFUSE_BASE_URL=https://us.cloud.langfuse.com and use a project Application key. Keep all service keys in the ignored server .env. Only reconciliation metrics are instrumented.

### Gmail discovery

Set GMAIL_ORIGIN to the public HTTPS API origin without a trailing slash. Register that origin plus /api/v1/gmail/callback in the Google OAuth web client. Use a separate persistent Fernet key per deployment. Never copy local mailbox tokens into production. Testing mode requires an allowlisted Google account. Anyone signed into Backsy can import a single pasted notice or screenshot without authorizing Gmail. Background scans only run while the server is awake.

### Development setup

Run all migrations through head. Configure a Google web OAuth client with Gmail API enabled, a testing audience and the gmail.readonly scope. Register `http://127.0.0.1:8000/api/v1/gmail/callback`. Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and a stable Fernet GMAIL_ENCRYPTION_KEY in the private backend environment. Run uvicorn with --no-access-log. Loopback works in the iOS simulator on the API host.

Open Import → Gmail discovery → Connect Gmail. Approve access with a registered tester account. The new Android and iOS builds receive a flow-specific return link. The hosted browser version receives a message from /gmail-return in a separate tab. Keep Gmail discovery open. If automatic return fails, choose Enter a code instead and use the browser’s code within ten minutes. After pairing, a scan starts automatically. Older builds retain manual pairing and scanning. Review dates, amounts and references against your bank before confirming any credit. Local parsing can miss unfamiliar formats. Repeat the scan if more matches remain. Optional 15-minute monitoring requires a running server.

Google grants mailbox-wide read access. The app searches for matching messages and processes bodies in memory without Gemini. Credentials and review details are encrypted in PostgreSQL. Disconnect removes the local connection and review cache, preserving saved ledger entries. Manage Google-side access separately at https://myaccount.google.com/connections.

### Grouped reconciliation and transaction timeline

Apply Alembic through head before starting the API. Import → Gmail discovery ranks unlinked bank credits against unsaved notices and saved refunds. The shared graph uses local merchant vectors for saved records and explicit merchant, alias and reference rules for new notices. Credits before a known start date and conflicting order IDs are excluded. Scores are ranking heuristics. Review ambiguous, amount-only and previously manually credited cases individually. Confirming selected credits writes the group in one transaction. Confirmed bank references cannot be reused. Different bank references for the same underlying payment still require human review.

Try a sample split refund uses synthetic data only. For saved records, open Refunds → Refund details for confirmed credits, manual adjustments and deadlines. Find order history in Gmail searches up to 25 matching messages over 30 days for that reference on request. Matching merchant and order ID plus explicit payment, order or return language are required. Dates reflect the email date. Confirmed milestones persist with the ledger after disconnecting Gmail. Missing historical dates remain unknown.

### Recovery assistant

Sign in and open an overdue refund with an outstanding balance → Draft refund complaint. For a fictional partial refund, open the notification bell → Try a sample recovery. Deadlines use India time. The local message asks for the balance and payment trace, adding an escalation request after seven days. This is an app preference, not a legal deadline. No email is sent automatically. Draft edits last until the screen closes.

The optional Gemini suggestion receives only a generic partial/unconfirmed and recent/week-plus scenario. Inspect the suggested request before replacing your text. Sharing checks the saved ledger again. The separate PDF contains the merchant, order reference, totals, recorded timeline and masked credit references. It excludes message bodies and draft edits. Use Save to Files on iOS or download on web. The PDF summarizes user records and does not prove nonpayment.

### Insights and Ask Backsy

Sign in, open Insights and switch between personal records and fictional sample data. Tap any month to compare additions by tracking date and net dated credits, including manual adjustments. Totals include undated confirmations. Monthly receipts exclude them. All dates use India time. Merchant names are grouped by case and whitespace. An on-time score requires three measured outcomes. Settled cases use the last dated confirmation against the deadline, including manual entries. Open overdue cases count as late. Other cases with unknown outcomes are excluded.

The arrival window uses the middle 50% of historical days to full confirmation, rounded outward, on at least five dated completions with that merchant. Delay risk is based on the share of durations exceeding the current promised interval (moderate from 20%, high from 50%). These are personal historical estimates. Confirmation dates can differ from bank posting dates.

Ask Backsy supports balances, delayed refunds, monthly receipts, merchant comparisons, historical completion times, estimates and lists by expected amount. The read-only LangGraph workflow uses local rules by default. With Gemini enabled, the question text goes to Gemini for intent classification only. The server computes answers from a fixed owner-scoped query. No model-generated SQL, chat storage or ledger changes. Follow-ups can carry merchant, month and intent. Chat resets on close. Sample mode reads fictional data only.

### Ask Backsy agent

Insights → Try sample data → Ask Backsy → Gemini agent. The default local mode still works without an API key. In agent mode POST /api/v1/insights/agent reads one authenticated snapshot or the fictional sample. Gemini receives the question, up to five previous agent questions and availability labels for tool results. Avoid entering sensitive information. Clearing chat, closing the chat or switching modes clears agent question memory. No server chat database is used. When a question refers to “that one”, the first previous result can be selected locally from the same owner's snapshot.

LangGraph allows at most three tool rounds and six read-only calls. get_refunds, compare_merchants, analyze_refund_trends, predict_refund_arrival, prioritize_overdue_refunds and generate_recovery_plan operate on the snapshot. Months include the current calendar month unless previous month is selected. Comparisons use tracking dates and current balances. Trends use posting dates and manual adjustment dates. Forecasts use the merchant’s historical completions. Recovery plans are suggestions only.

Gemini orders evidence and can write connecting prose. Python expands each evidence label and calculates all figures. Unsupported wording falls back to local evidence. Tool errors or timeouts can produce partial results or a local fallback. Confirm the displayed filter scope before acting. Langfuse receives aggregate timings, tool names, round count, mode, demo flag and failure status only. Python tracing of graph inputs is disabled.

From backend, run .venv/bin/python -m unittest test_agent for offline regression checks. Run .venv/bin/python evaluate_agent.py --live for five synthetic tool-selection and evidence checks using Gemini quota. Use --limit 2 for a smaller run. No database data is read during live evaluation.

## Privacy controls

Backsy keeps Gmail optional. Profile → Privacy & data links to Gmail discovery, the device preview preference, Google Account connections, the public policy pages and a private deletion request. The app opens an email draft. It never sends a request automatically. Direct database account deletion is not enabled in this release. Do not represent a submitted request as completed deletion.

A connected user can pause monitoring, clear the encrypted review and checked IDs without unlinking, or disconnect to remove the connection. Gmail access can also be revoked at Google. A new scan can repopulate cleared suggestions. The worker expires review data at startup and approximately hourly while running. When offline, the server cannot run the cleanup task. Accounts are scoped by the verified Backsy login.

- [Privacy](https://backsy-refunds.vercel.app/privacy) · [Terms](https://backsy-refunds.vercel.app/terms) · [Deletion requests](https://backsy-refunds.vercel.app/delete-account)
- [Google verification notes and recorded-demo outline](../deploy/google-verification.md)
- Test public pages with `backend/.venv/bin/python -m unittest deploy.test_policies`. Build them as part of `bash deploy/stage.sh`.

For a deletion request, acknowledge receipt privately. Verify the owner using a separate confirmation sent to the registered address. Never request credentials or codes. If the sender cannot verify ownership, do not disclose whether an account exists. Keep requests pending until an authorized removal process is available and verified. Explain delays, distinguish original messages and device exports from cloud records, and only confirm completion after the login and all associated active records are gone. Keep sensitive requests out of public issue trackers.

### Gmail return setup

Stage the web return page before enabling the new backend. The hosted web return URL is fixed to https://backsy-refunds.vercel.app/gmail-return. Build fresh native binaries for the com.aquibmahmood.backsy scheme. Expo Go cannot register it. Test on a clean install, using an approved account. Confirm that denying consent creates no link, approving starts the first scan, monitoring remains off unless selected, and reconnecting preserves existing suggestions. Google must approve public Gmail access separately.

### Optional Gmail automation

Apply Alembic through head before updating the API. Automatic ledger changes are off by default. In Gmail discovery, choose Set up automatic updates and confirm. Monitoring is a separate opt-in. Manual scans also use this preference. Clearing the Gmail review turns off both options. Disconnecting removes the preference with the mailbox link.

Only messages received after opt-in qualify. The initial rules check Gmail authentication results for exact sender domains, order ID, a single INR amount, and explicit refund or credit wording. The supported merchant domains are amazon.in, flipkart.com and myntra.com. The bank domains are hdfcbank.com, icicibank.com, axisbank.com and sbi.co.in. These rules are conservative and require testing against real, redacted examples before release. Domain authentication alone cannot prove settlement. Bank credits require a matching merchant and order, an unused bank reference and a compatible date and balance. Other items remain in review. Match scores alone cannot change balances.

Notifications shows a seven-day net total, automatic decisions and their recorded balances. Undo credits before undoing a created refund. Undo is recorded permanently in the account history to prevent replay. The activity table belongs to the ledger and must be included in account exports and deletion procedures. It deliberately survives clearing inbox suggestions and disconnecting Gmail. No email text or Google tokens are written to this table.
