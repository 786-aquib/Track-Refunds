// Only Supabase receives the recovery token. No storage, analytics or third-party scripts.
(async () => {
  const params = new URLSearchParams(location.hash.slice(1));
  history.replaceState(null, "", location.pathname);
  const get = id => document.getElementById(id);
  const form = get("form"), password = get("password"), confirm = get("confirm");
  const status = get("status"), error = get("error"), save = get("save");
  let token = params.get("access_token");
  function finish(title, message) {
    form.reset();
    form.hidden = true;
    token = "";
    error.textContent = "";
    get("title").textContent = title;
    status.textContent = message;
  }
  const invalid = () => finish("Link unavailable", "This link is invalid or expired. Open Backsy and select Forgot password to request a new one.");
  if (params.get("type") !== "recovery" || params.has("error") || !token) return invalid();
  const endpoint = "__AUTH_ORIGIN__/auth/v1/user";
  async function send(method, body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      return await fetch(endpoint, {
        method, signal:controller.signal, cache:"no-store", credentials:"omit", redirect:"error",
        headers:{apikey:"__PUBLIC_KEY__", Authorization:"Bearer "+token, "Content-Type":"application/json"},
        body:JSON.stringify(body),
      });
    } finally {clearTimeout(timer)}
  }
  window.addEventListener("pagehide",()=>finish("Link closed","Request a new link in Backsy if you still need to change your password."));
  get("show").onchange = e => {
    password.type = confirm.type = e.target.checked ? "text" : "password";
  };
  form.onsubmit = async e => {
    e.preventDefault();
    if (!token || save.disabled) return;
    if (password.value.length < 8) {error.textContent="Use at least eight characters.";return}
    if (password.value !== confirm.value) {error.textContent="The passwords don’t match.";return}
    save.disabled = true;
    save.textContent = "Updating…";
    error.textContent = "";
    try {
      const res = await send("PUT",{password:password.value});
      if(res.ok) return finish("Password updated","Return to Backsy and sign in with your new password.");
      if([401,403].includes(res.status)) return invalid();
      error.textContent = res.status === 429 ? "Please wait before trying again." :
        res.status >= 500 ? "Backsy couldn’t update your password. Try again shortly." :
        "Choose a different, stronger password and try again.";
    } catch {
      error.textContent="Connection interrupted. Check whether you can sign in with the new password before retrying.";
    } finally {
      save.disabled=false;
      save.textContent="Update password";
    }
  };
  async function check(){
    try {
      const res=await send("GET");
      if([401,403,400].includes(res.status)) return invalid();
      if(!res.ok) throw Error();
      if(!token) return;
      status.textContent="Use at least eight characters. Choose a password you haven’t used before.";
      form.hidden=false;
    }catch{
      status.textContent="Couldn’t check your link. Check your internet connection.";
      const retry=document.createElement("button");
      retry.textContent="Try again";
      retry.onclick=()=>{retry.remove();void check()};
      status.after(retry);
    }
  }
  await check();
})();
