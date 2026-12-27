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
    for asset in ["app-install.js", "app-worker.js", "app.webmanifest"]:
        shutil.copyfile(Path("deploy")/asset, public/asset)
    shutil.copyfile("store/backsy-192.png", public/"backsy-192.png")
    install = """<link rel="manifest" href="/app.webmanifest"><meta name="theme-color" content="#fafbf6">
    <meta name="apple-mobile-web-app-title" content="Backsy"><script defer src="/app-install.js"></script>
    <style>dialog{color:#161712;background:#fafbf6;border:none;border-radius:28px;max-width:min(345px,74vw);padding:26px;font:16px/1.45 system-ui}dialog h1{font-size:26px;letter-spacing:-1px}dialog::backdrop{background:#16171280}dialog button{appearance:none;color:#161712;background:#b5fa66;font:inherit;font-weight:700;border:0;border-radius:30px;width:100%;padding:14px;cursor:pointer}</style>"""
    html = html.replace("</head>", install + "</head>")
    (public/"app.html").write_text(html.replace("<head>", '<head><meta name="robots" content="noindex"><meta name="apple-mobile-web-app-capable" content="yes"><link rel="apple-touch-icon" href="/icon.png">'))
path = site/"vercel.json"
settings = json.loads(path.read_text())
# Vercel excludes node_modules even under Expo's exported static assets.
fonts = public/"assets/node_modules/@expo-google-fonts"
if fonts.exists():
    shutil.copytree(fonts, public/"assets/backsy-fonts", dirs_exist_ok=True)
    route = {"source": "/assets/node_modules/@expo-google-fonts/:path*",
             "destination": "/assets/backsy-fonts/:path*"}
    if route not in settings.setdefault("rewrites", []):
        settings["rewrites"].append(route)

settings["headers"].append({"source":"/app","headers":[
    {"key":"Content-Security-Policy","value":f"default-src 'self'; script-src 'self'; connect-src 'self' {url} {api}; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"},
    {"key":"Cache-Control","value":"no-store"},
    {"key":"Referrer-Policy","value":"no-referrer"}]})
path.write_text(json.dumps(settings))
