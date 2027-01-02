# WatchFacerPro — Google Play Store Publishing Checklist

## 1. App Identity
- **App Name:** `WatchFacerPro`
- **Package Name (`applicationId`):** `com.ysoulieres.watchfacerpro`
- **Phone module (`:phone`):** `minSdk 26`, `targetSdk 36`, `versionCode 1`, `versionName 1.0.0`
- **Wear OS module (`:wear`):** `minSdk 36` (Wear OS 6+), `targetSdk 36`, `versionCode 100001`, `versionName 1.0.0`
- **Billing Library:** `com.android.billingclient:billing-ktx:9.2.1` (compliant through Aug 31, 2028)

## 2. Create the App in Google Play Console
1. Open [Google Play Console](https://play.google.com/console/) → **Create app**.
2. Set **App name** = `WatchFacerPro`, default language = English (United States), type = **App**, pricing = **Free** (monetized via in-app purchases).
3. Accept Developer Program Policies & US export laws, then click **Create app**.
4. Enable the **Wear OS** form factor under **Test and release → Advanced settings → Form factors → + Add form factor → Wear OS**.

## 3. Upload Initial Release Bundles (Both Form Factors)
Download `phone-release.aab` and `wear-release.aab` from **GitHub Actions → Build Companion App (WatchFacerPro)** artifact `watchfacerpro-artifacts` (or build locally via `./gradlew :phone:bundleRelease :wear:bundleRelease` inside `companion/`).

1. **Phone & Tablet track:**
   - Go to **Test and release → Testing → Internal testing** (select **Phones, tablets, ChromeOS**).
   - Create a release and upload **`phone-release.aab`** (`versionCode 1`).
2. **Wear OS only track:**
   - Switch the form factor / track dropdown to **Wear OS only**.
   - Create a release and upload **`wear-release.aab`** (`versionCode 100001`).

> **Note:** Both `:phone` and `:wear` share the package name `com.ysoulieres.watchfacerpro` (required by the Wear OS Data Layer and multi-form-factor Play Store delivery). Keeping `:phone` at `1+` and `:wear` at `100001+` prevents `versionCode` collisions.

## 4. Configure In-App Purchases (Aviator 1)
Before users can buy Aviator 1 inside the app:
1. Ensure your **Payments profile** / Merchant Account is linked in Play Console.
2. Go to **WatchFacerPro → Monetize with Play → Products → One-time products → Create one-time product**.
3. Create **Aviator 1**:
   - **Product ID:** `watchface_aviator_1` *(must match `faces/aviator-1/face.json` exactly)*
   - **Name:** `Aviator 1 Watch Face`
   - **Description:** `Aviation circular slide-rule chronograph with 3 customizable panda subdials, rose-gold winged emblem, 4 accent color themes, and OLED ambient mode.`
   - **Purchase option:** Add a standard **Buy** option (non-consumable), set price to **`$2.99 USD`** (or your preferred price), enable availability in all regions, and click **Activate**.

## 5. Test Purchases Without Real Charges
1. Go to **Play Console (root) → Settings → License testing**.
2. Add your personal Google account email address and save.
3. Install the internal testing build on your phone + Wear OS 6+ watch.
4. Open **WatchFacerPro** → tap **Unlock • $2.99** on **Aviator 1** → Google Play shows the **$0.00 Test card** dialog → purchase unlocks immediately and switches the CTA to **Push to Watch**.

## 6. Store Listing Copy & Graphics
Ready-to-upload graphics in `companion/store-listing/`:
- **App icon (512 × 512 PNG):** `play_icon_512.png`
- **Feature graphic (1024 × 500 PNG):** `feature_graphic_1024x500.png`

Suggested listing copy:
- **Short description (max 80 chars):**
  `Browse, unlock & 1-tap push native Wear OS 6+ watch faces from your phone.`
- **Full description:**
  `WatchFacerPro makes installing and switching custom Wear OS 6+ watch faces effortless. Browse native Watch Face Format (WFF) designs right from your Android phone and push them straight to your wrist in one tap using Google's official Watch Face Push API.`
  
  `• Free Starter Classic included — test direct watch push immediately`
  `• Flagship Aviator 1 Chronograph (in-app purchase) — circular slide-rule bezel, 3 customizable panda subdial complication slots, 4 accent color themes, and ultra-clean OLED ambient mode`
  `• Secure Google Play Billing — one-time purchases stay linked to your Google account with easy Restore Purchases support`
  `• Battery-friendly native Watch Face Format rendering`

## 7. Automated Updates via GitHub Actions
Once the first release is uploaded manually in Play Console:
1. Invite `play-publisher@watchfaces-play-pub-4821.iam.gserviceaccount.com` under **Users and permissions** with **Release manager** access to `WatchFacerPro`.
2. Bump `versionCode` in both `companion/phone/build.gradle.kts` (`+1`) and `companion/wear/build.gradle.kts` (`+1`).
3. Run **Actions → Publish Companion App (WatchFacerPro)** to publish updates automatically to `internal` + `wear:internal` (or `beta`/`production`).

## 8. Signing Key Backup Reminder
The build reads `UPLOAD_KEYSTORE`, `UPLOAD_KEY_ALIAS`, `UPLOAD_STORE_PASS`, and `UPLOAD_KEY_PASS` (or `~/.android/aviator1-upload.env`). If you want a **separate** upload keystore for WatchFacerPro instead of sharing the Aviator 1 upload key, generate one locally with `keytool` and update your local `.env` / GitHub secrets before your **first** Play Console upload.
