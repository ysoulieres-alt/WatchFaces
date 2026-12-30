# Automated Google Play Publishing (Wear OS)

This repository includes a reusable Google Play Developer API uploader ([`scripts/upload_to_play.py`](../scripts/upload_to_play.py)) and GitHub Actions workflow ([`.github/workflows/publish-wear.yml`](../.github/workflows/publish-wear.yml)) that validates, builds, signs, and publishes any watch face under `faces/<name>/`.

## Prerequisites (One-Time Manual Setup)

1. **First release in Play Console**: Google Play's API cannot create a new app or perform the initial upload. Create the app in [Google Play Console](https://play.google.com/console/), add the **Wear OS** form factor, finish App Content declarations, and upload the first `.aab` manually on a **Wear OS only** track.
2. **Google Cloud service account**:
   - In a standard Google Cloud project, enable the **Google Play Android Developer API** (`androidpublisher.googleapis.com`).
   - Create a service account (e.g., `play-publisher`) and generate a JSON key.
   - *(Note: never commit the JSON key to GitHub.)*
3. **Grant Play Console access**:
   - Go to **Google Play Console → Users and permissions → Invite new users**.
   - Add the service account email address.
   - Under **App permissions**, grant access to your watch face app(s) with **Release manager** permissions (*Create, edit, and roll out releases to testing tracks / production*).
4. **Add GitHub repository secrets** (**Settings → Secrets and variables → Actions → New repository secret**):

| Secret Name | Value |
| :--- | :--- |
| `PLAY_SERVICE_ACCOUNT_JSON` | Full contents of the service account JSON key |
| `UPLOAD_KEYSTORE_BASE64` | Base64-encoded upload keystore (`base64 -w0 aviator1-upload.jks`) |
| `UPLOAD_KEY_ALIAS` | Key alias (e.g., `upload`) |
| `UPLOAD_STORE_PASS` | Keystore password |
| `UPLOAD_KEY_PASS` | Key password |

## Publishing a New Release

1. Increment `android:versionCode` (and `android:versionName`) in `faces/<face>/AndroidManifest.xml` and merge to `main`.
   *(Google Play requires a strictly higher `versionCode` for every upload.)*
2. Trigger publishing in either way:
   - **GitHub UI (recommended):** Open **Actions → Publish Wear OS Watch Face → Run workflow**, choose:
     - `face`: e.g., `aviator-1`
     - `track`:
       - `wear:internal` — Internal testing
       - `wear:beta` — Open testing
       - `wear:production` — Production
       - `wear:<track-name>` — Closed testing track (use the exact custom track name)
     - `status`: `completed` or `draft`
     - `release_notes`: optional `en-US` release notes
   - **Git tag:** Push a tag formatted as `<face>/v<version>` (e.g., `aviator-1/v1.0.1`), which automatically publishes to `wear:internal` (Internal testing).

## Dry-Run Locally

```bash
python3 scripts/upload_to_play.py \
  --package com.aviator1 \
  --aab faces/aviator-1/build/aviator-1-release.aab \
  --track wear:internal \
  --release-name "1 (1.0.0)" \
  --release-notes "Initial release" \
  --dry-run
```
