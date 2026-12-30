# Aviator 1

Wear OS Watch Face Format (**WFF v2 / minSdk 34, targetSdk 36**) chronograph watch face inspired by classic aviation circular slide-rule panda chronographs. Supports **Wear OS 5 & 6**.

## Features
- **E6B circular slide rule**: Brushed silver outer logarithmic scale paired with a matte black inner scale (`MPH`, `KM`, `STAT`, `NAUT`).
- **Original Aviator 1 dial**: Rose-gold winged chevron emblem, applied faceted silver baton indices (double baton at 12), and `WEAR OS` flanking the 6 o'clock baton.
- **Three customizable cream-ivory snailed panda subdial complications** (`RANGED_VALUE`, `GOAL_PROGRESS`, `SHORT_TEXT`, `MONOCHROMATIC_IMAGE`, `SMALL_IMAGE`, `EMPTY`):
  - **9 o'clock (`Left Subdial`, slot 1)**: Defaults to **Battery** (`WATCH_BATTERY`, `RANGED_VALUE` arc tinted by active accent theme)
  - **3 o'clock (`Right Subdial`, slot 2)**: Defaults to **Steps** (`STEP_COUNT`, `SHORT_TEXT`; also renders accent progress arc for `GOAL_PROGRESS` / `RANGED_VALUE` providers)
  - **6 o'clock (`Bottom Subdial`, slot 3)**: Defaults to **Day & Date** (`DAY_AND_DATE`, `SHORT_TEXT`; retains muted readout in Ambient mode)
- **Mechanical 5 Hz sweeping second hand** with white triangular arrow tip and circular counterweight ring.
- **4 Accent Color Themes** (`Classic Crimson`, `Aviation Amber`, `Ice Blue`, `Racing Green`) via WFF `ColorConfiguration` (tints both the sweeping second hand and complication gauge arcs).
- **OLED-safe Ambient (AOD) mode** with muted baton indices, dim hands, and minimal bottom complication text.

## Regenerate Assets

```bash
python3 tools/generate_assets.py
python3 tools/generate_play_assets.py
```

## Build Google Play Release AAB

From `faces/aviator-1/` (reads signing credentials from `~/.android/aviator1-upload.env` or environment variables `UPLOAD_KEYSTORE`, `UPLOAD_KEY_ALIAS`, `UPLOAD_STORE_PASS`, `UPLOAD_KEY_PASS`):

```bash
bash tools/build_aab.sh
```

Output: `build/aviator-1-release.aab` (validated with `wff-validator 2`, `bundletool validate`, and `wff-memory-footprint`).

## Build Debug APK (Local Sideloading)

```bash
wff-validator 2 res/raw/watchface.xml
mkdir -p build
aapt2 compile --dir res -o build/compiled.zip
aapt2 link -I "$ANDROID_HOME/platforms/android-36/android.jar" --manifest AndroidManifest.xml -o build/base.apk build/compiled.zip
zipalign -f 4 build/base.apk build/aligned.apk
apksigner sign --ks "$HOME/.android/debug.keystore" --ks-pass pass:android --out build/aviator-1.apk build/aligned.apk
wff-memory-footprint --watch-face build/aviator-1.apk --schema-version 2 --ambient-limit-mb 10 --active-limit-mb 100 --estimate-optimization
```
