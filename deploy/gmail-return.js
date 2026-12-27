const match = /^#([a-f0-9]{32})\.([0-9]{8})$/.exec(location.hash);
history.replaceState(null, "", location.pathname);
if (match) {
  const [, flow, pin] = match;
  const message = document.getElementById("message");
  const code = document.getElementById("pin");
  message.textContent = "Return to your original Backsy tab. If needed, enter this code there within ten minutes. Never share it.";
  code.textContent = pin;
  code.hidden = false;
  if ("BroadcastChannel" in window) {
    const channel = new BroadcastChannel("backsy-" + flow);
    channel.onmessage = ({data}) => {
      if (data !== "paired") return;
      channel.close();
      code.remove();
      message.textContent = "Gmail connected. You can close this tab.";
      window.close();
    };
    channel.postMessage(pin);
    setTimeout(() => channel.close(), 600000);
  }
}
