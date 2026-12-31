# Backsy WhatsApp private pilot

This is a single-allowlisted-sender test using Meta Cloud API. It sends replies only to recent signed inbound messages. There is no bulk send, template campaign, automatic reminder or public enrollment.

## Configuration

1. Apply Alembic revision 012_whatsapp to Backsy’s isolated schema. Deploy the API and signed-in web app together. The existing profile deletion cascades to the chat link.
2. In the private API service environment set WHATSAPP_VERIFY_TOKEN to a fresh random verification token, WHATSAPP_LINK_KEY to a separate random key of at least 32 bytes, WHATSAPP_APP_SECRET to the Meta app secret, WHATSAPP_PHONE_ID to the API phone number ID, WHATSAPP_ACCESS_TOKEN to the test token, WHATSAPP_GRAPH_VERSION to the version shown by Meta including the v prefix, and WHATSAPP_TEST_SENDER to the allowlisted tester’s WhatsApp ID in international digits without +. Never put these values in Expo, a URL in documentation, or source control. Avoid logging raw callback URLs, headers and bodies.
3. In the Meta development app, use the free test number and an authorized recipient. Verify https://refundradar-api-utjy.onrender.com/api/v1/whatsapp/webhook with the verification token and subscribe to messages. Keep production numbers, billing and public release off.
4. Send PING from the tester, then Hi. The link opens https://backsy-refunds.vercel.app/app?whatsapp=1 in the browser. Sign in with Backsy or create and confirm an account. Return to that link if signup opened a different tab. Enter the same tester number, approve disclosure and send LINK followed by the one-time code to the original bot. Never use a code someone else generated. Verify the chat replies Connected. Use Set up or manage Gmail to grant Google access and enable monitoring if desired.
5. Use fictional data. Try Pending, Overdue, Received, Bank Amazon, Status Amazon, Draft Amazon, Sync, and a redacted refund screenshot. Review the preview before sending TRACK. STOP removes the link. It does not revoke Gmail access or erase refunds. Test unlinking from Privacy & data as well.

## Limits and rollback

The chat uses deterministic commands, local OCR and Backsy's existing saved ledger. Automatic Gmail reconciliation is still subject to its own checks. A message or screenshot never proves settlement. A manual TRACK creates a pending entry and does not guarantee automatic matching. The pilot does not send complaints or delete accounts in chat. Links expire after seven days. Reply delivery is best effort. Review service cold starts, queueing, sender identifiers, provider policies and user consent before broader release.

Remove the access token and disable the Meta subscription to stop replies. Leave the migration in place for authenticated unlinking. Rotate the link key to invalidate sender matching. Follow up with testers to remove old links before reenrollment.
