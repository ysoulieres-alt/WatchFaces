# WatchFaces Hub (Companion App)

Multi-module Android companion app (`com.ysoulieres.watchfaceshub`) that lets you browse every watch face in this monorepo on your phone and **1-tap push** it directly to a **Wear OS 6+** watch using Google's official **Watch Face Push** API (`androidx.wear.watchfacepush:watchfacepush:1.0.0`).

## Modules

- **`:phone`** (`minSdk 26`, `targetSdk 36`, Jetpack Compose Material 3)
  - Reads the generated catalog (`phone/src/main/assets/catalog/catalog.json`) with previews and validated Watch Face Push APKs.
  - Detects paired Wear OS watches and checks for the Watch Bridge app via `CapabilityClient` (`watchfaces_hub_wear`).
  - Streams an atomic framed payload (`[4-byte metadata length][JSON metadata][APK bytes]`) over `ChannelClient` (`/watchface/push_apk`).
- **`:wear`** (`minSdk 36`, `targetSdk 36`, Wear Compose Material)
  - Declares `PUSH_WATCH_FACES` and `SET_PUSHED_WATCH_FACE_AS_ACTIVE`.
  - Bundles `default_watchface.apk` (Aviator 1) and its official validation token.
  - Receives pushed APK streams in `WatchFacePushService`, calls `addWatchFace()` / `updateWatchFace()` safely (respecting Wear OS 6's 1-slot limit and checking `isWatchFaceActive()` *before* updating), and reports live status back to the phone.
  - Handles `MY_PACKAGE_REPLACED` to update the bundled default watch face on app upgrade.

## 1. Build the Watch Face Catalog & Validation Tokens

Run this whenever you add or update a watch face under `faces/<slug>/`:

```bash
bash scripts/setup-env.sh                 # ensures wff-push-validator is installed
python3 companion/tools/build_catalog.py  # builds & validates all faces/*/
```

This repackages each face as `com.ysoulieres.watchfaceshub.watchfacepush.<face>`, signs it (with `~/.android/aviator1-upload.env` if present, otherwise debug keystore), validates it with `validator-push-cli`, and updates:
- `phone/src/main/assets/catalog/{catalog.json,*.apk,preview_*.png}`
- `wear/src/main/assets/default_watchface.apk` + `wear/src/main/res/values/wfp_default.xml`

## 2. Build APKs & Play Store AABs

From `companion/`:

```bash
# Debug APKs (direct sideload testing)
./gradlew :phone:assembleDebug :wear:assembleDebug

# Signed release AABs (reads ~/.android/aviator1-upload.env or UPLOAD_* env vars)
./gradlew :phone:bundleRelease :wear:bundleRelease
```

Outputs:
- `phone/build/outputs/apk/debug/phone-debug.apk`
- `wear/build/outputs/apk/debug/wear-debug.apk`
- `phone/build/outputs/bundle/release/phone-release.aab`
- `wear/build/outputs/bundle/release/wear-release.aab`

## Google Play Console Publishing

Create **one** app entry in Play Console with package name **`com.ysoulieres.watchfaceshub`**, enable the **Wear OS** form factor, and upload:
- `phone-release.aab` → **Phones, tablets, ChromeOS** track
- `wear-release.aab` → **Wear OS only** track

*(Both modules share the same package name `com.ysoulieres.watchfaceshub`, which is required by the Wear OS Data Layer and Google Play multi-form-factor distribution. To avoid Google Play `versionCode` collisions across tracks, `:phone` uses `1` and `:wear` uses `100001`.)*
