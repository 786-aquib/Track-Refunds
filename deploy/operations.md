# Operating Backsy

Apply Alembic through 009_delivery before starting the API. Verify /ready. Run one API process initially. Each process starts six concurrent Gmail workers. Workers claim one mailbox at a time with a four-minute lease. Results from invalidated or replaced leases are discarded. Monitor failures and consider a longer lease if large scans routinely exceed it. Once idle each worker waits 15 seconds. Successful scans schedule the next scan 15 minutes after completion. Sleeping hosts pause every worker.

## Capacity gate

Run `python -m unittest test_launch` from backend with a disposable local PostgreSQL database migrated to head. It uses temporary tables and fake provider replies. The 1,000-row test measures claim overhead only. With six workers the theoretical mean time budget to drain 1,000 jobs in 900 seconds is 5.4 seconds per job including database and Gmail latency. Measure sustained throughput using synthetic messages and realistic provider delays, check provider quotas and database connection limits, then measure p95 API latency and queue age on an authorized staging service before promising capacity. Do not load-test production.

## Alerts

Set a private Fernet PUSH_ENCRYPTION_KEY and Expo server EXPO_ACCESS_TOKEN. Enable enhanced push security in the matching Expo project. Native builds need EXPO_PUBLIC_EAS_PROJECT_ID, an Android Firebase configuration for com.aquibmahmood.backsy, FCM v1 credentials and Apple APNs signing credentials in the build provider. Keep server secrets out of mobile builds. Rebuild both native clients. Verify grant, deny, disable, sign-out and disconnect with test accounts on each platform. Confirm a real ticket and receipt. A receipt does not guarantee the person saw the alert. Network retries may duplicate delivery. Expired tokens and invalid registrations are removed by the worker. No remote alerts on web in this phase.

## Health and response

Set OPS_METRICS_TOKEN to a unique random server secret of at least 32 bytes. Use HTTPS GET /ops/metrics with an Authorization Bearer header. Never put secrets in URLs. The endpoint returns 404 without authorization. Counters restart per process. Collect once a minute on an approved host. Investigate any expired leases, overdue push jobs, increasing retries, sustained scan backlog, or 5xx rate over 1% for five minutes. Compare /ready with /health, then check database connectivity, worker availability and provider status. Do not log message bodies, token values or OAuth query strings. Revoke compromised provider keys and disable affected delivery paths before recovery. Per-account expensive routes share a 20 request/minute in-memory limit per process. Use a shared limiter before horizontal scaling. External alert routing and uptime monitoring are not provisioned.

## Release 1605050

Run `backend/.venv/bin/python deploy/check-live.py` from the repository root for an on-demand production check. The script checks the real deployment with a private operator token, follows no redirects and returns a nonzero exit code on failure. Keep the token outside source control.

Firebase Spark project backsy-3e4a2 has Android and iOS registrations for com.aquibmahmood.backsy. Both app configuration files are local and ignored. Expo project aquib08s-team/backsy is linked in app.json. Only enable EXPO_PUBLIC_PUSH_ANDROID or EXPO_PUBLIC_PUSH_IOS after their respective providers are ready. Remote push provisioning is paused. The workspace offers account-wide robot roles, which exceed the approved project-only access. No Expo token or messaging service-account key has been provisioned.

## Android over-the-air releases

Beta 11 and later check the Backsy Expo production channel on cold start. The bundled app starts without waiting for the network. A compatible download takes effect on a subsequent cold start. The iPhone web app still uses Vercel.

For JavaScript and asset changes, run these commands from the repository root with mobile dependencies installed, the backend virtual environment available, mobile/.env.local configured with the Supabase public settings, and the Expo CLI signed into the Backsy team. Review the tests, commit the intended changes and ensure the matching APK tag is available before publishing.

```sh
backend/.venv/bin/python deploy/android-update.py
backend/.venv/bin/python deploy/android-update.py --publish "Describe the Android change"
```

The first command only builds and validates. The second publishes the checked Android bundle to production. A Git push alone does not publish. To revert a faulty update, republish a known-good compatible update through the Expo dashboard. Check the active update and runtime on an emulator before announcing a release.

For native changes (including Expo SDK, native modules, permissions or build configuration), increment the app version and Android versionCode, regenerate the native project and publish a newly signed APK. Tag the source commit v followed by the app version. The appVersion policy uses that version as the compatibility boundary. The script checks tracked build inputs as an extra precaution. Do not reuse an app version across incompatible builds.
