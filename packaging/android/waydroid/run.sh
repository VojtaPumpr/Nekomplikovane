#!/usr/bin/env bash
# Minimal Waydroid test image for the Android app.
#
#   packaging/android/waydroid/run.sh [--api URL] [--apk PATH] [--no-init]
#
# The smallest official Waydroid image is "VANILLA" (no Google apps), which is
# what this script initializes on first run. It then installs the debug APK and
# launches the app immediately, pointing it at the backend on the host.
#
# The window is forced to a phone portrait size (default 420x910, density 180),
# not a tablet/fullscreen window. Multi-window mode is disabled, so the app has
# one window and draws its own top bar (logo + doctor). On KDE the window gets a
# native title bar by default so it can be moved/resized; set WAYDROID_TITLEBAR=0
# for a borderless window (move with Alt+drag). Size overrides:
# WAYDROID_WIDTH, WAYDROID_HEIGHT and WAYDROID_DENSITY.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ANDROID_DIR="$(cd "$HERE/.." && pwd)"
APK="${APK:-$ANDROID_DIR/app/build/outputs/apk/debug/app-debug.apk}"
API="${API_BASE_URL:-}"
DO_INIT=1
# Phone-shaped window (portrait 9:19.5), not a tablet/fullscreen window.
# Override with WAYDROID_WIDTH / WAYDROID_HEIGHT / WAYDROID_DENSITY.
PHONE_WIDTH="${WAYDROID_WIDTH:-420}"
PHONE_HEIGHT="${WAYDROID_HEIGHT:-910}"
PHONE_DENSITY="${WAYDROID_DENSITY:-180}"

usage() {
  sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --api) API="${2:?missing URL}"; shift 2 ;;
    --apk) APK="${2:?missing path}"; shift 2 ;;
    --no-init) DO_INIT=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if ! command -v waydroid >/dev/null 2>&1; then
  cat >&2 <<'EOF'
Waydroid is not installed.

NixOS (/etc/nixos/configuration.nix):
  virtualisation.waydroid.enable = true;

Then rebuild, log into a Wayland session and run:
  sudo waydroid init -s VANILLA     # smallest image (no Google apps)
  make android-waydroid
EOF
  exit 1
fi

if [ ! -f "$APK" ]; then
  echo "APK not found: $APK" >&2
  echo "Build it first: make android-apk" >&2
  exit 1
fi

host_api() {
  if [ -n "$API" ]; then
    printf '%s\n' "$API"
    return
  fi
  local ip
  ip="$(ip -4 -o addr show waydroid0 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -n1 || true)"
  printf 'http://%s:8000\n' "${ip:-192.168.240.1}"
}

session_running() {
  waydroid status 2>/dev/null | grep -q 'Session:.*RUNNING'
}

start_session() {
  if session_running; then
    return
  fi
  echo "Starting Waydroid session (Wayland required)…"
  waydroid session start >/tmp/waydroid-session.log 2>&1 &
  for _ in $(seq 1 60); do
    if session_running; then
      return
    fi
    sleep 1
  done
  echo "Waydroid session did not start. See /tmp/waydroid-session.log" >&2
  exit 1
}

apply_phone_size() {
  echo "Nastavuji telefonní rozměr ${PHONE_WIDTH}x${PHONE_HEIGHT}…"
  waydroid prop set persist.waydroid.width "$PHONE_WIDTH" >/dev/null 2>&1 || true
  waydroid prop set persist.waydroid.height "$PHONE_HEIGHT" >/dev/null 2>&1 || true
  waydroid prop set persist.waydroid.width_padding 0 >/dev/null 2>&1 || true
  waydroid prop set persist.waydroid.height_padding 0 >/dev/null 2>&1 || true
  # Single-window mode: no per-app Android window controls. The app draws its own
  # bar with the logo and the doctor's name.
  waydroid prop set persist.waydroid.multi_windows false >/dev/null 2>&1 || true
  # `prop set` only logs an error (exit 0) when no session is running, so verify
  # by reading the values back instead of trusting the exit code.
  phone_size_current
}

phone_size_current() {
  local w h mw
  w="$(waydroid prop get persist.waydroid.width 2>/dev/null | tr -d '\r\n ')" || true
  h="$(waydroid prop get persist.waydroid.height 2>/dev/null | tr -d '\r\n ')" || true
  mw="$(waydroid prop get persist.waydroid.multi_windows 2>/dev/null | tr -d '\r\n ')" || true
  [ "$w" = "$PHONE_WIDTH" ] && [ "$h" = "$PHONE_HEIGHT" ] && [ "$mw" = "false" ]
}

apply_density() {
  # `wm density` is an Android shell command; Waydroid 1.6+ needs root for it.
  # Use `sudo -n` so a non-interactive run never blocks on a password prompt.
  waydroid shell wm density "$PHONE_DENSITY" >/dev/null 2>&1 ||
    sudo -n waydroid shell wm density "$PHONE_DENSITY" >/dev/null 2>&1 ||
    echo "Pozn.: density ${PHONE_DENSITY} nešlo nastavit bez rootu (aktuální: $(waydroid prop get ro.sf.lcd_density 2>/dev/null || echo '?')), pokračuji." >&2
}

