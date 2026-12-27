if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/app-worker.js", { scope: "/app" })
    .catch(() => console.warn("Backsy offline screen unavailable"));
}
if (new URLSearchParams(location.search).get("install") === "ios" &&
    !navigator.standalone && !matchMedia("(display-mode: standalone)").matches) {
  history.replaceState(history.state, "", "/app" + location.hash);
  const guide = document.createElement("dialog");
  guide.setAttribute("aria-labelledby", "install-title");
  guide.innerHTML = '<img src="/icon.png" width="52" height="52" alt=""><h1 id="install-title">Add Backsy to iPhone</h1><p>Open this page in Safari, then tap <b>Share</b>. You may find it under the More menu.</p><p>Choose <b>Add to Home Screen</b>. If you see <b>Open as Web App</b>, leave it on. Tap <b>Add</b>.</p><p>Open Backsy from your Home Screen and sign in. Internet access is required.</p><form method="dialog"><button>Continue in browser</button></form>';
  document.body.append(guide);
  if (guide.showModal) guide.showModal();
}
