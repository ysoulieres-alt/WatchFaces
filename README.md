# WatchFaces — WatchFacerPro

Monorepo for **WatchFacerPro** (`com.ysoulieres.watchfacerpro`), an Android phone + Wear OS 6 **Watch Face Push** companion app with **Google Play Billing Library 9.2.1** in-app purchases, plus all native **Watch Face Format (WFF)** watch faces it distributes.

## Repository Layout

```text
companion/               # WatchFacerPro multi-module Android app (:phone + :wear)
  phone/                 # Phone storefront, Play Billing 9.2.1, Data Layer push client
  wear/                  # Wear OS 6 Watch Face Push bridge (bundles free Starter Classic)
  tools/                 # build_catalog.py, generate_brand_assets.py
  store-listing/         # Play Store 512px icon, 1024x500 feature graphic, checklist
faces/
  starter-classic/       # Free default watch face bundled with :wear
  aviator-1/             # Purchasable chronograph (productId: watchface_aviator_1)
scripts/                 # Toolchain setup & Google Play Developer API uploader
.github/workflows/       # CI builds & automated Play Console publishing
```

## Quick Start

```bash
bash scripts/setup-env.sh
python3 companion/tools/build_catalog.py
```

See [`companion/README.md`](companion/README.md) and [`companion/store-listing/PLAY_STORE_CHECKLIST.md`](companion/store-listing/PLAY_STORE_CHECKLIST.md) to build and publish **WatchFacerPro** on the Google Play Store.
