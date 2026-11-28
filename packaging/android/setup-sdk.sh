#!/usr/bin/env bash
# One-time Android SDK 35 setup for a machine without ANDROID_HOME.
# Used automatically by `make android-apk` / `make android-waydroid`.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SDK_DIR="${ANDROID_SDK_DIR:-$HERE/.android-sdk}"
CMDLINE_VERSION="11076708"

need() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Chybí '$1'. Nainstaluj ho a spusť znovu." >&2
    exit 1
  }
}
need curl
need unzip

case "$(uname -s):$(uname -m)" in
  Linux:x86_64|Linux:amd64) URL="https://dl.google.com/android/repository/commandlinetools-linux-${CMDLINE_VERSION}_latest.zip" ;;
  Darwin:x86_64|Darwin:arm64) URL="https://dl.google.com/android/repository/commandlinetools-mac-${CMDLINE_VERSION}_latest.zip" ;;
  *) echo "Nepodporovaný systém: $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

SDKMANAGER="$SDK_DIR/cmdline-tools/latest/bin/sdkmanager"
if [ ! -x "$SDKMANAGER" ]; then
  echo "Stahuji Android command-line tools do $SDK_DIR (jednorázově)…"
  mkdir -p "$SDK_DIR"
  tmp="$(mktemp "$SDK_DIR/cmdline-tools.XXXXXX.zip")"
  curl -fL --retry 3 -o "$tmp" "$URL"
  rm -rf "$SDK_DIR/cmdline-tools"
  mkdir -p "$SDK_DIR/cmdline-tools"
  unzip -q "$tmp" -d "$SDK_DIR/cmdline-tools"
  mv "$SDK_DIR/cmdline-tools/cmdline-tools" "$SDK_DIR/cmdline-tools/latest"
  rm -f "$tmp"
fi

if [ ! -x "$SDKMANAGER" ]; then
  echo "sdkmanager se nepodařilo připravit ($SDKMANAGER)." >&2
  exit 1
fi

echo "Přijímám licence Android SDK…"
yes | "$SDKMANAGER" --sdk_root="$SDK_DIR" --licenses >/dev/null 2>&1 || true

echo "Instaluji platform-tools, platforms;android-35 a build-tools;35.0.0…"
"$SDKMANAGER" --sdk_root="$SDK_DIR" "platform-tools" "platforms;android-35" "build-tools;35.0.0"

echo "Android SDK připraveno: $SDK_DIR"
