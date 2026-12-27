"""Build the live account UI separately from the anonymous sample demo."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from dotenv import dotenv_values

site = Path(".local/site")
public = site / "public"
config = dotenv_values("mobile/.env.local")
url = config["EXPO_PUBLIC_SUPABASE_URL"].rstrip("/")
key = config["EXPO_PUBLIC_SUPABASE_KEY"]
if url != "https://njfzzfxeexffarzidmem.supabase.co" or not re.fullmatch(r"sb_publishable_[\w-]+", key):
    raise ValueError("Expected Backsy Supabase project and publishable key")
api = "https://refundradar-api-utjy.onrender.com"
env = {k:v for k,v in os.environ.items() if not k.startswith("EXPO_PUBLIC_")}
env.update(EXPO_NO_DOTENV="1", EXPO_PUBLIC_DEMO="false",
           EXPO_PUBLIC_SUPABASE_URL=url, EXPO_PUBLIC_SUPABASE_KEY=key,
           EXPO_PUBLIC_API_URL=api + "/api/v1",
           EXPO_PUBLIC_RECOVERY_URL="https://backsy-refunds.vercel.app/reset")
with tempfile.TemporaryDirectory(dir=Path(".local").resolve()) as folder:
    subprocess.run(["npx","--offline","expo","export","--platform","web","--output-dir",
                    folder,"--max-workers","3","--clear"],cwd="mobile",env=env,check=True)
    root = Path(folder)
    html = (root/"index.html").read_text()
    script = re.search(r'<script src="/(_expo/static/js/web/[^"]+\.js)"',html)[1]
    bundle = (root/script).read_text()
    if key not in bundle or api not in bundle or "demo.invalid" in bundle:
        raise ValueError("Invalid production app settings")
    if script in (public/"demo.html").read_text():
        raise ValueError("Demo and live exports collided")
    for directory in ["_expo","assets"]:
        shutil.copytree(root/directory, public/directory, dirs_exist_ok=True)
    (public/"app.html").write_text(html.replace("<head>", '<head><meta name="robots" content="noindex"><meta name="apple-mobile-web-app-capable" content="yes"><link rel="apple-touch-icon" href="/icon.png">'))
path = site/"vercel.json"
settings = json.loads(path.read_text())
settings["headers"].append({"source":"/app","headers":[
    {"key":"Content-Security-Policy","value":f"default-src 'self'; script-src 'self'; connect-src 'self' {url} {api}; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"},
    {"key":"Cache-Control","value":"no-store"},
    {"key":"Referrer-Policy","value":"no-referrer"}]})
path.write_text(json.dumps(settings))
