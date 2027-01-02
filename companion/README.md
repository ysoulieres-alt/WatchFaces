# WatchFacerPro (Phone + Wear OS Companion App)

Multi-module Android companion app (**`com.ysoulieres.watchfacerpro`**) built with **Jetpack Compose**, **Google Play Billing Library 9.2.1**, and **Wear OS 6 Watch Face Push** (`androidx.wear.watchfacepush:watchfacepush:1.0.0`).

Users browse watch faces on their phone, purchase premium dials via Google Play In-App Billing (including **Aviator 1**), and **1-tap push** owned dials directly to their Wear OS 6+ watch.

## Modules

- **`:phone`** (`minSdk 26`, `targetSdk 36`, Jetpack Compose Material 3)
  - Reads the generated catalog (`phone/src/main/assets/catalog/catalog.json`) with previews, validation tokens, pricing metadata, and Watch Face Push payload APKs.
  - Uses **Google Play Billing Library 9.2.1** (`PlayBillingManager.kt`) for non-consumable one-time purchases (`watchface_aviator_1`, etc.), automatic reconnection, purchase restoration, and 3-day acknowledgement.
  - Detects paired Wear OS watches and checks for the Watch Bridge app via `CapabilityClient` (`watchfacerpro_wear`).
  - Streams an atomic framed payload (`[4-byte metadata length][JSON metadata][APK bytes]`) over `ChannelClient` (`/watchface/push_apk`).
- **`:wear`** (`minSdk 36`, `targetSdk 36`, Wear Compose Material)
  - Declares `PUSH_WATCH_FACES` and `SET_PUSHED_WATCH_FACE_AS_ACTIVE`.
  - Bundles **`default_watchface.apk`** (**Starter Classic** — free default face, *never* a paid face) and its official validation token.
  - Receives pushed APK streams in `WatchFacePushService`, calls `addWatchFace()` / `updateWatchFace()` safely (respecting Wear OS 6's 1-slot limit and checking `isWatchFaceActive()` *before* updating), and reports live status back to the phone.
  - Handles `MY_PACKAGE_REPLACED` to update the bundled default watch face on app upgrade.

## Included Watch Faces

| Slug | Name | Tier | Play Product ID | Suggested Price | Default Wear Slot |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `starter-classic` | Starter Classic | Free | *(none)* | Free | Yes (`default_watchface.apk`) |
| `aviator-1` | Aviator 1 | Paid | `watchface_aviator_1` | `$2.99` | No |

### Adding a New Watch Face

1. Create `faces/<slug>/` with `AndroidManifest.xml`, `res/raw/watchface.xml`, `res/drawable/preview.png`, and `face.json`:
   ```json
   {
     "displayName": "My Watch Face",
     "category": "Analog",
     "isPaid": true,
     "productId": "watchface_my_face",
     "suggestedPrice": "$1.99",
     "isDefaultWearFace": false,
     "sortOrder": 20,
     "description": "Short description shown on the store card.",
     "features": ["Feature 1", "Feature 2"]
   }
   ```
2. Run `python3 companion/tools/build_catalog.py`. It automatically compiles, signs, validates with `validator-push-cli`, generates the official validation token, and adds the face to `catalog.json`.
3. If `isPaid` is `true`, create the matching **one-time product ID** in Google Play Console before releasing.

## 1. Build Watch Face Push Catalog & Validation Tokens

```bash
bash scripts/setup-env.sh                 # ensures wff-push-validator is installed
python3 companion/tools/build_catalog.py  # builds & validates all faces/*/
```

This repackages each face as `com.ysoulieres.watchfacerpro.watchfacepush.<face>`, signs it (with `~/.android/aviator1-upload.env` or `UPLOAD_*` env vars if present, otherwise debug keystore), validates it with `validator-push-cli`, and updates:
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

## 3. Publish on Google Play Store

See [`store-listing/PLAY_STORE_CHECKLIST.md`](store-listing/PLAY_STORE_CHECKLIST.md) for the complete step-by-step Play Console checklist, including creating the `com.ysoulieres.watchfacerpro` app, uploading both form-factor AABs, configuring the **`watchface_aviator_1`** one-time product, and setting up license testers.
