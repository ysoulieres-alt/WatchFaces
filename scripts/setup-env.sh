#!/usr/bin/env bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

# Target versions and paths
BUILD_TOOLS_VERSION="36.0.0"
BUNDLETOOL_VERSION="1.18.3"
PUSH_VALIDATOR_VERSION="1.1.0-alpha01"
WATCHFACE_RELEASE_BASE="https://github.com/google/watchface/releases/download/latest"
BUNDLETOOL_URL="https://github.com/google/bundletool/releases/download/${BUNDLETOOL_VERSION}/bundletool-all-${BUNDLETOOL_VERSION}.jar"
PUSH_VALIDATOR_URL="https://dl.google.com/dl/android/maven2/com/google/android/wearable/watchface/validator/validator-push-cli/${PUSH_VALIDATOR_VERSION}/validator-push-cli-${PUSH_VALIDATOR_VERSION}.jar"

ANDROID_SDK_DIR="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/opt/android-sdk}}"
WFF_TOOLS_DIR="${WFF_TOOLS_DIR:-$HOME/.local/share/wff-tools}"
LOCAL_BIN_DIR="$HOME/.local/bin"
XSD_DIR="$WFF_TOOLS_DIR/xsd"
DEBUG_KEYSTORE="$HOME/.android/debug.keystore"
BASHRC="$HOME/.bashrc"

mkdir -p "$WFF_TOOLS_DIR" "$LOCAL_BIN_DIR" "$HOME/.android"

download_if_missing() {
  local url="$1"
  local dest="$2"
  if [[ -s "$dest" ]]; then
    echo "[ok] Already present: $dest"
    return 0
  fi
  echo "[get] Downloading $url -> $dest"
  local tmp="${dest}.tmp"
  rm -f "$tmp"
  curl -fsSL --retry 3 --retry-delay 2 "$url" -o "$tmp"
  mv "$tmp" "$dest"
}

write_wrapper() {
  local name="$1"
  local jar_name="$2"
  local wrapper="$LOCAL_BIN_DIR/$name"
  cat > "$wrapper" <<EOF
#!/usr/bin/env bash
set -euo pipefail
exec java -jar "\${WFF_TOOLS_DIR:-\$HOME/.local/share/wff-tools}/${jar_name}" "\$@"
EOF
  chmod +x "$wrapper"
}

ensure_bashrc_line() {
  local line="$1"
  touch "$BASHRC"
  grep -qxF "$line" "$BASHRC" || echo "$line" >> "$BASHRC"
}

# 1. Android SDK build-tools 36.0.0 (Wear OS 6 / API 36)
SDKMANAGER=""
if command -v sdkmanager >/dev/null 2>&1; then
  SDKMANAGER="$(command -v sdkmanager)"
elif [[ -x "$ANDROID_SDK_DIR/cmdline-tools/latest/bin/sdkmanager" ]]; then
  SDKMANAGER="$ANDROID_SDK_DIR/cmdline-tools/latest/bin/sdkmanager"
fi

if [[ ! -d "$ANDROID_SDK_DIR/build-tools/$BUILD_TOOLS_VERSION" ]]; then
  if [[ -z "$SDKMANAGER" ]]; then
    echo "[err] sdkmanager not found; cannot install build-tools;${BUILD_TOOLS_VERSION}" >&2
    exit 1
  fi
  echo "[sdk] Installing Android SDK build-tools;${BUILD_TOOLS_VERSION}..."
  yes | "$SDKMANAGER" --sdk_root="$ANDROID_SDK_DIR" --licenses >/dev/null 2>&1 || true
  "$SDKMANAGER" --sdk_root="$ANDROID_SDK_DIR" "build-tools;${BUILD_TOOLS_VERSION}" >/dev/null
else
  echo "[ok] Already present: $ANDROID_SDK_DIR/build-tools/$BUILD_TOOLS_VERSION"
fi

# 2. Download Watch Face Format tools (google/watchface latest) and bundletool (pinned)
download_if_missing "$WATCHFACE_RELEASE_BASE/wff-validator.jar" "$WFF_TOOLS_DIR/wff-validator.jar"
download_if_missing "$WATCHFACE_RELEASE_BASE/wff-validator_LICENSE.txt" "$WFF_TOOLS_DIR/wff-validator_LICENSE.txt"
download_if_missing "$WATCHFACE_RELEASE_BASE/memory-footprint.jar" "$WFF_TOOLS_DIR/memory-footprint.jar"
download_if_missing "$WATCHFACE_RELEASE_BASE/memory-footprint_LICENSE.txt" "$WFF_TOOLS_DIR/memory-footprint_LICENSE.txt"
download_if_missing "$WATCHFACE_RELEASE_BASE/wff-xsd.zip" "$WFF_TOOLS_DIR/wff-xsd.zip"
download_if_missing "$BUNDLETOOL_URL" "$WFF_TOOLS_DIR/bundletool-all-${BUNDLETOOL_VERSION}.jar"
download_if_missing "$PUSH_VALIDATOR_URL" "$WFF_TOOLS_DIR/validator-push-cli-${PUSH_VALIDATOR_VERSION}.jar"

# Extract XSD schemas if not yet extracted
if [[ ! -d "$XSD_DIR" ]] || [[ -z "$(ls -A "$XSD_DIR" 2>/dev/null || true)" ]]; then
  echo "[xsd] Extracting wff-xsd.zip -> $XSD_DIR"
  mkdir -p "$XSD_DIR"
  python3 -m zipfile -e "$WFF_TOOLS_DIR/wff-xsd.zip" "$XSD_DIR"
else
  echo "[ok] Already extracted: $XSD_DIR"
fi

# 3. Create executable CLI wrappers in ~/.local/bin
write_wrapper "wff-validator" "wff-validator.jar"
write_wrapper "wff-memory-footprint" "memory-footprint.jar"
write_wrapper "bundletool" "bundletool-all-${BUNDLETOOL_VERSION}.jar"
write_wrapper "wff-push-validator" "validator-push-cli-${PUSH_VALIDATOR_VERSION}.jar"
echo "[ok] CLI wrappers ready in $LOCAL_BIN_DIR"

# 4. Generate Android debug keystore if missing (for headless apksigner)
if [[ ! -f "$DEBUG_KEYSTORE" ]]; then
  echo "[key] Generating debug keystore at $DEBUG_KEYSTORE"
  keytool -genkeypair \
    -v \
    -keystore "$DEBUG_KEYSTORE" \
    -storepass android \
    -alias androiddebugkey \
    -keypass android \
    -keyalg RSA \
    -keysize 2048 \
    -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" \
    -noprompt >/dev/null
else
  echo "[ok] Already present: $DEBUG_KEYSTORE"
fi

# 5. Persist environment variables and PATH in ~/.bashrc
# Strip any non-interactive early-return guard so non-interactive shells pick up exports
sed -i '/case \$- in/,/esac/d' "$BASHRC" 2>/dev/null || true

ensure_bashrc_line "export ANDROID_HOME=\"${ANDROID_SDK_DIR}\""
ensure_bashrc_line "export ANDROID_SDK_ROOT=\"${ANDROID_SDK_DIR}\""
ensure_bashrc_line "export WFF_TOOLS_DIR=\"${WFF_TOOLS_DIR}\""
ensure_bashrc_line "export PATH=\"\$HOME/.local/bin:${ANDROID_SDK_DIR}/build-tools/${BUILD_TOOLS_VERSION}:${ANDROID_SDK_DIR}/platform-tools:${ANDROID_SDK_DIR}/cmdline-tools/latest/bin:\$PATH\""

echo "[done] Watch Face Format environment setup complete."
