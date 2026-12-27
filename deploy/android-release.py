"""Sign an assembled Android beta and generate its checksum. Run from repo root."""
from pathlib import Path
import hashlib
import os
import subprocess

sdk = Path(os.environ["ANDROID_HOME"])
signing = Path(".local/android/signing")
tools = sdk / "build-tools/37.0.0"
artifacts = Path(".local/release")
artifacts.mkdir(exist_ok=True)
apk = artifacts / "Backsy-1.0.0-beta.11.apk"
source = Path("mobile/android/app/build/outputs/apk/release/app-release.apk")
subprocess.run([tools / "zipalign", "-c", "-P", "16", "4", source], check=True)
subprocess.run([tools / "apksigner", "sign", "--ks", signing / "backsy.p12",
                "--ks-key-alias", "backsy", "--ks-pass", "file:" + str(signing / "password"),
                "--out", apk, source], check=True)
subprocess.run([tools / "apksigner", "verify", "--verbose", "--print-certs", apk],check=True)
info = subprocess.check_output([tools / "aapt", "dump", "badging", apk],text=True)
if "package: name='com.aquibmahmood.backsy'" not in info or "application-debuggable" in info:
    raise SystemExit("Wrong package or debuggable build")
print(*[line for line in info.splitlines() if line.startswith(("package:", "sdkVersion:", "native-code:", "uses-permission:"))],sep="\n")
digest = hashlib.sha256(apk.read_bytes()).hexdigest()
apk.with_suffix(".apk.sha256").write_text(f"{digest}  {apk.name}\n")
print(digest)
