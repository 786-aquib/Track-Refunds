<div align="center">
  <a href="https://backsy-refunds.vercel.app/"><img src="store/backsy-192.png" width="84" alt="Backsy shooting star"></a>
  <h1>Backsy</h1>
  <p><strong>Track a refund from the first email to the last rupee.</strong></p>
  <p>
    <a href="https://backsy-refunds.vercel.app/"><strong>Website</strong></a> ·
    <a href="https://backsy-refunds.vercel.app/demo"><strong>Try the demo</strong></a> ·
    <a href="https://backsy-refunds.vercel.app/app"><strong>Open the app</strong></a>
  </p>
  <p>
    <a href="https://github.com/786-aquib/Track-Refunds/releases/download/v1.0.0-beta.11/Backsy-1.0.0-beta.11.apk">Download Android APK ↓</a> &nbsp; · &nbsp;
    <a href="https://backsy-refunds.vercel.app/app?install=ios">Install on iPhone ↗</a>
  </p>
</div>

A merchant says your ₹1,850 refund is on its way. Your bank shows a credit of ₹1,100. **Where’s the other ₹750?** Backsy keeps the balance open, shows when it’s due and helps you follow up.

<p align="center">
  <a href="https://backsy-refunds.vercel.app/demo"><img src="docs/images/home.png" width="31%" alt="Dashboard with seven open refunds and two overdue"></a>
  &nbsp;
  <a href="docs/images/partial.png"><img src="docs/images/partial.png" width="31%" alt="IRCTC timeline with ₹1,100 received and ₹750 outstanding"></a>
  &nbsp;
  <a href="docs/images/insights.png"><img src="docs/images/insights.png" width="31%" alt="Insights with six months of activity and the Ask Backsy assistant"></a>
</p>

**Try it without signing in.** Open the [interactive demo](https://backsy-refunds.vercel.app/demo), choose **IRCTC** under **Recent refunds** and change **Total received so far** from `1100` to `1850`. Tap **Save confirmation** to see the status change to **Received**. Reload to reset the fictional data. Insights uses a separate sample.

## What Backsy does

| When you need to… | Backsy helps you… |
| --- | --- |
| Track a return | Paste a message, upload a screenshot or enter a refund manually. Review the extracted amount, reference and dates before saving. |
| Find a missing credit | Import a CSV or PDF bank statement and review suggested matches, including credits that arrive in parts. |
| Stay on top of Gmail | Connect a mailbox with read-only access, scan the past 30 days and optionally enable monitoring. Automatic updates are a separate opt-in with an activity log and undo. |
| Decide who to contact | Ask **“Which refunds need a follow-up?”** to see overdue balances and prepare a recovery plan. |
| Spot slow merchants | Compare refund timelines, typical arrival ranges and monthly totals in Insights. |

> **Beta access** · Android users can [verify the APK checksum](https://github.com/786-aquib/Track-Refunds/releases/tag/v1.0.0-beta.11). On iPhone, open the [web app in Safari](https://backsy-refunds.vercel.app/app?install=ios) and choose **Share → Add to Home Screen**. The app needs an internet connection. Google verification is pending, so Gmail access may be limited. You can track refunds without Gmail.

## How matching works

```mermaid
flowchart LR
    A[Refund notice] --> B[Extract details]
    B --> C[Open refund]
    D[Statement credits] --> E[Rank possible matches]
    C --> E
    E --> F[Review credit]
    F --> G{Balance left?}
    G -->|Yes| H[Keep tracking]
    G -->|No| I[Received]
```

The diagram shows the manual review path. A merchant’s refund notice starts tracking. A confirmed credit reduces the balance. If you opt into Gmail automation, eligible matches can also update the ledger automatically.

- **Mobile and web** · React Native, Expo and TypeScript share the interface across Android, iPhone and the web.
- **Reconciliation** · FastAPI and PostgreSQL store the ledger. pgvector helps match merchant names when a bank uses a different description. [Matching guide](docs/development.md#pdf-reconciliation-and-pgvector)
- **Ask Backsy** · LangGraph coordinates read-only tools. Gemini can select tools and explain results. Python calculates the amounts from the signed-in user’s records. [Agent implementation](backend/app/agent.py)

## For developers

[Run locally](docs/development.md) · [Mobile setup](docs/development.md#mobile-and-web-app) · [Gmail automation](docs/development.md#optional-gmail-automation) · [Deployment and monitoring](deploy/operations.md)

## Privacy and feedback

Use fictional data when testing. The automatic Gmail reader processes matching messages in memory and does not send them to Gemini. Optional AI uploads and chat share the content you submit with Google.

[Privacy policy](https://backsy-refunds.vercel.app/privacy) · [Terms](https://backsy-refunds.vercel.app/terms) · [Request account deletion](https://backsy-refunds.vercel.app/delete-account)

[Report an issue](https://github.com/786-aquib/Track-Refunds/issues) on GitHub. Reports are public. Leave out bank details, transaction IDs, personal emails and screenshots of real refunds.
