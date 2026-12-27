// Keep account data, API responses and OAuth handoffs out of offline storage.
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.mode !== "navigate" || url.origin !== self.location.origin || url.pathname !== "/app") return;
  event.respondWith(fetch(event.request).catch(() => new Response(
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Backsy · Offline</title><body style="background:#fafbf6;color:#161712;font:18px system-ui;padding:12vh 8%"><strong>Backsy</strong><h1>You’re offline</h1><p>Reconnect to see your refunds.</p><a style="display:inline-block;padding:14px 24px;background:#b5fa66;color:inherit;border-radius:32px;text-decoration:none" href="/app">Try again</a></body></html>',
    {headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}}
  )));
});