boot_completed() {
  local value
  # Waydroid 1.6+ requires root for `waydroid shell`, but `prop` goes through the
  # unprivileged platform service. Keep the shell fallback for older versions.
  value="$(waydroid prop get sys.boot_completed 2>/dev/null | tr -d '\r\n ')" || true
  [ "$value" = "1" ] && return 0
  value="$(waydroid shell getprop sys.boot_completed 2>/dev/null | tr -d '\r\n ')" || true
  [ "$value" = "1" ]
}

wait_boot() {
  echo "Waiting for Android to boot…"
  for _ in $(seq 1 180); do
    if boot_completed; then
      return
    fi
    sleep 1
  done
  echo "Android did not finish booting." >&2
  exit 1
}

if [ "$DO_INIT" = 1 ] && [ ! -d /var/lib/waydroid/rootfs ]; then
  echo "Initializing Waydroid with the smallest VANILLA image (no Google apps)…"
  sudo waydroid init -s VANILLA
fi

if command -v systemctl >/dev/null 2>&1; then
  systemctl is-active --quiet waydroid-container 2>/dev/null || sudo systemctl start waydroid-container 2>/dev/null || true
fi

# Window size is applied before the session starts; an already running session
# must be restarted for a new size to take effect. `waydroid prop set` needs the
# running platform service, so bring the session up (and let it boot) first.
# Always start with no session: KWin applies window rules (no native title bar)
# only when the window is created, and this also guarantees the phone size.
if session_running; then
  echo "Restartuji Waydroid session (nové okno)…"
  waydroid session stop >/dev/null 2>&1 || true
  sleep 2
fi

if phone_size_current; then
  echo "Waydroid už má telefonní rozměr ${PHONE_WIDTH}x${PHONE_HEIGHT}."
else
  start_session
  wait_boot
  if ! apply_phone_size; then
    echo "Nepodařilo se nastavit telefonní rozměr." >&2
    exit 1
  fi
  echo "Restartuji Waydroid session kvůli telefonnímu rozměru…"
  waydroid session stop >/dev/null 2>&1 || true
  sleep 2
fi

# Default: a normal native title bar so the Waydroid window can be dragged and
# resized like any desktop window. Opt out with WAYDROID_TITLEBAR=0.
if [ "${WAYDROID_TITLEBAR:-1}" = "0" ]; then
  if [ -x "$HERE/kwin-noborder.sh" ]; then
    "$HERE/kwin-noborder.sh" || true
  fi
elif [ -x "$HERE/kwin-titlebar.sh" ]; then
  "$HERE/kwin-titlebar.sh" || true
fi

start_session
wait_boot
apply_density

# Let the freshly booted Android settle before installing/launching – right
# after sys.boot_completed the package manager / display may not be ready yet
# and the launch request gets lost (the classic "works on the second try").
sleep 2

echo "Installing $APK…"
waydroid app install "$APK"

PACKAGE="cz.meziradky.komplikace"
URL="$(host_api)"
# `waydroid shell am start` needs root in Waydroid 1.6+, so pass the backend URL
# through an unprivileged deep link handled by MainActivity instead.
API_ESCAPED="$(printf '%s' "$URL" | sed -e 's/%/%25/g' -e 's/:/%3A/g' -e 's|/|%2F|g' -e 's/?/%3F/g' -e 's/&/%26/g' -e 's/#/%23/g')"

app_active() {
  [ "$(waydroid prop get waydroid.active_apps 2>/dev/null | tr -d '\r\n ')" = "$PACKAGE" ]
}

# Wait until Android's package manager sees the freshly installed APK.
for _ in $(seq 1 30); do
  if waydroid app list 2>/dev/null | grep -q "$PACKAGE"; then
    break
  fi
  sleep 1
done

echo "Launching app with backend $URL"
launched=0
for _ in $(seq 1 20); do
  waydroid app intent android.intent.action.VIEW "kmr://open?apiBase=$API_ESCAPED" >/dev/null 2>&1 || true
  sleep 1
  if app_active; then
    launched=1
    break
  fi
done

# Do NOT call `waydroid show-full-ui` here: it resets active_apps to "Waydroid",
# which brings up the Android launcher and hides the app. If the deep link did
# not open it, plain `app launch` still opens the app window.
if [ "$launched" != 1 ]; then
  echo "Deep link did not open the app, trying waydroid app launch…"
  waydroid app launch "$PACKAGE" >/dev/null 2>&1 && launched=1 || true
  sleep 2
  app_active && launched=1
fi

echo
if [ "$launched" = 1 ]; then
  echo "Done. Aplikace běží (backend $URL)."
else
  echo "Aplikace se nespustila automaticky – zkus znovu: make android-waydroid" >&2
fi
