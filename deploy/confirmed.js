// Supabase verifies the email before redirecting. Never create a browser session here.
(() => {
  const fragment = new URLSearchParams(location.hash.slice(1));
  const query = new URLSearchParams(location.search);
  history.replaceState(null, "", "/confirmed");
  const heading = document.getElementById("heading");
  const message = document.getElementById("message");
  const failed = [query, fragment].some(params =>
    ["error", "error_code", "error_description"].some(key => params.has(key))
  );
  if (failed) {
    heading.textContent = "Link unavailable";
    message.textContent = "This link may have expired or already been used. Try signing in if you confirmed your email earlier. Otherwise, open your most recent confirmation email.";
  } else if (fragment.get("type") === "signup" && fragment.get("access_token")) {
    heading.textContent = "Email confirmed";
    message.textContent = "You can now sign in. Return to the Backsy app on your phone or continue in this browser.";
  }
})();
