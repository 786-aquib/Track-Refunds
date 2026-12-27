"""Build an Android-only Backsy update. Explicit --publish sends the checked bundle."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from dotenv import dotenv_values

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--publish", metavar="MESSAGE", help="Release to Android production")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
os.chdir(root / "mobile")
config = json.loads(Path("app.json").read_text())["expo"]
project = "26045e97-f878-417f-9a81-5bfa8df645b8"
if (config["owner"] != "aquib08s-team" or config["slug"] != "backsy"
        or config["extra"]["eas"]["projectId"] != project
        or config["runtimeVersion"] != {"policy": "appVersion"}
        or config["updates"]["url"] != "https://u.expo.dev/" + project
        or config["updates"]["requestHeaders"].get("expo-channel-name") != "production"):
    raise SystemExit("Unexpected project, runtime policy or channel")
if args.publish:
    if subprocess.check_output(["git", "status", "--porcelain", "--", "."]):
        raise SystemExit("Commit mobile changes before publishing")
    # Compare native inputs with the matching APK release tag.
    subprocess.run(["git", "diff", "--exit-code", "--stat", "v" + config["version"], "HEAD", "--",
                    "app.json", "app.config.js", "package.json", "package-lock.json",
                    "plugins", "modules", "metro.config.js", "babel.config.js"], check=True)

public = dotenv_values(".env.local")
url = "https://njfzzfxeexffarzidmem.supabase.co"
api = "https://refundradar-api-utjy.onrender.com/api/v1"
key = public.get("EXPO_PUBLIC_SUPABASE_KEY") or ""
if public.get("EXPO_PUBLIC_SUPABASE_URL", "").rstrip("/") != url or not key.startswith("sb_publishable_"):
    raise SystemExit("Expected the Backsy project and Supabase publishable key")
env = {k:v for k,v in os.environ.items() if not k.startswith("EXPO_PUBLIC_")}
env.update(NODE_ENV="production", EXPO_NO_DOTENV="1", EXPO_PUBLIC_DEMO="false",
           EXPO_PUBLIC_API_URL=api, EXPO_PUBLIC_SUPABASE_URL=url,
           EXPO_PUBLIC_SUPABASE_KEY=key, EXPO_PUBLIC_RECOVERY_URL="https://backsy-refunds.vercel.app/reset")
out = Path("dist/backsy-android")
subprocess.run(["npx", "--offline", "expo", "export", "--platform", "android",
                "--output-dir", str(out), "--max-workers", "3"], env=env, check=True)
info = json.loads((out / "metadata.json").read_text())["fileMetadata"]
bundle = (out / info["android"]["bundle"]).read_bytes()
if set(info) != {"android"} or b"demo.invalid" in bundle or not all(v.encode() in bundle for v in (url, key, api)):
    raise SystemExit("Unexpected bundle or production endpoints")
print("Checked Android runtime", config["version"], flush=True)
if args.publish:
    subprocess.run(["npx", "--yes", "eas-cli@28.5.0", "update", "--channel", "production",
                    "--platform", "android", "--environment", "production", "--message", args.publish,
                    "--skip-bundler", "--input-dir", str(out), "--non-interactive"], env=env, check=True)
