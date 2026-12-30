# WatchFaces

Monorepo for Wear OS watch faces built with the **Watch Face Format (WFF)** XML specification (targeting WFF v2–v4 / Wear OS 5–6).

## Repository Layout

```text
faces/
  <watch-face-name>/   # Individual Watch Face Format project
```

## Development Environment

This repository uses `.agents/environment.json` and `scripts/setup-env.sh` to install and configure the headless WFF CLI toolchain:

- **Android SDK Build-Tools 36.0.0** (`aapt2`, `zipalign`, `apksigner`) and preinstalled API 34–36 platforms
- **Google Watch Face Format tools** (`~/.local/share/wff-tools/`):
  - `wff-validator` (`wff-validator.jar`)
  - `wff-memory-footprint` (`memory-footprint.jar`)
  - WFF XSD schemas (`xsd/`, extracted from `wff-xsd.zip`)
- **bundletool 1.18.3** (`bundletool`)
- **Debug signing keystore** (`~/.android/debug.keystore`)

Run setup manually:

```bash
bash scripts/setup-env.sh
```
