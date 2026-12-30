# Aviator 1

Wear OS Watch Face Format (WFF v4 / API 36) chronograph watch face inspired by classic aviation circular slide-rule panda chronographs.

## Features
- **E6B circular slide rule**: Brushed silver outer logarithmic scale paired with a matte black inner scale (`MPH`, `KM`, `STAT`, `NAUT`).
- **Original Aviator 1 dial**: Rose-gold winged chevron emblem, applied faceted silver baton indices (double baton at 12), and `WEAR OS` flanking the 6 o'clock baton.
- **Three cream-ivory snailed panda subdials**:
  - **9 o'clock (`BAT`)**: Live battery percentage (`0–100%`)
  - **3 o'clock (`STEP`)**: Daily step goal progress (`0–100%`)
  - **6 o'clock (`24H` + Date)**: 24-hour GMT-style indicator with recessed `[DAY]` date aperture
- **Mechanical 5 Hz sweeping second hand** with white triangular arrow tip and circular counterweight ring.
- **4 Accent Color Themes** (`Classic Crimson`, `Aviation Amber`, `Ice Blue`, `Racing Green`) via WFF `ColorConfiguration`.
- **OLED-safe Ambient (AOD) mode** with muted baton indices, dim hands, and minimal date display.

## Regenerate Assets

```bash
python3 tools/generate_assets.py
```

## Build, Validate & Evaluate Memory

From `faces/aviator-1/`:

```bash
wff-validator 4 res/raw/watchface.xml
mkdir -p build
aapt2 compile --dir res -o build/compiled.zip
aapt2 link -I "$ANDROID_HOME/platforms/android-36/android.jar" --manifest AndroidManifest.xml -o build/base.apk build/compiled.zip
zipalign -f 4 build/base.apk build/aligned.apk
apksigner sign --ks "$HOME/.android/debug.keystore" --ks-pass pass:android --out build/aviator-1.apk build/aligned.apk
wff-memory-footprint --watch-face build/aviator-1.apk --schema-version 4 --ambient-limit-mb 10 --active-limit-mb 100 --estimate-optimization
```
