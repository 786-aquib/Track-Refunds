# Backsy Gmail verification preparation

The external audience is in production. Google flagged homepage ownership during the branding check. Search Console confirmed ownership on 27 December 2026. Allow 24 hours before retrying. Gmail restricted-scope verification and the assessment remain pending.

## Application details

- Project ID `backsy-production` · External · In production. Use the dedicated production web OAuth client and the support mailbox already configured in Google Auth Platform. Verify the project ID, client ID and contact in the console before submitting.
- Signed-in experience [Backsy](https://backsy-refunds.vercel.app/app). Use a separate reviewer account with fictional data. Supply credentials privately only through the requested Google review channel.

- App name — Backsy. Use the orange shooting star icon. Check the consent preview against the homepage before recording.
- Website operator and privacy contact — Aquib Mahmood, aquibmahmood106@gmail.com
- [Homepage](https://backsy-refunds.vercel.app/) · [Privacy](https://backsy-refunds.vercel.app/privacy) · [Terms](https://backsy-refunds.vercel.app/terms) · [Deletion requests](https://backsy-refunds.vercel.app/delete-account)
- Web client callback — `https://refundradar-api-utjy.onrender.com/api/v1/gmail/callback`
- Requested Gmail scope — `https://www.googleapis.com/auth/gmail.readonly`. Login to Backsy is separate. The app does not request compose, modify or full mail permissions.

## Scope justification for the reviewer

Backsy helps the signed-in mailbox owner track refunds and match possible bank credits. After a user connects and pairs an account, they can search the last 30 days of refund and credit messages, request history for a specific order, and optionally enable background monitoring. The app uses Gmail profile access to show the connected address, searches messages by date and relevant terms, then reads matches to extract amounts, dates, merchant names, status and order or bank references. Metadata alone omits the body text required for those fields and does not support this search flow. Backsy presents suggestions for review. Users can confirm individual suggestions or opt in to automatic tracking of eligible new refunds and matching credits. They can inspect and undo automatic entries. The service cannot send, edit or delete mail through this scope.

## Data flow and review controls

1. Backsy authenticates with Supabase. A separate Google authorization flow uses state, a browser cookie, PKCE and a single-use pairing code returned to the app automatically, with manual entry as a fallback. The authorization window is ten minutes. No token belongs in a screenshot or recording.
2. The hosted API uses encrypted refresh credentials and performs read-only searches. Server-side rules process message content in memory. The automatic reader does not forward mail to Gemini. Optional manual AI uploads and chat are separate user actions. Keep reviewer materials synthetic.
3. Encrypted review data contains seen message IDs, timestamps, sender domains and parsed suggestions. The 30-day window is enforced on read. Cleanup runs at startup and approximately hourly while active. Monitoring is off by default. Paused or sleeping services can delay physical cleanup.
4. Clear and pause removes the report including message IDs. Disconnect removes the stored link, review and pending pairing record. Revoking the Google grant is a separate action in Google Account connections. Saved ledger entries persist until removed. Account deletion currently uses private support requests and ownership verification.
5. Restrict deployment access, audit provider log retention, keep access logs free of OAuth query parameters and rotate secrets under controlled procedures. Document the service providers, data locations, retention, incident response and access review evidence for the assessor.

## Recording outline

Use a dedicated test mailbox containing fictional refund notices. Never record a real inbox, passwords, pairing codes, financial identifiers, tokens or private notifications.

- Show the homepage, privacy and terms links and the signed-in app. Explain how manual entry works without granting Gmail access.
- Visit Profile → Gmail discovery. Show the disclosure, optional access and the Google consent screen with the requested permission. Show the correct production project and branding as required by the reviewer. Demonstrate cancellation and a successful connection, concealing sensitive values.
- Show a manual scan, a refund preview, a suggested credit, review and confirmation, and a user-requested order lookup. Explain why body access is required.
- Show monitoring off by default, opt in, pause, clear suggestions, and disconnect. Show Google Account connections and the deletion request page. Verify no saved refunds disappeared after disconnect.
- Record in English or include English captions. Prepare an unlisted YouTube video showing the full English consent screen, app name and actual OAuth client ID in the authorization request. Keep secrets, callback codes and state hidden. Provide the video URL and review credentials through Google's designated channels only. Never commit links containing secrets or credentials.

## Before submission

- Confirm the use case qualifies under [Google Workspace API policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy) and the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy). Obtain policy review of the published disclosures.
- Verify ownership of all required application domains in Search Console for the submitting owner. Check whether hosted subdomains qualify. If necessary, select a controlled domain and update the OAuth client, site links, API, and reset allowlist together after authorization. Do not assume a URL-prefix property covers another domain.
- Separate production from testing where required. Avoid unrelated clients, localhost redirects or unneeded scopes in the submitted project. Do not change a shared project without confirming impact.
- Complete Branding, Audience, Data Access and Verification Center. Check the current [restricted-scope process](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification) and [Gmail scope classification](https://developers.google.com/workspace/gmail/api/auth/scopes). Hosted processing of restricted Gmail data requires a security assessment for public use unless an exception applies. Obtain a quote and explicit budget approval first.
- Retry branding after the ownership propagation window. Submit the restricted scope only after branding is approved. Publishing the consent screen alone does not confer verified access. Keep reconnect available for expired grants.

## Recording script and outstanding evidence

1. “Backsy tracks refunds. I can add one manually without connecting Google.” Show the public homepage and open privacy and terms from it.
2. “Gmail access is optional. I can cancel. If I continue, Backsy uses read-only access to find refund notices and matching credits.” Record cancellation, then authorization and automatic return on the actual release candidate.
3. “The amount and reference are inside the message.” Use a fictional order, demonstrate the 30-day scan, preview, order lookup and a matching credit. Show tracking, then enable automatic updates, show a second synthetic match and undo it.
4. “Monitoring runs on our server while enabled. Alerts are optional and contain no email text.” Show pause, clear, disconnect, Google revocation and deletion instructions. Record only features enabled in the submitted build.
5. Pending evidence — verified ownership of required hosts, accessible release matching these disclosures, approval of branding, unlisted recording URL, private reviewer access, confirmation of permitted use and the assessor's required validation or Google's written exception. Never put credentials or real mail in this file. No assurance of a free assessment.
