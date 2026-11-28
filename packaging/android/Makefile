# Android (WebView shell + self-contained mobile frontend)
#
# Included from the root Makefile:
#     include $(ROOT)/packaging/android/Makefile
# Can also be run standalone from the repo root:
#     make -f packaging/android/Makefile android-apk
#
# The APK talks directly to the FastAPI backend. The backend URL is baked in at
# build time (same idea as DESKTOP_API_URL in the Electron build) and can be
# changed in the app at runtime (⚙).
ANDROID_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
ANDROID_API_BASE_URL ?= http://192.168.240.1:8000
ANDROID_APK := $(ANDROID_DIR)/app/build/outputs/apk/debug/app-debug.apk
ANDROID_DIST_APK := $(ANDROID_DIR)/dist/komplikace-mezi-radky-debug.apk
# Use the user's SDK if set, otherwise a project-local one downloaded by `make android-sdk`.
ANDROID_SDK_DIR ?= $(ANDROID_DIR)/.android-sdk
ANDROID_SDK := $(or $(ANDROID_HOME),$(ANDROID_SDK_ROOT),$(ANDROID_SDK_DIR))

# AGP 8.7 works with JDK 17–23. Newer NixOS defaults (JDK 25) fail inside Gradle;
# on NixOS fall back to JDK 21 from nixpkgs. Elsewhere set JAVA_HOME to 17/21.
ANDROID_JAVA_MAJOR := $(shell { if [ -n "$(JAVA_HOME)" ]; then "$(JAVA_HOME)/bin/java" -version 2>&1; else java -version 2>&1; fi; } | sed -n 's/.*version "\([0-9]*\).*/\1/p' | head -n1)
ANDROID_JAVA_CMD :=
ifeq ($(shell test "$(ANDROID_JAVA_MAJOR)" -ge 24 2>/dev/null && echo yes),yes)
  ifeq ($(shell test -e /etc/NIXOS && echo yes),yes)
    ANDROID_JAVA_CMD := nix shell nixpkgs\#jdk21 -c env -u JAVA_HOME
  else
    $(warning Android build needs JDK 17–23; current is $(ANDROID_JAVA_MAJOR). Set JAVA_HOME.)
  endif
endif

.PHONY: android android-sdk android-apk android-install android-waydroid android-clean test-android

android: android-apk

android-sdk:  ## download Android SDK 35 into packaging/android/.android-sdk (or use ANDROID_HOME)
	@if [ -n "$(ANDROID_HOME)" ] || [ -n "$(ANDROID_SDK_ROOT)" ]; then \
		echo "Používám existující Android SDK: $(ANDROID_SDK)"; \
	fi
	ANDROID_SDK_DIR="$(ANDROID_SDK)" $(ANDROID_JAVA_CMD) "$(ANDROID_DIR)/setup-sdk.sh"

android-apk:  ## debug APK into packaging/android/app/build/outputs/apk/debug/
	@if [ ! -d "$(ANDROID_SDK)/platforms/android-35" ] || [ ! -d "$(ANDROID_SDK)/build-tools/35.0.0" ]; then \
		echo "Android SDK 35 chybí – stahuji ho jednorázově do $(ANDROID_SDK)…"; \
		$(MAKE) android-sdk; \
	fi
	cd $(ANDROID_DIR) && ANDROID_HOME="$(ANDROID_SDK)" ANDROID_SDK_ROOT="$(ANDROID_SDK)" \
		$(ANDROID_JAVA_CMD) ./gradlew --no-daemon assembleDebug \
		-PapiBaseUrl="$(ANDROID_API_BASE_URL)"
	@mkdir -p "$(dir $(ANDROID_DIST_APK))"
	@cp "$(ANDROID_APK)" "$(ANDROID_DIST_APK)"
	@echo "APK: $(ANDROID_DIST_APK)"

android-install: android-apk  ## install on a connected device via adb
	adb install -r "$(ANDROID_APK)"

android-waydroid: android-apk  ## smallest Waydroid image + phone window + auto-launch
	WAYDROID_WIDTH="$(WAYDROID_WIDTH)" WAYDROID_HEIGHT="$(WAYDROID_HEIGHT)" \
		WAYDROID_DENSITY="$(WAYDROID_DENSITY)" WAYDROID_TITLEBAR="$(WAYDROID_TITLEBAR)" \
		$(ANDROID_DIR)/waydroid/run.sh

android-clean:
	cd $(ANDROID_DIR) && $(ANDROID_JAVA_CMD) ./gradlew clean

test-android:  ## smoke test of the mobile frontend (jsdom + fake backend)
	node "$(ANDROID_DIR)/tests/smoke.js"
