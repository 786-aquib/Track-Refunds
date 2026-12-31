"""Generate public, script-free pages for Backsy."""
from pathlib import Path
from urllib.parse import urlencode

EMAIL = "aquibmahmood106@gmail.com"
SUPPORT = f'<a href="mailto:{EMAIL}">{EMAIL}</a>'
DELETE = "mailto:" + EMAIL + "?" + urlencode({"subject":"Backsy account deletion request","body":"Please delete my Backsy account and associated data. I am writing from my registered email address."}).replace("+","%20").replace("&","&amp;")
GOOGLE = '<a href="https://myaccount.google.com/connections">Google Account connections</a>'
NAV = '<a href="/privacy">Privacy policy</a><a href="/terms">Terms of service</a><a href="/delete-account">Delete account</a>'
PAGES = {
"privacy": ("Privacy policy", "Gmail is optional. You choose when to connect, scan, pause or disconnect.", f"""
<h2>Who runs Backsy</h2>
<p>Aquib Mahmood operates Backsy, a personal refund tracker. This policy covers the Android and iOS app, website and hosted service. Contact {SUPPORT} privately for help, corrections or deletion.</p>
<h2>What you share</h2>
<p>Supabase manages your login email, password authentication and session. Backsy stores your profile and the information you save, including merchants, dates, amounts, order and bank references, credits, refund history and matching data. These records let us show balances, match credits and prepare follow-ups.</p>
<p>We process submitted text, screenshots, PDFs and optional PDF passwords on the server to read refund details. The app reads CSV files on your device and may send individual entries to match credits. Backsy does not keep uploaded files or PDF passwords in the ledger. Your device may retain temporary file copies. Remove sensitive details before uploading.</p>
<h2 id="gmail">When you connect Gmail</h2>
<p>In Profile → Gmail discovery, you can grant read-only Gmail access. Older connections may display our earlier name, RefundRadar. This permission covers your mailbox. Backsy uses it to identify your connected address and search recent messages for refund notices and possible bank credits. We need message contents because amounts, order references and deadlines often appear only in the body. We cannot send, edit or delete your mail with this permission.</p>
<p>After you authorize Gmail, supported versions of Backsy pair automatically and start a scan. Each scan checks up to 100 new matching messages from the past 30 days. If you turn on monitoring, our server can repeat scans about every 15 minutes while running, even when you sign out. An order-history lookup searches for that order reference. By default, you review suggestions before saving. If you enable automatic updates, Backsy can create refund records and apply matching credits from supported new emails after you opt in. This affects your tracker only. Check your bank before relying on a match. A refund notice alone does not prove payment.</p>
<p>Our hosted server reads matching email content in memory. Backsy does not save email bodies or send automatically retrieved mail to Gemini. We encrypt the linked address, refresh token and review data, including checked message IDs, dates, sender domains, merchants, amounts, references and status. The server can decrypt these fields to perform the features you request. This is not end-to-end encryption.</p>
<h2>Optional WhatsApp pilot</h2>
<p>When you link your own number, you authorize Backsy to respond to your requests through Meta with refund amounts, merchant names, due dates and bank match status, including information derived from connected Gmail. Anyone with access to the chat can see these replies, request a scan and add pending refunds. Only send redacted messages and screenshots. The pilot processes these in memory using local extraction. It does not send them to a generative AI service. A forwarded message cannot verify a bank credit.</p>
<p>We keep the configured test number in private settings. The database stores keyed hashes for linking and duplicate detection. Codes expire in 10 minutes, links in 7 days and duplicate markers in one day. Expired rows are cleared on subsequent use. Send STOP or use Privacy &amp; data to disconnect. Disconnecting leaves saved refunds and Gmail settings intact. Deleting your Backsy account removes its link. Your WhatsApp history and Meta’s own retention are separate.</p>
<h2>How long information stays</h2>
<ul>
<li>Pairing challenges expire after 10 minutes. Expired challenges are cleaned up when the worker runs.</li>
<li>Suggestions and checked message IDs cover a rolling 30 days. Expired suggestions disappear from review. The server checks encrypted reports at startup and approximately hourly while running. Sleeping servers, busy records or outages may delay physical removal.</li>
<li>Clear Gmail review data turns off automatic updates, removes the review list and checked IDs and pauses monitoring. You stay connected. Another scan can rediscover the same messages.</li>
<li>Disconnect Gmail stops monitoring and removes Backsy’s stored connection credentials, pairing data and suggestions. You can also revoke the Google grant under {GOOGLE}. Signing out or uninstalling alone does not disconnect Gmail.</li>
<li>Automatic updates and their activity history (merchant, date, reference, amount, balance and undo status), confirmed refunds, linked credits, profile information and saved history stay until removed or your account is deleted. Clearing Gmail review data does not remove confirmed entries.</li>
<li>Optional Gmail activity alerts use an encrypted device delivery token and a token fingerprint. Expo and Apple or Google process delivery identifiers and a generic alert without the merchant, amount or email content. The token expires after 30 days unless renewed when you use the app. We remove expired registrations and jobs older than 24 hours when the worker runs. Disable Gmail alerts on this device or disconnect Gmail for all devices. Signing out attempts to unregister this device, but an offline sign-out or a notification already in transit can still result in an alert.</li>
<li>A secure device preview contains account-bound totals, a count and a timestamp. Backsy ignores it after 24 hours. Sign out or turn off the preview under Profile → Privacy &amp; data to clear it. Local reminders can display refund details on a lock screen.</li>
</ul>
<h2>AI and sharing</h2>
<p>The standard reader uses server-side text recognition. If you explicitly choose Gemini, Google receives the text or image you submit. Gemini chat shares questions, recent question history and tool status. Use fictional examples with these optional features. Never paste private Gmail content, passwords, one-time codes or bank details into AI tools. Google may process free-tier submissions under its <a href="https://ai.google.dev/gemini-api/terms">Gemini API terms</a>. Falling back to the standard reader cannot undo an earlier submission.</p>
<p>Render runs the API, Supabase provides authentication and database storage, and Vercel hosts the site. These services may process technical information such as IP addresses, request times and error logs, including outside your country. We use HTTPS and account checks. Optional diagnostic tracing uses counts, timing and feature status. GitHub hosts Android downloads and public feedback. Never post private information in issues.</p>
<p>Backsy does not sell Gmail data, use it for advertising, or use it to train general AI models. We limit access and transfers to providing and securing the features you choose, complying with law or other uses permitted under Google’s policy. We do not routinely read your messages. Human review of restricted data is limited to cases permitted by Google, such as specific consent, security investigations or legal obligations.</p>
<p>Backsy’s use and transfer of information received from Google APIs adheres to the <a href="https://developers.google.com/terms/api-services-user-data-policy">Google API Services User Data Policy</a>, including the Limited Use requirements.</p>
<h2>Your choices</h2>
<p>Use Backsy manually without Gmail. You can withdraw access, request a copy or correction of your information, or <a href="/delete-account">request account deletion</a>. Provider backups and security logs can remain until their retention periods expire. We may keep information required by law. Contact {SUPPORT} with privacy questions or concerns. We will update this page when practices change.</p>"""),
"terms": ("Terms of service", "Backsy helps you track refunds. It does not handle your money.", f"""
<h2>Using the beta</h2>
<p>These terms apply to Backsy, offered by Aquib Mahmood. By creating an account or using the service, you agree to these terms. Only use Backsy if you can agree to them and are authorized to use the accounts and information you provide. Review the <a href="/privacy">privacy policy</a> before uploading anything.</p>
<h2>What Backsy does</h2>
<p>You can track expected and received amounts, review possible matches and draft follow-ups. Backsy is not a bank, payment processor or merchant representative. It cannot issue a refund, transfer money or guarantee a deadline. Check your bank statement and merchant records before acting. You choose whether to send any draft.</p>
<h2>Your responsibilities</h2>
<p>Protect your login and pairing codes. Only link your own mailbox. Do not misuse third-party data, interfere with the service or try to access another account. You retain your content and permit us to process it for the features you select. Respect other people’s rights when sharing or exporting records.</p>
<h2>Availability and accuracy</h2>
<p>This beta is free. There is no automatic subscription. Servers can sleep, scans may be delayed, and OCR, AI or matching results can be wrong. Keep your original receipts and statements. We may change or suspend features for maintenance, security or misuse. These terms do not limit rights that applicable law protects.</p>
<h2>Leaving Backsy</h2>
<p>You may stop using Backsy, disconnect Gmail or <a href="/delete-account">request account deletion</a>. We publish changes here. For support or questions, contact {SUPPORT}.</p>"""),
"delete-account": ("Delete account", "Request permanent removal of your Backsy login and saved data.", f"""
<h2>1. Stop scans now</h2>
<p>In Profile → Gmail discovery, choose Disconnect Gmail. Remove Backsy or RefundRadar in {GOOGLE} to revoke access at Google. You can do this even if you cannot open Backsy.</p>
<h2>2. Send a private request</h2>
<p>Write from the email you registered with. The button opens a draft. Review and send it yourself. Opening this page does not delete anything.</p>
<p><a class="action" href="{DELETE}">Open deletion request</a></p>
<p>No mail app? Write to {SUPPORT} with the subject “Backsy account deletion request”. If you lost access to your address, ask for help verifying ownership. Never send passwords, codes, bank details or screenshots.</p>
<h2>3. Confirm ownership</h2>
<p>Aquib Mahmood will verify ownership before removal and confirm the outcome by email. Requests are handled manually. Deletion is permanent once processed. It covers the login, profile, accounts, transactions, refunds, credit links, matching vectors, Gmail connection and review data.</p>
<p>Deletion does not affect your original Gmail messages, bank account or files you exported. Sign out on your devices to clear saved previews. Provider backups and security logs may remain until they expire, and records required by law may be retained.</p>
<h2>Keep your account instead</h2>
<p>Choose Clear Gmail review data to erase suggestions and pause monitoring without losing your saved refunds. To request removal of specific saved records, contact us privately.</p>""")
}

def build(destination):
    for slug, (title, intro, body) in PAGES.items():
        page = f"""<!doctype html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Backsy</title><meta name="description" content="{intro}"><meta name="referrer" content="no-referrer">
<link rel="canonical" href="https://backsy-refunds.vercel.app/{slug}"><link rel="stylesheet" href="/policies.css"></head>
<body><header><a href="/"><img width="45" height="39" src="/logo.png" alt="">Backsy</a><a href="/">Home ↗</a></header>
<main><div class="hero"><h1>{title}</h1><p>{intro}</p></div>
<p class="date">Backsy beta · Updated 26 December 2026</p>{body}</main>
<footer><nav>{NAV}</nav><p>Aquib Mahmood · {SUPPORT}</p></footer></body></html>"""
        (destination / (slug+".html")).write_text(page)
    (destination/"policies.css").write_text(Path("deploy/policies.css").read_text())
    urls = [""]+list(PAGES)
    (destination/"sitemap.xml").write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>https://backsy-refunds.vercel.app/{path}</loc></url>' for path in urls)+'</urlset>')

if __name__ == "__main__":
    build(Path(".local/site/public"))
