---
name: wff-workflow
description: Build, validate, sign, and evaluate memory usage for Wear OS Watch Face Format (WFF) XML watch faces in the WatchFaces monorepo using the headless CLI toolchain.
---
# Watch Face Format (WFF) Workflow

## Repository Conventions

- Each watch face lives in its own directory under `faces/<name>/`.
- Default target: **WFF v2–v4** (Wear OS 5–6). Android SDK API platforms `34`, `35`, and `36` are preinstalled under `$ANDROID_HOME/platforms/`, and `build-tools/36.0.0` is on `PATH`.
- Watch Face Format packages are **resource-only** (`android:hasCode="false"` in `AndroidManifest.xml`).
- Never commit signing keystores (`*.jks`, `*.keystore`) or built artifacts (`*.apk`, `*.aab`).

## Installed Tools

Configured by `scripts/setup-env.sh` (invoked via `.agents/environment.json`):

- `wff-validator` — Google WFF XML validator (supports format versions `1`–`5`)
- `wff-memory-footprint` — Wear OS memory footprint evaluator
- `bundletool` — Android App Bundle (`1.18.3`) CLI
- `aapt2`, `zipalign`, `apksigner` — Android SDK Build-Tools `36.0.0`
- `$WFF_TOOLS_DIR/xsd/<version>/` — WFF XSD schemas (`1` through `5`)
- `~/.android/debug.keystore` — Debug keystore (`androiddebugkey`, password `android`)

## CLI Build, Validate & Memory Check Pipeline

From a watch face directory `faces/<name>/` (containing `AndroidManifest.xml` and `res/raw/watchface.xml`):

```bash
# 1. Validate WFF XML against schema version (e.g., 4 for Wear OS 6, 2 for Wear OS 5)
wff-validator 4 res/raw/watchface.xml

# 2. Compile and link resources into an unsigned APK
mkdir -p build
aapt2 compile --dir res -o build/compiled.zip
aapt2 link \
  -I "$ANDROID_HOME/platforms/android-36/android.jar" \
  --manifest AndroidManifest.xml \
  -o build/base.apk \
  build/compiled.zip

# 3. Align and sign with the debug keystore
zipalign -f 4 build/base.apk build/aligned.apk
apksigner sign \
  --ks "$HOME/.android/debug.keystore" \
  --ks-pass pass:android \
  --out build/watchface.apk \
  build/aligned.apk

# 4. Evaluate memory footprint against Wear OS Play quality limits
wff-memory-footprint \
  --watch-face build/watchface.apk \
  --schema-version 4 \
  --ambient-limit-mb 10 \
  --active-limit-mb 100 \
  --estimate-optimization
```

To inspect JSON output instead of pass/fail gating, pass `--report` to `wff-memory-footprint`.

## Wear OS Quality Limits

- **Ambient mode**: 10 MB maximum memory usage
- **Interactive (active) mode**: 100 MB maximum memory usage
- Match `com.google.wear.watchface.format.version` in `AndroidManifest.xml` and `minSdkVersion` to the lowest WFF version supporting the features used:
  - WFF v1: API 33 (Wear OS 4)
  - WFF v2: API 34 (Wear OS 5)
  - WFF v3: API 35 (Wear OS 5.1)
  - WFF v4: API 36 (Wear OS 6)
