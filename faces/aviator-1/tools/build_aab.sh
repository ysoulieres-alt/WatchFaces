#!/usr/bin/env bash
set -euo pipefail

# Build, optionally sign, validate, and memory-check a Google Play release AAB
# for Aviator 1 (Watch Face Format v2, Wear OS 5 & 6).
#
# Signing credentials are read from environment variables or, if present,
# ~/.android/aviator1-upload.env (never committed to git):
#   UPLOAD_KEYSTORE, UPLOAD_KEY_ALIAS, UPLOAD_STORE_PASS, UPLOAD_KEY_PASS

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ANDROID_SDK_DIR="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/opt/android-sdk}}"
ANDROID_JAR="$ANDROID_SDK_DIR/platforms/android-36/android.jar"
BUILD_DIR="$ROOT/build"
AAB_OUT="$BUILD_DIR/aviator-1-release.aab"
KEY_ENV="${KEY_ENV:-$HOME/.android/aviator1-upload.env}"

if [[ -f "$KEY_ENV" ]]; then
  # shellcheck source=/dev/null
  source "$KEY_ENV"
fi

mkdir -p "$BUILD_DIR"
rm -f "$BUILD_DIR/compiled.zip" "$BUILD_DIR/proto.apk" "$BUILD_DIR/base.zip" "$AAB_OUT"

echo "[1/5] Validating WFF v2 XML..."
wff-validator 2 res/raw/watchface.xml

echo "[2/5] Compiling and linking proto-format resources..."
aapt2 compile --dir res -o "$BUILD_DIR/compiled.zip"
aapt2 link \
  --proto-format \
  -I "$ANDROID_JAR" \
  --manifest AndroidManifest.xml \
  -o "$BUILD_DIR/proto.apk" \
  "$BUILD_DIR/compiled.zip"

echo "[3/5] Packaging base module zip for bundletool..."
python3 - "$BUILD_DIR/proto.apk" "$BUILD_DIR/base.zip" <<'PY'
import sys, zipfile

src_apk, dst_zip = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(src_apk, "r") as zin, zipfile.ZipFile(dst_zip, "w", compression=zipfile.ZIP_DEFLATED) as zout:
    for info in zin.infolist():
        name = info.filename
        data = zin.read(name)
        if name == "AndroidManifest.xml":
            out_name = "manifest/AndroidManifest.xml"
        elif name == "resources.pb" or name.startswith("res/") or name.startswith("assets/"):
            out_name = name
        else:
            continue
        zinfo = zipfile.ZipInfo(out_name, date_time=(1980, 1, 1, 0, 0, 0))
        zinfo.compress_type = zipfile.ZIP_STORED if out_name.endswith(".png") else zipfile.ZIP_DEFLATED
        zout.writestr(zinfo, data)
PY

echo "[4/5] Building Android App Bundle (.aab)..."
bundletool build-bundle \
  --modules="$BUILD_DIR/base.zip" \
  --output="$AAB_OUT"

if [[ -n "${UPLOAD_KEYSTORE:-}" && -f "${UPLOAD_KEYSTORE:-}" ]]; then
  echo "[sign] Signing AAB with upload keystore: $UPLOAD_KEYSTORE"
  jarsigner \
    -sigalg SHA256withRSA \
    -digestalg SHA-256 \
    -keystore "$UPLOAD_KEYSTORE" \
    -storepass "$UPLOAD_STORE_PASS" \
    -keypass "$UPLOAD_KEY_PASS" \
    "$AAB_OUT" \
    "$UPLOAD_KEY_ALIAS"
  jarsigner -verify "$AAB_OUT" | tail -n 3
else
  echo "[warn] No UPLOAD_KEYSTORE configured; leaving AAB unsigned."
fi

echo "[5/5] Validating AAB structure and memory footprint..."
bundletool validate --bundle="$AAB_OUT"
wff-memory-footprint \
  --watch-face "$AAB_OUT" \
  --schema-version 2 \
  --ambient-limit-mb 10 \
  --active-limit-mb 100 \
  --estimate-optimization
wff-memory-footprint \
  --watch-face "$AAB_OUT" \
  --schema-version 2 \
  --estimate-optimization \
  --report

ls -lh "$AAB_OUT"
echo "[done] Built: $AAB_OUT"
