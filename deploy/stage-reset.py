"""Deploy only the publishable Supabase client settings, scoped to the reset page."""
import json
import re
from pathlib import Path
from dotenv import dotenv_values

site = Path(".local/site")
env = dotenv_values("mobile/.env.local")
origin = env["EXPO_PUBLIC_SUPABASE_URL"].rstrip("/")
key = env["EXPO_PUBLIC_SUPABASE_KEY"]
if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co",origin) or not re.fullmatch(r"sb_publishable_[\w-]+",key):
    raise ValueError("Reset requires a hosted Supabase URL and publishable key")
for file in ["reset.html","reset.js","confirmed.html","confirmed.js"]:
    text = (Path("deploy")/file).read_text()
    (site/"public"/file).write_text(text.replace("__AUTH_ORIGIN__",origin).replace("__PUBLIC_KEY__",key))
headers = {
    "Content-Security-Policy":f"default-src 'none'; script-src 'self'; connect-src {origin}; img-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "Referrer-Policy":"no-referrer",
    "Cache-Control":"no-store",
    "X-Content-Type-Options":"nosniff",
}
config=site/"vercel.json"
data=json.loads(config.read_text())
data["headers"]=[{"source":"/reset","headers":[{"key":k,"value":v} for k,v in headers.items()]}]
confirmation = dict(headers)
confirmation["Content-Security-Policy"] = "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
data["headers"].append({"source":"/confirmed","headers":[{"key":k,"value":v} for k,v in confirmation.items()]})
config.write_text(json.dumps(data))
