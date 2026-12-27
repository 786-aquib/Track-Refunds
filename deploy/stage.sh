#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
site=.local/site
mkdir -p "$site"/{api,app}
printf ".env*\n**/.env*\n**/__pycache__\n" > "$site/.vercelignore"
cp deploy/demo.py "$site/api/"
cp backend/app/{insights,auth,operations,db,ledger,evidence,recovery}.py "$site/app/"
touch "$site/app/__init__.py"
echo '{"cleanUrls":true,"framework":null,"outputDirectory":"public"}' > "$site/vercel.json"
backend/.venv/bin/python - <<'PY' > "$site/requirements.txt"
from importlib.metadata import version
for name in "fastapi langgraph langsmith sqlalchemy psycopg psycopg-binary pydantic-settings pyjwt cryptography httpx reportlab".split():
    print(name+"=="+version(name))
PY
cd mobile
export EXPO_NO_DOTENV=1 EXPO_PUBLIC_DEMO=true EXPO_PUBLIC_SUPABASE_URL=https://demo.invalid EXPO_PUBLIC_SUPABASE_KEY=demo-placeholder EXPO_PUBLIC_API_URL=https://demo.invalid EXPO_PUBLIC_RECOVERY_URL=https://demo.invalid
npx expo export --platform web --output-dir ../.local/site/public --max-workers 3 --clear
cd ..
mv "$site/public/index.html" "$site/public/demo.html"
cp deploy/gmail-return.{html,js} "$site/public/"
cp deploy/landing.html "$site/public/index.html"
backend/.venv/bin/python deploy/stage-reset.py
backend/.venv/bin/python deploy/stage-app.py
cp store/{home,icon,feature}.png mobile/assets/logo.png "$site/public/"
printf 'User-agent: *\nAllow: /\nSitemap: https://backsy-refunds.vercel.app/sitemap.xml\n' > "$site/public/robots.txt"
python3 deploy/policies.py
python3 - <<'PY'
from pathlib import Path
demo = Path(".local/site/public/demo.html")
demo.write_text(demo.read_text().replace("<head>", '<head><meta name="robots" content="noindex">'))
secrets = []
for file in (Path(".env"), Path("mobile/.env.local")):
    if file.exists():
        for line in file.read_text().splitlines():
            k,_,v=line.partition("=")
            v=v.strip().strip("'").strip('"')
            if len(v)>=12 and not k.startswith("#"):
                secrets.append((k,v.encode()))
for f in Path(".local/site").rglob("*"):
    if f.is_file() and ".vercel" not in f.parts:
        if f == Path(".local/site/.env.local"):
            continue  # CLI-generated OIDC file excluded via .vercelignore
        assert not f.name.startswith(".env")
        data=f.read_bytes()
        for key,value in secrets:
            if f == Path(".local/site/vercel.json") and key in ("SUPABASE_URL", "EXPO_PUBLIC_SUPABASE_URL") and value.startswith(b"https://") and value.endswith(b".supabase.co"):
                continue
            if f == Path(".local/site/public/reset.js") and (key in ("SUPABASE_URL", "EXPO_PUBLIC_SUPABASE_URL") or (key == "EXPO_PUBLIC_SUPABASE_KEY" and value.startswith(b"sb_publishable_"))):
                continue
            if f.parent == Path(".local/site/public/_expo/static/js/web") and f.name in Path(".local/site/public/app.html").read_text() and ((key in ("SUPABASE_URL", "EXPO_PUBLIC_SUPABASE_URL") and value == b"https://njfzzfxeexffarzidmem.supabase.co") or (key == "EXPO_PUBLIC_SUPABASE_KEY" and value.startswith(b"sb_publishable_"))):
                continue
            if value in data:
                raise SystemExit(f"Unexpected {key} in {f}")
print("Staging check passed")
PY
