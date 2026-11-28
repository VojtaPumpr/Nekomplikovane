#!/usr/bin/env bash
# KDE Plasma (KWin) only: remove the native title bar (minimize/maximize/close)
# from the Waydroid window. The app draws its own bar with the FN Brno logo and
# the logged-in doctor's name, so the desktop title bar is redundant.
#
# Safe to run repeatedly. It updates only existing KWin rules whose window class
# or description mentions "waydroid"; it never touches other rules.
set -euo pipefail

if [ "${KMR_NO_KWIN:-0}" = "1" ]; then
  exit 0
fi

if [ "${XDG_CURRENT_DESKTOP:-}" ] && ! echo "$XDG_CURRENT_DESKTOP" | grep -qi kde; then
  exit 0
fi

if ! command -v kwriteconfig6 >/dev/null 2>&1 || ! command -v kreadconfig6 >/dev/null 2>&1; then
  exit 0
fi

CONFIG="${KDE_CONFIG_DIR:-$HOME/.config}/kwinrulesrc"
touch "$CONFIG"
if [ ! -f "$CONFIG.kmr-backup" ]; then
  cp "$CONFIG" "$CONFIG.kmr-backup"
fi

# Existing Waydroid rules (e.g. an old "Waydroid title bar" rule).
groups="$(
  awk '/^\[.*\]$/{gsub(/^\[|\]$/,""); print}' "$CONFIG" |
    while IFS= read -r g; do
      [ "$g" = "General" ] && continue
      cls="$(kreadconfig6 --file kwinrulesrc --group "$g" --key wmclass --default '')"
      desc="$(kreadconfig6 --file kwinrulesrc --group "$g" --key Description --default '')"
      if printf '%s %s' "$cls" "$desc" | grep -qi waydroid; then
        printf '%s\n' "$g"
      fi
    done
)"

if [ -z "$groups" ]; then
  # No Waydroid rule yet: add one so KWin never draws a title bar for it.
  rule_id="$(cat /proc/sys/kernel/random/uuid 2>/dev/null || date +%s)"
  order="$(kreadconfig6 --file kwinrulesrc --group General --key Order --default '')"
  if [ -n "$order" ]; then
    kwriteconfig6 --file kwinrulesrc --group General --key Order "$order,$rule_id"
  else
    count="$(kreadconfig6 --file kwinrulesrc --group General --key count --default 0)"
    rules="$(kreadconfig6 --file kwinrulesrc --group General --key rules --default '')"
    kwriteconfig6 --file kwinrulesrc --group General --key count "$((count + 1))"
    kwriteconfig6 --file kwinrulesrc --group General --key rules "${rules:+$rules,}$rule_id"
  fi
  groups="$rule_id"
fi

while IFS= read -r g; do
  [ -n "$g" ] || continue
  kwriteconfig6 --file kwinrulesrc --group "$g" --key Description "Waydroid bez rámečku"
  # Plasma 6.8+
  kwriteconfig6 --file kwinrulesrc --group "$g" --key decorationpolicy none
  kwriteconfig6 --file kwinrulesrc --group "$g" --key decorationpolicyrule 2
  # Plasma 6.6/6.7 compatibility
  kwriteconfig6 --file kwinrulesrc --group "$g" --key noborder true --type bool
  kwriteconfig6 --file kwinrulesrc --group "$g" --key noborderrule 1
  kwriteconfig6 --file kwinrulesrc --group "$g" --key types 1
  kwriteconfig6 --file kwinrulesrc --group "$g" --key wmclass waydroid
  kwriteconfig6 --file kwinrulesrc --group "$g" --key wmclassmatch 2
  kwriteconfig6 --file kwinrulesrc --group "$g" --key wmclasscomplete false --type bool
done <<< "$groups"

# Ask KWin to re-read ~/.config/kwinrulesrc.
if command -v qdbus6 >/dev/null 2>&1; then
  qdbus6 org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
elif command -v qdbus >/dev/null 2>&1; then
  qdbus org.kde.KWin /KWin reconfigure >/dev/null 2>&1 || true
fi

echo "KWin: Waydroid okno bez nativního title baru (logo a lékař jsou v aplikaci)."
